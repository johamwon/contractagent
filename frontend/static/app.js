"use strict";

// ---------------- 工具 ----------------
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => (s ?? "").toString()
  .replace(/&/g, "&amp;")
  .replace(/</g, "&lt;")
  .replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;")
  .replace(/'/g, "&#39;");
const icon = (name, cls = "") => `<svg class="ic ${cls}"><use href="#i-${name}"/></svg>`;

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch (e) {}
    throw new Error(msg);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res.text();
}
const jpost = (p, body) => api(p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
const jput = (p, body) => api(p, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
const jdel = (p) => api(p, { method: "DELETE" });

// ================ 轻量 Modal / Toast（替代原生 alert/confirm/prompt） ================
(function injectUIStyle() {
  const css = `
  .ui-overlay{position:fixed;inset:0;background:rgba(0,0,0,.4);display:flex;align-items:center;justify-content:center;z-index:1000;animation:uiFade .15s}
  .ui-modal{background:#fff;border-radius:16px;padding:24px;max-width:420px;width:90%;box-shadow:0 20px 60px rgba(0,0,0,.25)}
  .ui-title{font-weight:700;font-size:1.05rem;margin-bottom:8px;color:#191c1e}
  .ui-body{color:#434655;font-size:.9rem;line-height:1.6;margin-bottom:16px;white-space:pre-wrap}
  .ui-input{width:100%;padding:10px 12px;border:1px solid #c3c6d7;border-radius:10px;font-size:.9rem;margin-bottom:16px;box-sizing:border-box}
  .ui-input:focus{outline:none;border-color:#004ac6;box-shadow:0 0 0 3px rgba(0,74,198,.15)}
  .ui-actions{display:flex;gap:10px;justify-content:flex-end}
  .ui-btn{padding:8px 18px;border-radius:10px;font-size:.875rem;font-weight:600;border:1px solid #c3c6d7;background:#fff;color:#434655;cursor:pointer}
  .ui-btn:hover{background:#f2f4f6}
  .ui-btn-primary{background:#004ac6;color:#fff;border-color:#004ac6}
  .ui-btn-primary:hover{filter:brightness(1.1)}
  #ui-toasts{position:fixed;top:20px;left:50%;transform:translateX(-50%);z-index:1100;display:flex;flex-direction:column;gap:8px;align-items:center}
  .ui-toast{padding:10px 20px;border-radius:10px;font-size:.875rem;font-weight:500;color:#fff;background:#191c1e;box-shadow:0 8px 24px rgba(0,0,0,.2);opacity:0;transform:translateY(-10px);transition:all .25s}
  .ui-toast.show{opacity:1;transform:translateY(0)}
  .ui-toast-success{background:#10B981}.ui-toast-error{background:#EF4444}.ui-toast-info{background:#191c1e}
  @keyframes uiFade{from{opacity:0}to{opacity:1}}`;
  const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
})();
const UI = {
  _overlay(inner) {
    const ov = document.createElement("div");
    ov.className = "ui-overlay";
    ov.innerHTML = `<div class="ui-modal">${inner}</div>`;
    document.body.appendChild(ov);
    return ov;
  },
  toast(msg, kind = "info") {
    let host = document.querySelector("#ui-toasts");
    if (!host) { host = document.createElement("div"); host.id = "ui-toasts"; document.body.appendChild(host); }
    const t = document.createElement("div");
    t.className = "ui-toast ui-toast-" + kind; t.textContent = msg;
    host.appendChild(t);
    requestAnimationFrame(() => t.classList.add("show"));
    setTimeout(() => { t.classList.remove("show"); setTimeout(() => t.remove(), 300); }, 3000);
  },
  alert(msg, title = "提示") {
    return new Promise(resolve => {
      const ov = UI._overlay(`<h3 class="ui-title">${esc(title)}</h3><p class="ui-body">${esc(msg)}</p>
        <div class="ui-actions"><button class="ui-btn ui-btn-primary" data-ok>确定</button></div>`);
      const close = () => { ov.remove(); resolve(); };
      ov.querySelector("[data-ok]").onclick = close;
      ov.onclick = e => { if (e.target === ov) close(); };
    });
  },
  confirm(msg, title = "确认") {
    return new Promise(resolve => {
      const ov = UI._overlay(`<h3 class="ui-title">${esc(title)}</h3><p class="ui-body">${esc(msg)}</p>
        <div class="ui-actions"><button class="ui-btn" data-cancel>取消</button><button class="ui-btn ui-btn-primary" data-ok>确定</button></div>`);
      const done = v => { ov.remove(); resolve(v); };
      ov.querySelector("[data-ok]").onclick = () => done(true);
      ov.querySelector("[data-cancel]").onclick = () => done(false);
      ov.onclick = e => { if (e.target === ov) done(false); };
    });
  },
  prompt(msg, def = "", title = "输入") {
    return new Promise(resolve => {
      const ov = UI._overlay(`<h3 class="ui-title">${esc(title)}</h3><p class="ui-body">${esc(msg)}</p>
        <input class="ui-input" value="${esc(def)}">
        <div class="ui-actions"><button class="ui-btn" data-cancel>取消</button><button class="ui-btn ui-btn-primary" data-ok>确定</button></div>`);
      const inp = ov.querySelector(".ui-input"); inp.focus(); inp.select();
      const done = v => { ov.remove(); resolve(v); };
      ov.querySelector("[data-ok]").onclick = () => done(inp.value);
      ov.querySelector("[data-cancel]").onclick = () => done(null);
      inp.addEventListener("keydown", e => { if (e.key === "Enter") done(inp.value); if (e.key === "Escape") done(null); });
      ov.onclick = e => { if (e.target === ov) done(null); };
    });
  },
};
const confirmDialog = (msg, title) => UI.confirm(msg, title);
const alertDialog = (msg, title) => UI.alert(msg, title);
const promptDialog = (msg, def, title) => UI.prompt(msg, def, title);
const toast = (msg, kind) => UI.toast(msg, kind);

const STATUS_CN = { new: "排队中", parsing: "解析中", extracting: "抽取中", indexing: "索引中", ready: "就绪", error: "失败" };
const isProcessing = (s) => ["new", "parsing", "extracting", "indexing"].includes(s);
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

// ================ 机器人助手 · 小契 ================
const Bot = {
  _t: null,
  _set(text, mood) {
    const sp = $("#botSpeech");
    if (text != null && sp) { sp.textContent = text; sp.classList.remove("pop"); void sp.offsetWidth; sp.classList.add("pop"); }
    if (mood) $("#bot").className = "bot " + mood;
  },
  idle(text) { clearTimeout(this._t); this._set(text || "我在这儿，随时帮你～", "idle"); },
  think(text) { clearTimeout(this._t); this._set(text, "thinking"); },
  happy(text, then) { clearTimeout(this._t); this._set(text, "happy"); this._t = setTimeout(() => this.idle(then), 4500); },
  sad(text) { clearTimeout(this._t); this._set(text, "sad"); this._t = setTimeout(() => this.idle(), 5000); },
};

// ---------------- 视图切换 ----------------
const PAGE_TITLES = { contracts: "合同管理", reminders: "提醒看板", settings: "系统设置" };
function showView(name) {
  clearTimeout(detailPoll);
  $$(".view").forEach(v => v.classList.remove("active"));
  $(`#view-${name}`)?.classList.add("active");
  $$(".tab").forEach(t => t.classList.toggle("active", t.dataset.view === name));
  if (PAGE_TITLES[name]) $("#pageTitle").textContent = PAGE_TITLES[name];
  if (name === "contracts") loadContracts();
  if (name === "reminders") loadDashboard();
  if (name === "settings") loadSettings();
}
$$(".tab").forEach(t => t.onclick = () => showView(t.dataset.view));

// ================ 合同台账 ================
let pollTimer = null, LEDGER = [], _wasProc = false;
let viewMode = localStorage.getItem("viewMode") || "table";

function daysUntil(s) { if (!s) return null; const d = new Date(s); return isNaN(d) ? null : Math.ceil((d - new Date()) / 86400000); }
function amtNum(s) { if (!s) return 0; const m = ("" + s).replace(/[,\s]/g, "").match(/[\d.]+/); return m ? parseFloat(m[0]) : 0; }

async function loadContracts() {
  const q = $("#searchBox").value.trim();
  LEDGER = await api("/api/contracts/ledger" + (q ? `?q=${encodeURIComponent(q)}` : ""));
  renderOverview();
  renderCurrentView();
  const proc = LEDGER.filter(c => isProcessing(c.status));
  if (proc.length) { Bot.think(`小契在处理 ${proc.length} 份合同：${proc[0].progress || STATUS_CN[proc[0].status]}…`); _wasProc = true; }
  else if (_wasProc) { _wasProc = false; Bot.happy("都整理好放进台账啦～"); }
  clearTimeout(pollTimer);
  if (proc.length && $("#view-contracts").classList.contains("active")) pollTimer = setTimeout(loadContracts, 3000);
}

function renderOverview() {
  let ready = 0, proc = 0, err = 0, soon = 0, overdue = 0;
  for (const c of LEDGER) {
    if (c.status === "ready") ready++; else if (c.status === "error") err++; else proc++;
    const d = daysUntil(c.expiry_date);
    if (d !== null) { if (d < 0) overdue++; else if (d <= 30) soon++; }
  }
  const ov = (label, val, vcls, extra = "") =>
    `<div class="bg-surface-container-lowest p-4 rounded-xl border border-outline-variant flex flex-col gap-1">
      <span class="text-xs text-on-surface-variant">${label}</span>
      <div class="flex items-baseline gap-2"><span class="text-2xl font-bold ${vcls}">${val}</span>${extra}</div></div>`;
  $("#overview").innerHTML =
    ov("合同总数", LEDGER.length, "text-primary") +
    ov("即将到期·30天", soon, "text-risk-medium", `<span class="text-xs text-on-surface-variant">份</span>`) +
    ov("已逾期", overdue, "text-error-red", overdue ? icon("warning", "text-error-red") : "") +
    ov("就绪", ready, "text-success-green") +
    ov("处理中", proc, "text-processing-blue", proc ? `<span class="spinner"></span>` : "") +
    ov("失败", err, "text-risk-low");
}

function filteredSorted() {
  const fs = $("#filterStatus").value, fe = $("#filterExpiry").value, sb = $("#sortBy").value;
  const rows = LEDGER.filter(c => {
    if (fs === "processing") { if (!isProcessing(c.status)) return false; } else if (fs && c.status !== fs) return false;
    const d = daysUntil(c.expiry_date);
    if (fe === "soon" && !(d !== null && d >= 0 && d <= 30)) return false;
    if (fe === "overdue" && !(d !== null && d < 0)) return false;
    if (fe === "none" && c.expiry_date) return false;
    return true;
  });
  const cmp = {
    created: (a, b) => (b.created_at || "").localeCompare(a.created_at || ""),
    expiry: (a, b) => (a.expiry_date || "9999-99-99").localeCompare(b.expiry_date || "9999-99-99"),
    amount: (a, b) => amtNum(b.amount) - amtNum(a.amount),
    title: (a, b) => (a.title || "").localeCompare(b.title || "", "zh"),
  }[sb] || (() => 0);
  return rows.sort(cmp);
}

function renderCurrentView() {
  $("#viewTable").classList.toggle("active", viewMode === "table");
  $("#viewCards").classList.toggle("active", viewMode === "cards");
  $("#ledgerTable").style.display = viewMode === "table" ? "" : "none";
  $("#contractList").style.display = viewMode === "cards" ? "grid" : "none";
  const rows = filteredSorted();
  if (viewMode === "table") renderLedger(rows); else renderCards(rows);
}

function progressPct(status, progress) {
  if (status === "ready") return 100;
  if (status === "error") return null;
  if (status === "new") return 5;
  if (status === "extracting") return 60;
  if (status === "indexing") return 85;
  if (status === "parsing") {
    const m = (progress || "").match(/第\s*(\d+)\s*\/\s*(\d+)\s*页/);
    if (m && +m[2] > 0) return Math.min(55, 20 + Math.round(35 * (+m[1]) / (+m[2])));
    return 25;
  }
  return 10;
}
function progressBarHtml(c) {
  const p = progressPct(c.status, c.progress);
  if (p === null) return "";
  return `<div style="height:5px;background:#e6e8ea;border-radius:3px;overflow:hidden;margin-top:4px"><div style="height:100%;width:${p}%;background:#3B82F6;border-radius:3px;transition:width .4s ease"></div></div>`;
}
function statusPill(c) {
  if (c.status === "ready")
    return `<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-success-green/10 text-success-green text-xs font-bold"><span class="w-1.5 h-1.5 rounded-full bg-success-green"></span>就绪</span>`;
  if (c.status === "error")
    return `<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-error-red/10 text-error-red text-xs font-bold"><span class="w-1.5 h-1.5 rounded-full bg-error-red"></span>失败</span>`;
  return `<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-processing-blue/10 text-processing-blue text-xs font-bold"><span class="spinner" style="width:11px;height:11px"></span>处理中</span>`;
}
function expiryCell(c) {
  if (!c.expiry_date) return `<span class="text-outline">—</span>`;
  const d = daysUntil(c.expiry_date);
  if (d === null) return esc(c.expiry_date);
  const cls = d < 0 ? "text-error-red" : d <= 30 ? "text-risk-medium" : "text-success-green";
  const tip = d < 0 ? `逾期 ${-d} 天` : d === 0 ? "今天到期" : `剩 ${d} 天`;
  return `<div class="${d < 0 ? "text-error-red font-semibold" : "text-on-surface"}">${esc(c.expiry_date)}</div><div class="text-xs ${cls} font-medium">${tip}</div>`;
}

function renderLedger(rows) {
  const box = $("#ledgerTable");
  if (!rows.length) { box.innerHTML = emptyHint("无符合条件的合同。点「上传合同」或「导入文件夹」让小契帮你建档。"); return; }
  const th = (t, extra = "") => `<th class="px-5 py-3 text-xs font-semibold text-on-surface-variant uppercase tracking-wider ${extra}">${t}</th>`;
  box.innerHTML = `<div class="bg-surface-container-lowest rounded-xl border border-outline-variant overflow-hidden">
    <div class="overflow-x-auto custom-scrollbar"><table class="w-full text-left border-collapse">
      <thead class="bg-surface-container-low border-b border-outline-variant"><tr>
        ${th("合同名称")}${th("甲方")}${th("乙方")}${th("到期日")}${th("金额", "text-right")}${th("状态", "text-center")}</tr></thead>
      <tbody class="divide-y divide-outline-variant/50">` + rows.map(c => `
        <tr data-id="${c.id}" class="hover:bg-primary/5 cursor-pointer group transition-colors">
          <td class="px-5 py-3"><div class="flex items-center gap-3">
            ${c.status === "error" ? icon("error", "text-error-red") : isProcessing(c.status) ? `<span class="spinner"></span>` : icon("file", "text-outline group-hover:text-primary")}
            <div class="min-w-0 flex-1"><div class="font-medium text-on-surface">${esc(c.title || c.original_filename)}</div>
              ${isProcessing(c.status) ? `<div class="text-xs text-processing-blue">${esc(c.progress || STATUS_CN[c.status])}</div>${progressBarHtml(c)}` : ""}</div></div></td>
          <td class="px-5 py-3 text-sm text-on-surface-variant">${esc(c.party_a) || "—"}</td>
          <td class="px-5 py-3 text-sm text-on-surface-variant">${esc(c.party_b) || "—"}</td>
          <td class="px-5 py-3 text-sm">${expiryCell(c)}</td>
          <td class="px-5 py-3 text-sm text-right font-medium">${esc(c.amount) || '<span class="text-outline">—</span>'}</td>
          <td class="px-5 py-3 text-center">${statusPill(c)}</td>
        </tr>`).join("") + `</tbody></table></div></div>`;
  $$("#ledgerTable tr[data-id]").forEach(tr => tr.onclick = () => openDetail(tr.dataset.id));
}

function renderCards(rows) {
  const box = $("#contractList");
  if (!rows.length) { box.innerHTML = emptyHint("无符合条件的合同。"); return; }
  box.innerHTML = rows.map(c => `
    <div data-id="${c.id}" class="bg-surface-container-lowest rounded-xl border border-outline-variant p-4 cursor-pointer hover:border-primary hover:shadow-sm transition-all">
      <div class="flex items-start justify-between gap-2 mb-2">
        <h4 class="font-semibold text-on-surface">${esc(c.title || c.original_filename)}</h4>${statusPill(c)}</div>
      <div class="text-sm text-on-surface-variant space-y-0.5">
        <div>${esc(c.party_a) || "—"} → ${esc(c.party_b) || "—"}</div>
        ${c.expiry_date ? `<div>到期 ${expiryCell(c)}</div>` : ""}
        ${c.amount ? `<div>${esc(c.amount)}</div>` : ""}</div></div>`).join("");
  $$("#contractList [data-id]").forEach(el => el.onclick = () => openDetail(el.dataset.id));
}
const emptyHint = (t) => `<div class="bg-surface-container-lowest rounded-xl border border-dashed border-outline-variant p-10 text-center text-on-surface-variant">${esc(t)}</div>`;

// 控件
$("#searchBox").addEventListener("input", debounce(loadContracts, 350));
["filterStatus", "filterExpiry", "sortBy"].forEach(id => $("#" + id).addEventListener("change", renderCurrentView));
$("#viewTable").onclick = () => { viewMode = "table"; localStorage.setItem("viewMode", "table"); renderCurrentView(); };
$("#viewCards").onclick = () => { viewMode = "cards"; localStorage.setItem("viewMode", "cards"); renderCurrentView(); };
$("#exportXlsxBtn").onclick = () => exportLedger("xlsx");
$("#exportCsvBtn").onclick = () => exportLedger("csv");
function exportLedger(fmt) { const q = $("#searchBox").value.trim(); window.location = `/api/contracts/export?fmt=${fmt}` + (q ? `&q=${encodeURIComponent(q)}` : ""); }
$("#retryFailedBtn").onclick = async () => {
  const r = await jpost("/api/contracts/reextract_failed");
  $("#uploadHint").textContent = `已重试 ${r.retried} 份失败合同`;
  if (r.retried) { _wasProc = true; Bot.think("我重新读一遍失败的那几份…"); }
  loadContracts();
};
$("#folderImportBtn").onclick = async () => {
  const path = await promptDialog("输入要导入的本机文件夹路径（递归导入其中所有 PDF/Word/图片）：", "", "导入文件夹");
  if (!path) return;
  $("#uploadHint").innerHTML = `<span class="spinner"></span> 扫描并导入 ${esc(path)} …`;
  Bot.think("我去这个文件夹里把合同都收进来…");
  try {
    const r = await jpost("/api/contracts/import_folder", { path });
    $("#uploadHint").textContent = r.imported ? `已导入 ${r.imported}/${r.total_found} 份，后台解析抽取中…` : (r.message || "未找到可导入文件");
    if (r.imported) { _wasProc = true; Bot.think(`收进来 ${r.imported} 份，我开始逐个读…`); } else Bot.idle("这个文件夹里没找到合同呢");
    loadContracts();
  } catch (err) { $("#uploadHint").textContent = "导入失败：" + err.message; Bot.sad("导入没成功，路径对吗？"); }
};
$("#fileInput").addEventListener("change", async (e) => {
  const files = [...e.target.files]; e.target.value = "";
  const hint = $("#uploadHint");
  Bot.think("收到，我开始读这些合同了…");
  for (const f of files) {
    hint.innerHTML = `<span class="spinner"></span> 上传 ${esc(f.name)} …`;
    const fd = new FormData(); fd.append("file", f);
    try { await api("/api/contracts/upload", { method: "POST", body: fd }); }
    catch (err) { hint.textContent = `上传失败：${err.message}`; Bot.sad("这份没上传成功"); return; }
  }
  hint.textContent = `已上传 ${files.length} 份，正在后台解析与抽取…`; _wasProc = true;
  loadContracts();
});
$("#semanticBtn").onclick = async () => {
  const q = $("#searchBox").value.trim(); const box = $("#semanticResults");
  if (!q) { box.innerHTML = ""; return; }
  box.innerHTML = `<p class="text-sm text-on-surface-variant"><span class="spinner"></span> 检索中…</p>`;
  Bot.think("我在所有合同里语义检索…");
  try {
    const hits = await api(`/api/search?q=${encodeURIComponent(q)}`);
    box.innerHTML = `<div class="bg-surface-container-lowest rounded-xl border border-outline-variant p-4"><h3 class="font-bold mb-2">语义检索结果</h3>` +
      (hits.length ? hits.map(h => `<div class="flex items-center gap-2 py-2 border-b border-outline-variant/40 last:border-0">
        <div class="flex-1 text-sm"><b>${esc(h.contract_title)}</b>（第${h.page}页）<div class="text-on-surface-variant">${esc(h.text.slice(0, 120))}…</div></div>
        <button class="text-primary text-sm hover:underline" onclick="openDetail('${h.contract_id}')">查看</button></div>`).join("")
        : `<p class="text-sm text-on-surface-variant">无匹配。</p>`) + `</div>`;
    Bot.happy("找到这些相关片段～");
  } catch (err) { box.innerHTML = `<p class="text-sm text-on-surface-variant">检索失败：${esc(err.message)}</p>`; Bot.sad("检索出错了"); }
};

// ================ 合同详情（Tab + 文档高亮视图） ================
let curContract = null, curText = "", detailPoll = null, DOC_PAGES = [], chatLog = [], docZoom = 100, reviewTimer = null;

function switchDetailTab(name) {
  $$(".dtab").forEach(b => b.classList.toggle("active", b.dataset.dtab === name));
  $$(".dpane").forEach(p => p.classList.add("hidden"));
  $("#dc-" + name).classList.remove("hidden");
}
$$(".dtab").forEach(b => b.onclick = () => switchDetailTab(b.dataset.dtab));
$("#docZoomIn").onclick = () => { docZoom = Math.min(180, docZoom + 10); applyZoom(); };
$("#docZoomOut").onclick = () => { docZoom = Math.max(70, docZoom - 10); applyZoom(); };
function applyZoom() { $("#docViewer").style.fontSize = (14 * docZoom / 100) + "px"; $("#docZoom").textContent = docZoom + "%"; }

async function openDetail(cid) {
  showOnly("detail"); $("#pageTitle").textContent = "合同详情"; clearTimeout(detailPoll); clearTimeout(reviewTimer);
  const data = await api(`/api/contracts/${cid}`);
  curContract = data.contract; const c = data.contract;
  $("#docDownload").href = `/api/contracts/${cid}/file`;
  $("#docPageCount").textContent = (c.page_count || 0) + " 页";
  $("#detailHeader").innerHTML = `<div class="flex flex-wrap items-center gap-3">
      <h2 class="text-xl font-bold">${esc(c.title || c.original_filename)}</h2>${statusPill(c)}
      ${c.used_ocr ? `<span class="text-xs bg-secondary-container text-on-secondary-container px-2 py-0.5 rounded-full">OCR</span>` : ""}
      <span class="text-sm text-on-surface-variant">${esc(c.original_filename)}</span>
      <button class="text-on-surface-variant text-sm flex items-center gap-1 hover:text-primary" onclick="reextract('${cid}')">${icon("refresh")}重新抽取</button>
      <button class="text-error-red text-sm flex items-center gap-1 hover:underline" onclick="delContract('${cid}')">${icon("trash")}删除</button>
      ${c.error ? `<span class="text-xs bg-error-red/10 text-error-red px-2 py-0.5 rounded-full">${esc(c.error)}</span>` : ""}</div>`;
  switchDetailTab("fields"); chatGreeting();

  if (isProcessing(c.status)) {
    $("#fieldsBox").innerHTML = procCard(c);
    $("#nodesBox").innerHTML = ""; $("#reviewBox").innerHTML = "";
    $("#docViewer").innerHTML = `<div class="docpage"><div class="docpage-body text-on-surface-variant">小契正在读这份合同…<br><span id="procText"><span class="spinner"></span> ${esc(c.progress || "")}</span></div></div>`;
    Bot.think("小契正在处理：" + (c.progress || "…")); detailPoll = setTimeout(() => pollDetail(cid), 2500); return;
  }

  renderFields(cid, data.fields);
  renderTimeline(cid, data.nodes);
  renderReview(cid, data.findings || []);
  curText = "";
  if (c.status === "ready") { const t = await api(`/api/contracts/${cid}/text`); curText = t.full_text || ""; }
  renderDocViewer(curText, data.fields); animateOcrBar();
}
const procCard = (c) => { const p = progressPct(c.status, c.progress); return `<div class="flex gap-3 items-start bg-primary/5 border border-primary/20 rounded-xl p-4">
  <div class="text-3xl animate-bounce">🤖</div><div class="flex-1"><div class="font-bold">小契正在处理…</div>
  <div id="procText" class="text-primary text-sm mt-1 flex items-center gap-2"><span class="spinner"></span> ${esc(c.progress || "准备中…")}</div>
  <div style="height:6px;background:#e6e8ea;border-radius:3px;overflow:hidden;margin-top:8px;max-width:280px"><div id="procBar" style="height:100%;width:${p ?? 5}%;background:#3B82F6;border-radius:3px;transition:width .4s ease"></div></div>
  <div class="text-xs text-on-surface-variant mt-1">扫描件 OCR 较慢，请耐心等我读完～</div></div></div>`; };
function animateOcrBar() { const b = $("#ocrBar"); if (!b) return; b.style.opacity = "1"; b.style.width = "0"; requestAnimationFrame(() => { b.style.width = "100%"; }); setTimeout(() => { b.style.opacity = "0"; }, 1100); }

async function pollDetail(cid) {
  try {
    const s = await api(`/api/contracts/${cid}/status`);
    if (isProcessing(s.status)) {
      const pt = $("#procText"); if (pt) pt.innerHTML = `<span class="spinner"></span> ${esc(s.progress || "处理中…")}`;
      const pb = $("#procBar"); if (pb) { const pct = progressPct(s.status, s.progress); if (pct !== null) pb.style.width = pct + "%"; }
      Bot.think("小契正在处理：" + (s.progress || "…")); detailPoll = setTimeout(() => pollDetail(cid), 2500);
    } else { Bot[s.status === "ready" ? "happy" : "sad"](s.status === "ready" ? "这份合同我看完啦～" : "这份没能读出来，可能是加密件"); openDetail(cid); }
  } catch (e) { detailPoll = setTimeout(() => pollDetail(cid), 3000); }
}
function showOnly(name) { $$(".view").forEach(v => v.classList.remove("active")); $(`#view-${name}`).classList.add("active"); }
$("#backToList").onclick = () => showView("contracts");

// ---- 字段卡片 ----
function renderFields(cid, fields) {
  $("#fieldsBox").innerHTML = fields.map(f => {
    const hasLoc = f.char_start != null;
    return `<div class="p-3 rounded-xl border border-outline-variant hover:border-primary transition-colors group">
      <div class="flex justify-between items-start mb-0.5">
        <span class="text-xs font-semibold text-on-surface-variant uppercase tracking-wide">${esc(f.label)}</span>
        ${hasLoc ? `<button class="locbtn text-primary opacity-0 group-hover:opacity-100 transition-opacity" data-key="${f.field_key}" title="在原文中定位">${icon("target", "w-[18px] h-[18px]")}</button>` : ""}</div>
      <p class="font-semibold ${f.field_key === "amount" ? "text-primary" : "text-on-surface"}">${esc(f.field_value) || '<span class="text-outline font-normal">—</span>'}</p></div>`;
  }).join("");
  $$("#fieldsBox .locbtn").forEach(b => b.onclick = () => locate(b.dataset.key));
}

// ---- 文档高亮视图 ----
function renderDocViewer(fullText, fields) {
  const viewer = $("#docViewer");
  if (!fullText) { viewer.innerHTML = `<div class="text-on-surface-variant text-sm p-8">（暂无可显示的原文）</div>`; DOC_PAGES = []; return; }
  const re = /=====\s*第\s*(\d+)\s*页\s*=====/g, ms = [...fullText.matchAll(re)];
  let pages = [];
  if (!ms.length) pages = [{ no: 1, start: 0, end: fullText.length }];
  else for (let i = 0; i < ms.length; i++) pages.push({ no: +ms[i][1], start: ms[i].index + ms[i][0].length, end: i + 1 < ms.length ? ms[i + 1].index : fullText.length });
  DOC_PAGES = pages;
  const ranges = (fields || []).filter(f => f.char_start != null && f.char_end != null && f.field_value)
    .map(f => ({ s: f.char_start, e: f.char_end, key: f.field_key })).sort((a, b) => a.s - b.s);
  const clean = []; let last = -1;
  for (const r of ranges) if (r.s >= last) { clean.push(r); last = r.e; }
  applyZoom();
  viewer.innerHTML = pages.map(p => `<div class="docpage" id="docpage-${p.no}"><div class="docpage-no">第 ${p.no} 页</div><div class="docpage-body">${buildPageHtml(fullText, p.start, p.end, clean)}</div></div>`).join("");
}
function buildPageHtml(text, start, end, ranges) {
  let html = "", pos = start;
  for (const r of ranges) {
    if (r.e <= start || r.s >= end) continue;
    const s = Math.max(r.s, start), e = Math.min(r.e, end);
    if (s > pos) html += esc(text.slice(pos, s));
    html += `<mark id="doc-${r.key}" class="docmark">${esc(text.slice(s, e))}</mark>`; pos = e;
  }
  if (pos < end) html += esc(text.slice(pos, end));
  return html || esc(text.slice(start, end));
}
function locate(key) {
  switchDetailTab("fields");
  const el = $("#doc-" + key); if (!el) return;
  el.scrollIntoView({ block: "center", behavior: "smooth" });
  el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
}
function locateOffset(off) {
  if (isNaN(off)) return;
  const p = DOC_PAGES.find(p => off >= p.start && off < p.end) || DOC_PAGES[0];
  if (p) $("#docpage-" + p.no)?.scrollIntoView({ block: "start", behavior: "smooth" });
}

// ---- 节点时间线 + 审核 ----
const NODE_TYPE_CN = { expiry: "到期", effective: "生效", payment: "付款", acceptance: "验收", delivery: "交付", warranty: "质保", notice: "通知", custom: "自定义", other: "事件" };
function renderTimeline(cid, nodes) {
  const pend = nodes.filter(n => n.review_status === "pending").length;
  const badge = $("#nodesPendBadge"); if (badge) { if (pend) { badge.textContent = pend; badge.style.display = ""; } else badge.style.display = "none"; }
  const head = pend ? `<div class="flex items-center gap-2 bg-amber-50 border border-amber-200 rounded-lg p-2 mb-3 text-sm text-amber-800">
      ${icon("warning")} ${pend} 个待审核（确认后才会提醒）
      <button class="ml-auto text-xs bg-risk-medium text-white rounded px-2 py-1" onclick="confirmAllNodes('${cid}')">全部确认</button></div>` : "";
  const items = nodes.map(n => {
    const pending = n.review_status === "pending";
    const st = pending ? { l: "待审核", c: "text-risk-medium", d: "bg-risk-medium", i: "warning" } : { l: "已确认", c: "text-success-green", d: "bg-success-green", i: "checkmark" };
    const tcn = NODE_TYPE_CN[n.node_type] || n.node_type;
    const d = n.node_date ? daysUntil(n.node_date) : null;
    const dtip = n.node_date ? (d < 0 ? `已过${-d}天` : d === 0 ? "今天" : `剩${d}天`) : "待定";
    return `<div class="tl-item">
      <div class="tl-dot ${st.d}">${icon(st.i)}</div>
      <div><div class="text-xs font-bold ${st.c} uppercase">${st.l}${n.node_date ? " · " + esc(n.node_date) : ""} · ${dtip}</div>
        <div class="flex items-center gap-2 flex-wrap mt-0.5">
          <h4 class="font-bold text-on-surface text-sm">${esc(n.title)} <span class="text-xs text-on-surface-variant font-normal">[${tcn}${n.source === "manual" ? "·手动" : ""}]</span></h4>
          <label class="text-xs text-on-surface-variant flex items-center gap-1"><input type="checkbox" ${n.enabled ? "checked" : ""} onchange="toggleNode(${n.id},this.checked)">提醒</label>
          <input type="date" value="${n.node_date || ""}" onchange="setNodeDate(${n.id},this.value,'${cid}')" class="text-xs border border-outline-variant rounded px-1.5 py-0.5">
          ${pending ? `<button class="text-xs bg-primary text-white rounded px-2 py-0.5" onclick="confirmNode(${n.id},'${cid}')">确认</button>` : ""}
          <button class="text-error-red hover:bg-error-red/10 rounded p-0.5" onclick="delNode(${n.id},'${cid}')">${icon("x")}</button></div>
        ${n.note ? `<p class="text-sm text-on-surface-variant mt-1">${esc(n.note)}</p>` : ""}</div></div>`;
  }).join("");
  $("#nodesBox").innerHTML = head + `<div class="tl">${items || '<p class="text-sm text-on-surface-variant">暂无节点</p>'}</div>
    <div class="flex items-center gap-2 mt-3">
      <input id="nnTitle" placeholder="手动加节点名，如：保证金退还" class="flex-1 text-sm border border-outline-variant rounded px-2 py-1.5">
      <input id="nnDate" type="date" class="text-sm border border-outline-variant rounded px-2 py-1.5">
      <button class="text-sm bg-primary text-white rounded px-3 py-1.5 hover:bg-primary-container" onclick="addNode('${cid}')">＋ 添加</button></div>`;
}
async function addNode(cid) {
  const title = $("#nnTitle").value.trim(), node_date = $("#nnDate").value;
  if (!title || !node_date) return;
  await jpost(`/api/contracts/${cid}/nodes`, { node_type: "custom", title, node_date }); openDetail(cid);
}
async function toggleNode(id, on) { await jput(`/api/nodes/${id}`, { enabled: on }); }
async function delNode(id, cid) { await jdel(`/api/nodes/${id}`); openDetail(cid); }
async function setNodeDate(id, val, cid) { await jput(`/api/nodes/${id}`, { node_date: val }); openDetail(cid); }
async function confirmNode(id, cid) { await jpost(`/api/nodes/${id}/confirm`); Bot.happy("好，这个节点纳入提醒了～"); openDetail(cid); }
async function confirmAllNodes(cid) { await jpost("/api/nodes/confirm_all", { contract_id: cid }); Bot.happy("都确认啦，我会盯着这些日子～"); openDetail(cid); }
async function reextract(cid) { Bot.think("好，我重新仔细读一遍这份合同…"); _wasProc = true; await jpost(`/api/contracts/${cid}/reextract`); showView("contracts"); }
async function delContract(cid) { if (!(await confirmDialog("确认删除该合同及其所有数据？", "删除合同"))) return; await jdel(`/api/contracts/${cid}`); showView("contracts"); }

// ---- 对话式问答 ----
function chatGreeting() { chatLog = [{ role: "bot", text: "你好，我是小契。关于这份合同你想了解什么？我可以帮你解读条款、分析风险。" }]; renderChat(); }
function renderChat() {
  const log = $("#qaLog"); if (!log) return;
  log.innerHTML = chatLog.map(m => m.role === "bot"
    ? `<div class="chat-row"><div class="chat-av">${icon("spark")}</div><div class="chat-bub">${esc(m.text)}</div></div>`
    : `<div class="chat-row me"><div class="chat-bub">${esc(m.text)}</div></div>`).join("");
  log.scrollTop = log.scrollHeight;
}
$("#qaBtn").onclick = doQA;
$("#qaInput").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); doQA(); } });
async function doQA() {
  if (!curContract) return; const q = $("#qaInput").value.trim(); if (!q) return;
  $("#qaInput").value = "";
  chatLog.push({ role: "me", text: q });
  const botIdx = chatLog.push({ role: "bot", text: "…思考中（CPU 推理，请稍候）" }) - 1;
  renderChat();
  Bot.think("让我在这份合同里找找…");
  const t0 = Date.now();
  const tick = setInterval(() => { chatLog[botIdx].text = `…思考中（CPU 推理，已 ${Math.round((Date.now() - t0) / 1000)}s）`; renderChat(); }, 1000);
  try {
    const r = await jpost(`/api/contracts/${curContract.id}/qa`, { question: q });
    clearInterval(tick);
    const pages = r.sources?.length ? [...new Set(r.sources.map(s => s.page))].join("、") : "";
    chatLog[botIdx] = { role: "bot", text: r.answer + (pages ? `\n（参考第 ${pages} 页）` : "") };
    renderChat(); Bot.happy("我找到了，看看对不对～");
  } catch (err) { clearInterval(tick); chatLog[botIdx] = { role: "bot", text: "抱歉，没答上来：" + err.message }; renderChat(); Bot.sad("这个问题我没答上来"); }
}

