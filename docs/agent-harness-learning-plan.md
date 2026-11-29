# Agent Harness 工程师学习与求职项目计划 v2

> 更新时间：2026-11-29
> 当前执行版本：v2
> 目标周期：2026-11-08 至 2027-04-15
> 求职方向：Agent Harness Engineer、Agent Engineer、Agent Platform Engineer、AI Infrastructure Engineer、LLM Runtime Engineer
> 旗舰项目：Agent Harness Lab——面向代码任务的可观测、可恢复、可评测 Issue-to-PR Agent Harness

## 当前定位

这个项目的目标不是证明“模型能修改代码”，而是证明我能设计和验证 Agent Runtime 的控制层。

系统接收结构化 Issue，在临时工作副本中完成代码探索、文件修改、测试运行、失败恢复和结果交付。Harness 通过工具调用 Policy、Recovery 和运行记录控制 Agent 的行为边界与证据链；工作副本不提供操作系统级隔离：

    Issue
      ↓
    Agent 生成工具调用
      ↓
    Policy 检查与预算控制
      ↓
    工具访问临时工作副本或运行测试
      ↓
    测试反馈回到 Agent；工具失败按策略交给 Recovery
      ↓
    Checkpoint、Interrupt、Resume 与结构化证据
      ↓
    Diff、Trace、正式判定和任务总结

最终要能回答：

> 当 Agent 不可靠、工具失败、任务被中断或操作存在风险时，系统如何继续运行、停止运行、恢复运行，并证明最后的结果确实正确？

## 当前基线

