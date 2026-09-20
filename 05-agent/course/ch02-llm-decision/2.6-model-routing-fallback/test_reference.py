"""2.6 参考实现验收测试。"""

import unittest

import reference


def model_profiles() -> tuple[reference.ModelProfile, ...]:
    """返回覆盖成本、质量和工具能力差异的测试模型。"""
    return (
        reference.ModelProfile("fast", False, quality=5, cost=1, latency=1),
        reference.ModelProfile("balanced", True, quality=7, cost=2, latency=2),
        reference.ModelProfile("reasoning", True, quality=10, cost=5, latency=5),
    )


class ReferenceTests(unittest.TestCase):
    """验证参考实现的关键路由和降级行为。"""

    def test_builds_routes_for_chat_reasoning_and_tools(self) -> None:
        """三类请求应该得到符合策略的候选顺序。"""
        chat = reference.build_route(
            reference.TaskRequest("你好", "chat"),
            model_profiles(),
        )
        reasoning = reference.build_route(
            reference.TaskRequest("证明", "reasoning"),
            model_profiles(),
        )
        tools = reference.build_route(
            reference.TaskRequest("查询", "chat", requires_tools=True),
            model_profiles(),
        )
        self.assertEqual(chat.candidates, ("fast", "balanced", "reasoning"))
        self.assertEqual(reasoning.candidates, ("reasoning", "balanced", "fast"))
        self.assertEqual(tools.candidates, ("balanced", "reasoning"))

    def test_falls_back_and_records_attempts(self) -> None:
        """临时故障后应使用备用模型并保留两次尝试。"""

        def fail(_: str) -> str:
            raise reference.RetryableModelError("超时")

        request = reference.TaskRequest("任务", "chat")
        plan = reference.RoutePlan(("primary", "backup"), "测试")
        result = reference.run_with_fallback(
            request,
            plan,
            {"primary": fail, "backup": lambda _: "成功"},
        )
        self.assertTrue(result.degraded)
        self.assertEqual(result.model, "backup")
        self.assertEqual(len(result.attempts), 2)

    def test_does_not_hide_non_retryable_error(self) -> None:
        """认证错误不应触发降级。"""

        def fail(_: str) -> str:
            raise reference.AuthenticationError("密钥无效")

        request = reference.TaskRequest("任务", "chat")
        plan = reference.RoutePlan(("primary", "backup"), "测试")
        with self.assertRaises(reference.AuthenticationError):
            reference.run_with_fallback(
                request,
                plan,
                {"primary": fail, "backup": lambda _: "成功"},
            )

    def test_reports_all_failures(self) -> None:
        """候选耗尽时应提供完整失败轨迹。"""

        def fail(_: str) -> str:
            raise reference.RetryableModelError("不可用")

        request = reference.TaskRequest("任务", "chat")
        plan = reference.RoutePlan(("a", "b"), "测试")
        with self.assertRaises(reference.AllModelsFailedError) as context:
            reference.run_with_fallback(request, plan, {"a": fail, "b": fail})
        self.assertEqual(len(context.exception.attempts), 2)

    def test_validates_complete_client_configuration(self) -> None:
        """缺少备用模型客户端时应该在执行前报告配置错误。"""
        request = reference.TaskRequest("任务", "chat")
        plan = reference.RoutePlan(("primary", "backup"), "测试")
        with self.assertRaises(reference.ModelConfigurationError):
            reference.run_with_fallback(
                request,
                plan,
                {"primary": lambda _: "成功"},
            )


if __name__ == "__main__":
    unittest.main()