// ---- 风险审查（卡片） ----
function findingsHtml(findings) {
  return findings.map(f => {
    const m = f.severity === "high" ? ["高风险", "bg-risk-high", "text-risk-high", "bg-error-container/20 border-error-red/20"]
      : f.severity === "medium" ? ["中风险", "bg-risk-medium", "text-risk-medium", "bg-surface-container-low border-outline-variant"]
        : ["低风险", "bg-risk-low", "text-risk-low", "bg-surface-container-low border-outline-variant"];
    return `<div class="p-4 rounded-xl border ${m[3]} space-y-1.5 mb-3">
      <div class="flex items-center gap-2"><span class="w-2 h-2 rounded-full ${m[1]}"></span>
        <span class="text-xs font-bold ${m[2]} uppercase">${m[0]} · ${esc(f.category_label)}</span>
        ${f.char_start != null ? `<button class="srclink ml-auto text-primary text-xs flex items-center gap-1 hover:underline" data-s="${f.char_start}">${icon("target", "w-[14px] h-[14px]")}定位</button>` : ""}</div>
      <h4 class="font-bold text-on-surface text-sm">${esc(f.title)}</h4>
      ${f.detail ? `<p class="text-sm text-on-surface-variant leading-relaxed">${esc(f.detail)}</p>` : ""}
      ${f.suggestion ? `<p class="text-xs text-primary bg-primary/5 rounded px-2 py-1.5">💡 ${esc(f.suggestion)}</p>` : ""}</div>`;
  }).join("");
}
function bindFindingSrc() { $$("#reviewBox .srclink").forEach(s => s.onclick = () => locateOffset(parseInt(s.dataset.s))); }
function renderReview(cid, findings) {
  $("#reviewBtn").onclick = async () => {
    if (findings.length && !(await confirmDialog("已有审查结果，重新运行将覆盖现有结果。确认重新审查？"))) return;
    runReview(cid);
  };
  $("#reviewBox").innerHTML = findings.length ? findingsHtml(findings) : `<p class="text-sm text-on-surface-variant">尚未审查。点「运行审查」做缺失条款检查 + AI 风险标注。</p>`;
  bindFindingSrc();
}
async function runReview(cid) {
  const box = $("#reviewBox");
  box.innerHTML = `<p class="text-sm text-on-surface-variant"><span class="spinner"></span> 审查中（CPU 推理，请稍候）…</p>`;
  Bot.think("我在逐条审查风险，要花几分钟，别急～");
  try {
    await jpost(`/api/contracts/${cid}/review`);   // 触发后台审查，立即返回
    pollReview(cid, Date.now());
  } catch (err) { box.innerHTML = `<p class="text-sm text-on-surface-variant">审查失败：${esc(err.message)}</p>`; Bot.sad("审查中断了"); }
}
async function pollReview(cid, startedAt) {
  clearTimeout(reviewTimer);
  let r;
  try { r = await api(`/api/contracts/${cid}/review_status`); }
  catch (e) { reviewTimer = setTimeout(() => pollReview(cid, startedAt), 3000); return; }
  const box = $("#reviewBox");
  if (r.status === "running") {
    const sec = Math.round((Date.now() - startedAt) / 1000);
    box.innerHTML = `<p class="text-sm text-on-surface-variant"><span class="spinner"></span> 审查中（CPU 推理，已 ${sec}s，通常 1–3 分钟）…</p>`;
    reviewTimer = setTimeout(() => pollReview(cid, startedAt), 2000);
  } else if (r.status === "error") {
    box.innerHTML = `<p class="text-sm text-on-surface-variant">审查失败，请重试。</p>`; Bot.sad("审查中断了");
  } else {
    const fs = r.findings || [];
    box.innerHTML = fs.length ? findingsHtml(fs) : `<p class="text-sm text-on-surface-variant">未发现明显风险或缺失条款。</p>`;
    bindFindingSrc(); Bot.happy(fs.length ? `审查完啦，标出 ${fs.length} 处要注意～` : "审查完啦，没发现明显风险～");
  }
}

