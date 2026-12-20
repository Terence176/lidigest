const state = {
  filterMode: "all",
  dateRange: "today", // default: Beijing Time Today
  topicFilter: "",    // "" | "__any__" | topic name
  selectedIds: new Set(),
  visiblePaperIds: [],
  topics: [],
  providers: [],
  settings: {},
  todayBj: "",
  yesterdayBj: "",
  modalMode: "single", // "single" | "batch"
  modalPaperId: null,
  modalTargetUrl: "https://gemini.google.com/app",
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function showToast(msg, duration = 3400) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), duration);
}

function escapeHtml(str) {
  return (str || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function api(url, options = {}) {
  const resp = await fetch(url, options);
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const err = await resp.json();
      detail = err.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }
  const ct = resp.headers.get("content-type") || "";
  return ct.includes("application/json") ? resp.json() : resp.text();
}

/* -------------------- TABS -------------------- */
$$(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    $$(".tab").forEach((b) => b.classList.remove("active"));
    $$(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $(`#tab-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "topics") loadTopics();
    if (btn.dataset.tab === "sources") loadSources();
    if (btn.dataset.tab === "settings") loadSettings();
  });
});

/* -------------------- TOPICS -------------------- */
async function loadTopics() {
  state.topics = await api("/api/topics");
  renderTopicChips();
  if ($("#tab-topics").classList.contains("active")) {
    renderTopicList();
  }
}

function getTopicColor(name) {
  const found = state.topics.find((t) => t.name === name);
  return found ? found.color : "#3b82f6";
}

function renderTopicChips() {
  const wrap = $("#topicChips");
  const chips = [
    { key: "", label: "全部顶刊锂电" },
    { key: "__any__", label: "🎯 仅看命中我的专题" },
    ...state.topics
      .filter((t) => t.enabled)
      .map((t) => ({ key: t.name, label: t.name, color: t.color })),
  ];
  wrap.innerHTML = chips
    .map((c) => {
      const active = state.topicFilter === c.key ? "active" : "";
      const style =
        active && c.color ? `style="background:${c.color};border-color:${c.color};"` : "";
      return `<button class="chip ${active}" data-topic="${escapeHtml(c.key)}" ${style}>${escapeHtml(c.label)}</button>`;
    })
    .join("");

  $$("#topicChips .chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.topicFilter = btn.dataset.topic;
      renderTopicChips();
      loadPapers();
    });
  });
}

function renderTopicList() {
  const container = $("#topicList");
  if (!state.topics.length) {
    container.innerHTML = `<div class="empty-state">暂无专题，请在上方添加你关注的关键词专题。</div>`;
    return;
  }
  container.innerHTML = state.topics
    .map(
      (t) => `
      <div class="source-item">
        <div class="source-info">
          <div class="source-name">
            <span class="badge-topic" style="background:${escapeHtml(t.color || "#3b82f6")};">${escapeHtml(t.name)}</span>
            ${t.enabled ? "" : `<span class="badge" style="background:#334155;color:#94a3b8;">已停用</span>`}
          </div>
          <div class="source-meta" style="margin-top:8px;">
            <input type="text" class="topic-kw-input" data-id="${t.id}" value="${escapeHtml(t.keywords)}" />
          </div>
        </div>
        <div class="source-controls">
          <button class="btn btn-primary btn-sm btn-save-topic" data-id="${t.id}">保存关键词</button>
          <button class="btn btn-ghost btn-sm btn-toggle-topic" data-id="${t.id}" data-enabled="${t.enabled}">
            ${t.enabled ? "停用" : "启用"}
          </button>
          <button class="btn btn-danger btn-sm btn-del-topic" data-id="${t.id}">删除</button>
        </div>
      </div>
    `
    )
    .join("");

  $$(".btn-save-topic").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const input = $(`.topic-kw-input[data-id="${id}"]`);
      await api(`/api/topics/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keywords: input.value }),
      });
      showToast("已保存关键词并重新匹配所有论文！");
      await loadTopics();
      await loadPapers();
    });
  });

  $$(".btn-toggle-topic").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const next = btn.dataset.enabled !== "1";
      await api(`/api/topics/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: next }),
      });
      await loadTopics();
      await loadPapers();
    });
  });

  $$(".btn-del-topic").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      if (!confirm("确定删除该关键词专题吗？")) return;
      await api(`/api/topics/${id}`, { method: "DELETE" });
      showToast("已删除专题");
      await loadTopics();
      await loadPapers();
    });
  });
}

$("#addTopicForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const fd = new FormData(ev.target);
  try {
    await api("/api/topics", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: fd.get("name"),
        color: fd.get("color"),
        keywords: fd.get("keywords"),
        enabled: true,
      }),
    });
    ev.target.reset();
    showToast("已添加专题并完成本地论文重新匹配！");
    await loadTopics();
    await loadPapers();
  } catch (e) {
    showToast(`添加失败: ${e.message}`, 4000);
  }
});

$("#btnRecomputeTopics").addEventListener("click", async () => {
  const res = await api("/api/topics/recompute", { method: "POST" });
  showToast(res.message, 4000);
  loadPapers();
});

/* -------------------- DATE BAR -------------------- */
$$("#dateChips .chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    $$("#dateChips .chip").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    state.dateRange = chip.dataset.date;
    $("#exactDateSelect").value = "";
    loadPapers();
  });
});

$("#exactDateSelect").addEventListener("change", (ev) => {
  const val = ev.target.value;
  if (!val) return;
  $$("#dateChips .chip").forEach((c) => c.classList.remove("active"));
  state.dateRange = val;
  loadPapers();
});

/* -------------------- PAPERS -------------------- */
async function loadPapers() {
  const params = new URLSearchParams({
    search: $("#searchInput").value.trim(),
    journal: $("#journalSelect").value,
    filter_mode: state.filterMode,
    date_range: state.dateRange,
    topic: state.topicFilter,
    sort_by: $("#sortSelect").value,
    limit: "150",
  });
  const data = await api(`/api/papers?${params.toString()}`);
  state.todayBj = data.today_bj;
  state.yesterdayBj = data.yesterday_bj;
  state.visiblePaperIds = data.items.map((p) => p.id);

  $("#chipToday").textContent = `📅 今天 (${data.today_bj})`;
  $("#statToday").textContent = data.stats.today_total;
  $("#statTodayTopics").textContent = data.stats.today_topic_hits;
  $("#statSummarized").textContent = data.stats.summarized;
  $("#statTotal").textContent = data.stats.total;
  $("#statOA").textContent = data.stats.oa_count;

  const exactSel = $("#exactDateSelect");
  const curExact = exactSel.value;
  exactSel.innerHTML =
    `<option value="">按北京日期跳转...</option>` +
    (data.available_dates || [])
      .map(
        (d) =>
          `<option value="${escapeHtml(d.date)}" ${d.date === curExact ? "selected" : ""}>${escapeHtml(d.date)}（${d.count} 篇）</option>`
      )
      .join("");

  const currentJournal = $("#journalSelect").value;
  $("#journalSelect").innerHTML =
    `<option value="">全部期刊 (${data.journals.length})</option>` +
    data.journals
      .map(
        (j) =>
          `<option value="${escapeHtml(j)}" ${j === currentJournal ? "selected" : ""}>${escapeHtml(j)}</option>`
      )
      .join("");

  renderPapers(data.items);
  updateSelectionUI();
}

function formatBjDateHeader(dateStr, count) {
  let suffix = "";
  if (dateStr === state.todayBj) suffix = " · 今天";
  else if (dateStr === state.yesterdayBj) suffix = " · 昨天";
  return `📅 ${dateStr || "未知日期"}（北京时间${suffix}） — 共 ${count} 篇`;
}

function renderPapers(items) {
  const container = $("#paperList");
  if (!items.length) {
    container.innerHTML = `
      <div class="empty-state">
        <h3>当前日期/筛选条件下暂无论文</h3>
        <p>可点击右上角 <strong>「⟳ 仅同步论文」</strong> 拉取最新顶刊，或切换上方日期为 <strong>「近 3 天」/「全部历史」</strong>。</p>
      </div>
    `;
    return;
  }

  // Group by Beijing date
  const groups = new Map();
  for (const p of items) {
    const key = p.fetched_date_bj || state.todayBj || "未知日期";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(p);
  }

  let html = "";
  for (const [dateKey, groupItems] of groups.entries()) {
    html += `<div class="date-group-header"><span>${escapeHtml(formatBjDateHeader(dateKey, groupItems.length))}</span></div>`;
    html += groupItems.map(renderPaperCard).join("");
  }
  container.innerHTML = html;

  // Bind card events
  $$(".paper-check").forEach((cb) => {
    cb.addEventListener("change", () => {
      const id = Number(cb.dataset.id);
      if (cb.checked) state.selectedIds.add(id);
      else state.selectedIds.delete(id);
      updateSelectionUI();
    });
  });

  $$(".btn-gemini-one").forEach((btn) => {
    btn.addEventListener("click", () => openSingleGemini(Number(btn.dataset.id)));
  });

  $$(".btn-web-gemini-one").forEach((btn) => {
    btn.addEventListener("click", () => openSingleGemini(Number(btn.dataset.id), "web_gemini_handoff"));
  });

  $$(".btn-star").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const next = btn.dataset.starred !== "1";
      await api(`/api/papers/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_starred: next }),
      });
      loadPapers();
    });
  });

  $$(".btn-del-paper").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      if (!confirm("确定删除这篇论文记录吗？")) return;
      await api(`/api/papers/${id}`, { method: "DELETE" });
      state.selectedIds.delete(id);
      showToast("已删除论文");
      loadPapers();
    });
  });

  $$(".paper-pdf-input").forEach((input) => {
    input.addEventListener("change", async () => {
      const file = input.files[0];
      if (!file) return;
      const id = Number(input.dataset.id);
      const fd = new FormData();
      fd.append("file", file);
      showToast("正在解析 PDF 正文...");
      try {
        const res = await api(`/api/papers/${id}/upload-pdf`, { method: "POST", body: fd });
        showToast(res.message, 4500);
        loadPapers();
      } catch (e) {
        showToast(`PDF 解析失败: ${e.message}`, 4500);
      }
      input.value = "";
    });
  });
}

