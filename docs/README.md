# 文档地图

从根目录 [README.md](../README.md) 开始。它说明项目定位、离线演示、真实运行命令和当前证据边界。

## 建议阅读顺序

1. 运行根 README 中的离线演示，先看到项目当前可交付的行为。
2. 阅读[面试演示讲解稿](interview-demo.md)，把 Policy、测试反馈、diff 和正式结果对应起来。
3. 按需查阅[架构笔记](architecture.md)与[运行产物 schema](run-artifact-schema-v1.md)，理解模块边界和成功判定。
4. 查历史实验或设计过程时，再从本页下方进入专题记录。

## 当前交付

| 需要了解 | 文档 |
|---|---|
| 演示步骤、真实任务和面试追问 | [面试演示讲解稿](interview-demo.md) |
| 当前阶段、验收条件和下一步 | [学习与求职项目计划](agent-harness-learning-plan.md) |
| Agent、Middleware、Backend、Runtime 的边界 | [架构笔记](architecture.md) |
| `run.json` 与正式结果如何判定 | [运行产物 schema](run-artifact-schema-v1.md) |
| 历史对话快照和交接记录 | [交接文档](next-session-handoff.md) |

## 实现说明

- [源码阅读笔记](source-notes.md)
- [Policy 集成](policy-integration.md)
- [命令风险和审批](policy-command-risk.md)
- [Recovery 集成边界](recovery-integration.md)
- [Recovery 失败分类](recovery-classification-priority-v1.md)
- [Checkpoint/Replay](checkpoint-replay-v1.md)
- [用量与文件范围判定](usage-and-scope-v1.md)

## 实验与历史证据

`evals/reports/` 保存正式汇总和历史实验报告，用于追溯结果和回归。浏览时先看报告的任务、时间和限制，避免把单次受控结果外推成总体结论。

- [正式评测矩阵](../evals/reports/formal-evaluation-matrix-v1.md)
- [Recovery 汇总](../evals/reports/recovery-matrix-summary.md)
- [训练任务重复运行记录](../evals/reports/formal-train-recovery-repeat-v1.json)
- [CSV usage 冒烟](usage-smoke-csv-row-v1.md)
- [CSV 缓存 usage 冒烟](cache-usage-real-smoke-v1.md)
- [学习过程长记录](learning-process.md)
- [阶段进度日志](progress.md)

实验细节与设计决策保留在 `docs/` 原位置。当前工作入口以根 README 和项目计划为准。

原始运行目录 `runs/` 被 Git 忽略。历史专题中显示为 `runs/...` 的代码路径仅用于标识本地原始产物，GitHub 页面不会提供这些文件；可复查的汇总报告保存在 `evals/reports/`，可展示的 CSV 历史轨迹保存在 `showcase/csv-recovery/`。
