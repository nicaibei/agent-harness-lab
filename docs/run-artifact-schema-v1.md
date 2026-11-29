# Run Artifact Schema v1

## 目的

从本次提交开始，新的 Agent 运行产物使用版本化的 `run.v1` envelope。它把任务结果、测试证据、事件轨迹、diff 和 replay 放进可比较的固定边界，避免把 `completed`、最后一次测试或 diff 单独当成成功标准。

历史 `run.json` 没有 `schema_version` 的记录继续保留，评测工具把它们视为 legacy artifact；本 schema 不改写历史运行目录。

## 文件关系

每个运行目录可以包含：

| 文件 | 约定 |
| --- | --- |
| `run.json` | 主运行记录，版本为 `run.v1` |
| `diff.patch` | 与 `run.json.diff` 相同的统一 diff 文本 |
| `replay.json` | `replay.v1` 的事件汇总副本 |
| `checkpoint.json` | 可选的 checkpoint 摘要 |
| `checkpoint-store.json` | 仅跨进程实验使用的持久化 checkpoint 原始存储 |

## `run.json` 顶层字段

必需字段：

| 字段 | 类型 | 语义 |
| --- | --- | --- |
| `schema_version` | string | 固定为 `run.v1` |
| `run_id` | string | 一次运行的唯一标识 |
| `task_id` | string | 任务定义标识；仅自由输入 Issue 的 Baseline 运行使用 `issue-<Issue SHA-256 前 12 位>` |
| `scenario` | string | 运行场景，例如 baseline 或 recovery |
| `completed` | boolean | Agent 生命周期是否正常结束 |
| `tests_passed` | boolean | 最后一次已解析测试结果是否通过 |
| `execution_error` | string or null | Harness、模型或执行阶段异常 |
| `test_runs` | array | 工具返回的测试结果 JSON 字符串，按调用顺序保存 |
| `diff` | string | 生产工作区统一 diff；空字符串表示没有生产 diff |
| `events` | array | 按时间顺序排列的 `event.v1` 事件 |
| `replay` | object | `replay.v1` 的无副作用汇总 |

常见可选字段包括 `started_at`、`finished_at`、`model`、`base_url`、`outcome`、`baseline_gate`、环境恢复字段和 `checkpoint`。实验可以增加场景字段，但不能改变上述字段的含义。

2026-11-12 起，Baseline/Recovery 可增加 `model_usage`（`model-usage.v1`）和 `file_changes`（`file-changes.v1`）两个可选对象。前者保存模型回调观察到的调用数、usage 覆盖状态和 token 小计；后者保存工作区前后文件哈希，覆盖空文件和二进制修改。缺失字段保持未知，不迁移或改写历史记录。字段定义和限制见 [模型计量与范围判定](usage-and-scope-v1.md)。

新的 Baseline/Recovery 运行另可包含 `reproducibility.v1`：开始时观察到的 Git HEAD、已跟踪改动补丁哈希、未忽略未跟踪文件清单哈希及工作区状态；任务 ID、issue 文本 SHA-256、初始 workspace 文件哈希清单的 SHA-256；Recovery evaluator 文件的 SHA-256；模型标识；配置的 pytest 参数、工作目录、超时和 Python 版本。Git 查询或 evaluator 读取失败时相关值为 null。哈希只用于比较身份，无法还原文件；工作区状态不包含 Git 忽略文件，也不捕获运行期间的改变。任务指纹不包含全部依赖和外部状态，evaluator 文件哈希也不覆盖其所有依赖。测试命令是工具配置，是否实际执行仍须查测试记录和事件。

模型提供方的内部版本和未显式设置的采样参数为 null，不能据此声称可完全复现。模型标识及服务地址保留在既有顶层字段；采集信息不包含 API 密钥。历史运行不补填。

formal runner 在其独立 `formal-model-result.v1` 摘要中增加 `run_id`、`task_runs_requested`、`model_usage`、`changed_files`、`unexpected_files`、`diff_scope_valid` 和 `task_success`。新模型运行默认将摘要写为同一运行目录下的 `formal-result.json`，与 `run.json` 配对。旧摘要可能没有 `run_id`，此时可从 `run_artifact` 路径识别关联运行。原 `model_calls_requested` 保留，并增加语义说明为 Agent 任务调用次数。`task_success=null` 表示无法判定，例如范围证据不足、评测器异常或测试证据不完整，不能当作 true；这些可选字段不改变 `run.v1` 的必需字段含义。

