"""2.6 学习者实现验收测试。完成 mine.py 后运行。"""

import unittest

import mine


def model_profiles() -> tuple[mine.ModelProfile, ...]:
    """返回覆盖成本、质量和工具能力差异的测试模型。"""
    return (
        mine.ModelProfile("fast", supports_tools=False, quality=5, cost=1, latency=1),
        mine.ModelProfile("balanced", supports_tools=True, quality=7, cost=2, latency=2),
        mine.ModelProfile("reasoning", supports_tools=True, quality=10, cost=5, latency=5),
    )


class RouteTests(unittest.TestCase):
    """验证能力过滤与稳定排序。"""

    def test_chat_prefers_lower_cost(self) -> None:
        """普通聊天应该先使用低成本模型。"""
        request = mine.TaskRequest("你好", kind="chat")
        plan = mine.build_route(request, model_profiles())
        self.assertEqual(plan.candidates, ("fast", "balanced", "reasoning"))

    def test_reasoning_prefers_higher_quality(self) -> None:
        """推理任务应该先使用高质量模型。"""
        request = mine.TaskRequest("证明这个结论", kind="reasoning")
        plan = mine.build_route(request, model_profiles())
        self.assertEqual(plan.candidates, ("reasoning", "balanced", "fast"))

    def test_tool_requirement_filters_models(self) -> None:
        """工具任务不能路由到不支持工具的模型。"""
        request = mine.TaskRequest("查询天气", kind="chat", requires_tools=True)
        plan = mine.build_route(request, model_profiles())
        self.assertEqual(plan.candidates, ("balanced", "reasoning"))

    def test_raises_when_no_model_matches(self) -> None:
        """没有满足硬约束的模型时应该明确失败。"""
        request = mine.TaskRequest("查询天气", kind="chat", requires_tools=True)
        profiles = (
            mine.ModelProfile("fast", False, quality=5, cost=1, latency=1),
        )
        with self.assertRaises(mine.NoAvailableModelError):
            mine.build_route(request, profiles)


class FallbackTests(unittest.TestCase):
    """验证模型执行、错误分类与尝试轨迹。"""

    def setUp(self) -> None:
        """为每个测试准备相同的请求和候选顺序。"""
        self.request = mine.TaskRequest("完成任务", kind="chat")
        self.plan = mine.RoutePlan(("primary", "backup"), "测试路由")

    def test_falls_back_after_retryable_error(self) -> None:
        """临时错误后应该切换备用模型并记录降级。"""

        def fail(_: str) -> str:
            raise mine.RetryableModelError("超时")

        clients = {"primary": fail, "backup": lambda _: "成功"}
        result = mine.run_with_fallback(self.request, self.plan, clients)

        self.assertEqual(result.output, "成功")
        self.assertEqual(result.model, "backup")
        self.assertTrue(result.degraded)
        self.assertEqual(
            result.attempts,
            (
                mine.Attempt("primary", "超时"),
                mine.Attempt("backup"),
            ),
        )

    def test_does_not_fallback_after_authentication_error(self) -> None:
        """认证错误必须立即暴露，不能尝试备用模型。"""
        backup_calls = 0

        def auth_failure(_: str) -> str:
            raise mine.AuthenticationError("密钥无效")

        def backup(_: str) -> str:
            nonlocal backup_calls
            backup_calls += 1
            return "不应执行"

        with self.assertRaises(mine.AuthenticationError):
            mine.run_with_fallback(
                self.request,
                self.plan,
                {"primary": auth_failure, "backup": backup},
            )
        self.assertEqual(backup_calls, 0)

    def test_treats_empty_output_as_retryable(self) -> None:
        """空响应应该触发备用模型。"""
        clients = {"primary": lambda _: "   ", "backup": lambda _: "有效响应"}
        result = mine.run_with_fallback(self.request, self.plan, clients)
        self.assertEqual(result.model, "backup")
        self.assertEqual(result.attempts[0].error, "模型返回空响应")

    def test_exposes_attempts_when_all_models_fail(self) -> None:
        """候选耗尽后异常应该保留完整失败轨迹。"""

        def fail(_: str) -> str:
            raise mine.RetryableModelError("暂时不可用")

        with self.assertRaises(mine.AllModelsFailedError) as context:
            mine.run_with_fallback(
                self.request,
                self.plan,
                {"primary": fail, "backup": fail},
            )
        self.assertEqual(
            context.exception.attempts,
            (
                mine.Attempt("primary", "暂时不可用"),
                mine.Attempt("backup", "暂时不可用"),
            ),
        )

    def test_rejects_missing_client_configuration(self) -> None:
        """路由候选缺少客户端时应该报告配置错误。"""
        with self.assertRaises(mine.ModelConfigurationError):
            mine.run_with_fallback(
                self.request,
                self.plan,
                {"primary": lambda _: "成功"},
            )


if __name__ == "__main__":
    unittest.main()
