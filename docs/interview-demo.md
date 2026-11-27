# 面试演示讲解稿

## 30 秒介绍

我做了一个面向代码修复任务的 Agent Harness，基于 Deep Agents 和 LangGraph。它把文件工具、固定测试工具、Policy 和 Recovery 组织成一次可检查的运行：Agent 需要先运行基线测试，修改后再验证；运行结束会记录测试反馈、Policy 决策、文件范围和 diff。我用一条离线命令复放一次真实 CSV 修复案例，让面试官直接看到这条链路。

## 演示命令

```powershell
uv sync --all-groups
uv run python -m evals.showcase
```

这条命令不需要 API Key，也不会调用模型。它在临时目录分别验证原始 fixture 和已记录修复：前者预期两个测试失败，后者预期两个测试通过；随后显示历史真实运行的 trace 摘要与 diff。

## 讲解顺序

1. 原始 `parse_row` 把 `name` 和 `score` 的字段顺序读反，测试反馈中出现尝试把 `Alice` 转为整数的异常。
2. Agent 曾在基线测试前尝试编辑，Policy 因测试门槛拒绝了这次工具调用；文件当时没有被改动。
3. 首次隐藏测试的两个失败指出字段顺序和空格处理问题。Agent 根据反馈修正实现，再运行测试。
4. 最终两个隐藏测试通过，快照检查记录只改了 `row.py`。正式结果同时检查测试状态和文件范围。
5. 这次运行有 8 个带 usage 的模型响应，共观察到 29,277 tokens；真实金额和底层 HTTP 请求数没有记录。

## 能力与证据

| 面试问题 | 项目中的实现或证据 |
|---|---|
| 如何阻止 Agent 过早修改？ | `harness/policy.py` 的基线测试门；历史 run 记录一次测试前的编辑被拒绝 |
| 测试失败后如何继续？ | 固定 `run_tests` 工具把隐藏测试结果交回 Agent；本例中 Agent 自行纠错 |
| 如何避免把“跑完”当作成功？ | 正式判定同时检查运行异常、最终测试证据和允许的文件范围 |
| 如何审查修改？ | `diff.patch` 和 `file_changes` 显示本例只改 `row.py` |
| 如何解释复现和 usage？ | 新运行记录 `reproducibility.v1` 与 `model-usage.v1`，未知字段保留为未知 |

## 证据边界

- 这是一个受控 CSV fixture 上的一次真实模型运行，不能代表总体任务成功率或复杂仓库表现。
- 本例的 Recovery Middleware 自动重试数为 0；Agent 是根据测试反馈自行修复，不能把结果归因于中间件自动重试。
- 展示中的首次和最终测试是在本机临时目录离线复放的；run ID、模型调用数、token usage 和事件来自历史运行记录。
- 项目工具策略和工作区副本不等于操作系统级隔离；本项目当前不声称已验证不可信代码沙箱或独立盲测。
- Provider 账单金额和底层 HTTP 请求数未知，不从 token 数推算。

## 一句话简历描述

基于 Deep Agents / LangGraph 构建代码任务 Agent Harness，集成工具调用 Policy、基线测试门、测试反馈恢复、文件范围审计和结构化运行 Trace；通过真实 CSV 修复案例记录首次 `2 failed`、最终 `2 passed`，且变更限定在 `row.py`。