function renderPaperCard(p) {
  const checked = state.selectedIds.has(p.id) ? "checked" : "";
  const starLabel = p.is_starred ? "★ 已收藏" : "☆ 收藏";
  const hasFullText = !!(p.full_text_excerpt && p.full_text_excerpt.trim());
  const hasSummary = !!(p.summary && p.summary.trim());
  const abstractShort =
    p.abstract && p.abstract.length > 380
      ? p.abstract.slice(0, 380) + "..."
      : p.abstract || "";

  const topicBadges = (p.matched_topics || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)
    .map(
      (name) =>
        `<span class="badge-topic" style="background:${escapeHtml(getTopicColor(name))};">${escapeHtml(name)}</span>`
    )
    .join("");

  return `
    <article class="paper-card" data-id="${p.id}">
      <div class="paper-top">
        <input type="checkbox" class="paper-check" data-id="${p.id}" ${checked} />
        <div class="paper-main">
          <div class="paper-meta">
            <span class="badge badge-journal">${escapeHtml(p.journal)}</span>
            ${topicBadges}
            <span class="muted">发表：${escapeHtml(p.published_date || "未知")}</span>
            ${p.relevance_score > 0 ? `<span class="badge badge-score">匹配度 ${p.relevance_score}</span>` : ""}
            ${p.oa_pdf_url ? `<a class="badge badge-oa" href="${escapeHtml(p.oa_pdf_url)}" target="_blank">免费 OA PDF ↗</a>` : ""}
            ${hasFullText ? `<span class="badge badge-pdf">已导入本地 PDF</span>` : ""}
            ${hasSummary ? `<span class="badge badge-done">已总结</span>` : ""}
          </div>

          <h3 class="paper-title">
            ${
              p.title_zh
                ? (p.url
                    ? `<a href="${escapeHtml(p.url)}" target="_blank">${escapeHtml(p.title_zh)}</a>`
                    : escapeHtml(p.title_zh))
                : (p.url
                    ? `<a href="${escapeHtml(p.url)}" target="_blank">${escapeHtml(p.title)}</a>`
                    : escapeHtml(p.title))
            }
          </h3>
          ${
            p.title_zh
              ? `<div class="paper-authors" style="color:#93c5fd;margin-top:-2px;margin-bottom:6px;">${escapeHtml(p.title)}</div>`
              : ""
          }

          ${p.authors ? `<div class="paper-authors">${escapeHtml(p.authors)}</div>` : ""}
          ${p.matched_keywords ? `<div class="paper-authors">命中词：${escapeHtml(p.matched_keywords)}</div>` : ""}

          ${
            abstractShort
              ? `<div class="paper-abstract">${escapeHtml(abstractShort)}</div>`
              : `<div class="paper-abstract muted">（该源未提供摘要，可点击标题打开原文或上传本地 PDF 后精读）</div>`
          }

          ${
            hasSummary
              ? `<div class="paper-summary">
                  <div class="paper-summary-header">✨ AI 科研总结（${escapeHtml(p.summarized_at || "")}）</div>
                  <div>${escapeHtml(p.summary)}</div>
                </div>`
              : ""
          }

          <div class="paper-actions">
            <button class="btn btn-primary btn-sm btn-web-gemini-one" data-id="${p.id}">
              ✨ 发给网页端 Gemini 阅读
            </button>
            <button class="btn btn-accent btn-sm btn-gemini-one" data-id="${p.id}">
              🤖 API 自动总结
            </button>
            <label class="btn btn-secondary btn-sm file-btn">
              📎 上传 PDF
              <input type="file" accept=".pdf" class="paper-pdf-input" data-id="${p.id}" hidden />
            </label>
            <button class="btn btn-ghost btn-sm btn-star" data-id="${p.id}" data-starred="${p.is_starred}">
              ${starLabel}
            </button>
            ${p.url ? `<a class="btn btn-ghost btn-sm" href="${escapeHtml(p.url)}" target="_blank">原文 ↗</a>` : ""}
            <button class="btn btn-danger btn-sm btn-del-paper" data-id="${p.id}">删除</button>
          </div>
        </div>
      </div>
    </article>
  `;
}

