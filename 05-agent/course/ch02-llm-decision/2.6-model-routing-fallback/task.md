# 2.6 模型选择、路由与降级

## 实践目标

实现一个不调用真实 LLM 的模型路由器。它需要先根据任务需求生成候选模型顺序，再在主模型发生**可降级错误**时依次尝试备用模型，并留下完整的尝试轨迹。

本练习只关注运行时策略，不涉及具体厂商 SDK、网络请求、并发或重试退避。

## 你需要完成的功能

在 `mine.py` 中完成两个公开函数：

1. `build_route(request, profiles)`：过滤不满足能力要求的模型，并按任务类型排序。
2. `run_with_fallback(request, plan, clients)`：执行候选模型，在允许降级时切换，并返回执行结果。

已有数据结构和异常类型不要改名，否则测试无法导入。

## 行为规则

### 路由规则

- 需要工具调用时，只保留 `supports_tools=True` 的模型。
- `chat` 任务优先低成本，其次低延迟，再其次高质量。
- `reasoning` 任务优先高质量，其次低成本，再其次低延迟。
- 所有排序最后都用模型名打破平局，保证结果稳定。
- 没有任何模型满足要求时，抛出 `NoAvailableModelError`。

### 降级规则

- 只有 `RetryableModelError` 允许切换到下一个模型。
- 空字符串或纯空白响应视为可降级失败。
- `AuthenticationError` 等非可降级错误必须立即抛出，不能用备用模型掩盖配置问题。
- 路由中的任一模型没有对应客户端时，在执行前抛出 `ModelConfigurationError`。
- 所有候选模型都失败时，抛出 `AllModelsFailedError`，并保留每次失败记录。
- 成功结果需要标明实际使用的模型、尝试轨迹，以及是否发生过降级。

## 验收场景

1. 普通聊天优先选择便宜模型。
2. 推理任务优先选择质量最高的模型。
3. 工具任务过滤掉不支持工具的模型。
4. 主模型超时后，备用模型成功返回。
5. 认证失败时立即停止，不尝试备用模型。
6. 所有模型均发生可降级错误时，返回完整失败轨迹。
7. 空响应会触发降级。

## 渐进式引导

### 第一阶段：理解数据流

<details>
<summary>点击查看架构设计引导</summary>

把流程拆成两个纯粹阶段：

1. `TaskRequest + ModelProfile -> RoutePlan`
2. `RoutePlan + clients -> RunResult`

路由阶段只做能力过滤和排序，不调用模型；执行阶段只服从已经生成的候选顺序。这样策略可以独立测试，也方便以后替换真实客户端。

</details>

### 第二阶段：实现能力过滤与排序

<details>
<summary>点击查看路由实现引导</summary>

先构造 `eligible` 列表。需要工具时检查 `supports_tools`，否则所有模型都可参与。

然后为两种任务分别设计排序键：

- `chat`：`(cost, latency, -quality, name)`
- `reasoning`：`(-quality, cost, latency, name)`

注意 `sorted` 默认升序，因此“高质量优先”需要对质量取负数。

</details>

### 第三阶段：实现降级循环

<details>
<summary>点击查看主流程引导</summary>

按 `plan.candidates` 顺序遍历：

1. 先检查所有候选模型是否都有客户端配置。
2. 从 `clients` 中取得当前候选的调用函数。
3. 调用客户端并检查响应是否为空。
4. 成功时追加一条成功记录并立即返回。
5. 只捕获 `RetryableModelError`，记录失败后继续循环。

不要使用宽泛的 `except Exception`，否则认证错误和程序错误也会被误判为可降级故障。

</details>

### 第四阶段：处理失败与可观测性

<details>
<summary>点击查看错误处理引导</summary>

`degraded` 可以通过“成功模型是否为第一个候选”判断。

全部失败后，把不可变的 `tuple[Attempt, ...]` 传给 `AllModelsFailedError`。异常对象保存轨迹后，调用方仍能回答“试过哪些模型、为什么失败”。

</details>

## 运行方式

```bash
cd ai-exp/05-agent/course/ch02-llm-decision/2.6-model-routing-fallback
python -m unittest -v test_mine.py
python mine.py
```

建议先只阅读 `task.md`、`mine.py` 和 `test_mine.py`。全部测试通过后，再打开 `reference.py` 对比设计差异。

## 完成标准

- `test_mine.py` 全部通过。
- `mine.py` 中没有遗留 TODO 或 `NotImplementedError`。
- 能解释为什么只有部分错误允许触发降级。
- 能解释路由策略与模型执行为什么要分开。
- 完成后再把设计思路、失败处理和对参考实现的比较沉淀到 2.6 笔记。
