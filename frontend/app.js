const STATUSES = ["起票", "作業中", "依頼中", "pending", "done", "canceled"];

const STATUS_COLORS = {
  "起票":   { bg: "bg-gray-50",   header: "bg-gray-200",   text: "text-gray-700" },
  "作業中": { bg: "bg-blue-50",   header: "bg-blue-200",   text: "text-blue-800" },
  "依頼中": { bg: "bg-purple-50", header: "bg-purple-200", text: "text-purple-800" },
  "pending":{ bg: "bg-yellow-50", header: "bg-yellow-200", text: "text-yellow-800" },
  "done":   { bg: "bg-green-50",  header: "bg-green-200",  text: "text-green-800" },
  "canceled":{ bg: "bg-red-50",   header: "bg-red-100",    text: "text-red-700" },
};

const BADGE_COLORS = {
  "起票":   "bg-gray-200 text-gray-700",
  "作業中": "bg-blue-100 text-blue-800",
  "依頼中": "bg-purple-100 text-purple-800",
  "pending":"bg-yellow-100 text-yellow-800",
  "done":   "bg-green-100 text-green-800",
  "canceled":"bg-red-100 text-red-700",
};

let currentFilters = {};
let sortablInstances = [];
let _currentTodos = [];

// ---------- API ----------
async function apiFetch(path, opts = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || res.statusText);
  }
  return res.status === 204 ? null : res.json();
}

function buildQuery(params) {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === null || v === undefined || v === "") continue;
    if (Array.isArray(v)) v.forEach(x => q.append(k, x));
    else q.append(k, v);
  }
  return q.toString();
}

async function fetchTodos(filters = {}) {
  const qs = buildQuery(filters);
  return apiFetch(`/todos${qs ? "?" + qs : ""}`);
}

async function fetchTodo(id) {
  return apiFetch(`/todos/${id}`);
}

async function createTodo(data) {
  return apiFetch("/todos", { method: "POST", body: JSON.stringify(data) });
}

async function updateTodo(id, data) {
  return apiFetch(`/todos/${id}`, { method: "PATCH", body: JSON.stringify(data) });
}

async function undoTodo(id) {
  return apiFetch(`/todos/${id}/undo`, { method: "POST" });
}

// ---------- Board ----------
function buildBoard(todos) {
  const board = document.getElementById("board");
  sortablInstances.forEach(s => s.destroy());
  sortablInstances = [];
  board.innerHTML = "";

  const byStatus = {};
  STATUSES.forEach(s => (byStatus[s] = []));
  todos.forEach(t => {
    if (byStatus[t.status]) byStatus[t.status].push(t);
  });

  STATUSES.forEach(status => {
    const col = document.createElement("div");
    const c = STATUS_COLORS[status];
    col.className = `column rounded-xl ${c.bg} flex flex-col`;
    col.dataset.status = status;

    const cnt = byStatus[status].length;
    col.innerHTML = `
      <div class="${c.header} ${c.text} rounded-t-xl px-3 py-2 font-semibold text-sm flex justify-between items-center">
        <span>${status}</span>
        <span class="text-xs opacity-70">${cnt}</span>
      </div>
      <div class="card-list flex flex-col gap-2 p-2 flex-1" data-status="${status}"></div>
    `;

    const list = col.querySelector(".card-list");
    byStatus[status].forEach(t => list.appendChild(buildCard(t)));

    const sortable = Sortable.create(list, {
      group: "todos",
      animation: 150,
      ghostClass: "sortable-ghost",
      dragClass: "sortable-drag",
      onStart: hideCardTooltip,
      onEnd: onDragEnd,
    });
    sortablInstances.push(sortable);

    board.appendChild(col);
  });
}

function deadlineUrgency(deadline) {
  if (!deadline) return null;
  const diff = new Date(deadline) - Date.now();
  if (diff < 0) return "overdue";
  if (diff < 24 * 60 * 60 * 1000) return "urgent";
  return null;
}