function updateSelectionUI() {
  const n = state.selectedIds.size;
  $("#selectedCount").textContent = `已选 ${n} 篇`;
  $("#btnBatchGemini").disabled = n === 0;
  $("#btnClearSelection").classList.toggle("hidden", n === 0);
}

$("#btnClearSelection").addEventListener("click", () => {
  state.selectedIds.clear();
  $$(".paper-check").forEach((cb) => (cb.checked = false));
  updateSelectionUI();
});

$$("#filterChips .chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    $$("#filterChips .chip").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    state.filterMode = chip.dataset.filter;
    loadPapers();
  });
});

let searchTimer = null;
$("#searchInput").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadPapers, 250);
});
$("#journalSelect").addEventListener("change", loadPapers);
$("#sortSelect").addEventListener("change", loadPapers);

/* -------------------- WEB GEMINI & AI MODAL -------------------- */
async function openSingleGemini(paperId, forceProvider = null) {
  try {
    const query = forceProvider ? `?provider_id=${encodeURIComponent(forceProvider)}` : "";
    const [paper, res] = await Promise.all([
      api(`/api/papers/${paperId}`),
      api(`/api/papers/${paperId}/summarize${query}`, { method: "POST" }),
    ]);

    if (res.mode === "direct" && res.summary_text) {
      showToast(res.message || "自动总结已完成并保存");
      loadPapers();
      return;
    }

    state.modalMode = "single";
    state.modalPaperId = paperId;
    state.modalTargetUrl = res.target_url || "https://gemini.google.com/app";

    $("#modalTitle").textContent = "✨ 网页端 Gemini 单篇论文精读";
    $("#modalSubtitle").textContent = paper.title;
    $("#modalPromptText").value = res.prompt_text || "";
    $("#modalReplyText").value = paper.summary || "";
    $("#modalStatus").textContent = res.message || "";
    $("#geminiModal").classList.remove("hidden");
  } catch (e) {
    showToast(`操作失败: ${e.message}`, 4500);
  }
}