// ================ 提醒看板 ================
const NODE_ICON = { payment: "money", expiry: "clock", effective: "calendar", acceptance: "checkmark", delivery: "folder", warranty: "shield", notice: "bell", custom: "calendar", other: "calendar" };

async function loadDashboard() {
  const [items, pending, channels, sys] = await Promise.all([
    api("/api/reminders/dashboard"), api("/api/reminders/pending"), api("/api/channels"), api("/api/system"),
  ]);
  updateNavPending(pending.length);
  renderPendingCards(pending);
  renderConfirmedGroups(items);
  renderChannelStatus(channels, sys);
  renderInsight(items, pending);
}

function renderPendingCards(pending) {
  const sec = $("#pendingSection"), box = $("#pendingScroll");
  $("#pendingCount").textContent = pending.length ? `（${pending.length}）` : "";
  if (!pending.length) { sec.style.display = "none"; return; }
  sec.style.display = "";
  box.innerHTML = pending.map(it => `<div class="min-w-[300px] snap-start glass-card p-5 rounded-2xl flex flex-col justify-between hover:shadow-xl transition-all">
    <div>
      <div class="flex justify-between items-start mb-3">
        <span class="bg-primary-fixed text-on-primary-fixed-variant px-2 py-1 rounded text-xs font-bold">${esc(it.node_type_label)}</span>
        <span class="text-risk-medium font-semibold flex items-center gap-1 text-sm">${icon("calendar", "w-[14px] h-[14px]")} ${it.has_date ? esc(it.node_date) : "待定"}</span></div>
      <h4 class="font-semibold cursor-pointer hover:text-primary truncate" onclick="openDetail('${it.contract_id}')">${esc(it.contract_title || "")}</h4>
      <p class="text-sm text-on-surface-variant mt-1 line-clamp-2">${esc(it.title)}${it.note ? " · " + esc(it.note) : ""}</p></div>
    <div class="mt-5 flex gap-2">
      <button class="flex-1 bg-primary text-white py-2 rounded-lg text-sm font-semibold hover:brightness-110 active:scale-95 transition-all" onclick="confirmNodeDash(${it.id})">确认节点</button>
      <button class="flex-1 border border-outline-variant text-on-surface-variant py-2 rounded-lg text-sm font-semibold hover:bg-white transition-all" onclick="editNodeDate(${it.id})">修改日期</button></div></div>`).join("");
}