function buildCard(todo) {
  const card = document.createElement("div");
  card.dataset.id = todo.id;

  const urgency = deadlineUrgency(todo.deadline);
  const urgencyClass = urgency === "overdue" ? "card-overdue"
                     : urgency === "urgent"  ? "card-urgent"
                     : "";
  card.className = `todo-card bg-white rounded-lg shadow-sm p-3 text-sm ${urgencyClass}`.trimEnd();

  const deadlineColor = urgency === "overdue" ? "text-red-500 font-semibold"
                      : urgency === "urgent"  ? "text-orange-500"
                      : "text-gray-400";
  const urgencyIcon = urgency === "overdue" ? "🔴 " : urgency === "urgent" ? "⚠️ " : "";
  const deadline = todo.deadline
    ? `<p class="text-xs ${deadlineColor} mt-1">${urgencyIcon}⏰ ${fmtDatetime(todo.deadline)}</p>`
    : "";

  const memo = todo.memo
    ? `<p class="text-xs text-gray-400 mt-1 truncate">${escHtml(todo.memo)}</p>`
    : "";

  card.innerHTML = `
    <div class="flex items-start justify-between gap-1">
      <p class="font-medium text-gray-800 leading-snug">${escHtml(todo.title)}</p>
      <button class="btn-edit shrink-0 text-xs text-gray-400 hover:text-blue-600 border rounded px-1.5 py-0.5 ml-1">編集</button>
    </div>
    ${deadline}
    ${memo}
  `;
  card.querySelector(".btn-edit").addEventListener("click", (e) => {
    e.stopPropagation();
    openEditModal(todo.id);
  });
  card.addEventListener("mousemove", (e) => showCardTooltip(e, card, todo));
  card.addEventListener("mouseleave", hideCardTooltip);
  return card;
}

async function onDragEnd(evt) {
  const id = evt.item.dataset.id;
  const newStatus = evt.to.dataset.status;
  if (!id || !newStatus) return;
  try {
    await updateTodo(id, { status: newStatus });
    await reload();
  } catch (e) {
    alert("ステータス更新に失敗しました: " + e.message);
    await reload();
  }
}

// ---------- Modal ----------
function openModal(title, todo = null) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("form-id").value = todo ? todo.current.id : "";
  document.getElementById("form-title").value = todo ? todo.current.title : "";
  document.getElementById("form-deadline").value = todo && todo.current.deadline
    ? todo.current.deadline.slice(0, 16) : "";
  document.getElementById("form-memo").value = todo ? (todo.current.memo || "") : "";

  const sel = document.getElementById("form-status");
  sel.innerHTML = STATUSES.map(s =>
    `<option value="${s}" ${todo && todo.current.status === s ? "selected" : ""}>${s}</option>`
  ).join("");

  const histSection = document.getElementById("history-section");
  const histList = document.getElementById("history-list");
  if (todo && todo.history && todo.history.length > 0) {
    histSection.classList.remove("hidden");
    histList.innerHTML = [...todo.history].reverse().map(h => `
      <li class="flex justify-between">
        <span>${escHtml(h.snapshot.title)} → <span class="${BADGE_COLORS[h.snapshot.status]} rounded px-1">${h.snapshot.status}</span></span>
        <span class="text-gray-400">${fmtDatetime(h.saved_at)}</span>
      </li>
    `).join("");
  } else {
    histSection.classList.add("hidden");
    histList.innerHTML = "";
  }

  document.getElementById("modal-todo").classList.remove("hidden");
  document.getElementById("form-title").focus();
}

function closeModal() {
  document.getElementById("modal-todo").classList.add("hidden");
}

async function openEditModal(id) {
  const todo = await fetchTodo(id);
  openModal("Todo 編集", todo);
}

// ---------- Filter UI ----------
function buildFilterStatus() {
  const wrap = document.getElementById("filter-status");
  wrap.innerHTML = STATUSES.map(s => `
    <label class="flex items-center gap-1 cursor-pointer">
      <input type="checkbox" class="filter-status-cb" value="${s}" checked />
      <span class="text-xs ${BADGE_COLORS[s]} rounded px-1.5 py-0.5">${s}</span>
    </label>
  `).join("");
}

function collectFilters() {
  const checked = [...document.querySelectorAll(".filter-status-cb:checked")].map(el => el.value);
  return {
    status: checked,
    q: document.getElementById("filter-q").value.trim(),
    created_from: document.getElementById("filter-created-from").value,
    created_to: document.getElementById("filter-created-to").value,
    deadline_from: document.getElementById("filter-deadline-from").value,
    deadline_to: document.getElementById("filter-deadline-to").value,
    sort_by: document.getElementById("sort-by").value,
    sort_order: document.getElementById("sort-order").value,
  };
}

// ---------- Export ----------
function downloadFile(filename, content, mime) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function toCSV(todos) {
  const BOM = "﻿";
  const esc = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const headers = ["ID", "タイトル", "ステータス", "締め切り", "メモ", "作成日時", "更新日時"];
  const rows = todos.map(t => [
    t.id,
    t.title,
    t.status,
    t.deadline ? t.deadline.slice(0, 16).replace("T", " ") : "",
    t.memo || "",
    t.created_at.slice(0, 16).replace("T", " "),
    t.updated_at.slice(0, 16).replace("T", " "),
  ].map(esc).join(","));
  return BOM + [headers.map(esc).join(","), ...rows].join("\r\n");
}