async function openBatchGemini(ids, forceProvider = null) {
  if (!ids.length) {
    showToast("当前列表没有可打包的论文");
    return;
  }
  const capped = ids.slice(0, 15);
  try {
    const body = { paper_ids: capped };
    if (forceProvider) body.provider_id = forceProvider;
    const res = await api("/api/papers/batch-summarize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    if (res.mode === "direct" && res.saved_count > 0) {
      showToast(`已自动完成并保存 ${res.saved_count} 篇论文总结`);
      loadPapers();
      return;
    }

    state.modalMode = "batch";
    state.modalPaperId = null;
    state.modalTargetUrl = res.target_url || "https://gemini.google.com/app";

    const capNote = ids.length > 15 ? `（已自动精选前 15 篇，避免提示词过长）` : "";
    $("#modalTitle").textContent = `✨ 网页端 Gemini 每日速览打包（共 ${capped.length} 篇）${capNote}`;
    $("#modalSubtitle").textContent =
      "复制发给网页端 Gemini，回答后整段粘到下方，系统将按 [PAPER_ID: x] 自动拆分保存";
    $("#modalPromptText").value = res.prompt_text || "";
    $("#modalReplyText").value = "";
    $("#modalStatus").textContent = res.message || "";
    $("#geminiModal").classList.remove("hidden");
  } catch (e) {
    showToast(`批量打包失败: ${e.message}`, 4500);
  }
}

