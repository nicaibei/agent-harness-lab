# Recovery 失败分类优先级修复

## 所属阶段与目的

本次属于学习计划阶段 B「Harness 可靠性加固」。目标是检查 Recovery 是否能够区分依赖环境故障与可重试的临时故障，避免无谓地重复调用工具或耗尽测试预算。本次仅运行离线测试，没有调用模型。

## 失败模式

测试工具可能返回结构化结果：

```json
{"success": false, "failure_class": "environment", "output": "dependency unavailable"}
```

修改前，`classify_failure` 先在文本中匹配 `unavailable`，再读取 `failure_class`，因此把这个明确的环境故障误判为 `transient`。默认 Recovery 会自动重试一次，导致工具被调用两次。`dependency_conflict` 也存在相同问题。

## 修改与验证

修改 [RecoveryMiddleware](../harness/recovery.py)：先解析完整 JSON，对明确的 `environment` 和 `dependency_conflict` 分类优先采用结构化字段；没有这两类结构化标记时，保留原有文本分类和临时故障有限重试行为。字符串和 `ToolMessage` 两种输入均覆盖。

先增加复现测试，修改前得到 `5 failed`，其中一次环境故障触发了两次工具调用。修复后增加结构化类别优先级、无重试以及实际缺失依赖 fixture 的调用链回归；在真实离线工具、Policy 和 Recovery 的组合中，环境故障只运行一次、记录为 `environment`，没有 `recovery_retry`。

相关 Policy、Recovery、依赖缺失及版本冲突测试 `40 passed`；全量离线回归 `136 passed, 1 skipped`。跳过项是符号链接测试，和本次分类修复无关。

## 结果边界

- 本次证明了覆盖场景中的结构化环境故障不会因输出里包含临时故障关键词而触发重试；普通临时异常原有的一次有限重试仍由测试覆盖。
- 文本启发式仍可能误判其他错误，业务测试失败、超时、预算和 Harness 存储故障也没有由这一项修复全部解决。
- 这不是新的一次真实模型运行，不改变历史 `run.json`、旧报告或模型成功率。

## 补充：预算耗尽分类

继续检查阶段 B 的失败分类时发现：Policy 在工具预算耗尽后返回 `Policy denied tool call: tool call budget exhausted.`；原来的 Recovery 因先匹配 `Policy denied`，把它记录为 `policy`，而不是 `budget`。两者原本都不会自动重试，因此问题是事件归因不准确，不是预算被绕过。

修复后，Recovery 对 Policy 当前的预算耗尽消息记录 `budget`，其他 Policy 拒绝仍记录 `policy`。先用 Fake Model 驱动的真实 Agent 图复现错误：第一次文件读取允许，第二次被预算门拒绝，但修复前 Recovery 事件是 `policy`；修复后事件是 `budget` 且没有重试。相关 Policy、Recovery 和依赖回归 `34 passed`；全量离线回归 `109 passed`。

当前区分依赖 Policy 的固定消息文本；如果消息格式改变，分类规则和测试必须一同更新。此项没有调用真实模型，也不回填历史事件。

## 补充：测试输出中的故障关键词

继续核查发现，Recovery 以前会先扫描结构化结果中的输出文本。如果通过的测试名称包含 `timeout`，工具即使返回 `success=true` 也可能被当作临时故障重复执行；明确标记 `failure_class=test` 的业务测试失败也可能因输出中的 `unavailable` 被错误重试。

现在，明确的结构化成功结果不再因为输出关键词触发重试；明确标记的业务测试失败按现有 `tool_error` 分类停止自动重试，交由 Agent 决定下一步。若工具消息本身的状态是 `error`，不会仅凭内容中的 `success=true` 把它当成成功。没有明确测试分类的超时结果和真正的超时异常仍按既有临时故障规则处理。

修复前，针对两种输入形式、成功和测试失败的离线复现以及重复执行检查共 `6 failed`。修复后，Fake Model Agent 图中的失败测试和通过测试各运行一次，没有自动重试；相关回归 `50 passed`，全量离线回归 `116 passed`。这些测试不代表真实模型会采取相同行动；本次没有调用模型或改写历史数据。

## 补充：评测器异常