function confirmedRow(it) {
  const d = it.days_until, urgent = d <= 7;
  const avatar = urgent ? "bg-error-container text-on-error-container" : "bg-secondary-container text-on-secondary-container";
  const pill = d < 0 ? `<span class="text-error-red font-bold text-xs bg-error-container/30 px-3 py-1 rounded-full whitespace-nowrap">逾期 ${-d} 天</span>`
    : d === 0 ? `<span class="text-error-red font-bold text-xs bg-error-container/30 px-3 py-1 rounded-full whitespace-nowrap">今天到期</span>`
      : urgent ? `<span class="text-error-red font-bold text-xs bg-error-container/30 px-3 py-1 rounded-full whitespace-nowrap">剩 ${d} 天</span>`
        : `<span class="text-on-surface-variant text-sm whitespace-nowrap">${esc(it.node_date)}</span>`;
  return `<div class="p-4 flex items-center justify-between gap-3 hover:bg-surface-container-low transition-colors cursor-pointer" onclick="openDetail('${it.contract_id}')">
    <div class="flex items-center gap-4 min-w-0">
      <div class="w-10 h-10 rounded-lg ${avatar} flex items-center justify-center shrink-0">${icon(NODE_ICON[it.node_type] || "calendar")}</div>
      <div class="min-w-0"><p class="font-semibold text-on-surface truncate">${esc(it.contract_title || "")} — ${esc(it.title)}</p>
        <p class="text-xs text-on-surface-variant">${esc(it.node_date)} · ${esc(it.node_type_label)}</p></div></div>
    ${pill}</div>`;
}
function renderConfirmedGroups(items) {
  const box = $("#dashboard");
  if (!items.length) { box.innerHTML = emptyHint("暂无已确认提醒。确认上方待审核节点后会出现在这里。"); return; }
  const g = { overdue: [], week: [], month: [], later: [] };
  for (const it of items) { const d = it.days_until; if (d < 0) g.overdue.push(it); else if (d <= 7) g.week.push(it); else if (d <= 30) g.month.push(it); else g.later.push(it); }
  const G = [["overdue", "已逾期", "text-error-red", "warning"], ["week", "本周到期", "text-error-red", "warning"], ["month", "30 天内", "text-risk-medium", "calendar"], ["later", "更远", "text-on-surface-variant", "clock"]];
  box.innerHTML = G.filter(([k]) => g[k].length).map(([k, name, cls, ic]) =>
    `<div class="space-y-2"><div class="flex items-center gap-2 ${cls} font-bold">${icon(ic)}<span>${name}（${g[k].length}）</span></div>
      <div class="bg-surface-container-lowest border border-outline-variant rounded-2xl divide-y divide-outline-variant overflow-hidden">${g[k].map(confirmedRow).join("")}</div></div>`).join("");
}