$("#btnBatchGemini").addEventListener("click", () => openBatchGemini(Array.from(state.selectedIds)));
$("#btnPackVisibleGemini").addEventListener("click", () => {
  const ids = state.selectedIds.size > 0 ? Array.from(state.selectedIds) : state.visiblePaperIds;
  openBatchGemini(ids, "web_gemini_handoff");
});
$("#btnTranslateTitles").addEventListener("click", async () => {
  const ids = state.selectedIds.size > 0 ? Array.from(state.selectedIds) : state.visiblePaperIds;
  if (!ids.length) {
    showToast("当前列表暂无论文可翻译");
    return;
  }
  const btn = $("#btnTranslateTitles");
  btn.disabled = true;
  btn.textContent = "正在翻译标题...";
  try {
    const res = await api("/api/papers/translate-titles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ paper_ids: ids.slice(0, 40) }),
    });
    showToast(res.message, 4500);
    await loadPapers();
  } catch (e) {
    showToast(e.message, 5500);
  } finally {
    btn.disabled = false;
    btn.textContent = "🌐 翻译当前标题";
  }
});

function closeModal() {
  $("#geminiModal").classList.add("hidden");
}
$("#btnCloseModal").addEventListener("click", closeModal);
$("#btnCancelModal").addEventListener("click", closeModal);
$("#modalBackdrop").addEventListener("click", closeModal);

async function copyPromptToClipboard() {
  const text = $("#modalPromptText").value;
  try {
    await navigator.clipboard.writeText(text);
    showToast("已复制提示词到剪贴板！在 Gemini 输入框直接 Ctrl+V 即可");
    return true;
  } catch (_) {
    $("#modalPromptText").select();
    document.execCommand("copy");
    showToast("已复制提示词");
    return true;
  }
}

$("#btnCopyPrompt").addEventListener("click", copyPromptToClipboard);
$("#btnCopyAndOpenGemini").addEventListener("click", async () => {
  await copyPromptToClipboard();
  window.open(state.modalTargetUrl || "https://gemini.google.com/app", "_blank");
});

