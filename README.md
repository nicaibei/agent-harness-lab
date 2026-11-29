# Agent Harness Lab

面向 Agent Harness Engineer 和 Agent Engineer 的代码任务运行时项目。项目基于 Deep Agents、LangChain 和 LangGraph，研究 Agent 如何在受控工作区中探索代码、调用测试、处理失败，并留下可以复查的运行证据。

项目重点是 Harness 层的工程能力：

- `PolicyMiddleware` 在工具执行前检查 allowlist、路径、敏感文件、命令风险和调用预算
- 基线测试门要求 Agent 在第一次文件修改前先获得测试反馈
- `RecoveryMiddleware` 对工具失败分类、有限重试并记录终止原因
- runner 保存 `run.v1`、测试记录、事件、文件范围、diff、checkpoint 和模型用量
- formal runner 把原始运行记录与 `formal-result.json` 配对，判定测试、范围和任务结果

一次运行的主要边界如下：

```mermaid
flowchart LR
    Issue --> Agent[Deep Agents / LangGraph Agent]
    Agent -->|工具调用| Policy[Policy Middleware]
    Policy -->|允许| Tools[文件工具与固定测试工具]
    Policy -->|拒绝| Agent
    Tools -->|结果| Agent
    Tools -->|工具失败| Recovery[Recovery Middleware]
    Recovery -->|重试时重新检查| Policy
    Recovery -->|停止或返回结果| Agent
    Tools --> Workspace[临时工作副本]
    Workspace --> Runner[运行事件、测试证据与 diff]
    Runner --> RunArtifact[run.json]
    RunArtifact --> Formal[formal runner]
    Formal --> Verdict[formal-result.json]
    RunArtifact --> Viewer[Trace Viewer]
    Verdict --> Viewer
```

## 从这里开始

需要 Windows PowerShell、Python 3.11–3.13 和 `uv`。安装依赖并运行离线演示：

```powershell
uv sync --all-groups
uv run python -m evals.showcase
```

离线演示不调用模型。它在临时目录复放归档运行 `20261113T051810Z-3e4b0c24` 的 CSV 修复结果，预期从 `2 failed` 到 `2 passed`，并展示历史 Policy 拒绝、`row.py` diff 和正式判定。这是固定历史记录的离线复放，不是新的模型运行。

启动交互式 Viewer：

```powershell
uv run python -m http.server 8765 --bind 127.0.0.1
```

打开 <http://127.0.0.1:8765/showcase/csv-recovery/>。页面默认展示历史摘要。载入本地 `run.json` 可检查完整事件、测试输出和 diff；同时载入匹配的 `formal-result.json` 可查看文件范围和正式判定。文件只在浏览器本地读取。

## 运行真实任务

需要 `.env` 中有可用的 DeepSeek 配置。该命令会产生模型用量：

```powershell
uv run python -m evals.formal_runner --run-model real-recovery-csv-row
```

runner 会在同一个运行目录写入 `run.json` 和 `formal-result.json`，并打印两者路径。最近一次真实运行是 `20261129T073936Z-be0418f4`：首次测试 `2 failed`，最终 `2 passed`，Policy 拒绝了 1 次测试前编辑，只修改 `row.py`，Recovery 自动重试为 `0`，正式结果和文件范围均通过。8 次模型响应共观测到 29,008 tokens，费用和底层 HTTP 请求数未知。该单次受控任务不代表总体成功率或复杂仓库表现。

## 核心入口

```text
agent_app/baseline.py       Baseline Agent 运行入口
harness/policy.py           工具调用 Policy
harness/recovery.py         失败分类和有限 Recovery
harness/checkpoint.py       Checkpoint 与 Replay
evals/real_recovery.py      隐藏测试 Recovery runner
evals/formal_runner.py      正式结果与文件范围判定
evals/showcase.py           离线演示复放
showcase/csv-recovery/      中文 Trace Viewer
tests/                      单元、图级和 runner 回归
```

详细文档入口见 [文档地图](docs/README.md)。面试演示和追问依据见 [面试讲解稿](docs/interview-demo.md)。当前阶段与验收门槛见 [项目计划](docs/agent-harness-learning-plan.md)。

## 范围与证据

当前 Viewer 能展示一条真实运行的原始事件和配对正式判定。历史 CSV 样本中，修复由 Agent 根据测试反馈完成，Recovery Middleware 自动重试为 `0`。项目展示工具调用级 Policy 和工作副本，不声称操作系统级安全隔离。历史评测和失败案例保留在 `evals/reports/`，用于解释设计和回归，不作为当前新实验计划。
