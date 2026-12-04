# 3.2 工具定义与参数 Schema

## 学习目标

实现一个最小的工具注册与参数校验层：运行时根据工具 Schema 找到工具，校验模型提交的参数，校验通过后才执行函数。

本节不接入真实 LLM。`main()`、工具定义、调用顺序和演示数据已经提供，你只需要完成核心校验逻辑。

## 需要完成的函数

在 `mine.py` 中完成：

1. `validate_arguments(tool, raw_arguments)`：根据工具 Schema 校验参数并返回规范化字典。
2. `invoke_tool(registry, tool_name, raw_arguments)`：检查工具白名单、校验参数并执行工具。

不要修改已有类型、异常名称和函数签名。

## 业务规则

- 未注册的工具必须抛出 `UnknownToolError`。
- 缺少必填参数必须抛出 `ToolArgumentError`。
- 未知参数必须抛出 `ToolArgumentError`。
- 参数类型错误必须抛出 `ToolArgumentError`。
- 带默认值的参数可以省略，校验结果中应包含默认值。
- 参数校验失败时不得执行工具函数。
- 工具执行函数抛出的业务异常应转换成 `ToolExecutionError`。
- 成功时返回工具函数的结果和规范化后的参数。

## 渐进式引导

### 第一阶段：理解数据边界

<details>
<summary>查看数据结构引导</summary>

`ToolDefinition` 描述工具的公开接口，`ToolParameter` 描述一个参数，`ToolRegistry` 保存白名单工具。模型提交的 `raw_arguments` 是不可信输入，不能直接传入函数。

</details>

### 第二阶段：校验参数

<details>
<summary>查看校验顺序</summary>

建议按以下顺序检查：

1. 是否缺少必填参数；
2. 是否出现 Schema 未声明的参数；
3. 每个值的类型是否匹配；
4. 缺失的可选参数是否补入默认值。

校验成功后返回一个新字典，避免直接修改模型传入的字典。

</details>

### 第三阶段：执行工具

<details>
<summary>查看调用流程</summary>

`invoke_tool()` 的顺序应是：查找工具 → 校验参数 → 执行函数 → 包装结果。工具查找或参数校验失败时，函数绝不能被调用。

</details>

## 运行方式

```bash
cd ai-exp/05-agent/course/ch03-tool-calling/3.2-tool-schema
python -m unittest -v test_mine.py
python mine.py
```

先运行 `python mine.py` 看完整流程，再实现两个函数。完成后查看 `reference.py` 对比。

## 完成标准

- `test_mine.py` 全部通过。
- `main()` 能展示一次成功调用和多种拒绝路径。
- 能解释为什么 Schema 校验必须发生在工具执行之前。
