import { $, api, list, action, notify } from "./client.js";
import { copyPlainText, legacyCopyPlainText } from "./clipboard.js";

let selected;
// 每笔反馈一个独立状态槽：旧复制请求晚完成时只更新它自己的编号。
const copyStateById = new Map();

function recordLabel(item) {
  return `研判反馈 #${item.id}`;
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function syncCopyReceipt(item, result, outcome) {
  try {
    const response = await fetch("/api/excerpts/copy-sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source_ref: `triage:${item.id}`,
        source_label: recordLabel(item),
        text: item.text,
        source_surface: "desk",
        source_module: "triage",
        author: "研判台",
        request_token: result.token,
        outcome,
        channel: result.channel,
      }),
    });
    if (!response.ok) throw new Error(`copy-sync ${response.status}`);
    await refreshRegistry();
  } catch {
    // 清单同步失败不影响剪贴板本身；行内回执仍带编号。
  }
}

function setCopyStatus(statusEl, kind, message) {
  statusEl.textContent = message;
  statusEl.className = `copy-status copy-status-${kind}`;
}

async function copyItem(item, refs) {
  const { statusEl, fallbackBox, fallbackText } = refs;
  const label = recordLabel(item);
  copyStateById.set(item.id, { phase: "copying" });
  fallbackBox.hidden = true;
  setCopyStatus(statusEl, "info", `正在复制 ${label}…`);

  const result = await copyPlainText(item.text);

  if (result.ok) {
    copyStateById.set(item.id, { phase: "done", ok: true, token: result.token });
    setCopyStatus(
      statusEl,
      "ok",
      `已复制 ${label} 的真实原文（纯文本${result.channel === "exec-command" ? "·备用通道" : ""}，段落换行保留），可粘贴到外部编辑器`,
    );
    await syncCopyReceipt(item, result, "success");
    return;
  }

  // 授权被拒绝/通道不可用：只展示本笔文本备用操作，不显示复制成功。
  copyStateById.set(item.id, { phase: "done", ok: false, outcome: result.outcome, token: result.token });
  fallbackText.value = item.text;
  fallbackBox.hidden = false;
  setCopyStatus(
    statusEl,
    "warn",
    result.outcome === "denied"
      ? `剪贴板授权被拒绝，未能写入剪贴板；仅提供 ${label} 的本笔文本备用操作`
      : `自动复制被阻止；仅提供 ${label} 的本笔文本备用操作`,
  );
  await syncCopyReceipt(item, result, result.outcome);
}

function buildCopyControls(item) {
  const wrap = document.createElement("div");
  wrap.className = "copy-controls";

  const copyBtn = document.createElement("button");
  copyBtn.type = "button";
  copyBtn.className = "secondary copy-btn";
  copyBtn.textContent = "复制本条原文";
  copyBtn.dataset.testid = `desk-copy-${item.id}`;
  copyBtn.dataset.recordId = String(item.id);

  const statusEl = document.createElement("p");
  statusEl.className = "copy-status";
  statusEl.dataset.testid = `desk-copy-status-${item.id}`;
  statusEl.dataset.recordId = String(item.id);
  statusEl.setAttribute("aria-live", "polite");

  const fallbackBox = document.createElement("div");
  fallbackBox.className = "copy-fallback";
  fallbackBox.hidden = true;
  fallbackBox.dataset.testid = `desk-copy-fallback-${item.id}`;

  const fallbackText = document.createElement("textarea");
  fallbackText.readOnly = true;
  fallbackText.className = "fallback-text preserve-lines";
  fallbackText.rows = 6;
  fallbackText.dataset.testid = `desk-copy-fallback-text-${item.id}`;
  fallbackText.setAttribute("aria-label", `${recordLabel(item)} 的备用原文`);

  const fallbackActions = document.createElement("div");
  fallbackActions.className = "fallback-actions";

  const selectBtn = document.createElement("button");
  selectBtn.type = "button";
  selectBtn.className = "secondary small";
  selectBtn.textContent = "全选本笔文本";
  selectBtn.dataset.testid = `desk-copy-select-${item.id}`;
  selectBtn.addEventListener("click", () => {
    fallbackText.focus();
    fallbackText.select();
    fallbackText.setSelectionRange(0, fallbackText.value.length);
  });

  const execBtn = document.createElement("button");
  execBtn.type = "button";
  execBtn.className = "secondary small";
  execBtn.textContent = "备用通道复制";
  execBtn.dataset.testid = `desk-copy-exec-${item.id}`;
  execBtn.addEventListener("click", () => {
    const ok = legacyCopyPlainText(fallbackText.value);
    setCopyStatus(
      statusEl,
      ok ? "ok" : "warn",
      ok
        ? `已通过备用通道复制 ${recordLabel(item)} 的本笔原文（纯文本）`
        : `备用通道仍被阻止，请全选文本后按 Ctrl+C 复制 ${recordLabel(item)}`,
    );
  });

  const retryBtn = document.createElement("button");
  retryBtn.type = "button";
  retryBtn.className = "small";
  retryBtn.textContent = "重试复制";
  retryBtn.dataset.testid = `desk-copy-retry-${item.id}`;

  const refs = { statusEl, fallbackBox, fallbackText };
  copyBtn.addEventListener("click", () => void copyItem(item, refs));
  retryBtn.addEventListener("click", () => void copyItem(item, refs));

  fallbackActions.append(selectBtn, execBtn, retryBtn);
  fallbackBox.append(
    Object.assign(document.createElement("p"), {
      className: "fallback-hint",
      textContent: `剪贴板授权被拒绝或不可用：下面只有 ${recordLabel(item)} 的文本，不包含其他反馈。`,
    }),
    fallbackText,
    fallbackActions,
  );

  wrap.append(copyBtn, statusEl, fallbackBox);
  return wrap;
}