function renderChannelStatus(channels, sys) {
  const box = $("#channelStatus");
  const rows = channels.length ? channels.map(c => `<div class="flex items-center justify-between p-3 bg-surface-container-low rounded-xl">
    <div class="flex items-center gap-2 text-sm font-medium">${icon("bell", "text-on-surface-variant")} ${CH_NAME[c.type] || c.type}${c.name ? " · " + esc(c.name) : ""}</div>
    <span class="h-2.5 w-2.5 rounded-full ${c.enabled ? "bg-success-green" : "bg-outline-variant"}"></span></div>`).join("")
    : `<p class="text-sm text-on-surface-variant">未配置渠道，去「系统设置」添加钉钉 / 飞书 / 企微 Webhook。</p>`;
  box.innerHTML = rows + `<p class="text-xs text-on-surface-variant flex items-center gap-1 pt-1">${icon("clock", "w-[14px] h-[14px]")} 下次自动扫描：每日 ${sys.scan_time || "09:00"}</p>`;
}

function renderInsight(items, pending) {
  const overdue = items.filter(i => i.days_until < 0).length;
  const soon = items.filter(i => i.days_until >= 0 && i.days_until <= 30).length;
  let t = `当前 <b class="text-primary">${items.length}</b> 个已确认提醒、<b class="text-risk-medium">${pending.length}</b> 个待审核。`;
  if (overdue) t += ` 其中 <b class="text-error-red">${overdue}</b> 个已逾期，建议尽快处理。`;
  else if (soon) t += ` 30 天内有 <b class="text-error-red">${soon}</b> 个到期，建议提前准备审批材料。`;
  else t += ` 近期没有紧迫节点，状态良好 ✅`;
  if (pending) t += ` 还有 ${pending.length} 个自动抽取节点等你确认。`;
  $("#aiInsight").innerHTML = t;
}

