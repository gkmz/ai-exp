"""3.2 学习者实现验收测试。"""

import unittest

import mine


class ToolSchemaTests(unittest.TestCase):
    """验证工具白名单和参数 Schema。"""

    def setUp(self) -> None:
        """准备演示工具注册表。"""
        self.registry = mine.build_registry()

    def test_invokes_tool_with_default_value(self) -> None:
        """省略可选参数时应该注入默认值。"""
        result = mine.invoke_tool(self.registry, "search_places", {"city": "上海"})
        self.assertEqual(result.arguments, {"city": "上海", "limit": 3})
        self.assertEqual(result.output, ["外滩", "豫园", "朱家角"])

    def test_invokes_tool_with_explicit_arguments(self) -> None:
        """显式参数应该传给工具函数。"""
        result = mine.invoke_tool(
            self.registry,
            "search_places",
            {"city": "北京", "limit": 1},
        )
        self.assertEqual(result.output, ["故宫"])

    def test_rejects_unknown_tool(self) -> None:
        """工具白名单之外的名称必须被拒绝。"""
        with self.assertRaises(mine.UnknownToolError):
            mine.invoke_tool(self.registry, "delete_file", {"path": "/tmp/a"})

    def test_rejects_missing_required_argument(self) -> None:
        """缺少 city 时不能执行工具。"""
        with self.assertRaises(mine.ToolArgumentError):
            mine.invoke_tool(self.registry, "search_places", {})

    def test_rejects_unknown_argument(self) -> None:
        """Schema 未声明的参数必须被拒绝。"""
        with self.assertRaises(mine.ToolArgumentError):
            mine.invoke_tool(
                self.registry,
                "search_places",
                {"city": "上海", "country": "中国"},
            )

    def test_rejects_wrong_argument_type(self) -> None:
        """参数类型错误时不能调用工具。"""
        with self.assertRaises(mine.ToolArgumentError):
            mine.invoke_tool(
                self.registry,
                "search_places",
                {"city": "上海", "limit": "3"},
            )

    def test_wraps_tool_execution_error(self) -> None:
        """工具函数自身失败时应该统一包装异常。"""
        with self.assertRaises(mine.ToolExecutionError):
            mine.invoke_tool(self.registry, "search_places", {"city": "广州"})


if __name__ == "__main__":
    unittest.main()
