"""3.2 工具定义与参数 Schema 参考实现。"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any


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
    parameter_by_name = {parameter.name: parameter for parameter in tool.parameters}
    missing = [
        parameter.name
        for parameter in tool.parameters
        if parameter.required and parameter.name not in raw_arguments
    ]
    if missing:
        raise ToolArgumentError(f"缺少必填参数：{', '.join(missing)}")

    unknown = sorted(set(raw_arguments) - set(parameter_by_name))
    if unknown:
        raise ToolArgumentError(f"未知参数：{', '.join(unknown)}")

    normalized: dict[str, Any] = {}
    for parameter in tool.parameters:
        if parameter.name in raw_arguments:
            value = raw_arguments[parameter.name]
            if type(value) is not parameter.value_type:
                raise ToolArgumentError(
                    f"参数 {parameter.name} 类型错误，需要 {parameter.value_type.__name__}"
                )
            normalized[parameter.name] = value
        elif not parameter.required:
            normalized[parameter.name] = parameter.default

    return normalized


def invoke_tool(
    registry: ToolRegistry,
    tool_name: str,
    raw_arguments: Mapping[str, Any],
) -> ToolCallResult:
    """查找工具、校验参数并执行工具函数。"""
    if tool_name not in registry:
        raise UnknownToolError(f"未知工具：{tool_name}")

    tool = registry[tool_name]
    arguments = validate_arguments(tool, raw_arguments)
    try:
        output = tool.function(**arguments)
    except Exception as error:
        raise ToolExecutionError(f"工具 {tool_name} 执行失败：{error}") from error

    return ToolCallResult(tool_name, arguments, output)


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
    with_default = invoke_tool(registry, "search_places", {"city": "北京", "limit": 1})
    print("带参数：", with_default)
    try:
        invoke_tool(registry, "delete_file", {"path": "/tmp/a"})
    except ToolError as error:
        print("拒绝：", error)


if __name__ == "__main__":
    main()
