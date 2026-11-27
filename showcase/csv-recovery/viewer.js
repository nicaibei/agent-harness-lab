"use strict";

const EVENT_LABELS = {
  run_started: "运行开始",
  workspace_created: "工作区已创建",
  workspace_setup_error: "工作区创建失败",
  workspace_snapshot_error: "文件快照失败",
  agent_started: "Agent 开始",
  policy_decision: "策略决策",
  recovery_failure: "工具调用失败",
  recovery_retry: "Recovery 重试",
  recovery_terminal: "Recovery 停止",
  recovery_success: "工具调用成功",
  recovery_loop_blocked: "重复调用被阻止",
  test_run: "测试运行",
  test_result_parse_error: "测试结果无法解析",
  agent_finished: "Agent 结束",
  diff_created: "变更已记录",
  checkpoint_summary: "检查点摘要",
  checkpoint_summary_error: "检查点摘要不可用",
  run_finished: "运行结束",
};

const EVENT_EXPLANATIONS = {
  policy_denied: "Middleware 在调用工具 handler 前拒绝了这次请求。拒绝原因和工具名保存在事件中。",
  test_failed: "测试工具返回失败结果。展开原始输出可以检查具体断言或异常。",
  policy_allowed: "Policy 记录了放行决策；具体工具行为仍以对应工具结果为准。",
  test_passed: "测试工具返回通过结果。它只说明这次记录的测试结果。",
  diff_created: "运行结束时记录了工作区文件变更和 diff。",
  run_finished: "运行器记录了结束状态和最终测试状态；这不等同于总体成功率。",
};

const POLICY_RESULT_LABELS = { deny: "已拒绝", denied: "已拒绝", allow: "已放行", allowed: "已放行" };

const elements = {
  runId: document.querySelector("#run-id"),
  runDate: document.querySelector("#run-date"),
  sourceMode: document.querySelector("#source-mode"),
  sourceNote: document.querySelector("#source-note"),
  loadStatus: document.querySelector("#load-status"),
  runFile: document.querySelector("#run-file"),
  runTitle: document.querySelector("#run-title"),
  runSubtitle: document.querySelector("#run-subtitle"),
  headingStatus: document.querySelector("#heading-status"),
  headingCaption: document.querySelector("#heading-caption"),
  first: document.querySelector("#metric-first"),
  final: document.querySelector("#metric-final"),
  files: document.querySelector("#metric-files"),
  retries: document.querySelector("#metric-retries"),
  usage: document.querySelector("#metric-usage"),
  usageNote: document.querySelector("#metric-usage-note"),
  eventCount: document.querySelector("#event-count"),
  eventList: document.querySelector("#event-list"),
  detailTitle: document.querySelector("#detail-title"),
  detailContent: document.querySelector("#detail-content"),
  beforeCode: document.querySelector("#before-code"),
  afterCode: document.querySelector("#after-code"),
  codeColumns: document.querySelector("#code-columns"),
  artifactDiff: document.querySelector("#artifact-diff"),
  diffSourceLabel: document.querySelector("#diff-source-label"),
  diffLink: document.querySelector("#diff-link"),
  fileScopeLabel: document.querySelector("#file-scope-label"),
  model: document.querySelector("#fact-model"),
  responses: document.querySelector("#fact-responses"),
  tokens: document.querySelector("#fact-tokens"),
  footerRetries: document.querySelector("#footer-retries"),
  footerRetryLabel: document.querySelector("#footer-retry-label"),
  previous: document.querySelector("#previous-event"),
  next: document.querySelector("#next-event"),
  play: document.querySelector("#play-events"),
  copy: document.querySelector("#copy-command"),
};

let run;
let activeIndex = -1;
let playTimer = null;
let diffObjectUrl = null;

function summarizeTestEvent(event) {
  const output = typeof event.output === "string" ? event.output : "";
  const passed = Number(output.match(/\b(\d+)\s+passed\b/)?.[1] || 0);
  const failed = Number(output.match(/\b(\d+)\s+failed\b/)?.[1] || 0);
  return { success: event.success === true, passed, failed };
}

function formalRunIds(formalResult) {
  const runIds = [];
  if (typeof formalResult.run_id === "string") runIds.push(formalResult.run_id);
  if (typeof formalResult.run_artifact === "string") {
    const pathParts = formalResult.run_artifact.split(/[\\/]+/).filter(Boolean);
    if (pathParts.length > 1 && pathParts[pathParts.length - 1] === "run.json") {
      runIds.push(pathParts[pathParts.length - 2]);
    }
  }
  return runIds;
}