阶段 B 的故障分类核查还发现，Recovery 的隐藏测试 runner 原来将 pytest 的非零退出几乎都标为 `test`。例如评测文件不存在时，pytest 返回退出码 4，但原结果仍被当成业务测试失败；随后若测试通过，formal runner 还可能将首次评测器错误当成 Recovery 的首次失败。

现在，隐藏测试 runner 将 pytest 退出码 1 继续归为 `test`，其他非零退出码及进程启动失败标为 `evaluator`。显式的 `evaluator` 不受输出关键词影响，也不会自动重试。formal runner 如果观察到任一测试记录明确标记 `evaluator`，会设置 `evaluation_status=evaluator_failure`、`task_success=null`，不将其判为 Recovery 成功或模型失败；原始首次测试失败事实仍保留。

离线注入覆盖 pytest 退出码 1 至 5、启动失败、Recovery 行为和 formal 判定；还用实际 pytest 验证缺失评测文件得到退出码 4。相关回归 `63 passed`，额外真实 pytest 检查与判定检查 `2 passed`，全量离线回归 `125 passed`。

`evaluator` 表示测试过程异常，需要进一步调查；例如收集阶段失败也可能由被测代码引起，不能单凭分类断言是 Harness 故障。pytest 退出码 1 也不能证明失败一定是模型责任。当时尚未扩展到 Baseline 测试工具或旧报告聚合器；后续补充见下文。`no_evaluator_failure_observed` 只表示未看到这一明确标记，不保证评测完整可靠。历史记录保持原样。

## 补充：Baseline 与汇总的评测异常

Baseline 的 `run_tests` 现在对 pytest 退出码 1 标记 `test`，其他非零退出及启动失败标记 `evaluator`；超时和测试预算耗尽沿用原行为。formal runner 对 Baseline 的明确 `evaluator` 记录同样返回 `evaluation_status=evaluator_failure` 和 `task_success=null`。

Baseline 汇总读取字典或 JSON 字符串测试记录，任一明确标记 `evaluator` 的尝试归为 `evaluator_error`，保留在总数和分类计数中，但排除有效尝试分母，即使后续测试通过也不认定该次尝试成功。正式矩阵单独显示评测过程异常和总排除项，避免将其直接称为基础设施失败。损坏或未标记记录沿用旧分类，不能据此断言评测完整；旧数据和已保存报告没有回填或重算。

离线复现先得到 `11 failed, 22 passed`；修复后的相关回归 `33 passed`，全量离线回归 `141 passed`。全量运行启动后补充了正式矩阵的分类显示，随后相关汇总及矩阵专项回归 `13 passed`。没有调用模型。此分类只表明需要进一步调查，超时、测试记录缺失或损坏的归因仍未解决。

## 补充：Recovery 汇总的证据边界

旧 Recovery 矩阵和重复运行汇总的 `recovered_after_failure` 只比较首次与最后一次测试，没有检查正式任务要求的有效生产修改范围，也没有排除评测器异常。因此该字段只能描述测试由失败变为通过，不能单独证明正式 Recovery 成功，更不能证明 Middleware 自动重试。

两个汇总现在按原始顺序解析 JSON 字符串和字典记录；任一记录明确标记 `evaluator`、记录缺失或无法解析时，测试变化记为未知，并单独统计未知和明确评测异常。保留 `recovered_after_failure` 字段兼容已有消费者，但新报告明确将它解释为观察值。正式矩阵对历史汇总中未提供的未知数显示“历史汇总未记录”，不推断为零。历史报告没有改写，因此其中的 20 次只可作为旧口径观察值，不能仅凭这个数字声称 20 次正式 Recovery 成功。正式判定仍需结合任务范围、完成状态、最终测试和其他证据。

修复前专项复现 `3 failed, 4 passed`；修复后的相关专项回归 `20 passed`，全量离线回归 `149 passed`。全量运行启动后调整了报告显示和旧报告渲染兼容，相关专项回归在此后通过。没有调用模型，没有重新生成历史报告。旧记录缺少的范围信息、测试记录和故障根因不会自动补全。

## 下一步顺序

继续按原计划核对阶段 B 的剩余交付与证据边界，之后进入阶段 C 的正式评测基线。多包传递依赖实验已评估，现阶段暂不新增，详见环境实验复盘；这不代表传递依赖处理能力已验证。旧 holdout v1 的历史暴露结论保留，新的独立 holdout 尚未完成；阶段 E 的 Harness 自动优化仍应等评测基线稳定后再进行。