| 交付 | 当前状态 | 查看位置 |
|---|---|---|
| Harness 核心 | 阶段 B 已完成有界验收，包含 Policy、Recovery、Checkpoint/Replay 和 `run.v1` 证据校验 | `harness/`、`agent_app/`、[阶段审计](#阶段审计记录) |
| 离线演示 | 已完成，可无模型复放一条归档 CSV 运行并重跑前后测试 | [根目录 README](../README.md)、`uv run python -m evals.showcase` |
| Trace Viewer | 已支持固定历史摘要和本地载入 `run.v1` 与配对正式结果 | [面试演示讲解稿](interview-demo.md)、`showcase/csv-recovery/` |
| 真实运行 | 已完成一次可从 Windows CLI 启动的 `real-recovery-csv-row` 任务 | [阶段 D 记录](#阶段-d-live-run-工程化) |
| 实验资料 | 旧报告和失败案例保留作历史证据与回归依据，不构成当前待扩展矩阵 | [文档地图](README.md)、`evals/reports/` |

当前最适合讲解的一次真实运行是 `20261129T073936Z-be0418f4`：首次测试 `2 failed`，最终测试 `2 passed`，仅修改 `row.py`；Policy 拒绝 1 次测试前编辑，Recovery Middleware 自动重试为 0。8 次模型响应观察到 29,008 tokens，费用和底层 HTTP 请求数未知。该单次受控样本不代表总体成功率。

## 面向简历的五条能力主线

1. **Agent Runtime 理解**：解释 LangGraph Runtime、LangChain Agent 与 Deep Agents Harness 的边界和调用链。
2. **工具调用控制**：通过 Middleware 检查工具 allowlist、路径、敏感文件、调用顺序和预算。
3. **失败反馈与恢复**：区分测试结果与工具失败，展示有限重试、循环检测和明确停止原因。
4. **运行可观测与结果判定**：保留结构化事件、测试证据、diff、文件范围和正式判定。
5. **工程交付与讲解**：从 Windows 命令启动离线演示或真实任务，并用单次运行回答实现边界和证据限制。

## v2 阶段总览

| 阶段 | 核心问题 | 状态与交付 |
|---|---|---|
| A. 重新基线与源码补课 | 是否理解底层 Runtime？ | 已完成：架构图、调用链和源码笔记 |
| B. Harness 可靠性加固 | 能否保留可信的运行证据？ | 已完成：Policy/Recovery 边界、run.v1 校验、异常产物保存和回归 |
| C. 可展示交付 | 面试官能否快速看到系统行为？ | 基础交付完成：离线复放、历史摘要和本地载入完整 `run.v1` |
| D. Live Run 工程化 | 能否从 Windows 环境运行并解释一个真实任务？ | 已完成：真实 `csv-row` 运行生成配对产物，并通过 Viewer 核对 Policy、测试、范围和正式判定 |
| E. 受控 Harness 优化 | 某项改动是否改善明确目标？ | 暂缓：先有清楚假设和可复用演示，再决定是否优化 |
| F. 求职交付 | 能否让面试官复现并理解项目？ | 当前阶段：README、文档地图、架构图、演示和岗位定制简历材料 |

当前执行顺序（2026-11-29）：阶段 A/B 已完成，阶段 C 的展示交付和阶段 D 的一次真实运行验收已完成。本轮整理了 README、文档地图、阶段状态和历史引用。当前仍在阶段 F，下一项是把同一条真实运行整理成 Harness 岗与 Agent 开发岗两种简历表述，并准备面试追问依据。Windows 全量测试中的慢速或超时 evaluator 子进程单独记录，不据此改动 Harness 核心。近期不扩展评测矩阵、holdout、Docker 或沙箱研究。

## 阶段审计记录

阶段 A（源码补课）和阶段 B（Harness 可靠性加固）已完成。下面保留阶段 B 的验收记录和证据边界，作为实现审查资料，不是当前待办清单。

#### 阶段 B 交付核查（2026-11-15，2026-11-26 收尾）

| 交付 | 核查结果 | 证据与缺口 |
|---|---|---|
| 依赖缺失或版本冲突 fixture | 已有受控实现与离线回归 | 缺失、固定单包版本冲突和受限准备均有测试；不外推到传递依赖或通用版本求解。 |
| 失败分类 | 达到最低验收，范围有限 | 已有测试的类别包括业务测试结果、工具/参数错误、Policy、预算、临时错误、环境、依赖冲突与 evaluator；测试结果层的 `failure_class=test` 与 Recovery 的停止动作类别 `tool_error` 有意分开。Harness 主存储失效没有可靠的同目录归因路径，文本启发式和并发场景未覆盖。 |
| 运行产物 schema | 达到 run.v1 写入校验 | writer 校验必需字段、核心类型及 event/replay envelope；场景可选字段没有完整 JSON Schema，也不验证所有业务语义。legacy 记录不迁移。 |
| 运行可复现信息 | 部分满足并记录未知项 | 新运行记录 Git HEAD、tracked diff 哈希、未跟踪文件清单哈希、任务/初始 workspace/evaluator 指纹、模型标识及测试命令。哈希不能还原内容；依赖完整快照、provider 模型版本和默认采样参数仍未知。 |
| 异常与部分输出 | 覆盖 runner 可恢复的异常边界 | 两个 runner 会保存图初始化、workspace 复制、工作区快照和 checkpoint 摘要异常；坏测试记录保留顺序并阻止成功误判；sidecar 写失败记录于 run.json。run.json 主文件系统本身失效时无法由同一存储报告；环境预检发生于 run_id 创建前也不会生成运行产物。 |
| Recovery 与 Policy | 已覆盖当前顺序调用场景 | Baseline 和 Recovery runner 均使用 `[recovery, policy]`；真实 Agent 图离线覆盖每次重试的预算检查、禁止工具及两种超时形式，另有有限重试和重复调用限制测试。并发和其他 Middleware 组合未验证，参见 `docs/recovery-integration.md`。 |

阶段 B 收尾前的专项回归 `101 passed`。当时曾用离线记录发现末条测试记录损坏时可能沿用之前的通过结果。该问题已在阶段 B 收尾中修复，后续 writer 校验、测试证据完整性和 formal 判定记录见下文。没有调用模型。

后续已修复测试记录完整性：Baseline 与 Recovery 保留原始测试顺序，新增 `test_evidence_status`；formal 对不完整或矛盾的测试证据输出 `task_success=null`。Baseline 汇总单独统计证据不完整，历史报告未重算。

Baseline 原 Middleware 顺序曾使自动重试跳过第二次 Policy 预算检查，现已与 Recovery runner 统一为 `[recovery, policy]`；离线 Agent 图覆盖预算耗尽、预算允许、禁止工具、超时返回和超时异常。证据只覆盖顺序调用，不外推到并发。

#### 阶段 B 收尾结论（2026-11-26）

本阶段通过标准是至少五类失败有稳定分类，且每类有离线回归或明确证据边界；该最低标准已达到。`run.v1` 写入校验和异常/部分证据路径已补齐；两个 runner 均通过真实 Agent 图或 runner 集成测试验证上述 Policy、异常和快照边界。测试证据缺失时 formal 不会报成功。现有离线依赖实验覆盖缺失、受控停止、批准准备及单包精确版本冲突。

剩余限制已明确记录：业务 test 与 Recovery action category 是不同层级；文本分类仍有限；无法在主运行存储失效时同目录保存报告；preflight 配置失败发生在 run_id 创建前；provider 模型版本/默认采样参数、全部环境依赖和文件哈希对应的原文不能完全复现；并发 middleware 未验证。该结论是阶段 B 的有界收尾，不代表系统达到生产级可靠性或隔离。

本轮收尾专项回归 `80 passed`，最终全量离线回归 `185 passed`。本阶段无真实模型调用、未回填或重写历史报告。阶段 C/D 使用现有历史案例和冻结的 Harness 完成交付；现有 v1 holdout 只作历史回归，不称为盲测。

## 从实验走向工程竞争力

### 阶段 C：可展示交付

本阶段已完成基础交付：

- 一条命令运行离线演示，不要求 API Key；
- 输出修复前失败、Policy 决策、修复后通过、文件范围和真实 diff；
- README 先说明项目解决什么问题、如何演示、实际证据与限制；
- 把历史真实模型运行和本次离线复放分开标记；
- 保留可直接说明的真实案例，避免把一次运行包装成总体成功率或自动 Recovery 提升。

演示成功标准：从项目环境运行 `python -m evals.showcase`，看到 `2 failed → 2 passed`、Policy 的测试前修改拒绝、`row.py` diff 和 `task_success=true`；运行期间模型调用数为 0。当前 demo 已达到该标准。

阶段 C 目前已提供从本地文件载入完整 `run.v1` 的 Viewer。它补足了静态历史摘要无法显示完整事件的问题，但载入历史文件本身不算一次新的实时运行。

后续要加新任务、统计或运行环境，必须先说明它如何改善面试展示或支持一个具体工程决策；否则沿用现有证据，不扩展工作量。

holdout v1 已有历史暴露，保留为历史回归。只有将来需要声称独立盲测泛化时才设计 v2；只有需要声称操作系统隔离时才投入验证相应隔离机制。

### 阶段 D：Live Run 工程化

已完成一次 `real-recovery-csv-row` 真实任务。run ID 为 `20261129T073936Z-be0418f4`，正式产物和 `run.json` 配对保存于主仓库 `runs/recovery/`。首次测试 `2 failed`，最终测试 `2 passed`，仅修改 `row.py`，正式判定及文件范围均通过。Policy 拒绝 1 次测试前编辑，Recovery 自动重试为 0。8 次模型响应共观测到 29,008 tokens，实际费用和底层 HTTP 请求数未知。该运行是单个受控样本，不据此更新成功率。

### 阶段 E：受控 Harness 优化

暂缓自动调参。启动前要有明确、可讲解的假设，说明要改善哪一种行为、怎样观察改善、成本上限及回滚条件。历史 Recovery 与 Policy 回归可作为保护检查，但不把已暴露任务称为 blind holdout。

### 阶段 F：求职交付

项目首页、文档地图、架构图、离线演示和一次真实运行已有可审查版本。当前待完成的是 Harness 岗与 Agent 开发岗的简历表述和面试问答；每条主张都要指向对应实现、回归测试或具体运行记录。只有这些材料暴露出明确能力缺口时，才据此规划项目升级。

## 求职交付和硬性约束

简历项目的近期交付应包含：清晰 README、一条命令可运行的演示、架构图或调用链、可审查的真实运行样本、失败案例和对证据限制的准确说明。Docker、额外 holdout 和上游贡献不作为这一步的前置条件。

准备四个面试案例：

1. 为什么 Policy 不能只依赖 Prompt；
2. 为什么最终测试通过比 completed=true 更重要；
3. 一次 Recovery 失败以及如何区分模型、环境和 Harness 根因；
4. 一次消融实验如何证明跨文件任务不能只看 diff。

约束：

- 没有稳定 Baseline、任务集和隐藏测试之前，不做自动优化；
- 不把配置、导入、依赖和业务逻辑错误混在一个 fixture 中；
- 不把基础设施失败计入模型代码失败；
- 不用 diff 单独判定成功；
- 每个新模块必须有失败案例、测试和文档；
- 每次实验保存代码版本、配置、结果摘要和原始运行产物；
- 没有证据支持的指标不进入简历；
- 暂不扩展复杂 Web UI 和多 Agent。

## 当前待办

- [x] 整理 README 与文档地图，提供离线演示、Viewer、真实运行和证据边界入口。
- [x] 在 README 加入 Runtime、Policy/Recovery、工具、运行产物和 Viewer 的架构图。
- [ ] 分别整理 Harness 岗与 Agent 开发岗的简历描述，并逐条链接实现和证据。
- [ ] 需要声明全量测试状态前，单独定位 Windows evaluator 子进程慢速或超时问题；未完成前不报告全量通过。

## 项目最终表达

> 我不仅会调用模型构建 Agent，还能设计 Agent 的运行时控制、权限边界、故障恢复、状态管理和评测系统，并用可复现实验证明这些机制在什么条件下改善了可靠性、可运营性和工程可用性。

---

## 附录：原始计划草案

以下原始章节保留作历史参考。后续执行以本页 v2 的阶段、时间、验收标准和约束为准。


## 1. 总目标

基于 Deep Agents 和 LangGraph，构建一个可以处理真实代码 Issue 的 Agent Harness。系统能够分析任务、读取代码、修改文件、运行测试、处理失败、生成 diff，并提供权限控制、人工审批、断点恢复、Replay、Trace 和评测能力。

最终成果不是一个简单的聊天机器人，而是一套能够证明以下能力的工程系统：

- 理解 Agent Runtime、Middleware、Backend 和状态管理；
- 设计长任务 Agent 的上下文、权限、恢复和成本控制；
- 构建可复现的 Agent 评测集和实验流程；
- 用真实数据证明 Harness 对成功率、稳定性、安全性和成本的影响；
- 能够阅读、扩展并向开源 Agent 项目贡献代码。

## 2. 项目定位

### 2.1 核心场景

用户提交一个 GitHub Issue 或结构化任务，Agent 在隔离工作区中完成：

```text
Issue
  ↓
任务理解与计划
  ↓
代码仓库分析
  ↓
文件修改
  ↓
测试运行
  ↓
失败诊断与恢复
  ↓
权限检查与人工审批
  ↓
Checkpoint / Replay / Trace
  ↓
Diff、测试报告和任务总结
```

### 2.2 Harness 的核心模块

第一版只实现三个核心模块，避免范围失控：

1. **Policy Middleware**：文件白名单、命令风险分级、审批和预算限制。
2. **Recovery Middleware**：失败分类、重试、替代策略和循环检测。
3. **Checkpoint/Replay**：事件记录、任务中断、恢复和历史重放。

Deep Agents 已经提供的上下文压缩、文件化输出和子 Agent 能力先作为底座使用，理解问题后再做增强。

## 3. 时间规划总览

| 阶段 | 时间 | 主要目标 | 关键产出 |
|---|---|---|---|
| 阶段 0 | 2026-11-02 至 2026-11-15 | 理解 Deep Agents Harness | 架构图、调用链图、源码笔记、最小实验 |
| 阶段 1 | 2026-11-16 至 2026-11-30 | 建立 Baseline Agent | 可运行 Agent、10 个任务、运行日志 |
| 阶段 2 | 2026-12-01 至 2027-01-15 | 实现三个 Harness 模块 | Policy、Recovery、Checkpoint/Replay |
| 阶段 3 | 2027-01-16 至 2027-02-15 | 建立正式评测 | 30-50 个任务、指标、Baseline 对比 |
| 阶段 4 | 2027-02-16 至 2027-03-15 | 实现 Harness 自动优化 | train/holdout、三轮优化实验 |
| 阶段 5 | 2027-03-16 至 2027-04-15 | 产品化和求职准备 | CLI、API、演示、报告、简历材料 |

## 4. 阶段 0：理解 Deep Agents

**时间：2026-11-02 至 2026-11-15**

### 学习顺序

1. `libs/ARCHITECTURE.md`
2. `libs/deepagents/deepagents/graph.py`
3. `libs/deepagents/deepagents/middleware/filesystem.py`
4. `libs/deepagents/deepagents/middleware/subagents.py`
5. `libs/deepagents/deepagents/middleware/summarization.py`
6. `libs/deepagents/deepagents/middleware/permissions.py`
7. `libs/deepagents/deepagents/backends/`
8. `examples/better-harness/README.md`
9. `libs/deepagents/tests/unit_tests/`

### 必须回答的问题

- `create_deep_agent()` 如何组装模型、工具、Middleware 和 Backend？
- Deep Agents 与 LangChain Agent、LangGraph Runtime 的边界是什么？
- Tool 和 Middleware 的职责有什么区别？
- Middleware 在模型调用和工具调用的哪些阶段运行？
- 文件读写最终由哪个 Backend 执行？
- 主 Agent 和 Subagent 如何隔离上下文和状态？
- 消息历史什么时候压缩或 offload？
- Checkpoint、Interrupt 和 Resume 如何配合？
- 权限控制为什么不能只依赖 Prompt？

### 阶段产出

- `docs/architecture.md`：三层架构和运行链路；
- `docs/source-notes.md`：源码阅读笔记；
- 一张 `create_deep_agent()` 调用链图；
- 一个最小实验：读取文件、修改文件、运行测试；
- 一份 Agent Run 事件日志；
- 一次上游 Issue 或测试的阅读记录。

### 阶段验收

能够不看资料解释一次请求从用户输入到最终响应的完整路径，并说明每个 Harness 能力放在 Middleware、Backend 或 Runtime 的原因。

## 5. 阶段 1：建立 Baseline Agent

**时间：2026-11-16 至 2026-11-30**

### 项目仓库

建立独立仓库：`agent-harness-lab`。

Deep Agents 原仓库保留为上游学习代码，个人项目只依赖它，不把整个上游仓库改成个人项目。

建议结构：

```text
agent-harness-lab/
├── agent_app/
├── harness/
├── evals/
├── docs/
├── tests/
├── pyproject.toml
└── README.md
```

### Baseline 功能

- 接收结构化 Issue；
- 读取代码文件；
- 修改文件；
- 执行项目测试；
- 生成 Git diff；
- 保存结构化运行日志；
- 返回成功、失败和失败原因。

### 第一批任务

准备 10 个小型 Python Issue：

- 3 个单文件 Bug；
- 2 个跨文件修改；
- 2 个需要补充测试；
- 2 个测试失败后修复；
- 1 个权限或危险命令场景。

### 阶段验收

- 至少 5 个任务可以重复运行；
- 至少 3 个任务成功完成；
- 每个任务都有结构化结果；
- 运行日志能够还原主要工具调用；
- README 能说明启动、运行和评测方式。

## 6. 阶段 2：实现 Harness 核心能力

**时间：2026-12-01 至 2027-01-15**

### 6.1 Policy Middleware

实现：

- 工作区路径白名单；
- 禁止访问工作区之外的文件；
- Shell 命令风险等级；
- 高风险命令人工审批；
- 单任务最大步数、时间和预算；
- 拒绝策略的结构化日志。

测试场景：

- 访问工作区外文件；
- 删除命令；
- 安装依赖命令；
- 超出预算；
- 审批拒绝后继续任务。

### 6.2 Recovery Middleware

实现：

- 工具错误分类；
- 可重试错误和不可重试错误判断；
- 指数退避或有限重试；
- 测试失败后的修复提示；
- 替代工具或替代策略；
- 重复操作和循环检测；
- 最大恢复次数。

测试场景：

- 命令返回非零退出码；
- 文件路径错误；
- 测试失败；
- 相同工具调用重复出现；
- 重试次数耗尽。

### 6.3 Checkpoint 和 Replay

实现：

- 每一步事件记录；
- 工具输入和输出摘要；
- 当前任务状态保存；
- 中断后恢复；
- 历史运行重放；
- 两次运行的事件差异对比。

### 阶段验收

- 三个模块分别有单元测试；
- 至少 5 个故障场景可以被检测或恢复；
- 能演示一次危险操作被拒绝；
- 能从中断状态继续任务；
- 能 Replay 一次完整运行；
- 完成一份架构设计文档。

### 上游贡献

12 月开始关注 Deep Agents 的 Issue 和测试，优先尝试：

- 文档修正；
- 测试补充；
- Windows 兼容性修复；
- 小型 Bug 修复。

不要在没有理解现有设计前修改核心公共 API。

## 7. 阶段 3：建立正式评测系统

**时间：2027-01-16 至 2027-02-15**

### 评测集

先准备 30-50 个任务，再根据执行成本扩展到 50-100 个。分组如下：

- `train`：允许用于 Prompt 和 Harness 优化；
- `holdout`：只用于最终验证；
- `security`：路径、命令和权限测试；
- `recovery`：测试失败、工具失败和中断；
- `long_context`：长输出、跨文件和复杂任务。

### 指标

- 任务成功率；
- 测试通过率；
- 工具调用次数；
- 平均和 P95 运行时间；
- Token 和成本；
- 自动恢复成功率；
- 人工介入率；
- 权限违规率；
- 无效修改率；
- Replay 可复现率。

### 对比实验

至少运行三个版本：

1. 原始 Baseline Agent；
2. 加入 Policy、Recovery、Checkpoint/Replay 的 Agent；
3. 经过优化的 Harness Agent。

不能提前编造结果。所有提升数字都必须来自固定任务集和可复现实验。

### 阶段验收

- 评测任务可重复运行；
- train 和 holdout 严格分离；
- 报告中包含失败案例，而不只展示成功案例；
- 能解释每个指标的定义和局限；
- 完成第一版评测报告。

## 8. 阶段 4：Harness 自动优化

**时间：2027-02-16 至 2027-03-15**

参考 `examples/better-harness` 实现外层优化 Agent：

```text
读取 train 失败案例
  ↓
分析失败原因
  ↓
生成候选 Prompt / Tool / Middleware 修改
  ↓
运行 train
  ↓
指标改善则保留，否则丢弃
  ↓
使用 holdout 验证
```

第一版只允许修改：

- system prompt；
- 工具描述；
- 规划模板；
- 少量 Middleware 参数。

暂时不允许外层 Agent 任意修改整个代码库，避免无法分析因果关系。

### 阶段验收

- 至少 3 轮候选优化；
- 每轮保存候选 diff、指标和保留/丢弃原因；
- holdout 没有被用于训练决策；
- 至少展示一个优化前后的失败案例；
- 安全测试没有因优化而退化。

## 9. 阶段 5：产品化和求职材料

**时间：2027-03-16 至 2027-04-15**

### 工程交付

- 稳定 CLI；
- 简单 API；
- 统一事件和 Trace 格式；
- Docker 启动方式；
- GitHub Actions；
- 基础配置和错误提示；
- 中英文 README；
- 运行示例和故障排查文档。

### 展示材料

- 一张系统架构图；
- 一张 Agent Run 流程图；
- 一份评测报告；
- 一份失败案例分析；
- 一份安全设计文档；
- 一个 3 分钟演示视频；
- 一份项目答辩稿；
- 一段英文项目介绍。

### 简历表达

最终简历描述必须使用真实数据，格式可以参考：

> 基于 Deep Agents 和 LangGraph 构建可恢复的 Issue-to-PR Agent Harness，设计 Policy、Recovery、Checkpoint/Replay Middleware，并建立包含 train/holdout/security 集的代码任务评测系统；通过可复现实验验证 Harness 对任务成功率、工具调用效率和故障恢复能力的影响。

## 10. 每周执行节奏

建议每周投入 25-30 个有效小时，不要求每天固定时长。

| 时间 | 任务 |
|---|---|
| 周一 | 阅读源码、明确本周一个问题 |
| 周二 | 设计接口和实验 |
| 周三 | 编码核心功能 |
| 周四 | 补测试和处理失败 |
| 周五 | 跑评测、分析数据 |
| 周六 | 写文档、整理 GitHub、做面试题 |
| 周日 | 复盘、提交 Git、安排下周 |

每周必须更新：

```text
docs/progress.md
docs/decisions/
evals/reports/
```

每周记录四件事：

- 本周完成了什么；
- 哪些任务失败；
- 失败的根因是什么；
- 下周只解决哪一个主要问题。

## 11. 并行能力线

### Python 和工程基础

- 异步编程和并发控制；
- 类型系统和数据模型；
- pytest、mock 和集成测试；
- 包管理和项目发布；
- Git、Docker 和 CI；
- 队列、超时、重试和资源限制；
- 文件权限、进程隔离和沙箱。

### Agent Runtime

- LangGraph State；
- Checkpoint；
- Interrupt 和 Resume；
- Streaming；
- Middleware 生命周期；
- Tool Calling；
- Subagent 上下文隔离；
- 长上下文和消息压缩。

### 评测和研究能力

- 任务集设计；
- train/holdout 划分；
- 失败分类；
- 成本和延迟统计；
- 消融实验；
- 可复现运行；
- 评测结果的局限性分析。

### 面试准备

从 2027 年 1 月开始，每周至少完成：

- 1 道 Python 编程题；
- 1 个 Agent 系统设计问题；
- 1 个项目模块的口头讲解；
- 1 次失败案例复盘。

2027 年 3 月开始准备针对字节、小米及其他大厂的项目介绍、系统设计和行为面试。

## 12. 硬性约束

- 2027 年 1 月前不做复杂 Web UI；
- 没有稳定 Baseline 和评测集之前不做自动优化；
- 没有稳定单 Agent 之前不扩展复杂多 Agent；
- 不把整个 Deep Agents 上游仓库改成个人项目；
- 不使用没有实验依据的指标；
- 不同时维护多个主项目；
- 每个新模块必须有失败案例和测试；
- 每次实验必须保存配置、代码版本和结果摘要；
- 任何 API 或安全策略调整都要写设计决策记录。

## 13. 当前两周行动清单

### 第 1 周

- [ ] 阅读 `libs/ARCHITECTURE.md`；
- [ ] 阅读 `deepagents/graph.py` 中的 `create_deep_agent()`；
- [ ] 阅读 filesystem、subagents、summarization、permissions Middleware；
- [ ] 阅读 Backend 协议和 State/Filesystem Backend；
- [ ] 画出三层架构图；
- [ ] 记录一次最小 Agent Run；
- [ ] 创建 `agent-harness-lab` 仓库并写 README 初版。

### 第 2 周

- [ ] 选择一个小型 Python 测试仓库；
- [ ] 设计 10 个 Issue 任务；
- [ ] 实现 Baseline 的文件读取和修改；
- [ ] 接入测试运行；
- [ ] 保存 Git diff 和运行日志；
- [ ] 完成至少 3 个成功任务；
- [ ] 写出第一版失败分析。

## 14. 最终验收标准

到 2027 年 4 月投递前，项目至少应具备：

- 可运行的 Issue-to-PR Agent；
- Policy、Recovery、Checkpoint/Replay 三类 Harness 能力；
- 30-100 个可重复评测任务；
- train/holdout/security 数据划分；
- Baseline 与增强版本的对比实验；
- 真实的成功率、恢复率、成本和延迟数据；
- 至少一次上游开源贡献；
- CLI、Docker 和基础 CI；
- 架构图、演示视频、评测报告和失败案例；
- 能用 5 分钟解释设计、取舍、指标和局限；
- 能回答为什么某项能力应该放在 Harness，而不是普通 Tool 或业务代码中。

最终项目的核心表达是：

> 我不仅会调用模型构建 Agent，还能设计 Agent 的运行时、上下文、权限、恢复、评测和优化机制，并用可复现实验证明这些机制确实改善了 Agent 的可靠性和工程可用性。