function normalizeRunArtifact(raw, formalResult = null) {
  if (!raw || raw.schema_version !== "run.v1") {
    throw new Error("只支持 runner 生成的 run.v1 JSON 文件。");
  }
  if (typeof raw.run_id !== "string" || !Array.isArray(raw.events) || raw.events.length === 0 || typeof raw.diff !== "string") {
    throw new Error("运行产物缺少 run_id、events 或 diff 字段。");
  }
  const start = Date.parse(raw.started_at || raw.events[0]?.timestamp || "");
  const events = raw.events.map((event, index) => {
    if (!event || typeof event.event !== "string" || typeof event.timestamp !== "string") {
      throw new Error(`events[${index}] 不是有效的 event.v1 记录。`);
    }
    const timestamp = Date.parse(event.timestamp);
    const elapsed = Number.isFinite(start) && Number.isFinite(timestamp)
      ? Math.max(0, Math.round((timestamp - start) / 1000))
      : null;
    const result = event.event === "policy_decision"
      ? (event.decision === "deny" ? "denied" : event.decision === "allow" ? "allowed" : event.decision)
      : event.result;
    return { ...event, elapsed_seconds: elapsed, result, detail: event.reason || event.detail };
  });
  if (formalResult) {
    if (formalResult.schema_version !== "formal-model-result.v1") {
      throw new Error("正式结果文件格式不受支持。");
    }
    if (formalResult.task_id !== raw.task_id) {
      throw new Error("run.json 与正式结果中的 task_id 不匹配。");
    }
    const formalIds = formalRunIds(formalResult);
    if (!formalIds.length || formalIds.some((formalId) => formalId !== raw.run_id)) {
      throw new Error("run.json 与正式结果中的 run_id 不匹配。");
    }
    if (formalResult.completed !== raw.completed || formalResult.tests_passed !== raw.tests_passed) {
      throw new Error("run.json 与正式结果中的运行状态不匹配。");
    }
    if (typeof formalResult.task_success !== "boolean" && formalResult.task_success !== null) {
      throw new Error("正式结果缺少可判定的 task_success 字段。");
    }
  }
  const testEvents = events.filter((event) => event.event === "test_run");
  const usage = raw.model_usage || {};
  const changedFiles = raw.file_changes?.changed_files || [];
  const startedAt = raw.started_at || events[0]?.timestamp;
  return {
    ...raw,
    events,
    sourceKind: "run.v1",
    formal_result: formalResult,
    run_date: startedAt ? new Date(startedAt).toLocaleString("zh-CN") : "日期未知",
    first_test: testEvents.length ? summarizeTestEvent(testEvents[0]) : null,
    final_test: testEvents.length ? summarizeTestEvent(testEvents[testEvents.length - 1]) : null,
    changed_files: Array.isArray(changedFiles) ? changedFiles : [],
    recovery_middleware_retries: Number.isInteger(raw.replay?.recovery_retries)
      ? raw.replay.recovery_retries
      : null,
    model_usage: {
      responses: usage.model_responses ?? usage.model_invocations ?? null,
      total_tokens: usage.observed_tokens?.total_tokens ?? null,
    },
  };
}

function formatTestSummary(summary) {
  if (!summary) return "未记录";
  if (summary.failed > 0) return `${summary.failed} 项失败`;
  if (summary.passed > 0) return `${summary.passed} 项通过`;
  return summary.success ? "通过" : "失败";
}

function setLoadStatus(message, state = "") {
  elements.loadStatus.textContent = message;
  elements.loadStatus.dataset.state = state;
}

function eventKind(event) {
  if (event.event === "policy_decision" && event.result === "denied") return "denied";
  if (event.event === "test_run" && event.success === false) return "failed";
  if (event.event === "test_run" && event.success === true) return "passed";
  if (event.event === "run_finished" && (event.task_success || event.tests_passed)) return "passed";
  return "neutral";
}

function eventTitle(event) {
  if (event.event === "policy_decision") {
    const tool = event.tool ? ` · ${event.tool}` : "";
    return `Policy ${POLICY_RESULT_LABELS[event.result] || event.result}${tool}`;
  }
  if (event.event === "test_run") return event.success ? "测试通过" : "测试失败";
  return EVENT_LABELS[event.event] || event.event.replaceAll("_", " ");
}