async function confirmNodeDash(id) { await jpost(`/api/nodes/${id}/confirm`); Bot.happy("确认啦～"); loadDashboard(); }
async function editNodeDate(id) {
  const v = await promptDialog("修改节点日期（格式 YYYY-MM-DD，留空表示待定）：", "", "修改日期");
  if (v === null) return;
  await jput(`/api/nodes/${id}`, { node_date: v.trim() }); Bot.happy("日期改好啦～"); loadDashboard();
}
function updateNavPending(n) { const b = $("#navPending"); if (!b) return; if (n > 0) { b.textContent = n; b.style.display = ""; } else b.style.display = "none"; }
Object.assign(window, { editNodeDate });

$("#scrollLeft").onclick = () => $("#pendingScroll").scrollBy({ left: -340, behavior: "smooth" });
$("#scrollRight").onclick = () => $("#pendingScroll").scrollBy({ left: 340, behavior: "smooth" });
$("#scanBtn").onclick = async () => {
  const r = $("#scanResult"); r.innerHTML = `<span class="spinner"></span> 扫描中…`;
  Bot.think("我去挨个看有没有快到期的…");
  try {
    const s = await jpost("/api/reminders/scan");
    r.textContent = `检查 ${s.checked} 个节点，触发 ${s.fired}，推送成功 ${s.sent}，失败 ${s.failed}`;
    Bot.happy(s.fired ? `扫完啦，提醒了 ${s.fired} 个节点～` : "扫完啦，暂时没有要提醒的～");
    loadDashboard();
  } catch (err) { r.textContent = "扫描失败：" + err.message; Bot.sad("扫描没成功"); }
};