$("#btnSaveSummary").addEventListener("click", async () => {
  const reply = $("#modalReplyText").value.trim();
  if (!reply) {
    showToast("请先粘贴 Gemini 的总结内容");
    return;
  }
  try {
    if (state.modalMode === "single" && state.modalPaperId) {
      await api(`/api/papers/${state.modalPaperId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          summary: reply,
          summary_provider: "web_gemini_handoff",
          is_read: true,
        }),
      });
      showToast("已保存该论文的 Gemini 总结！");
    } else {
      const res = await api("/api/papers/batch-import-summary", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ raw_text: reply, provider_id: "web_gemini_handoff" }),
      });
      showToast(res.message, 4000);
      state.selectedIds.clear();
    }
    closeModal();
    loadPapers();
  } catch (e) {
    showToast(`保存失败: ${e.message}`, 4500);
  }
});

/* -------------------- SYNC & AUTO-RUN & PDF & EXPORT -------------------- */
async function runPipelineRequest(endpoint, initialText) {
  const banner = $("#syncBanner");
  const btnSync = $("#btnSyncAll");
  const btnAuto = $("#btnAutoRun");
  btnSync.disabled = true;
  btnAuto.disabled = true;
  banner.classList.remove("hidden");
  banner.textContent = initialText;

  const poll = setInterval(async () => {
    try {
      const st = await api("/api/sync/status");
      if (st.state.running) {
        const phaseLabel =
          st.state.phase === "summarizing"
            ? "正在用 AI 自动总结论文"
            : "正在从高分顶刊源同步";
        banner.textContent = `${phaseLabel} (${st.state.completed}/${st.state.total})：${st.state.current_item}`;
      }
    } catch (_) {}
  }, 800);

  try {
    const res = await api(endpoint, { method: "POST" });
    showToast(res.message || "任务完成", 5000);
    await loadPapers();
    if ($("#tab-sources").classList.contains("active")) {
      await loadSources();
    }
  } catch (e) {
    showToast(`执行失败: ${e.message}`, 5000);
  } finally {
    clearInterval(poll);
    btnSync.disabled = false;
    btnAuto.disabled = false;
    banner.classList.add("hidden");
  }
}

async function runSync(sourceId = null) {
  const url = sourceId ? `/api/sync?source_id=${sourceId}` : "/api/sync";
  await runPipelineRequest(url, "正在同步近 3 天高分顶刊最新锂电池论文（北京时间），请稍候...");
}

$("#btnSyncAll").addEventListener("click", () => runSync(null));
$("#btnAutoRun").addEventListener("click", () =>
  runPipelineRequest("/api/auto-run", "正在执行全自动流水线（同步最新顶刊 → AI 自动总结），请稍候...")
);

$("#standalonePdfInput").addEventListener("change", async (ev) => {
  const file = ev.target.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append("file", file);
  showToast("正在导入并解析本地 PDF...");
  try {
    const res = await api("/api/papers/upload-standalone-pdf", { method: "POST", body: fd });
    showToast(res.message, 4500);
    loadPapers();
  } catch (e) {
    showToast(`导入失败: ${e.message}`, 4500);
  }
  ev.target.value = "";
});

$("#btnExportMd").addEventListener("click", () => {
  const params = new URLSearchParams({
    filter_mode: state.filterMode,
    journal: $("#journalSelect").value,
    date_range: state.dateRange,
    topic: state.topicFilter,
  });
  window.open(`/api/export/markdown?${params.toString()}`, "_blank");
});

/* -------------------- SOURCES -------------------- */
function toggleSourceFormFields() {
  const type = $("#newSourceType").value;
  $("#urlFieldWrap").classList.toggle("hidden", type !== "rss");
  $("#issnFieldWrap").classList.toggle("hidden", type === "rss" || type === "openalex_global");
}
$("#newSourceType").addEventListener("change", toggleSourceFormFields);
toggleSourceFormFields();

$("#addSourceForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const fd = new FormData(ev.target);
  const payload = {
    name: fd.get("name"),
    source_type: fd.get("source_type"),
    url: fd.get("url") || "",
    issn: fd.get("issn") || "",
    category: fd.get("category") || "自定义期刊",
    require_keyword_match: fd.get("require_keyword_match") === "on",
    notes: fd.get("notes") || "",
    enabled: true,
  };
  try {
    await api("/api/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    ev.target.reset();
    toggleSourceFormFields();
    showToast("已添加自定义期刊源！");
    loadSources();
  } catch (e) {
    showToast(`添加失败: ${e.message}`, 4000);
  }
});

async function loadSources() {
  const sources = await api("/api/sources");
  const container = $("#sourceList");
  const typeLabel = {
    rss: "官方 RSS",
    openalex: "OpenAlex 期刊 API",
    openalex_global: "OpenAlex 全网雷达",
    crossref: "Crossref 期刊 API",
  };

  container.innerHTML = sources
    .map(
      (s) => `
      <div class="source-item">
        <div class="source-info">
          <div class="source-name">
            <span>${escapeHtml(s.name)}</span>
            <span class="badge badge-journal">${typeLabel[s.source_type] || s.source_type}</span>
            <span class="badge badge-score">${escapeHtml(s.category || "自定义")}</span>
            ${s.enabled ? "" : `<span class="badge" style="background:#334155;color:#94a3b8;">已停用</span>`}
          </div>
          <div class="source-meta">
            ${s.issn ? `ISSN: ${escapeHtml(s.issn)} | ` : ""}
            ${s.source_type === "rss" && s.url ? `RSS: ${escapeHtml(s.url)} | ` : ""}
            ${s.notes ? escapeHtml(s.notes) : ""}
          </div>
          ${
            s.last_status
              ? `<div class="source-meta">最近同步 (${escapeHtml(s.last_synced_at || "")})：${escapeHtml(s.last_status)}</div>`
              : ""
          }
        </div>
        <div class="source-controls">
          <button class="btn btn-secondary btn-sm btn-sync-one" data-id="${s.id}">⟳ 同步</button>
          <button class="btn btn-ghost btn-sm btn-toggle-src" data-id="${s.id}" data-enabled="${s.enabled}">
            ${s.enabled ? "停用" : "启用"}
          </button>
          <button class="btn btn-danger btn-sm btn-del-src" data-id="${s.id}">删除</button>
        </div>
      </div>
    `
    )
    .join("");

  $$(".btn-sync-one").forEach((btn) => {
    btn.addEventListener("click", () => runSync(Number(btn.dataset.id)));
  });
  $$(".btn-toggle-src").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const next = btn.dataset.enabled !== "1";
      await api(`/api/sources/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: next }),
      });
      loadSources();
    });
  });
  $$(".btn-del-src").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      if (!confirm("确定删除该期刊源吗？已抓取的论文不会被删除。")) return;
      await api(`/api/sources/${id}`, { method: "DELETE" });
      showToast("已删除期刊源");
      loadSources();
    });
  });
}

