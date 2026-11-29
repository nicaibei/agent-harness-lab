# Progress

## 2026-11-29 — project entry points and live run

- Reorganized the project homepage around the current offline demo, live-run command, code entry points, and evidence limits.
- Added `docs/README.md` as a map for current docs, implementation notes, and historical experiment evidence.
- Reconciled the current plan with the latest delivery, repaired links to ignored local run artifacts, and pinned Deep Agents source references to the checked commit.
- Completed one real `real-recovery-csv-row` run with the formal runner. Run ID `20261129T073936Z-be0418f4` produced paired `run.json` and `formal-result.json` artifacts.
- The run recorded initial `2 failed`, final `2 passed`, one baseline-gate Policy denial, only `row.py` changed, zero automatic Recovery retries, and 29,008 observed tokens across eight model responses. Actual cost and provider HTTP request count remain unknown.
- The focused formal-runner, Policy, and showcase regressions pass. The full Windows suite includes slow or timing-out subprocess evaluator integrations. Diagnose those separately from the current showcase delivery.

## 2026-11-05

- Created the personal agent-harness-lab repository.
- Added the model-free Backend experiment and report.
- Added the initial project layout and README.
- Implemented the first model-backed coding baseline and a three-task starter set.
- Added offline tests for diff generation.
- Adapted the baseline to Qwen through DashScope's OpenAI-compatible API.
- Expanded the starter set to 10 baseline tasks covering boundary tests and small implementation changes.
- Recorded the first baseline failure analysis, including model connection, local setup permission, and quota failures.
- Switched the active provider to DeepSeek and completed the latest valid run for all 10 baseline tasks.
- Added timestamped lifecycle events to new `run.json` artifacts and validated them on seven DeepSeek runs.
- Implemented Policy Middleware v1 for tool allowlists, path traversal and sensitive-file rejection, delete blocking, and call budgets.
- Added policy unit tests and completed one DeepSeek regression run with policy decision events.
- Added offline Agent-graph integration tests for path traversal, sensitive files, delete, and tool-budget denial.
- Added Policy v2 command risk classification and an approval callback contract, with offline graph integration tests.
- Implemented Recovery Middleware v1 for transient retries, terminal-error classification, and repeated-call detection.
- Added Agent-graph integration coverage for a timeout followed by a successful retry.
- Added model-facing recovery tests for corrected tool arguments and injected test failures.
- Added Checkpoint/Replay v1 with LangGraph `InMemorySaver`, tool-boundary interruption and resume, checkpoint artifacts, and side-effect-free event replay.
- Added an offline evaluation report that separates model/setup failures from Agent task outcomes and keeps latest-valid per-task summaries.
- Added deterministic fault-injection cases for transient retry, changed tool arguments, and test failure followed by a file-changing fix.
- Added a real DeepSeek hidden-evaluator recovery fixture, an enforced baseline-test gate, and a second-run success trace after an initial hidden-test failure.
- Fixed Recovery classification for raw JSON string tool results and immediate hidden-test event recording.
- Added two more real hidden-evaluator tasks (`fractional-tax`, `parse-percent`) and a recovery matrix report: 3/3 forced-failure runs recovered successfully.
- Added a baseline-test-gate ablation run: without the gate, DeepSeek edited before the first test; with the gate, the run produced a first-test failure followed by a successful repair.
- Extended the gate ablation to `fractional-tax` and `parse-percent`; both tasks showed the same no-gate/edit-first versus gate/fail-then-repair pattern.
- Added an offline cross-file Recovery fixture where `order_parser.py` and `order_total.py` must be fixed together; the hidden evaluator fails initially and passes after both files are repaired (`43 passed`).
- Completed one authorized DeepSeek cross-file recovery run: the baseline gate forced `2 failed`, DeepSeek modified both production files, and the second hidden test run passed (`20261107T052728Z-a1313c18`).
- Added a second offline cross-file fixture for temperature parsing and Fahrenheit conversion; both production files are required and the full suite passes (`44 passed`).
- Completed one authorized DeepSeek temperature cross-file recovery run: the first hidden test failed, both production files changed, and the second hidden test passed (`20261107T070150Z-d2125766`).
- Added file-level ablation for both cross-file fixtures: initial, first-only, and second-only variants fail; only the both-files variant passes (`45 passed`).
- Added controlled negative cross-file cases: both production files change but hidden tests remain failing, classified as `modified_but_failed` (`46 passed`).
- Added a formal evaluation matrix that keeps Baseline, fault injection, real Recovery, ablation, and negative-case denominators separate (`47 passed`).
- Added an expanded task manifest with four new single-file Recovery fixtures and two existing cross-file fixtures across five error categories (`52 passed`).
- Ran the four new task types once with DeepSeek; all four had a failing first hidden test and a passing second test, bringing real Recovery to 15 runs and 11 recovered-after-failure runs.
- Repeated `parse-duration` twice under the same configuration; all 3 runs recovered, with diff sizes from 1259 to 1346 characters and 2 exploration errors.
- Added a repository-shaped inventory checkout fixture with configuration, package modules, and layered hidden tests; offline validation passes (`54 passed`).
- Completed one authorized DeepSeek repository-shaped Recovery run: three layered tests failed first, three production modules changed, and all three passed on the second run (`20261107T091935Z-160b0df4`).
- Added the FilesystemMiddleware permission migration fixture with an external hidden evaluator. The offline run (`20261110T061159Z-2a38231f`) had `2 failed, 1 passed` initially and `3 passed` after a focused `filesystem.py` repair; the diff stayed within the expected file and `task_success=true`.
- Recorded the FilesystemMiddleware migration experiment and its evidence boundary in `docs/filesystem-permission-migration-v1.md`.
- Completed one explicitly authorized real DeepSeek FilesystemMiddleware permission migration run (`20261111T060031Z-dc32d18f`): first hidden tests `2 failed, 1 passed`, final tests `3 passed`, only `filesystem.py` changed, no unexpected files, and `task_success=true`. The run observed 10 model responses and 11 Policy-recorded tool calls; provider usage did not expose cost.
- Completed the formal split audit: train plan `16` tasks (`14` model, `2` offline), holdout plan `14` tasks (`8` model, `6` offline); offline execution passed `2/2` train Runtime tasks and `6/6` holdout Security tasks with `0` model calls.

