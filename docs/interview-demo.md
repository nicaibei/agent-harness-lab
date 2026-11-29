# 面试演示讲解稿

## 30 秒介绍

我实现了一个面向代码任务的 Agent Harness，基于 Deep Agents 和 LangGraph。重点不是让模型写代码，而是把工具调用约束、基线测试门、测试反馈和运行证据接进同一条执行链。一次真实 CSV 运行中，Policy 拒绝了测试前修改，随后测试从两项失败到两项通过；完整运行产物保留了策略事件、测试输出和 diff，面试时可以从运行记录追到 Middleware 和回归测试。

## 浏览运行记录

```powershell
uv sync --all-groups
uv run python -m http.server 8765 --bind 127.0.0.1
```

打开 `http://127.0.0.1:8765/showcase/csv-recovery/`。页面以中文展示历史时间线、策略事件和已记录的代码差异，不请求模型。

默认历史样本的 run ID 是 `20261113T051810Z-3e4b0c24`。最新一次真实运行是 `20261129T073936Z-be0418f4`，二者是不同运行。要演示最新产物，在页面载入该运行目录中的 `run.json` 和 `formal-result.json`。

默认内容是历史运行摘要。要查看真实运行，点击“载入运行记录”并同时选择 `run.json` 与配对的 `formal-result.json`；文件在浏览器本地解析，不会上传。

## 离线重跑测试

```powershell
uv run python -m evals.showcase
```

该命令在临时目录重跑原始 fixture 和已记录修复：前者应有两个失败，后者应有两个通过。它不需要 API Key，也不会调用模型。

## 运行一次真实任务

准备 `.env` 中的 DeepSeek 配置后，在一个终端运行：

```powershell
uv run python -m evals.formal_runner --run-model real-recovery-csv-row
```

runner 会在本次运行目录生成并打印 `run.json` 与 `formal-result.json` 路径。Viewer 载入配对文件后，会显示完整事件、测试输出、artifact 内嵌 diff、文件范围判定和正式任务结果。

这条命令会调用模型。它请求一次 CSV Agent 任务，不代表只产生一次供应商请求。当前最新运行观测到 8 次模型响应和 29,008 tokens。更早的归档运行观测到 8 次 / 29,277 tokens 和 6 次 / 22,832 tokens；这些只是各次运行的记录，不是未来调用的硬上限。底层 HTTP 请求数和真实账单未知，工具调用预算 30 次也不等于模型请求次数上限。按账户当前价格评估后再运行。

## 讲解顺序

1. 原始 `parse_row` 把 `name` 和 `score` 的字段顺序读反，测试反馈中出现尝试把 `Alice` 转为整数的异常。
2. Agent 曾在基线测试前尝试编辑，Policy 因测试门槛拒绝了这次工具调用；文件当时没有被改动。
3. 首次隐藏测试的两个失败指出字段顺序和空格处理问题。Agent 根据反馈修正实现，再运行测试。
4. 最终两个隐藏测试通过，快照检查记录只改了 `row.py`。正式结果同时检查测试状态和文件范围。
5. 静态 Viewer 中的归档运行有 8 个带 usage 的模型响应，共观察到 29,277 tokens；最新真实运行观察到 29,008 tokens。上述运行的真实金额和底层 HTTP 请求数均未记录。

## 能力与证据

| 面试问题 | 项目中的实现或证据 |
|---|---|
| 如何阻止 Agent 过早修改？ | `harness/policy.py` 的基线测试门；历史 run 记录一次测试前的编辑被拒绝 |
| 测试失败后如何继续？ | 固定 `run_tests` 工具把隐藏测试结果交回 Agent；本例中 Agent 自行纠错 |
| 如何避免把“跑完”当作成功？ | 正式判定同时检查运行异常、最终测试证据和允许的文件范围 |
| 如何审查修改？ | `diff.patch` 和 `file_changes` 显示本例只改 `row.py` |
| 如何解释复现和 usage？ | 新运行记录 `reproducibility.v1` 与 `model-usage.v1`，未知字段保留为未知 |

## 面试追问

| 追问 | 展示与回答依据 |
|---|---|
| Policy 为什么能阻止测试前编辑？ | `PolicyMiddleware.wrap_tool_call` 在基线测试门命中时直接返回拒绝结果，不调用下游 handler；`tests/test_policy.py::test_baseline_test_gate_blocks_mutations_until_tests_run` 检查 handler 未执行。 |
| 为什么不只把“先测试”写进 Prompt？ | Prompt 是 Agent 的指令，Middleware 是工具调用边界；模型发出不合规调用时，Policy 仍在执行前作出拒绝。 |
| 什么能证明本次任务成功？ | CSV 案例的正式结果同时检查运行结束、最终测试和文件范围；`completed` 本身只代表运行器正常结束。 |
| CSV 案例里的修复是 Recovery 自动完成的吗？ | 不是。该记录的 Recovery Middleware 重试数为 0；Agent 读取测试失败结果后自行修改。 |
| 这个工作区是安全沙箱吗？ | 不是操作系统级隔离。项目展示的是工具调用策略和工作区副本边界，不声称可安全执行任意不可信代码。 |

回答时先指出实现位置，再打开对应事件和测试；运行结果只证明这次受控任务，不把它说成整体成功率。

## 证据边界

- 这是一个受控 CSV fixture 上的一次真实模型运行，不能代表总体任务成功率或复杂仓库表现。
- 本例的 Recovery Middleware 自动重试数为 0；Agent 是根据测试反馈自行修复，不能把结果归因于中间件自动重试。
- 展示中的首次和最终测试是在本机临时目录离线复放的；run ID、模型调用数、token usage 和事件来自历史运行记录。
- 项目工具策略和工作区副本不等于操作系统级隔离；本项目当前不声称已验证不可信代码沙箱或独立盲测。
- Provider 账单金额和底层 HTTP 请求数未知，不从 token 数推算。

## 一句话简历描述

基于 Deep Agents / LangGraph 实现代码任务 Harness，以 Middleware 执行工具 allowlist、基线测试门和调用预算，并写入结构化运行 Trace；一次真实 CSV 运行中，Policy 拒绝 1 次测试前编辑，测试由 `2 failed` 到 `2 passed`，变更仅记录在 `row.py`（Recovery 自动重试 0 次）。
