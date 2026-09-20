"""2.6 模型选择、路由与降级参考实现。"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal


class ModelRoutingError(Exception):
    """表示模型路由或执行阶段的基础异常。"""


class NoAvailableModelError(ModelRoutingError):
    """表示没有模型满足当前任务的能力要求。"""


class RetryableModelError(ModelRoutingError):
    """表示可以切换到备用模型的临时错误。"""


class AuthenticationError(ModelRoutingError):
    """表示认证失败等不可降级的配置错误。"""


class ModelConfigurationError(ModelRoutingError):
    """表示路由计划与客户端配置不一致。"""


@dataclass(frozen=True)
class ModelProfile:
    """描述一个可参与路由的模型及其静态能力。"""

    name: str
    supports_tools: bool
    quality: int
    cost: int
    latency: int


@dataclass(frozen=True)
class TaskRequest:
    """描述一次待路由的模型请求。"""

    prompt: str
    kind: Literal["chat", "reasoning"]
    requires_tools: bool = False


@dataclass(frozen=True)
class RoutePlan:
    """保存按优先级排列的候选模型。"""

    candidates: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class Attempt:
    """记录一次模型调用及其错误；成功时 error 为 None。"""

    model: str
    error: str | None = None


@dataclass(frozen=True)
class RunResult:
    """保存最终输出、实际模型和完整调用轨迹。"""

    output: str
    model: str
    attempts: tuple[Attempt, ...]
    degraded: bool


class AllModelsFailedError(ModelRoutingError):
    """表示全部候选模型都发生了可降级错误。"""

    def __init__(self, attempts: tuple[Attempt, ...]) -> None:
        """保存失败轨迹，供上层记录日志或生成用户提示。"""
        super().__init__("所有候选模型均调用失败")
        self.attempts = attempts


ModelClient = Callable[[str], str]


def build_route(request: TaskRequest, profiles: Sequence[ModelProfile]) -> RoutePlan:
    """根据任务需求过滤并排序候选模型。"""
    # 能力是硬约束，成本、延迟和质量只参与满足约束后的优先级计算。
    eligible = [
        profile
        for profile in profiles
        if not request.requires_tools or profile.supports_tools
    ]
    if not eligible:
        raise NoAvailableModelError("没有模型满足当前任务的能力要求")

    if request.kind == "reasoning":
        ordered = sorted(
            eligible,
            key=lambda profile: (
                -profile.quality,
                profile.cost,
                profile.latency,
                profile.name,
            ),
        )
        reason = "推理任务优先质量，再比较成本和延迟"
    else:
        ordered = sorted(
            eligible,
            key=lambda profile: (
                profile.cost,
                profile.latency,
                -profile.quality,
                profile.name,
            ),
        )
        reason = "聊天任务优先成本，再比较延迟和质量"

    return RoutePlan(
        candidates=tuple(profile.name for profile in ordered),
        reason=reason,
    )


def run_with_fallback(
        request: TaskRequest,
        plan: RoutePlan,
        clients: Mapping[str, ModelClient],
) -> RunResult:
    """按路由顺序执行模型，并仅在可降级错误发生时继续尝试。"""
    attempts: list[Attempt] = []

    # 执行前校验完整降级链，避免主模型故障后才发现备用配置缺失。
    missing_clients = [name for name in plan.candidates if name not in clients]
    if missing_clients:
        missing = ", ".join(missing_clients)
        raise ModelConfigurationError(f"以下模型缺少客户端配置：{missing}")

    for index, model_name in enumerate(plan.candidates):
        try:
            output = clients[model_name](request.prompt)
            # 空响应无法供 Agent 继续决策，按临时失败进入备用模型。
            if not output.strip():
                raise RetryableModelError("模型返回空响应")
        except RetryableModelError as exc:
            attempts.append(Attempt(model=model_name, error=str(exc)))
            continue

        attempts.append(Attempt(model=model_name))
        return RunResult(
            output=output,
            model=model_name,
            attempts=tuple(attempts),
            degraded=index > 0,
        )

    raise AllModelsFailedError(tuple(attempts))


def main() -> None:
    """运行一个主模型失败、备用模型成功的本地演示。"""
    profiles = (
        ModelProfile("fast", supports_tools=False, quality=5, cost=1, latency=1),
        ModelProfile("balanced", supports_tools=True, quality=7, cost=2, latency=2),
    )
    request = TaskRequest(prompt="总结今天的任务", kind="chat")
    plan = build_route(request, profiles)

    def temporary_failure(_: str) -> str:
        """模拟主模型发生可降级的临时故障。"""
        raise RetryableModelError("服务暂时不可用")

    clients: dict[str, ModelClient] = {
        "fast": temporary_failure,
        "balanced": lambda prompt: f"备用模型已处理：{prompt}",
    }
    print(plan)
    print(run_with_fallback(request, plan, clients))


if __name__ == "__main__":
    main()