// ================ 设置 ================
async function loadSettings() { await loadSystem(); await loadChannels(); }
let SYS = null;
const iosToggle = (k, title, desc, on) => `<div class="p-5 flex items-center justify-between gap-4">
  <div><h5 class="font-semibold">${esc(title)}</h5><p class="text-sm text-on-surface-variant">${esc(desc)}</p></div>
  <label class="relative inline-flex items-center cursor-pointer shrink-0">
    <input type="checkbox" data-k="${k}" class="sr-only peer" ${on ? "checked" : ""}>
    <div class="w-11 h-6 bg-surface-container-high rounded-full peer peer-checked:bg-primary after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:after:translate-x-full"></div></label></div>`;

async function loadSystem() {
  SYS = await api("/api/system");
  $("#sysBadge").innerHTML = `本地：${esc(SYS.model_label)} ${SYS.model_ready ? "✓" : "⚠未下载"} · OCR ${SYS.ocr_installed ? "✓" : "✗"}`;
  $("#sideStatus").textContent = SYS.model_ready ? "本地大模型已就绪" : "模型未下载";
  $("#sideModel").textContent = "模型：" + SYS.model_label;
  $("#sideThreads").textContent = "推理线程：" + SYS.n_threads;
  if (!$("#modelBox")) return;
  $("#modelBox").innerHTML = `
    <div class="flex flex-col gap-2">
      <label class="font-semibold">选择本地大模型</label>
      <div class="relative">
        <select id="tierSel" class="w-full appearance-none bg-white border border-outline-variant rounded-xl px-4 py-3 pr-10 focus:ring-2 focus:ring-primary/20 cursor-pointer">${Object.entries(SYS.tiers).map(([k, v]) => `<option value="${k}" ${k === SYS.model_tier ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>
        <svg class="ic absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none text-on-surface-variant"><use href="#i-chev-down"/></svg></div>
      <div class="flex items-center gap-2 mt-1 text-sm"><span class="w-2 h-2 rounded-full ${SYS.model_ready ? "bg-success-green" : "bg-risk-medium"}"></span><span class="${SYS.model_ready ? "text-success-green" : "text-risk-medium"} font-semibold">${SYS.model_ready ? "模型已就绪" : "当前档位模型未下载"}</span></div>
    </div>
    <div class="flex flex-col gap-3">
      <div class="flex justify-between items-center"><label class="font-semibold">CPU 线程数</label><span id="threadCount" class="px-3 py-1 bg-primary/10 text-primary rounded-full text-sm font-bold">${SYS.n_threads} 线程</span></div>
      <input id="threadSlider" type="range" min="1" max="${SYS.cpu_count || 8}" value="${SYS.n_threads}" step="1" class="w-full accent-primary cursor-pointer h-2">
      <div class="flex justify-between text-xs text-on-surface-variant"><span>省电 (1)</span><span>高性能 (${SYS.cpu_count || 8})</span></div>
      <p class="text-xs text-on-surface-variant">每日扫描 ${SYS.scan_time}；提前量 ${SYS.lead_days.join("/")} 天。线程改动点「保存更改」生效（会重载模型）。</p>
    </div>`;
  $("#tierSel").onchange = async () => {
    const tier = $("#tierSel").value; const r = await jpost("/api/system/model_tier", { tier });
    Bot.happy("模型档位切好啦～");
    if (!r.model_ready) alertDialog("已切换，但该档位模型未下载，请先运行 download_model.py --tier " + tier, "模型未下载");
    loadSystem();
  };
  $("#threadSlider").oninput = () => { $("#threadCount").textContent = $("#threadSlider").value + " 线程"; };

  const p = SYS.privacy;
  $("#privacyBox").innerHTML =
    iosToggle("push_include_parties", "推送包含主体名称", "在推送消息中显示合同甲乙方", p.push_include_parties) +
    iosToggle("push_include_amount", "推送包含金额", "在推送摘要中展示合同金额", p.push_include_amount) +
    iosToggle("desktop_notify", "启用桌面通知", "命中提醒时在本机弹出桌面通知", p.desktop_notify);
  $$("#privacyBox input[type=checkbox]").forEach(cb => cb.onchange = async () => { await jpost("/api/system/privacy", { [cb.dataset.k]: cb.checked }); Bot.happy("设置好啦～"); });
}

const CH_NAME = { dingtalk: "钉钉", feishu: "飞书", wecom: "企业微信" };
async function loadChannels() {
  const list = await api("/api/channels");
  $("#channelsBox").innerHTML = list.length ? list.map(c => `
    <div class="flex items-center gap-3 p-4 text-sm">
      <label class="relative inline-flex items-center cursor-pointer shrink-0"><input type="checkbox" class="sr-only peer" ${c.enabled ? "checked" : ""} onchange="toggleCh(${c.id},this.checked)"><div class="w-9 h-5 bg-surface-container-high rounded-full peer peer-checked:bg-success-green after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:after:translate-x-4"></div></label>
      <div class="flex-1 min-w-0"><b>${CH_NAME[c.type] || c.type}</b>${c.name ? " · " + esc(c.name) : ""} <span class="text-xs text-on-surface-variant">${esc(c.webhook_url_masked || "")} ${c.has_secret ? "🔑" : ""}</span></div>
      <button class="text-xs border border-outline-variant rounded px-2.5 py-1 hover:border-primary" onclick="testCh(${c.id})">测试</button>
      <button class="text-error-red hover:bg-error-red/10 rounded p-1" onclick="delCh(${c.id})">${icon("x")}</button></div>`).join("")
    : `<p class="text-sm text-on-surface-variant p-4">还没有配置渠道，用上方卡片添加。</p>`;
}
const chField = (type, attr) => document.querySelector(`[data-ch-${attr}="${type}"]`);
function toggleChannelCard(type) {
  const form = document.querySelector(`[data-ch-form="${type}"]`), chev = document.querySelector(`[data-ch-chevron="${type}"]`);
  const willOpen = form.classList.contains("hidden");
  form.classList.toggle("hidden");
  chev.style.transform = willOpen ? "rotate(180deg)" : "";
}
async function saveChannel(type) {
  const url = chField(type, "url").value.trim();
  if (!url) { toast("请填写 Webhook URL", "error"); return; }
  await jpost("/api/channels", { type, name: chField(type, "name").value.trim(), webhook_url: url, secret: chField(type, "secret").value.trim() || null });
  chField(type, "url").value = ""; chField(type, "name").value = ""; chField(type, "secret").value = "";
  Bot.happy("渠道加好啦～"); loadChannels();
}
async function testChannelRaw(type) {
  const url = chField(type, "url").value.trim();
  if (!url) { toast("请先填写 Webhook URL 再测试", "error"); return; }
  try { const r = await jpost("/api/channels/test_raw", { type, webhook_url: url, secret: chField(type, "secret").value.trim() || null }); toast(r.ok ? "测试发送成功 ✅" : "发送失败：" + r.detail, r.ok ? "success" : "error"); }
  catch (err) { toast("失败：" + err.message, "error"); }
}
async function toggleCh(id, on) { await jput(`/api/channels/${id}`, { enabled: on }); }
async function delCh(id) { if (await confirmDialog("删除该渠道？", "删除渠道")) { await jdel(`/api/channels/${id}`); loadChannels(); } }
async function testCh(id) {
  try { const r = await jpost(`/api/channels/${id}/test`); toast(r.ok ? "测试发送成功 ✅" : "发送失败：" + r.detail, r.ok ? "success" : "error"); }
  catch (err) { toast("失败：" + err.message, "error"); }
}
$("#settingsSave").onclick = async () => {
  const sl = $("#threadSlider"), btn = $("#settingsSave");
  try { if (sl) { const r = await jpost("/api/system/threads", { n_threads: parseInt(sl.value) }); Bot.happy(`线程数设为 ${r.n_threads}，下次推理生效～`); } } catch (e) {}
  const orig = btn.innerHTML; btn.innerHTML = `${icon("checkmark")}已保存`;
  setTimeout(() => { btn.innerHTML = orig; }, 1600);
  loadSystem();
};
$("#settingsCancel").onclick = () => loadSettings();
Object.assign(window, { toggleChannelCard, saveChannel, testChannelRaw });

Object.assign(window, { openDetail, reextract, delContract, addNode, toggleNode, delNode, setNodeDate, confirmNode, confirmAllNodes, confirmNodeDash, toggleCh, delCh, testCh });

// 启动
loadSystem().catch(() => {});
api("/api/reminders/pending").then(p => updateNavPending(p.length)).catch(() => {});
showView("contracts");
Bot.idle("你好，我是小契，你的合同小管家～有合同尽管交给我");