function toMarkdown(todos) {
  const today = new Date().toLocaleDateString("ja-JP", { year: "numeric", month: "2-digit", day: "2-digit" });
  const lines = [`# Bibouroku ${today}`, ""];
  for (const status of STATUSES) {
    const group = todos.filter(t => t.status === status);
    if (group.length === 0) continue;
    lines.push(`## ${status}（${group.length}件）`);
    lines.push("| タイトル | 締め切り | メモ |");
    lines.push("|---|---|---|");
    for (const t of group) {
      const dl = t.deadline ? t.deadline.slice(0, 16).replace("T", " ") : "-";
      const memo = (t.memo || "-").replace(/\n/g, " ").replace(/\|/g, "｜");
      lines.push(`| ${t.title} | ${dl} | ${memo} |`);
    }
    lines.push("");
  }
  return lines.join("\n").trimEnd();
}

document.getElementById("btn-export").addEventListener("click", (e) => {
  e.stopPropagation();
  document.getElementById("export-menu").classList.toggle("hidden");
});
document.addEventListener("click", () => {
  document.getElementById("export-menu").classList.add("hidden");
});
document.getElementById("btn-export-csv").addEventListener("click", () => {
  const date = new Date().toISOString().slice(0, 10);
  downloadFile(`bibouroku-${date}.csv`, toCSV(_currentTodos), "text/csv;charset=utf-8");
});
document.getElementById("btn-export-md").addEventListener("click", () => {
  const date = new Date().toISOString().slice(0, 10);
  downloadFile(`bibouroku-${date}.md`, toMarkdown(_currentTodos), "text/markdown;charset=utf-8");
});

// ---------- Report ----------
async function fetchReport(days) {
  return apiFetch(`/report?days=${days}`);
}

function buildReportText(items, days) {
  const today = new Date().toLocaleDateString("ja-JP", {
    year: "numeric", month: "2-digit", day: "2-digit",
  });

  if (items.length === 0) {
    return `# 日報 ${today}（直近${days}日）\n\n対象期間に更新された Todo はありません。`;
  }

  const lines = [`# 日報 ${today}（直近${days}日）`, ""];

  const SECTIONS = [
    { status: "done",     label: "## 完了" },
    { status: "作業中",   label: "## 進行中（作業中）" },
    { status: "依頼中",   label: "## 依頼中" },
    { status: "pending",  label: "## pending" },
    { status: "起票",     label: "## 起票" },
    { status: "canceled", label: "## キャンセル" },
  ];

  for (const { status, label } of SECTIONS) {
    const group = items.filter(i => i.status === status);
    if (group.length === 0) continue;
    lines.push(label);
    for (const item of group) {
      let suffix = "";
      if (item.created_in_period) {
        suffix = "（新規）";
      } else if (item.status_from) {
        suffix = `（${item.status_from} → ${item.status}）`;
      }
      lines.push(`- ${item.title}${suffix}`);
      if (item.memo && item.memo.trim()) {
        item.memo.trim().split("\n").forEach(l => lines.push(`  ${l}`));
      }
    }
    lines.push("");
  }

  return lines.join("\n").trimEnd();
}

async function doGenerateReport() {
  const days = Math.max(1, parseInt(document.getElementById("report-days-input").value) || 1);
  const output = document.getElementById("report-output");
  output.value = "生成中...";
  try {
    const items = await fetchReport(days);
    output.value = buildReportText(items, days);
  } catch (e) {
    output.value = "エラー: " + e.message;
  }
}

document.getElementById("btn-report").addEventListener("click", () => {
  document.getElementById("modal-report").classList.remove("hidden");
  document.getElementById("report-output").value = "";
});

["btn-report-close", "btn-report-close2"].forEach(id => {
  document.getElementById(id).addEventListener("click", () => {
    document.getElementById("modal-report").classList.add("hidden");
  });
});

document.getElementById("modal-report").addEventListener("click", (e) => {
  if (e.target === e.currentTarget) document.getElementById("modal-report").classList.add("hidden");
});

document.getElementById("btn-report-generate").addEventListener("click", doGenerateReport);

document.querySelectorAll(".report-preset").forEach(btn => {
  btn.addEventListener("click", () => {
    document.getElementById("report-days-input").value = btn.dataset.days;
    doGenerateReport();
  });
});

document.getElementById("btn-report-copy").addEventListener("click", () => {
  const text = document.getElementById("report-output").value;
  if (!text) return;
  navigator.clipboard.writeText(text).then(() => {
    const btn = document.getElementById("btn-report-copy");
    btn.textContent = "✓ コピー済";
    setTimeout(() => { btn.textContent = "コピー"; }, 2000);
  });
});