2026-11-15 起，Baseline 和 Recovery 测试 runner 可将 pytest 异常退出或启动失败标为 `failure_class=evaluator`。formal 摘要在观察到该标记时输出 `evaluation_status=evaluator_failure` 和 `task_success=null`。此分类不单独确定故障责任，也不回填历史记录。详见 [失败分类复盘](recovery-classification-priority-v1.md)。

新的 Baseline 和 Recovery 运行记录另有可选 `test_evidence_status`：`complete` 表示至少一条测试记录且每条记录都包含布尔型 `success`；否则为 `incomplete`。`test_runs` 保留原消息顺序；末条无法判定时 `tests_passed=false` 仅是兼容布尔字段，不等于已证明测试失败，必须结合该状态读取。即使最后一条通过，中间有损坏记录时状态仍为 `incomplete`。formal 摘要独立核查测试记录和 `tests_passed` 的一致性，不完整或矛盾时标记 `evaluation_status=incomplete_test_evidence`；正常结束的运行其 `task_success=null`。明确 `evaluator` 标记优先。`no_evaluator_failure_observed` 不代表评测的其他方面一定可靠。旧记录不回填；旧 Baseline 汇总只有在存在新状态字段时才按该字段检查，正式评测则会检查现存的原始记录。

`validate_run_report()` 校验新写入的 `run.v1` 必需字段、核心类型以及 `event.v1` / `replay.v1` envelope；非法产物在保存前被拒绝。场景可选字段仍可扩展，legacy 记录不迁移。工作区采集增加 `workspace_snapshot_status`，分别标记前后文本快照、哈希及 diff 是否可用；单项读取失败时保留其它可用证据并把失败记入事件。checkpoint 摘要失败会记为 unavailable。`run.json` 以临时文件替换方式作为主产物；`diff.patch`、checkpoint 和 replay 镜像写入失败会记录在主报告的 `artifact_mirror_errors`。如果主 `run.json` 所在文件系统不可写或空间耗尽，同一目录无法再保存解释该故障的报告；运行目录创建前的配置校验失败也不构成已开始的 run。

Checkpoint 实验历史上使用过 `production_diff`；从 schema v1 开始，评测统一读取 `diff`。旧字段可以保留用于阅读，但不再作为机器判定入口。

## 事件约定

每个事件至少包含：

```json
{
  "schema_version": "event.v1",
  "event": "test_run",
  "timestamp": "2026-11-08T06:13:48.700919+00:00"
}
```

事件名称由场景扩展，当前稳定名称包括：`run_started`、`workspace_created`、`agent_started`、`policy_decision`、`test_run`、`recovery_retry`、`recovery_success`、`recovery_failure`、`environment_failure_detected`、`run_waiting`、`process_restarted`、`run_resumed`、`agent_finished`、`diff_created`、`checkpoint_summary` 和 `run_finished`。事件专属字段放在同一个对象中，未知字段必须被读取方忽略。

## `replay.v1`

`replay_events()` 只读取事件，不调用模型、工具或测试。返回字段固定为：

| 字段 | 语义 |
| --- | --- |
| `schema_version` | 固定为 `replay.v1` |
| `mode` | 固定为 `events-only` |
| `event_count` | 事件总数 |
| `event_names` | 事件名称顺序 |
| `policy_denials` | Policy 拒绝次数 |
| `recovery_retries` | Recovery 重试次数 |
| `test_runs` | 测试事件次数 |
| `completed` | 最后一个 `run_finished` 的生命周期结果 |
| `tests_passed` | 最后一个 `run_finished` 的测试结果 |

## 判定规则

- `completed=true` 只表示运行正常结束，不表示任务正确。
- `tests_passed=true` 只表示最后一次测试通过。
- 代码任务成功必须同时检查最终测试、生产 `diff`、失败分类和 Policy/环境状态。
- Recovery 成功、环境恢复和普通 Baseline 成功必须分组统计。
- Replay 是证据汇总，不会重新执行运行，也不能替代真实测试。

## 版本策略

`run.v1` 只允许增加场景可选字段，不改变必需字段含义。需要改变类型、删除字段或改变判定语义时创建 `run.v2`，并为评测聚合器增加显式迁移逻辑。
