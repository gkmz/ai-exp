"""2.6 模型选择、路由与降级：学习者实现文件。"""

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

    name: str  # 模型名称
    supports_tools: bool  # 支持的工具集
    quality: int  # 质量
    cost: int  # 价格
    latency: int  # 延迟


@dataclass(frozen=True)
class TaskRequest:
    """描述一次待路由的模型请求。"""

    prompt: str  # 提示词
    kind: Literal["chat", "reasoning"]  # 任务类型
    requires_tools: bool = False  # 是否需要调用工具


@dataclass(frozen=True)
class RoutePlan:
    """保存按优先级排列的候选模型。"""

    candidates: tuple[str, ...]  # 候选模型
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

    # 先按工具能力过滤，再根据 request.kind 构造稳定的排序键。
    ordered_models: Sequence[ModelProfile] = []
    reason: str = ""
    eligible = [p for p in profiles if p.supports_tools or not request.requires_tools]
    if not eligible:
        raise NoAvailableModelError("no available models")
    if request.kind == "reasoning":
        # 如果是推理，按照质量、价格、延迟排序, 即：质量优先
        # 注意：quality
        ordered_models = sorted(eligible, key=lambda profile: (
            -profile.quality,
            profile.cost,
            profile.latency,
            profile.name,
        ))
        reason = "推理任务优先质量，再比较成本和延迟"
    elif request.kind == "chat":
        # 如果是chat任务，按照价格、延迟、质量排序, 即：价格优先
        ordered_models = sorted(eligible, key=lambda profile: (
            profile.cost,
            profile.latency,
            -profile.quality,
            profile.name,
        ))
        reason = "聊天任务优先成本，再比较延迟和质量"

    return RoutePlan(candidates=tuple(m.name for m in ordered_models), reason=reason)


def run_with_fallback(
        request: TaskRequest,
        plan: RoutePlan,
        clients: Mapping[str, ModelClient],
) -> RunResult:
    """按路由顺序执行模型，并仅在可降级错误发生时继续尝试。"""
    # 记录每次尝试；空响应按 RetryableModelError 处理。

    attempts: list[Attempt] = []
    missing_clients = [name for name in plan.candidates if not name in clients]
    if missing_clients:
        missing_client_name = ",".join(missing_clients)
        raise ModelConfigurationError(f"以下缺少模型客户单配置：{missing_client_name}")

    for idx, model_name in enumerate(plan.candidates):
        # 模拟调用模型
        try:
            ret = clients[model_name](request.prompt)
            if not ret.strip():  # 表示空返回
                raise RetryableModelError("模型返回空响应")
        except RetryableModelError as e:  # 可重试错误
            attempts.append(Attempt(model=model_name, error=str(e)))
            continue  # 继续循环

        # 成功后执行
        attempts.append(Attempt(model=model_name))
        return RunResult(
            output=ret,
            model=model_name,
            attempts=tuple(attempts),
            degraded=idx > 0,
        )

    # 所有模型都重试了，但是没有成功, 抛出异常
    raise AllModelsFailedError(tuple(attempts))


def main() -> None:
    """运行一个主模型失败、备用模型成功的本地演示。"""
    # 自行构造 profiles、request 和假客户端，打印 RoutePlan 与 RunResult。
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
