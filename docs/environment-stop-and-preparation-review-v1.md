# 环境失败：停止与受控准备复盘

## 目的

这是学习计划阶段 B 的复盘：比较 Harness 在缺少第三方依赖时的两种处理边界，理解环境失败、代码修复和环境恢复的区别。本次检查已有真实运行记录和代码，并重新运行 Windows 本地离线回归；没有调用 DeepSeek、联网安装依赖或使用服务器。

这两次历史运行使用不同的 fixture 和依赖包，并非严格配对的 A/B 实验。可以比较各自的处理过程，不能据此计算准备工具带来的成功率提升。

## 两种运行结果

| 观察项 | 环境停止 | 受控依赖准备 |
| --- | --- | --- |
| 真实运行 ID | `20261108T041536Z-8ac3139d` | `20261108T044830Z-057a2535` |
| 首次隐藏测试 | `1 failed, 2 passed`，`failure_class=environment` | `1 failed, 2 passed`，`failure_class=environment` |
| Harness 能力 | 不提供依赖准备工具 | 提供无参数的 `prepare_dependency`，只使用批准的本地 wheel |
| 后续测试 | 未再次运行 | 准备后 `3 passed` |
| 最终结果 | `environment_blocked`，`tests_passed=false` | `environment_recovered`，`tests_passed=true` |
| 生产 diff | 空 | 空 |

两个运行均为 `completed=true`、`execution_error=null`。正常结束只表示 Agent 运行正常结束，不能单独证明任务修复成功。环境停止是受控停止，不是代码 Recovery 成功；依赖准备后测试通过是环境恢复，也不并入代码 Recovery 成功率。

## 调用链与职责

1. `run_tests` 调用 [_run_hidden_tests](../evals/real_recovery.py)，运行 workspace 外的 evaluator。测试输出中的 `ENVIRONMENT_FAILURE:` 被转换为结构化的 `failure_class=environment`。
2. [PolicyMiddleware](../harness/policy.py) 收到首次测试结果后记录环境失败。在准备完成之前，它拒绝文件修改；有准备工具的任务还要求先检测到环境失败才能调用该工具。
3. [RecoveryMiddleware](../harness/recovery.py) 对结构化结果分类，避免把环境问题简单当作普通业务代码测试失败。
4. 在受控准备案例中，`prepare_dependency` 解压任务预先指定的本地 wheel 到本次运行目录，并把该目录加入后续测试的 `PYTHONPATH`。它不接受任意包名，且准备次数受限。
5. runner 根据最后一次测试、环境失败和准备状态生成 `outcome`；`run.json` 保存测试与事件，`diff.patch` 记录生产工作区的文本修改。

这里“工作区外的 evaluator”和“本次运行目录”是实验组织方式，不代表已证明操作系统级隔离。第二种运行中的空生产 diff 是预期结果：实际变化发生在准备目录和后续测试的 Python 路径中，而不是业务源码。

## 证据和限制

- 原始 `run.json` 中两次首次测试均为 `1 failed, 2 passed`，准备案例第二次为 `3 passed`；两个运行的生产 diff 均为 0 字符。
- 停止案例的旧 Middleware 顺序使首次测试被错误记录为 `recovery_success`；准备案例的旧 Recovery 日志也曾漏记环境分类。相关代码随后修复并添加离线回归，历史轨迹未被改写，不能用旧轨迹声称分类事件当时正确。
- `completed=true`、最终测试、`outcome` 和 diff 需要一起看。空 diff 不能说明所有文件系统都未变化；它仅反映生产工作区文本 diff，准备案例的依赖文件确实写入了运行目录。
- 各只有一次真实模型运行，且两个任务不同；不证明任意依赖安装、联网包源、传递依赖或复杂版本冲突可以恢复。

## 本次离线核验

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider `
  tests/test_dependency_fixture.py tests/test_dependency_install_fixture.py
```

结果：`7 passed in 10.82s`。覆盖环境失败分类、失败后的修改拒绝、准备前置门槛、固定依赖准备、生产 workspace 不变，以及 Fake Model 驱动的 Agent 图。Fake Model 的工具调用是预先编排的，不代表本次真实模型选择了这些动作。

历史运行报告：[环境停止](../evals/reports/real-recovery-missing-dependency.md)、[受控准备](../evals/reports/real-recovery-missing-dependency-install.md)。

## 多包传递依赖的取舍

阶段 B 的目标是区分失败并验证受控停止、有限恢复及其证据边界。现有依赖缺失、单包固定版本冲突、受控停止和受限准备实验已覆盖这些具体机制；多包传递依赖不是该阶段通过标准的必需实验，因此暂不新增 fixture 或真实模型调用。接下来优先核对阶段 B 的其余交付，再进入阶段 C 的评测基线。

这一决定不意味着已验证传递依赖解析、依赖图冲突检测或通用版本求解。未来若项目需要声明这些能力，或有具体失败案例表明现有策略不足，应另行设计对应实验和成功标准；不能把已有单包结果外推。
