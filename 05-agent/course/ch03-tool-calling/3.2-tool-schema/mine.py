"""3.2 工具定义与参数 Schema：学习者实现文件。"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal


class ToolError(Exception):
    """工具调用相关异常的基类。"""


class UnknownToolError(ToolError):
    """请求的工具不在白名单中。"""


class ToolArgumentError(ToolError):
    """工具参数不符合 Schema。"""


class ToolExecutionError(ToolError):
    """工具函数执行失败。"""


@dataclass(frozen=True)
class ToolParameter:
    """描述一个工具参数的名称、类型和默认值。"""

    name: str
    value_type: type
    required: bool = True
    default: Any = None


ToolFunction = Callable[..., Any]


@dataclass(frozen=True)
class ToolDefinition:
    """描述一个可被运行时调用的工具。"""

    name: str
    description: str
    parameters: tuple[ToolParameter, ...]
    function: ToolFunction


@dataclass(frozen=True)
class ToolCallResult:
    """保存工具名称、规范化参数和执行结果。"""

    tool_name: str
    arguments: dict[str, Any]
    output: Any


ToolRegistry = Mapping[str, ToolDefinition]


def validate_arguments(
    tool: ToolDefinition,
    raw_arguments: Mapping[str, Any],
) -> dict[str, Any]:
    """根据工具 Schema 校验参数，并返回规范化参数字典。"""
    # TODO: 检查必填参数、未知参数、类型和默认值。
    raise NotImplementedError


def invoke_tool(
    registry: ToolRegistry,
    tool_name: str,
    raw_arguments: Mapping[str, Any],
) -> ToolCallResult:
    """查找工具、校验参数并执行工具函数。"""
    # TODO: 按查找、校验、执行、包装结果的顺序串起流程。
    raise NotImplementedError


def search_places(city: str, limit: int = 3) -> list[str]:
    """返回城市中的模拟景点列表。"""
    places = {
        "上海": ["外滩", "豫园", "朱家角"],
        "北京": ["故宫", "颐和园", "长城"],
    }
    if city not in places:
        raise ValueError(f"没有找到城市：{city}")
    return places[city][:limit]


def build_registry() -> dict[str, ToolDefinition]:
    """构造演示所需的工具白名单。"""
    return {
        "search_places": ToolDefinition(
            name="search_places",
            description="搜索城市景点",
            parameters=(
                ToolParameter("city", str),
                ToolParameter("limit", int, required=False, default=3),
            ),
            function=search_places,
        )
    }


def main() -> None:
    """演示成功调用、默认值和拒绝未知工具。"""
    registry = build_registry()
    success = invoke_tool(registry, "search_places", {"city": "上海"})
    print("成功：", success)

    with_default = invoke_tool(
        registry,
        "search_places",
        {"city": "北京", "limit": 1},
    )
    print("带参数：", with_default)

    try:
        invoke_tool(registry, "delete_file", {"path": "/tmp/a"})
    except ToolError as error:
        print("拒绝：", error)


if __name__ == "__main__":
    main()
