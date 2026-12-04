"""3.2 参考实现验收测试。"""

import unittest

import reference


class ReferenceTests(unittest.TestCase):
    """验证参考实现的主要行为。"""

    def test_success_and_default(self) -> None:
        """参考实现应该完成默认值注入和工具执行。"""
        result = reference.invoke_tool(
            reference.build_registry(),
            "search_places",
            {"city": "上海"},
        )
        self.assertEqual(result.arguments["limit"], 3)

    def test_rejects_invalid_arguments(self) -> None:
        """参考实现应该拒绝未知参数和类型错误。"""
        registry = reference.build_registry()
        with self.assertRaises(reference.ToolArgumentError):
            reference.invoke_tool(registry, "search_places", {"city": "上海", "x": 1})
        with self.assertRaises(reference.ToolArgumentError):
            reference.invoke_tool(registry, "search_places", {"city": "上海", "limit": "1"})

    def test_wraps_execution_failure(self) -> None:
        """参考实现应该包装工具函数异常。"""
        with self.assertRaises(reference.ToolExecutionError):
            reference.invoke_tool(reference.build_registry(), "search_places", {"city": "广州"})


if __name__ == "__main__":
    unittest.main()