/* -------------------- SETTINGS -------------------- */
async function loadSettings() {
  const [providers, settings] = await Promise.all([
    api("/api/providers"),
    api("/api/settings"),
  ]);
  state.providers = providers;
  state.settings = settings;

  const sel = $("#providerSelect");
  sel.innerHTML = providers
    .map(
      (p) =>
        `<option value="${escapeHtml(p.id)}" ${p.id === settings.summarizer_provider ? "selected" : ""}>${escapeHtml(p.name)}</option>`
    )
    .join("");

  const form = $("#settingsForm");
  Object.entries(settings).forEach(([k, v]) => {
    const field = form.elements.namedItem(k);
    if (field) field.value = v;
  });

  updateProviderDesc();
}

function updateProviderDesc() {
  const id = $("#providerSelect").value;
  const found = state.providers.find((p) => p.id === id);
  $("#providerDesc").textContent = found ? found.description : "";
}
$("#providerSelect").addEventListener("change", updateProviderDesc);

$("#settingsForm").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const fd = new FormData(ev.target);
  const values = {};
  for (const [k, v] of fd.entries()) {
    values[k] = v;
  }
  await api("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ values }),
  });
  showToast("设置已保存！");
});

$("#btnTestDeepSeek").addEventListener("click", async () => {
  const apiKey = $("#deepseekApiKeyInput").value.trim();
  const model = $("#deepseekApiModelSelect").value;
  const baseUrl = $("#deepseekBaseUrlInput").value.trim() || "https://api.deepseek.com";
  if (!apiKey) {
    showToast("请先粘贴你的 DeepSeek API Key");
    return;
  }
  const btn = $("#btnTestDeepSeek");
  btn.disabled = true;
  btn.textContent = "正在测试 DeepSeek 连接...";
  try {
    const res = await api("/api/test-deepseek", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_key: apiKey, model, base_url: baseUrl }),
    });
    showToast(res.message, 5000);
  } catch (e) {
    showToast(`测试失败：${e.message}`, 5500);
  } finally {
    btn.disabled = false;
    btn.textContent = "🧪 测试 DeepSeek 连通性";
  }
});

$("#btnTestGemini").addEventListener("click", async () => {
  const apiKey = $("#geminiApiKeyInput").value.trim();
  const model = $("#geminiApiModelSelect").value;
  if (!apiKey) {
    showToast("请先粘贴你从 Google AI Studio 免费领取的 Gemini API Key");
    return;
  }
  const btn = $("#btnTestGemini");
  btn.disabled = true;
  btn.textContent = "正在测试连接...";
  try {
    const res = await api("/api/test-gemini", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_key: apiKey, model }),
    });
    showToast(res.message, 5000);
  } catch (e) {
    showToast(`测试失败：${e.message}`, 5500);
  } finally {
    btn.disabled = false;
    btn.textContent = "🧪 测试 Gemini 连通性";
  }
});

/* -------------------- INIT -------------------- */
(async () => {
  await loadTopics();
  await loadPapers();
  await loadSettings();
})();