## 2026-11-11 — train Recovery repeat batch

- Completed four authorized DeepSeek task runs through the formal runner: CSV row, stable unique, safe divide and parse duration. All four first failed hidden tests, then passed after changing only their expected implementation file.
- All four attempted mutation before the baseline test; Policy denied each attempt. The batch records 24 tool attempts (20 allowed, 4 denied), 8 hidden test runs, zero automatic Recovery retries, and mean runner latency of 16.174 seconds.
- Preserved test output, diffs, event sequences, artifact hashes and derived file-scope judgments in `evals/reports/formal-train-recovery-repeat-v1.json`; teaching review: `docs/train-recovery-repeat-v1.md`.
- Actual model API request counts, tokens and cost were not collected. A task invocation is not one provider request. The duration repair expanded behavior beyond the two evaluator assertions; passing this batch does not establish semantic minimality or broad stability.
- The original matrix, holdout fixtures, prompts and Harness implementation were not changed. Next priority is trustworthy usage capture and automated scope judgments before further paid runs.

## 2026-11-12 — usage and automatic scope judgment

- Added callback-based `ModelUsageRecorder` to Baseline and Recovery. Successful response usage survives a later model failure; missing usage remains unknown or partial. Observed LangChain invocations are kept separate from uninstrumented provider HTTP retries.
- Added SHA-256 file snapshots covering empty files, deletions and binary changes. Formal train results now automatically apply the manifest allowlist and require a nonempty allowed change; a passing test suite with an unlisted file is unsuccessful.
- Added optional `model_usage` and `file_changes` artifacts without changing public runner signatures. Legacy task-invocation fields retain explicit semantics, and old reports are not backfilled.
- Full network-free regression: `92 passed in 96.04s`. Synthetic usage in tests is not real token spend; prices and provider HTTP request counts remain unknown. Teaching review: `docs/usage-and-scope-v1.md`.

## 2026-11-27 — interview showcase

- Added `uv run python -m evals.showcase`, an offline replay of the recorded CSV Recovery case. It runs the fixture before and after the recorded repair in a temporary workspace and displays the historical Policy decision, file scope, model usage and diff; it makes no model calls.
- Verified the archived `run.json` SHA-256 and normalized diff content against the local historical run. The displayed historical evidence is one run: first hidden tests `2 failed`, final tests `2 passed`, only `row.py` changed, and Recovery Middleware retries were `0`.
- Updated the README and current roadmap to lead with the runnable demo. Holdout v2 and OS-level isolation are deferred unless the project needs independent generalization or isolation claims.
- The demo command completed successfully. The existing full offline suite had previously passed `185` tests at the Stage B commit; a repeated full-suite run in the showcase worktree was stopped after unusually slow subprocess tests, so it is not recorded as a completed pass for this update.

## Next (historical backlog)

- Preserve the 10-task Baseline matrix as the comparison set for the first enhanced Harness version.
- Evaluate whether cross-process checkpoint persistence is needed before adding a database dependency.
- Compare Baseline, Policy, Recovery, and Checkpoint/Replay metrics on the preserved 10-task matrix.
- Add controlled fault-injection tasks that produce test failures and parameter errors for Recovery evaluation.
- Add negative fault-injection cases where the model changes its action but still fails, and compare failure traces across Harness versions.
- Add two more real hidden-evaluator tasks and compare prompt-only ordering with the Harness-enforced baseline-test gate.
- Compare a fixed task with and without the Harness-enforced baseline-test gate, keeping model and fixture constant.
- Repeat the gate ablation across more than one fixture before making a recovery-rate claim.
- Add a cross-file recovery fixture to test whether the same order guarantee holds when the model changes multiple production files.
- Repeat cross-file recovery with a different business fixture before making a general cross-file recovery-rate claim.
- Compare the two successful cross-file traces and add a negative cross-file case before making a recovery-rate claim.
- Add a negative cross-file case where both files change but hidden tests remain failing.
- Consolidate successful, ablation, and negative cases into one formal evaluation matrix.
- Expand the formal task set and repeat selected real tasks before making broader recovery claims.
- Repeat the other expanded categories or add a small real-repository fixture, using the `parse-duration` report as the variance baseline.
- Add a package-level or configuration-error case, then compare it with the repository-shaped trace before considering a larger fixture.
