/* PhenoBSA 前端交互主逻辑（Apple 极简 × RiceRC 人性化融合 · 中英双语版） */

(() => {
  "use strict";

  const i18n = window.PhenoI18n || {
    isEn: () => true,
    t: (zh, en) => en,
    speciesLabel: (sp, zh) => sp || zh || "Crop",
    traitLabel: (id, zh) => zh || id || "",
    applyDom: () => {},
  };
  const t = (zh, en) => i18n.t(zh, en);
  const isEn = () => i18n.isEn();
  const spLabel = (sp, zh) => i18n.speciesLabel(sp, zh);
  const trLabel = (id, zh) => i18n.traitLabel(id, zh);

  const state = {
    health: null,
    hardware: null,
    stages: [],
    compareStages: [],
    jobs: [],
    activeJobId: null,
    activeJobResults: null,
    currentInspect: null,
    sse: null,
    impactFilter: "ALL",
    variantSearch: "",
    regionFilter: null, // { chrom, start, end }
    filteredVariants: [],
    mmSelectedChrom: null,
    mmHoverState: null,
    lastPrimerResult: null,
    setupMode: "vcf",
    upstreamEnv: null,
    upstreamDemo: null,
    upstreamSetupTimer: null,
    lastUpstreamBundle: null,
    activeUpstreamScriptTab: "run",
    csChrom: "ALL",
    csSig: "ALL",
    csPage: 1,
    csTotalPages: 1,
    csSortBy: "pos",
    csSortDir: "asc",
    csMinIndex: "",
    csSearch: "",
    csSearchTimer: null,
    genomeHub: null,
    genomeFilter: "ALL",
    genomeSearch: "",
    genomeTargetContext: "auto",
    genomePollTimer: null,
    // 材料 vs 野生型比较突变分析状态
    cmpMainInspect: null,
    cmpWtInspect: null,
    cmpgImpact: "ALL",
    cmpgChrom: "ALL",
    cmpgHomOnly: false,
    cmpgBodyOnly: false,
    cmpgSort: "impact",
    cmpgSearch: "",
    cmpgPage: 1,
    cmpgTotalPages: 1,
    cmpgSearchTimer: null,
    cmpvImpact: "ALL",
    cmpvChrom: "ALL",
    cmpvDiffType: "ALL",
    cmpvVarType: "ALL",
    cmpvGene: "",
    cmpvSearch: "",
    cmpvPage: 1,
    cmpvTotalPages: 1,
    cmpvSearchTimer: null,
    // 基因型-表型关联与克隆基因知识库状态
    phenoDbStatus: null,
    phenoSyncTimer: null,
    phTier: "ALL",
    phTraitCat: "ALL",
    phSource: "ALL",
    phImpact: "ALL",
    phChrom: "ALL",
    phSearch: "",
    phPage: 1,
    phTotalPages: 1,
    phSearchTimer: null,
    // 像发邮件一样一键分析状态
    express: {
      intent: "mutmap",
      isPlus: false,
      paths: [],
      wtPaths: [],
      mutPaths: [],
      analysis: null,
      useAutoGenome: true,
      selectedGenomeId: null,
      skipFastp: true,
      sample1Index: 0,
      sample2Index: 1,
      uploading: false,
    },
    briefGeneRows: [],
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatBytes(bytes) {
    if (bytes == null || isNaN(bytes)) return "—";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
    return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`;
  }

  function toast(msg, kind = "info") {
    const container = $("toast-container");
    container.innerHTML = "";
    const el = document.createElement("div");
    el.className = `toast ${kind}`;
    el.textContent = msg;
    container.appendChild(el);
    setTimeout(() => {
      if (!el.isConnected) return;
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s";
      setTimeout(() => el.remove(), 260);
    }, 3000);
  }

  function formatLogLines(lines) {
    return (lines || [])
      .map((line) => line.replace(/^@@(?:UP)?STAGE:[^@]+@@\s*/, "▸ "))
      .join("\n");
  }

  function renderColoredBases(seq) {
    const s = String(seq ?? "");
    if (!s || s.length > 12) return escapeHtml(s);
    if (!/^[ACGTacgt]+$/.test(s)) return escapeHtml(s);
    return s
      .split("")
      .map((ch) => {
        const up = ch.toUpperCase();
        return `<span class="base-tag base-${up}">${up}</span>`;
      })
      .join("");
  }

  async function apiFetch(url, options = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const text = await resp.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { detail: text };
    }
    if (!resp.ok) {
      throw new Error(data.detail || `请求失败（HTTP ${resp.status}）`);
    }
    return data;
  }

  /* ==================== 视图与历史抽屉切换 ==================== */
  function switchView(viewName) {
    document.querySelectorAll(".view-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });
    document.querySelectorAll(".view-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `view-${viewName}`);
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function switchSubtab(subName) {
    document.querySelectorAll(".subtab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.subtab === subName);
    });
    document.querySelectorAll(".subtab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `subtab-${subName}`);
    });
    if (subName === "multimethod" && state.activeJobResults?.multi_method) {
      requestAnimationFrame(() => drawMultiMethodCanvas());
    }
  }

  function openHistoryDrawer() {
    $("history-backdrop").classList.remove("hidden");
    $("history-drawer").classList.remove("hidden");
  }

  function closeHistoryDrawer() {
    $("history-backdrop").classList.add("hidden");
    $("history-drawer").classList.add("hidden");
  }

  function syncHealthChrome() {
    const h = state.health;
    if (h) {
      $("env-badge").textContent = t(
        `MutMap v${h.mutmap_version} · 基因克隆工作台`,
        `BSA-seq & Phenotype Workbench`
      );
      $("health-status").textContent = t("引擎就绪", "Ready");
    }
  }

  /* ==================== 初始化 ==================== */
  async function init() {
    bindEvents();
    updateReadinessChecklist();
    window.addEventListener("phenobsa:langchange", () => {
      syncHealthChrome();
      renderHomeDashboard();
      renderJobList();
      if (state.hardware) renderHardwareUI(state.hardware);
      renderExpressAnalysisUI();
      if (state.upstreamEnv) renderUpstreamEnvBanner(state.upstreamEnv);
      if (state.genomeHub) renderGenomeHubUI();
      if (state.activeJobResults) {
        const curSub = document.querySelector(".subtab.active")?.dataset?.subtab || "brief";
        renderResults(state.activeJobResults);
        if (curSub && curSub !== "brief") switchSubtab(curSub);
      }
    });
    try {
      const health = await apiFetch("/api/health");
      state.health = health;
      state.stages = health.stages || [];
      state.compareStages = health.compare_stages || [];
      syncHealthChrome();
      if ($("home-stat-version")) {
        $("home-stat-version").textContent = `v${health.mutmap_version}`;
      }
    } catch (err) {
      $("health-status").textContent = t("连接异常", "Disconnected");
      toast(err.message, "error");
    }
    await refreshJobList();
    // 异步检测本机硬件配置、WSL2/上游工具链、官方 Raw Data 示例与本地水稻参考基因组库
    refreshHardwareReport(true);
    loadUpstreamEnv(false);
    checkUpstreamDemoAvailable();
    refreshGenomeHub(false);
    refreshPhenoDbStatus(false);
    renderExpressAnalysisUI();
  }

  function bindEvents() {
    // 顶部主导航与品牌链接
    $("brand-home-link").addEventListener("click", (e) => {
      e.preventDefault();
      switchView("home");
    });
    document.querySelectorAll(".view-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });
    document.querySelectorAll(".subtab").forEach((btn) => {
      btn.addEventListener("click", () => switchSubtab(btn.dataset.subtab));
    });

    // 历史记录抽屉
    $("btn-toggle-history").addEventListener("click", openHistoryDrawer);
    $("btn-home-open-history").addEventListener("click", openHistoryDrawer);
    $("btn-close-history").addEventListener("click", closeHistoryDrawer);
    $("history-backdrop").addEventListener("click", closeHistoryDrawer);

    $("btn-new-job").addEventListener("click", () => {
      closeHistoryDrawer();
      switchView("setup");
    });

    // 首页 Apple Mail 风格「拖附件 · 点发送」极简一键分析卡与结果速览事件
    bindExpressEvents();
    bindBriefEvents();
    bindHardwareModalEvents();
    bindLegalModalEvents();

    $("card-entry-mutmap").addEventListener("click", () => {
      setSelectedMode("mutmap");
      setSetupMode("vcf");
      switchView("setup");
    });
    if ($("card-entry-compare")) {
      $("card-entry-compare").addEventListener("click", () => {
        setSetupMode("compare");
        switchView("setup");
      });
    }
    $("card-entry-rawdata").addEventListener("click", () => {
      setSetupMode("raw");
      switchView("setup");
    });
    $("card-entry-cleandata").addEventListener("click", () => {
      setSetupMode("clean");
      switchView("setup");
    });
    $("card-entry-latest").addEventListener("click", () => {
      const doneJob = state.jobs.find((j) => j.status === "completed");
      if (doneJob) {
        selectJob(doneJob.id, false);
      } else {
        toast("尚无已完成结果，点击示例即可 2 秒体验完整图谱", "info");
        switchView("setup");
      }
    });

    // 工作台输入模式分段切换（MutMap VCF / 材料对比 VCF / Raw Data / Clean Data）
    document.querySelectorAll(".setup-mode-btn").forEach((btn) => {
      btn.addEventListener("click", () => setSetupMode(btn.dataset.setupMode));
    });
    bindCompareEvents();
    bindPhenotypeEvents();
    bindUpstreamEvents();
    bindChromStatsEvents();
    bindGenomeHubEvents();

    // 工作台示例按钮
    $("btn-demo-std").addEventListener("click", () => loadDemo("mutmap"));
    $("btn-demo-plus").addEventListener("click", () => loadDemo("mutmap_plus"));

    // 打开结果总目录
    const openRunsDir = () => {
      if (state.health && state.health.runs_dir) openExplorer(state.health.runs_dir);
    };
    $("btn-open-runs-dir").addEventListener("click", openRunsDir);
    $("btn-drawer-open-dir").addEventListener("click", openRunsDir);

    // 工作台文件选择与体检
    $("btn-pick-vcf").addEventListener("click", async () => {
      const p = await pickNativeFile("vcf", $("input-vcf").value);
      if (p) {
        $("input-vcf").value = p;
        await runVcfInspect(p);
      }
    });
    $("btn-inspect-vcf").addEventListener("click", () => {
      const p = $("input-vcf").value.trim();
      if (!p) {
        toast("请先输入或选择 VCF 文件路径", "error");
        return;
      }
      runVcfInspect(p);
    });
    $("input-vcf").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        const p = $("input-vcf").value.trim();
        if (p) runVcfInspect(p);
      }
    });
    $("input-vcf").addEventListener("input", updateReadinessChecklist);

    $("btn-pick-gff").addEventListener("click", async () => {
      const p = await pickNativeFile("gff", $("input-gff").value || $("input-vcf").value);
      if (p) {
        $("input-gff").value = p;
        syncAnnotationHint();
      }
    });
    $("btn-clear-gff").addEventListener("click", () => {
      $("input-gff").value = "";
      syncAnnotationHint();
    });

    $("btn-pick-ref").addEventListener("click", async () => {
      const p = await pickNativeFile("fasta", $("input-ref").value || $("input-gff").value);
      if (p) {
        $("input-ref").value = p;
        syncAnnotationHint();
      }
    });
    $("btn-clear-ref").addEventListener("click", () => {
      $("input-ref").value = "";
      syncAnnotationHint();
    });
    $("input-gff").addEventListener("input", syncAnnotationHint);
    $("input-ref").addEventListener("input", syncAnnotationHint);

    // 样本选择与互换
    $("select-sample1").addEventListener("change", updateReadinessChecklist);
    $("select-sample2").addEventListener("change", updateReadinessChecklist);
    $("btn-swap-samples").addEventListener("click", () => {
      const s1 = $("select-sample1");
      const s2 = $("select-sample2");
      const tmp = s1.value;
      s1.value = s2.value;
      s2.value = tmp;
      updateReadinessChecklist();
      toast("已互换样本 1 与样本 2 映射顺序", "ok");
    });

    // 分析模式切换
    document.querySelectorAll('input[name="analysis-mode"]').forEach((radio) => {
      radio.addEventListener("change", () => syncModeUI());
    });

    // 快捷场景预设
    document.querySelectorAll(".preset-chip").forEach((chip) => {
      chip.addEventListener("click", () => applyPreset(chip.dataset.preset));
    });

    // 自动参数开关
    $("chk-auto-params").addEventListener("change", (e) => {
      const isAuto = e.target.checked;
      if (isAuto) {
        $("input-min-depth").value = "auto";
        $("input-max-depth").value = "auto";
        $("input-window").value = "auto";
        $("input-step").value = "auto";
        $("input-min-contig-len").value = "auto";
      } else {
        if ($("input-min-depth").value === "auto") $("input-min-depth").value = "8";
        if ($("input-max-depth").value === "auto") $("input-max-depth").value = "250";
        if ($("input-window").value === "auto") $("input-window").value = "2000";
        if ($("input-step").value === "auto") $("input-step").value = "100";
        if ($("input-min-contig-len").value === "auto") $("input-min-contig-len").value = "0";
        $("advanced-details").open = true;
      }
    });

    // 重置与启动
    $("btn-reset-form").addEventListener("click", resetForm);
    $("btn-start-job").addEventListener("click", startJob);

    // 监控视图按钮
    $("btn-cancel-job").addEventListener("click", async () => {
      if (!state.activeJobId) return;
      try {
        await apiFetch(`/api/jobs/${state.activeJobId}/cancel`, { method: "POST" });
        toast("已发送终止指令", "ok");
      } catch (err) {
        toast(err.message, "error");
      }
    });
    $("btn-goto-results").addEventListener("click", () => {
      if (state.activeJobId) openJobResults(state.activeJobId);
    });
    $("btn-mon-open-dir").addEventListener("click", () => {
      const job = state.jobs.find((j) => j.id === state.activeJobId);
      if (job) openExplorer(job.out_dir);
    });
    $("btn-copy-logs").addEventListener("click", () => {
      navigator.clipboard.writeText($("mon-log-viewer").textContent || "");
      toast("运行日志已复制到剪贴板", "ok");
    });

    // 结果视图按钮
    $("btn-res-open-dir").addEventListener("click", () => {
      if (state.activeJobResults?.job?.out_dir) {
        openExplorer(state.activeJobResults.job.out_dir);
      }
    });
    $("btn-res-rerun").addEventListener("click", () => {
      if (state.activeJobResults?.job?.config) {
        fillFormFromConfig(state.activeJobResults.job.config);
        switchView("setup");
        toast("已带回该任务参数，修改后即可重新运行", "ok");
      }
    });
    $("btn-copy-repro").addEventListener("click", () => {
      navigator.clipboard.writeText($("repro-cmd-box").textContent || "");
      toast("可复现命令已复制到剪贴板", "ok");
    });

    // 变异表过滤与区间联动清除
    $("impact-filter-group").addEventListener("click", (e) => {
      const btn = e.target.closest(".filter-pill");
      if (!btn) return;
      state.impactFilter = btn.dataset.impact;
      document.querySelectorAll("#impact-filter-group .filter-pill").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      renderCandidateVariantsTable();
    });
    $("variant-search").addEventListener("input", (e) => {
      state.variantSearch = e.target.value.trim().toLowerCase();
      renderCandidateVariantsTable();
    });
    $("btn-clear-region-filter").addEventListener("click", () => {
      clearRegionFilter();
    });
    $("btn-export-csv").addEventListener("click", exportFilteredVariantsCsv);

    // 引物与分子标记设计事件
    $("primer-var-select").addEventListener("change", () => {
      const idx = parseInt($("primer-var-select").value, 10);
      const vars = state.activeJobResults?.candidate_variants || [];
      if (!isNaN(idx) && vars[idx]) {
        populatePrimerInputsFromVariant(vars[idx]);
      }
    });
    $("btn-primer-pick-fasta").addEventListener("click", async () => {
      const p = await pickNativeFile("fasta", $("primer-fasta-input").value);
      if (p) $("primer-fasta-input").value = p;
    });
    $("btn-run-primer-design").addEventListener("click", runPrimerDesign);
    $("btn-primer-export-fasta").addEventListener("click", () => {
      if (state.lastPrimerResult?.context?.fasta_export) {
        navigator.clipboard.writeText(state.lastPrimerResult.context.fasta_export);
        toast("已复制带 [REF/ALT] 标记的侧翼 FASTA 序列", "ok");
      }
    });
    $("btn-primer-export-csv").addEventListener("click", exportPrimerOrderCsv);

    // 三轨多算法交互图鼠标悬浮十字准星
    const mmCanvas = $("mm-canvas");
    if (mmCanvas) {
      mmCanvas.addEventListener("mousemove", handleMmCanvasHover);
      mmCanvas.addEventListener("mouseleave", () => {
        $("mm-tooltip").classList.add("hidden");
        drawMultiMethodCanvas();
      });
      window.addEventListener("resize", () => {
        if ($("subtab-multimethod").classList.contains("active")) {
          drawMultiMethodCanvas();
        }
      });
    }

    // 图片灯箱与 ESC 关闭
    $("lightbox-close").addEventListener("click", closeLightbox);
    $("lightbox").addEventListener("click", (e) => {
      if (e.target === $("lightbox")) closeLightbox();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeLightbox();
        closeHistoryDrawer();
        closeGenomeModal();
      }
    });
  }

  function getSelectedMode() {
    const checked = document.querySelector('input[name="analysis-mode"]:checked');
    return checked ? checked.value : "mutmap";
  }

  function setSelectedMode(mode) {
    const m = mode === "mutmap_plus" ? "mutmap_plus" : "mutmap";
    const radio = document.querySelector(`input[name="analysis-mode"][value="${m}"]`);
    if (radio) radio.checked = true;
    syncModeUI();
  }

  function syncModeUI() {
    const mode = getSelectedMode();
    document.querySelectorAll(".mode-card[data-mode]").forEach((card) => {
      card.classList.toggle("selected", card.dataset.mode === mode);
    });
    $("row-n-wt-bulk").classList.toggle("hidden", mode !== "mutmap_plus");
    if (mode === "mutmap_plus") {
      $("label-sample1").textContent = "野生型混池（WT Bulk）";
      $("label-sample2").textContent = "突变体混池（Mutant Bulk）";
    } else {
      $("label-sample1").textContent = "野生型亲本（Cultivar）";
      $("label-sample2").textContent = "突变体混池（Mutant Bulk）";
    }
  }

  function applyPreset(presetKey) {
    document.querySelectorAll(".preset-chip").forEach((c) => {
      c.classList.toggle("active", c.dataset.preset === presetKey);
    });
    if (presetKey === "auto") {
      $("chk-auto-params").checked = true;
      $("chk-include-indel").checked = false;
      $("input-min-depth").value = "auto";
      $("input-max-depth").value = "auto";
      $("input-window").value = "auto";
      $("input-step").value = "auto";
      $("input-min-contig-len").value = "auto";
      $("select-null-method").value = "exact";
      toast("已切换为 v3.0 智能自动调参预设", "ok");
    } else if (presetKey === "indel") {
      $("chk-auto-params").checked = true;
      $("chk-include-indel").checked = true;
      $("input-min-depth").value = "auto";
      $("input-max-depth").value = "auto";
      $("input-window").value = "auto";
      $("input-step").value = "auto";
      $("select-null-method").value = "exact";
      toast("已开启 SNP + INDEL 联合定位预设", "ok");
    } else if (presetKey === "classic") {
      $("chk-auto-params").checked = false;
      $("chk-include-indel").checked = false;
      $("input-min-depth").value = "8";
      $("input-max-depth").value = "250";
      $("input-window").value = "2000";
      $("input-step").value = "100";
      $("input-min-contig-len").value = "0";
      $("advanced-details").open = true;
      toast("已切换为经典水稻固定滑窗参数（2Mb / 100kb）", "ok");
    }
    updateReadinessChecklist();
  }

  function resetForm() {
    state.currentInspect = null;
    $("input-vcf").value = "";
    $("input-ref").value = "";
    $("input-gff").value = "";
    $("input-job-name").value = "";
    $("input-n-bulk").value = "20";
    $("input-n-wt-bulk").value = "20";
    $("input-chroms").value = "";
    $("vcf-inspect-box").classList.add("hidden");
    $("sample-mapper").classList.add("hidden");
    $("annotation-details").open = false;
    $("advanced-details").open = false;
    setSelectedMode("mutmap");
    applyPreset("auto");
    syncAnnotationHint();
    updateReadinessChecklist();
    toast("已重置全部输入与参数", "info");
  }

  function syncAnnotationHint() {
    const gff = $("input-gff").value.trim();
    const ref = $("input-ref").value.trim();
    const hint = $("ann-summary-hint");
    if (hint) {
      const base = (p) => p.split(/[\\/]/).pop();
      if (gff && ref) {
        hint.textContent = `已配置 · ${base(gff)} + ${base(ref)}`;
        hint.style.color = "#166534";
      } else if (gff && !ref) {
        hint.textContent = `已选 ${base(gff)} · 还需指定参考基因组 FASTA`;
        hint.style.color = "#b45309";
      } else if (ref) {
        hint.textContent = `已选参考基因组 ${base(ref)} · 未选 GFF3`;
        hint.style.color = "";
      } else {
        hint.textContent = "未配置 · 留空则跳过基因注释";
        hint.style.color = "";
      }
    }
    updateReadinessChecklist();
  }

  function updateReadinessChecklist() {
    const setItem = (id, cls, icon, text) => {
      const el = $(id);
      if (!el) return;
      el.className = cls;
      el.innerHTML = `<span>${icon}</span> ${escapeHtml(text)}`;
    };

    const vcf = $("input-vcf").value.trim();
    if (!vcf) {
      setItem("chk-ready-vcf", "pending", "○", "选择本地 VCF 文件");
    } else if (state.currentInspect && state.currentInspect.can_run) {
      setItem("chk-ready-vcf", "ok", "✓", `VCF 体检通过 (${state.currentInspect.samples.length} 样本)`);
    } else if (state.currentInspect && !state.currentInspect.can_run) {
      setItem("chk-ready-vcf", "error", "✕", "VCF 格式体检未通过");
    } else {
      setItem("chk-ready-vcf", "warn", "!", "已填路径，建议点击体检");
    }

    const s1 = $("select-sample1").value;
    const s2 = $("select-sample2").value;
    if (state.currentInspect && state.currentInspect.samples.length >= 2) {
      if (s1 !== s2) {
        setItem("chk-ready-samples", "ok", "✓", "两列样本映射已就绪");
      } else {
        setItem("chk-ready-samples", "error", "✕", "两列样本不能相同");
      }
    } else {
      setItem("chk-ready-samples", "pending", "○", "等待确认样本映射");
    }

    const gff = $("input-gff").value.trim();
    const ref = $("input-ref").value.trim();
    if (gff && ref) {
      setItem("chk-ready-ann", "ok", "✓", "已启用内置 GFF3 注释");
    } else if (gff && !ref) {
      setItem("chk-ready-ann", "error", "✕", "启用 GFF3 需补充 FASTA");
    } else {
      setItem("chk-ready-ann", "optional", "–", "基因注释（可选）");
    }
  }

  async function pickNativeFile(kind, hintPath = "") {
    let initialDir = null;
    if (hintPath && hintPath.includes("\\")) {
      initialDir = hintPath.substring(0, hintPath.lastIndexOf("\\"));
    }
    try {
      const res = await apiFetch("/api/dialog/open", {
        method: "POST",
        body: JSON.stringify({ kind, initial_dir: initialDir }),
      });
      return res.path || null;
    } catch (err) {
      toast(`调用系统文件弹窗失败：${err.message}`, "error");
      return null;
    }
  }

  async function openExplorer(path) {
    try {
      await apiFetch("/api/explorer/open", {
        method: "POST",
        body: JSON.stringify({ path }),
      });
    } catch (err) {
      toast(err.message, "error");
    }
  }

  /* ==================== 官方示例一键填充 ==================== */
  async function loadDemo(modeKey) {
    try {
      const data = await apiFetch("/api/demo");
      const demo = data.demos?.[modeKey];
      if (!demo) throw new Error("未找到示例数据配置");
      switchView("setup");
      await fillFormFromConfig({
        name: demo.name,
        mode: demo.mode,
        vcf_path: demo.vcf_path,
        ref_path: demo.ref_path,
        gff_path: demo.gff_path,
        n_bulk: demo.n_bulk,
        n_wt_bulk: demo.n_wt_bulk || 20,
        sample1_index: demo.sample1_index,
        sample2_index: demo.sample2_index,
        include_indel: demo.include_indel,
        auto_params: true,
        window: "auto",
        step: "auto",
        min_depth: "auto",
        max_depth: "auto",
        min_contig_len: "auto",
        html_report: true,
      });
      toast("已填充官方示例数据并通过体检，点击“开始运行分析”即可体验", "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  async function fillFormFromConfig(cfg) {
    if (cfg.mode === "compare") {
      await fillCompareFormFromConfig(cfg);
      return;
    }
    setSetupMode("vcf");
    setSelectedMode(cfg.mode);

    $("input-vcf").value = cfg.vcf_path || "";
    $("input-ref").value = cfg.ref_path || "";
    $("input-gff").value = cfg.gff_path || "";
    $("input-job-name").value = cfg.name || "";
    $("input-n-bulk").value = cfg.n_bulk ?? 20;
    $("input-n-wt-bulk").value = cfg.n_wt_bulk ?? 20;
    $("chk-include-indel").checked = Boolean(cfg.include_indel);
    $("chk-auto-params").checked = cfg.auto_params !== false;
    $("input-min-depth").value = cfg.min_depth ?? "auto";
    $("input-max-depth").value = cfg.max_depth ?? "auto";
    $("input-window").value = cfg.window ?? "auto";
    $("input-step").value = cfg.step ?? "auto";
    $("input-min-contig-len").value = cfg.min_contig_len ?? "auto";
    $("input-min-snpindex").value = cfg.min_snpindex ?? 0.3;
    $("input-strand-bias").value = cfg.strand_bias ?? 7;
    $("select-null-method").value = cfg.null_method || "exact";
    $("input-n-rep").value = cfg.n_rep ?? 5000;
    $("input-seed").value = cfg.seed ?? 42;
    $("select-format").value = cfg.out_format || "png";
    $("input-dpi").value = cfg.dpi ?? 200;
    $("input-max-contigs").value = cfg.max_contigs ?? 50;
    $("input-chroms").value = cfg.chroms || "";
    $("input-line-colors").value = cfg.line_colors || "#007AFF,#FF9500,#FF3B30";
    $("input-dot-color").value = cfg.dot_color || "#8E9AAF";
    $("chk-html-report").checked = cfg.html_report !== false;
    $("chk-igv").checked = Boolean(cfg.igv);
    if ($("chk-multi-method")) {
      $("chk-multi-method").checked = cfg.multi_method !== false;
    }

    syncAnnotationHint();
    if (cfg.gff_path || cfg.ref_path) {
      $("annotation-details").open = true;
    }

    if (cfg.vcf_path) {
      await runVcfInspect(cfg.vcf_path, cfg.sample1_index, cfg.sample2_index);
    }
    updateReadinessChecklist();
  }

  /* ==================== VCF 智能体检 ==================== */
  async function runVcfInspect(vcfPath, presetS1 = null, presetS2 = null) {
    const box = $("vcf-inspect-box");
    box.classList.remove("hidden");
    $("vcf-meta-bar").innerHTML = `<span class="meta-pill">正在体检解析 VCF 表头与样本列…</span>`;
    $("vcf-checks-list").innerHTML = "";
    $("sample-mapper").classList.add("hidden");

    try {
      const info = await apiFetch("/api/vcf/inspect", {
        method: "POST",
        body: JSON.stringify({ path: vcfPath }),
      });
      state.currentInspect = info;

      $("vcf-meta-bar").innerHTML = `
        <span class="meta-pill">大小：<strong>${escapeHtml(formatBytes(info.file_size_bytes))}</strong></span>
        <span class="meta-pill">样本列：<strong>${info.samples.length}</strong></span>
        <span class="meta-pill">Contig：<strong>${info.n_contigs}</strong></span>
        <span class="meta-pill">GT/AD：<strong>${info.has_gt && info.has_ad ? "完整" : "缺失"}</strong></span>
        <span class="meta-pill">链偏好：<strong>${info.has_adf_adr ? "支持" : "无"}</strong></span>
      `;

      const icons = { ok: "✓", warn: "!", error: "✕" };
      $("vcf-checks-list").innerHTML = (info.checks || [])
        .map(
          (c) => `
          <div class="check-row ${escapeHtml(c.level)}">
            <span class="check-icon">${icons[c.level] || "•"}</span>
            <div><strong>${escapeHtml(c.title)}</strong> — ${escapeHtml(c.detail)}</div>
          </div>`
        )
        .join("");

      if (info.samples && info.samples.length >= 2) {
        const s1El = $("select-sample1");
        const s2El = $("select-sample2");
        const optsHtml = info.samples
          .map((s) => {
            const dpTxt = s.preview_median_depth != null ? ` (抽检中位深度 ~${s.preview_median_depth}×)` : "";
            return `<option value="${s.index}">[${s.index + 1}] ${escapeHtml(s.name)}${dpTxt}</option>`;
          })
          .join("");
        s1El.innerHTML = optsHtml;
        s2El.innerHTML = optsHtml;
        s1El.value = String(presetS1 != null ? presetS1 : info.default_sample1_index);
        s2El.value = String(presetS2 != null ? presetS2 : info.default_sample2_index);
        $("sample-mapper").classList.remove("hidden");
        syncModeUI();
      }
    } catch (err) {
      state.currentInspect = null;
      $("vcf-meta-bar").innerHTML = "";
      $("vcf-checks-list").innerHTML = `
        <div class="check-row error">
          <span class="check-icon">✕</span>
          <div><strong>VCF 体检失败</strong> — ${escapeHtml(err.message)}</div>
        </div>`;
    }
    updateReadinessChecklist();
  }

  /* ==================== 创建与提交任务 ==================== */
  async function startJob() {
    const vcfPath = $("input-vcf").value.trim();
    if (!vcfPath) {
      toast("请先选择输入 VCF 文件", "error");
      return;
    }

    const gffPath = $("input-gff").value.trim();
    const refPath = $("input-ref").value.trim();
    if (gffPath && !refPath) {
      toast("启用 GFF3/GTF 注释时，必须同时指定参考基因组 FASTA 文件", "error");
      $("annotation-details").open = true;
      return;
    }

    const s1Idx = parseInt($("select-sample1").value || "0", 10);
    const s2Idx = parseInt($("select-sample2").value || "1", 10);
    if (s1Idx === s2Idx) {
      toast("亲本/野生型池与突变体池不能选择同一个样本列", "error");
      return;
    }

    const mode = getSelectedMode();
    const samples = state.currentInspect?.samples || [];
    const payload = {
      name: $("input-job-name").value.trim(),
      vcf_path: vcfPath,
      mode,
      sample1_index: s1Idx,
      sample2_index: s2Idx,
      sample1_name: samples[s1Idx]?.name || null,
      sample2_name: samples[s2Idx]?.name || null,
      ref_path: refPath || null,
      gff_path: gffPath || null,
      n_bulk: parseInt($("input-n-bulk").value || "20", 10),
      n_wt_bulk: mode === "mutmap_plus" ? parseInt($("input-n-wt-bulk").value || "20", 10) : null,
      auto_params: $("chk-auto-params").checked,
      window: $("input-window").value.trim() || "auto",
      step: $("input-step").value.trim() || "auto",
      min_depth: $("input-min-depth").value.trim() || "auto",
      max_depth: $("input-max-depth").value.trim() || "auto",
      min_contig_len: $("input-min-contig-len").value.trim() || "auto",
      min_snpindex: parseFloat($("input-min-snpindex").value || "0.3"),
      strand_bias: parseInt($("input-strand-bias").value || "7", 10),
      null_method: $("select-null-method").value,
      n_rep: parseInt($("input-n-rep").value || "5000", 10),
      seed: parseInt($("input-seed").value || "42", 10),
      include_indel: $("chk-include-indel").checked,
      chroms: $("input-chroms").value.trim() || null,
      max_contigs: parseInt($("input-max-contigs").value || "50", 10),
      out_format: $("select-format").value,
      dpi: parseInt($("input-dpi").value || "200", 10),
      line_colors: $("input-line-colors").value.trim() || "#007AFF,#FF9500,#FF3B30",
      dot_color: $("input-dot-color").value.trim() || "#8E9AAF",
      igv: $("chk-igv").checked,
      html_report: $("chk-html-report").checked,
      multi_method: $("chk-multi-method") ? $("chk-multi-method").checked : true,
    };

    const btn = $("btn-start-job");
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/jobs", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast("任务已启动，正在实时监控进度…", "ok");
      await refreshJobList();
      selectJob(res.job.id, true);
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  }

  /* ==================== 历史记录与首页实时统计 ==================== */
  async function refreshJobList() {
    try {
      const data = await apiFetch("/api/jobs");
      state.jobs = data.jobs || [];
      if (data.stages && data.stages.length) state.stages = data.stages;
      renderJobList();
      renderHomeDashboard();
    } catch (err) {
      console.error(err);
    }
  }

  function renderHomeDashboard() {
    const completed = state.jobs.filter((j) => j.status === "completed");
    const totalRegions = completed.reduce((acc, j) => acc + (j.n_candidate_regions || 0), 0);
    const totalHigh = completed.reduce((acc, j) => acc + (j.n_high_impact || 0), 0);

    $("home-stat-jobs").textContent = String(state.jobs.length);
    $("home-stat-regions").textContent = String(totalRegions);
    $("home-stat-high").textContent = String(totalHigh);

    if (completed.length > 0) {
      $("card-latest-desc").textContent = t(
        `最近已完成：${completed[0].name}`,
        `Latest completed: ${completed[0].name}`
      );
    } else {
      $("card-latest-desc").textContent = t(
        "直达最近一次完成的交互式 SNPindexViewer 图谱与候选基因表",
        "Open the latest interactive SNPindexViewer plot and candidate gene table"
      );
    }

    const recentEl = $("home-recent-jobs");
    if (!state.jobs.length) {
      recentEl.innerHTML = `<div class="empty-hint">${escapeHtml(
        t("暂无历史任务，点击上方“快速体验”即可一键试跑。", "No jobs yet — click any 1-Click Demo above to try PhenoBSA instantly.")
      )}</div>`;
      return;
    }

    recentEl.innerHTML = state.jobs
      .slice(0, 4)
      .map((j) => {
        const modeTxt =
          j.mode === "compare"
            ? t("材料对比", "Line Compare")
            : j.mode === "mutmap_plus"
              ? "MutMap+"
              : "MutMap";
        const tags = [];
        if (j.n_variants_kept != null) {
          tags.push(
            `<span class="mini-tag">${
              j.mode === "compare" ? t("差异位点", "Diff Sites") : t("变异", "Variants")
            } ${j.n_variants_kept.toLocaleString()}</span>`
          );
        }
        if (j.mode === "compare" && j.n_mutated_genes != null) {
          tags.push(`<span class="mini-tag">${t("突变基因", "Mutated Genes")} ${j.n_mutated_genes.toLocaleString()}</span>`);
        } else if (j.n_candidate_regions != null) {
          tags.push(`<span class="mini-tag">${t("候选区", "Regions")} ${j.n_candidate_regions}</span>`);
        }
        if (j.n_high_impact) tags.push(`<span class="mini-tag high">HIGH ${j.n_high_impact}</span>`);
        return `
          <div class="recent-job-row" data-job-id="${escapeHtml(j.id)}">
            <div style="min-width:0;flex:1;">
              <div style="display:flex;align-items:center;gap:8px;">
                <span class="status-dot ${escapeHtml(j.status)}"></span>
                <strong style="font-size:13.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(j.name)}</strong>
              </div>
              <div style="margin-top:4px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:12px;" class="muted">
                <span>${modeTxt}</span>
                <span>·</span>
                <span>${escapeHtml(j.created_at || "")}</span>
                ${tags.join("")}
              </div>
            </div>
            <span class="btn btn-tinted btn-sm">${t("查看 →", "Open →")}</span>
          </div>`;
      })
      .join("");

    recentEl.querySelectorAll(".recent-job-row").forEach((row) => {
      row.addEventListener("click", () => selectJob(row.dataset.jobId, false));
    });
  }

  function renderJobList() {
    $("job-count-pill").textContent = String(state.jobs.length);
    const listEl = $("job-list");
    if (!state.jobs.length) {
      listEl.innerHTML = `<div class="empty-hint">尚无分析记录</div>`;
      return;
    }

    listEl.innerHTML = state.jobs
      .map((j) => {
        const activeCls = j.id === state.activeJobId ? "active" : "";
        const modeTxt = j.mode === "compare" ? "材料对比" : (j.mode === "mutmap_plus" ? "MutMap+" : "MutMap");
        const stats = [];
        if (j.n_variants_kept != null) {
          stats.push(`<span class="mini-tag">${j.mode === "compare" ? "差异位点" : "变异"} ${j.n_variants_kept.toLocaleString()}</span>`);
        }
        if (j.mode === "compare" && j.n_mutated_genes != null) {
          stats.push(`<span class="mini-tag">突变基因 ${j.n_mutated_genes.toLocaleString()}</span>`);
        } else if (j.n_candidate_regions != null) {
          stats.push(`<span class="mini-tag">候选区 ${j.n_candidate_regions}</span>`);
        }
        if (j.n_high_impact != null && j.n_high_impact > 0) {
          stats.push(`<span class="mini-tag high">HIGH ${j.n_high_impact}</span>`);
        }
        return `
          <div class="job-item ${activeCls}" data-job-id="${escapeHtml(j.id)}">
            <div class="job-item-top">
              <div style="display:flex;align-items:center;gap:7px;min-width:0;">
                <span class="status-dot ${escapeHtml(j.status)}"></span>
                <span class="job-item-title" title="${escapeHtml(j.name)}">${escapeHtml(j.name)}</span>
              </div>
              <button class="job-item-del" data-del-id="${escapeHtml(j.id)}" title="删除任务及本地结果">✕</button>
            </div>
            <div class="job-item-meta">
              <span>${modeTxt} · ${escapeHtml(j.stage_label || j.status)}</span>
              <span>${escapeHtml((j.created_at || "").slice(5, 16))}</span>
            </div>
            ${stats.length ? `<div class="job-item-stats">${stats.join("")}</div>` : ""}
          </div>
        `;
      })
      .join("");

    listEl.querySelectorAll(".job-item").forEach((item) => {
      item.addEventListener("click", (e) => {
        const delBtn = e.target.closest(".job-item-del");
        if (delBtn) {
          e.stopPropagation();
          deleteJob(delBtn.dataset.delId);
          return;
        }
        closeHistoryDrawer();
        selectJob(item.dataset.jobId, false);
      });
    });
  }

  async function deleteJob(jobId) {
    if (!confirm("确定要删除该任务及其本地输出目录吗？")) return;
    try {
      await apiFetch(`/api/jobs/${jobId}`, { method: "DELETE" });
      if (state.activeJobId === jobId) {
        closeSSE();
        state.activeJobId = null;
        state.activeJobResults = null;
        $("monitor-content").classList.add("hidden");
        $("monitor-empty").classList.remove("hidden");
        $("results-content").classList.add("hidden");
        $("results-empty").classList.remove("hidden");
      }
      await refreshJobList();
      toast("任务已删除", "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function closeSSE() {
    if (state.sse) {
      state.sse.close();
      state.sse = null;
    }
  }

  async function selectJob(jobId, preferMonitor = false) {
    state.activeJobId = jobId;
    renderJobList();
    closeSSE();

    const job = state.jobs.find((j) => j.id === jobId);
    if (!job) return;

    if (preferMonitor || job.status === "running" || job.status === "queued" || job.status === "failed" || job.status === "cancelled") {
      switchView("monitor");
      await loadMonitorView(jobId);
    } else if (job.status === "completed") {
      await loadMonitorView(jobId);
      await openJobResults(jobId);
    }
  }

  /* ==================== 运行监控与 SSE ==================== */
  async function loadMonitorView(jobId) {
    $("monitor-empty").classList.add("hidden");
    $("monitor-content").classList.remove("hidden");
    const logEl = $("mon-log-viewer");
    logEl.textContent = "";

    const data = await apiFetch(`/api/jobs/${jobId}`);
    updateMonitorUI(data.job);
    if (data.logs && data.logs.length) {
      logEl.textContent = formatLogLines(data.logs) + "\n";
      logEl.scrollTop = logEl.scrollHeight;
    }

    if (data.job.status === "running" || data.job.status === "queued") {
      closeSSE();
      const es = new EventSource(`/api/jobs/${jobId}/stream`);
      state.sse = es;
      let existingCount = (data.logs || []).length;

      es.onmessage = async (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.job) updateMonitorUI(msg.job);
          if (msg.new_logs && msg.new_logs.length) {
            if (existingCount > 0 && logEl.textContent.trim().length > 0 && msg.type === "update") {
              const allLines = msg.new_logs;
              if (allLines.length > existingCount) {
                logEl.textContent += formatLogLines(allLines.slice(existingCount)) + "\n";
              }
              existingCount = 0;
            } else {
              logEl.textContent += formatLogLines(msg.new_logs) + "\n";
            }
            logEl.scrollTop = logEl.scrollHeight;
          }
          if (msg.type === "done") {
            closeSSE();
            await refreshJobList();
            if (msg.job && msg.job.status === "completed") {
              toast("分析完成，正在打开结果中心…", "ok");
              await openJobResults(jobId);
            } else if (msg.job && msg.job.status === "failed") {
              toast("分析运行失败，请查看日志详情", "error");
            }
          }
        } catch (err) {
          console.error(err);
        }
      };

      es.onerror = () => {
        closeSSE();
      };
    }
  }

  function updateMonitorUI(job) {
    $("mon-job-name").textContent = job.name;
    $("mon-mode-badge").textContent =
      job.mode === "compare"
        ? "材料 vs 野生型比较"
        : job.mode === "mutmap_plus"
          ? "MutMap+ (ΔSNP-index)"
          : "标准 MutMap";
    $("mon-mode-badge").className = job.mode === "compare" ? "badge purple" : "badge teal";

    const stMap = {
      queued: ["等待中", "running"],
      running: ["运行中", "running"],
      completed: ["已完成", "ok"],
      failed: ["运行失败", "failed"],
      cancelled: ["已终止", ""],
    };
    const [stText, stCls] = stMap[job.status] || [job.status, ""];
    $("mon-status-badge").textContent = stText;
    $("mon-status-badge").className = `badge ${stCls}`;
    $("mon-duration").textContent = job.duration_sec != null ? `耗时：${job.duration_sec} 秒` : `创建于：${job.created_at}`;

    $("btn-cancel-job").classList.toggle("hidden", !(job.status === "running" || job.status === "queued"));
    $("btn-goto-results").classList.toggle("hidden", job.status !== "completed");

    $("mon-progress-fill").style.width = `${job.progress || 0}%`;
    $("mon-stage-text").textContent = job.stage_label || "";
    $("mon-progress-pct").textContent = `${job.progress || 0}%`;

    const states = job.stage_states || {};
    const iconMap = { done: "✓", running: "●", pending: "○", skipped: "—", failed: "✕" };
    const stageList = job.stages && job.stages.length
      ? job.stages
      : (job.mode === "compare" && state.compareStages.length ? state.compareStages : state.stages);
    $("stage-stepper").innerHTML = stageList
      .map((s) => {
        const st = states[s.id] || "pending";
        return `
          <div class="stage-node ${st}">
            <div class="st-icon">${iconMap[st] || "○"}</div>
            <div>${escapeHtml(s.label)}</div>
          </div>`;
      })
      .join("");

    if (job.error) {
      $("mon-error-box").textContent = job.error;
      $("mon-error-box").classList.remove("hidden");
    } else {
      $("mon-error-box").classList.add("hidden");
    }
  }

  /* ==================== 宽幅结果可视化中心 ==================== */
  async function openJobResults(jobId) {
    try {
      const res = await apiFetch(`/api/jobs/${jobId}/results`);
      state.activeJobResults = res;
      state.regionFilter = null;
      renderResults(res);
      switchView("results");
    } catch (err) {
      toast(`加载分析结果失败：${err.message}`, "error");
    }
  }

  function renderResults(res) {
    $("results-empty").classList.add("hidden");
    $("results-content").classList.remove("hidden");

    const job = res.job;
    const isCompare = job.mode === "compare";
    const summary = res.summary || {};
    const fs = summary.filter_summary || {};
    const variants = res.candidate_variants || [];
    const regions = res.candidate_regions || [];

    // 按任务类型切换展示对应的子标签页（BSA 定位 vs 材料对比突变）
    document.querySelectorAll(".subtabs-seg .subtab").forEach((tab) => {
      const grp = tab.dataset.modeGroup || "all";
      const show = grp === "all" || (isCompare ? grp === "compare" : grp === "bsa");
      tab.classList.toggle("hidden", !show);
    });

    $("res-job-name").textContent = job.name;
    $("res-mode-badge").textContent = isCompare
      ? t("材料 vs 野生型比较", "Line vs. WT Compare")
      : job.mode === "mutmap_plus"
        ? "MutMap+ (ΔSNP-index)"
        : t("标准 MutMap", "Standard MutMap");
    $("res-mode-badge").className = isCompare ? "badge purple" : "badge teal";
    $("res-time-badge").textContent = t(
      `${job.finished_at || job.created_at} · 耗时 ${job.duration_sec ?? "—"} 秒`,
      `${job.finished_at || job.created_at} · Runtime ${job.duration_sec ?? "—"} s`
    );

    if (isCompare) {
      const cmp = res.compare || {};
      const kpi = cmp.kpi || {};
      $("kpi-label-1").textContent = t("差异突变总位点", "Differential Variants");
      $("kpi-variants").textContent = (kpi.n_variants ?? 0).toLocaleString();
      $("kpi-variants-sub").textContent = `SNP ${(kpi.n_snps ?? 0).toLocaleString()} · INDEL ${(kpi.n_indels ?? 0).toLocaleString()}`;

      $("kpi-label-2").textContent = t("存在突变的基因", "Mutated Genes");
      $("kpi-regions").textContent = (kpi.n_mutated_genes ?? 0).toLocaleString();
      $("kpi-regions-sub").textContent = t(
        `其中 HIGH/MODERATE 编码基因 ${(kpi.n_coding_genes ?? 0).toLocaleString()} 个`,
        `${(kpi.n_coding_genes ?? 0).toLocaleString()} coding genes with HIGH/MODERATE`
      );

      $("kpi-label-3").textContent = t("高影响破坏性突变 (HIGH)", "High-Impact Variants (HIGH)");
      $("kpi-high").textContent = (kpi.n_high_variants ?? 0).toLocaleString();
      $("kpi-high-sub").textContent = t(
        `涉及 ${(kpi.n_high_genes ?? 0).toLocaleString()} 个基因（移码/无义/剪接）`,
        `${(kpi.n_high_genes ?? 0).toLocaleString()} genes (frameshift/nonsense/splice)`
      );

      $("kpi-label-4").textContent = t("中等影响错义突变 (MODERATE)", "Moderate Missense (MODERATE)");
      $("kpi-windows").textContent = (kpi.n_moderate_variants ?? 0).toLocaleString();
      $("kpi-windows-sub").textContent = t(
        `纯合 ${(kpi.n_hom ?? 0).toLocaleString()} · 杂合 ${(kpi.n_het ?? 0).toLocaleString()}`,
        `Hom ${(kpi.n_hom ?? 0).toLocaleString()} · Het ${(kpi.n_het ?? 0).toLocaleString()}`
      );

      $("report-iframe-wrap").classList.add("hidden");
      $("report-missing-msg").classList.add("hidden");
      $("btn-open-report-tab").classList.add("hidden");
      $("btn-download-report").classList.add("hidden");

      renderFilterFunnel(res.filter_summary || []);
      renderPlotsGallery(res.plots || []);
      renderCompareResults(res);
      renderPhenotypeTab(res);
      renderPrimerTabSetup(res);
      renderQcAndFiles(res);
      renderBriefTab(res);

      switchSubtab("brief");
      return;
    }

    $("kpi-label-1").textContent = t("保留有效变异", "Kept Variants");
    $("kpi-label-2").textContent = t("显著候选区间", "Mapped Candidate Regions");
    $("kpi-label-3").textContent = t("高影响候选变异 (HIGH)", "High-Impact Variants (HIGH)");
    $("kpi-label-4").textContent = t("滑动窗口数", "Sliding Windows");

    const kept = summary.n_variants_kept ?? fs.kept_variants ?? 0;
    const snps = fs.kept_snps ?? 0;
    const indels = fs.kept_indels ?? 0;
    $("kpi-variants").textContent = kept.toLocaleString();
    $("kpi-variants-sub").textContent = `SNP ${snps.toLocaleString()} · INDEL ${indels.toLocaleString()}`;

    $("kpi-regions").textContent = String(regions.length);
    const p99Count = regions.filter((r) => String(r.SIGNIFICANCE || r.significance || "").toLowerCase().includes("99")).length;
    $("kpi-regions-sub").textContent =
      p99Count > 0
        ? t(`其中 ${p99Count} 个达 p99 极显著`, `${p99Count} highly significant (≥ p99)`)
        : t("合并超过 p95 / p99 区间", "Merged intervals exceeding p95 / p99");

    const highCnt = variants.filter((v) => (v.IMPACT || v.impact || "").toUpperCase() === "HIGH").length;
    const modCnt = variants.filter((v) => (v.IMPACT || v.impact || "").toUpperCase() === "MODERATE").length;
    $("kpi-high").textContent = String(highCnt);
    $("kpi-high-sub").textContent = t(`MODERATE 中等影响 ${modCnt} 个`, `${modCnt} MODERATE missense variants`);

    $("kpi-windows").textContent = (summary.n_windows ?? 0).toLocaleString();
    $("kpi-windows-sub").textContent = t(
      `输入总记录 ${(fs.total_vcf_records ?? 0).toLocaleString()} 条`,
      `${(fs.total_vcf_records ?? 0).toLocaleString()} raw VCF records`
    );

    if (res.report_url) {
      $("report-iframe-wrap").classList.remove("hidden");
      $("report-missing-msg").classList.add("hidden");
      $("report-iframe").src = `${res.report_url}?t=${Date.now()}`;
      $("btn-open-report-tab").href = res.report_url;
      $("btn-open-report-tab").classList.remove("hidden");
      $("btn-download-report").href = res.report_url;
      $("btn-download-report").classList.remove("hidden");
    } else {
      $("report-iframe-wrap").classList.add("hidden");
      $("report-missing-msg").classList.remove("hidden");
      $("btn-open-report-tab").classList.add("hidden");
      $("btn-download-report").classList.add("hidden");
    }

    renderFilterFunnel(res.filter_summary || []);
    renderPlotsGallery(res.plots || []);
    renderChromStatsTab(res);
    renderMultiMethodTab(res);
    renderCandidateRegionsTable(regions);
    renderPhenotypeTab(res);
    renderPrimerTabSetup(res);

    state.impactFilter = "ALL";
    state.variantSearch = "";
    state.regionFilter = null;
    $("variant-search").value = "";
    $("region-filter-chip").classList.add("hidden");
    document.querySelectorAll("#impact-filter-group .filter-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.impact === "ALL");
    });
    renderCandidateVariantsTable();
    renderQcAndFiles(res);
    renderBriefTab(res);

    switchSubtab("brief");
  }

  function renderFilterFunnel(rows) {
    const labelMap = {
      total_vcf_records: ["输入 VCF 变异总数", "total"],
      kept_variants: ["通过全部过滤（保留差异/有效位点）", "kept"],
      kept_snps: ["  └ 保留 SNP", "sub"],
      kept_indels: ["  └ 保留 INDEL", "sub"],
      discard_low_qual: ["丢弃：低于最小变异质量 (QUAL)", "discard"],
      discard_missing_gt: ["丢弃：基因型缺失 (./.)", "discard"],
      discard_low_depth: ["丢弃：低于最小测序深度 (DP)", "discard"],
      discard_same_genotype: ["剔除：待测材料与野生型基因型相同（共有背景）", "discard"],
      discard_wt_only_scope: ["剔除：野生型独有位点（材料与参考一致）", "discard"],
      discard_zygosity: ["过滤：不满足纯合/杂合限定条件", "discard"],
      discard_indel: ["过滤：未启用 INDEL 纳入", "discard"],
      discard_low_af: ["过滤：ALT 等位基因支持率未达阈值", "discard"],
      discard_non_ems: ["过滤：非经典 EMS 转换（非 G>A / C>T）", "discard"],
      discard_non_biallelic: ["丢弃：非双等位 / 多等位", "discard"],
      discard_missing_ad: ["丢弃：缺少 AD 深度字段", "discard"],
      discard_not_homozygous: ["丢弃：亲本非纯合 (非 0/0 或 1/1)", "discard"],
      discard_monomorphic: ["丢弃：单态位点（突变池无变异）", "discard"],
      discard_fixed_alt: ["丢弃：双池固定 ALT（背景差异）", "discard"],
      discard_depth: ["丢弃：测序深度越界 (-d/-D)", "discard"],
      discard_min_snpindex: ["丢弃：低于最小 SNP-index (-m)", "discard"],
      discard_strand_bias: ["丢弃：链偏好性过滤 (-S)", "discard"],
    };

    if (!rows.length) {
      $("funnel-chart").innerHTML = `<div class="muted">无过滤统计记录</div>`;
      return;
    }

    const totalRow = rows.find((r) => r.stage === "total_vcf_records");
    const total = totalRow ? Math.max(1, parseInt(totalRow.count, 10)) : 1;
    $("funnel-total-text").textContent = `总计读取 ${total.toLocaleString()} 条 VCF 记录`;

    $("funnel-chart").innerHTML = rows
      .filter((r) => parseInt(r.count || "0", 10) > 0 || r.stage === "kept_variants" || r.stage === "total_vcf_records")
      .map((r) => {
        const cnt = parseInt(r.count || "0", 10);
        const pct = parseFloat(r.percent || "0");
        const [label, cls] = labelMap[r.stage] || [r.stage, "discard"];
        const width = Math.min(100, Math.max(0.5, (cnt / total) * 100));
        return `
          <div class="funnel-row">
            <div class="funnel-label">${escapeHtml(label)}</div>
            <div class="funnel-bar-bg">
              <div class="funnel-bar-fill ${cls}" style="width:${width.toFixed(2)}%"></div>
            </div>
            <div class="funnel-num">${cnt.toLocaleString()} (${pct.toFixed(1)}%)</div>
          </div>`;
      })
      .join("");
  }

  function renderPlotsGallery(plots) {
    const el = $("plots-gallery");
    if (!plots.length) {
      el.innerHTML = `<div class="muted">本次任务未生成静态图表。</div>`;
      return;
    }
    el.innerHTML = plots
      .map((p) => {
        const body = p.is_image
          ? `<img src="${escapeHtml(p.url)}" alt="${escapeHtml(p.title)}" data-zoom-url="${escapeHtml(p.url)}" data-zoom-title="${escapeHtml(p.title)} (${escapeHtml(p.filename)})" />`
          : `<div style="padding:28px;">矢量文档 <code>${escapeHtml(p.filename)}</code>（${formatBytes(p.size_bytes)}）<br/><br/><a class="btn btn-primary btn-sm" href="${escapeHtml(p.url)}" target="_blank">打开 / 下载文档</a></div>`;
        return `
          <div class="plot-card">
            <div class="plot-card-head">
              <span>${escapeHtml(p.title)} <span class="muted">(${escapeHtml(p.filename)})</span></span>
              <a class="btn btn-secondary btn-sm" href="${escapeHtml(p.url)}" download="${escapeHtml(p.filename)}">下载原图</a>
            </div>
            <div class="plot-card-body">${body}</div>
          </div>`;
      })
      .join("");

    el.querySelectorAll("img[data-zoom-url]").forEach((img) => {
      img.addEventListener("click", () => {
        openLightbox(img.dataset.zoomUrl, img.dataset.zoomTitle);
      });
    });
  }

  function clearRegionFilter() {
    state.regionFilter = null;
    $("region-filter-chip").classList.add("hidden");
    $("regions-table").querySelectorAll("tbody tr").forEach((tr) => tr.classList.remove("selected-row"));
    renderCandidateVariantsTable();
  }

  function renderCandidateRegionsTable(regions) {
    const tbl = $("regions-table");
    $("regions-count-text").textContent = `共 ${regions.length} 个显著区间`;
    if (!regions.length) {
      tbl.querySelector("thead").innerHTML = "";
      tbl.querySelector("tbody").innerHTML = `<tr><td class="muted" style="padding:16px;">未检出超过 p95 阈值的候选区间。</td></tr>`;
      return;
    }
    const cols = Object.keys(regions[0]);
    tbl.querySelector("thead").innerHTML = `<tr>${cols.map((c) => `<th>${escapeHtml(c)}</th>`).join("")}</tr>`;
    tbl.querySelector("tbody").innerHTML = regions
      .map(
        (row, idx) =>
          `<tr data-region-idx="${idx}">${cols
            .map((c) => {
              const v = row[c] ?? "";
              if (c.toUpperCase() === "SIGNIFICANCE") {
                const cls = String(v).toLowerCase().includes("99") ? "high" : "moderate";
                return `<td><span class="badge ${cls}">${escapeHtml(v)}</span></td>`;
              }
              return `<td>${escapeHtml(v)}</td>`;
            })
            .join("")}</tr>`
      )
      .join("");

    // 点击候选区间行联动筛选下方变异表
    tbl.querySelectorAll("tbody tr[data-region-idx]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const idx = parseInt(tr.dataset.regionIdx, 10);
        const reg = regions[idx];
        if (!reg) return;
        const chrom = String(reg.CHROM || reg.chrom || "");
        const start = parseInt(reg.START || reg.start || "0", 10);
        const end = parseInt(reg.END || reg.end || "0", 10);

        if (state.regionFilter && state.regionFilter.chrom === chrom && state.regionFilter.start === start && state.regionFilter.end === end) {
          clearRegionFilter();
          return;
        }
        state.regionFilter = { chrom, start, end };
        tbl.querySelectorAll("tbody tr").forEach((r) => r.classList.toggle("selected-row", r === tr));
        $("region-filter-text").textContent = `已锁定区间：${chrom}:${start.toLocaleString()}–${end.toLocaleString()}`;
        $("region-filter-chip").classList.remove("hidden");
        renderCandidateVariantsTable();
      });
    });
  }

  function renderCandidateVariantsTable() {
    const all = state.activeJobResults?.candidate_variants || [];
    const impact = state.impactFilter;
    const kw = state.variantSearch;
    const rf = state.regionFilter;

    const filtered = all.filter((row) => {
      const imp = (row.IMPACT || row.impact || "").toUpperCase();
      if (impact !== "ALL" && imp !== impact) return false;
      if (rf) {
        const rc = String(row.CHROM || row.chrom || "");
        const pos = parseInt(row.POSI || row.POS || "0", 10);
        if (rc !== rf.chrom || pos < rf.start || pos > rf.end) return false;
      }
      if (kw) {
        const joined = Object.values(row).join(" ").toLowerCase();
        if (!joined.includes(kw)) return false;
      }
      return true;
    });

    state.filteredVariants = filtered;
    $("variants-count-bar").textContent = `显示 ${filtered.length.toLocaleString()} / ${all.length.toLocaleString()} 条候选变异记录`;

    const tbl = $("variants-table");
    if (!filtered.length) {
      tbl.querySelector("thead").innerHTML = "";
      tbl.querySelector("tbody").innerHTML = `<tr><td class="muted" style="padding:16px;">当前筛选条件下无匹配变异。</td></tr>`;
      return;
    }

    const cols = Object.keys(filtered[0]);
    tbl.querySelector("thead").innerHTML = `<tr>${cols.map((c) => `<th>${escapeHtml(c)}</th>`).join("")}<th>验证标记</th></tr>`;
    const displayRows = filtered.slice(0, 500);
    tbl.querySelector("tbody").innerHTML = displayRows
      .map(
        (row, rIdx) =>
          `<tr>${cols
            .map((c) => {
              const up = c.toUpperCase();
              const v = row[c] ?? "";
              if (up === "IMPACT") {
                const low = String(v).toLowerCase();
                return `<td><span class="badge ${escapeHtml(low)}">${escapeHtml(v)}</span></td>`;
              }
              if (up === "REF" || up === "ALT") {
                return `<td>${renderColoredBases(v)}</td>`;
              }
              if (up === "SIGNIFICANCE") {
                const cls = String(v).toLowerCase().includes("99") ? "high" : String(v).toLowerCase().includes("95") ? "moderate" : "";
                return cls ? `<td><span class="badge ${cls}">${escapeHtml(v)}</span></td>` : `<td>${escapeHtml(v)}</td>`;
              }
              return `<td>${escapeHtml(v)}</td>`;
            })
            .join("")}<td><button type="button" class="btn-table-action" data-primer-row="${rIdx}">设计引物 →</button></td></tr>`
      )
      .join("");

    tbl.querySelectorAll("button[data-primer-row]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const rIdx = parseInt(btn.dataset.primerRow, 10);
        if (displayRows[rIdx]) openPrimerDesignerForVariant(displayRows[rIdx]);
      });
    });
  }

  function exportFilteredVariantsCsv() {
    const rows = state.filteredVariants || [];
    if (!rows.length) {
      toast("当前没有可导出的筛选记录", "error");
      return;
    }
    const cols = Object.keys(rows[0]);
    const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const lines = [cols.map(esc).join(",")];
    rows.forEach((r) => lines.push(cols.map((c) => esc(r[c])).join(",")));
    const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `mutmap_candidate_variants_${state.impactFilter}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function renderQcAndFiles(res) {
    const summary = res.summary || {};
    const qc = res.qc || {};

    const diagObj = qc.diagnostics || {};
    const diags = Array.isArray(diagObj) ? diagObj : (diagObj.warnings || []);
    const diagEl = $("qc-diagnostics-list");
    const recRange = !Array.isArray(diagObj) && Array.isArray(diagObj.recommended_depth_range)
      ? `<div class="check-row ok"><span class="check-icon">i</span><div><strong>建议测序深度范围</strong>：${diagObj.recommended_depth_range[0]}× – ${diagObj.recommended_depth_range[1]}×</div></div>`
      : "";
    if (!diags.length) {
      diagEl.innerHTML = `<div class="check-row ok"><span class="check-icon">✓</span><div>全部 QC 指标正常，未发现异常告警。</div></div>${recRange}`;
    } else {
      diagEl.innerHTML =
        diags
          .map((d) => {
            if (typeof d === "string") {
              return `<div class="check-row warn"><span class="check-icon">!</span><div>${escapeHtml(d)}</div></div>`;
            }
            const sev = String(d.severity || d.level || "warn").toLowerCase();
            const cls = sev.includes("err") || sev.includes("crit") ? "error" : sev.includes("warn") ? "warn" : "ok";
            const icon = cls === "error" ? "✕" : cls === "warn" ? "!" : "✓";
            const msg = d.message || d.detail || d.suggestion || JSON.stringify(d);
            const tip = d.suggestion && d.message ? `<div class="muted" style="margin-top:2px;">建议：${escapeHtml(d.suggestion)}</div>` : "";
            return `
              <div class="check-row ${cls}">
                <span class="check-icon">${icon}</span>
                <div><strong>${escapeHtml(d.code || d.parameter || d.category || "诊断")}</strong>：${escapeHtml(msg)}${tip}</div>
              </div>`;
          })
          .join("") + recRange;
    }

    const depths = (qc.variant && qc.variant.depths) || {};
    const winQc = qc.window || {};
    const ann = summary.annotation_stats || {};
    const kvItems = [];
    Object.entries(depths).forEach(([sampleKey, st]) => {
      if (st && st.median != null) {
        kvItems.push({
          k: `${sampleKey} 测序深度（中位 / 均值）`,
          v: `${st.median}× / ${st.mean}× (P5–P95: ${st.p5}–${st.p95})`,
        });
      }
    });
    if (winQc.window_kb != null) {
      kvItems.push({
        k: "滑窗密度（每窗中位变异数 / 空窗率）",
        v: `${winQc.median_variants_per_window ?? "—"} 个/窗 · 空窗 ${winQc.pct_empty_windows ?? 0}%`,
      });
    }
    if (qc.contig_n50_bp) kvItems.push({ k: "基因组 Contig N50", v: `${Number(qc.contig_n50_bp).toLocaleString()} bp` });
    if (qc.n_contigs) kvItems.push({ k: "Contig 总数", v: String(qc.n_contigs) });
    if (ann.loaded_transcripts != null) {
      kvItems.push({ k: "加载转录本（编码）", v: `${ann.loaded_transcripts} (${ann.loaded_coding_transcripts ?? 0})` });
      if (ann.ref_checked != null) {
        kvItems.push({ k: "FASTA 参考碱基校验", v: `抽检 ${ann.ref_checked} 处，失配 ${ann.ref_mismatches ?? 0} 处` });
      }
      if (ann.gff_file) {
        kvItems.push({ k: "基因注释文件", v: ann.gff_file });
      }
    }
    if (res.job?.mode === "compare" && res.compare) {
      const cmp = res.compare;
      const ck = cmp.kpi || {};
      kvItems.push({ k: "对照样本映射", v: `${cmp.wt_sample_name} vs ${cmp.target_sample_name}` });
      kvItems.push({ k: "碱基替换特征", v: `Ti/Tv = ${ck.ti_tv ?? "N/A"} · G>A/C>T ${ck.ems_pct ?? 0}%` });
    }
    $("qc-metrics-summary").innerHTML = kvItems.length
      ? kvItems.map((it) => `<div class="kv-item"><div class="kv-k">${escapeHtml(it.k)}</div><div class="kv-v">${escapeHtml(it.v)}</div></div>`).join("")
      : `<div class="muted">暂无额外深度/注释统计</div>`;

    if (res.job?.mode === "compare" && res.compare) {
      const flt = res.compare.filters || {};
      const cmpParamRows = [
        ["对比输入方式", res.compare.input_mode || "joint_vcf", "按实验数据形态匹配野生型与待测材料"],
        ["最小测序深度 (DP)", `${flt.min_depth ?? 5}×`, "过滤低覆盖位点，降低测序假阳性"],
        ["最小变异质量 (QUAL)", String(flt.min_qual ?? 20), "剔除低质量检出位点（QUAL 缺失时自动放行）"],
        ["待测材料最小 ALT 比例", String(flt.min_alt_af ?? 0.2), "含 AD 字段时过滤低频测序噪声"],
        ["基因型纯杂合筛选", String(flt.zygosity_filter || "all"), "all=全部 / hom_only=仅纯合 / het_only=仅杂合"],
        ["差异比较方向", String(flt.diff_scope || "target_mutations"), "target_mutations=待测材料新增突变 / all_diff=含 WT 独有"],
        ["包含 INDEL / 仅限 EMS", `INDEL=${flt.include_indel ? "开" : "关"} · EMS=${flt.ems_only ? "仅 G>A/C>T" : "全类型"}`, "控制移码缺失纳入与 EMS 转换筛查"],
      ];
      $("autoparams-table").querySelector("tbody").innerHTML = cmpParamRows
        .map(
          ([label, val, desc]) => `
          <tr>
            <td><strong>${escapeHtml(label)}</strong></td>
            <td><code>${escapeHtml(val)}</code></td>
            <td><code>${escapeHtml(val)}</code></td>
            <td>${escapeHtml(desc)}</td>
          </tr>`
        )
        .join("");
      $("repro-cmd-box").textContent =
        `# MutMap Studio 材料对比模式（纯 Python 原生）\n` +
        `# 输入模式: ${res.compare.input_mode} | 对照: ${res.compare.wt_sample_name} vs ${res.compare.target_sample_name}\n` +
        `# 过滤参数: min_depth=${flt.min_depth ?? 5}, min_qual=${flt.min_qual ?? 20}, min_alt_af=${flt.min_alt_af ?? 0.2}, zygosity=${flt.zygosity_filter || "all"}, include_indel=${Boolean(flt.include_indel)}, ems_only=${Boolean(flt.ems_only)}`;
    } else {
      const reqP = summary.parameters_requested || {};
      const resP = summary.parameters_resolved || {};
      const reasons = summary.auto_parameter_reasons || {};
      const keys = ["min_depth", "max_depth", "window", "step", "min_contig_len", "null_method", "seed"];
      const nameZh = {
        min_depth: "最小深度 (-d)",
        max_depth: "最大深度 (-D)",
        window: "滑窗大小 kb (-w)",
        step: "滑窗步长 kb (-s)",
        min_contig_len: "最短 Contig 长度 (--min-contig-len)",
        null_method: "显著性阈值算法 (--null-method)",
        seed: "随机种子 (--seed)",
      };
      $("autoparams-table").querySelector("tbody").innerHTML = keys
        .map(
          (k) => `
          <tr>
            <td><strong>${escapeHtml(nameZh[k] || k)}</strong></td>
            <td><code>${escapeHtml(reqP[k] ?? "—")}</code></td>
            <td><code>${escapeHtml(resP[k] ?? "—")}</code></td>
            <td>${escapeHtml(reasons[k] || "—")}</td>
          </tr>`
        )
        .join("");

      $("repro-cmd-box").textContent = summary.reproducible_command || "（无记录）";
    }

    const files = res.files || [];
    $("export-files-list").innerHTML = files
      .map(
        (f) => `
        <a class="file-item" href="${escapeHtml(f.url)}" download="${escapeHtml(f.filename)}" title="点击下载 ${escapeHtml(f.rel_path)}">
          <span class="file-rel">${escapeHtml(f.rel_path)}</span>
          <span class="muted">${formatBytes(f.size_bytes)}</span>
        </a>`
      )
      .join("");
  }

  /* ==================== 多算法 BSA 交叉验证交互图谱与共识表 ==================== */
  function traceSmoothPoints(ctx, pts) {
    const n = pts.length;
    if (n === 0) return;
    ctx.moveTo(pts[0][0], pts[0][1]);
    if (n === 1) return;
    if (n === 2) {
      ctx.lineTo(pts[1][0], pts[1][1]);
      return;
    }
    const dx = new Array(n - 1);
    const dy = new Array(n - 1);
    const m = new Array(n - 1);
    for (let i = 0; i < n - 1; i++) {
      dx[i] = pts[i + 1][0] - pts[i][0];
      dy[i] = pts[i + 1][1] - pts[i][1];
      m[i] = Math.abs(dx[i]) > 1e-6 ? dy[i] / dx[i] : 0;
    }
    const t = new Array(n);
    t[0] = m[0];
    t[n - 1] = m[n - 2];
    for (let i = 1; i < n - 1; i++) {
      if (m[i - 1] * m[i] <= 0) t[i] = 0;
      else {
        const w1 = 2 * dx[i] + dx[i - 1];
        const w2 = dx[i] + 2 * dx[i - 1];
        t[i] = (w1 + w2) / (w1 / m[i - 1] + w2 / m[i]);
      }
    }
    for (let i = 0; i < n - 1; i++) {
      const step = dx[i];
      if (Math.abs(step) <= 1e-6) {
        ctx.lineTo(pts[i + 1][0], pts[i + 1][1]);
      } else {
        ctx.bezierCurveTo(
          pts[i][0] + step / 3,
          pts[i][1] + (t[i] * step) / 3,
          pts[i + 1][0] - step / 3,
          pts[i + 1][1] - (t[i + 1] * step) / 3,
          pts[i + 1][0],
          pts[i + 1][1]
        );
      }
    }
  }

  function renderMultiMethodTab(res) {
    const mm = res.multi_method;
    if (!mm || !mm.enabled) {
      $("mm-empty-msg").classList.remove("hidden");
      $("mm-content").classList.add("hidden");
      return;
    }
    $("mm-empty-msg").classList.add("hidden");
    $("mm-content").classList.remove("hidden");

    const mc = mm.method_counts || {};
    $("mm-cnt-snp").textContent = String(mc.snp_index_regions ?? 0);
    $("mm-cnt-gp").textContent = String(mc.g_prime_regions ?? 0);
    $("mm-cnt-ed").textContent = String(mc.ed4_regions ?? 0);
    $("mm-cnt-cons3").textContent = String(mc.consensus_3_of_3 ?? 0);

    const th = mm.thresholds || {};
    $("mm-thresh-summary").textContent =
      `G' FDR 0.05 阈值 ≈ ${th.g_prime_fdr05 ?? "—"} · FDR 0.01 ≈ ${th.g_prime_fdr01 ?? "—"} · ED⁴ 阈值 = ${th.ed4_cutoff ?? "—"}`;

    const dlBtn = $("btn-mm-download-plot");
    const mmPlot = (res.plots || []).find((p) => p.filename.includes("multi_method"));
    if (mmPlot) {
      dlBtn.href = mmPlot.url;
      dlBtn.download = mmPlot.filename;
      dlBtn.classList.remove("hidden");
    } else {
      dlBtn.classList.add("hidden");
    }

    // 染色体切换胶囊（优先选中含最高置信共识区的染色体）
    const chroms = mm.chroms || [];
    const cons = mm.consensus_regions || [];
    state.mmSelectedChrom = cons.length ? cons[0].CHROM : (chroms[0] || null);
    const pillsEl = $("mm-chr-pills");
    pillsEl.innerHTML = chroms
      .map((c) => `<button type="button" class="mm-chr-pill${c === state.mmSelectedChrom ? " active" : ""}" data-mm-chr="${escapeHtml(c)}">${escapeHtml(c)}</button>`)
      .join("");
    pillsEl.querySelectorAll(".mm-chr-pill").forEach((b) => {
      b.addEventListener("click", () => {
        state.mmSelectedChrom = b.dataset.mmChr;
        pillsEl.querySelectorAll(".mm-chr-pill").forEach((x) => x.classList.toggle("active", x === b));
        drawMultiMethodCanvas();
      });
    });

    // 共识区间表
    const tbl = $("mm-consensus-table");
    if (!cons.length) {
      tbl.querySelector("thead").innerHTML = "";
      tbl.querySelector("tbody").innerHTML = `<tr><td class="muted" style="padding:16px;">三种算法均未检出显著候选区间。</td></tr>`;
    } else {
      const headers = [
        ["CONFIDENCE", "共识置信等级"],
        ["CHROM", "染色体"],
        ["START", "起始 (bp)"],
        ["END", "终止 (bp)"],
        ["SPAN_KB", "跨度 (kb)"],
        ["METHODS", "支持算法"],
        ["PEAK_SNPINDEX", "峰值 SNP-index"],
        ["PEAK_G_PRIME", "峰值 G'"],
        ["MIN_G_FDR", "最小 G' FDR"],
        ["PEAK_ED4", "峰值 ED⁴"],
        ["N_HIGH", "HIGH 变异"],
        ["CANDIDATE_GENES", "候选基因"],
      ];
      tbl.querySelector("thead").innerHTML = `<tr>${headers.map(([, zh]) => `<th>${escapeHtml(zh)}</th>`).join("")}</tr>`;
      tbl.querySelector("tbody").innerHTML = cons
        .map((r) => {
          const cls = r.N_METHODS === 3 ? "ok" : (r.N_METHODS === 2 ? "moderate" : "modifier");
          return `<tr>
            <td><span class="badge ${cls}">${escapeHtml(r.CONFIDENCE)}</span></td>
            <td><strong>${escapeHtml(r.CHROM)}</strong></td>
            <td>${Number(r.START).toLocaleString()}</td>
            <td>${Number(r.END).toLocaleString()}</td>
            <td>${escapeHtml(r.SPAN_KB)}</td>
            <td>${escapeHtml(r.METHODS)}</td>
            <td>${escapeHtml(r.PEAK_SNPINDEX)}</td>
            <td>${escapeHtml(r.PEAK_G_PRIME)}</td>
            <td><code>${escapeHtml(r.MIN_G_FDR)}</code></td>
            <td>${escapeHtml(r.PEAK_ED4)}</td>
            <td>${r.N_HIGH > 0 ? `<span class="badge high">${r.N_HIGH}</span>` : "0"}</td>
            <td>${escapeHtml(r.CANDIDATE_GENES || "—")}</td>
          </tr>`;
        })
        .join("");
    }
  }

  function drawMultiMethodCanvas(hoverIndex = -1) {
    const mm = state.activeJobResults?.multi_method;
    const canvas = $("mm-canvas");
    if (!mm || !canvas || !state.mmSelectedChrom) return;
    const ser = mm.series_by_chr?.[state.mmSelectedChrom];
    if (!ser || !ser.pos || !ser.pos.length) return;

    const dpr = Math.max(window.devicePixelRatio || 1, 2);
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(480, Math.round(rect.width || 960));
    const h = 460;
    canvas.style.height = `${h}px`;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const font = '-apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif';
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, w, h);

    const pad = { l: 64, r: 22, t: 22, b: 34 };
    const plotW = w - pad.l - pad.r;
    const gap = 28;
    const bandH = (h - pad.t - pad.b - gap * 2) / 3;

    const maxPos = Math.max(ser.length || 1, ser.pos[ser.pos.length - 1] || 1);
    const xMap = (bp) => pad.l + (bp / maxPos) * plotW;

    const th = mm.thresholds || {};
    const isPlus = Boolean(mm.mutmap_plus);
    const gMax = Math.max(...ser.g_prime, th.g_prime_fdr01 || 0, th.g_prime_fdr05 || 0, 1) * 1.12;
    const edMax = Math.max(...ser.ed4, th.ed4_cutoff || 0, 0.05) * 1.15;

    const tracks = [
      {
        title: isPlus ? "Method 1 · MutMap+ / QTL-seq (ΔSNP-index)" : "Method 1 · MutMap (SNP-index)",
        vals: ser.snp_index,
        yMin: isPlus ? -1.05 : 0,
        yMax: 1.05,
        ticks: isPlus ? [-1.0, 0.0, 1.0] : [0.0, 0.5, 1.0],
        color: "#007AFF",
        fill: "rgba(0, 122, 255, 0.10)",
        base: isPlus ? 0 : 0.5,
        p95Series: ser.p95,
        p99Series: ser.p99,
        twoSided: isPlus,
      },
      {
        title: "Method 2 · Magwene G'-value (Tricube Smoothed · BH-FDR)",
        vals: ser.g_prime,
        yMin: 0,
        yMax: gMax,
        ticks: [0, gMax * 0.5, gMax * 0.9],
        color: "#0F6D7A",
        fill: "rgba(15, 109, 122, 0.11)",
        base: 0,
        hLineOrange: th.g_prime_fdr05 || 0,
        hLineRed: th.g_prime_fdr01 || 0,
      },
      {
        title: "Method 3 · Euclidean Distance (ED⁴ · Hill et al.)",
        vals: ser.ed4,
        yMin: 0,
        yMax: edMax,
        ticks: [0, edMax * 0.5, edMax * 0.9],
        color: "#D97706",
        fill: "rgba(217, 119, 6, 0.11)",
        base: 0,
        hLineRed: th.ed4_cutoff || 0,
      },
    ];

    const chrCons = (mm.consensus_regions || []).filter((r) => r.CHROM === state.mmSelectedChrom && r.N_METHODS >= 2);

    tracks.forEach((tr, idx) => {
      const top = pad.t + idx * (bandH + gap);
      const yMap = (v) => top + ((tr.yMax - v) / (tr.yMax - tr.yMin)) * bandH;

      // 共识区纵向淡琥珀阴影带
      for (const reg of chrCons) {
        const sx = xMap(reg.START);
        const ex = xMap(reg.END);
        ctx.fillStyle = reg.N_METHODS === 3 ? "rgba(245, 158, 11, 0.13)" : "rgba(0, 122, 255, 0.08)";
        ctx.fillRect(sx, top, Math.max(2, ex - sx), bandH);
      }

      // 水平极简网格与 Y 轴刻度
      ctx.font = `500 10.5px ${font}`;
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      for (const tk of tr.ticks) {
        const y = yMap(tk);
        ctx.strokeStyle = "rgba(60, 60, 67, 0.08)";
        ctx.lineWidth = 0.9;
        ctx.beginPath();
        ctx.moveTo(pad.l, y);
        ctx.lineTo(pad.l + plotW, y);
        ctx.stroke();
        ctx.fillStyle = "#6e6e73";
        ctx.fillText(tk >= 10 ? tk.toFixed(0) : tk.toFixed(tk === 0 ? 1 : 2), pad.l - 8, y);
      }

      // 轨道标题
      ctx.font = `600 11.5px ${font}`;
      ctx.textAlign = "left";
      ctx.textBaseline = "bottom";
      ctx.fillStyle = "#1d1d1f";
      ctx.fillText(tr.title, pad.l, top - 5);

      ctx.save();
      ctx.beginPath();
      ctx.rect(pad.l, top, plotW, bandH);
      ctx.clip();

      // 阈值参考线
      if (tr.p95Series) {
        const drawTh = (arr, col, dash, sign = 1) => {
          const pts = ser.pos.map((p, i) => [xMap(p), yMap(sign * Math.abs(arr[i]))]);
          ctx.save();
          ctx.strokeStyle = col;
          ctx.lineWidth = 1.2;
          ctx.globalAlpha = 0.8;
          if (dash) ctx.setLineDash(dash);
          ctx.beginPath();
          traceSmoothPoints(ctx, pts);
          ctx.stroke();
          ctx.restore();
        };
        drawTh(tr.p95Series, "#FF9500", [4, 3], 1);
        drawTh(tr.p99Series, "#FF3B30", null, 1);
        if (tr.twoSided) {
          drawTh(tr.p95Series, "#FF9500", [4, 3], -1);
          drawTh(tr.p99Series, "#FF3B30", null, -1);
        }
      }
      if (tr.hLineOrange > 0) {
        const y = yMap(tr.hLineOrange);
        ctx.save();
        ctx.strokeStyle = "#FF9500";
        ctx.lineWidth = 1.2;
        ctx.setLineDash([4, 3]);
        ctx.beginPath();
        ctx.moveTo(pad.l, y);
        ctx.lineTo(pad.l + plotW, y);
        ctx.stroke();
        ctx.restore();
      }
      if (tr.hLineRed > 0) {
        const y = yMap(tr.hLineRed);
        ctx.save();
        ctx.strokeStyle = "#FF3B30";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(pad.l, y);
        ctx.lineTo(pad.l + plotW, y);
        ctx.stroke();
        ctx.restore();
      }

      // 平滑主曲线 + 空气感面积填充
      const pts = ser.pos.map((p, i) => [xMap(p), yMap(tr.vals[i])]);
      if (pts.length >= 2) {
        ctx.fillStyle = tr.fill;
        ctx.beginPath();
        traceSmoothPoints(ctx, pts);
        const by = yMap(tr.base);
        ctx.lineTo(pts[pts.length - 1][0], by);
        ctx.lineTo(pts[0][0], by);
        ctx.closePath();
        ctx.fill();

        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 4.0;
        ctx.lineCap = "round";
        ctx.beginPath();
        traceSmoothPoints(ctx, pts);
        ctx.stroke();

        ctx.strokeStyle = tr.color;
        ctx.lineWidth = 2.3;
        ctx.lineCap = "round";
        ctx.beginPath();
        traceSmoothPoints(ctx, pts);
        ctx.stroke();
      }

      // 悬浮高亮点
      if (hoverIndex >= 0 && hoverIndex < pts.length) {
        const [hx, hy] = pts[hoverIndex];
        ctx.beginPath();
        ctx.arc(hx, hy, 4.5, 0, Math.PI * 2);
        ctx.fillStyle = tr.color;
        ctx.fill();
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 1.8;
        ctx.stroke();
      }
      ctx.restore();

      // 极简底轴线
      ctx.strokeStyle = "rgba(60, 60, 67, 0.22)";
      ctx.lineWidth = 0.9;
      ctx.beginPath();
      ctx.moveTo(pad.l, top + bandH);
      ctx.lineTo(pad.l + plotW, top + bandH);
      ctx.stroke();
    });

    // 同步垂直十字准星
    if (hoverIndex >= 0 && hoverIndex < ser.pos.length) {
      const hx = xMap(ser.pos[hoverIndex]);
      ctx.save();
      ctx.strokeStyle = "rgba(15, 23, 42, 0.26)";
      ctx.lineWidth = 1;
      ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(hx, pad.t);
      ctx.lineTo(hx, h - pad.b);
      ctx.stroke();
      ctx.restore();
    }

    // 共享底部 X 轴坐标刻度
    const bottomY = h - pad.b;
    ctx.fillStyle = "#6e6e73";
    ctx.font = `500 11px ${font}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (let i = 0; i <= 6; i++) {
      const bp = (maxPos * i) / 6;
      const px = pad.l + (plotW * i) / 6;
      const lbl = maxPos >= 1_000_000 ? `${(bp / 1e6).toFixed(2)} Mb` : `${Math.round(bp / 1000)} kb`;
      ctx.fillText(lbl, px, bottomY + 8);
    }

    state.mmHoverState = { padL: pad.l, plotW, maxPos, ser };
  }

  function handleMmCanvasHover(ev) {
    const hs = state.mmHoverState;
    const canvas = $("mm-canvas");
    const tip = $("mm-tooltip");
    if (!hs || !canvas || !tip) return;
    const rect = canvas.getBoundingClientRect();
    const mx = ev.clientX - rect.left;
    const my = ev.clientY - rect.top;
    if (mx < hs.padL || mx > hs.padL + hs.plotW) {
      tip.classList.add("hidden");
      drawMultiMethodCanvas(-1);
      return;
    }
    const targetBp = ((mx - hs.padL) / hs.plotW) * hs.maxPos;
    const posArr = hs.ser.pos;
    let bestIdx = 0;
    let bestDist = Infinity;
    for (let i = 0; i < posArr.length; i++) {
      const d = Math.abs(posArr[i] - targetBp);
      if (d < bestDist) {
        bestDist = d;
        bestIdx = i;
      }
    }

    drawMultiMethodCanvas(bestIdx);
    const vVote = hs.ser.votes[bestIdx];
    const voteBadge = vVote === 3 ? `<span class="badge ok">3/3 共识</span>` : (vVote === 2 ? `<span class="badge moderate">2/3 共识</span>` : `<span class="badge modifier">${vVote}/3</span>`);
    tip.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:4px;">
        <strong>${escapeHtml(state.mmSelectedChrom)} : ${posArr[bestIdx].toLocaleString()} bp</strong>
        ${voteBadge}
      </div>
      <div><span style="color:#007AFF;font-weight:700;">●</span> SNP-index：<strong>${hs.ser.snp_index[bestIdx]}</strong> (p95: ${hs.ser.p95[bestIdx]})</div>
      <div><span style="color:#0F6D7A;font-weight:700;">●</span> G'-value：<strong>${hs.ser.g_prime[bestIdx]}</strong> (FDR: ${hs.ser.g_fdr[bestIdx]})</div>
      <div><span style="color:#D97706;font-weight:700;">●</span> ED⁴：<strong>${hs.ser.ed4[bestIdx]}</strong></div>
    `;
    tip.classList.remove("hidden");
    const left = mx + 18 + 230 > rect.width ? mx - 235 : mx + 18;
    const top = Math.max(12, Math.min(rect.height - 125, my - 30));
    tip.style.left = `${left}px`;
    tip.style.top = `${top}px`;
  }

  /* ==================== 引物与分子标记设计模块 ==================== */
  function renderPrimerTabSetup(res) {
    const vars = res.candidate_variants || [];
    const sel = $("primer-var-select");
    const jobCfg = res.job?.config || {};
    $("primer-fasta-input").value = jobCfg.ref_path || "";
    $("primer-result-area").classList.add("hidden");
    $("btn-primer-export-fasta").classList.add("hidden");
    $("btn-primer-export-csv").classList.add("hidden");
    state.lastPrimerResult = null;

    if (!vars.length) {
      sel.innerHTML = `<option value="">（当前任务无候选变异，可手动填写坐标）</option>`;
      return;
    }

    sel.innerHTML = vars
      .slice(0, 120)
      .map((v, idx) => {
        const chrom = v.CHROM || "";
        const pos = v.POSI || v.POS || "";
        const ref = v.REF || "";
        const alt = v.ALT || "";
        const imp = v.IMPACT || "—";
        const gene = v.GENE || "intergenic";
        const eff = v.EFFECT || "";
        return `<option value="${idx}">[${imp}] ${escapeHtml(gene)} · ${escapeHtml(chrom)}:${escapeHtml(pos)} (${escapeHtml(ref)}→${escapeHtml(alt)}) ${escapeHtml(eff)}</option>`;
      })
      .join("");

    populatePrimerInputsFromVariant(vars[0]);
  }

  function populatePrimerInputsFromVariant(v) {
    $("primer-chrom").value = v.CHROM || "";
    $("primer-pos").value = v.POSI || v.POS || "";
    $("primer-ref").value = v.REF || "";
    $("primer-alt").value = v.ALT || "";
    $("primer-chrom").dataset.gene = v.GENE || "";
    $("primer-chrom").dataset.effect = v.EFFECT || "";
  }

  async function openPrimerDesignerForVariant(v) {
    populatePrimerInputsFromVariant(v);
    switchSubtab("primers");
    if ($("primer-fasta-input").value.trim()) {
      await runPrimerDesign();
    } else {
      toast("请先指定参考基因组 FASTA 文件，再点击“提取序列并设计引物”", "info");
    }
  }

  async function runPrimerDesign() {
    const chrom = $("primer-chrom").value.trim();
    const pos = parseInt($("primer-pos").value || "0", 10);
    const ref = $("primer-ref").value.trim().toUpperCase();
    const alt = $("primer-alt").value.trim().toUpperCase();
    const fastaPath = $("primer-fasta-input").value.trim();

    if (!chrom || !pos || !ref || !alt) {
      toast("请填写完整的染色体、位置、REF 与 ALT 碱基", "error");
      return;
    }

    const btn = $("btn-run-primer-design");
    btn.disabled = true;
    btn.textContent = "正在热力学计算…";
    try {
      const data = await apiFetch("/api/primers/design", {
        method: "POST",
        body: JSON.stringify({
          job_id: state.activeJobId,
          fasta_path: fastaPath || null,
          chrom,
          pos,
          ref,
          alt,
          flank_bp: parseInt($("primer-flank").value || "250", 10),
          min_prod: parseInt($("primer-min-prod").value || "150", 10),
          max_prod: parseInt($("primer-max-prod").value || "450", 10),
          opt_tm: 60.0,
          gene: $("primer-chrom").dataset.gene || null,
          effect: $("primer-chrom").dataset.effect || null,
        }),
      });
      state.lastPrimerResult = data;
      renderPrimerResults(data);
      toast("侧翼序列提取与引物/标记设计完成！", "ok");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "提取序列并设计引物";
    }
  }

  function renderPrimerResults(data) {
    $("primer-result-area").classList.remove("hidden");
    $("btn-primer-export-fasta").classList.remove("hidden");
    $("btn-primer-export-csv").classList.remove("hidden");

    const v = data.variant;
    const ctx = data.context;
    const pairs = data.sanger_primers || [];
    const kasp = data.kasp_primers;
    const caps = data.caps_enzymes || [];

    $("primer-ctx-title").textContent = `侧翼参考序列 · ${v.locus_tag}`;
    $("primer-ctx-meta").textContent =
      `来源：${ctx.fasta_name} · 区间 ${v.chrom}:${ctx.region_start.toLocaleString()}–${ctx.region_end.toLocaleString()} · 区域 GC% = ${ctx.gc_context}%`;

    const refBadge = $("primer-ref-check-badge");
    if (ctx.ref_matches_fasta) {
      refBadge.className = "badge ok";
      refBadge.textContent = `✓ 参考碱基校验一致 (${ctx.extracted_ref})`;
    } else {
      refBadge.className = "badge high";
      refBadge.textContent = `⚠ FASTA 碱基(${ctx.extracted_ref}) 与 VCF REF(${v.ref}) 不符`;
    }

    // 在侧翼序列上高亮 Top 1 正/反向引物结合区与突变位点 [REF/ALT]
    const up = ctx.upstream || "";
    const dn = ctx.downstream || "";
    const topPair = pairs[0] || null;
    let upHtml = escapeHtml(up);
    let dnHtml = escapeHtml(dn);
    if (topPair) {
      const fS = topPair.forward.rel_start;
      const fE = topPair.forward.rel_end;
      if (fS >= 0 && fE <= up.length) {
        upHtml = `${escapeHtml(up.slice(0, fS))}<span class="seq-primer-fwd" title="Top 1 正向引物 (${topPair.forward.tm}°C)">${escapeHtml(up.slice(fS, fE))}</span>${escapeHtml(up.slice(fE))}`;
      }
      const varLen = v.ref.length;
      const rS = topPair.reverse.rel_start - up.length - varLen;
      const rE = topPair.reverse.rel_end - up.length - varLen;
      if (rS >= 0 && rE <= dn.length) {
        dnHtml = `${escapeHtml(dn.slice(0, rS))}<span class="seq-primer-rev" title="Top 1 反向引物结合区 (${topPair.reverse.tm}°C)">${escapeHtml(dn.slice(rS, rE))}</span>${escapeHtml(dn.slice(rE))}`;
      }
    }
    $("primer-seq-viewer").innerHTML = `${upHtml}<span class="seq-var-badge">[${escapeHtml(v.ref)}/${escapeHtml(v.alt)}]</span>${dnHtml}`;

    // 1. Sanger Top 3 引物对
    const sangerEl = $("primer-sanger-list");
    if (!pairs.length) {
      sangerEl.innerHTML = `<div class="muted">当前产物长度/GC 条件下未找到合适 Sanger 引物对，可适当放宽侧翼或产物上下限重试。</div>`;
    } else {
      sangerEl.innerHTML = pairs
        .map(
          (p, i) => `
          <div class="primer-pair-card">
            <div class="primer-pair-head">
              <div>
                <strong>优选方案 #${i + 1}</strong>
                <span class="badge teal" style="margin-left:6px;">产物 ${p.product_size} bp</span>
                <span class="badge" style="margin-left:4px;">ΔTm ${p.tm_diff}°C</span>
                <span class="badge" style="margin-left:4px;">突变距左端 ${p.var_offset_in_product} bp</span>
              </div>
              <span class="muted" style="font-size:12px;">热力学综合惩罚分：${p.pair_penalty}（越低越优）</span>
            </div>
            <table class="primer-seq-table">
              <thead>
                <tr><th>方向</th><th>引物序列 (5' → 3')</th><th>长度</th><th>Tm (NN)</th><th>GC%</th><th>基因组坐标</th></tr>
              </thead>
              <tbody>
                <tr>
                  <td><strong>Forward (F)</strong></td>
                  <td><code>${escapeHtml(p.forward.seq)}</code></td>
                  <td>${p.forward.length} bp</td>
                  <td>${p.forward.tm} °C</td>
                  <td>${p.forward.gc}%</td>
                  <td>${p.forward.genomic_start.toLocaleString()}–${p.forward.genomic_end.toLocaleString()}</td>
                </tr>
                <tr>
                  <td><strong>Reverse (R)</strong></td>
                  <td><code>${escapeHtml(p.reverse.seq)}</code></td>
                  <td>${p.reverse.length} bp</td>
                  <td>${p.reverse.tm} °C</td>
                  <td>${p.reverse.gc}%</td>
                  <td>${p.reverse.genomic_start.toLocaleString()}–${p.reverse.genomic_end.toLocaleString()}</td>
                </tr>
              </tbody>
            </table>
          </div>`
        )
        .join("");
    }

    // 2. KASP 套装
    const kaspEl = $("primer-kasp-box");
    if (!kasp) {
      kaspEl.innerHTML = `<div class="muted">该变异为长片段 INDEL 或邻近序列不足，暂无法生成标准 KASP 引物。</div>`;
    } else {
      const a1 = kasp.allele1_ref;
      const a2 = kasp.allele2_alt;
      const cr = kasp.common_reverse;
      const tail1 = a1.full_seq_with_tail.slice(0, a1.full_seq_with_tail.length - a1.core_seq.length);
      const tail2 = a2.full_seq_with_tail.slice(0, a2.full_seq_with_tail.length - a2.core_seq.length);
      kaspEl.innerHTML = `
        <div class="table-scroll">
          <table class="primer-seq-table">
            <thead>
              <tr><th>引物名称</th><th>合成序列 (5'→3'，彩字为荧光接头)</th><th>核心 Tm</th></tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>Allele1-FAM (${escapeHtml(a1.allele)})</strong></td>
                <td style="white-space:normal;word-break:break-all;font-family:var(--mono);font-size:12px;"><span class="kasp-tail-fam">${escapeHtml(tail1)}</span>${escapeHtml(a1.core_seq)}</td>
                <td>${a1.tm} °C</td>
              </tr>
              <tr>
                <td><strong>Allele2-HEX (${escapeHtml(a2.allele)})</strong></td>
                <td style="white-space:normal;word-break:break-all;font-family:var(--mono);font-size:12px;"><span class="kasp-tail-hex">${escapeHtml(tail2)}</span>${escapeHtml(a2.core_seq)}</td>
                <td>${a2.tm} °C</td>
              </tr>
              <tr>
                <td><strong>Common-Rev</strong></td>
                <td style="white-space:normal;word-break:break-all;font-family:var(--mono);font-size:12px;">${escapeHtml(cr.seq)}</td>
                <td>${cr.tm} °C</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="muted" style="margin-top:8px;font-size:12px;">预期扩增产物：REF ${kasp.product_size_ref} bp / ALT ${kasp.product_size_alt} bp · ${escapeHtml(kasp.note)}</div>
      `;
    }

    // 3. CAPS 限制性内切酶扫描
    const capsBadge = $("primer-caps-badge");
    const capsEl = $("primer-caps-box");
    capsBadge.textContent = caps.length ? `命中 ${caps.length} 种酶` : "无天然酶切变化";
    capsBadge.className = caps.length ? "badge ok" : "badge modifier";
    if (!caps.length) {
      capsEl.innerHTML = `<div class="muted">突变位点处未检测到常见 32 种限制性内切酶的天然切点增益或缺失，建议直接采用左侧 KASP 或 Sanger 引物进行实验验证。</div>`;
    } else {
      capsEl.innerHTML = caps
        .map((c) => {
          const fragTxt = c.digested_fragments_bp
            ? `搭配 Sanger #1 (${c.sanger_product_bp} bp) 预期酶切条带：<strong>${c.digested_fragments_bp.join(" bp + ")} bp</strong>`
            : "";
          return `
            <div class="caps-item ${c.change_type === "GAIN" ? "gain" : ""}">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:3px;">
                <strong>${escapeHtml(c.enzyme)}</strong>
                <code>${escapeHtml(c.recognition_site)}</code>
              </div>
              <div style="font-size:12px;color:var(--text-secondary);">${escapeHtml(c.change_label)}</div>
              ${fragTxt ? `<div style="font-size:12px;margin-top:3px;">${fragTxt}</div>` : ""}
            </div>`;
        })
        .join("");
    }
  }

  function exportPrimerOrderCsv() {
    const d = state.lastPrimerResult;
    if (!d) return;
    const tag = d.variant.locus_tag;
    const rows = [["Primer_Name", "Type", "Sequence_5_to_3", "Length_bp", "Tm_C", "GC_pct", "Product_bp", "Notes"]];
    (d.sanger_primers || []).forEach((p, idx) => {
      rows.push([`${tag}_Sanger${idx + 1}_F`, "Sanger_Forward", p.forward.seq, p.forward.length, p.forward.tm, p.forward.gc, p.product_size, `offset=${p.var_offset_in_product}bp`]);
      rows.push([`${tag}_Sanger${idx + 1}_R`, "Sanger_Reverse", p.reverse.seq, p.reverse.length, p.reverse.tm, p.reverse.gc, p.product_size, `dTm=${p.tm_diff}C`]);
    });
    if (d.kasp_primers) {
      const k = d.kasp_primers;
      rows.push([`${tag}_KASP_A1_FAM`, "KASP_Allele1_REF", k.allele1_ref.full_seq_with_tail, k.allele1_ref.full_seq_with_tail.length, k.allele1_ref.tm, k.allele1_ref.gc, k.product_size_ref, `FAM_tail+REF(${k.allele1_ref.allele})`]);
      rows.push([`${tag}_KASP_A2_HEX`, "KASP_Allele2_ALT", k.allele2_alt.full_seq_with_tail, k.allele2_alt.full_seq_with_tail.length, k.allele2_alt.tm, k.allele2_alt.gc, k.product_size_alt, `HEX_tail+ALT(${k.allele2_alt.allele})`]);
      rows.push([`${tag}_KASP_Common_R`, "KASP_Common_Reverse", k.common_reverse.seq, k.common_reverse.length, k.common_reverse.tm, k.common_reverse.gc, k.product_size_ref, "Common_Reverse"]);
    }
    const esc = (x) => `"${String(x ?? "").replace(/"/g, '""')}"`;
    const csvText = "\uFEFF" + rows.map((r) => r.map(esc).join(",")).join("\n");
    const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${tag}_primers_order.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  /* ==================== 灯箱 ==================== */
  function openLightbox(url, title) {
    $("lightbox-img").src = url;
    $("lightbox-title").textContent = title || "";
    $("lightbox-download").href = url;
    $("lightbox").classList.remove("hidden");
  }

  function closeLightbox() {
    $("lightbox").classList.add("hidden");
    $("lightbox-img").src = "";
  }

  /* ==================== Raw / Clean Data (FASTQ -> VCF) 上游模块 ==================== */
  function getUpstreamDataType() {
    return state.setupMode === "clean" ? "clean" : "raw";
  }

  function setSetupMode(mode) {
    const m =
      mode === "clean"
        ? "clean"
        : mode === "raw" || mode === "fastq"
          ? "raw"
          : mode === "compare"
            ? "compare"
            : "vcf";
    const prevMode = state.setupMode;
    state.setupMode = m;
    const isFastq = m === "raw" || m === "clean";

    document.querySelectorAll(".setup-mode-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.setupMode === m);
    });
    $("setup-mode-vcf").classList.toggle("hidden", m !== "vcf");
    if ($("setup-mode-compare")) $("setup-mode-compare").classList.toggle("hidden", m !== "compare");
    $("setup-mode-fastq").classList.toggle("hidden", !isFastq);
    $("vcf-demo-links").classList.toggle("hidden", m !== "vcf");
    if ($("cmp-demo-links")) $("cmp-demo-links").classList.toggle("hidden", m !== "compare");
    $("raw-demo-links").classList.toggle("hidden", !isFastq || !state.upstreamDemo?.available);

    const hint = $("setup-mode-hint");
    if (hint) {
      if (m === "compare") {
        hint.textContent = "任意品种/突变体/编辑株系 vs 野生型（或参考基因组），快速检出全部差异突变位点并汇总存在突变的受累基因。";
      } else if (m === "clean") {
        hint.textContent = "已拿到测序公司去接头后的 Clean Data？先核验质量再跳过 fastp 直连比对，节省约 35% 耗时。";
      } else if (m === "raw") {
        hint.textContent = "刚拿到测序原始 Raw Data？先在 Windows 原生体检，再一键生成 fastp → 比对 → bcftools 全流程。";
      } else {
        hint.textContent = "已有 .vcf / .vcf.gz？直接在本机秒级运行多算法交叉验证与引物设计。";
      }
    }

    if (m === "compare") {
      syncCompareInputModeUI();
      updateCompareReadiness();
    } else if (isFastq) {
      // 切换 Raw <-> Clean 时自动同步 fastp 默认状态（Raw 默认开，Clean 默认关）
      if (prevMode !== m) {
        $("up-run-fastp").checked = m === "raw";
      }
      syncUpstreamDataTypeUI();
      updateUpstreamReadiness();
    }
  }

  function syncUpstreamDataTypeUI() {
    const dtype = getUpstreamDataType();
    const isClean = dtype === "clean";
    const useFastp = $("up-run-fastp").checked;

    $("up-clean-banner").classList.toggle("hidden", !isClean);

    // 同步 5 步流程图 Step 01 状态（Clean 且跳过 fastp 时显示虚线跳过态）
    const step1 = $("up-flow-step1");
    if (step1) {
      const skipped = !useFastp;
      step1.classList.toggle("skipped", skipped);
      $("up-flow-step1-num").textContent = skipped ? "跳过" : "01";
      if (skipped) {
        $("up-flow-step1-title").textContent = "跳过 fastp 清洗";
        $("up-flow-step1-sub").textContent = "Clean Data 核验直连 · 提速 35%";
      } else if (isClean) {
        $("up-flow-step1-title").textContent = "fastp 复检清洗";
        $("up-flow-step1-sub").textContent = "二次复核接头与低质量末端";
      } else {
        $("up-flow-step1-title").textContent = "fastp 质控去接头";
        $("up-flow-step1-sub").textContent = "自动去接头 · Q20 滑窗裁切";
      }
    }

    // 卡片 1 标题与说明
    $("up-card1-title").textContent = isClean
      ? "1. 输入参考基因组与双端 Clean Data (FASTQ)"
      : "1. 输入参考基因组与双端 Raw Data (FASTQ)";
    $("up-card1-desc").innerHTML = isClean
      ? "纯 Windows 体检将自动核验 Clean Data 是否确实已去净接头且 Q30 ≥ 85%；核验达标即可跳过 <code>fastp</code> 极速比对。"
      : "支持直接对本机双端 <code>.fq.gz / .fastq.gz</code> 进行纯 Python 极速体检（抽检前 2,000 对 reads 的 Q20/Q30、GC%、接头残留及配对一致性）。";

    // 样本区块标题与占位符
    syncUpstreamModeUI();
    const phSuffix = isClean ? "Clean Data (.clean.fq.gz / .fq.gz)" : "Raw Data (.raw.fq.gz / .fq.gz)";
    $("up-s1-r1").placeholder = `选择样本 1 的 R1 ${phSuffix}`;
    $("up-s1-r2").placeholder = `选择样本 1 的 R2 ${phSuffix}`;
    $("up-s2-r1").placeholder = `选择样本 2 的 R1 ${phSuffix}`;
    $("up-s2-r2").placeholder = `选择样本 2 的 R2 ${phSuffix}`;

    // fastp 开关文案
    $("up-fastp-label").textContent = isClean
      ? "可选：对 Clean Data 开启 fastp 二次复检清洗（默认关闭以直连提速）"
      : "启用 fastp 自动去接头与低质量裁切（Raw Data 推荐开启）";
    $("up-fastp-desc").innerHTML = isClean
      ? "若上方体检提示 Clean Data 仍有接头残留或 Q30 &lt; 85%，可打开此开关进行保险复洗；否则保持关闭直连比对即可。"
      : "参数：<code>-q 20 -l 50 --cut_front --cut_tail --detect_adapter_for_pe</code>，若输入已是 Clean Data 可切换上方 Clean 模式跳过";

    // 示例按钮与底部生成按钮
    if ($("btn-up-demo")) {
      $("btn-up-demo").textContent = isClean
        ? "e.g., 载入官方 Clean Data 直连示例 (PE100)"
        : "e.g., 载入官方双端 Raw Data 示例 (PE100)";
    }
    $("up-job-name").placeholder = isClean
      ? "Clean Data 任务名称（可选，如 rice_ems_cleandata）"
      : "Raw Data 任务名称（可选，如 rice_ems_rawdata）";
    $("btn-up-generate").textContent = isClean
      ? "生成 Clean Data 直连脚本包 (.sh + yml)"
      : "生成 Raw Data 上游脚本包 (.sh + yml)";
  }

  function bindUpstreamEvents() {
    $("btn-up-recheck-env").addEventListener("click", () => loadUpstreamEnv(true));
    $("btn-up-auto-setup").addEventListener("click", startWslAutoSetup);
    $("btn-up-setup-cancel").addEventListener("click", cancelWslAutoSetup);
    $("btn-up-demo").addEventListener("click", loadUpstreamDemo);

    document.querySelectorAll('input[name="up-mode"]').forEach((r) => {
      r.addEventListener("change", syncUpstreamModeUI);
    });
    document.querySelectorAll('input[name="up-target"]').forEach((r) => {
      r.addEventListener("change", syncUpstreamTargetUI);
    });

    // 原生文件弹窗
    const bindPicker = (btnId, inputId, kind) => {
      $(btnId).addEventListener("click", async () => {
        const p = await pickNativeFile(kind, $(inputId).value);
        if (p) {
          $(inputId).value = p;
          updateUpstreamReadiness();
        }
      });
    };
    bindPicker("btn-up-pick-ref", "up-ref-path", "fasta");
    bindPicker("btn-up-pick-gff", "up-gff-path", "gff");
    bindPicker("btn-up-pick-s1r1", "up-s1-r1", "fastq");
    bindPicker("btn-up-pick-s1r2", "up-s1-r2", "fastq");
    bindPicker("btn-up-pick-s2r1", "up-s2-r1", "fastq");
    bindPicker("btn-up-pick-s2r2", "up-s2-r2", "fastq");

    ["up-ref-path", "up-s1-r1", "up-s1-r2", "up-s2-r1", "up-s2-r2"].forEach((id) => {
      const el = $(id);
      if (el) el.addEventListener("input", updateUpstreamReadiness);
      if (el) el.addEventListener("change", updateUpstreamReadiness);
    });
    $("up-run-fastp").addEventListener("change", () => {
      syncUpstreamDataTypeUI();
      updateUpstreamReadiness();
    });

    $("btn-up-inspect-s1").addEventListener("click", () => runFastqInspect(1));
    $("btn-up-inspect-s2").addEventListener("click", () => runFastqInspect(2));
    $("btn-up-generate").addEventListener("click", generateUpstreamScripts);
    $("btn-up-run-wsl").addEventListener("click", runUpstreamWslJob);

    $("btn-up-copy-script").addEventListener("click", copyActiveUpstreamScript);
    $("btn-up-open-dir").addEventListener("click", () => {
      if (state.lastUpstreamBundle?.script_dir) {
        openExplorer(state.lastUpstreamBundle.script_dir);
      }
    });
    $("btn-up-goto-vcf").addEventListener("click", () => {
      const mode = getUpstreamMode();
      const refVal = $("up-ref-path").value.trim();
      const gffVal = $("up-gff-path").value.trim();
      if (mode === "compare") {
        setSetupMode("compare");
        if (refVal) $("cmp-input-ref").value = refVal;
        if (gffVal) $("cmp-input-gff").value = gffVal;
        updateCompareReadiness();
        toast("已切换到材料对比分析页；上游完成后直接选择 vcf/mutmap_input.vcf.gz 即可！", "ok");
        return;
      }
      setSelectedMode(mode);
      setSetupMode("vcf");
      if (refVal) $("input-ref").value = refVal;
      if (gffVal) {
        $("input-gff").value = gffVal;
        $("annotation-details").open = true;
      }
      syncAnnotationHint();
      updateReadinessChecklist();
      toast("已切换到 VCF 分析页；上游完成后直接浏览选择 vcf/mutmap_input.vcf.gz 即可！", "ok");
    });

    document.querySelectorAll(".up-script-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        state.activeUpstreamScriptTab = tab.dataset.upScript || "run";
        renderUpstreamScriptPreview();
      });
    });

    syncUpstreamModeUI();
    syncUpstreamTargetUI();
    syncUpstreamDataTypeUI();
    updateUpstreamReadiness();
  }

  function getUpstreamMode() {
    const c = document.querySelector('input[name="up-mode"]:checked');
    return c ? c.value : "mutmap";
  }

  function getUpstreamTarget() {
    const c = document.querySelector('input[name="up-target"]:checked');
    return c ? c.value : "linux_server";
  }

  function syncUpstreamModeUI() {
    const mode = getUpstreamMode();
    const tag = getUpstreamDataType() === "clean" ? "Clean Data" : "Raw Data";
    document.querySelectorAll(".mode-card[data-up-mode]").forEach((card) => {
      card.classList.toggle("selected", card.dataset.upMode === mode);
    });
    if (mode === "compare") {
      $("up-s1-title").textContent = `野生型对照 (Wild-Type) 双端 ${tag}`;
      $("up-s2-title").textContent = `待测材料 / 品种 / 突变体 双端 ${tag}`;
    } else if (mode === "mutmap_plus") {
      $("up-s1-title").textContent = `野生型混池 (WT Bulk) 双端 ${tag}`;
      $("up-s2-title").textContent = `突变体混池 (Mutant Bulk) 双端 ${tag}`;
    } else {
      $("up-s1-title").textContent = `野生型亲本 (Cultivar) 双端 ${tag}`;
      $("up-s2-title").textContent = `突变体混池 (Mutant Bulk) 双端 ${tag}`;
    }
  }

  function syncUpstreamTargetUI() {
    const target = getUpstreamTarget();
    document.querySelectorAll(".mode-card[data-up-target]").forEach((card) => {
      card.classList.toggle("selected", card.dataset.upTarget === target);
    });
    $("up-remote-box").classList.toggle("hidden", target !== "linux_server");
    $("up-wsl-downstream-box").classList.toggle("hidden", target !== "wsl");
  }

  function updateUpstreamReadiness() {
    const setItem = (id, cls, icon, text) => {
      const el = $(id);
      if (!el) return;
      el.className = cls;
      el.innerHTML = `<span>${icon}</span> ${escapeHtml(text)}`;
    };

    const hasRef = Boolean($("up-ref-path").value.trim());
    const hasS1 = Boolean($("up-s1-r1").value.trim() && $("up-s1-r2").value.trim());
    const hasS2 = Boolean($("up-s2-r1").value.trim() && $("up-s2-r2").value.trim());
    const useFastp = $("up-run-fastp").checked;
    const isClean = getUpstreamDataType() === "clean";

    setItem("up-chk-ref", hasRef ? "ok" : "pending", hasRef ? "✓" : "○", hasRef ? "参考基因组 FASTA 已指定" : "指定参考基因组 FASTA");
    setItem("up-chk-s1", hasS1 ? "ok" : "pending", hasS1 ? "✓" : "○", hasS1 ? "样本 1 双端 FASTQ 已就绪" : "样本 1 双端 R1 / R2");
    setItem("up-chk-s2", hasS2 ? "ok" : "pending", hasS2 ? "✓" : "○", hasS2 ? "样本 2 双端 FASTQ 已就绪" : "样本 2 双端 R1 / R2");
    let qcLabel = "已开启 fastp Raw 质控去接头";
    if (isClean && !useFastp) qcLabel = "Clean Data 模式：跳过 fastp 直连比对";
    else if (isClean && useFastp) qcLabel = "Clean Data 模式：已开启 fastp 复检";
    else if (!isClean && !useFastp) qcLabel = "Raw 模式：已手动关闭 fastp";
    setItem("up-chk-qc", "ok", "✓", qcLabel);
  }

  async function loadUpstreamEnv(showToast = false) {
    const condaEnv = ($("up-conda-env")?.value || "mutmap").trim() || "mutmap";
    try {
      const env = await apiFetch(`/api/upstream/env?conda_env=${encodeURIComponent(condaEnv)}`);
      state.upstreamEnv = env;
      renderUpstreamEnvBanner(env);
      syncExpressSendButton();
      if (showToast) {
        toast(env.can_run_wsl ? "检测到完整的本地 WSL2 上游工具链！" : "环境检测已刷新：可使用脚本生成模式", env.can_run_wsl ? "ok" : "info");
      }
    } catch (err) {
      if (showToast) toast(`检测上游环境失败：${err.message}`, "error");
    }
  }

  function renderUpstreamEnvBanner(env) {
    const dot = $("up-env-dot");
    const title = $("up-env-title");
    const note = $("up-env-note");
    const strip = $("up-tools-strip");
    const runWslBtn = $("btn-up-run-wsl");
    const autoBtn = $("btn-up-auto-setup");

    if (env.can_run_wsl) {
      dot.className = "up-env-dot ok";
      title.textContent = `本机 FASTQ 分析引擎 (${env.default_distro}) 已就绪 · 可直接一键从 FASTQ 跑到定位图`;
      runWslBtn.disabled = false;
      runWslBtn.title = "在本机全自动执行 FASTQ→VCF 并无缝生成定位图与候选基因";
      autoBtn.classList.add("hidden");
      const wslRadio = document.querySelector('input[name="up-target"][value="wsl"]');
      if (wslRadio && !state.lastUpstreamBundle) {
        wslRadio.checked = true;
        syncUpstreamTargetUI();
      }
      note.textContent = "本机全套比对与变异检出工具（fastp / minibwa / samtools / bcftools）均已就绪，选好文件点击底部按钮即可一步直出结果。";
    } else if (env.wsl_ready) {
      dot.className = "up-env-dot warn";
      title.textContent = `已检测到本机 WSL2 (${env.default_distro})，点右侧按钮即可全自动补齐生信工具`;
      runWslBtn.disabled = true;
      runWslBtn.title = "点击上方「一键自动配置本机环境」即可自动补齐工具";
      autoBtn.classList.remove("hidden");
      autoBtn.textContent = "✨ 一键自动补齐本机生信工具（免敲命令）";
      note.textContent = "无需打开命令行！点一下右侧蓝色按钮，系统将自动安装轻量 Conda 与 fastp / minibwa / samtools / bcftools 并点亮全部绿灯。";
    } else {
      dot.className = "up-env-dot warn";
      title.textContent = "首次在本机运行 FASTQ 需要自动配置环境（只需点 1 下，自动保护 C 盘）";
      runWslBtn.disabled = true;
      runWslBtn.title = "点击上方「一键自动配置本机环境」即可自动安装";
      autoBtn.classList.remove("hidden");
      autoBtn.textContent = "✨ 一键自动配置本机环境（免敲命令）";
      note.textContent = "无需任何编程或命令行！点一下右侧按钮即可自动配置本机 WSL2 与全套生信引擎（自动安装到充裕非 C 盘）；或直接点底部按钮生成服务器脚本包。";
    }

    const toolList = ["fastp", "minibwa", "bwa-mem2", "bwa", "samtools", "bcftools", "tabix"];
    const tools = env.tools || {};
    strip.innerHTML = toolList
      .map((t) => {
        const ok = Boolean(tools[t]);
        return `<span class="up-tool-chip ${ok ? "ok" : "miss"}">${ok ? "✓" : "○"} ${escapeHtml(t)}</span>`;
      })
      .join("");
    pollWslAutoSetupOnce();
  }

  async function startWslAutoSetup() {
    const condaEnv = ($("up-conda-env")?.value || "mutmap").trim() || "mutmap";
    const btn = $("btn-up-auto-setup");
    btn.disabled = true;
    try {
      const st = await apiFetch(`/api/upstream/setup/start?conda_env=${encodeURIComponent(condaEnv)}`, { method: "POST" });
      renderWslAutoSetupPanel(st);
      toast("已启动全自动环境配置，请放松等待进度完成…", "ok");
      scheduleWslAutoSetupPoll();
    } catch (err) {
      toast(`启动自动配置失败：${err.message}`, "error");
      btn.disabled = false;
    }
  }

  async function cancelWslAutoSetup() {
    try {
      const st = await apiFetch("/api/upstream/setup/cancel", { method: "POST" });
      renderWslAutoSetupPanel(st);
      toast("已安全中止自动配置（已下载缓存已保留）", "info");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  async function pollWslAutoSetupOnce() {
    try {
      const st = await apiFetch("/api/upstream/setup/status");
      if (st && st.state && st.state !== "idle") {
        renderWslAutoSetupPanel(st);
        if (st.state === "running") {
          scheduleWslAutoSetupPoll();
        }
      }
    } catch {}
  }

  function scheduleWslAutoSetupPoll() {
    clearTimeout(state.upstreamSetupTimer);
    state.upstreamSetupTimer = setTimeout(async () => {
      try {
        const st = await apiFetch("/api/upstream/setup/status");
        renderWslAutoSetupPanel(st);
        if (st.state === "running") {
          scheduleWslAutoSetupPoll();
        } else if (st.state === "done") {
          toast("🎉 本机 FASTQ 分析环境已全自动配置完毕，所有工具已亮绿灯！", "ok");
          await loadUpstreamEnv(false);
        } else if (st.state === "reboot_required") {
          toast("基础功能已开启！只需重启一次电脑，登录后将自动装完并打开工作台", "ok");
        } else if (st.state === "error") {
          toast(st.message || "自动配置遇到问题，请查看日志或点击重试", "error");
        }
      } catch (err) {
        console.error(err);
      }
    }, 1500);
  }

  function renderWslAutoSetupPanel(st) {
    const panel = $("up-auto-setup-panel");
    const btn = $("btn-up-auto-setup");
    const cancelBtn = $("btn-up-setup-cancel");
    if (!st || st.state === "idle") {
      panel.classList.add("hidden");
      return;
    }
    panel.classList.remove("hidden");
    panel.classList.toggle("is-reboot", st.state === "reboot_required");
    panel.classList.toggle("is-done", st.state === "done");
    panel.classList.toggle("is-error", st.state === "error");

    $("up-setup-stage-title").textContent =
      st.state === "done"
        ? "🎉 本机 FASTQ 分析环境已全部就绪"
        : st.state === "reboot_required"
          ? "🔄 已开启系统功能 · 重启一次电脑后将自动装完"
          : st.state === "error"
            ? "⚠ 自动配置暂停，可随时点击按钮断点续装"
            : `正在全自动配置：${st.stage_label || "处理中"}…`;
    $("up-setup-target-dir").textContent = st.target_dir ? `安装位置：${st.target_dir}` : "";
    $("up-setup-pct").textContent = `${st.progress ?? 0}%`;
    $("up-setup-bar-fill").style.width = `${st.progress ?? 0}%`;

    const stages = st.stages || [];
    const sMap = st.stage_states || {};
    const icon = { done: "✓", running: "●", failed: "✕", pending: "○" };
    $("up-setup-stages").innerHTML = stages
      .map((s) => {
        const cls = sMap[s.id] || "pending";
        return `<span class="up-setup-step ${cls}"><span>${icon[cls] || "○"}</span> ${escapeHtml(s.label)}</span>`;
      })
      .join("");

    $("up-setup-msg").textContent = st.message || "";
    const logEl = $("up-setup-logs");
    logEl.textContent = (st.logs || []).join("\n");
    logEl.scrollTop = logEl.scrollHeight;

    const isRunning = st.state === "running";
    cancelBtn.classList.toggle("hidden", !isRunning);
    if (btn) {
      btn.disabled = isRunning;
      if (st.state === "error" || st.state === "cancelled") {
        btn.textContent = "↻ 继续一键自动配置（断点续传）";
      } else if (isRunning) {
        btn.textContent = "正在自动配置中…";
      }
    }
  }

  async function checkUpstreamDemoAvailable() {
    try {
      const res = await apiFetch("/api/upstream/demo");
      state.upstreamDemo = res;
      if (state.setupMode === "raw" || state.setupMode === "clean") {
        $("raw-demo-links").classList.toggle("hidden", !res.available);
      }
    } catch {
      state.upstreamDemo = { available: false };
    }
  }

  function loadUpstreamDemo() {
    const isClean = getUpstreamDataType() === "clean";
    const demo = isClean ? (state.upstreamDemo?.clean_demo || state.upstreamDemo?.demo) : state.upstreamDemo?.demo;
    if (!demo || !state.upstreamDemo?.available) {
      toast("轻量安装包未内置 4 MB 示例 FASTQ，请选择您自己的测序 FASTQ 文件", "info");
      return;
    }
    const modeRadio = document.querySelector(`input[name="up-mode"][value="${demo.mode || "mutmap"}"]`);
    if (modeRadio) modeRadio.checked = true;
    syncUpstreamModeUI();
    $("up-ref-path").value = demo.ref_path || "";
    $("up-gff-path").value = demo.gff_path || "";
    $("up-s1-r1").value = demo.sample1_r1 || "";
    $("up-s1-r2").value = demo.sample1_r2 || "";
    $("up-s2-r1").value = demo.sample2_r1 || "";
    $("up-s2-r2").value = demo.sample2_r2 || "";
    $("up-job-name").value = demo.name || (isClean ? "官方 Clean Data 直连示例" : "官方 Raw Data 示例");
    $("up-n-bulk").value = demo.n_bulk || 20;
    $("up-s1-inspect").classList.add("hidden");
    $("up-s2-inspect").classList.add("hidden");
    updateUpstreamReadiness();
    toast(
      isClean
        ? "已载入官方 Clean Data 直连示例，点击「纯 Windows 体检 R1/R2」核验后即可生成跳过 fastp 的直连脚本！"
        : "已载入官方双端 Raw Data 示例，点击「纯 Windows 体检 R1/R2」或直接生成上游脚本包！",
      "ok"
    );
  }

  async function runFastqInspect(sampleIdx) {
    const r1 = $(sampleIdx === 1 ? "up-s1-r1" : "up-s2-r1").value.trim();
    const r2 = $(sampleIdx === 1 ? "up-s1-r2" : "up-s2-r2").value.trim();
    const box = $(sampleIdx === 1 ? "up-s1-inspect" : "up-s2-inspect");
    const dtype = getUpstreamDataType();
    if (!r1 || !r2) {
      toast(`请先为样本 ${sampleIdx} 同时选择 R1 和 R2 文件`, "error");
      return;
    }
    box.classList.remove("hidden");
    box.innerHTML = `<div class="inspect-meta"><span class="meta-pill">正在纯本地抽检前 2,000 对双端 reads（${dtype === "clean" ? "Clean Data 核验" : "Raw Data 质检"}）…</span></div>`;
    try {
      const data = await apiFetch("/api/upstream/inspect-fastq", {
        method: "POST",
        body: JSON.stringify({ r1_path: r1, r2_path: r2, data_type: dtype }),
      });
      const avgGc = ((data.r1.gc_pct + data.r2.gc_pct) / 2).toFixed(1);
      const minQ30 = Math.min(data.r1.q30_pct, data.r2.q30_pct).toFixed(1);
      const maxAd = Math.max(data.r1.adapter_hit_pct, data.r2.adapter_hit_pct).toFixed(2);
      const metaHtml = [
        `<span class="meta-pill">${dtype === "clean" ? "Clean Data" : "Raw Data"}</span>`,
        `<span class="meta-pill">总大小 ${formatBytes(data.total_size_bytes)}</span>`,
        `<span class="meta-pill">读长 ${data.r1.mean_read_len} / ${data.r2.mean_read_len} bp</span>`,
        `<span class="meta-pill">Q30 ${minQ30}%</span>`,
        `<span class="meta-pill">GC ${avgGc}%</span>`,
        `<span class="meta-pill">接头检出 ${maxAd}%</span>`,
      ].join("");
      const checksHtml = (data.checks || [])
        .map(
          (c) => `
          <div class="check-item ${escapeHtml(c.level)}">
            <div>
              <strong>${escapeHtml(c.title)}</strong>
              <div>${escapeHtml(c.detail)}</div>
            </div>
          </div>`
        )
        .join("");
      const fastpActionHtml =
        dtype === "clean" && data.recommend_trim && !$("up-run-fastp").checked
          ? `<div style="margin-top:8px;"><button type="button" class="btn btn-tinted btn-sm up-enable-fastp-quick">检测到临界质量/接头 · 一键开启 fastp 复检清洗</button></div>`
          : "";
      box.innerHTML = `<div class="inspect-meta">${metaHtml}</div><div class="inspect-checks">${checksHtml}</div>${fastpActionHtml}`;
      const quickBtn = box.querySelector(".up-enable-fastp-quick");
      if (quickBtn) {
        quickBtn.addEventListener("click", () => {
          $("up-run-fastp").checked = true;
          syncUpstreamDataTypeUI();
          updateUpstreamReadiness();
          toast("已开启 fastp 复检清洗，确保彻底去除残留接头与低质量末端", "ok");
        });
      }
      toast(
        dtype === "clean" && data.clean_ready
          ? `样本 ${sampleIdx} Clean Data 核验达标，可直接跳过 fastp 极速比对！`
          : `样本 ${sampleIdx} 双端 FASTQ 体检完成`,
        data.paired_ok ? "ok" : "error"
      );
    } catch (err) {
      box.innerHTML = `<div class="check-item error"><div><strong>FASTQ 体检失败</strong><div>${escapeHtml(err.message)}</div></div></div>`;
      toast(err.message, "error");
    }
  }

  function collectUpstreamPayload() {
    const ref_path = $("up-ref-path").value.trim();
    const sample1_r1 = $("up-s1-r1").value.trim();
    const sample1_r2 = $("up-s1-r2").value.trim();
    const sample2_r1 = $("up-s2-r1").value.trim();
    const sample2_r2 = $("up-s2-r2").value.trim();
    if (!ref_path || !sample1_r1 || !sample1_r2 || !sample2_r1 || !sample2_r2) {
      throw new Error("请完整填写参考基因组 FASTA 及样本 1、样本 2 的双端 R1/R2 FASTQ 路径。");
    }
    return {
      name: $("up-job-name").value.trim(),
      data_type: getUpstreamDataType(),
      mode: getUpstreamMode(),
      ref_path,
      gff_path: $("up-gff-path").value.trim() || null,
      sample1_r1,
      sample1_r2,
      sample2_r1,
      sample2_r2,
      run_fastp: $("up-run-fastp").checked,
      aligner: $("up-aligner").value,
      threads: parseInt($("up-threads").value, 10) >= 0 ? parseInt($("up-threads").value, 10) : 0,
      sort_mem: $("up-sort-mem").value.trim() || "512M",
      min_mq: parseInt($("up-min-mq").value, 10) || 40,
      min_bq: parseInt($("up-min-bq").value, 10) || 18,
      adjust_mq: 50,
      skip_indels: $("up-skip-indels").checked,
      target_env: getUpstreamTarget(),
      remote_prefix: $("up-remote-prefix").value.trim(),
      remote_out_dir: $("up-remote-out").value.trim() || "./mutmap_upstream_out",
      conda_env: $("up-conda-env").value.trim() || "mutmap",
      n_bulk: parseInt($("up-n-bulk").value, 10) || 20,
      n_wt_bulk: parseInt($("up-n-wt-bulk").value, 10) || 20,
      multi_method: true,
    };
  }

  async function generateUpstreamScripts() {
    let payload;
    try {
      payload = collectUpstreamPayload();
    } catch (err) {
      toast(err.message, "error");
      return;
    }
    const btn = $("btn-up-generate");
    btn.disabled = true;
    btn.textContent = "正在生成脚本包…";
    try {
      const bundle = await apiFetch("/api/upstream/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      state.lastUpstreamBundle = bundle;
      state.activeUpstreamScriptTab = "run";

      $("up-output-card").classList.remove("hidden");
      $("up-out-title").textContent =
        bundle.data_type === "clean" && !bundle.run_fastp
          ? "Clean Data 直连比对脚本包已生成（跳过 fastp，纯 LF 换行符）"
          : bundle.data_type === "clean"
            ? "Clean Data 脚本包已生成（含 fastp 复检清洗，纯 LF 换行符）"
            : "Raw Data 上游标准化脚本包已生成（纯 LF 换行符，可直接 Linux / WSL2 运行）";
      $("up-out-dir-label").textContent = `已保存至：${bundle.script_dir}`;
      $("link-up-run-sh").href = bundle.run_script_url;
      $("link-up-setup-sh").href = bundle.setup_script_url;
      $("link-up-env-yml").href = bundle.env_yml_url;
      const runCmd = payload.target_env === "wsl" ? bundle.wsl_run_command : bundle.linux_run_command;
      $("up-run-cmd-pill").innerHTML = `推荐执行命令：<code>${escapeHtml(runCmd)}</code>`;
      renderUpstreamScriptPreview();
      $("up-output-card").scrollIntoView({ behavior: "smooth", block: "nearest" });
      toast(
        bundle.data_type === "clean" && !bundle.run_fastp
          ? "已生成 Clean Data 直连比对脚本包（自动跳过 fastp 提速）！"
          : "已生成标准化上游脚本包（run_upstream_bsa.sh + setup_bioenv.sh + environment_upstream.yml）",
        "ok"
      );
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
      syncUpstreamDataTypeUI();
    }
  }

  function renderUpstreamScriptPreview() {
    const b = state.lastUpstreamBundle;
    if (!b) return;
    const active = state.activeUpstreamScriptTab || "run";
    document.querySelectorAll(".up-script-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.upScript === active);
    });
    $("up-script-preview").textContent = active === "setup" ? b.setup_content : b.script_content;
  }

  async function copyActiveUpstreamScript() {
    const text = $("up-script-preview").textContent || "";
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      toast("已复制当前脚本文本到剪贴板", "ok");
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      toast("已复制当前脚本文本到剪贴板", "ok");
    }
  }

  async function runUpstreamWslJob() {
    let payload;
    try {
      payload = collectUpstreamPayload();
      payload.target_env = "wsl";
    } catch (err) {
      toast(err.message, "error");
      return;
    }
    const btn = $("btn-up-run-wsl");
    btn.disabled = true;
    btn.textContent = "正在启动 WSL2 端到端任务…";
    try {
      const res = await apiFetch("/api/upstream/run-wsl", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast("WSL2 上游 + 下游端到端任务已启动！", "ok");
      await refreshJobList();
      if (res.job?.id) {
        selectJob(res.job.id, true);
      }
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = !state.upstreamEnv?.can_run_wsl;
      btn.textContent = "本机 WSL2 一键端到端运行";
    }
  }

  /* ==================== 染色体 SNP 系数统计表与位点明细模块 ==================== */
  function bindChromStatsEvents() {
    document.querySelectorAll("#cs-sig-group .filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.csSig = btn.dataset.csSig || "ALL";
        state.csPage = 1;
        document.querySelectorAll("#cs-sig-group .filter-pill").forEach((b) => {
          b.classList.toggle("active", b === btn);
        });
        loadChromSitesPage();
      });
    });

    $("cs-min-index").addEventListener("input", () => {
      clearTimeout(state.csSearchTimer);
      state.csSearchTimer = setTimeout(() => {
        state.csMinIndex = $("cs-min-index").value.trim();
        state.csPage = 1;
        loadChromSitesPage();
      }, 220);
    });

    $("cs-sort-select").addEventListener("change", () => {
      const [sb, sd] = ($("cs-sort-select").value || "pos:asc").split(":");
      state.csSortBy = sb || "pos";
      state.csSortDir = sd || "asc";
      state.csPage = 1;
      loadChromSitesPage();
    });

    $("cs-search-input").addEventListener("input", () => {
      clearTimeout(state.csSearchTimer);
      state.csSearchTimer = setTimeout(() => {
        state.csSearch = $("cs-search-input").value.trim();
        state.csPage = 1;
        loadChromSitesPage();
      }, 220);
    });

    $("btn-cs-prev").addEventListener("click", () => {
      if (state.csPage > 1) {
        state.csPage -= 1;
        loadChromSitesPage();
      }
    });
    $("btn-cs-next").addEventListener("click", () => {
      if (state.csPage < state.csTotalPages) {
        state.csPage += 1;
        loadChromSitesPage();
      }
    });

    $("btn-cs-export-filtered").addEventListener("click", () => {
      if (!state.activeJobId) return;
      const params = new URLSearchParams({
        chrom: state.csChrom || "ALL",
        sig: state.csSig || "ALL",
        search: state.csSearch || "",
      });
      if (state.csMinIndex !== "") params.set("min_index", state.csMinIndex);
      const url = `/api/jobs/${encodeURIComponent(state.activeJobId)}/chrom-sites/export?${params.toString()}`;
      const a = document.createElement("a");
      a.href = url;
      a.download = "";
      a.click();
    });
  }

  function renderChromStatsTab(res) {
    const cs = res.chrom_stats;
    const emptyEl = $("cs-empty-msg");
    const contentEl = $("cs-content");
    if (!cs || !cs.enabled || !(cs.chroms || []).length) {
      emptyEl.classList.remove("hidden");
      contentEl.classList.add("hidden");
      return;
    }

    emptyEl.classList.add("hidden");
    contentEl.classList.remove("hidden");

    const chroms = cs.chroms || [];
    const total = cs.total || {};
    const metric = cs.metric_name || "SNP-index";
    const binDefs = cs.bin_defs || [];

    $("cs-summary-title").textContent = `按染色体 ${metric} 统计汇总表`;
    $("cs-sites-title").textContent = `分染色体 ${metric} 全部位点明细表`;

    $("cs-kpi-chroms").textContent = String(chroms.length);
    $("cs-kpi-sites").textContent = (total.n_sites ?? 0).toLocaleString();
    $("cs-kpi-p95").textContent = `${(total.n_p95 ?? 0).toLocaleString()} (${total.pct_p95 ?? 0}%)`;
    $("cs-kpi-p99").textContent = `${(total.n_p99 ?? 0).toLocaleString()} (${total.pct_p99 ?? 0}%)`;

    if (cs.summary_csv_url) $("btn-cs-export-summary-csv").href = cs.summary_csv_url;
    if (cs.summary_tsv_url) $("btn-cs-export-summary-tsv").href = cs.summary_tsv_url;
    if (cs.sites_csv_url) $("btn-cs-export-all-sites").href = cs.sites_csv_url;

    // 渲染按染色体汇总表
    const thead = $("cs-summary-table").querySelector("thead");
    const tbody = $("cs-summary-table").querySelector("tbody");
    thead.innerHTML = `
      <tr>
        <th>染色体</th>
        <th>有效位点 (SNP/INDEL)</th>
        <th>平均深度</th>
        <th>${escapeHtml(metric)} 均值 / 中位</th>
        <th>最大值</th>
        <th>≥ p95 (占比)</th>
        <th>≥ p99 (占比)</th>
        ${binDefs.map((b) => `<th>${escapeHtml(b.label)}</th>`).join("")}
        <th>峰值滑窗位置 (峰值)</th>
        <th>候选区 / HIGH+MOD</th>
      </tr>`;

    const buildRowHtml = (r, isTotal) => {
      const peakStr =
        r.peak_win_pos != null && r.peak_win_index != null
          ? `${Number(r.peak_win_pos).toLocaleString()} (${r.peak_win_index})`
          : "—";
      const cls = isTotal ? "cs-total-row" : (state.csChrom === r.chrom ? "cs-row-selected" : "");
      const dataAttr = isTotal ? 'data-chrom="ALL"' : `data-chrom="${escapeHtml(r.chrom)}"`;
      const p99Badge = r.n_p99 > 0 ? `<span class="badge high">${r.n_p99} (${r.pct_p99}%)</span>` : `0 (0%)`;
      const p95Text = r.n_p95 > 0 ? `<strong>${r.n_p95}</strong> (${r.pct_p95}%)` : `0 (0%)`;
      const hmText = r.n_high_mod > 0 ? `<span class="badge moderate">${r.n_high_mod}</span>` : "0";
      return `
        <tr class="${cls}" ${dataAttr} title="${isTotal ? "点击显示全基因组全部位点" : `点击筛选 ${escapeHtml(r.chrom)} 的全部位点`}">
          <td><strong>${escapeHtml(r.chrom)}</strong></td>
          <td class="tabular"><strong>${r.n_sites.toLocaleString()}</strong> <span class="muted">(${r.n_snps}/${r.n_indels})</span></td>
          <td class="tabular">${r.mean_depth}×</td>
          <td class="tabular">${r.mean_index} / ${r.median_index}</td>
          <td class="tabular"><strong>${r.max_index}</strong></td>
          <td class="tabular">${p95Text}</td>
          <td class="tabular">${p99Badge}</td>
          ${binDefs.map((b) => `<td class="tabular">${(r.bins?.[b.key] ?? 0).toLocaleString()}</td>`).join("")}
          <td class="tabular">${peakStr}</td>
          <td class="tabular">${r.n_candidate_regions} / ${hmText}</td>
        </tr>`;
    };

    tbody.innerHTML = chroms.map((r) => buildRowHtml(r, false)).join("") + buildRowHtml(total, true);
    tbody.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", () => {
        selectChromStatsFilter(tr.dataset.chrom || "ALL");
      });
    });

    // 渲染染色体快速切换胶囊条
    const pillsWrap = $("cs-chrom-pills");
    const allPill = `<button type="button" class="mm-chr-pill active" data-cs-chrom="ALL">全部染色体 (${(total.n_sites ?? 0).toLocaleString()})</button>`;
    const chrPills = chroms
      .map(
        (c) =>
          `<button type="button" class="mm-chr-pill" data-cs-chrom="${escapeHtml(c.chrom)}">${escapeHtml(c.chrom)} (${c.n_sites.toLocaleString()})</button>`
      )
      .join("");
    pillsWrap.innerHTML = allPill + chrPills;
    pillsWrap.querySelectorAll(".mm-chr-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        selectChromStatsFilter(pill.dataset.csChrom || "ALL");
      });
    });

    // 重置筛选条件并拉取第 1 页明细
    state.csChrom = "ALL";
    state.csSig = "ALL";
    state.csPage = 1;
    state.csSortBy = "pos";
    state.csSortDir = "asc";
    state.csMinIndex = "";
    state.csSearch = "";
    $("cs-min-index").value = "";
    $("cs-search-input").value = "";
    $("cs-sort-select").value = "pos:asc";
    document.querySelectorAll("#cs-sig-group .filter-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.csSig === "ALL");
    });
    loadChromSitesPage();
  }

  function selectChromStatsFilter(chromName) {
    state.csChrom = chromName || "ALL";
    state.csPage = 1;
    document.querySelectorAll("#cs-chrom-pills .mm-chr-pill").forEach((p) => {
      p.classList.toggle("active", p.dataset.csChrom === state.csChrom);
    });
    document.querySelectorAll("#cs-summary-table tbody tr").forEach((tr) => {
      if (tr.classList.contains("cs-total-row")) return;
      tr.classList.toggle("cs-row-selected", tr.dataset.chrom === state.csChrom);
    });
    loadChromSitesPage();
  }

  async function loadChromSitesPage() {
    if (!state.activeJobId) return;
    const params = new URLSearchParams({
      chrom: state.csChrom || "ALL",
      sig: state.csSig || "ALL",
      search: state.csSearch || "",
      sort_by: state.csSortBy || "pos",
      sort_dir: state.csSortDir || "asc",
      page: String(state.csPage || 1),
      page_size: "100",
    });
    if (state.csMinIndex !== "") params.set("min_index", state.csMinIndex);

    try {
      const data = await apiFetch(`/api/jobs/${encodeURIComponent(state.activeJobId)}/chrom-sites?${params.toString()}`);
      state.csTotalPages = data.total_pages || 1;
      state.csPage = data.page || 1;
      renderChromSitesTable(data);
    } catch (err) {
      toast(`加载位点明细失败：${err.message}`, "error");
    }
  }

  function renderChromSitesTable(data) {
    const metric = data.metric_name || "SNP-index";
    const items = data.items || [];
    const chromLabel = state.csChrom === "ALL" ? "全基因组" : state.csChrom;
    $("cs-sites-count-bar").textContent =
      `当前范围：${chromLabel} · 共匹配 ${(data.total || 0).toLocaleString()} 个位点（本页展示 ${items.length} 条）`;
    $("cs-page-info").textContent = `第 ${data.page} / ${data.total_pages} 页 · 共 ${(data.total || 0).toLocaleString()} 条`;
    $("btn-cs-prev").disabled = data.page <= 1;
    $("btn-cs-next").disabled = data.page >= data.total_pages;

    const thead = $("cs-sites-table").querySelector("thead");
    const tbody = $("cs-sites-table").querySelector("tbody");
    thead.innerHTML = `
      <tr>
        <th>染色体</th>
        <th>物理位置</th>
        <th>REF → ALT</th>
        <th>类型</th>
        <th>深度</th>
        <th>${escapeHtml(metric)}</th>
        <th>p95 / p99 阈值</th>
        <th>显著性</th>
        <th>影响级别</th>
        <th>基因 / 效应 / HGVS</th>
        <th>操作</th>
      </tr>`;

    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="11" class="empty-hint">当前筛选条件下无匹配位点，请放宽条件。</td></tr>`;
      return;
    }

    tbody.innerHTML = items
      .map((s, idx) => {
        const pct = Math.max(0, Math.min(100, Math.abs(s.snp_index) * 100));
        const fillCls = s.sig === "p99" ? "high" : s.sig === "p95" ? "mid" : "";
        const sigBadge =
          s.sig === "p99"
            ? `<span class="badge high">p99</span>`
            : s.sig === "p95"
              ? `<span class="badge moderate">p95</span>`
              : `<span class="muted">—</span>`;
        const impUp = (s.impact || "").toUpperCase();
        const impBadge =
          impUp === "HIGH"
            ? `<span class="badge high">HIGH</span>`
            : impUp === "MODERATE"
              ? `<span class="badge moderate">MODERATE</span>`
              : impUp === "LOW"
                ? `<span class="badge low">LOW</span>`
                : impUp
                  ? `<span class="badge modifier">${escapeHtml(impUp)}</span>`
                  : `<span class="muted">—</span>`;
        const refAlt =
          s.ref && s.alt ? `${renderColoredBases(s.ref)} → ${renderColoredBases(s.alt)}` : `<span class="muted">—</span>`;
        const annParts = [s.gene, s.effect, s.hgvs_p].filter(Boolean);
        const annHtml = annParts.length ? escapeHtml(annParts.join(" · ")) : `<span class="muted">—</span>`;
        const canPrimer = Boolean(s.ref && s.alt);
        const actionBtn = canPrimer
          ? `<button type="button" class="btn-table-action cs-primer-btn" data-cs-idx="${idx}">设计引物</button>`
          : `<span class="muted">—</span>`;

        return `
          <tr>
            <td><strong>${escapeHtml(s.chrom)}</strong></td>
            <td class="tabular">${Number(s.pos).toLocaleString()}</td>
            <td>${refAlt}</td>
            <td>${escapeHtml((s.variant || "").toUpperCase())}</td>
            <td class="tabular">${s.depth}×</td>
            <td>
              <span class="cs-idx-cell">
                <span class="cs-idx-bar"><span class="cs-idx-fill ${fillCls}" style="width:${pct.toFixed(1)}%"></span></span>
                <strong>${Number(s.snp_index).toFixed(4)}</strong>
              </span>
            </td>
            <td class="tabular muted">${Number(s.p95).toFixed(4)} / ${Number(s.p99).toFixed(4)}</td>
            <td>${sigBadge}</td>
            <td>${impBadge}</td>
            <td style="max-width:260px;white-space:normal;">${annHtml}</td>
            <td>${actionBtn}</td>
          </tr>`;
      })
      .join("");

    tbody.querySelectorAll(".cs-primer-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const s = items[parseInt(btn.dataset.csIdx, 10)];
        if (!s) return;
        openPrimerDesignerForVariant({
          CHROM: s.chrom,
          POSI: s.pos,
          REF: s.ref,
          ALT: s.alt,
          GENE: s.gene,
          EFFECT: s.effect,
        });
      });
    });
  }

  /* ==================== 常用作物参考基因组库（Genome Hub）模块 ==================== */
  function bindGenomeHubEvents() {
    $("btn-toggle-genomes").addEventListener("click", () => openGenomeModal("auto"));
    $("btn-home-open-genomes").addEventListener("click", () => openGenomeModal("auto"));
    $("btn-close-genomes").addEventListener("click", closeGenomeModal);
    $("genome-backdrop").addEventListener("click", closeGenomeModal);

    $("btn-genome-refresh").addEventListener("click", () => refreshGenomeHub(true));
    $("btn-genome-open-dir").addEventListener("click", () => {
      if (state.genomeHub?.storage_dir) {
        openExplorer(state.genomeHub.storage_dir);
      }
    });
    $("btn-genome-change-dir").addEventListener("click", async () => {
      const picked = await pickNativeFile("folder", state.genomeHub?.storage_dir || "");
      if (!picked) return;
      try {
        const res = await apiFetch("/api/genomes/storage", {
          method: "POST",
          body: JSON.stringify({ storage_dir: picked }),
        });
        state.genomeHub = res;
        renderGenomeHubUI();
        toast(`已切换参考基因组保存目录至：${res.storage_dir}`, "ok");
      } catch (err) {
        toast(err.message, "error");
      }
    });

    const searchInput = $("genome-search-input");
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        state.genomeSearch = (e.target.value || "").trim().toLowerCase();
        renderGenomeModalCards();
      });
    }
  }

  function resolveActiveGenomeTarget() {
    if (state.genomeTargetContext && state.genomeTargetContext !== "auto") {
      return state.genomeTargetContext;
    }
    if ($("view-results").classList.contains("active") && $("subtab-primers").classList.contains("active")) {
      return "primer";
    }
    if ($("view-setup").classList.contains("active")) {
      if (state.setupMode === "compare") return "compare";
      return state.setupMode === "vcf" ? "vcf" : "upstream";
    }
    return "both";
  }

  function openGenomeModal(targetCtx = "auto") {
    state.genomeTargetContext = targetCtx || "auto";
    state.genomeSearch = "";
    if ($("genome-search-input")) $("genome-search-input").value = "";
    const resolved = resolveActiveGenomeTarget();
    const targetNames = {
      vcf: "MutMap VCF 分析页（基因注释 FASTA + GFF3）",
      compare: "材料对比突变分析页（参考基因组 FASTA + GFF3）",
      upstream: "Raw / Clean Data 上游页（FASTA + GFF3）",
      primer: "引物与标记设计页（参考基因组 FASTA）",
      both: "工作台全部页面（同步填入 MutMap、材料对比与上游页）",
    };
    $("genome-target-hint").textContent = `点击「一键选用」将填入：${targetNames[resolved] || targetNames.both}`;
    $("genome-backdrop").classList.remove("hidden");
    $("genome-modal").classList.remove("hidden");
    refreshGenomeHub(false);
  }

  function closeGenomeModal() {
    $("genome-backdrop").classList.add("hidden");
    $("genome-modal").classList.add("hidden");
  }

  async function refreshGenomeHub(showToast = false) {
    try {
      const data = await apiFetch("/api/genomes");
      state.genomeHub = data;
      renderGenomeHubUI();

      // 若有正在后台下载或解压的任务，自动每 1.2 秒刷新进度
      const hasActive = (data.genomes || []).some((g) => g.status === "downloading" || g.status === "extracting");
      clearTimeout(state.genomePollTimer);
      if (hasActive) {
        state.genomePollTimer = setTimeout(() => refreshGenomeHub(false), 1200);
      }
      if (showToast) {
        toast(`扫描完成：本机已就绪 ${data.ready_count} / ${data.total_count} 套常用作物参考基因组`, "ok");
      }
    } catch (err) {
      if (showToast) toast(`刷新参考基因组库失败：${err.message}`, "error");
    }
  }

  function renderGenomeHubUI() {
    const hub = state.genomeHub;
    if (!hub) return;

    $("genome-ready-pill").textContent = String(hub.ready_count ?? 0);
    if ($("home-stat-genomes")) {
      $("home-stat-genomes").textContent = `${hub.ready_count ?? 0} / ${hub.total_count ?? 0}`;
    }
    $("genome-storage-path").textContent = hub.storage_dir || "—";

    renderGenomeCategoryPills();
    renderGenomeQuickStrips();
    renderGenomeModalCards();
    renderGenomePortals();
  }

  function renderGenomeCategoryPills() {
    const container = $("genome-filter-pills");
    if (!container) return;
    const hub = state.genomeHub || {};
    const genomes = hub.genomes || [];
    const categories = hub.categories && hub.categories.length
      ? hub.categories
      : [
          { id: "ALL", label: "全部作物" },
          { id: "ready", label: "本机已就绪" },
        ];

    const countFor = (cid) => {
      if (cid === "ALL") return genomes.length;
      if (cid === "ready") return genomes.filter((g) => g.is_ready).length;
      return genomes.filter((g) => g.crop === cid || g.subspecies === cid).length;
    };

    const validIds = new Set(categories.map((c) => c.id));
    if (!validIds.has(state.genomeFilter)) {
      state.genomeFilter = "ALL";
    }

    container.innerHTML = categories
      .map((cat) => {
        const cnt = countFor(cat.id);
        const active = state.genomeFilter === cat.id ? " active" : "";
        return `<button type="button" class="filter-pill${active}" data-gfilter="${escapeHtml(cat.id)}">${escapeHtml(cat.label)} (${cnt})</button>`;
      })
      .join("");

    container.querySelectorAll(".filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.genomeFilter = btn.dataset.gfilter || "ALL";
        container.querySelectorAll(".filter-pill").forEach((b) => {
          b.classList.toggle("active", b === btn);
        });
        renderGenomeModalCards();
      });
    });
  }

  function renderGenomeQuickStrips() {
    const genomes = state.genomeHub?.genomes || [];
    // 优先展示已就绪作物参考库，其次补充高频代表作物
    const readyList = genomes.filter((g) => g.is_ready);
    const featured = readyList.length ? readyList.slice(0, 5) : genomes.slice(0, 4);

    document.querySelectorAll(".genome-quick-strip").forEach((strip) => {
      const target = strip.dataset.genomeTarget || "vcf";
      const chips = featured
        .map((g) => {
          const icon = g.is_ready ? "✓" : "↓";
          const cls = g.is_ready ? "ready" : "";
          const tip = g.is_ready
            ? `本机已就绪 (${g.chrom_style})，点击一键填入`
            : `尚未下载 (${g.size_hint})，点击前往下载`;
          return `<button type="button" class="genome-quick-chip ${cls}" data-gid="${escapeHtml(g.id)}" title="${escapeHtml(tip)}">${icon} ${escapeHtml(g.short_name)}</button>`;
        })
        .join("");
      strip.innerHTML = `
        <span class="genome-quick-label">参考基因组快选：</span>
        ${chips}
        <button type="button" class="genome-quick-chip more" data-open-hub="1">+ 全部 ${genomes.length} 套常用作物 / 下载管理</button>
      `;

      strip.querySelectorAll("[data-gid]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const g = genomes.find((x) => x.id === btn.dataset.gid);
          if (!g) return;
          if (g.is_ready) {
            applyGenomeToTarget(g, target);
          } else {
            openGenomeModal(target);
          }
        });
      });
      const moreBtn = strip.querySelector("[data-open-hub]");
      if (moreBtn) {
        moreBtn.addEventListener("click", () => openGenomeModal(target));
      }
    });
  }

  function applyGenomeToTarget(g, targetOverride = null) {
    if (!g || !g.is_ready || !g.fasta_path) {
      toast("该参考基因组尚未下载，请先点击「一键下载并解压」", "info");
      return;
    }
    const target = targetOverride || resolveActiveGenomeTarget();
    if (target === "vcf" || target === "both") {
      $("input-ref").value = g.fasta_path;
      if (g.gff_path) $("input-gff").value = g.gff_path;
      $("annotation-details").open = true;
      syncAnnotationHint();
      updateReadinessChecklist();
    }
    if (target === "compare" || target === "both") {
      if ($("cmp-input-ref")) $("cmp-input-ref").value = g.fasta_path;
      if (g.gff_path && $("cmp-input-gff")) $("cmp-input-gff").value = g.gff_path;
      updateCompareReadiness();
    }
    if (target === "upstream" || target === "both") {
      $("up-ref-path").value = g.fasta_path;
      if (g.gff_path) $("up-gff-path").value = g.gff_path;
      updateUpstreamReadiness();
    }
    if (target === "primer") {
      $("primer-fasta-input").value = g.fasta_path;
    }

    closeGenomeModal();
    toast(`已一键填入 ${g.short_name}（染色体命名：${g.chrom_style}）`, "ok");
  }

  function renderGenomeModalCards() {
    const grid = $("genome-cards-grid");
    const genomes = state.genomeHub?.genomes || [];
    const f = state.genomeFilter || "ALL";
    const kw = (state.genomeSearch || "").trim().toLowerCase();
    const list = genomes.filter((g) => {
      if (f === "ready" && !g.is_ready) return false;
      if (f !== "ALL" && f !== "ready" && g.crop !== f && g.subspecies !== f) return false;
      if (kw) {
        const hay = [
          g.name,
          g.short_name,
          g.crop_label,
          g.species,
          g.subspecies_label,
          g.recommended_tag,
          g.chrom_style,
          g.gene_id_style,
          g.source,
          g.summary,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        if (!hay.includes(kw)) return false;
      }
      return true;
    });

    if (!list.length) {
      const emptyMsg = kw
        ? `未找到匹配「${escapeHtml(kw)}」的参考基因组，可清空搜索词或前往底部官方数据库门户。`
        : "当前分类下暂无已就绪参考基因组，可切换至「全部作物」一键下载。";
      grid.innerHTML = `<div class="empty-hint" style="grid-column:1/-1;">${emptyMsg}</div>`;
      return;
    }

    grid.innerHTML = list
      .map((g) => {
        const isBusy = g.status === "downloading" || g.status === "extracting";
        const isErr = g.status === "error";
        const statusBadge = g.is_ready
          ? `<span class="badge ok">✓ 本机已就绪</span>`
          : isBusy
            ? `<span class="badge teal">${g.status === "extracting" ? "解压中" : "下载中"} ${g.progress}%</span>`
            : isErr
              ? `<span class="badge high">下载中断</span>`
              : `<span class="badge modifier">未下载</span>`;

        const progressHtml = isBusy
          ? `
            <div class="genome-dl-progress">
              <div class="genome-dl-bar"><div class="genome-dl-fill" style="width:${Math.max(4, g.progress)}%"></div></div>
              <span class="muted" style="font-size:11.5px;">${escapeHtml(g.message || "正在处理…")}</span>
            </div>`
          : isErr
            ? `<div style="font-size:11.5px;color:var(--red-text);">${escapeHtml(g.error || g.message || "下载失败")}</div>`
            : g.is_ready
              ? `<div class="muted" style="font-size:11.5px;font-family:var(--mono);word-break:break-all;">FASTA ${formatBytes(g.fasta_size_bytes)} · GFF3 ${formatBytes(g.gff_size_bytes)}</div>`
              : "";

        const actionLeft = g.is_ready
          ? `<div style="display:flex;gap:6px;flex-wrap:wrap;">
               <button type="button" class="btn btn-primary btn-pill btn-sm g-use-btn" data-gid="${escapeHtml(g.id)}">一键选用填入</button>
               <button type="button" class="btn btn-secondary btn-sm g-open-btn" data-gid="${escapeHtml(g.id)}">打开位置</button>
             </div>`
          : `<button type="button" class="btn btn-tinted btn-sm g-dl-btn" data-gid="${escapeHtml(g.id)}" ${isBusy ? "disabled" : ""}>${isBusy ? "后台下载中…" : isErr ? "断点续传重试" : "一键下载并解压"}</button>`;

        const speciesLine = g.species
          ? `<div class="genome-card-species"><em>${escapeHtml(g.species)}</em> · ${escapeHtml(g.source || "")}</div>`
          : "";

        return `
          <div class="genome-card ${g.is_ready ? "ready" : ""}">
            <div class="genome-card-top">
              <div>
                <div class="genome-card-title">${escapeHtml(g.name)}</div>
                ${speciesLine}
                <div class="genome-meta-row" style="margin-top:6px;">
                  <span class="mini-tag crop-tag">${escapeHtml(g.crop_label || g.subspecies_label)}</span>
                  <span class="mini-tag">${escapeHtml(g.recommended_tag)}</span>
                  <span class="mini-tag">染色体 ${escapeHtml(g.chrom_style)}</span>
                  <span class="mini-tag">${escapeHtml(g.gene_id_style)}</span>
                  <span class="mini-tag">${escapeHtml(g.size_hint)}</span>
                </div>
              </div>
              ${statusBadge}
            </div>
            <p class="genome-card-desc">${escapeHtml(g.summary)}</p>
            ${progressHtml}
            <div class="genome-card-actions">
              ${actionLeft}
              <div class="genome-direct-links">
                <a href="${escapeHtml(g.fasta_url)}" target="_blank" rel="noopener">FASTA直链↗</a>
                <a href="${escapeHtml(g.gff_url)}" target="_blank" rel="noopener">GFF3直链↗</a>
              </div>
            </div>
          </div>`;
      })
      .join("");

    grid.querySelectorAll(".g-use-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = genomes.find((x) => x.id === btn.dataset.gid);
        if (g) applyGenomeToTarget(g);
      });
    });
    grid.querySelectorAll(".g-open-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = genomes.find((x) => x.id === btn.dataset.gid);
        if (g && g.fasta_path) {
          const dir = g.fasta_path.substring(0, Math.max(g.fasta_path.lastIndexOf("\\"), g.fasta_path.lastIndexOf("/")));
          openExplorer(dir);
        }
      });
    });
    grid.querySelectorAll(".g-dl-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const gid = btn.dataset.gid;
        try {
          await apiFetch(`/api/genomes/${encodeURIComponent(gid)}/download`, { method: "POST" });
          toast("已启动后台断点续传下载，完成后自动解压并可直接选用！", "ok");
          refreshGenomeHub(false);
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });
  }

  function renderGenomePortals() {
    const portals = state.genomeHub?.portals || [];
    $("genome-portals-list").innerHTML = portals
      .map(
        (p) => `
        <a class="genome-portal-link" href="${escapeHtml(p.url)}" target="_blank" rel="noopener">
          <strong>${escapeHtml(p.name)} ↗</strong>
          <span>${escapeHtml(p.desc)}</span>
        </a>`
      )
      .join("");
  }

  /* ==================== 任意材料 / 品种 vs 野生型比较突变与受累基因模块 ==================== */
  function getCompareInputMode() {
    const c = document.querySelector('input[name="cmp-input-mode"]:checked');
    return c ? c.value : "joint_vcf";
  }

  function setCompareInputMode(mode) {
    const target = mode === "two_vcf" || mode === "single_vcf_vs_ref" ? mode : "joint_vcf";
    const r = document.querySelector(`input[name="cmp-input-mode"][value="${target}"]`);
    if (r) r.checked = true;
    syncCompareInputModeUI();
  }

  function syncCompareInputModeUI() {
    const mode = getCompareInputMode();
    document.querySelectorAll(".mode-card[data-cmp-input]").forEach((card) => {
      card.classList.toggle("selected", card.dataset.cmpInput === mode);
    });

    if ($("cmp-wt-vcf-block")) {
      $("cmp-wt-vcf-block").classList.toggle("hidden", mode !== "two_vcf");
    }
    if ($("cmp-vcf-label")) {
      $("cmp-vcf-label").innerHTML =
        mode === "joint_vcf"
          ? '多样本 VCF 文件路径 <span class="req">*</span>'
          : '待测材料 / 品种 / 突变体 VCF 文件路径 <span class="req">*</span>';
    }
    if ($("cmp-col-wt")) $("cmp-col-wt").classList.toggle("hidden", mode !== "joint_vcf");
    if ($("cmp-col-swap")) $("cmp-col-swap").classList.toggle("hidden", mode !== "joint_vcf");
    if ($("cmp-mapper-grid")) {
      $("cmp-mapper-grid").style.gridTemplateColumns = mode === "joint_vcf" ? "" : "minmax(0, 1fr)";
    }
    if ($("cmp-mapper-title-txt")) {
      $("cmp-mapper-title-txt").textContent =
        mode === "joint_vcf" ? "样本对照列映射" : "待测材料样本列选择";
    }
    updateCompareReadiness();
  }

  function updateCompareReadiness() {
    const setItem = (id, cls, icon, text) => {
      const el = $(id);
      if (!el) return;
      el.className = cls;
      el.innerHTML = `<span>${icon}</span> ${escapeHtml(text)}`;
    };

    const mode = getCompareInputMode();
    const vcf = ($("cmp-input-vcf")?.value || "").trim();
    const wtVcf = ($("cmp-wt-vcf")?.value || "").trim();
    const ref = ($("cmp-input-ref")?.value || "").trim();
    const gff = ($("cmp-input-gff")?.value || "").trim();

    if (vcf) setItem("cmp-chk-vcf", "ok", "✓", "已指定待测材料 VCF 文件");
    else setItem("cmp-chk-vcf", "pending", "○", "选择待测材料 VCF 文件");

    if (mode === "single_vcf_vs_ref") {
      setItem("cmp-chk-wt", "ok", "✓", "以参考基因组序列作为野生型对照");
    } else if (mode === "two_vcf") {
      if (wtVcf) setItem("cmp-chk-wt", "ok", "✓", "已指定独立野生型对照 VCF");
      else setItem("cmp-chk-wt", "pending", "○", "选择野生型对照 VCF 文件");
    } else {
      const s1 = $("cmp-select-wt")?.value;
      const s2 = $("cmp-select-mat")?.value;
      if (state.cmpMainInspect && (state.cmpMainInspect.samples || []).length >= 2 && s1 !== s2) {
        setItem("cmp-chk-wt", "ok", "✓", "野生型与待测材料两列映射有效");
      } else if (state.cmpMainInspect && (state.cmpMainInspect.samples || []).length < 2) {
        setItem("cmp-chk-wt", "pending", "!", "该 VCF 仅 1 列样本，可改选单样本对比参考基因组");
      } else {
        setItem("cmp-chk-wt", "pending", "○", "体检 VCF 并映射野生型与待测材料两列");
      }
    }

    if (gff && ref) {
      setItem("cmp-chk-ann", "ok", "✓", "已挂载参考基因组与 GFF3（输出完整突变基因表）");
    } else if (gff && !ref) {
      setItem("cmp-chk-ann", "pending", "!", "已选 GFF3，请同时指定参考基因组 FASTA");
    } else {
      setItem("cmp-chk-ann", "optional", "–", "未挂载 GFF3（建议从参考库快选以汇总受累基因）");
    }
  }

  function applyComparePreset(preset) {
    document.querySelectorAll(".cmp-preset-chip").forEach((c) => {
      c.classList.toggle("active", c.dataset.cmpPreset === preset);
    });
    if (preset === "all") {
      $("cmp-zygosity").value = "all";
      $("cmp-include-indel").checked = true;
      $("cmp-ems-only").checked = false;
      $("cmp-diff-scope").value = "target_mutations";
      toast("已应用「全面差异扫描」预设：保留 SNP + INDEL（纯合与杂合）", "ok");
    } else if (preset === "hom") {
      $("cmp-zygosity").value = "hom_only";
      $("cmp-include-indel").checked = true;
      $("cmp-ems-only").checked = false;
      $("cmp-diff-scope").value = "target_mutations";
      toast("已应用「仅纯合稳定突变」预设：聚焦待测材料纯合变异位点", "ok");
    } else if (preset === "ems") {
      $("cmp-zygosity").value = "hom_only";
      $("cmp-include-indel").checked = false;
      $("cmp-ems-only").checked = true;
      $("cmp-diff-scope").value = "target_mutations";
      toast("已应用「EMS 经典诱变筛查」预设：仅保留纯合 G→A / C→T 转换", "ok");
    }
  }

  async function runCompareVcfInspect(vcfPath, role = "main", presetS1 = null, presetS2 = null) {
    if (role === "wt") {
      const box = $("cmp-wt-inspect-box");
      box.classList.remove("hidden");
      $("cmp-wt-meta-bar").innerHTML = `<span class="meta-pill">正在解析野生型对照 VCF…</span>`;
      $("cmp-wt-sample-row").classList.add("hidden");
      try {
        const info = await apiFetch("/api/vcf/inspect", {
          method: "POST",
          body: JSON.stringify({ path: vcfPath }),
        });
        state.cmpWtInspect = info;
        $("cmp-wt-meta-bar").innerHTML = `
          <span class="meta-pill">大小：<strong>${escapeHtml(formatBytes(info.file_size_bytes))}</strong></span>
          <span class="meta-pill">样本列：<strong>${info.samples.length}</strong></span>
          <span class="meta-pill">Contig：<strong>${info.n_contigs}</strong></span>
        `;
        if (info.samples && info.samples.length >= 1) {
          const sel = $("cmp-select-wt-file-sample");
          sel.innerHTML = info.samples
            .map((s) => `<option value="${s.index}">[${s.index + 1}] ${escapeHtml(s.name)}</option>`)
            .join("");
          sel.value = String(presetS1 != null ? presetS1 : 0);
          $("cmp-wt-sample-row").classList.toggle("hidden", info.samples.length <= 1);
        }
      } catch (err) {
        state.cmpWtInspect = null;
        $("cmp-wt-meta-bar").innerHTML = `<span style="color:var(--red-text);">野生型 VCF 解析失败：${escapeHtml(err.message)}</span>`;
      }
      updateCompareReadiness();
      return;
    }

    const box = $("cmp-vcf-inspect-box");
    box.classList.remove("hidden");
    $("cmp-vcf-meta-bar").innerHTML = `<span class="meta-pill">正在体检解析 VCF 表头与样本列…</span>`;
    $("cmp-vcf-checks-list").innerHTML = "";
    $("cmp-sample-mapper").classList.add("hidden");

    try {
      const info = await apiFetch("/api/vcf/inspect", {
        method: "POST",
        body: JSON.stringify({ path: vcfPath }),
      });
      state.cmpMainInspect = info;
      $("cmp-vcf-meta-bar").innerHTML = `
        <span class="meta-pill">大小：<strong>${escapeHtml(formatBytes(info.file_size_bytes))}</strong></span>
        <span class="meta-pill">样本列：<strong>${info.samples.length}</strong></span>
        <span class="meta-pill">Contig：<strong>${info.n_contigs}</strong></span>
        <span class="meta-pill">GT：<strong>${info.has_gt ? "支持" : "缺失"}</strong></span>
        <span class="meta-pill">AD/深度：<strong>${info.has_ad ? "含 AD" : "仅 GT/DP"}</strong></span>
      `;
      const checksHtml = [];
      if (info.has_gt) {
        checksHtml.push(`<div class="check-row ok"><span class="check-icon">✓</span><div><strong>基因型字段可用</strong> — 检测到 ${info.samples.length} 列样本，支持直接开展材料对比突变与受累基因分析。</div></div>`);
      } else {
        checksHtml.push(`<div class="check-row error"><span class="check-icon">✕</span><div><strong>缺少 GT 基因型字段</strong> — 请确认输入为包含样本基因型列的标准 VCF。</div></div>`);
      }
      if (info.samples.length === 1 && getCompareInputMode() === "joint_vcf") {
        checksHtml.push(`<div class="check-row warn"><span class="check-icon">!</span><div><strong>仅检测到 1 列样本</strong> — 可自动切换左侧「单样本对比参考基因组」或「两个独立 VCF 文件」模式。</div></div>`);
      }
      $("cmp-vcf-checks-list").innerHTML = checksHtml.join("");

      if (info.samples && info.samples.length >= 1) {
        const optsHtml = info.samples
          .map((s) => {
            const dpTxt = s.preview_median_depth != null ? ` (~${s.preview_median_depth}×)` : "";
            return `<option value="${s.index}">[${s.index + 1}] ${escapeHtml(s.name)}${dpTxt}</option>`;
          })
          .join("");
        $("cmp-select-wt").innerHTML = optsHtml;
        $("cmp-select-mat").innerHTML = optsHtml;
        if (info.samples.length >= 2) {
          $("cmp-select-wt").value = String(presetS1 != null ? presetS1 : info.default_sample1_index);
          $("cmp-select-mat").value = String(presetS2 != null ? presetS2 : info.default_sample2_index);
        } else {
          $("cmp-select-wt").value = "0";
          $("cmp-select-mat").value = String(presetS2 != null ? presetS2 : 0);
        }
        $("cmp-sample-mapper").classList.remove("hidden");
      }
    } catch (err) {
      state.cmpMainInspect = null;
      $("cmp-vcf-meta-bar").innerHTML = "";
      $("cmp-vcf-checks-list").innerHTML = `<div class="check-row error"><span class="check-icon">✕</span><div><strong>VCF 解析失败</strong> — ${escapeHtml(err.message)}</div></div>`;
    }
    syncCompareInputModeUI();
  }

  async function loadCompareDemo() {
    try {
      const data = await apiFetch("/api/demo");
      const demo = data.demos?.mutmap;
      if (!demo) throw new Error("未找到内置示例数据");
      switchView("setup");
      await fillCompareFormFromConfig({
        name: "材料对比示例 · 突变体 vs 野生型对照（含 GFF3 注释）",
        mode: "compare",
        compare_input_mode: "joint_vcf",
        vcf_path: demo.vcf_path,
        ref_path: demo.ref_path,
        gff_path: demo.gff_path,
        sample1_index: demo.sample1_index,
        sample2_index: demo.sample2_index,
        compare_min_depth: 5,
        compare_min_qual: 20,
        compare_min_alt_af: 0.2,
        compare_zygosity: "all",
        compare_diff_scope: "target_mutations",
        include_indel: true,
        compare_ems_only: false,
        out_format: "png",
      });
      toast("已载入材料对比示例（含参考基因组与 GFF3），点击「开始材料对比分析」即可查看受累突变基因总表", "ok");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  async function fillCompareFormFromConfig(cfg) {
    setSetupMode("compare");
    setCompareInputMode(cfg.compare_input_mode || "joint_vcf");
    $("cmp-input-vcf").value = cfg.vcf_path || "";
    $("cmp-wt-vcf").value = cfg.wt_vcf_path || "";
    $("cmp-input-ref").value = cfg.ref_path || "";
    $("cmp-input-gff").value = cfg.gff_path || "";
    $("cmp-job-name").value = cfg.name || "";
    $("cmp-min-depth").value = cfg.compare_min_depth ?? 5;
    $("cmp-min-qual").value = cfg.compare_min_qual ?? 20;
    $("cmp-min-af").value = cfg.compare_min_alt_af ?? 0.2;
    $("cmp-zygosity").value = cfg.compare_zygosity || "all";
    $("cmp-diff-scope").value = cfg.compare_diff_scope || "target_mutations";
    $("cmp-format").value = cfg.out_format || "png";
    $("cmp-include-indel").checked = cfg.include_indel !== false;
    $("cmp-ems-only").checked = Boolean(cfg.compare_ems_only);

    if (cfg.compare_input_mode === "two_vcf" && cfg.wt_vcf_path) {
      await runCompareVcfInspect(cfg.wt_vcf_path, "wt", cfg.sample1_index);
    }
    if (cfg.vcf_path) {
      await runCompareVcfInspect(cfg.vcf_path, "main", cfg.sample1_index, cfg.sample2_index);
    }
    updateCompareReadiness();
  }

  function resetCompareForm() {
    setCompareInputMode("joint_vcf");
    ["cmp-input-vcf", "cmp-wt-vcf", "cmp-input-ref", "cmp-input-gff", "cmp-job-name"].forEach((id) => {
      if ($(id)) $(id).value = "";
    });
    $("cmp-vcf-inspect-box").classList.add("hidden");
    $("cmp-wt-inspect-box").classList.add("hidden");
    state.cmpMainInspect = null;
    state.cmpWtInspect = null;
    $("cmp-min-depth").value = "5";
    $("cmp-min-qual").value = "20";
    $("cmp-min-af").value = "0.2";
    applyComparePreset("all");
    updateCompareReadiness();
  }

  async function startCompareJob() {
    const inputMode = getCompareInputMode();
    const vcfPath = $("cmp-input-vcf").value.trim();
    const wtVcfPath = $("cmp-wt-vcf").value.trim();
    if (!vcfPath) {
      toast("请先选择待测材料 VCF 文件", "error");
      return;
    }
    if (inputMode === "two_vcf" && !wtVcfPath) {
      toast("双独立 VCF 模式下请同时选择野生型对照 VCF 文件", "error");
      return;
    }

    const gffPath = $("cmp-input-gff").value.trim();
    const refPath = $("cmp-input-ref").value.trim();
    if (gffPath && !refPath) {
      toast("启用 GFF3/GTF 基因注释时，必须同时指定参考基因组 FASTA 文件", "error");
      return;
    }

    let s1Idx = 0;
    let s2Idx = 0;
    let s1Name = null;
    let s2Name = null;
    const mainSamples = state.cmpMainInspect?.samples || [];
    if (inputMode === "joint_vcf") {
      s1Idx = parseInt($("cmp-select-wt").value || "0", 10);
      s2Idx = parseInt($("cmp-select-mat").value || "1", 10);
      if (s1Idx === s2Idx) {
        toast("野生型对照与待测材料不能选择同一个样本列", "error");
        return;
      }
      s1Name = mainSamples[s1Idx]?.name || null;
      s2Name = mainSamples[s2Idx]?.name || null;
    } else if (inputMode === "two_vcf") {
      s1Idx = parseInt($("cmp-select-wt-file-sample")?.value || "0", 10);
      s2Idx = parseInt($("cmp-select-mat")?.value || "0", 10);
      s1Name = state.cmpWtInspect?.samples?.[s1Idx]?.name || null;
      s2Name = mainSamples[s2Idx]?.name || null;
    } else {
      s1Idx = 0;
      s2Idx = parseInt($("cmp-select-mat")?.value || "0", 10);
      s1Name = "参考基因组 (REF)";
      s2Name = mainSamples[s2Idx]?.name || null;
    }

    const payload = {
      name: $("cmp-job-name").value.trim(),
      mode: "compare",
      compare_input_mode: inputMode,
      vcf_path: vcfPath,
      wt_vcf_path: inputMode === "two_vcf" ? wtVcfPath : null,
      sample1_index: s1Idx,
      sample2_index: s2Idx,
      sample1_name: s1Name,
      sample2_name: s2Name,
      ref_path: refPath || null,
      gff_path: gffPath || null,
      compare_min_depth: parseInt($("cmp-min-depth").value || "5", 10),
      compare_min_qual: parseFloat($("cmp-min-qual").value || "20"),
      compare_min_alt_af: parseFloat($("cmp-min-af").value || "0.2"),
      compare_zygosity: $("cmp-zygosity").value || "all",
      compare_diff_scope: $("cmp-diff-scope").value || "target_mutations",
      include_indel: $("cmp-include-indel").checked,
      compare_ems_only: $("cmp-ems-only").checked,
      out_format: $("cmp-format").value || "png",
      dpi: 200,
      multi_method: false,
      html_report: false,
    };

    const btn = $("btn-cmp-start");
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/jobs", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast("材料对比突变分析已启动，正在实时监控进度…", "ok");
      await refreshJobList();
      selectJob(res.job.id, true);
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  }

  function bindCompareEvents() {
    if ($("btn-cmp-demo")) $("btn-cmp-demo").addEventListener("click", loadCompareDemo);
    if ($("btn-cmp-demo-pheno")) $("btn-cmp-demo-pheno").addEventListener("click", () => loadRicePhenoDemo(false));

    document.querySelectorAll('input[name="cmp-input-mode"]').forEach((r) => {
      r.addEventListener("change", syncCompareInputModeUI);
    });
    document.querySelectorAll(".cmp-preset-chip").forEach((chip) => {
      chip.addEventListener("click", () => applyComparePreset(chip.dataset.cmpPreset));
    });

    $("btn-cmp-pick-vcf").addEventListener("click", async () => {
      const p = await pickNativeFile("vcf", $("cmp-input-vcf").value);
      if (p) {
        $("cmp-input-vcf").value = p;
        await runCompareVcfInspect(p, "main");
      }
    });
    $("btn-cmp-inspect-vcf").addEventListener("click", () => {
      const p = $("cmp-input-vcf").value.trim();
      if (!p) {
        toast("请先输入或选择 VCF 文件路径", "error");
        return;
      }
      runCompareVcfInspect(p, "main");
    });

    $("btn-cmp-pick-wt-vcf").addEventListener("click", async () => {
      const p = await pickNativeFile("vcf", $("cmp-wt-vcf").value);
      if (p) {
        $("cmp-wt-vcf").value = p;
        await runCompareVcfInspect(p, "wt");
      }
    });
    $("btn-cmp-inspect-wt-vcf").addEventListener("click", () => {
      const p = $("cmp-wt-vcf").value.trim();
      if (!p) {
        toast("请先选择野生型对照 VCF 文件", "error");
        return;
      }
      runCompareVcfInspect(p, "wt");
    });

    $("btn-cmp-swap").addEventListener("click", () => {
      const s1 = $("cmp-select-wt");
      const s2 = $("cmp-select-mat");
      const tmp = s1.value;
      s1.value = s2.value;
      s2.value = tmp;
      updateCompareReadiness();
      toast("已互换野生型对照与待测材料列", "ok");
    });

    $("btn-cmp-pick-ref").addEventListener("click", async () => {
      const p = await pickNativeFile("fasta", $("cmp-input-ref").value);
      if (p) {
        $("cmp-input-ref").value = p;
        updateCompareReadiness();
      }
    });
    $("btn-cmp-clear-ref").addEventListener("click", () => {
      $("cmp-input-ref").value = "";
      updateCompareReadiness();
    });
    $("btn-cmp-pick-gff").addEventListener("click", async () => {
      const p = await pickNativeFile("gff", $("cmp-input-gff").value || $("cmp-input-ref").value);
      if (p) {
        $("cmp-input-gff").value = p;
        updateCompareReadiness();
      }
    });
    $("btn-cmp-clear-gff").addEventListener("click", () => {
      $("cmp-input-gff").value = "";
      updateCompareReadiness();
    });

    ["cmp-input-vcf", "cmp-wt-vcf", "cmp-input-ref", "cmp-input-gff"].forEach((id) => {
      if ($(id)) $(id).addEventListener("input", updateCompareReadiness);
    });
    if ($("cmp-select-wt")) $("cmp-select-wt").addEventListener("change", updateCompareReadiness);
    if ($("cmp-select-mat")) $("cmp-select-mat").addEventListener("change", updateCompareReadiness);

    $("btn-cmp-reset").addEventListener("click", resetCompareForm);
    $("btn-cmp-start").addEventListener("click", startCompareJob);

    // 结果中心 —— 存在突变的基因总表交互事件
    $("cmpg-impact-group").addEventListener("click", (e) => {
      const btn = e.target.closest(".filter-pill");
      if (!btn) return;
      state.cmpgImpact = btn.dataset.cmpgImpact || "ALL";
      document.querySelectorAll("#cmpg-impact-group .filter-pill").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      fetchCompareGenes(1);
    });
    $("cmpg-chrom-select").addEventListener("change", (e) => {
      state.cmpgChrom = e.target.value || "ALL";
      fetchCompareGenes(1);
    });
    $("cmpg-sort-select").addEventListener("change", (e) => {
      state.cmpgSort = e.target.value || "impact";
      fetchCompareGenes(1);
    });
    $("cmpg-hom-only").addEventListener("change", (e) => {
      state.cmpgHomOnly = e.target.checked;
      fetchCompareGenes(1);
    });
    $("cmpg-body-only").addEventListener("change", (e) => {
      state.cmpgBodyOnly = e.target.checked;
      fetchCompareGenes(1);
    });
    $("cmpg-search-input").addEventListener("input", (e) => {
      clearTimeout(state.cmpgSearchTimer);
      state.cmpgSearch = (e.target.value || "").trim();
      state.cmpgSearchTimer = setTimeout(() => fetchCompareGenes(1), 220);
    });
    $("btn-cmpg-prev").addEventListener("click", () => {
      if (state.cmpgPage > 1) fetchCompareGenes(state.cmpgPage - 1);
    });
    $("btn-cmpg-next").addEventListener("click", () => {
      if (state.cmpgPage < state.cmpgTotalPages) fetchCompareGenes(state.cmpgPage + 1);
    });
    $("btn-cmpg-export-filtered").addEventListener("click", () => {
      const jobId = state.activeJobResults?.job?.id;
      if (!jobId) return;
      const qs = new URLSearchParams({
        impact: state.cmpgImpact,
        chrom: state.cmpgChrom,
        hom_only: String(state.cmpgHomOnly),
        gene_body_only: String(state.cmpgBodyOnly),
        search: state.cmpgSearch,
      });
      window.location.href = `/api/jobs/${encodeURIComponent(jobId)}/compare/genes/export?${qs.toString()}`;
    });

    // 结果中心 —— 差异突变位点明细表交互事件
    $("cmpv-impact-group").addEventListener("click", (e) => {
      const btn = e.target.closest(".filter-pill");
      if (!btn) return;
      state.cmpvImpact = btn.dataset.cmpvImpact || "ALL";
      document.querySelectorAll("#cmpv-impact-group .filter-pill").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      fetchCompareVariants(1);
    });
    $("cmpv-chrom-select").addEventListener("change", (e) => {
      state.cmpvChrom = e.target.value || "ALL";
      fetchCompareVariants(1);
    });
    $("cmpv-difftype-select").addEventListener("change", (e) => {
      state.cmpvDiffType = e.target.value || "ALL";
      fetchCompareVariants(1);
    });
    $("cmpv-vartype-select").addEventListener("change", (e) => {
      state.cmpvVarType = e.target.value || "ALL";
      fetchCompareVariants(1);
    });
    $("cmpv-search-input").addEventListener("input", (e) => {
      clearTimeout(state.cmpvSearchTimer);
      state.cmpvSearch = (e.target.value || "").trim();
      state.cmpvSearchTimer = setTimeout(() => fetchCompareVariants(1), 220);
    });
    $("btn-cmpv-clear-gene").addEventListener("click", () => {
      state.cmpvGene = "";
      $("cmpv-gene-chip").classList.add("hidden");
      fetchCompareVariants(1);
    });
    $("btn-cmpv-prev").addEventListener("click", () => {
      if (state.cmpvPage > 1) fetchCompareVariants(state.cmpvPage - 1);
    });
    $("btn-cmpv-next").addEventListener("click", () => {
      if (state.cmpvPage < state.cmpvTotalPages) fetchCompareVariants(state.cmpvPage + 1);
    });
    $("btn-cmpv-export-filtered").addEventListener("click", () => {
      const jobId = state.activeJobResults?.job?.id;
      if (!jobId) return;
      const qs = new URLSearchParams({
        chrom: state.cmpvChrom,
        impact: state.cmpvImpact,
        diff_type: state.cmpvDiffType,
        var_type: state.cmpvVarType,
        gene: state.cmpvGene,
        search: state.cmpvSearch,
      });
      window.location.href = `/api/jobs/${encodeURIComponent(jobId)}/compare/variants/export?${qs.toString()}`;
    });
  }

  function renderCompareResults(res) {
    const cmp = res.compare;
    if (!cmp) return;
    const kpi = cmp.kpi || {};
    const modeNames = {
      joint_vcf: "多样本 VCF 双列对比",
      two_vcf: "双独立 VCF 对比",
      single_vcf_vs_ref: "单样本对比参考基因组",
    };
    const annNames = {
      gff3_builtin: `内置纯 Python GFF3 注释 (${cmp.annotation_stats?.gff_file || ""})`,
      vcf_ann: "沿用输入 VCF 内置 INFO/ANN 注释",
      none: "未配置 GFF3 基因注释",
    };

    $("cmp-context-banner").innerHTML = `
      <div>
        <span class="badge purple" style="margin-right:6px;">${escapeHtml(modeNames[cmp.input_mode] || cmp.input_mode)}</span>
        <strong>野生型对照：</strong><code>${escapeHtml(cmp.wt_sample_name || "WT")}</code>
        <span style="margin:0 8px;color:var(--muted);">vs</span>
        <strong>待测材料：</strong><code>${escapeHtml(cmp.target_sample_name || "Material")}</code>
      </div>
      <div class="muted" style="font-size:12px;">${escapeHtml(annNames[cmp.annotation_source] || "")}</div>
    `;

    // 关键诊断提示（如染色体命名不匹配或未挂 GFF3）
    const diags = (cmp.diagnostics || []).filter((d) => d.severity === "error" || d.severity === "warn");
    $("cmp-diag-alerts").innerHTML = diags
      .map((d) => {
        const cls = d.severity === "error" ? "error" : "warn";
        const icon = d.severity === "error" ? "✕" : "!";
        return `
          <div class="check-row ${cls}" style="margin-bottom:12px;">
            <span class="check-icon">${icon}</span>
            <div><strong>${escapeHtml(d.message)}</strong><div class="muted" style="margin-top:2px;">建议：${escapeHtml(d.suggestion || "")}</div></div>
          </div>`;
      })
      .join("");

    $("cmpg-kpi-total").textContent = (kpi.n_mutated_genes ?? 0).toLocaleString();
    $("cmpg-kpi-coding").textContent = (kpi.n_coding_genes ?? 0).toLocaleString();
    $("cmpg-kpi-high").textContent = (kpi.n_high_genes ?? 0).toLocaleString();
    const homPct = kpi.n_variants > 0 ? ((kpi.n_hom / kpi.n_variants) * 100).toFixed(1) : "0.0";
    $("cmpg-kpi-hom").textContent = `${(kpi.n_hom ?? 0).toLocaleString()} (${homPct}%) · G>A/C>T ${kpi.ems_pct ?? 0}%`;

    $("btn-cmpg-export-all").href = cmp.genes_csv_url || "#";
    $("btn-cmpv-export-all").href = cmp.vars_csv_url || "#";
    $("btn-cmp-chrom-csv").href = cmp.chrom_csv_url || "#";
    if (cmp.ann_vcf_url) {
      $("btn-cmpg-download-vcf").href = cmp.ann_vcf_url;
      $("btn-cmpg-download-vcf").classList.remove("hidden");
    } else {
      $("btn-cmpg-download-vcf").classList.add("hidden");
    }

    // 填充染色体下拉筛选选项
    const chromOpts = [
      `<option value="ALL">全部染色体 (${(cmp.chroms || []).length})</option>`,
      ...(cmp.chroms || []).map((c) => `<option value="${escapeHtml(c.chrom)}">${escapeHtml(c.chrom)} (${c.n_total})</option>`),
    ].join("");
    $("cmpg-chrom-select").innerHTML = chromOpts;
    $("cmpv-chrom-select").innerHTML = chromOpts;

    // 重置筛选状态
    state.cmpgImpact = "ALL";
    state.cmpgChrom = "ALL";
    state.cmpgHomOnly = false;
    state.cmpgBodyOnly = false;
    state.cmpgSort = "impact";
    state.cmpgSearch = "";
    $("cmpg-hom-only").checked = false;
    $("cmpg-body-only").checked = false;
    $("cmpg-sort-select").value = "impact";
    $("cmpg-search-input").value = "";
    document.querySelectorAll("#cmpg-impact-group .filter-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.cmpgImpact === "ALL");
    });

    state.cmpvImpact = "ALL";
    state.cmpvChrom = "ALL";
    state.cmpvDiffType = "ALL";
    state.cmpvVarType = "ALL";
    state.cmpvGene = "";
    state.cmpvSearch = "";
    $("cmpv-difftype-select").value = "ALL";
    $("cmpv-vartype-select").value = "ALL";
    $("cmpv-search-input").value = "";
    $("cmpv-gene-chip").classList.add("hidden");
    document.querySelectorAll("#cmpv-impact-group .filter-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.cmpvImpact === "ALL");
    });

    renderCompareOverviewCharts(cmp);
    fetchCompareGenes(1);
    fetchCompareVariants(1);
  }

  function renderCompareOverviewCharts(cmp) {
    const kpi = cmp.kpi || {};
    const tiStr = kpi.ti_tv != null ? String(kpi.ti_tv) : "N/A";
    $("cmp-titv-badge").textContent = `Ti/Tv = ${tiStr} · EMS (G>A/C>T) ${kpi.ems_pct ?? 0}%`;

    // 1. 碱基替换谱横向条
    const spec = cmp.spectrum || {};
    const specEntries = Object.entries(spec);
    const maxSpec = Math.max(1, ...specEntries.map(([, v]) => v));
    const totalSnp = Math.max(1, kpi.n_snps || 0);
    $("cmp-spectrum-bars").innerHTML = specEntries.length
      ? specEntries
          .map(([k, cnt]) => {
            const pct = ((cnt / totalSnp) * 100).toFixed(1);
            const w = Math.max(1, (cnt / maxSpec) * 100);
            const cls = k.startsWith("C>T") ? "kept" : k.startsWith("T>C") ? "total" : "discard";
            const extra = k.startsWith("C>T") ? " (EMS 主峰)" : "";
            return `
              <div class="funnel-row">
                <div class="funnel-label"><strong>${escapeHtml(k)}</strong>${extra}</div>
                <div class="funnel-bar-bg"><div class="funnel-bar-fill ${cls}" style="width:${w.toFixed(1)}%"></div></div>
                <div class="funnel-num">${cnt.toLocaleString()} (${pct}%)</div>
              </div>`;
          })
          .join("")
      : `<div class="muted">暂无 SNP 替换数据</div>`;

    // 2. 变异效应 Top 分布
    const effs = (cmp.effect_counts || []).slice(0, 8);
    const maxEff = Math.max(1, ...effs.map((e) => e.count));
    const totalVar = Math.max(1, kpi.n_variants || 0);
    $("cmp-effect-bars").innerHTML = effs.length
      ? effs
          .map((e) => {
            const pct = ((e.count / totalVar) * 100).toFixed(1);
            const w = Math.max(1, (e.count / maxEff) * 100);
            const cls =
              e.effect.includes("stop") || e.effect.includes("frameshift") || e.effect.includes("splice_donor") || e.effect.includes("splice_acceptor") || e.effect.includes("start_lost")
                ? "kept"
                : e.effect.includes("missense") || e.effect.includes("inframe")
                  ? "total"
                  : "discard";
            return `
              <div class="funnel-row">
                <div class="funnel-label" title="${escapeHtml(e.effect)}">${escapeHtml(e.effect_zh || e.effect)}</div>
                <div class="funnel-bar-bg"><div class="funnel-bar-fill ${cls}" style="width:${w.toFixed(1)}%"></div></div>
                <div class="funnel-num">${e.count.toLocaleString()} (${pct}%)</div>
              </div>`;
          })
          .join("")
      : `<div class="muted">暂无效应分布数据</div>`;

    // 3. 分染色体统计表
    const tbody = $("cmp-chrom-table").querySelector("tbody");
    const rows = cmp.chroms || [];
    const totalRow = cmp.chrom_total;
    const renderRow = (r, isTot = false) => `
      <tr class="${isTot ? "cs-total-row" : ""}" ${isTot ? "" : `data-cmp-chr="${escapeHtml(r.chrom)}"`}>
        <td><strong>${escapeHtml(r.chrom)}</strong></td>
        <td class="tabular"><strong>${(r.n_total ?? 0).toLocaleString()}</strong></td>
        <td class="tabular">${(r.n_snp ?? 0).toLocaleString()}</td>
        <td class="tabular">${(r.n_indel ?? 0).toLocaleString()}</td>
        <td class="tabular">${(r.n_hom ?? 0).toLocaleString()}</td>
        <td class="tabular">${(r.n_het ?? 0).toLocaleString()}</td>
        <td class="tabular">${r.n_high > 0 ? `<span class="badge high">${r.n_high}</span>` : "0"}</td>
        <td class="tabular">${r.n_moderate > 0 ? `<span class="badge moderate">${r.n_moderate}</span>` : "0"}</td>
        <td class="tabular">${(r.n_low ?? 0).toLocaleString()}</td>
        <td class="tabular">${(r.n_modifier ?? 0).toLocaleString()}</td>
        <td class="tabular"><strong>${(r.n_mutated_genes ?? 0).toLocaleString()}</strong></td>
        <td class="tabular">${r.n_coding_genes > 0 ? `<span class="badge teal">${r.n_coding_genes}</span>` : "0"}</td>
      </tr>`;

    tbody.innerHTML = rows.map((r) => renderRow(r, false)).join("") + (totalRow ? renderRow(totalRow, true) : "");
    tbody.querySelectorAll("tr[data-cmp-chr]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const c = tr.dataset.cmpChr;
        state.cmpgChrom = c;
        $("cmpg-chrom-select").value = c;
        switchSubtab("cmpgenes");
        fetchCompareGenes(1);
        toast(`已筛选染色体 ${c} 上存在突变的基因`, "ok");
      });
    });
  }

  async function fetchCompareGenes(page = 1) {
    const jobId = state.activeJobResults?.job?.id;
    if (!jobId) return;
    state.cmpgPage = page;
    const qs = new URLSearchParams({
      impact: state.cmpgImpact,
      chrom: state.cmpgChrom,
      hom_only: String(state.cmpgHomOnly),
      gene_body_only: String(state.cmpgBodyOnly),
      search: state.cmpgSearch,
      sort_by: state.cmpgSort,
      page: String(page),
      page_size: "50",
    });

    try {
      const data = await apiFetch(`/api/jobs/${encodeURIComponent(jobId)}/compare/genes?${qs.toString()}`);
      state.cmpgTotalPages = data.total_pages || 1;
      $("cmpg-page-info").textContent = `第 ${data.page} / ${data.total_pages} 页（匹配 ${data.total.toLocaleString()} 个基因）`;
      $("btn-cmpg-prev").disabled = data.page <= 1;
      $("btn-cmpg-next").disabled = data.page >= data.total_pages;
      $("cmpg-count-bar").textContent = `当前筛选命中 ${data.total.toLocaleString()} / 全部 ${(data.total_all ?? data.total).toLocaleString()} 个受累突变基因`;

      const tbody = $("cmpg-table").querySelector("tbody");
      const items = data.items || [];
      if (!items.length) {
        tbody.innerHTML = `<tr><td colspan="7" class="muted" style="padding:18px;text-align:center;">当前筛选条件下未找到存在突变的基因（若未配置 GFF3 注释，请先在分析配置页挂载作物参考库）。</td></tr>`;
        return;
      }

      tbody.innerHTML = items
        .map((g, idx) => {
          const impLow = String(g.max_impact || "modifier").toLowerCase();
          const statBadges = [
            `<span class="mini-tag">总 ${g.n_total}</span>`,
            g.n_high > 0 ? `<span class="mini-tag high">HIGH ${g.n_high}</span>` : "",
            g.n_moderate > 0 ? `<span class="mini-tag" style="background:var(--amber-bg);color:var(--amber);">MOD ${g.n_moderate}</span>` : "",
            g.n_hom > 0 ? `<span class="mini-tag" style="background:#ecfdf5;color:#065f46;">纯合 ${g.n_hom}</span>` : "",
          ].filter(Boolean).join(" ");

          return `
            <tr>
              <td>
                <div class="cmp-gene-cell">
                  <strong>${escapeHtml(g.gene_name || g.gene_id)}</strong>
                  ${g.gene_name && g.gene_name !== g.gene_id ? `<span>${escapeHtml(g.gene_id)}</span>` : ""}
                </div>
              </td>
              <td class="tabular" style="white-space:nowrap;">${escapeHtml(g.chrom)}:${Number(g.gene_start || 0).toLocaleString()}–${Number(g.gene_end || 0).toLocaleString()} (${escapeHtml(g.strand || ".")})</td>
              <td><span class="badge ${escapeHtml(impLow)}">${escapeHtml(g.max_impact || "MODIFIER")}</span></td>
              <td><div style="display:flex;gap:4px;flex-wrap:wrap;">${statBadges}</div></td>
              <td><div class="cmp-mut-summary">${escapeHtml(g.top_mutations || g.effects_summary || "—")}</div></td>
              <td><div class="cmp-desc-cell">${escapeHtml(g.description || "—")}</div></td>
              <td>
                <div style="display:flex;gap:5px;align-items:center;">
                  <button type="button" class="btn-table-action cmpg-view-vars-btn" data-gid="${escapeHtml(g.gene_id)}" data-gname="${escapeHtml(g.gene_name || g.gene_id)}">查看位点</button>
                  <button type="button" class="btn-table-action cmpg-primer-btn" data-gidx="${idx}">设计引物 →</button>
                </div>
              </td>
            </tr>`;
        })
        .join("");

      tbody.querySelectorAll(".cmpg-view-vars-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.cmpvGene = btn.dataset.gid;
          $("cmpv-gene-chip-text").textContent = `已锁定基因：${btn.dataset.gname}`;
          $("cmpv-gene-chip").classList.remove("hidden");
          switchSubtab("cmpvariants");
          fetchCompareVariants(1);
        });
      });
      tbody.querySelectorAll(".cmpg-primer-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const g = items[parseInt(btn.dataset.gidx, 10)];
          if (!g) return;
          openPrimerDesignerForVariant({
            CHROM: g.chrom,
            POSI: g.top_pos,
            REF: g.top_ref,
            ALT: g.top_alt,
            GENE: g.gene_name || g.gene_id,
            EFFECT: g.top_effect,
          });
        });
      });
    } catch (err) {
      toast(`加载突变基因表失败：${err.message}`, "error");
    }
  }

  async function fetchCompareVariants(page = 1) {
    const jobId = state.activeJobResults?.job?.id;
    if (!jobId) return;
    state.cmpvPage = page;
    const qs = new URLSearchParams({
      chrom: state.cmpvChrom,
      impact: state.cmpvImpact,
      diff_type: state.cmpvDiffType,
      var_type: state.cmpvVarType,
      gene: state.cmpvGene,
      search: state.cmpvSearch,
      page: String(page),
      page_size: "80",
    });

    try {
      const data = await apiFetch(`/api/jobs/${encodeURIComponent(jobId)}/compare/variants?${qs.toString()}`);
      state.cmpvTotalPages = data.total_pages || 1;
      $("cmpv-page-info").textContent = `第 ${data.page} / ${data.total_pages} 页（匹配 ${data.total.toLocaleString()} 个位点）`;
      $("btn-cmpv-prev").disabled = data.page <= 1;
      $("btn-cmpv-next").disabled = data.page >= data.total_pages;
      $("cmpv-count-bar").textContent = `当前筛选命中 ${data.total.toLocaleString()} / 全部 ${(data.total_all ?? data.total).toLocaleString()} 个差异突变位点`;

      const tbody = $("cmpv-table").querySelector("tbody");
      const items = data.items || [];
      if (!items.length) {
        tbody.innerHTML = `<tr><td colspan="12" class="muted" style="padding:18px;text-align:center;">当前筛选条件下无匹配差异突变位点。</td></tr>`;
        return;
      }

      tbody.innerHTML = items
        .map((v, idx) => {
          const impLow = String(v.impact || "modifier").toLowerCase();
          const wtInfo = v.wt_dp !== "" && v.wt_dp != null ? `${v.wt_gt} (${v.wt_dp}×)` : v.wt_gt;
          const afPart = v.mat_af !== "" && v.mat_af != null ? ` · AF ${(Number(v.mat_af) * 100).toFixed(0)}%` : "";
          const matInfo = v.mat_dp !== "" && v.mat_dp != null ? `${v.mat_gt} (${v.mat_dp}×${afPart})` : `${v.mat_gt}${afPart}`;
          const hgvs = v.hgvs_p || v.hgvs_c || "—";
          return `
            <tr>
              <td><strong>${escapeHtml(v.chrom)}</strong></td>
              <td class="tabular">${Number(v.pos).toLocaleString()}</td>
              <td style="white-space:nowrap;">${renderColoredBases(v.ref)} → ${renderColoredBases(v.alt)}</td>
              <td><span class="mini-tag">${escapeHtml(v.var_type)}</span></td>
              <td class="tabular" style="font-family:var(--mono);font-size:11.5px;">${escapeHtml(wtInfo)}</td>
              <td class="tabular" style="font-family:var(--mono);font-size:11.5px;"><strong>${escapeHtml(matInfo)}</strong></td>
              <td><span class="mini-tag">${escapeHtml(v.diff_label || v.diff_type)}</span></td>
              <td><span class="badge ${escapeHtml(impLow)}">${escapeHtml(v.impact || "MODIFIER")}</span></td>
              <td title="${escapeHtml(v.effect)}">${escapeHtml(v.effect_zh || v.effect)}</td>
              <td><strong>${escapeHtml(v.gene_name || v.gene_id || "—")}</strong></td>
              <td style="font-family:var(--mono);font-size:11.5px;">${escapeHtml(hgvs)}</td>
              <td><button type="button" class="btn-table-action cmpv-primer-btn" data-vidx="${idx}">设计引物 →</button></td>
            </tr>`;
        })
        .join("");

      tbody.querySelectorAll(".cmpv-primer-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const v = items[parseInt(btn.dataset.vidx, 10)];
          if (!v) return;
          openPrimerDesignerForVariant({
            CHROM: v.chrom,
            POSI: v.pos,
            REF: v.ref,
            ALT: v.alt,
            GENE: v.gene_name || v.gene_id,
            EFFECT: v.effect,
          });
        });
      });
    } catch (err) {
      toast(`加载差异位点表失败：${err.message}`, "error");
    }
  }

  /* ==================== 基因型-表型关联总览与克隆基因知识库模块 ==================== */
  async function loadRicePhenoDemo(autoStart = false) {
    try {
      const data = await apiFetch("/api/demo");
      const demo = data.demos?.rice_cloned_pheno;
      if (!demo) throw new Error("未找到水稻克隆基因型-表型示范数据");
      switchView("setup");
      await fillCompareFormFromConfig({
        name: demo.name,
        mode: "compare",
        compare_input_mode: "joint_vcf",
        vcf_path: demo.vcf_path,
        ref_path: demo.ref_path || "",
        gff_path: demo.gff_path || "",
        sample1_index: demo.sample1_index ?? 0,
        sample2_index: demo.sample2_index ?? 1,
        compare_min_depth: 5,
        compare_min_qual: 20,
        compare_min_alt_af: 0.2,
        compare_zygosity: "all",
        compare_diff_scope: "target_mutations",
        include_indel: true,
        compare_ems_only: false,
        out_format: "png",
      });
      if (autoStart) {
        await startCompareJob();
      } else {
        toast("已载入水稻明星克隆基因示范（含 sd1 / GW2 / GS3 / Wx / DEP1 / NAL1 / Hd1 / Xa21），点击「开始材料对比分析」即可查看基因型-表型全貌！", "ok");
      }
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function bindPhenotypeEvents() {
    $("btn-pheno-refresh").addEventListener("click", async () => {
      const jobId = state.activeJobResults?.job?.id;
      if (!jobId) return;
      const btn = $("btn-pheno-refresh");
      btn.disabled = true;
      btn.textContent = "正在重新匹配…";
      try {
        const res = await apiFetch(`/api/jobs/${encodeURIComponent(jobId)}/phenotype/refresh`, { method: "POST" });
        state.activeJobResults.phenotype = res.phenotype;
        renderPhenotypeTab(state.activeJobResults);
        toast("已用最新克隆基因知识库重新完成基因型-表型关联！", "ok");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        btn.disabled = false;
        btn.textContent = "↻ 重新匹配最新库";
      }
    });

    $("btn-pheno-open-kb").addEventListener("click", openPhenoKbModal);
    if ($("btn-ph-empty-open-kb")) $("btn-ph-empty-open-kb").addEventListener("click", openPhenoKbModal);
    if ($("btn-ph-empty-run-demo")) $("btn-ph-empty-run-demo").addEventListener("click", () => loadRicePhenoDemo(true));
    $("btn-close-pheno-kb").addEventListener("click", closePhenoKbModal);
    $("pheno-kb-backdrop").addEventListener("click", closePhenoKbModal);

    $("btn-kb-sync-online").addEventListener("click", async () => {
      try {
        const st = await apiFetch("/api/pheno-db/sync", { method: "POST" });
        $("kb-sync-msg").textContent = st.message || "正在后台同步官方最新克隆基因库…";
        $("kb-sync-msg").classList.remove("hidden");
        toast("已启动在线同步（水稻 / 拟南芥 / 玉米 / 番茄 / 大豆官方库）", "ok");
        pollPhenoDbSync();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    $("btn-kb-pick-csv").addEventListener("click", async () => {
      const p = await pickNativeFile("csv", $("kb-custom-file").value);
      if (p) $("kb-custom-file").value = p;
    });

    $("btn-kb-import-csv").addEventListener("click", async () => {
      const fp = $("kb-custom-file").value.trim();
      const dbName = $("kb-custom-dbname").value.trim() || "自定义克隆库";
      if (!fp) {
        toast("请先选择本地 CSV / TSV 自定义克隆基因表", "error");
        return;
      }
      const btn = $("btn-kb-import-csv");
      btn.disabled = true;
      try {
        const res = await apiFetch("/api/pheno-db/import", {
          method: "POST",
          body: JSON.stringify({ file_path: fp, db_name: dbName, replace: false }),
        });
        state.phenoDbStatus = res.status;
        renderPhenoKbModal();
        toast(`成功导入 ${res.imported_count} 条克隆基因记录（自定义库共 ${res.total_custom_count} 条）！`, "ok");
        if (state.activeJobResults?.job?.id) {
          const rf = await apiFetch(`/api/jobs/${encodeURIComponent(state.activeJobResults.job.id)}/phenotype/refresh`, { method: "POST" });
          state.activeJobResults.phenotype = rf.phenotype;
          renderPhenotypeTab(state.activeJobResults);
        }
      } catch (err) {
        toast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });

    $("btn-kb-clear-custom").addEventListener("click", async () => {
      if (!confirm("确定清空所有已导入的自定义克隆基因条目吗？（内置五大物种官方克隆基因库不受影响）")) return;
      try {
        state.phenoDbStatus = await apiFetch("/api/pheno-db/custom", { method: "DELETE" });
        renderPhenoKbModal();
        toast("已清空自定义克隆基因条目", "ok");
      } catch (err) {
        toast(err.message, "error");
      }
    });

    // 相关性明细表多维筛选交互
    $("ph-tier-group").addEventListener("click", (e) => {
      const btn = e.target.closest(".filter-pill");
      if (!btn) return;
      state.phTier = btn.dataset.phTier || "ALL";
      document.querySelectorAll("#ph-tier-group .filter-pill").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      fetchPhenotypeCorrelations(1);
    });
    $("ph-trait-select").addEventListener("change", (e) => {
      setActivePhenoTraitFilter(e.target.value || "ALL");
    });
    $("btn-ph-clear-trait").addEventListener("click", () => {
      setActivePhenoTraitFilter("ALL");
    });
    $("ph-source-select").addEventListener("change", (e) => {
      state.phSource = e.target.value || "ALL";
      fetchPhenotypeCorrelations(1);
    });
    $("ph-impact-select").addEventListener("change", (e) => {
      state.phImpact = e.target.value || "ALL";
      fetchPhenotypeCorrelations(1);
    });
    $("ph-chrom-select").addEventListener("change", (e) => {
      state.phChrom = e.target.value || "ALL";
      fetchPhenotypeCorrelations(1);
    });
    $("ph-search-input").addEventListener("input", (e) => {
      clearTimeout(state.phSearchTimer);
      state.phSearch = (e.target.value || "").trim();
      state.phSearchTimer = setTimeout(() => fetchPhenotypeCorrelations(1), 220);
    });
    $("btn-ph-prev").addEventListener("click", () => {
      if (state.phPage > 1) fetchPhenotypeCorrelations(state.phPage - 1);
    });
    $("btn-ph-next").addEventListener("click", () => {
      if (state.phPage < state.phTotalPages) fetchPhenotypeCorrelations(state.phPage + 1);
    });
    $("btn-ph-export-filtered").addEventListener("click", () => {
      const jobId = state.activeJobResults?.job?.id;
      if (!jobId) return;
      const qs = new URLSearchParams({
        tier: state.phTier,
        trait_cat: state.phTraitCat,
        source_scope: state.phSource,
        impact: state.phImpact,
        chrom: state.phChrom,
        search: state.phSearch,
      });
      window.location.href = `/api/jobs/${encodeURIComponent(jobId)}/phenotype/correlations/export?${qs.toString()}`;
    });
  }

  async function refreshPhenoDbStatus(showToast = false) {
    try {
      state.phenoDbStatus = await apiFetch("/api/pheno-db/status");
      renderPhenoKbModal();
      if (showToast) toast("已刷新克隆基因知识库状态", "ok");
    } catch (err) {
      if (showToast) toast(err.message, "error");
    }
  }

  function pollPhenoDbSync() {
    clearTimeout(state.phenoSyncTimer);
    state.phenoSyncTimer = setTimeout(async () => {
      try {
        const st = await apiFetch("/api/pheno-db/status");
        state.phenoDbStatus = st;
        renderPhenoKbModal();
        const ss = st.sync_status || {};
        if (ss.state === "running") {
          pollPhenoDbSync();
        } else if (ss.state === "done") {
          toast(ss.message || "官方克隆基因库在线同步完成！", "ok");
        } else if (ss.state === "error") {
          toast(ss.message || "在线同步失败", "error");
        }
      } catch (err) {
        console.error(err);
      }
    }, 1500);
  }

  function openPhenoKbModal() {
    $("pheno-kb-backdrop").classList.remove("hidden");
    $("pheno-kb-modal").classList.remove("hidden");
    refreshPhenoDbStatus(false);
  }

  function closePhenoKbModal() {
    $("pheno-kb-backdrop").classList.add("hidden");
    $("pheno-kb-modal").classList.add("hidden");
  }

  function renderPhenoKbModal() {
    const st = state.phenoDbStatus;
    if (!st) return;
    if ($("kb-modal-meta")) {
      const originLbl = st.origin === "online_synced" ? "在线同步最新版" : "五物种离线内置快照";
      const spTxt = (st.species_breakdown || [])
        .map((s) => `${s.label_zh} ${Number(s.count || 0).toLocaleString()}`)
        .join(" · ");
      $("kb-modal-meta").textContent = `版本：${st.version} (${originLbl}) · 共索引 ${Number(st.total_indexed_genes || 0).toLocaleString()} 个基因${spTxt ? `（${spTxt}）` : ""}`;
    }
    if ($("kb-modal-sources")) {
      $("kb-modal-sources").innerHTML = (st.sources || [])
        .map((s) => `<span class="mini-tag crop-tag">${escapeHtml(s.name)}: ${Number(s.count || 0).toLocaleString()}</span>`)
        .join("");
    }
    if ($("kb-custom-count-info")) {
      $("kb-custom-count-info").textContent = `当前已导入自定义条目：${Number(st.custom_genes_count || 0).toLocaleString()} 条`;
    }
    const ss = st.sync_status || {};
    if ($("kb-sync-msg")) {
      if (ss.message && ss.state !== "idle") {
        $("kb-sync-msg").textContent = ss.message;
        $("kb-sync-msg").classList.remove("hidden");
      } else {
        $("kb-sync-msg").classList.add("hidden");
      }
    }
    if ($("btn-kb-sync-online")) {
      $("btn-kb-sync-online").disabled = ss.state === "running";
      $("btn-kb-sync-online").textContent = ss.state === "running" ? "正在同步中…" : "↻ 在线同步最新官方库";
    }
  }

  function setActivePhenoTraitFilter(catId) {
    state.phTraitCat = catId || "ALL";
    if ($("ph-trait-select")) $("ph-trait-select").value = state.phTraitCat;
    document.querySelectorAll("#ph-trait-grid .ph-trait-card").forEach((card) => {
      card.classList.toggle("active", card.dataset.traitCat === state.phTraitCat);
    });
    const chip = $("ph-active-trait-chip");
    if (state.phTraitCat !== "ALL") {
      const ph = state.activeJobResults?.phenotype;
      const found = (ph?.trait_overview || []).find((t) => t.cat_id === state.phTraitCat);
      $("ph-active-trait-text").textContent = `已锁定农艺表型：${found ? found.label_zh : state.phTraitCat}`;
      chip.classList.remove("hidden");
    } else {
      chip.classList.add("hidden");
    }
    fetchPhenotypeCorrelations(1);
  }

  function renderPhenotypeTab(res) {
    const ph = res.phenotype;
    if (!ph) {
      $("ph-empty-guide").classList.remove("hidden");
      $("ph-overview-section").classList.add("hidden");
      return;
    }
    const kpi = ph.kpi || {};
    const customNote = ph.kb_custom_count > 0 ? ` + 自定义库 ${ph.kb_custom_count} 条` : "";
    const spList = (ph.kb_species_breakdown || []).map((s) => s.label_zh).join("/");
    const spHead = spList ? `${spList}五物种离线库` : "水稻/拟南芥/玉米/番茄/大豆离线库";
    $("ph-kb-summary").textContent = `${spHead} (${ph.kb_version || ""}) · 共索引 ${Number(ph.kb_total_genes || 0).toLocaleString()} 个克隆/经典基因${customNote}`;

    $("btn-ph-export-genes").href = ph.gene_csv_url || "#";
    $("btn-ph-export-all").href = ph.corr_csv_url || "#";

    $("ph-kpi-genes").textContent = Number(kpi.n_linked_genes || 0).toLocaleString();
    $("ph-kpi-genes-sub").textContent = `实证克隆/性状库 ${kpi.n_cloned_genes || 0} 个 · S/A 级高关联 ${kpi.n_sa_genes || 0} 个`;

    $("ph-kpi-vars").textContent = Number(kpi.n_correlated_variants || 0).toLocaleString();
    $("ph-kpi-vars-sub").textContent = `S 级 ${kpi.n_s_tier || 0} · A 级 ${kpi.n_a_tier || 0} · B 级 ${kpi.n_b_tier || 0}`;

    $("ph-kpi-traits").textContent = `${kpi.n_trait_categories_hit || 0} / 9`;
    $("ph-kpi-traits-sub").textContent = `输入已检出变异 ${Number(kpi.n_input_variants || 0).toLocaleString()} 个`;

    const topC = ph.top_candidate;
    if (topC) {
      $("ph-kpi-top").textContent = `${topC.symbol} (${topC.best_tier} 级 ${topC.best_score} 分)`;
      $("ph-kpi-top-sub").textContent = `${topC.primary_category_zh} · ${topC.top_effect} (${topC.top_hgvs})`;
    } else {
      $("ph-kpi-top").textContent = "暂无匹配";
      $("ph-kpi-top-sub").textContent = "可导入自定义克隆库或试跑水稻示范";
    }

    const hasHits = (kpi.n_correlated_variants || 0) > 0;
    $("ph-empty-guide").classList.toggle("hidden", hasHits);
    $("ph-overview-section").classList.toggle("hidden", !hasHits);

    // 1. 农艺表型大类富集卡片网格
    const traits = ph.trait_overview || [];
    $("ph-trait-grid").innerHTML = traits
      .map((t) => {
        const isEmpty = t.n_genes === 0;
        const saPill = t.n_sa_genes > 0 ? `<span class="badge high">S/A 级 ${t.n_sa_genes}</span>` : `<span class="badge modifier">${t.n_genes} 基因</span>`;
        const syms = (t.top_symbols || []).length ? `<div class="ph-trait-syms" title="${escapeHtml(t.top_symbols.join(', '))}">${escapeHtml(t.top_symbols.join(" · "))}</div>` : "";
        return `
          <button type="button" class="ph-trait-card${isEmpty ? " empty-cat" : ""}" data-trait-cat="${escapeHtml(t.cat_id)}" ${isEmpty ? "disabled" : ""}>
            <div class="ph-trait-top">
              <span class="ph-trait-name">${escapeHtml(t.label_zh)}</span>
              ${saPill}
            </div>
            <div class="ph-trait-en">${escapeHtml(t.label_en)}</div>
            <div class="ph-trait-stats">
              <span>命中基因 <strong>${t.n_genes}</strong></span>
              <span>·</span>
              <span>关联位点 <strong>${t.n_variants}</strong></span>
              ${t.n_high_mod > 0 ? `<span>·</span><span>编码区 <strong>${t.n_high_mod}</strong></span>` : ""}
            </div>
            ${syms}
          </button>`;
      })
      .join("");

    $("ph-trait-grid").querySelectorAll(".ph-trait-card:not([disabled])").forEach((card) => {
      card.addEventListener("click", () => {
        const cid = card.dataset.traitCat;
        setActivePhenoTraitFilter(state.phTraitCat === cid ? "ALL" : cid);
      });
    });

    // 2. Top S/A 重点克隆基因亮点卡
    const hls = ph.top_highlights || [];
    $("ph-highlights-grid").innerHTML = hls.length
      ? hls
          .map((g, idx) => {
            const tLow = String(g.best_tier || "c").toLowerCase();
            const idParts = [g.msu_id, g.rap_id].filter(Boolean);
            if (!idParts.length && g.locus_id) idParts.push(g.locus_id);
            else if (!idParts.length && g.gene_id) idParts.push(g.gene_id);
            const spKey = String(g.species || "rice").toLowerCase();
            const spZh = g.species_zh || "水稻";
            const linksHtml = (g.external_links || [])
              .slice(0, 5)
              .map((lk) => `<a class="ph-ext-link" href="${escapeHtml(lk.url)}" target="_blank" rel="noopener">${escapeHtml(lk.name)} ↗</a>`)
              .join("");
            const paperHtml = g.paper_title ? `<div class="ph-hl-paper" title="${escapeHtml(g.paper_title)}">文献：${escapeHtml(g.paper_title)}</div>` : "";
            return `
              <div class="ph-hl-card tier-${escapeHtml(tLow)}">
                <div class="ph-hl-top">
                  <div>
                    <div class="ph-hl-title">${escapeHtml(g.symbol)} <span class="ph-sp-badge sp-${escapeHtml(spKey)}">${escapeHtml(spZh)}</span> <span class="mini-tag crop-tag" style="margin-left:3px;">${escapeHtml(g.primary_category_zh)}</span></div>
                    <div class="ph-hl-ids">${escapeHtml(idParts.join(" / "))}${g.aliases ? ` · 别名: ${escapeHtml(g.aliases)}` : ""}</div>
                  </div>
                  <span class="tier-badge tier-${escapeHtml(tLow)}" title="${escapeHtml(g.evidence_note)}">${escapeHtml(g.best_tier)} 级 · ${g.best_score} 分</span>
                </div>
                <div class="ph-hl-geno">${escapeHtml(g.chrom)}:${Number(g.top_pos).toLocaleString()} ${escapeHtml(g.top_ref)}→${escapeHtml(g.top_alt)} · ${escapeHtml(g.max_impact)} ${escapeHtml(g.top_effect)} (${escapeHtml(g.top_hgvs)}) · ${escapeHtml(g.top_genotype)}</div>
                <div class="ph-hl-pheno">${escapeHtml(g.phenotype_summary)}</div>
                ${paperHtml}
                <div class="ph-hl-foot">
                  <div class="ph-ext-links">${linksHtml}</div>
                  <button type="button" class="btn-table-action ph-hl-primer-btn" data-hl-idx="${idx}">设计引物 →</button>
                </div>
              </div>`;
          })
          .join("")
      : `<div class="muted" style="grid-column:1/-1;">暂无高优先级克隆基因靶点。</div>`;

    $("ph-highlights-grid").querySelectorAll(".ph-hl-primer-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = hls[parseInt(btn.dataset.hlIdx, 10)];
        if (!g) return;
        openPrimerDesignerForVariant({
          CHROM: g.chrom,
          POSI: g.top_pos,
          REF: g.top_ref,
          ALT: g.top_alt,
          GENE: g.symbol || g.gene_id,
          EFFECT: g.top_effect,
        });
      });
    });

    // 3. 填充下拉选项并重置筛选
    $("ph-trait-select").innerHTML = [
      `<option value="ALL">全部农艺表型大类</option>`,
      ...traits.filter((t) => t.n_genes > 0).map((t) => `<option value="${escapeHtml(t.cat_id)}">${escapeHtml(t.label_zh)} (${t.n_genes}基因)</option>`),
    ].join("");
    $("ph-chrom-select").innerHTML = [
      `<option value="ALL">全部染色体 (${(ph.chroms || []).length})</option>`,
      ...(ph.chroms || []).map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`),
    ].join("");

    state.phTier = "ALL";
    state.phTraitCat = "ALL";
    state.phSource = "ALL";
    state.phImpact = "ALL";
    state.phChrom = "ALL";
    state.phSearch = "";
    $("ph-trait-select").value = "ALL";
    $("ph-source-select").value = "ALL";
    $("ph-impact-select").value = "ALL";
    $("ph-chrom-select").value = "ALL";
    $("ph-search-input").value = "";
    $("ph-active-trait-chip").classList.add("hidden");
    document.querySelectorAll("#ph-tier-group .filter-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.phTier === "ALL");
    });

    fetchPhenotypeCorrelations(1);
  }

  async function fetchPhenotypeCorrelations(page = 1) {
    const jobId = state.activeJobResults?.job?.id;
    if (!jobId) return;
    state.phPage = page;
    const qs = new URLSearchParams({
      tier: state.phTier,
      trait_cat: state.phTraitCat,
      source_scope: state.phSource,
      impact: state.phImpact,
      chrom: state.phChrom,
      search: state.phSearch,
      page: String(page),
      page_size: "60",
    });

    try {
      const data = await apiFetch(`/api/jobs/${encodeURIComponent(jobId)}/phenotype/correlations?${qs.toString()}`);
      state.phTotalPages = data.total_pages || 1;
      $("ph-page-info").textContent = `第 ${data.page} / ${data.total_pages} 页（匹配 ${data.total.toLocaleString()} 条关联）`;
      $("btn-ph-prev").disabled = data.page <= 1;
      $("btn-ph-next").disabled = data.page >= data.total_pages;
      $("ph-count-bar").textContent = `当前筛选命中 ${data.total.toLocaleString()} / 全部 ${(data.total_all ?? data.total).toLocaleString()} 条变异-表型-基因相关性记录`;

      const tbody = $("ph-corr-table").querySelector("tbody");
      const items = data.items || [];
      if (!items.length) {
        tbody.innerHTML = `<tr><td colspan="7" class="muted" style="padding:18px;text-align:center;">当前筛选条件下暂无匹配的变异-表型-基因关联记录。</td></tr>`;
        return;
      }

      tbody.innerHTML = items
        .map((r, idx) => {
          const tLow = String(r.correlation_tier || "c").toLowerCase();
          const impLow = String(r.impact || "modifier").toLowerCase();
          const ids = [r.msu_id, r.rap_id].filter(Boolean);
          if (!ids.length && r.locus_id) ids.push(r.locus_id);
          else if (!ids.length && r.gene_id) ids.push(r.gene_id);
          const spKey = String(r.species || "rice").toLowerCase();
          const spZh = r.species_zh || "水稻";
          const srcTags = (r.sources || []).map((s) => `<span class="mini-tag">${escapeHtml(s)}</span>`).join(" ");
          const linksHtml = (r.external_links || [])
            .slice(0, 4)
            .map((lk) => `<a class="ph-ext-link" href="${escapeHtml(lk.url)}" target="_blank" rel="noopener">${escapeHtml(lk.name)}↗</a>`)
            .join("");
          const paperMini = r.paper_title ? `<div class="ph-paper-mini">${escapeHtml(r.paper_title)}</div>` : "";
          const hgvs = r.hgvs_p || r.hgvs_c || "—";
          return `
            <tr>
              <td>
                <span class="tier-badge tier-${escapeHtml(tLow)}" title="${escapeHtml(r.evidence_note)}">${escapeHtml(r.correlation_tier)} 级 · ${r.correlation_score}分</span>
                <div class="muted" style="font-size:11px;margin-top:4px;max-width:165px;white-space:normal;">${escapeHtml(r.evidence_note)}</div>
              </td>
              <td>
                <div class="cmp-gene-cell">
                  <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
                    <strong>${escapeHtml(r.symbol)}</strong>
                    <span class="ph-sp-badge sp-${escapeHtml(spKey)}">${escapeHtml(spZh)}</span>
                  </div>
                  <span>${escapeHtml(ids.join(" / "))}</span>
                </div>
                <div style="margin-top:4px;display:flex;gap:4px;flex-wrap:wrap;">${srcTags}</div>
              </td>
              <td>
                <span class="mini-tag crop-tag">${escapeHtml(r.primary_category_zh)}</span>
              </td>
              <td>
                <div class="ph-pheno-cell">
                  ${escapeHtml(r.phenotype_summary)}
                  ${paperMini}
                </div>
              </td>
              <td style="white-space:nowrap;">
                <div><strong>${escapeHtml(r.chrom)}:${Number(r.pos).toLocaleString()}</strong> ${renderColoredBases(r.ref)}→${renderColoredBases(r.alt)}</div>
                <div class="muted" style="font-size:11px;font-family:var(--mono);margin-top:3px;">${escapeHtml(r.genotype_summary)}</div>
              </td>
              <td>
                <span class="badge ${escapeHtml(impLow)}">${escapeHtml(r.impact)}</span>
                <div style="font-size:11.5px;margin-top:3px;">${escapeHtml(r.effect_zh || r.effect)}</div>
                <div style="font-family:var(--mono);font-size:11px;color:var(--muted);">${escapeHtml(hgvs)}</div>
              </td>
              <td>
                <div class="ph-ext-links" style="margin-bottom:5px;max-width:210px;">${linksHtml}</div>
                <button type="button" class="btn-table-action ph-row-primer-btn" data-ph-idx="${idx}">设计引物 →</button>
              </td>
            </tr>`;
        })
        .join("");

      tbody.querySelectorAll(".ph-row-primer-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const r = items[parseInt(btn.dataset.phIdx, 10)];
          if (!r) return;
          openPrimerDesignerForVariant({
            CHROM: r.chrom,
            POSI: r.pos,
            REF: r.ref,
            ALT: r.alt,
            GENE: r.symbol || r.gene_id,
            EFFECT: r.effect,
          });
        });
      });
    } catch (err) {
      toast(`加载变异-表型相关性列表失败：${err.message}`, "error");
    }
  }

  /* ==================== 首页 Apple Mail 风格「拖附件 · 点发送」极简一键分析 ==================== */
  function bindExpressEvents() {
    const dropzone = $("express-dropzone");
    const fileInput = $("express-file-input");

    // 1. 分析目标切换（MutMap 定位克隆 vs 材料对比）
    $("express-intent-group").addEventListener("click", (e) => {
      const btn = e.target.closest(".mail-intent-pill");
      if (!btn) return;
      state.express.intent = btn.dataset.expressIntent || "mutmap";
      document.querySelectorAll("#express-intent-group .mail-intent-pill").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      $("express-plus-wrap").classList.toggle("hidden", state.express.intent !== "mutmap");
      $("express-mut-slot-badge").textContent =
        state.express.intent === "compare" ? "② 待测品种 / 突变材料" : "② F2 突变株混池 (Mutant Bulk)";
      $("express-mut-hint").textContent =
        state.express.intent === "compare" ? "选待测材料双端 R1 + R2（或单独材料 VCF）" : "选突变株混池双端 R1 + R2（或单独材料 VCF）";
      if (hasAnyExpressFiles()) analyzeExpressAttachmentsUI();
    });

    $("express-is-plus").addEventListener("change", (e) => {
      state.express.isPlus = !!e.target.checked;
      $("express-wt-hint").textContent = state.express.isPlus
        ? "选野生型 F2 混池双端 R1 + R2"
        : "选野生型双端 R1 + R2（或单独 WT VCF）";
      if (hasAnyExpressFiles()) analyzeExpressAttachmentsUI();
    });

    // 2. 清晰的「① 野生型」与「② F2 突变株混池」免复制秒选按钮（0.1 秒直挂本机几十 GB 文件）
    $("btn-express-pick-wt").addEventListener("click", async () => {
      try {
        const res = await apiFetch("/api/dialog/open-multi", {
          method: "POST",
          body: JSON.stringify({
            initial_dir: null,
            title: "① 选择【野生型亲本 / WT 对照】文件（按住 Ctrl 框选 _1 和 _2，免复制秒加载）",
          }),
        });
        const picked = res.paths || [];
        if (picked.length) {
          addExpressGroupPaths("wt", picked);
          await analyzeExpressAttachmentsUI();
        }
      } catch (err) {
        toast(`打开文件选择框失败：${err.message}`, "error");
      }
    });

    $("btn-express-pick-mut").addEventListener("click", async () => {
      try {
        const res = await apiFetch("/api/dialog/open-multi", {
          method: "POST",
          body: JSON.stringify({
            initial_dir: null,
            title: "② 选择【F2 突变株混池 / 待测材料】文件（按住 Ctrl 框选 _1 和 _2，免复制秒加载）",
          }),
        });
        const picked = res.paths || [];
        if (picked.length) {
          addExpressGroupPaths("mut", picked);
          await analyzeExpressAttachmentsUI();
        }
      } catch (err) {
        toast(`打开文件选择框失败：${err.message}`, "error");
      }
    });

    // 3. 点击「网页上传小文件」或直接拖拽文件进来
    $("btn-express-add-upload").addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", async (e) => {
      const files = Array.from(e.target.files || []);
      e.target.value = "";
      if (files.length) await uploadExpressFiles(files);
    });

    const prevent = (e) => {
      e.preventDefault();
      e.stopPropagation();
    };
    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        prevent(e);
        dropzone.classList.add("drag-over");
      });
    });
    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        prevent(e);
        if (evt === "dragleave" && dropzone.contains(e.relatedTarget)) return;
        dropzone.classList.remove("drag-over");
      });
    });
    dropzone.addEventListener("drop", async (e) => {
      const files = Array.from(e.dataTransfer?.files || []);
      if (files.length) await uploadExpressFiles(files);
    });

    // 4. 合并 VCF / FASTA / GFF3 免复制直选
    $("btn-express-add-native").addEventListener("click", async () => {
      try {
        const res = await apiFetch("/api/dialog/open-multi", {
          method: "POST",
          body: JSON.stringify({
            initial_dir: null,
            title: "选择合并双样本 VCF，或参考基因组 FASTA / GFF3（免复制秒加载）",
          }),
        });
        const picked = res.paths || [];
        if (picked.length) {
          addExpressPaths(picked);
          await analyzeExpressAttachmentsUI();
        }
      } catch (err) {
        toast(`打开文件选择框失败：${err.message}`, "error");
      }
    });

    // 4. 样本配对下拉与一键对调
    $("express-sample1").addEventListener("change", (e) => {
      state.express.sample1Index = parseInt(e.target.value, 10) || 0;
      syncExpressSendButton();
    });
    $("express-sample2").addEventListener("change", (e) => {
      state.express.sample2Index = parseInt(e.target.value, 10) || 0;
      syncExpressSendButton();
    });
    $("btn-express-swap").addEventListener("click", () => {
      const tmp = state.express.sample1Index;
      state.express.sample1Index = state.express.sample2Index;
      state.express.sample2Index = tmp;
      $("express-sample1").value = String(state.express.sample1Index);
      $("express-sample2").value = String(state.express.sample2Index);
      toast("已对调野生型对照与突变体样本列", "ok");
      syncExpressSendButton();
    });

    // 5. 自动匹配参考基因组开关 & Clean/Raw 跳 fastp 开关 & 快捷自动配置 WSL2
    $("btn-express-toggle-autogenome").addEventListener("click", () => {
      state.express.useAutoGenome = !state.express.useAutoGenome;
      renderExpressAnalysisUI();
    });
    $("express-skip-fastp").addEventListener("change", (e) => {
      state.express.skipFastp = !!e.target.checked;
      syncExpressSendButton();
    });
    $("btn-express-setup-wsl").addEventListener("click", async () => {
      setSetupMode("clean");
      switchView("setup");
      await startWslAutoSetup();
    });

    // 6. 清空与发送
    $("btn-express-clear").addEventListener("click", () => {
      state.express.paths = [];
      state.express.wtPaths = [];
      state.express.mutPaths = [];
      state.express.analysis = null;
      state.express.useAutoGenome = true;
      state.express.selectedGenomeId = null;
      renderExpressAnalysisUI();
      toast("已清空全部附件", "info");
    });

    $("btn-express-send").addEventListener("click", sendExpressJob);

    // 7. 1 秒试发演示（VCF 与 Clean Data 均可直接 1 键装附件并自动发送出最终定位图！）
    $("btn-express-demo-clean").addEventListener("click", () => runExpressDemo("clean_fastq"));
    $("btn-express-demo-mutmap").addEventListener("click", () => runExpressDemo("mutmap"));
    $("btn-express-demo-plus").addEventListener("click", () => runExpressDemo("mutmap_plus"));
    $("btn-express-demo-pheno").addEventListener("click", () => runExpressDemo("rice_cloned_pheno"));

    // 8. 切换到专业调参工作台（带入当前已附文件）
    $("btn-express-go-pro").addEventListener("click", async () => {
      const data = state.express.analysis;
      const rec = data?.recommendation;
      if (data?.input_kind === "fastq") {
        setSetupMode(state.express.skipFastp ? "clean" : "raw");
        switchView("setup");
        if (rec) {
          if (rec.ref_path) $("up-ref-path").value = rec.ref_path;
          if (rec.gff_path) $("up-gff-path").value = rec.gff_path;
          if (rec.sample1_r1) $("up-s1-r1").value = rec.sample1_r1;
          if (rec.sample1_r2) $("up-s1-r2").value = rec.sample1_r2;
          if (rec.sample2_r1) $("up-s2-r1").value = rec.sample2_r1;
          if (rec.sample2_r2) $("up-s2-r2").value = rec.sample2_r2;
          $("up-run-fastp").checked = !state.express.skipFastp;
          syncUpstreamDataTypeUI();
          updateUpstreamReadiness();
        }
        return;
      }
      if (state.express.intent === "compare" || rec?.mode === "compare") {
        setSetupMode("compare");
        switchView("setup");
        if (rec?.vcf_path) {
          $("cmp-input-vcf").value = rec.vcf_path;
          await runCompareVcfInspect(rec.vcf_path, "main");
        }
        return;
      }
      setSetupMode("vcf");
      setSelectedMode(state.express.isPlus ? "mutmap_plus" : "mutmap");
      switchView("setup");
      if (rec?.vcf_path) {
        $("input-vcf").value = rec.vcf_path;
        if (rec.ref_path) $("input-ref").value = rec.ref_path;
        if (rec.gff_path) $("input-gff").value = rec.gff_path;
        await runVcfInspect(rec.vcf_path);
      }
    });
  }

  function hasAnyExpressFiles() {
    return state.express.paths.length > 0 || state.express.wtPaths.length > 0 || state.express.mutPaths.length > 0;
  }

  function addExpressGroupPaths(group, newPaths) {
    const clean = (newPaths || []).map((p) => String(p || "").trim()).filter(Boolean);
    const lowSet = new Set(clean.map((p) => p.toLowerCase()));
    // 互斥去重：把已放入该组的文件从其他组移除
    state.express.paths = state.express.paths.filter((p) => !lowSet.has(p.toLowerCase()));
    if (group === "wt") {
      state.express.mutPaths = state.express.mutPaths.filter((p) => !lowSet.has(p.toLowerCase()));
      const ex = new Set(state.express.wtPaths.map((p) => p.toLowerCase()));
      clean.forEach((p) => { if (!ex.has(p.toLowerCase())) { state.express.wtPaths.push(p); ex.add(p.toLowerCase()); } });
    } else {
      state.express.wtPaths = state.express.wtPaths.filter((p) => !lowSet.has(p.toLowerCase()));
      const ex = new Set(state.express.mutPaths.map((p) => p.toLowerCase()));
      clean.forEach((p) => { if (!ex.has(p.toLowerCase())) { state.express.mutPaths.push(p); ex.add(p.toLowerCase()); } });
    }
  }

  function addExpressPaths(newPaths) {
    const existing = new Set([
      ...state.express.paths.map((p) => p.toLowerCase()),
      ...state.express.wtPaths.map((p) => p.toLowerCase()),
      ...state.express.mutPaths.map((p) => p.toLowerCase()),
    ]);
    newPaths.forEach((p) => {
      const s = String(p || "").trim();
      if (s && !existing.has(s.toLowerCase())) {
        state.express.paths.push(s);
        existing.add(s.toLowerCase());
      }
    });
  }

  function uploadSingleAttachment(file, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `/api/express/upload?filename=${encodeURIComponent(file.name)}`);
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && onProgress) {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        try {
          const data = JSON.parse(xhr.responseText || "{}");
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(data);
          } else {
            reject(new Error(data.detail || `上传失败 (${xhr.status})`));
          }
        } catch {
          reject(new Error(`上传响应异常 (${xhr.status})`));
        }
      };
      xhr.onerror = () => reject(new Error("网络异常，未能上传附件"));
      xhr.send(file);
    });
  }

  async function uploadExpressFiles(files) {
    if (state.express.uploading) return;
    // 若用户通过网页上传超大 FASTQ (> 150 MB)，贴心提示改用免复制秒选按钮以避免重复复制等待
    const bigFile = files.find((f) => f.size > 150 * 1024 * 1024);
    if (bigFile) {
      const mb = (bigFile.size / (1024 * 1024)).toFixed(0);
      const goUpload = confirm(
        `检测到「${bigFile.name}」体积较大（约 ${mb} MB）。\n\n` +
        `• 推荐点击「取消」，改用上方【📂 选择野生型文件 / 选择 F2 突变池文件（秒加载）】：0.1 秒直接引用本机路径，完全不复制、不额外占硬盘！\n` +
        `• 如仍希望复制上传到工作目录，请点「确定」。`
      );
      if (!goUpload) {
        toast("已取消大文件复制：请直接点上方「📂 选择野生型 / 选择 F2 突变池（秒加载）」0.1 秒挂载！", "info");
        return;
      }
    }
    state.express.uploading = true;
    const bar = $("express-upload-progress");
    const lbl = $("express-upload-label");
    const fill = $("express-upload-fill");
    bar.classList.remove("hidden");

    let okCount = 0;
    try {
      for (let i = 0; i < files.length; i++) {
        const f = files[i];
        lbl.textContent = `正在添加附件 (${i + 1}/${files.length})：${f.name}…`;
        fill.style.width = "8%";
        const uploaded = await uploadSingleAttachment(f, (pct) => {
          fill.style.width = `${Math.max(8, pct)}%`;
        });
        if (uploaded && uploaded.path) {
          addExpressPaths([uploaded.path]);
          okCount += 1;
        }
      }
      if (okCount > 0) {
        toast(`已添加 ${okCount} 个附件，正在自动识别样本与参考基因组…`, "ok");
        await analyzeExpressAttachmentsUI();
      }
    } catch (err) {
      toast(err.message, "error");
    } finally {
      state.express.uploading = false;
      bar.classList.add("hidden");
      fill.style.width = "0%";
    }
  }

  async function analyzeExpressAttachmentsUI() {
    if (!hasAnyExpressFiles()) {
      state.express.analysis = null;
      renderExpressAnalysisUI();
      return;
    }
    const reqIntent =
      state.express.intent === "compare"
        ? "compare"
        : state.express.isPlus
          ? "mutmap_plus"
          : "mutmap";
    try {
      const data = await apiFetch("/api/express/analyze", {
        method: "POST",
        body: JSON.stringify({
          paths: state.express.paths,
          wt_paths: state.express.wtPaths,
          mut_paths: state.express.mutPaths,
          intent: reqIntent,
        }),
      });
      state.express.analysis = data;
      state.express.useAutoGenome = true;
      state.express.selectedGenomeId = data.auto_genome?.id || null;
      if (data.recommendation) {
        state.express.sample1Index = data.recommendation.sample1_index ?? 0;
        state.express.sample2Index = data.recommendation.sample2_index ?? 1;
        if (data.input_kind === "fastq") {
          state.express.skipFastp = !data.recommendation.run_fastp;
          $("express-skip-fastp").checked = state.express.skipFastp;
        }
        if (data.recommendation.suggest_mutmap_plus && state.express.intent === "mutmap") {
          state.express.isPlus = true;
          $("express-is-plus").checked = true;
        }
      }
      renderExpressAnalysisUI();
    } catch (err) {
      toast(`解析附件失败：${err.message}`, "error");
    }
  }

  function renderExpressAnalysisUI() {
    const data = state.express.analysis;
    const listEl = $("express-attachments-list");
    const wtFilesEl = $("express-wt-files");
    const mutFilesEl = $("express-mut-files");
    const autoEl = $("express-autogenome-bar");
    const fqBarEl = $("express-fastq-bar");
    const sampleEl = $("express-sample-bar");
    const noticeEl = $("express-notices");
    const clearBtn = $("btn-express-clear");

    const emptyWtHtml = isEn()
      ? `<span class="muted" style="font-size:12px;">Click the button on the right and Ctrl-select WT paired-end <code>_1</code> &amp; <code>_2</code> files (zero-copy, instant 0.1 s mount)</span>`
      : `<span class="muted" style="font-size:12px;">点击右侧按钮，在弹窗中按住 Ctrl 框选野生型的 <code>_1</code> 与 <code>_2</code> 文件（免复制、0.1 秒加载）</span>`;
    const emptyMutHtml = isEn()
      ? `<span class="muted" style="font-size:12px;">Click the button on the right and Ctrl-select F2 Mutant Bulk <code>_1</code> &amp; <code>_2</code> files (zero-copy, instant 0.1 s mount)</span>`
      : `<span class="muted" style="font-size:12px;">点击右侧按钮，在弹窗中按住 Ctrl 框选 F2 突变混池的 <code>_1</code> 与 <code>_2</code> 文件（免复制、0.1 秒加载）</span>`;

    if (!hasAnyExpressFiles() || !data) {
      wtFilesEl.innerHTML = emptyWtHtml;
      mutFilesEl.innerHTML = emptyMutHtml;
      listEl.classList.add("hidden");
      listEl.innerHTML = "";
      autoEl.classList.add("hidden");
      fqBarEl.classList.add("hidden");
      sampleEl.classList.add("hidden");
      noticeEl.classList.add("hidden");
      noticeEl.innerHTML = "";
      clearBtn.classList.add("hidden");
      syncExpressSendButton();
      return;
    }

    clearBtn.classList.remove("hidden");
    const isFastq = data.input_kind === "fastq";

    // 1. 分别渲染「🟢 野生型卡槽」、「🟠 F2 突变池卡槽」和「通用合并 VCF/注释」附件胶囊
    const atts = data.attachments || [];
    const renderChip = (a) => `
      <div class="mail-att-chip role-${escapeHtml(a.role)}" title="${escapeHtml(a.path)}">
        <span class="mail-att-role">${escapeHtml(a.role_label)}</span>
        <span class="mail-att-name">${escapeHtml(a.name)}</span>
        <span class="mail-att-size">${formatBytes(a.size_bytes)}</span>
        <button type="button" class="mail-att-del" data-att-path="${escapeHtml(a.path)}" title="移除此附件">×</button>
      </div>`;

    const wtAtts = atts.filter((a) => a.group === "wt");
    const mutAtts = atts.filter((a) => a.group === "mut");
    const commonAtts = atts.filter((a) => a.group !== "wt" && a.group !== "mut");

    wtFilesEl.innerHTML = wtAtts.length ? wtAtts.map(renderChip).join("") : emptyWtHtml;
    mutFilesEl.innerHTML = mutAtts.length ? mutAtts.map(renderChip).join("") : emptyMutHtml;
    listEl.classList.toggle("hidden", !commonAtts.length);
    listEl.innerHTML = commonAtts.map(renderChip).join("");

    $("express-dropzone").querySelectorAll(".mail-att-del").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const targetPath = (btn.dataset.attPath || "").toLowerCase();
        state.express.paths = state.express.paths.filter((p) => p.toLowerCase() !== targetPath);
        state.express.wtPaths = state.express.wtPaths.filter((p) => p.toLowerCase() !== targetPath);
        state.express.mutPaths = state.express.mutPaths.filter((p) => p.toLowerCase() !== targetPath);
        await analyzeExpressAttachmentsUI();
      });
    });

    // 2. Clean / Raw Data (FASTQ) 专属极简控制条（跳 fastp 开关 + 一键切换本机已就绪参考基因组）
    const hasManualFasta = atts.some((a) => a.role === "fasta");
    if (isFastq) {
      fqBarEl.classList.remove("hidden");
      $("express-skip-fastp").checked = state.express.skipFastp;
      const pillsEl = $("express-fq-genome-pills");
      const rgs = data.ready_genomes || [];
      const curAuto = data.auto_genome;
      const allOpts = [];
      if (curAuto && !rgs.some((g) => g.id === curAuto.id)) allOpts.push(curAuto);
      rgs.forEach((g) => allOpts.push(g));

      if (hasManualFasta) {
        const mf = atts.find((a) => a.role === "fasta");
        pillsEl.innerHTML = `<span class="badge ok">✓ 已使用您附带的 ${escapeHtml(mf.name)}</span>`;
      } else if (allOpts.length) {
        pillsEl.innerHTML =
          allOpts
            .map((g) => {
              const active = state.express.selectedGenomeId === g.id;
              return `<button type="button" class="genome-quick-chip ${active ? "ready active-fqg" : ""}" data-fqg-id="${escapeHtml(g.id)}">${active ? "✓ " : ""}${escapeHtml(g.name)}</button>`;
            })
            .join("") +
          `<button type="button" class="genome-quick-chip more" id="btn-express-fq-open-hub">＋ 更多基因组…</button>`;
        pillsEl.querySelectorAll("[data-fqg-id]").forEach((btn) => {
          btn.addEventListener("click", () => {
            state.express.selectedGenomeId = btn.dataset.fqgId;
            state.express.useAutoGenome = true;
            renderExpressAnalysisUI();
          });
        });
        const moreBtn = $("btn-express-fq-open-hub");
        if (moreBtn) moreBtn.addEventListener("click", () => openGenomeHubModal("upstream"));
      } else {
        pillsEl.innerHTML = `<button type="button" class="genome-quick-chip more" id="btn-express-fq-open-hub">点击从基因组库一键下载参考基因组 →</button>`;
        const moreBtn = $("btn-express-fq-open-hub");
        if (moreBtn) moreBtn.addEventListener("click", () => openGenomeHubModal("upstream"));
      }
      autoEl.classList.add("hidden");
    } else {
      fqBarEl.classList.add("hidden");
      if (data.auto_genome) {
        autoEl.classList.remove("hidden");
        const ag = data.auto_genome;
        if (state.express.useAutoGenome) {
          $("express-autogenome-text").innerHTML = `✨ 已按染色体自动配对本机参考基因组与注释：<strong>${escapeHtml(ag.name)}</strong>${ag.gff_path ? "（含 GFF3 候选基因注释与引物支持）" : ""}`;
          $("btn-express-toggle-autogenome").textContent = "不使用自动匹配";
        } else {
          $("express-autogenome-text").innerHTML = `已暂停自动配对（${escapeHtml(ag.name)}）— 将仅使用您手动添加的附件`;
          $("btn-express-toggle-autogenome").textContent = "恢复自动配对";
        }
      } else {
        autoEl.classList.add("hidden");
      }
    }

    // 3. 智能样本配对条（同时支持 VCF 样本列 与 FASTQ 双端样本对！）
    const rec = data.recommendation;
    if (isFastq && data.fastq_analysis && (data.fastq_analysis.pairs || []).length >= 2 && rec) {
      sampleEl.classList.remove("hidden");
      const pairs = data.fastq_analysis.pairs;
      const optHtml = pairs
        .map((p, idx) => `<option value="${idx}">${escapeHtml(p.sample)} (R1+R2)</option>`)
        .join("");
      $("express-sample1").innerHTML = optHtml;
      $("express-sample2").innerHTML = optHtml;
      $("express-sample1").value = String(state.express.sample1Index);
      $("express-sample2").value = String(state.express.sample2Index);
      $("express-s1-tag").textContent = rec.mode === "mutmap_plus" ? "野生型混池" : "野生型对照";
      $("express-s2-tag").textContent = rec.mode === "compare" ? "待测材料" : "突变体混池";
      $("express-sample-reason").textContent = rec.sample_reason || "";
    } else {
      const vi = data.vcf_inspect;
      if (vi && rec && (vi.samples || []).length >= 2 && rec.compare_input_mode !== "two_vcf") {
        sampleEl.classList.remove("hidden");
        const samples = vi.samples;
        const optHtml = samples.map((s, idx) => `<option value="${idx}">${escapeHtml(s)}（第 ${idx + 1} 列）</option>`).join("");
        $("express-sample1").innerHTML = optHtml;
        $("express-sample2").innerHTML = optHtml;
        $("express-sample1").value = String(state.express.sample1Index);
        $("express-sample2").value = String(state.express.sample2Index);
        $("express-s1-tag").textContent = rec.mode === "mutmap_plus" ? "野生型混池" : "野生型对照";
        $("express-s2-tag").textContent = rec.mode === "compare" ? "待测材料" : "突变体混池";
        $("express-sample-reason").textContent = rec.sample_reason || "";
      } else {
        sampleEl.classList.add("hidden");
      }
    }

    // 4. 智能提示与预警
    const allNotes = [
      ...(data.warnings || []).map((w) => ({ level: "warn", text: `⚠ ${w}` })),
      ...(data.notices || []).map((n) => ({ level: n.level || "info", text: n.text })),
    ];
    if (allNotes.length) {
      noticeEl.classList.remove("hidden");
      noticeEl.innerHTML = allNotes
        .map((n) => `<div class="mail-notice-item ${escapeHtml(n.level)}">${escapeHtml(n.text)}</div>`)
        .join("");
    } else {
      noticeEl.classList.add("hidden");
      noticeEl.innerHTML = "";
    }

    syncExpressSendButton();
  }

  function resolveExpressFastqGenome() {
    const data = state.express.analysis;
    if (!data) return { ref_path: null, gff_path: null };
    const manualFa = (data.attachments || []).find((a) => a.role === "fasta")?.path || null;
    const manualGff = (data.attachments || []).find((a) => a.role === "gff")?.path || null;
    if (manualFa) return { ref_path: manualFa, gff_path: manualGff };
    const rgs = data.ready_genomes || [];
    const picked =
      rgs.find((g) => g.id === state.express.selectedGenomeId) ||
      (data.auto_genome && data.auto_genome.id === state.express.selectedGenomeId ? data.auto_genome : null) ||
      data.auto_genome ||
      rgs[0] ||
      null;
    return {
      ref_path: picked?.ref_path || null,
      gff_path: manualGff || picked?.gff_path || null,
    };
  }

  function syncExpressSendButton() {
    const btn = $("btn-express-send");
    const txt = $("btn-express-send-text");
    const setupWslBtn = $("btn-express-setup-wsl");
    const data = state.express.analysis;
    const rec = data?.recommendation;

    setupWslBtn.classList.add("hidden");

    if (!data || !rec) {
      btn.disabled = true;
      txt.textContent = t("请先添加 VCF 或 Clean/Raw FASTQ 附件", "Attach VCF or Clean/Raw FASTQ First");
      return;
    }

    if (data.input_kind === "fastq") {
      const pairs = data.fastq_analysis?.pairs || [];
      const gSel = resolveExpressFastqGenome();
      if (pairs.length < 2 || state.express.sample1Index === state.express.sample2Index) {
        btn.disabled = true;
        txt.textContent = t("请配齐 2 组双端样本（野生型 + 突变体）", "Select Both Paired-End Samples (WT + Mutant Bulk)");
        return;
      }
      if (!gSel.ref_path) {
        btn.disabled = true;
        txt.textContent = t("请选择或拖入配套参考基因组 FASTA", "Select or Drop Matching Reference FASTA");
        return;
      }
      const wslReady = Boolean(state.upstreamEnv?.can_run_wsl);
      if (!wslReady) {
        btn.disabled = true;
        txt.textContent = t("请先点击左侧按钮一键配置本机环境", "Click Left Button to Auto-Setup WSL2 First");
        setupWslBtn.classList.remove("hidden");
        return;
      }
      btn.disabled = false;
      const tag = state.express.skipFastp ? "Clean Data" : "Raw Data";
      const mLbl = rec.mode === "mutmap_plus" ? "MutMap+" : rec.mode === "compare" ? t("材料对比", "Compare") : "MutMap";
      txt.textContent = t(`发送并一键出图 (${tag} → VCF → ${mLbl})`, `Send & Run E2E (${tag} → VCF → ${mLbl})`);
      return;
    }

    if (!data.ready) {
      btn.disabled = true;
      txt.textContent = t("请检查上方附件提示", "Check Attachment Notice Above");
      return;
    }
    const needTwoCols = rec.mode !== "compare" || rec.compare_input_mode === "joint_vcf";
    if (needTwoCols && (data.vcf_inspect?.n_samples || 0) >= 2 && state.express.sample1Index === state.express.sample2Index) {
      btn.disabled = true;
      txt.textContent = t("野生型与突变体不能选同一列", "WT & Mutant Cannot Use Same Column");
      return;
    }
    btn.disabled = false;
    const modeTitle =
      rec.mode === "mutmap_plus"
        ? t("发送并一键定位 (MutMap+)", "Send & Map (MutMap+)")
        : rec.mode === "compare"
          ? t("发送并一键对比变异与基因", "Send & Compare Variants")
          : t("发送并一键 MutMap 定位克隆", "Send & Run MutMap Cloning");
    txt.textContent = modeTitle;
  }

  async function sendExpressJob() {
    const data = state.express.analysis;
    const rec = data?.recommendation;
    if (!data || !rec) {
      toast("请先添加有效的 VCF 或双端 FASTQ 附件", "error");
      return;
    }

    const btn = $("btn-express-send");
    btn.disabled = true;

    // 分支 A：Clean Data / Raw Data (FASTQ) → 本机 WSL2 自动比对出 VCF → 无缝直出 MutMap 最终结果！
    if (data.input_kind === "fastq") {
      const pairs = data.fastq_analysis?.pairs || [];
      const p1 = pairs[state.express.sample1Index];
      const p2 = pairs[state.express.sample2Index];
      const gSel = resolveExpressFastqGenome();
      if (!p1 || !p2 || !gSel.ref_path) {
        toast("请确认已配齐 2 组双端 FASTQ 与参考基因组 FASTA", "error");
        syncExpressSendButton();
        return;
      }
      $("btn-express-send-text").textContent = "正在启动 FASTQ → VCF → MutMap 全自动分析…";
      try {
        const res = await apiFetch("/api/upstream/run-wsl", {
          method: "POST",
          body: JSON.stringify({
            name: rec.name,
            data_type: state.express.skipFastp ? "clean" : "raw",
            mode: rec.mode,
            ref_path: gSel.ref_path,
            gff_path: gSel.gff_path || null,
            sample1_r1: p1.r1,
            sample1_r2: p1.r2,
            sample2_r1: p2.r1,
            sample2_r2: p2.r2,
            run_fastp: !state.express.skipFastp,
            aligner: "minibwa",
            threads: 0,
            sort_mem: "512M",
            target_env: "wsl",
            conda_env: "mutmap",
            n_bulk: 20,
            n_wt_bulk: rec.mode === "mutmap_plus" ? 20 : null,
            include_indel: rec.mode === "compare",
            multi_method: true,
          }),
        });
        toast("已发送！本机正在全自动执行 FASTQ → 生成 VCF → MutMap 定位克隆，完成后自动出图！", "ok");
        await refreshJobList();
        await selectJob(res.job.id, true);
      } catch (err) {
        toast(err.message, "error");
      } finally {
        syncExpressSendButton();
      }
      return;
    }

    if (!data.ready) {
      toast("请先添加有效的 VCF 附件", "error");
      syncExpressSendButton();
      return;
    }

    const useAuto = state.express.useAutoGenome || !data.auto_genome;
    const finalRef = useAuto ? rec.ref_path : (data.attachments.find((a) => a.role === "fasta")?.path || null);
    const finalGff = useAuto ? rec.gff_path : (data.attachments.find((a) => a.role === "gff")?.path || null);
    const samples = data.vcf_inspect?.samples || [];

    const payload = {
      name: rec.name,
      vcf_path: rec.vcf_path,
      mode: rec.mode,
      sample1_index: state.express.sample1Index,
      sample2_index: state.express.sample2Index,
      sample1_name: samples[state.express.sample1Index] || null,
      sample2_name: samples[state.express.sample2Index] || null,
      ref_path: finalRef || null,
      gff_path: finalRef && finalGff ? finalGff : null,
      auto_params: true,
      window: "auto",
      step: "auto",
      min_depth: "auto",
      max_depth: "auto",
      min_contig_len: "auto",
      n_bulk: 20,
      n_wt_bulk: rec.mode === "mutmap_plus" ? 20 : null,
      null_method: "exact",
      include_indel: rec.mode === "compare",
      multi_method: true,
      html_report: true,
      out_format: "png",
      dpi: 200,
    };

    if (rec.mode === "compare") {
      payload.compare_input_mode = rec.compare_input_mode || "joint_vcf";
      payload.wt_vcf_path = rec.wt_vcf_path || null;
      payload.compare_min_depth = 5;
      payload.compare_min_qual = 20;
      payload.compare_min_alt_af = 0.2;
      payload.compare_zygosity = "all";
      payload.compare_diff_scope = "target_mutations";
    }

    $("btn-express-send-text").textContent = "正在发送并启动分析…";
    try {
      const res = await apiFetch("/api/jobs", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast("已发送！全自动分析启动中，完成后自动展示定位图与候选基因", "ok");
      await refreshJobList();
      await selectJob(res.job.id, true);
    } catch (err) {
      toast(err.message, "error");
    } finally {
      syncExpressSendButton();
    }
  }

  async function runExpressDemo(kind) {
    try {
      if (kind === "clean_fastq") {
        const upDemo = await apiFetch("/api/upstream/demo");
        const cd = upDemo?.clean_demo;
        if (!upDemo?.available || !cd) throw new Error("未找到内置双端 Clean Data 演示数据");
        state.express.intent = "mutmap";
        state.express.isPlus = false;
        document.querySelectorAll("#express-intent-group .mail-intent-pill").forEach((b) => {
          b.classList.toggle("active", b.dataset.expressIntent === "mutmap");
        });
        $("express-is-plus").checked = false;
        $("express-plus-wrap").classList.remove("hidden");

        state.express.wtPaths = [cd.sample1_r1, cd.sample1_r2].filter(Boolean);
        state.express.mutPaths = [cd.sample2_r1, cd.sample2_r2].filter(Boolean);
        state.express.paths = [cd.ref_path, cd.gff_path].filter(Boolean);
        await analyzeExpressAttachmentsUI();
        state.express.skipFastp = true;
        $("express-skip-fastp").checked = true;
        renderExpressAnalysisUI();
        if (!state.upstreamEnv?.can_run_wsl) {
          toast("已装好 4 个双端 Clean Data 附件！请点右下角「先一键自动配置本机环境」即可直接跑出最终定位图", "info");
          return;
        }
        await sendExpressJob();
        return;
      }

      const demoRes = await apiFetch("/api/demo");
      const demos = demoRes.demos || {};
      let d = null;
      if (kind === "rice_cloned_pheno") {
        d = demos.rice_cloned_pheno;
        state.express.intent = "compare";
        state.express.isPlus = false;
      } else if (kind === "mutmap_plus") {
        d = demos.mutmap_plus;
        state.express.intent = "mutmap";
        state.express.isPlus = true;
      } else {
        d = demos.mutmap;
        state.express.intent = "mutmap";
        state.express.isPlus = false;
      }
      if (!d) throw new Error("未找到对应官方演示数据");

      // 同步目标按钮选中态
      document.querySelectorAll("#express-intent-group .mail-intent-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.expressIntent === state.express.intent);
      });
      $("express-is-plus").checked = state.express.isPlus;
      $("express-plus-wrap").classList.toggle("hidden", state.express.intent !== "mutmap");

      // 像装好邮件附件一样装载演示 VCF + FASTA + GFF3，再自动发送！
      state.express.wtPaths = [];
      state.express.mutPaths = [];
      state.express.paths = [d.vcf_path, d.ref_path, d.gff_path].filter(Boolean);
      await analyzeExpressAttachmentsUI();
      if (d.sample1_index != null) state.express.sample1Index = d.sample1_index;
      if (d.sample2_index != null) state.express.sample2Index = d.sample2_index;
      renderExpressAnalysisUI();
      await sendExpressJob();
    } catch (err) {
      toast(`一键演示失败：${err.message}`, "error");
    }
  }

  /* ==================== 结果中心首位「🎯 一站式克隆结论」首屏渲染 ==================== */
  function bindBriefEvents() {
    $("btn-brief-open-interactive").addEventListener("click", () => {
      const isCmp = state.activeJobResults?.job?.mode === "compare";
      switchSubtab(isCmp ? "cmpgenes" : "viewer");
    });
    $("btn-brief-switch-viewer").addEventListener("click", () => switchSubtab("viewer"));
    $("btn-brief-goto-mm").addEventListener("click", () => switchSubtab("multimethod"));
    $("btn-brief-goto-pheno").addEventListener("click", () => switchSubtab("phenotype"));
    $("btn-brief-goto-allvars").addEventListener("click", () => {
      const isCmp = state.activeJobResults?.job?.mode === "compare";
      switchSubtab(isCmp ? "cmpvariants" : "candidates");
    });
    $("btn-brief-export-genes").addEventListener("click", exportBriefCandidateGenesCsv);
  }

  function exportBriefCandidateGenesCsv() {
    const res = state.activeJobResults;
    if (!res) return;
    const isCmp = res.job?.mode === "compare";
    if (isCmp && res.compare?.genes_csv_url) {
      window.location.href = res.compare.genes_csv_url;
      return;
    }
    const rows = state.briefGeneRows || [];
    if (!rows.length) {
      toast("当前暂无可导出的候选基因记录", "info");
      return;
    }
    const header = ["Rank", "Gene", "Chrom", "Top_Pos", "Max_Impact", "Top_Effect", "HGVS", "Signal", "Cloned_Phenotype", "Variants_In_Gene"];
    const esc = (x) => `"${String(x ?? "").replace(/"/g, '""')}"`;
    const lines = [
      header.map(esc).join(","),
      ...rows.map((g, i) =>
        [i + 1, g.gene_label, g.chrom, g.top_pos, g.max_impact, g.top_effect, g.hgvs, g.signal_text, g.pheno_text, g.n_variants]
          .map(esc)
          .join(",")
      ),
    ];
    const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${res.job?.name || "mutmap"}_candidate_genes.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function renderBriefTab(res) {
    const job = res.job || {};
    const isCmp = job.mode === "compare";
    const plots = res.plots || [];
    const regions = res.candidate_regions || [];
    const variants = res.candidate_variants || [];
    const mm = res.multi_method || null;
    const ph = res.phenotype || null;

    // 建立克隆表型快速查找映射（按基因名/编号小写索引，优先拉取全量前 100 条命中）
    const phenoMap = new Map();
    const putPh = (h) => {
      [h.symbol, h.gene_id, h.locus_id, h.msu_id, h.rap_id].forEach((k) => {
        if (k) {
          const low = String(k).toLowerCase();
          if (!phenoMap.has(low)) phenoMap.set(low, h);
        }
      });
    };
    if (ph && Array.isArray(ph.top_highlights)) {
      ph.top_highlights.forEach(putPh);
    }
    if (ph && (ph.kpi?.n_correlated_variants || 0) > 0) {
      try {
        const phAll = await apiFetch(`/api/jobs/${encodeURIComponent(job.id)}/phenotype/correlations?page=1&page_size=100`);
        (phAll.items || []).forEach((r) => {
          putPh({
            ...r,
            best_tier: r.correlation_tier,
            best_score: r.correlation_score,
          });
        });
      } catch {}
    }

    // 1. 挑选最适合首屏展示的高清主图（兼容 filename / name 字段）
    const plotName = (p) => String(p?.filename || p?.name || "");
    let heroPlot = null;
    if (isCmp) {
      heroPlot =
        plots.find((p) => /compare_chrom|compare_overview/i.test(plotName(p))) ||
        plots.find((p) => /genotype_phenotype/i.test(plotName(p))) ||
        plots[0] ||
        null;
    } else {
      heroPlot =
        plots.find((p) => /snp_index_manhattan/i.test(plotName(p))) ||
        plots.find((p) => /snp_index|mutmap/i.test(plotName(p)) && !/multi_method/i.test(plotName(p))) ||
        plots.find((p) => /multi_method/i.test(plotName(p))) ||
        plots[0] ||
        null;
    }

    const heroFile = heroPlot ? plotName(heroPlot) : "";
    $("brief-plot-title").textContent = isCmp
      ? t("1. 全染色体差异突变与碱基替换谱总览图", "1. Genome-Wide Differential Variant & Substitution Overview")
      : job.mode === "mutmap_plus"
        ? t("1. 全基因组 ΔSNP-index 定位图（MutMap+）", "1. Genome-Wide ΔSNP-index Mapping Plot (MutMap+)")
        : t("1. 全基因组 SNP-index 定位图（MutMap）", "1. Genome-Wide SNP-index Mapping Plot (MutMap)");
    $("brief-plot-desc").textContent = heroPlot
      ? t(
          `高清出版图（${heroFile}）— 点击图片即可全屏放大检查，右上角一键下载原图`,
          `Publication figure (${heroFile}) — click to zoom full-screen or download high-res original`
        )
      : t("暂无静态定位图，请点击右侧打开交互式缩放图谱", "No static plot available — open Interactive Viewer on the right");

    if (heroPlot) {
      $("brief-plot-stage").innerHTML = `<img id="brief-hero-img" src="${escapeHtml(heroPlot.url)}" alt="${escapeHtml(heroFile)}" />`;
      $("brief-hero-img").addEventListener("click", () => openLightbox(heroPlot.url, heroFile));
      $("btn-brief-download-plot").href = heroPlot.url;
      $("btn-brief-download-plot").classList.remove("hidden");
    } else {
      $("brief-plot-stage").innerHTML = `<div class="brief-empty-note">${escapeHtml(
        t("未生成静态图片预览，可直接点击右上角打开交互式图谱查看。", "No static preview generated — open Interactive Viewer above.")
      )}</div>`;
      $("btn-brief-download-plot").classList.add("hidden");
    }
    $("btn-brief-switch-viewer").classList.toggle("hidden", isCmp || !res.report_url);
    $("btn-brief-open-interactive").textContent = isCmp
      ? t("🧬 全部突变基因全表", "🧬 Full Mutated Gene Table")
      : t("🔍 打开交互缩放图谱", "🔍 Interactive Viewer");

    // 2. 预测定位区间卡片（BSA 专属）
    const regionsCard = $("brief-regions-card");
    if (isCmp) {
      regionsCard.classList.add("hidden");
    } else {
      regionsCard.classList.remove("hidden");
      const consensusList = mm?.consensus_regions || [];
      const regGrid = $("brief-regions-grid");
      if (!regions.length) {
        regGrid.innerHTML = `<div class="brief-empty-note" style="grid-column:1/-1;">${escapeHtml(
          t(
            "本次未检出超过 p95 阈值的显著峰区。您可以打开「交互式缩放图谱」或「染色体 SNP 系数表」检查全基因组最高峰位点，或调整混池深度/滑窗后重跑。",
            "No significant peak interval exceeded p95. Open Interactive Viewer or Chrom SNP-index to inspect genome-wide peaks or adjust window/depth filters."
          )
        )}</div>`;
      } else {
        regGrid.innerHTML = regions
          .slice(0, 8)
          .map((r, i) => {
            const chr = r.CHROM || r.chrom || "";
            const st = Number(r.START ?? r.start ?? 0);
            const ed = Number(r.END ?? r.end ?? 0);
            const spanKb = Math.max(1, Math.round((ed - st) / 1000));
            const spanTxt = spanKb >= 1000 ? `${(spanKb / 1000).toFixed(2)} Mb` : `${spanKb} kb`;
            const sig = String(r.SIGNIFICANCE || r.significance || "p95");
            const is99 = sig.toLowerCase().includes("99");
            const peak = r.PEAK_SNPINDEX ?? r.PEAK_DELTA_SNPINDEX ?? r.PEAK_VALUE ?? r.peak_value ?? r.MAX_SNP_INDEX ?? "—";
            const nVar = r.N_P95_SNPS ?? r.N_P99_SNPS ?? r.N_VARIANTS ?? r.n_variants ?? r.N_SNPS ?? "—";
            const hit3 = consensusList.some((c) => {
              const cChr = c.CHROM ?? c.chrom ?? "";
              const cSt = Number(c.START ?? c.start ?? 0);
              const cEd = Number(c.END ?? c.end ?? 0);
              const cN = Number(c.N_METHODS ?? c.n_methods ?? 3);
              return cN >= 3 && String(cChr) === String(chr) && !(cEd < st || cSt > ed);
            });
            return `
              <button type="button" class="brief-region-card ${is99 ? "p99" : ""}" data-breg-idx="${i}">
                <div class="brief-region-head">
                  <span class="brief-region-coord">${escapeHtml(chr)}: ${(st / 1e6).toFixed(2)}–${(ed / 1e6).toFixed(2)} Mb</span>
                  <span class="badge ${is99 ? "high" : "moderate"}">${escapeHtml(sig)}</span>
                </div>
                <div class="brief-region-metrics">
                  <span>${t("宽度", "Span")} <strong>${spanTxt}</strong></span>
                  <span>${t("峰值", "Peak")} <strong>${escapeHtml(peak)}</strong></span>
                  <span>${t("显著位点", "Sig. Sites")} <strong>${escapeHtml(nVar)}</strong></span>
                  ${hit3 ? `<span class="badge ok" style="font-size:10.5px;">${t("✓ 三算法共识", "✓ 3/3 Consensus")}</span>` : ""}
                </div>
              </button>`;
          })
          .join("");
        regGrid.querySelectorAll(".brief-region-card").forEach((card) => {
          card.addEventListener("click", () => {
            const r = regions[parseInt(card.dataset.bregIdx, 10)];
            if (!r) return;
            state.regionFilter = {
              chrom: r.CHROM || r.chrom,
              start: Number(r.START ?? r.start ?? 0),
              end: Number(r.END ?? r.end ?? 0),
            };
            $("region-filter-text").textContent = t(
              `已锁定定位区间：${state.regionFilter.chrom}:${(state.regionFilter.start / 1e6).toFixed(2)}–${(state.regionFilter.end / 1e6).toFixed(2)} Mb`,
              `Locked Interval: ${state.regionFilter.chrom}:${(state.regionFilter.start / 1e6).toFixed(2)}–${(state.regionFilter.end / 1e6).toFixed(2)} Mb`
            );
            $("region-filter-chip").classList.remove("hidden");
            renderCandidateVariantsTable();
            switchSubtab("candidates");
          });
        });
      }
    }

    // 3. 候选突变基因列表（BSA 聚合 candidate_variants；Compare 直接读 Top 25 突变基因）
    const tbody = $("brief-genes-table").querySelector("tbody");
    const emptyNote = $("brief-genes-empty");
    const wrapEl = $("brief-genes-table-wrap");
    const impOrder = { HIGH: 0, MODERATE: 1, LOW: 2, MODIFIER: 3, "": 4 };

    let geneRows = [];
    if (isCmp) {
      $("brief-genes-title").textContent = t("2. 优先受累突变基因列表（Top 25）", "2. Prioritized Mutated Genes (Top 25)");
      try {
        const gData = await apiFetch(`/api/jobs/${encodeURIComponent(job.id)}/compare/genes?page=1&page_size=25&sort_by=impact`);
        geneRows = (gData.items || []).map((g) => {
          const phHit =
            phenoMap.get(String(g.gene_name || "").toLowerCase()) ||
            phenoMap.get(String(g.gene_id || "").toLowerCase()) ||
            null;
          const catLbl = phHit ? trLabel(phHit.primary_category_id || phHit.primary_category, phHit.primary_category_zh) : "";
          return {
            gene_label: g.gene_name && g.gene_name !== g.gene_id ? `${g.gene_name} (${g.gene_id})` : g.gene_id || g.gene_name,
            gene_symbol: g.gene_name || g.gene_id,
            chrom: g.chrom,
            top_pos: g.top_pos,
            top_ref: g.top_ref,
            top_alt: g.top_alt,
            max_impact: g.max_impact || "MODIFIER",
            top_effect: isEn() ? (g.top_effect || g.top_effect_zh || "—") : (g.top_effect_zh || g.top_effect || "—"),
            hgvs: g.top_hgvs || `${g.top_ref}>${g.top_alt}`,
            signal_text: t(`总 ${g.n_total} 突变 · 纯合 ${g.n_hom}`, `${g.n_total} mut · ${g.n_hom} hom`),
            n_variants: g.n_total,
            pheno_hit: phHit,
            pheno_text: phHit ? `${catLbl} · ${phHit.phenotype_summary}` : (g.gene_desc || "—"),
          };
        });
      } catch {
        geneRows = [];
      }
    } else {
      $("brief-genes-title").textContent = t("3. 定位区间核心候选突变基因列表", "3. Prioritized Candidate Genes in Mapped Intervals");
      // 将 candidate_variants 按基因去重聚合，优先排序定位区间内 + 克隆表型匹配 + 高影响基因
      const cleanPhDesc = (txt) => (isEn() ? String(txt || "").replace(/性状关键词[：:]/g, "Keywords:") : String(txt || ""));
      const isInMappedRegion = (chr, pos) =>
        regions.some(
          (r) =>
            String(r.CHROM || r.chrom || "") === String(chr) &&
            pos >= Number(r.START ?? r.start ?? 0) &&
            pos <= Number(r.END ?? r.end ?? 0)
        );
      const byGene = new Map();
      variants.forEach((v) => {
        const rawG = String(v.GENE || v.GENE_ID || "").trim();
        const isIntergenic = !rawG || rawG === "." || rawG === "-" || /intergenic/i.test(rawG);
        if (isIntergenic) return;
        const imp = String(v.IMPACT || v.impact || "MODIFIER").toUpperCase();
        const idxVal = parseFloat(v.SNPINDEX ?? v.DELTA_SNPINDEX ?? v.SNP_INDEX ?? v.DELTA_SNP_INDEX ?? v.snp_index ?? "0");
        const eff = v.EFFECT || v.effect || "—";
        const hgvs = v.HGVS_P || v.HGVS_C || `${v.REF || ""}>${v.ALT || ""}`;
        const vChr = v.CHROM || v.chrom || "";
        const vPos = Number(v.POSI ?? v.POS ?? 0);
        const cur = byGene.get(rawG);
        if (!cur) {
          byGene.set(rawG, {
            gene_label: rawG,
            gene_symbol: rawG,
            chrom: vChr,
            top_pos: vPos,
            top_ref: v.REF || "",
            top_alt: v.ALT || "",
            max_impact: imp,
            top_effect: eff,
            hgvs,
            max_idx: isNaN(idxVal) ? 0 : idxVal,
            sig: v.SIGNIFICANCE || v.significance || "",
            in_region: isInMappedRegion(vChr, vPos),
            n_variants: 1,
          });
        } else {
          cur.n_variants += 1;
          if (isInMappedRegion(vChr, vPos)) cur.in_region = true;
          const better =
            (impOrder[imp] ?? 9) < (impOrder[cur.max_impact] ?? 9) ||
            ((impOrder[imp] ?? 9) === (impOrder[cur.max_impact] ?? 9) && Math.abs(idxVal) > Math.abs(cur.max_idx));
          if (better) {
            cur.max_impact = imp;
            cur.top_effect = eff;
            cur.hgvs = hgvs;
            cur.top_pos = vPos;
            cur.top_ref = v.REF || "";
            cur.top_alt = v.ALT || "";
            cur.max_idx = isNaN(idxVal) ? cur.max_idx : idxVal;
            cur.sig = v.SIGNIFICANCE || v.significance || cur.sig;
          }
        }
      });

      geneRows = Array.from(byGene.values())
        .map((g) => {
          const phHit = phenoMap.get(g.gene_symbol.toLowerCase()) || null;
          const catLbl = phHit ? trLabel(phHit.primary_category_id || phHit.primary_category, phHit.primary_category_zh) : "";
          const symExtra = phHit && phHit.symbol && phHit.symbol.toLowerCase() !== g.gene_symbol.toLowerCase()
            ? ` (${phHit.symbol})`
            : "";
          return {
            ...g,
            gene_label: `${g.gene_symbol}${symExtra}`,
            ph_score: phHit ? Number(phHit.best_score || phHit.correlation_score || 0) : 0,
            signal_text: t(
              `${g.sig ? `${g.sig} · ` : ""}SNP-index ${Number(g.max_idx).toFixed(3)}（共 ${g.n_variants} 个位点）`,
              `${g.sig ? `${g.sig} · ` : ""}SNP-index ${Number(g.max_idx).toFixed(3)} (${g.n_variants} ${g.n_variants === 1 ? "site" : "sites"})`
            ),
            pheno_hit: phHit,
            pheno_text: phHit
              ? `${catLbl} · ${cleanPhDesc(phHit.phenotype_summary)}`
              : t("未命中内置克隆库（可在表型页查看或导入自定义库）", "Not in built-in cloned-gene KB (import custom CSV in Phenotype tab)"),
          };
        })
        .sort((a, b) => {
          // 1. 位于显著定位区间内优先；2. HIGH/MODERATE 编码突变优先；3. 五物种克隆表型高分优先；4. SNP-index 峰值优先
          if (a.in_region !== b.in_region) return a.in_region ? -1 : 1;
          const aCoding = a.max_impact === "HIGH" || a.max_impact === "MODERATE" ? 0 : 1;
          const bCoding = b.max_impact === "HIGH" || b.max_impact === "MODERATE" ? 0 : 1;
          if (aCoding !== bCoding) return aCoding - bCoding;
          if (b.ph_score !== a.ph_score) return b.ph_score - a.ph_score;
          const dImp = (impOrder[a.max_impact] ?? 9) - (impOrder[b.max_impact] ?? 9);
          if (dImp !== 0) return dImp;
          return Math.abs(b.max_idx) - Math.abs(a.max_idx);
        })
        .slice(0, 30);
    }

    state.briefGeneRows = geneRows;

    // 渲染一句话白话结论横幅
    if (isCmp) {
      const kpi = res.compare?.kpi || {};
      const topPh = ph?.top_candidate;
      $("brief-verdict-title").textContent = t(
        `已完成全基因组差异分析：共发现 ${(kpi.n_mutated_genes ?? 0).toLocaleString()} 个突变基因（其中 ${(kpi.n_coding_genes ?? 0).toLocaleString()} 个含编码区 HIGH/MODERATE 突变）`,
        `Genome-wide comparison complete: ${(kpi.n_mutated_genes ?? 0).toLocaleString()} mutated genes (${(kpi.n_coding_genes ?? 0).toLocaleString()} with HIGH/MODERATE coding mutations)`
      );
      $("brief-verdict-sub").textContent = topPh
        ? t(
            `五物种克隆基因库命中 ${ph?.kpi?.n_cloned_genes ?? 0} 个已克隆功能基因；最高优先靶点为 ${topPh.symbol}（${topPh.best_tier} 级 ${topPh.best_score} 分 · ${topPh.primary_category_zh}）。`,
            `5-species KB matched ${ph?.kpi?.n_cloned_genes ?? 0} cloned genes; top prioritized target: ${topPh.symbol} (Tier ${topPh.best_tier}, Score ${topPh.best_score} · ${trLabel(topPh.primary_category_id || topPh.primary_category, topPh.primary_category_zh)}).`
          )
        : t(
            `共检出 ${(kpi.n_variants ?? 0).toLocaleString()} 个差异位点，可在下方候选基因表一键设计 Sanger / KASP / CAPS 验证引物。`,
            `${(kpi.n_variants ?? 0).toLocaleString()} differential variants called — click any gene below to design Sanger / KASP / CAPS validation primers.`
          );
    } else {
      if (regions.length > 0) {
        const r0 = regions[0];
        const chr0 = r0.CHROM || r0.chrom || "";
        const st0 = (Number(r0.START ?? r0.start ?? 0) / 1e6).toFixed(2);
        const ed0 = (Number(r0.END ?? r0.end ?? 0) / 1e6).toFixed(2);
        const pk0 = r0.PEAK_SNPINDEX ?? r0.PEAK_DELTA_SNPINDEX ?? r0.PEAK_VALUE ?? r0.peak_value ?? "—";
        const sig0 = r0.SIGNIFICANCE || r0.significance || "p95";
        const codingGenes = geneRows.filter((g) => g.max_impact === "HIGH" || g.max_impact === "MODERATE");
        const topNames = (codingGenes.length ? codingGenes : geneRows)
          .slice(0, 4)
          .map((g) => g.gene_label)
          .join(isEn() ? ", " : "、");
        $("brief-verdict-title").textContent = t(
          `已锁定 ${regions.length} 个显著定位区间（首选 ${chr0}: ${st0}–${ed0} Mb，峰值 ${pk0}，${sig0}）`,
          `Pinpointed ${regions.length} significant mapping ${regions.length === 1 ? "interval" : "intervals"} (Top: ${chr0}: ${st0}–${ed0} Mb, Peak ${pk0}, ${sig0})`
        );
        $("brief-verdict-sub").textContent = geneRows.length
          ? t(
              `定位区间内共梳理出 ${geneRows.length} 个候选基因（含 ${codingGenes.length} 个 HIGH/MODERATE 编码突变基因${topNames ? `：${topNames}` : ""}），下方可直接一键设计引物！`,
              `Prioritized ${geneRows.length} candidate genes inside mapped intervals (${codingGenes.length} with HIGH/MODERATE coding mutations${topNames ? `: ${topNames}` : ""}) — click any gene below for 1-click primer design.`
            )
          : t(
              `本次未附带 GFF3 基因注释（或区间内均为基因间区），共检出 ${variants.length} 个区间候选位点；附带 FASTA + GFF3 重跑即可直接列出具体候选基因名。`,
              `No GFF3 annotation attached (or intergenic variants only); ${variants.length} interval candidate sites called. Attach FASTA + GFF3 to annotate coding genes.`
            );
      } else {
        $("brief-verdict-title").textContent = t(
          "全基因组 SNP-index 图谱与全染色体统计表已生成（未检出超过 p95 的尖锐峰区）",
          "Genome-wide SNP-index plot & chromosome statistics generated (no sharp peak above p95)"
        );
        $("brief-verdict-sub").textContent = t(
          "建议点击「打开交互缩放图谱」或「染色体 SNP 系数表」查看最高峰区域与位点详情。",
          "Open Interactive Viewer or Chrom SNP-index to inspect peak regions and individual variant scores."
        );
      }
    }

    // 渲染候选基因表格
    if (!geneRows.length) {
      wrapEl.classList.add("hidden");
      emptyNote.classList.remove("hidden");
      emptyNote.innerHTML = isCmp
        ? escapeHtml(
            t(
              "当前对比结果暂无带基因注释的受累基因。请确认已附带与 VCF 染色体一致的参考基因组 FASTA 与 GFF3 文件。",
              "No annotated mutated genes found. Ensure matching reference FASTA and GFF3 files were provided."
            )
          )
        : t(
            `当前定位区间暂未注释到基因本体（已检出 <strong>${variants.length}</strong> 个候选位点）。若您只拖入了 VCF，可从顶部「基因组库」一键选用对应作物的参考基因组和 GFF3，即可立即输出完整候选基因列表！`,
            `No gene-body variants annotated inside mapped intervals (<strong>${variants.length}</strong> candidate sites found). Attach matching FASTA + GFF3 from Genomes Hub to generate the full candidate gene list.`
          );
      return;
    }

    emptyNote.classList.add("hidden");
    wrapEl.classList.remove("hidden");
    tbody.innerHTML = geneRows
      .map((g, idx) => {
        const rankCls = idx === 0 ? "top1" : idx === 1 ? "top2" : idx === 2 ? "top3" : "";
        const impLow = String(g.max_impact || "modifier").toLowerCase();
        const phBadge = g.pheno_hit
          ? `<div style="margin-bottom:3px;"><span class="tier-badge tier-${escapeHtml(String(g.pheno_hit.best_tier || "b").toLowerCase())}" style="padding:1px 7px;font-size:10.5px;">${escapeHtml(t(`${g.pheno_hit.best_tier} 级`, `Tier ${g.pheno_hit.best_tier}`))}</span> <span class="ph-sp-badge sp-${escapeHtml(g.pheno_hit.species || "rice")}">${escapeHtml(spLabel(g.pheno_hit.species || "rice", g.pheno_hit.species_zh || "水稻"))}</span> <span class="mini-tag crop-tag">${escapeHtml(trLabel(g.pheno_hit.primary_category_id || g.pheno_hit.primary_category, g.pheno_hit.primary_category_zh))}</span></div>`
          : "";
        return `
          <tr>
            <td><span class="brief-rank-pill ${rankCls}">#${idx + 1}</span></td>
            <td>
              <div class="cmp-gene-cell">
                <strong>${escapeHtml(g.gene_label)}</strong>
                <span>${escapeHtml(g.chrom)}:${Number(g.top_pos || 0).toLocaleString()}</span>
              </div>
            </td>
            <td>
              <span class="badge ${escapeHtml(impLow)}">${escapeHtml(g.max_impact)}</span>
              <div style="font-size:11.5px;margin-top:3px;">${escapeHtml(g.top_effect)}</div>
            </td>
            <td style="font-family:var(--mono);font-size:11.5px;">${escapeHtml(g.hgvs)}</td>
            <td style="font-size:12px;">${escapeHtml(g.signal_text)}</td>
            <td>
              <div class="ph-pheno-cell">
                ${phBadge}
                <span>${escapeHtml(g.pheno_text)}</span>
              </div>
            </td>
            <td>
              <button type="button" class="btn-table-action brief-primer-btn" data-bg-idx="${idx}">${t("设计引物 →", "Primers →")}</button>
            </td>
          </tr>`;
      })
      .join("");

    tbody.querySelectorAll(".brief-primer-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = geneRows[parseInt(btn.dataset.bgIdx, 10)];
        if (!g) return;
        openPrimerDesignerForVariant({
          CHROM: g.chrom,
          POSI: g.top_pos,
          REF: g.top_ref,
          ALT: g.top_alt,
          GENE: g.gene_symbol,
          EFFECT: g.top_effect,
        });
      });
    });
  }

  /* ==================== 本机硬件配置自动体检与运行建议 ==================== */
  function openHardwareModal() {
    $("hw-backdrop").classList.remove("hidden");
    $("hw-modal").classList.remove("hidden");
  }

  function closeHardwareModal() {
    $("hw-backdrop").classList.add("hidden");
    $("hw-modal").classList.add("hidden");
  }

  function bindHardwareModalEvents() {
    $("btn-toggle-hardware").addEventListener("click", () => {
      openHardwareModal();
      if (!state.hardware) refreshHardwareReport(false);
    });
    $("btn-home-hw-detail").addEventListener("click", () => {
      openHardwareModal();
      if (!state.hardware) refreshHardwareReport(false);
    });
    $("btn-close-hw").addEventListener("click", closeHardwareModal);
    $("hw-backdrop").addEventListener("click", closeHardwareModal);
    $("btn-hw-recheck").addEventListener("click", async () => {
      await refreshHardwareReport(false);
      toast("已刷新本机内存与硬盘容量体检！", "ok");
    });
  }

  async function refreshHardwareReport(isStartup = false) {
    try {
      const hw = await apiFetch("/api/system/hardware");
      state.hardware = hw;
      renderHardwareUI(hw);

      // 若是新电脑首次打开且存在明显硬件瓶颈（内存 <16G 或最大空盘 <40G 或 C 盘极紧），温和弹出一次装前体检建议
      if (isStartup && (hw.overall_grade === "vcf_recommended" || hw.overall_grade === "warning")) {
        try {
          if (!localStorage.getItem("mutmap_studio_hw_welcomed_v1")) {
            localStorage.setItem("mutmap_studio_hw_welcomed_v1", "1");
            openHardwareModal();
          }
        } catch {
          // 忽略无痕模式 localStorage 异常
        }
      }
    } catch {
      // 忽略偶发探测失败
    }
  }

  function renderHardwareUI(hw) {
    if (!hw) return;
    const ram = hw.ram || {};
    const best = hw.best_work_drive;
    const rec = hw.recommended_params || {};
    const gradeDotCls =
      hw.overall_grade === "excellent" || hw.overall_grade === "good"
        ? "ok"
        : hw.overall_grade === "warning"
        ? "danger"
        : "warn";

    // 1. 顶部栏紧凑硬件胶囊
    const pillDot = $("hw-pill-dot");
    const pillLbl = $("hw-pill-label");
    if (pillDot) pillDot.className = `hw-dot ${gradeDotCls}`;
    if (pillLbl) {
      const drvTxt = best
        ? `${best.drive} ${best.free_gb >= 1000 ? (best.free_gb / 1024).toFixed(1) + "T" : Math.round(best.free_gb) + "G"}`
        : "";
      pillLbl.textContent = isEn()
        ? `HW · ${Math.round(ram.total_gb || 0)}G${drvTxt ? " · " + drvTxt : ""}`
        : `硬件体检 · ${Math.round(ram.total_gb || 0)}G${best ? " · " + best.drive + " 剩 " + (best.free_gb >= 1000 ? (best.free_gb / 1024).toFixed(1) + "T" : Math.round(best.free_gb) + "G") : ""}`;
    }

    const headlineTxt = isEn() ? (hw.headline_en || hw.headline || "Hardware scan complete") : (hw.headline || "本机硬件体检已完成");

    // 2. 首页开箱硬件体检条
    const strip = $("home-hw-strip");
    if (strip) {
      strip.classList.remove("hidden", "grade-ok", "grade-warn", "grade-danger");
      strip.classList.add(gradeDotCls === "ok" ? "grade-ok" : gradeDotCls === "danger" ? "grade-danger" : "grade-warn");
      $("home-hw-dot").className = `hw-dot ${gradeDotCls}`;
      $("home-hw-headline").textContent = headlineTxt;

      const metricItems = isEn()
        ? [
            `${hw.cpu_cores} CPU Cores`,
            `${ram.total_gb} GB RAM (WSL2 ~${ram.wsl_effective_gb} GB)`,
            `C: ${hw.c_drive_free_gb} GB Free`,
          ]
        : [
            `CPU ${hw.cpu_cores} 核`,
            `物理内存 ${ram.total_gb} GB（WSL2 约 ${ram.wsl_effective_gb} GB）`,
            `C 盘剩余 ${hw.c_drive_free_gb} GB`,
          ];
      if (best && !best.is_system_c) {
        metricItems.push(
          isEn()
            ? `Best Scratch ${best.drive} ${best.free_gb} GB Free`
            : `最佳数据盘 ${best.drive} 剩余 ${best.free_gb} GB`
        );
      }
      $("home-hw-metrics").innerHTML = metricItems
        .map((m) => `<span class="hw-metric-chip">${escapeHtml(m)}</span>`)
        .join("");

      const shortLabels = isEn()
        ? {
            vcf: "VCF Cloning",
            fastq_small: "Rice/Arabidopsis FASTQ",
            fastq_large: "Maize/Wheat Large Genomes",
          }
        : {
            vcf: "VCF 定位克隆",
            fastq_small: "水稻/拟南芥等 FASTQ",
            fastq_large: "玉米/小麦大基因组",
          };
      $("home-hw-caps").innerHTML = (hw.capabilities || [])
        .map((c) => {
          const stCls = c.status === "optimal" ? "ok" : c.status === "capable" ? "teal" : c.status === "limited" ? "warn" : "muted";
          const icon = c.status === "optimal" ? "✅" : c.status === "capable" ? "🟢" : c.status === "limited" ? "⚠️" : "🖥️";
          const cBadge = isEn() ? (c.badge_en || c.badge) : c.badge;
          const cSum = isEn() ? (c.summary_en || c.summary) : c.summary;
          return `<span class="hw-cap-pill ${stCls}" title="${escapeHtml(cSum)}">${icon} <strong>${escapeHtml(shortLabels[c.id] || (isEn() ? c.title_en : c.title))}</strong>${isEn() ? ": " : "："}${escapeHtml(cBadge)}</span>`;
        })
        .join("");
    }

    // 3. Raw/Clean Data 页「安装 WSL2 前硬件可行性提示条」
    const upPre = $("up-hw-precheck");
    if (upPre) {
      const fqCap = (hw.capabilities || []).find((c) => c.id === "fastq_small");
      if (fqCap) {
        const isBad = fqCap.status === "unsupported";
        const isLimited = fqCap.status === "limited";
        upPre.classList.remove("hidden", "ok", "warn", "danger");
        upPre.classList.add(isBad ? "danger" : isLimited ? "warn" : "ok");
        const bestTxt = best
          ? t(`${best.drive} 盘剩余 ${best.free_gb} GB`, `${best.drive} ${best.free_gb} GB free`)
          : t(`最大剩余 ${hw.max_drive_free_gb} GB`, `max free ${hw.max_drive_free_gb} GB`);
        const capSummary = isEn() ? (fqCap.summary_en || fqCap.summary) : fqCap.summary;
        upPre.innerHTML = `
          <div>
            <strong>${
              isBad
                ? t("⚠️ 装前硬件提示：不建议在本机跑几十 GB FASTQ", "⚠️ Pre-Flight Notice: Local Multi-10 GB FASTQ Not Recommended")
                : isLimited
                  ? t("⚠️ 装前硬件提示：本机内存/硬盘偏紧", "⚠️ Pre-Flight Notice: Tight RAM / Disk Capacity")
                  : t("✅ 硬件体检通过：适合本机一键运行水稻/拟南芥等 Clean & Raw Data", "✅ Hardware Verified: Ready for Local 1-Click Rice / Arabidopsis Clean & Raw Data")
            }</strong>
            <span> (${hw.cpu_cores} ${t("核", "cores")} · ${ram.total_gb} GB RAM / WSL2 ~${ram.wsl_effective_gb} GB · ${escapeHtml(bestTxt)}, ${t("推荐", "auto-tuned")} ${rec.threads || 8} ${t("线程", "threads")} / sort ${escapeHtml(rec.sort_mem || "512M")}) — ${escapeHtml(capSummary)}</span>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-up-open-hw">${t("详细分区报告", "Disk & HW Report")}</button>
        `;
        const b = $("btn-up-open-hw");
        if (b) b.addEventListener("click", openHardwareModal);
      }
    }

    // 4. 完整硬件体检弹窗渲染
    const sumEl = $("hw-modal-summary");
    if (sumEl) {
      sumEl.className = `hw-summary-banner ${gradeDotCls}`;
      sumEl.innerHTML = `
        <div class="hw-sum-main">
          <span class="hw-dot ${gradeDotCls}" style="width:10px;height:10px;"></span>
          <div>
            <strong>${escapeHtml(headlineTxt)}</strong>
            <div class="muted" style="font-size:12px;margin-top:3px;">
              ${
                isEn()
                  ? `OS: ${escapeHtml(hw.os)} · ${hw.cpu_cores} CPU Cores · ${ram.total_gb} GB Physical RAM (${ram.avail_gb} GB Avail, ~${ram.wsl_effective_gb} GB WSL2 Cap) · Auto-Tuned Upstream: <code>${rec.threads || 8} threads / sort ${escapeHtml(rec.sort_mem || "512M")}</code>`
                  : `系统：${escapeHtml(hw.os)} · CPU ${hw.cpu_cores} 核 · 物理内存 ${ram.total_gb} GB（当前可用 ${ram.avail_gb} GB，WSL2 预计可用 ${ram.wsl_effective_gb} GB）· 推荐上游参数：<code>${rec.threads || 8} 线程 / sort ${escapeHtml(rec.sort_mem || "512M")}</code>`
              }
            </div>
          </div>
        </div>
      `;
    }

    const capsEl = $("hw-modal-caps");
    if (capsEl) {
      capsEl.innerHTML = (hw.capabilities || [])
        .map((c) => {
          const badgeCls = c.status === "optimal" ? "ok" : c.status === "capable" ? "teal" : c.status === "limited" ? "high" : "muted";
          const cTitle = isEn() ? (c.title_en || c.title) : c.title;
          const cBadge = isEn() ? (c.badge_en || c.badge) : c.badge;
          const cReq = isEn() ? (c.requirement_en || c.requirement) : c.requirement;
          const cDesc = isEn() ? (c.summary_en || c.summary) : c.summary;
          return `
            <div class="hw-cap-card status-${escapeHtml(c.status)}">
              <div class="hw-cap-head">
                <strong>${escapeHtml(cTitle)}</strong>
                <span class="badge ${badgeCls}">${escapeHtml(cBadge)}</span>
              </div>
              <div class="hw-cap-req">${t("推荐配置：", "Requirement: ")}${escapeHtml(cReq)}</div>
              <p class="hw-cap-desc">${escapeHtml(cDesc)}</p>
            </div>
          `;
        })
        .join("");
    }

    const drvEl = $("hw-modal-drives");
    if (drvEl) {
      drvEl.innerHTML = (hw.drives || [])
        .map((d) => {
          const tags = [];
          if (d.is_system_c) tags.push(`<span class="mini-tag">${t("系统盘", "System Drive")}</span>`);
          if (d.is_best_work_drive) tags.push(`<span class="mini-tag crop-tag">${t("推荐数据/缓存盘", "Best Scratch Drive")}</span>`);
          if (d.is_app_drive) tags.push(`<span class="mini-tag">${t("当前工作台所在盘", "App Drive")}</span>`);
          const barCls = d.is_system_c && d.free_gb < 20 ? "danger" : d.used_pct >= 85 ? "warn" : "ok";
          return `
            <div class="hw-drive-row">
              <div class="hw-drive-top">
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                  <strong class="hw-drive-letter">${escapeHtml(d.drive)}</strong>
                  ${tags.join("")}
                </div>
                <span class="tabular" style="font-size:12.5px;">
                  ${
                    isEn()
                      ? `<strong>${d.free_gb} GB</strong> free / ${d.total_gb} GB total (${d.used_pct}% used)`
                      : `剩余 <strong>${d.free_gb} GB</strong> / 总计 ${d.total_gb} GB（已用 ${d.used_pct}%）`
                  }
                </span>
              </div>
              <div class="hw-drive-track">
                <div class="hw-drive-fill ${barCls}" style="width:${Math.min(100, Math.max(2, d.used_pct))}%"></div>
              </div>
            </div>
          `;
        })
        .join("");
    }

    const recEl = $("hw-modal-recs");
    if (recEl) {
      const icons = { ok: "✅", info: "💡", warn: "⚠️", danger: "🚨" };
      recEl.innerHTML = (hw.recommendations || [])
        .map(
          (r) => `
          <div class="hw-rec-item level-${escapeHtml(r.level)}">
            <span class="hw-rec-icon">${icons[r.level] || "💡"}</span>
            <div>
              <strong>${escapeHtml(isEn() ? (r.title_en || r.title) : r.title)}</strong>
              <p>${escapeHtml(isEn() ? (r.detail_en || r.detail) : r.detail)}</p>
            </div>
          </div>
        `
        )
        .join("");
    }
  }

  /* ==================== 开源许可与学术引用弹窗 ==================== */
  function bindLegalModalEvents() {
    const openLegal = () => {
      $("legal-backdrop").classList.remove("hidden");
      $("legal-modal").classList.remove("hidden");
    };
    const closeLegal = () => {
      $("legal-backdrop").classList.add("hidden");
      $("legal-modal").classList.add("hidden");
    };
    $("btn-toggle-legal").addEventListener("click", openLegal);
    $("btn-close-legal").addEventListener("click", closeLegal);
    $("legal-backdrop").addEventListener("click", closeLegal);
    $("btn-legal-copy-cite").addEventListener("click", async () => {
      const text =
        "Bulked segregant analysis and comparative variant mapping were performed using PhenoBSA (GPL-3.0; https://github.com/killlove4047-cloud/PhenoBSA; Zenodo DOI: 10.5281/zenodo.25012994), which integrates the MutMap v3.0.0 core engine (Sugihara et al., 2022, PeerJ 10:e13170; Abe et al., 2012, Nat Biotechnol 30:174-178) with complementary G'-value (Magwene et al., 2011) and ED^4 (Hill et al., 2013) cross-validation. Optional upstream read preprocessing, alignment, and variant calling workflows employ fastp (Chen, 2023, iMeta 2:e107), minibwa (Li & Homer, 2026, Bioinformatics btag856), SAMtools, and BCFtools (Danecek et al., 2021, GigaScience 10:giab008). Reference genomes and cloned-gene functional annotations were linked to public resources including FunRiceGenes (Huang et al., 2022), Oryzabase (Kurata & Yamazaki, 2006), RAP-DB (Sakai et al., 2013), MSU RGAP (Kawahara et al., 2013), MBKbase (Peng et al., 2020), Ensembl Plants (Yates et al., 2026), NCBI Plant Gene (TAIR/Araport11 nomenclature), MaizeGDB (Woodhouse et al., 2021), Sol Genomics Network (Fernandez-Pozo et al., 2015), and SoyBase (Brown et al., 2021).";
      try {
        await navigator.clipboard.writeText(text);
        toast(t("已复制英文 SCI 论文 Methods 标准引用段落！", "Copied ready-to-cite Methods paragraph to clipboard!"), "ok");
      } catch {
        toast(t("请手动从 THIRD_PARTY_LICENSES.md 复制引用文本", "Please copy citation text from THIRD_PARTY_LICENSES.md"), "info");
      }
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
