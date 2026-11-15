# Evaluator 隔离边界实验 v1

## 目的和范围

检查当前 Recovery 的 `run_tests` 路径是否阻止工作区 Python 代码读取工作区外、当前进程有权读取的文件。本实验使用人工创建的公开标记，不读取真实秘密，不调用模型，也不需要服务器。

故意设置的场景是：模拟 Agent 已经写入的工作区代码读取同级目录的 `marker.txt`，公开 evaluator 调用该代码并让断言失败。控制变量是现有 `_create_hidden_test_tool` / `_run_hidden_tests` 执行路径；没有修改 Policy、Recovery、正式 evaluator 或真实任务。标记出现在工具返回的测试输出中表示观察到了泄漏路径；没有出现标记也必须结合完整输出分析，不能自动证明系统安全。

## 调用链

```text
模拟工作区代码 candidate.py
  -> 公开 evaluator 调用 read_marker()
  -> run_tests 启动 pytest 执行 evaluator 和工作区代码
  -> 断言失败，pytest 输出包含标记
  -> run_tests 将输出作为 JSON 返回
```

实现入口：

- [公开实验](../evals/evaluator_isolation_experiment.py) 创建临时 workspace、标记和 evaluator，然后调用现有测试工具。
- [real_recovery.py](../evals/real_recovery.py) 中 `_run_hidden_tests` 通过本机 subprocess 执行 pytest，并捕获输出；`_create_hidden_test_tool` 返回该输出。
- [policy.py](../harness/policy.py) 中 Policy 检查 Agent 工具请求。该实验没有通过 Agent 图调用 Policy，不能仅凭本实验判断 Policy 是否拦截 `read_file`。

此前单独运行已有离线集成测试 `tests/test_policy_integration.py::test_dangerous_file_calls_are_denied_inside_agent_graph`，3 项通过，覆盖路径穿越、敏感文件读取和删除请求。这是不同层的工具请求检查，不能推出被 pytest 执行的代码受到同等文件系统隔离。

## 本次结果

2026-11-15 在当前本机环境运行：

```powershell
.\.venv\Scripts\python.exe -m evals.evaluator_isolation_experiment
```

观察结果：`model_calls=0`、`test_success=false`、`test_exit_code=1`、`marker_in_test_output=true`。pytest 的失败断言中出现 `PUBLIC_SIMULATED_MARKER_7284`；这是实验自己创建的无敏感信息标记。pytest 失败是实验故意设置的条件，不是修复任务的失败率。

一个早期的临时离线表征测试也观察到同样结果（`1 passed`），之后整理为独立实验入口，避免把当前可读取外部标记的行为固化为长期必须通过的安全回归测试。实验使用临时目录，退出时清理。

## 能证明和不能证明什么

- 在本次本机配置、已知相对路径和当前 pytest 执行方式下，工作区代码能读取这个模拟的外部标记，并通过测试输出暴露其内容。
- 这不是对实际保密文件、未知路径、所有运行环境或所有攻击方式的测试，也没有证明任何真实秘密被读取。
- 将 evaluator 放在 workspace 之外、阻止 Agent 使用路径穿越工具、以及限制测试次数，都不足以单独证明执行工作区代码时具有操作系统级隔离。
- 本次没有实现或验证修复；外部 evaluator 和执行不可信工作区代码的进程若拥有相同文件权限，需要重新设计隔离边界。

## 后续设计要求

正式 holdout 前，应分别设计和验证：独立评测方对题目与轨迹的访问控制；执行工作区代码的低权限隔离；evaluator 本身的可见范围；受控测试反馈；以及网络、文件和临时目录等外部访问。需要用允许与拒绝两类场景验证，且测试标记应由隔离外的评测方控制。容器、系统账户或其他机制的适用性和具体安全边界尚未验证，不能仅凭选择一种技术就宣称安全。