function eventKey(event) {
  if (event.event === "policy_decision" && event.result === "denied") return "policy_denied";
  if (event.event === "policy_decision" && event.result === "allowed") return "policy_allowed";
  if (event.event === "test_run" && event.success === false) return "test_failed";
  if (event.event === "test_run" && event.success === true) return "test_passed";
  return event.event;
}

function renderMetrics() {
  elements.runId.textContent = run.run_id;
  elements.runDate.textContent = run.run_date || "日期未知";
  elements.first.textContent = formatTestSummary(run.first_test);
  elements.final.textContent = formatTestSummary(run.final_test);
  elements.first.classList.toggle("tone-fail", run.first_test?.success === false);
  elements.first.classList.toggle("tone-pass", run.first_test?.success === true);
  elements.final.classList.toggle("tone-fail", run.final_test?.success === false);
  elements.final.classList.toggle("tone-pass", run.final_test?.success === true);
  elements.files.textContent = run.changed_files.length ? run.changed_files.join(", ") : "无变更";
  elements.retries.textContent = Number.isInteger(run.recovery_middleware_retries)
    ? String(run.recovery_middleware_retries)
    : "未记录";
  const tokens = run.model_usage.total_tokens;
  const responses = run.model_usage.responses;
  elements.usage.textContent = Number.isFinite(tokens) ? `${tokens.toLocaleString()} 个 Token` : "未记录";
  elements.usageNote.textContent = `${Number.isFinite(responses) ? `${responses} 次模型响应` : "响应次数未知"}；费用未知`;
  elements.eventCount.textContent = String(run.events.length);
  elements.model.textContent = run.model || "未记录";
  elements.responses.textContent = Number.isFinite(responses) ? String(responses) : "未记录";
  elements.tokens.textContent = Number.isFinite(tokens) ? tokens.toLocaleString() : "未记录";
  elements.footerRetries.textContent = Number.isInteger(run.recovery_middleware_retries)
    ? String(run.recovery_middleware_retries)
    : "未记录";
  const rawRun = run.sourceKind === "run.v1";
  const hasFormalResult = Boolean(run.formal_result);
  elements.sourceMode.textContent = hasFormalResult ? "运行记录 + 正式结果" : rawRun ? "完整 run.v1" : "历史摘要";
  elements.sourceNote.textContent = hasFormalResult
    ? "本地载入了完整 run.v1 和匹配的正式结果。测试事件、diff 与文件范围判定来自对应的运行记录。"
    : rawRun
      ? "已从本地文件载入完整 run.v1 记录。事件和测试输出只在此浏览器中读取；测试结果与 diff 来自该文件。"
      : "本页默认展示已归档真实运行的摘要。可从本机载入 run.json，并配对 formal-result.json 查看正式判定；文件只在浏览器本地读取。";
  elements.runTitle.textContent = rawRun
    ? (run.task_id === "real-recovery-csv-row" ? "CSV 行解析器" : run.task_id || "Agent 运行")
    : "CSV 行解析器";
  elements.runSubtitle.textContent = rawRun
    ? (run.issue || `任务 ${run.task_id || run.run_id} 的运行记录。`)
    : "Agent 先通过测试门槛，再根据测试反馈修正字段映射，并留下可审查的代码差异。";
  elements.headingStatus.textContent = hasFormalResult
    ? (run.formal_result.task_success === true
      ? "正式判定通过"
      : run.formal_result.task_success === false ? "正式判定未通过" : "正式判定未知")
    : rawRun
      ? (run.completed === false ? "运行未完成" : run.tests_passed ? "测试通过" : "测试未通过")
      : (run.task_success ? "通过" : "失败");
  elements.headingCaption.textContent = hasFormalResult
    ? "formal-model-result.v1"
    : rawRun ? "run.v1 测试状态" : "历史运行摘要";
  elements.fileScopeLabel.textContent = hasFormalResult
    ? (run.formal_result.diff_scope_valid === true
      ? "文件范围已验证"
      : run.formal_result.diff_scope_valid === false ? "文件范围未通过" : "文件范围未判定")
    : rawRun
      ? `记录 ${run.changed_files.length} 个变更文件`
    : "仅修改此文件";
  elements.diffSourceLabel.textContent = rawRun ? "run.v1 内嵌 diff" : "历史代码差异";
  elements.footerRetryLabel.textContent = rawRun
    ? "Recovery Middleware 自动重试："
    : "历史 Recovery Middleware 自动重试：";
}