// ---------- Tooltip ----------
const _cardTooltip = (() => {
  let el = document.getElementById("card-tooltip");
  if (!el) {
    el = document.createElement("div");
    el.id = "card-tooltip";
    document.body.appendChild(el);
  }
  el.style.cssText = "display:none; position:fixed; z-index:9999; background:#fff; border:1px solid #d1d5db; border-radius:8px; box-shadow:0 8px 24px rgba(0,0,0,0.14); padding:12px; max-width:320px; pointer-events:none; font-size:13px; line-height:1.6;";
  return el;
})();

let _tooltipCard = null;

function showCardTooltip(e, card, todo) {
  if (_tooltipCard !== card) {
    _tooltipCard = card;
    const titleHtml = `<div style="font-weight:600;color:#1f2937;word-break:break-word;">${escHtml(todo.title)}</div>`;
    const deadlineHtml = todo.deadline
      ? `<div style="font-size:11px;color:#9ca3af;margin-top:4px;">⏰ ${fmtDatetime(todo.deadline)}</div>`
      : "";
    const memoHtml = todo.memo
      ? `<hr style="border:none;border-top:1px solid #f3f4f6;margin:8px 0;"/><div style="font-size:12px;color:#374151;white-space:pre-wrap;word-break:break-word;">${escHtml(todo.memo)}</div>`
      : "";
    _cardTooltip.innerHTML = titleHtml + deadlineHtml + memoHtml;
  }

  _cardTooltip.style.display = "block";

  const tw = _cardTooltip.offsetWidth;
  const th = _cardTooltip.offsetHeight;
  let left = e.clientX + 14;
  let top = e.clientY + 14;
  if (left + tw > window.innerWidth - 8) left = e.clientX - tw - 14;
  if (top + th > window.innerHeight - 8) top = e.clientY - th - 14;
  if (left < 8) left = 8;
  if (top < 8) top = 8;
  _cardTooltip.style.left = `${left}px`;
  _cardTooltip.style.top = `${top}px`;
}

function hideCardTooltip() {
  _tooltipCard = null;
  _cardTooltip.style.display = "none";
}

// ---------- Helpers ----------
function fmtDatetime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("ja-JP", { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function reload() {
  const todos = await fetchTodos(currentFilters);
  _currentTodos = todos;
  buildBoard(todos);
}

// ---------- Init ----------
buildFilterStatus();

document.getElementById("btn-new-todo").addEventListener("click", () => openModal("Todo 登録"));
document.getElementById("btn-modal-cancel").addEventListener("click", closeModal);
document.getElementById("modal-todo").addEventListener("click", (e) => {
  if (e.target === e.currentTarget) closeModal();
});

document.getElementById("form-todo").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = document.getElementById("form-id").value;
  const payload = {
    title: document.getElementById("form-title").value.trim(),
    status: document.getElementById("form-status").value,
    deadline: document.getElementById("form-deadline").value || null,
    memo: document.getElementById("form-memo").value,
  };
  try {
    if (id) {
      await updateTodo(id, payload);
    } else {
      await createTodo(payload);
    }
    closeModal();
    await reload();
  } catch (err) {
    alert("保存に失敗しました: " + err.message);
  }
});

document.getElementById("btn-undo").addEventListener("click", async () => {
  const id = document.getElementById("form-id").value;
  if (!id) return;
  try {
    await undoTodo(id);
    const todo = await fetchTodo(id);
    openModal("Todo 編集", todo);
    await reload();
  } catch (err) {
    alert("Undo に失敗しました: " + err.message);
  }
});

document.getElementById("btn-filter").addEventListener("click", async () => {
  currentFilters = collectFilters();
  await reload();
});

document.getElementById("filter-q").addEventListener("keydown", async (e) => {
  if (e.key === "Enter") {
    currentFilters = collectFilters();
    await reload();
  }
});

document.getElementById("btn-filter-clear").addEventListener("click", async () => {
  document.getElementById("filter-q").value = "";
  document.getElementById("filter-created-from").value = "";
  document.getElementById("filter-created-to").value = "";
  document.getElementById("filter-deadline-from").value = "";
  document.getElementById("filter-deadline-to").value = "";
  document.querySelectorAll(".filter-status-cb").forEach(cb => (cb.checked = true));
  document.getElementById("sort-by").value = "updated_at";
  document.getElementById("sort-order").value = "desc";
  currentFilters = collectFilters();
  await reload();
});

// Initial load
currentFilters = collectFilters();
reload();
