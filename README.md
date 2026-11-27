# Agent Harness Lab

一个基于 Deep Agents 和 LangGraph 的 Issue-to-PR Agent Harness 项目，重点展示工具策略、测试反馈恢复和可审查的运行证据。

本项目以 Deep Agents 为参考，逐步实现一个面向真实代码仓库的 Issue-to-PR Agent Harness：

~~~text
Issue
  -> 读取代码
  -> 制定任务计划
  -> 修改文件
  -> 运行测试
  -> 分析失败并恢复
  -> 输出 diff、日志和评测结果
~~~

## 面试演示

在 Windows PowerShell 中运行：

~~~powershell
uv sync --all-groups
uv run python -m evals.showcase
~~~

演示会在临时工作区重跑一次 CSV Recovery 任务的修复前和修复后测试，并显示真实 DeepSeek 运行中的 Policy 决策、文件范围、模型用量和 diff。当前演示只做离线复放，不调用模型，也不需要 API Key。

面试讲解顺序、能力证据和简历描述见 [docs/interview-demo.md](docs/interview-demo.md)。

历史运行记录：首次隐藏测试 `2 failed`，Agent 修复后 `2 passed`，只修改 `row.py`。Policy 曾拒绝一次测试前修改；Agent 随后依据测试反馈自行修复，Recovery Middleware 自动重试为 `0`。该单次样本证明的是这条运行链路，不代表整体成功率。

## 项目展示

| 能力 | 可观察行为 |
|---|---|
| Policy | 工具 allowlist、路径和敏感文件检查、删除保护、工具预算；基线测试前拒绝文件修改 |
| Recovery | 区分测试与工具失败，限制暂时性错误重试，并记录终止和恢复事件 |
| Checkpoint / Replay | 保存运行检查点及事件摘要，支持中断恢复实验 |
| 运行证据 | 保存有版本的 `run.json`、测试记录、文件范围、diff 和可用的模型 usage |

简历描述参考：基于 Deep Agents / LangGraph 实现代码任务 Harness，集成工具调用策略、基线测试门、失败反馈、文件范围审计和结构化运行记录；在一次真实 CSV 修复运行中观察到首次 `2 failed`、最终 `2 passed`，变更限定在 `row.py`。

## 当前进度

核心能力已实现，详细设计、测试与历史实验记录位于 `docs/` 和 `evals/reports/`。近期交付重点是把已有真实运行整理成可直接运行和讲解的演示，而不是继续扩展实验数量。

## 目录结构

~~~text
agent-harness-lab/
├── agent_app/   # Agent 应用入口和任务编排
├── harness/     # Context、Policy、Recovery、Replay 等 Harness 能力
├── evals/       # 任务集、运行器和评测报告
├── tests/       # 单元测试和集成测试
├── docs/        # 架构笔记、实验记录和设计决策
└── pyproject.toml
~~~

## Harness 边界

每个能力都要回答三个问题：

1. 它解决了哪一种 Agent 失败模式？
2. 如何用实验或测试证明它有效？
3. 为什么它应该属于 Harness 层，而不是普通 Tool 层？

完整的阶段复盘和学习过程记录见 [docs/learning-process.md](docs/learning-process.md)。

可以用下面的命令从已有 `runs/` 产物生成评测汇总：

~~~powershell
python -m evals.report --runs-dir runs --output-dir evals/reports
~~~

## 当前实验

Backend 实验位于：

- docs/backend_experiment.py
- docs/backend-experiment-report.md

该实验不依赖模型或 API Key，验证 StateBackend、FilesystemBackend 和 CompositeBackend 的存储、路径和路由行为。

## 运行最小 Baseline

Baseline 通过 DeepSeek 的 OpenAI 兼容接口调用模型。先在 DeepSeek 控制台创建 API Key，并确认账号可以使用要配置的模型。准备 Python 3.11+ 和 uv 后，在仓库根目录运行：

~~~powershell
uv sync --all-groups
Copy-Item .env.example .env
~~~

首次运行前编辑仓库根目录的 .env，填入你自己的 DeepSeek API Key 和模型 ID：

~~~dotenv
DEEPSEEK_API_KEY=your-deepseek-api-key
DEEPSEEK_MODEL=deepseek-flash
DEEPSEEK_BASE_URL=https://api.deepseek.com
~~~

之后每次只需运行：

~~~powershell
uv run agent-harness --task-id calculator-add-floats
~~~

默认 Base URL 使用 DeepSeek 官方 OpenAI 兼容接口。如果你的账号使用代理或兼容网关，请将 DEEPSEEK_BASE_URL 设置为对应地址。`DEEPSEEK_MODEL` 必须填写该账号可用的模型 ID。

本地 .env 已加入 .gitignore，不会被 Git 跟踪。不要把真实 API Key 写进 .env.example 或提交到仓库。

Agent 会把 toy 项目复制到 `runs/<run-id>/workspace/`，在副本中工作。它只能使用 Deep Agents 文件工具和固定的 pytest 工具，不接收任意 shell 命令。每次运行生成 `diff.patch` 和 `run.json`。

Baseline 运行接入了 Policy 和 Recovery Middleware：工具调用必须通过 allowlist，文件路径拒绝路径穿越和敏感文件，删除与未知工具默认拒绝，单次运行最多允许 30 次工具调用；暂时性工具错误会有限重试，参数错误和测试失败会交回 Agent，重复调用会被阻断。策略和恢复事件都会写入 `run.json.events`。这些机制属于工具调用级保护和恢复控制，不提供操作系统级隔离。

默认任务项目位于 examples/tiny_python_project/。10 条可重复任务定义在 evals/tasks.json。本机无 API Key 时仍可运行离线测试：

~~~powershell
uv run pytest
~~~