function select(item) {
  selected = item.id;
  $("result").hidden = false;
  $("prediction").textContent =
    `${item.suggested || "证据不足，待人工复核"} · 样本相似度 ${Math.round(item.score * 100)}%`;
  $("example").textContent = item.example
    ? `相近样本：${item.example}`
    : "没有相同的文本特征";
  $("label").value = item.reviewed || item.suggested || "";
}

async function refreshRegistry() {
  const host = $("registry-items");
  const receiptHost = $("registry-receipts");
  if (!host) return;
  try {
    const board = await (await fetch("/api/excerpts")).json();
    host.replaceChildren();
    for (const material of board.materials) {
      const article = document.createElement("article");
      article.className = "registry-material";
      article.dataset.testid = `desk-registry-item-${material.id}`;
      article.dataset.sourceRef = material.source_ref;
      const head = document.createElement("div");
      head.className = "registry-material-head";
      head.innerHTML =
        `<span class="excerpt-id">${escapeHtml(material.id)}</span>` +
        `<strong class="source-number">${escapeHtml(material.source_label)}</strong>` +
        `<span class="badge badge-${material.status === "已正式引用" ? "ok" : material.status === "待收稿" ? "muted" : "warn"}">${escapeHtml(material.status)}</span>`;
      const text = document.createElement("p");
      text.className = "registry-material-text preserve-lines";
      text.textContent = material.text;
      const meta = document.createElement("p");
      meta.className = "registry-material-meta";
      meta.textContent =
        `来源编号：${material.source_ref} ｜ 作者：${material.author || "—"} ｜ 复制 ${material.copy_count} 次` +
        (material.formal_review_id ? ` ｜ 已引用至研判记录 #${material.formal_review_id}` : "");
      article.append(head, text, meta);
      host.append(article);
    }
    if (receiptHost) {
      receiptHost.replaceChildren();
      for (const receipt of board.receipts.slice(0, 30)) {
        const li = document.createElement("li");
        li.dataset.testid = `desk-receipt-${receipt.id}`;
        li.textContent =
          `[${receipt.outcome}] ${receipt.source_label || receipt.source_ref} ｜ 令牌 ${receipt.request_token || "—"} ｜ ${receipt.created_at}`;
        receiptHost.append(li);
      }
    }
  } catch {
    host.textContent = "摘录清单暂不可用（后端未连接），复制仍可使用。";
  }
}

async function refresh() {
  const data = await api("/api/triage/recent");
  if (!$("label").options.length)
    $("label").replaceChildren(
      new Option("请选择主题", ""),
      ...data.labels.map((t) => new Option(t, t)),
    );
  list(
    data.items,
    (el, row) => {
      const text = document.createElement("p");
      text.className = "feedback-original preserve-lines";
      text.textContent = row.text;
      const open = document.createElement("button");
      open.className = "secondary";
      open.textContent = row.reviewed
        ? `查看复核 · ${row.reviewed}`
        : `复核 · ${row.suggested || "待判断"}`;
      open.dataset.testid = `desk-open-${row.id}`;
      open.onclick = () => select(row);
      const copyControls = buildCopyControls(row);
      el.append(text, open, copyControls);
    },
    "尚无反馈。",
  );
  await refreshRegistry();
}
action($("form"), "submit", async () => {
  const item = await api("/api/triage/predict", { text: $("message").value });
  await refresh();
  select(item);
  notify("预测已保存");
});
action($("review"), "submit", async () => {
  if (!$("label").value) throw new Error("请选择确认的主题");
  await api(`/api/triage/${selected}/review`, { label: $("label").value });
  await refresh();
  notify("复核已保存，后续判断将使用该样本");
});
refresh().catch((e) => notify(e.message, true));