function renderEventList() {
  elements.eventList.replaceChildren();
  run.events.forEach((event, index) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "event-button";
    button.dataset.kind = eventKind(event);
    button.setAttribute("aria-current", index === activeIndex ? "step" : "false");
    const timeLabel = Number.isFinite(event.elapsed_seconds) ? `第 ${event.elapsed_seconds} 秒` : "时间未知";
    button.setAttribute("aria-label", `${timeLabel}：${eventTitle(event)}`);
    button.addEventListener("click", () => selectEvent(index));

    const marker = document.createElement("span");
    marker.className = "event-marker";
    marker.setAttribute("aria-hidden", "true");
    const label = document.createElement("span");
    label.className = "event-label";
    label.textContent = eventTitle(event);
    const time = document.createElement("span");
    time.className = "event-time";
    time.textContent = Number.isFinite(event.elapsed_seconds) ? `+${event.elapsed_seconds} 秒` : "--";

    button.append(marker, label, time);
    item.append(button);
    elements.eventList.append(item);
  });
}

function addDetailLine(parent, label, value) {
  const row = document.createElement("p");
  row.className = "detail-support";
  const strong = document.createElement("strong");
  strong.textContent = `${label}: `;
  row.append(strong, document.createTextNode(value));
  parent.append(row);
}

function renderDetail(event) {
  elements.detailTitle.textContent = eventTitle(event);
  const content = document.createElement("div");
  const kind = eventKind(event);
  const badge = document.createElement("span");
  badge.className = `event-badge ${kind === "neutral" ? "" : `badge-${kind}`}`.trim();
  badge.textContent = Number.isFinite(event.elapsed_seconds) ? `+${event.elapsed_seconds} 秒` : "时间未记录";
  const message = document.createElement("p");
  message.className = "detail-message";
  message.textContent = EVENT_EXPLANATIONS[eventKey(event)] || "来自历史运行记录的事件。";
  content.append(badge, message);

  if (event.event === "test_run") {
    addDetailLine(content, "测试轮次", String(event.attempt));
    addDetailLine(content, "退出码", String(event.exit_code));
    const summary = run.sourceKind === "run.v1"
      ? summarizeTestEvent(event)
      : (event.success ? run.final_test : run.first_test);
    addDetailLine(content, "记录结果", formatTestSummary(summary));
  } else if (event.event === "policy_decision") {
    addDetailLine(content, "决策", POLICY_RESULT_LABELS[event.result] || event.result);
    const reasonText = event.detail || event.reason || "未记录";
    const reason = reasonText === "baseline test must run before file mutations"
      ? "修改文件前必须先运行基线测试"
      : reasonText === "baseline test completed"
        ? "基线测试已完成"
        : reasonText;
    addDetailLine(content, "原因", reason);
    if (event.tool) addDetailLine(content, "工具", event.tool);
    if (Number.isInteger(event.call_index)) addDetailLine(content, "工具调用序号", String(event.call_index));
  } else if (event.event === "diff_created") {
    addDetailLine(content, "变更文件", (event.changed_files || run.changed_files).join(", ") || "无变更");
    if (run.formal_result) {
      const formal = run.formal_result;
      if (Array.isArray(formal.expected_files)) addDetailLine(content, "预期文件", formal.expected_files.join(", ") || "无");
      if (Array.isArray(formal.unexpected_files)) addDetailLine(content, "意外文件", formal.unexpected_files.join(", ") || "无");
    }
  } else if (event.event === "run_finished") {
    if (typeof event.completed === "boolean") addDetailLine(content, "运行完成", event.completed ? "是" : "否");
    if (typeof event.tests_passed === "boolean") addDetailLine(content, "最终测试通过", event.tests_passed ? "是" : "否");
    if (typeof event.task_success === "boolean") addDetailLine(content, "正式任务判定", event.task_success ? "成功" : "未成功");
    if (event.outcome) addDetailLine(content, "运行结果分类", event.outcome);
    if (run.formal_result) {
      const result = run.formal_result;
      const success = result.task_success === true ? "成功" : result.task_success === false ? "未成功" : "未知";
      const scope = result.diff_scope_valid === true ? "通过" : result.diff_scope_valid === false ? "未通过" : "未知";
      addDetailLine(content, "正式任务判定", success);
      addDetailLine(content, "文件范围判定", scope);
      if (result.evaluation_status) addDetailLine(content, "评测状态", result.evaluation_status);
      if (Array.isArray(result.unexpected_files) && result.unexpected_files.length) {
        addDetailLine(content, "意外变更", result.unexpected_files.join(", "));
      }
    }
  }
  for (const [key, label] of [["category", "失败类别"], ["attempt", "尝试次数"], ["exit_code", "退出码"], ["status", "状态"]]) {
    if (event[key] !== undefined && event.event !== "test_run") addDetailLine(content, label, String(event[key]));
  }
  if (typeof event.error === "string" && event.error) addExpandableText(content, "错误详情", event.error);
  if (typeof event.output === "string" && event.output) addExpandableText(content, "原始测试输出", event.output);
  elements.detailContent.replaceChildren(content);
}

function addExpandableText(parent, label, value) {
  const details = document.createElement("details");
  details.className = "event-output";
  const summary = document.createElement("summary");
  summary.textContent = label;
  const pre = document.createElement("pre");
  pre.textContent = value.length > 12000 ? `${value.slice(0, 12000)}\n... (显示前 12,000 个字符)` : value;
  details.append(summary, pre);
  parent.append(details);
}

function setLine(target, text, className) {
  const line = document.createElement("span");
  line.className = `code-line ${className}`.trim();
  line.textContent = text || " ";
  target.append(line);
}

function renderCode(beforeSource, afterSource, diff) {
  elements.beforeCode.replaceChildren();
  elements.afterCode.replaceChildren();
  elements.artifactDiff.replaceChildren();
  const importedRun = run.sourceKind === "run.v1";
  elements.codeColumns.hidden = importedRun;
  elements.artifactDiff.hidden = !importedRun;
  if (importedRun) {
    diff.replace(/\r\n/g, "\n").split("\n").forEach((line) => {
      let kind = "";
      if (line.startsWith("+") && !line.startsWith("+++")) kind = "diff-line-added";
      else if (line.startsWith("-") && !line.startsWith("---")) kind = "diff-line-removed";
      else if (line.startsWith("@@") || line.startsWith("diff ")) kind = "diff-line-meta";
      setLine(elements.artifactDiff, line, `diff-line ${kind}`);
    });
    if (diffObjectUrl) URL.revokeObjectURL(diffObjectUrl);
    diffObjectUrl = URL.createObjectURL(new Blob([diff], { type: "text/x-diff;charset=utf-8" }));
    elements.diffLink.href = diffObjectUrl;
    elements.diffLink.download = `${run.run_id}.patch`;
    elements.diffLink.removeAttribute("target");
    elements.diffLink.setAttribute("aria-label", `下载运行记录中的完整 diff，共 ${diff.split("\n").length} 行`);
    return;
  }
  elements.diffLink.href = "./diff.patch";
  elements.diffLink.removeAttribute("download");
  elements.diffLink.target = "_blank";
  elements.diffLink.rel = "noreferrer";
  const removed = new Set(diff.split("\n").filter((line) => line.startsWith("-") && !line.startsWith("---")).map((line) => line.slice(1)));
  const added = new Set(diff.split("\n").filter((line) => line.startsWith("+") && !line.startsWith("+++")).map((line) => line.slice(1)));
  beforeSource.replace(/\r\n/g, "\n").replace(/\n$/, "").split("\n").forEach((line) => {
    setLine(elements.beforeCode, line, removed.has(line) ? "code-line-removed" : "");
  });
  afterSource.replace(/\r\n/g, "\n").replace(/\n$/, "").split("\n").forEach((line) => {
    setLine(elements.afterCode, line, added.has(line) ? "code-line-added" : "");
  });
}

function selectEvent(index) {
  activeIndex = Math.max(0, Math.min(index, run.events.length - 1));
  renderEventList();
  renderDetail(run.events[activeIndex]);
  elements.eventList.querySelector('[aria-current="step"]')?.scrollIntoView({ block: "nearest" });
  elements.previous.disabled = activeIndex === 0;
  elements.next.disabled = activeIndex === run.events.length - 1;
}

function renderRun(nextRun, beforeSource = "", afterSource = "", diff = nextRun.diff || "") {
  stopPlayback();
  run = nextRun;
  activeIndex = 0;
  renderMetrics();
  renderCode(beforeSource, afterSource, diff);
  renderEventList();
  selectEvent(0);
}

async function loadSelectedRuns(files) {
  try {
    const records = await Promise.all(files.map(async (file) => ({
      name: file.name,
      record: JSON.parse(await file.text()),
    })));
    const runRecords = records.filter(({ record }) => record.schema_version === "run.v1");
    const formalRecords = records.filter(({ record }) => record.schema_version === "formal-model-result.v1");
    if (runRecords.length !== 1 || formalRecords.length > 1 || records.length !== runRecords.length + formalRecords.length) {
      throw new Error("请选择一个 run.v1 文件，可再选一个对应的 formal-model-result.v1 文件。");
    }
    const formalResult = formalRecords.length ? formalRecords[0].record : null;
    const imported = normalizeRunArtifact(runRecords[0].record, formalResult);
    renderRun(imported);
    const sourceNames = records.map(({ name }) => name).join(" + ");
    setLoadStatus(`已载入 ${sourceNames}`, "loaded");
  } catch (error) {
    setLoadStatus(`载入失败：${error.message}`, "error");
  } finally {
    elements.runFile.value = "";
  }
}

function stopPlayback() {
  if (playTimer !== null) window.clearInterval(playTimer);
  playTimer = null;
  elements.play.textContent = "播放时间线";
  elements.play.setAttribute("aria-pressed", "false");
}

function startPlayback() {
  if (activeIndex >= run.events.length - 1) selectEvent(0);
  elements.play.textContent = "暂停播放";
  elements.play.setAttribute("aria-pressed", "true");
  playTimer = window.setInterval(() => {
    if (activeIndex >= run.events.length - 1) {
      stopPlayback();
      return;
    }
    selectEvent(activeIndex + 1);
  }, 1400);
}

async function loadViewer() {
  const [runResponse, diffResponse, beforeResponse, afterResponse] = await Promise.all([
    fetch("./recorded-run.json"),
    fetch("./diff.patch"),
    fetch("../../examples/recovery_csv_project/row.py"),
    fetch("./row.fixed.py"),
  ]);
  if (![runResponse, diffResponse, beforeResponse, afterResponse].every((response) => response.ok)) {
    throw new Error("无法加载历史运行记录或源码文件。");
  }
  run = await runResponse.json();
  const diff = await diffResponse.text();
  const beforeSource = await beforeResponse.text();
  const afterSource = await afterResponse.text();
  if (run.schema_version !== "showcase-replay.v1" || run.events.length === 0) {
    throw new Error("演示记录格式不受支持或没有事件。");
  }
  run.sourceKind = "historical-summary";
  renderMetrics();
  renderCode(beforeSource, afterSource, diff);
  renderEventList();
  elements.detailTitle.textContent = "选择一个事件";
  elements.copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText("uv run python -m evals.showcase");
      elements.copy.textContent = "已复制";
    } catch {
      elements.copy.textContent = "无法复制";
    }
    window.setTimeout(() => { elements.copy.textContent = "复制命令"; }, 1800);
  });
  elements.runFile.addEventListener("change", () => {
    const files = Array.from(elements.runFile.files || []);
    if (files.length) loadSelectedRuns(files);
  });
  elements.previous.addEventListener("click", () => selectEvent(activeIndex - 1));
  elements.next.addEventListener("click", () => selectEvent(activeIndex + 1));
  elements.play.addEventListener("click", () => (playTimer === null ? startPlayback() : stopPlayback()));
  document.addEventListener("keydown", (event) => {
    if (event.target instanceof HTMLButtonElement || event.target instanceof HTMLAnchorElement) return;
    if (event.key === "ArrowLeft") selectEvent(activeIndex - 1);
    if (event.key === "ArrowRight") selectEvent(activeIndex + 1);
    if (event.key === " ") {
      event.preventDefault();
      playTimer === null ? startPlayback() : stopPlayback();
    }
  });
  window.addEventListener("beforeunload", stopPlayback);
  elements.diffLink.setAttribute("aria-label", `打开历史 diff，共 ${diff.split("\n").length} 行`);
  selectEvent(0);
}

loadViewer().catch((error) => {
  const message = document.createElement("p");
  message.className = "noscript";
  message.textContent = `无法加载历史运行记录：${error.message}`;
  document.querySelector("main").prepend(message);
});
