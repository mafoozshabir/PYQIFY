(() => {
  "use strict";

  const STORAGE_KEY_API = "exampoint_nematron_api_key";
  const STORAGE_KEY_THEME = "exampoint_theme";
  const STORAGE_KEY_HISTORY = "exampoint_history_v1";

  const SET_TYPE_NAMES = [
    "HIGH MOCK",
    "MOST REPEATED QUESTIONS",
    "COMPETENCY-BASED",
    "NUMERICAL AND MULTI-STEP",
    "RANK BOOSTER CHALLENGE",
  ];

  const state = {
    exams: [],
    models: [],
    serverKeyConfigured: false,
    staticHostMode: false,
    currentSyllabus: null,
    currentAnalysis: null,
    currentGrounding: null,
    papers: [],
    activePaperIndex: 0,
    selectedSetIndices: [0, 1, 2, 3, 4],
    selectedDownloadIndices: null,
    currentMode: "preview",
    quizAnswers: {},
    history: [],
  };

  // DOM References
  const el = {
    examSelect: document.getElementById("examSelect"),
    customExamField: document.getElementById("customExamField"),
    customExamInput: document.getElementById("customExamInput"),
    subjectSelect: document.getElementById("subjectSelect"),
    customSubjectField: document.getElementById("customSubjectField"),
    customSubjectInput: document.getElementById("customSubjectInput"),
    appearingYearSelect: document.getElementById("appearingYearSelect"),
    yearsSelect: document.getElementById("yearsSelect"),
    modelSelect: document.getElementById("modelSelect"),
    customFocusInput: document.getElementById("customFocusInput"),
    examMetaStrip: document.getElementById("examMetaStrip"),
    fetchSyllabusBtn: document.getElementById("fetchSyllabusBtn"),
    analyzeBtn: document.getElementById("analyzeBtn"),
    quickPaperCountSelect: document.getElementById("quickPaperCountSelect"),
    quickGenerateBtn: document.getElementById("quickGenerateBtn"),
    quickGenerateLabel: document.getElementById("quickGenerateLabel"),
    setTypesPromptLabel: document.getElementById("setTypesPromptLabel"),
    setTypesChipGroup: document.getElementById("setTypesChipGroup"),
    bannerArea: document.getElementById("bannerArea"),

    apiStatusBtn: document.getElementById("apiStatusBtn"),
    apiStatusDot: document.getElementById("apiStatusDot"),
    apiStatusText: document.getElementById("apiStatusText"),
    themeToggleBtn: document.getElementById("themeToggleBtn"),

    tabs: document.querySelectorAll(".tab"),
    tabPanels: document.querySelectorAll(".tab-panel"),
    analysisBadge: document.getElementById("analysisBadge"),
    paperBadge: document.getElementById("paperBadge"),
    historyBadge: document.getElementById("historyBadge"),

    analysisLoading: document.getElementById("analysisLoading"),
    analysisElapsedBadge: document.getElementById("analysisElapsedBadge"),
    loadingTitle: document.getElementById("loadingTitle"),
    loadingSubtitle: document.getElementById("loadingSubtitle"),
    analysisContent: document.getElementById("analysisContent"),
    kpiGrid: document.getElementById("kpiGrid"),
    insightBanner: document.getElementById("insightBanner"),
    syllabusCard: document.getElementById("syllabusCard"),
    syllabusCardTitle: document.getElementById("syllabusCardTitle"),
    syllabusCardSubtitle: document.getElementById("syllabusCardSubtitle"),
    syllabusYearPill: document.getElementById("syllabusYearPill"),
    syllabusBody: document.getElementById("syllabusBody"),
    yearRangePill: document.getElementById("yearRangePill"),
    chapterWeightageChart: document.getElementById("chapterWeightageChart"),
    trendSvgWrap: document.getElementById("trendSvgWrap"),
    trendDetailBox: document.getElementById("trendDetailBox"),
    questionTypeWrap: document.getElementById("questionTypeWrap"),
    repeatedConceptsWrap: document.getElementById("repeatedConceptsWrap"),
    predictionsWrap: document.getElementById("predictionsWrap"),
    sourcesCard: document.getElementById("sourcesCard"),
    sourcesWrap: document.getElementById("sourcesWrap"),

    paperModeSelect: document.getElementById("paperModeSelect"),
    difficultySelect: document.getElementById("difficultySelect"),
    paperCountSelect: document.getElementById("paperCountSelect"),
    questionsPerPaperSelect: document.getElementById("questionsPerPaperSelect"),
    maxMcqSelect: document.getElementById("maxMcqSelect"),
    generatePaperBtn: document.getElementById("generatePaperBtn"),
    practiceModeToggle: document.getElementById("practiceModeToggle"),
    showAllSolutionsToggle: document.getElementById("showAllSolutionsToggle"),
    includeMarkingSchemeToggle: document.getElementById("includeMarkingSchemeToggle"),
    quizScorePill: document.getElementById("quizScorePill"),
    verifyAllBtn: document.getElementById("verifyAllBtn"),
    pdfLayoutMode: document.getElementById("pdfLayoutMode"),
    downloadCountSelect: document.getElementById("downloadCountSelect"),
    downloadSetChecklist: document.getElementById("downloadSetChecklist"),
    printAllBtn: document.getElementById("printAllBtn"),
    printSingleBtn: document.getElementById("printSingleBtn"),
    printAnalysisReportBtn: document.getElementById("printAnalysisReportBtn"),
    printPyqReportBtn: document.getElementById("printPyqReportBtn"),
    exportDocxBtn: document.getElementById("exportDocxBtn"),
    exportSingleDocxBtn: document.getElementById("exportSingleDocxBtn"),
    exportMdBtn: document.getElementById("exportMdBtn"),
    exportJsonBtn: document.getElementById("exportJsonBtn"),
    paperLoading: document.getElementById("paperLoading"),
    paperStageBadge: document.getElementById("paperStageBadge"),
    paperElapsedBadge: document.getElementById("paperElapsedBadge"),
    paperLoadingTitle: document.getElementById("paperLoadingTitle"),
    paperLoadingSubtitle: document.getElementById("paperLoadingSubtitle"),
    paperSyllabusStrip: document.getElementById("paperSyllabusStrip"),
    paperSwitcher: document.getElementById("paperSwitcher"),
    paperSheet: document.getElementById("paperSheet"),
    allPapersPrintSheet: document.getElementById("allPapersPrintSheet"),
    qualityReportPanel: document.getElementById("qualityReportPanel"),

    pyqBankBadge: document.getElementById("pyqBankBadge"),
    researchBadge: document.getElementById("researchBadge"),
    pyqFileInput: document.getElementById("pyqFileInput"),
    pyqDropzone: document.getElementById("pyqDropzone"),
    pyqFileSelectionList: document.getElementById("pyqFileSelectionList"),
    pyqSkipDuplicatesToggle: document.getElementById("pyqSkipDuplicatesToggle"),
    pyqYearInput: document.getElementById("pyqYearInput"),
    pyqSetInput: document.getElementById("pyqSetInput"),
    pyqCategorySelect: document.getElementById("pyqCategorySelect"),
    pyqOfficialUrlInput: document.getElementById("pyqOfficialUrlInput"),
    pyqPagesInput: document.getElementById("pyqPagesInput"),
    pyqBatchSizeInput: document.getElementById("pyqBatchSizeInput"),
    pyqPasteInput: document.getElementById("pyqPasteInput"),
    pyqBatchExtractBtn: document.getElementById("pyqBatchExtractBtn"),
    pyqPreviewBtn: document.getElementById("pyqPreviewBtn"),
    pyqIngestBtn: document.getElementById("pyqIngestBtn"),
    pyqJobDashboard: document.getElementById("pyqJobDashboard"),
    pyqJobTitle: document.getElementById("pyqJobTitle"),
    pyqJobSubtitle: document.getElementById("pyqJobSubtitle"),
    pyqJobMetrics: document.getElementById("pyqJobMetrics"),
    pyqJobProgressBar: document.getElementById("pyqJobProgressBar"),
    pyqJobPageStrip: document.getElementById("pyqJobPageStrip"),
    pyqRetryJobBtn: document.getElementById("pyqRetryJobBtn"),
    pyqRefreshJobBtn: document.getElementById("pyqRefreshJobBtn"),
    qualityDashboardCard: document.getElementById("qualityDashboardCard"),
    qualityDashboardSubtitle: document.getElementById("qualityDashboardSubtitle"),
    qualityDashboardBody: document.getElementById("qualityDashboardBody"),
    refreshQualityDashboardBtn: document.getElementById("refreshQualityDashboardBtn"),
    pyqRefreshBtn: document.getElementById("pyqRefreshBtn"),
    pyqExportBtn: document.getElementById("pyqExportBtn"),
    pyqStatusFilter: document.getElementById("pyqStatusFilter"),
    pyqSourceFilter: document.getElementById("pyqSourceFilter"),
    pyqDeleteFilteredBtn: document.getElementById("pyqDeleteFilteredBtn"),
    pyqVerifyAllBtn: document.getElementById("pyqVerifyAllBtn"),
    pyqFixFlaggedBtn: document.getElementById("pyqFixFlaggedBtn"),
    pyqBankReviewBtn: document.getElementById("pyqBankReviewBtn"),
    pyqOpenReviewBtn: document.getElementById("pyqOpenReviewBtn"),
    pyqSideBySideModal: document.getElementById("pyqSideBySideModal"),
    sbsSourceSelect: document.getElementById("sbsSourceSelect"),
    sbsStatsBadge: document.getElementById("sbsStatsBadge"),
    sbsFixFlaggedBtn: document.getElementById("sbsFixFlaggedBtn"),
    sbsAutoVerifyPdfBtn: document.getElementById("sbsAutoVerifyPdfBtn"),
    sbsVerifyPdfBtn: document.getElementById("sbsVerifyPdfBtn"),
    sbsCloseBtn: document.getElementById("sbsCloseBtn"),
    sbsPrevPageBtn: document.getElementById("sbsPrevPageBtn"),
    sbsPageIndicator: document.getElementById("sbsPageIndicator"),
    sbsNextPageBtn: document.getElementById("sbsNextPageBtn"),
    sbsZoomOutBtn: document.getElementById("sbsZoomOutBtn"),
    sbsZoomLabel: document.getElementById("sbsZoomLabel"),
    sbsZoomInBtn: document.getElementById("sbsZoomInBtn"),
    sbsZoomResetBtn: document.getElementById("sbsZoomResetBtn"),
    sbsSyncScrollToggle: document.getElementById("sbsSyncScrollToggle"),
    sbsNextErrorBtn: document.getElementById("sbsNextErrorBtn"),
    sbsQuestionScopeSelect: document.getElementById("sbsQuestionScopeSelect"),
    sbsRelinkPdfInput: document.getElementById("sbsRelinkPdfInput"),
    sbsLeftTitle: document.getElementById("sbsLeftTitle"),
    sbsPdfPageContainer: document.getElementById("sbsPdfPageContainer"),
    sbsRightTitle: document.getElementById("sbsRightTitle"),
    sbsQuestionsContainer: document.getElementById("sbsQuestionsContainer"),
    diagramLightboxCaption: document.getElementById("diagramLightboxCaption"),
    pyqClearSubjectBtn: document.getElementById("pyqClearSubjectBtn"),
    pyqStagingCard: document.getElementById("pyqStagingCard"),
    pyqStagingStats: document.getElementById("pyqStagingStats"),
    pyqStagingBody: document.getElementById("pyqStagingBody"),
    pyqCommitBtn: document.getElementById("pyqCommitBtn"),
    pyqDiscardStagingBtn: document.getElementById("pyqDiscardStagingBtn"),
    pyqPdfVaultsContainer: document.getElementById("pyqPdfVaultsContainer"),
    pyqVaultSummarySubtitle: document.getElementById("pyqVaultSummarySubtitle"),
    pyqAnalyticsSummaryTitle: document.getElementById("pyqAnalyticsSummaryTitle"),
    pyqEvidenceSummary: document.getElementById("pyqEvidenceSummary"),
    pyqMostRepeatedSummary: document.getElementById("pyqMostRepeatedSummary"),
    pyqMostRepeatedSubtitle: document.getElementById("pyqMostRepeatedSubtitle"),
    pyqPostCheckCard: document.getElementById("pyqPostCheckCard"),
    pyqPostCheckSubtitle: document.getElementById("pyqPostCheckSubtitle"),
    pyqPostCheckSummary: document.getElementById("pyqPostCheckSummary"),
    pyqPostCheckFlaggedList: document.getElementById("pyqPostCheckFlaggedList"),
    pyqPostCheckEditFirstBtn: document.getElementById("pyqPostCheckEditFirstBtn"),
    pyqQuestionList: document.getElementById("pyqQuestionList"),
    refreshResearchBtn: document.getElementById("refreshResearchBtn"),
    printResearchReportBtn: document.getElementById("printResearchReportBtn"),
    exportResearchMdBtn: document.getElementById("exportResearchMdBtn"),
    exportResearchJsonBtn: document.getElementById("exportResearchJsonBtn"),
    researchReportBody: document.getElementById("researchReportBody"),

    questionEditModal: document.getElementById("questionEditModal"),
    questionEditMeta: document.getElementById("questionEditMeta"),
    closeEditQModalBtn: document.getElementById("closeEditQModalBtn"),
    cancelEditQBtn: document.getElementById("cancelEditQBtn"),
    saveEditQBtn: document.getElementById("saveEditQBtn"),
    recalcEditQBtn: document.getElementById("recalcEditQBtn"),
    regenEditQBtn: document.getElementById("regenEditQBtn"),
    editQText: document.getElementById("editQText"),
    editQOptions: document.getElementById("editQOptions"),
    editQAnswer: document.getElementById("editQAnswer"),
    editQSolution: document.getElementById("editQSolution"),
    editQOrText: document.getElementById("editQOrText"),

    pyqEditModal: document.getElementById("pyqEditModal"),
    pyqEditMeta: document.getElementById("pyqEditMeta"),
    pyqEditIssues: document.getElementById("pyqEditIssues"),
    closePyqEditModalBtn: document.getElementById("closePyqEditModalBtn"),
    pyqEditCancelBtn: document.getElementById("pyqEditCancelBtn"),
    pyqEditSaveFlagBtn: document.getElementById("pyqEditSaveFlagBtn"),
    pyqEditSaveVerifyBtn: document.getElementById("pyqEditSaveVerifyBtn"),
    pyqEditQText: document.getElementById("pyqEditQText"),
    pyqEditOptions: document.getElementById("pyqEditOptions"),
    pyqEditAnswer: document.getElementById("pyqEditAnswer"),
    pyqEditSolution: document.getElementById("pyqEditSolution"),
    pyqEditChapter: document.getElementById("pyqEditChapter"),
    pyqEditTopic: document.getElementById("pyqEditTopic"),
    pyqEditMarks: document.getElementById("pyqEditMarks"),
    pyqEditYear: document.getElementById("pyqEditYear"),
    pyqEditSetCode: document.getElementById("pyqEditSetCode"),
    pyqEditQNo: document.getElementById("pyqEditQNo"),

    pdfCompileOverlay: document.getElementById("pdfCompileOverlay"),
    pdfForgeTitle: document.getElementById("pdfForgeTitle"),
    pdfForgeSubtitle: document.getElementById("pdfForgeSubtitle"),
    pdfForgeProgressBar: document.getElementById("pdfForgeProgressBar"),
    pdfForgePercent: document.getElementById("pdfForgePercent"),
    pdfForgeStep1: document.getElementById("pdfForgeStep1"),
    pdfForgeStep2: document.getElementById("pdfForgeStep2"),
    pdfForgeStep3: document.getElementById("pdfForgeStep3"),
    pdfForgeSkipBtn: document.getElementById("pdfForgeSkipBtn"),

    historyList: document.getElementById("historyList"),
    clearHistoryBtn: document.getElementById("clearHistoryBtn"),

    apiModal: document.getElementById("apiModal"),
    closeModalBtn: document.getElementById("closeModalBtn"),
    apiKeyInput: document.getElementById("apiKeyInput"),
    serverKeyNote: document.getElementById("serverKeyNote"),
    saveKeyBtn: document.getElementById("saveKeyBtn"),
    removeKeyBtn: document.getElementById("removeKeyBtn"),
  };

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatMathHtml(value) {
    let raw = String(value ?? "");
    if (window.EXAMPOINT_BROWSER_CLIENT?.normalizeMathText) {
      raw = window.EXAMPOINT_BROWSER_CLIENT.normalizeMathText(raw);
    }
    let h = escapeHtml(raw);
    const supMap = { "⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9", "⁺": "+", "⁻": "-", "ⁿ": "n" };
    const subMap = { "₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9", "₊": "+", "₋": "-" };
    h = h.replace(/([⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ]+)/g, (m) => `<sup class="math-sup">${m.replace(/./g, (c) => supMap[c] || c)}</sup>`);
    h = h.replace(/([₀₁₂₃₄₅₆₇₈₉₊₋]+)/g, (m) => `<sub class="math-sub">${m.replace(/./g, (c) => subMap[c] || c)}</sub>`);
    h = h.replace(/\^\(([^)]+)\)/g, (_, inner) => `<sup class="math-sup">${inner}</sup>`);
    h = h.replace(/\b([A-Za-zπθΩμεΔ])_([A-Za-z0-9,+−-]{1,6})\b/g, (_, base, sub) => `${base}<sub class="math-sub">${sub}</sub>`);
    h = h.replace(/([A-Za-z0-9]+)\u20d7/g, (_, v) => `<span class="math-vec" title="Vector ${v}">${v}</span>`);
    h = h.replace(/([A-Za-z0-9]+)\u0304/g, (_, b) => `<span class="math-bar">${b}</span>`);
    h = h.replace(/([A-Za-z0-9]+)\u0302/g, (_, b) => `<span class="math-hat">${b}</span>`);
    return h;
  }

  function safeHttpUrl(rawUrl) {
    try {
      const parsed = new URL(String(rawUrl));
      if (parsed.protocol === "http:" || parsed.protocol === "https:") {
        return parsed.href;
      }
    } catch (_) {
      return null;
    }
    return null;
  }

  function getSavedApiKey() {
    const current = (localStorage.getItem(STORAGE_KEY_API) || "").trim();
    if (current) return current;
    try {
      const legacy = (localStorage.getItem("exampoint_gemini_api_key") || "").trim();
      if (legacy) {
        localStorage.setItem(STORAGE_KEY_API, legacy);
        localStorage.removeItem("exampoint_gemini_api_key");
        return legacy;
      }
    } catch (_) { }
    return "";
  }

  function hasLiveKey() {
    return Boolean(getSavedApiKey() || state.serverKeyConfigured);
  }

  function showBanner(message, type = "info") {
    el.bannerArea.textContent = message;
    el.bannerArea.className = `banner no-print ${type}`;
    el.bannerArea.classList.remove("hidden");
  }

  function hideBanner() {
    el.bannerArea.classList.add("hidden");
  }

  function updateApiStatusUI() {
    const live = hasLiveKey();
    el.apiStatusDot.classList.toggle("live", live);
    if (getSavedApiKey()) {
      el.apiStatusText.textContent = "Live Nematron Search Ready (Key Saved)";
    } else if (state.serverKeyConfigured) {
      el.apiStatusText.textContent = "Live Nematron Search Ready (.env Key)";
    } else {
      el.apiStatusText.textContent = "Preview Mode — Add Nematron API Key";
    }
    el.serverKeyNote.classList.toggle("hidden", !state.serverKeyConfigured);
  }

  function getSelectedExamMeta() {
    return state.exams.find((ex) => ex.id === el.examSelect.value) || state.exams[0];
  }

  function getEffectiveExamName() {
    const meta = getSelectedExamMeta();
    if (meta && meta.id === "custom") {
      return el.customExamInput.value.trim() || "Custom Exam";
    }
    return meta ? meta.name : "JEE Main";
  }

  function getEffectiveSubjectName() {
    if (el.subjectSelect.value === "__custom__") {
      return el.customSubjectInput.value.trim() || "Full Syllabus";
    }
    return el.subjectSelect.value || "Physics";
  }

  function populateExamSelect() {
    const groups = new Map();
    for (const exam of state.exams) {
      const cat = exam.category || "Other";
      if (!groups.has(cat)) groups.set(cat, []);
      groups.get(cat).push(exam);
    }

    el.examSelect.innerHTML = "";
    for (const [category, items] of groups.entries()) {
      const optgroup = document.createElement("optgroup");
      optgroup.label = category;
      for (const item of items) {
        const opt = document.createElement("option");
        opt.value = item.id;
        opt.textContent = item.name;
        optgroup.appendChild(opt);
      }
      el.examSelect.appendChild(optgroup);
    }
    onExamChanged();
  }

  function populateModelSelect() {
    el.modelSelect.innerHTML = "";
    for (const m of state.models) {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = m.label;
      el.modelSelect.appendChild(opt);
    }
  }

  function onExamChanged() {
    const meta = getSelectedExamMeta();
    if (!meta) return;

    const isCustomExam = meta.id === "custom";
    el.customExamField.classList.toggle("hidden", !isCustomExam);

    el.subjectSelect.innerHTML = "";
    for (const subj of meta.subjects || ["General"]) {
      const opt = document.createElement("option");
      opt.value = subj;
      opt.textContent = subj;
      el.subjectSelect.appendChild(opt);
    }
    const customOpt = document.createElement("option");
    customOpt.value = "__custom__";
    customOpt.textContent = "Other / Custom Subject...";
    el.subjectSelect.appendChild(customOpt);

    // Default to Physics when available so demo matches cleanly
    if ((meta.subjects || []).includes("Physics")) {
      el.subjectSelect.value = "Physics";
    }
    onSubjectChanged();

    el.examMetaStrip.innerHTML = `
      <span><strong>Body:</strong> ${escapeHtml(meta.conductingBody)}</span>
      <span><strong>Blueprint:</strong> ${escapeHtml(meta.defaultMarks)} Marks · ${escapeHtml(meta.durationMinutes)} min</span>
      <span><strong>Marking:</strong> ${escapeHtml(meta.markingScheme)}</span>
      <span>${escapeHtml(meta.notes)}</span>
    `;

    state.currentSyllabus = null;
    renderSyllabus();

    // If user switches among built-in demo exams without running live query yet, load preview automatically
    const demo = window.EXAMPOINT_DEMO_DATA?.[meta.id];
    if (demo && state.currentMode === "preview") {
      loadDemoForExam(meta.id);
    }
    loadPyqBank();
  }

  function onSubjectChanged() {
    const isCustomSubject = el.subjectSelect.value === "__custom__";
    el.customSubjectField.classList.toggle("hidden", !isCustomSubject);
    state.currentSyllabus = null;
    renderSyllabus();
    loadPyqBank();
  }

  function onAppearingYearChanged() {
    state.currentSyllabus = null;
    renderSyllabus();
  }

  function loadDemoForExam(examId) {
    const demo = window.EXAMPOINT_DEMO_DATA?.[examId] || window.EXAMPOINT_DEMO_DATA?.["jee-main"];
    if (!demo) return;

    state.currentMode = "preview";
    state.currentAnalysis = structuredClone(demo.analysis);
    state.currentGrounding = {
      searchQueries: [
        `${demo.analysis.exam} ${demo.analysis.subject} authentic previous year question papers last 15 years`,
        `${demo.analysis.exam} official syllabus pattern marking scheme 2026 2027`,
      ],
      webSources: [],
    };
    renderAnalysis();

    if (demo.paper) {
      state.papers = buildFivePreviewPapers(demo.analysis, demo.paper);
    } else {
      state.papers = buildFivePreviewPapers(demo.analysis, null);
    }
    state.activePaperIndex = 0;
    state.quizAnswers = {};
    renderPaper();
  }

  function buildFivePreviewPapers(analysis, primaryDemoPaper) {
    const sets = [
      { setLabel: "Paper 1 (Set A)", focusTitle: "HIGH MOCK" },
      { setLabel: "Paper 2 (Set B)", focusTitle: "MOST REPEATED QUESTIONS" },
      { setLabel: "Paper 3 (Set C)", focusTitle: "COMPETENCY-BASED" },
      { setLabel: "Paper 4 (Set D)", focusTitle: "NUMERICAL AND MULTI-STEP" },
      { setLabel: "Paper 5 (Set E)", focusTitle: "RANK BOOSTER CHALLENGE" },
    ];
    const chapters = analysis.chapterWeightage || [];
    const concepts = analysis.mostRepeatedConcepts || [];

    return sets.map((s, setIdx) => {
      if (setIdx === 0 && primaryDemoPaper) {
        return {
          ...structuredClone(primaryDemoPaper),
          setLabel: s.setLabel,
          focusTitle: s.focusTitle,
        };
      }

      const shiftedChapters = chapters.length
        ? chapters.map((_, i) => chapters[(i + setIdx) % chapters.length])
        : [];

      const questions = shiftedChapters.slice(0, 4).map((ch, idx) => ({
        number: idx + 1,
        type: setIdx === 2 ? "Conceptual / Case-Study" : setIdx === 3 ? "Numerical" : "Blueprint Illustrative",
        marks: analysis.exam.includes("JEE") || analysis.exam.includes("NEET") ? 4 : 3,
        negativeMarks: analysis.exam.includes("JEE") || analysis.exam.includes("NEET") ? 1 : 0,
        chapter: ch.chapter,
        difficulty: setIdx === 4 ? "Hard" : idx === 0 ? "Easy" : "Medium",
        probabilityTag: "Preview Blueprint Illustrative Item",
        pyqReference: `${s.focusTitle} · Official Weightage Reference`,
        questionText:
          `${s.setLabel} Preview (${ch.chapter}): Solve a ${s.focusTitle} problem on ${(ch.highYieldSubtopics || ["Core Concept"])[idx % Math.max(1, (ch.highYieldSubtopics || []).length)]} for ${analysis.exam}.` +
          `\n\n(Click "Generate Sample Papers" to generate full, verified English-only questions for all 5 modes.)`,
        options: [],
        correctAnswer: `Key subtopics: ${(ch.highYieldSubtopics || []).join(", ")}`,
        stepByStepSolution: concepts[(idx + setIdx) % Math.max(1, concepts.length)]?.tip || "Apply standard official-blueprint steps.",
      }));

      return {
        paperTitle: `${s.setLabel}: ${s.focusTitle} — ${analysis.exam} (${analysis.subject})`,
        setLabel: s.setLabel,
        focusTitle: s.focusTitle,
        exam: analysis.exam,
        subject: analysis.subject,
        difficulty: setIdx === 4 ? "Tough / Rank-Booster" : "Balanced PYQ Match",
        paperMode: s.focusTitle,
        durationMinutes: analysis.examSummary?.durationMinutes || 180,
        maxMarks: analysis.examSummary?.totalMarks || 100,
        generalInstructions: [
          `Preview blueprint for ${s.setLabel} (${s.focusTitle}).`,
          "Click 'Generate 5 Sample Papers' to synthesize complete solvable papers via Nematron + Search Grounding.",
        ],
        sections: [
          {
            sectionName: `${s.focusTitle} Section`,
            description: "Grounded in 10-year chapter weightage.",
            questions,
          },
        ],
      };
    });
  }

  function switchTab(tabName) {
    el.tabs.forEach((t) => t.classList.toggle("active", t.dataset.tab === tabName));
    el.tabPanels.forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
    if (tabName === "pyqbank") {
      loadPyqBank();
    } else if (tabName === "research") {
      loadResearchReport();
    }
  }

  // Rendering: 10-Year Analysis
  function renderAnalysis() {
    const data = state.currentAnalysis;
    if (!data) return;

    const summary = data.examSummary || {};
    const chapters = data.chapterWeightage || [];
    const topChapter = chapters[0];
    const trends = data.yearByYearTrend || [];
    const avgDiff =
      trends.length > 0
        ? (trends.reduce((acc, t) => acc + Number(t.difficultyScore || 0), 0) / trends.length).toFixed(1)
        : "N/A";

    el.analysisBadge.textContent = state.currentMode === "live" ? "Live AI + Search" : "Preview";
    el.yearRangePill.textContent = data.yearRange || "2017–2026";

    el.kpiGrid.innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Exam &amp; Subject</div>
        <div class="kpi-value">${escapeHtml(data.exam)}</div>
        <div class="kpi-sub">${escapeHtml(data.subject)} · ${escapeHtml(summary.conductingBody || "")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Paper Blueprint</div>
        <div class="kpi-value">${escapeHtml(summary.totalMarks ?? "—")} Marks</div>
        <div class="kpi-sub">${escapeHtml(summary.durationMinutes ?? "—")} mins · ${escapeHtml(summary.markingScheme || "")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">#1 High-Yield Chapter</div>
        <div class="kpi-value">${escapeHtml(topChapter ? `${topChapter.weightagePercent}%` : "—")}</div>
        <div class="kpi-sub">${escapeHtml(topChapter ? topChapter.chapter : "N/A")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">15-Yr Avg Difficulty</div>
        <div class="kpi-value">${escapeHtml(avgDiff)} / 10</div>
        <div class="kpi-sub">${trends.length} years analyzed (${escapeHtml(data.yearRange || "")})</div>
      </div>
    `;

    el.insightBanner.innerHTML = `
      <strong>Pattern Evolution:</strong> ${escapeHtml(summary.paperPatternOverview || "")}
      <div style="margin-top:0.45rem;"><strong>Strategic Takeaway:</strong> ${escapeHtml(summary.keyTakeaway || "")}</div>
    `;

    renderChapterWeightage(chapters);
    renderTrendSvg(trends);
    renderQuestionTypes(data.questionTypeBreakdown || []);
    renderRepeatedConcepts(data.mostRepeatedConcepts || []);
    renderPredictions(data.predictedFocusNextExam || []);
    renderSources(state.currentGrounding);
  }

  function renderChapterWeightage(chapters) {
    if (!chapters.length) {
      el.chapterWeightageChart.innerHTML = `<p class="muted">No chapter data returned.</p>`;
      return;
    }

    const maxWeight = Math.max(...chapters.map((c) => Number(c.weightagePercent || 0)), 1);
    el.chapterWeightageChart.innerHTML = chapters
      .map((ch) => {
        const w = Number(ch.weightagePercent || 0);
        const mix = ch.difficultyMix || { easy: 33, medium: 34, hard: 33 };
        const trend = String(ch.trend || "stable").toLowerCase();
        const trendClass =
          trend === "rising" ? "trend-rising" : trend === "declining" ? "trend-declining" : "trend-stable";
        const barWidth = Math.max(12, Math.round((w / maxWeight) * 100));
        const subtopics = (ch.highYieldSubtopics || [])
          .map((s) => `<span class="subtopic-chip">${escapeHtml(s)}</span>`)
          .join("");

        return `
          <div class="chapter-item">
            <div class="chapter-top">
              <div>
                <div class="chapter-title">${escapeHtml(ch.chapter)}</div>
                <div class="chapter-unit">${escapeHtml(ch.unit || "")}</div>
              </div>
              <div class="chapter-metrics">
                <span>${w.toFixed(1)}%</span>
                <span class="muted">(${escapeHtml(ch.avgQuestionsPerYear ?? "—")} Qs/yr)</span>
                <span class="trend-tag ${trendClass}">${escapeHtml(trend)}</span>
              </div>
            </div>
            <div class="bar-track" style="width:${barWidth}%" title="Difficulty mix: Easy ${mix.easy}% / Medium ${mix.medium}% / Hard ${mix.hard}%">
              <div class="seg-easy" style="width:${Number(mix.easy || 0)}%"></div>
              <div class="seg-medium" style="width:${Number(mix.medium || 0)}%"></div>
              <div class="seg-hard" style="width:${Number(mix.hard || 0)}%"></div>
            </div>
            <div class="subtopics-row">${subtopics}</div>
          </div>
        `;
      })
      .join("");
  }

  function renderTrendSvg(trends) {
    if (!trends.length) {
      el.trendSvgWrap.innerHTML = `<p class="muted">No yearly trend data available.</p>`;
      el.trendDetailBox.innerHTML = "";
      return;
    }

    const width = 520;
    const height = 195;
    const padL = 34;
    const padR = 18;
    const padT = 18;
    const padB = 30;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;

    const points = trends.map((t, idx) => {
      const x = trends.length === 1 ? padL + plotW / 2 : padL + (idx / (trends.length - 1)) * plotW;
      const score = Math.max(1, Math.min(10, Number(t.difficultyScore || 5)));
      const y = padT + ((10 - score) / 9) * plotH;
      return { x, y, score, data: t, idx };
    });

    const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const areaPath = `${linePath} L${points[points.length - 1].x.toFixed(1)},${(padT + plotH).toFixed(1)} L${points[0].x.toFixed(1)},${(padT + plotH).toFixed(1)} Z`;

    const gridLines = [3, 5, 7, 9]
      .map((val) => {
        const gy = padT + ((10 - val) / 9) * plotH;
        return `
          <line x1="${padL}" y1="${gy.toFixed(1)}" x2="${width - padR}" y2="${gy.toFixed(1)}" stroke="rgba(148,163,184,0.18)" stroke-dasharray="3 3" />
          <text x="6" y="${(gy + 4).toFixed(1)}" fill="#94a3b8" font-size="10">${val}</text>
        `;
      })
      .join("");

    const dots = points
      .map(
        (p) => `
          <g class="trend-node" data-idx="${p.idx}" style="cursor:pointer;">
            <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="6" fill="#6366f1" stroke="#eef2ff" stroke-width="2" />
            <text x="${p.x.toFixed(1)}" y="${height - 8}" text-anchor="middle" fill="#94a3b8" font-size="10">${escapeHtml(p.data.year)}</text>
          </g>
        `
      )
      .join("");

    el.trendSvgWrap.innerHTML = `
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="10-Year Difficulty Chart">
        <defs>
          <linearGradient id="trendAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#6366f1" stop-opacity="0.38" />
            <stop offset="100%" stop-color="#6366f1" stop-opacity="0.02" />
          </linearGradient>
        </defs>
        ${gridLines}
        <path d="${areaPath}" fill="url(#trendAreaGrad)" />
        <path d="${linePath}" fill="none" stroke="#6366f1" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
        ${dots}
      </svg>
    `;

    const showYearDetail = (idx) => {
      const item = trends[idx];
      if (!item) return;
      el.trendDetailBox.innerHTML = `
        <div><strong>${escapeHtml(item.year)}</strong> · Difficulty: <strong>${escapeHtml(item.difficultyScore)} / 10</strong></div>
        <div class="muted" style="margin-top:0.2rem;"><strong>Dominant Chapters:</strong> ${escapeHtml((item.dominantChapters || []).join(", "))}</div>
        <div style="margin-top:0.25rem;">${escapeHtml(item.notableShift || "")}</div>
      `;
    };

    showYearDetail(trends.length - 1);

    el.trendSvgWrap.querySelectorAll(".trend-node").forEach((node) => {
      node.addEventListener("mouseenter", () => showYearDetail(Number(node.dataset.idx)));
      node.addEventListener("click", () => showYearDetail(Number(node.dataset.idx)));
    });
  }

  function renderQuestionTypes(types) {
    if (!types.length) {
      el.questionTypeWrap.innerHTML = `<p class="muted">No breakdown available.</p>`;
      return;
    }

    el.questionTypeWrap.innerHTML = types
      .map(
        (qt) => `
          <div class="qtype-row">
            <div>
              <strong>${escapeHtml(qt.type)}</strong>
              <span class="muted">(${escapeHtml(qt.marksPerQuestion || "")})</span>
            </div>
            <strong>${escapeHtml(qt.percentage)}%</strong>
            <div class="qtype-bar-bg">
              <div class="qtype-bar-fill" style="width:${Math.min(100, Number(qt.percentage || 0))}%"></div>
            </div>
          </div>
        `
      )
      .join("");
  }

  function renderRepeatedConcepts(concepts) {
    if (!concepts.length) {
      el.repeatedConceptsWrap.innerHTML = `<p class="muted">No concepts listed.</p>`;
      return;
    }

    el.repeatedConceptsWrap.innerHTML = concepts
      .map(
        (c) => `
          <div class="concept-item">
            <div class="concept-head">
              <strong>${escapeHtml(c.concept)}</strong>
              <span class="freq-badge">${escapeHtml(c.frequencyCount)}/${escapeHtml(c.totalYearsAnalyzed || 10)} yrs</span>
            </div>
            <div class="muted">${escapeHtml(c.chapter)} · Last asked: ${escapeHtml(c.lastAskedYear || "Recent")}</div>
            <div class="small" style="margin-top:0.35rem;"><strong>Tip:</strong> ${escapeHtml(c.tip || "")}</div>
          </div>
        `
      )
      .join("");
  }

  function renderPredictions(preds) {
    if (!preds.length) {
      el.predictionsWrap.innerHTML = `<p class="muted">No predictions generated.</p>`;
      return;
    }

    el.predictionsWrap.innerHTML = preds
      .map((p) => {
        const tierLabel = p.priorityTier || (p.confidencePercent ? `${p.confidencePercent}% Historical Share` : "Priority Focus");
        return `
          <div class="prediction-item">
            <div class="prediction-head">
              <strong>${escapeHtml(p.topic)}</strong>
              <span class="pill">${escapeHtml(tierLabel)}</span>
            </div>
            <div class="muted" style="margin-top:0.25rem;">${escapeHtml(p.reason || "")}</div>
          </div>
        `;
      })
      .join("");
  }

  function renderSources(grounding) {
    const queries = grounding?.searchQueries || [];
    const links = grounding?.webSources || [];
    const fallbackNote = grounding?.fallbackNote || "";

    if (!queries.length && !links.length && !fallbackNote) {
      el.sourcesCard.classList.add("hidden");
      return;
    }

    el.sourcesCard.classList.remove("hidden");

    const noteHtml = fallbackNote
      ? `<div class="info-box small">${escapeHtml(fallbackNote)}</div>`
      : "";

    const queriesHtml = queries.length
      ? `<div><div class="small muted" style="margin-bottom:0.35rem;">Google Search Queries Executed:</div><div class="query-chips">${queries
        .map((q) => `<span class="pill">${escapeHtml(q)}</span>`)
        .join("")}</div></div>`
      : "";

    const validLinks = links
      .map((src) => ({ title: src.title, href: safeHttpUrl(src.url) }))
      .filter((s) => Boolean(s.href));

    const linksHtml = validLinks.length
      ? `<div><div class="small muted" style="margin-bottom:0.35rem;">Verified Grounding Sources (${validLinks.length}):</div><div class="source-links">${validLinks
        .map(
          (s) =>
            `<a class="source-link-card" href="${escapeHtml(s.href)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(s.href)}">${escapeHtml(s.title)}</a>`
        )
        .join("")}</div></div>`
      : `<div class="small muted">${state.currentMode === "live"
        ? fallbackNote
          ? ""
          : "Nematron grounded this response internally; no external chunk URLs were returned."
        : "PNematron review mode active — connect a Nematron API key to fetch and display live Google Search web sources."
      }</div>`;

    el.sourcesWrap.innerHTML = `${noteHtml}${queriesHtml}${linksHtml}`;
  }

  function getActivePaper() {
    if (!state.papers.length) return null;
    const idx = Math.max(0, Math.min(state.activePaperIndex, state.papers.length - 1));
    return state.papers[idx];
  }

  function getActiveQuizAnswers() {
    if (!state.quizAnswers[state.activePaperIndex]) {
      state.quizAnswers[state.activePaperIndex] = {};
    }
    return state.quizAnswers[state.activePaperIndex];
  }

  function renderPaperSwitcher() {
    const showAddNext = state.currentMode === "live" && state.papers.length >= 1 && state.papers.length < 5;
    if (state.papers.length <= 1 && !showAddNext) {
      el.paperSwitcher.classList.add("hidden");
      el.paperSwitcher.innerHTML = "";
      return;
    }

    el.paperSwitcher.classList.remove("hidden");
    const pillsHtml = state.papers
      .map((p, idx) => {
        const qTotal = (p.sections || []).reduce((acc, s) => acc + (s.questions || []).length, 0);
        const label = p.setLabel || `Paper ${idx + 1}`;
        const sub = p.focusTitle || p.paperMode || `${qTotal} Questions`;
        const verifiedBadge = p.auditMeta?.verified
          ? `<span style="color:#10b981; font-weight:700;">✓ Verified</span>`
          : state.currentMode === "live"
            ? `<span style="color:#f59e0b;">Needs Audit</span>`
            : `<span>Preview</span>`;
        return `
          <button type="button" class="paper-pill-btn ${idx === state.activePaperIndex ? "active" : ""}" data-paper-idx="${idx}">
            <span class="paper-pill-title">${escapeHtml(label)}</span>
            <span class="paper-pill-sub">${escapeHtml(sub)} · ${qTotal} Qs · ${verifiedBadge}</span>
          </button>
        `;
      })
      .join("");
    const existingLetters = new Set(state.papers.map((p) => String(p.qpCode || "").slice(-1).toUpperCase()));
    const nextIdx = [0, 1, 2, 3, 4].find((i) => !existingLetters.has(String.fromCharCode(65 + i))) ?? state.papers.length;
    const nextLetter = String.fromCharCode(65 + (nextIdx % 26));
    const addNextHtml = showAddNext
      ? `<button type="button" id="addNextSetBtn" class="paper-pill-btn" style="border-style:dashed;" title="Generate &amp; verify another set one-by-one">+ Generate Set ${nextLetter}<span class="paper-pill-sub">${escapeHtml(SET_TYPE_NAMES[nextIdx] || "Next Set")} (1-by-1)</span></button>`
      : "";
    el.paperSwitcher.innerHTML = pillsHtml + addNextHtml;

    el.paperSwitcher.querySelectorAll(".paper-pill-btn[data-paper-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activePaperIndex = Number(btn.dataset.paperIdx);
        renderPaper();
      });
    });
    const addBtn = document.getElementById("addNextSetBtn");
    if (addBtn) {
      addBtn.addEventListener("click", () => runGeneratePaper({ appendNextOnly: true, nextSetIndex: nextIdx }));
    }
  }

  function getQuestionDiagramSvgMarkup(q) {
    if (typeof q?.svgDiagram === "string" && q.svgDiagram.trim().startsWith("<svg") && !/<script/i.test(q.svgDiagram)) {
      return q.svgDiagram.trim();
    }
    const spec = q?.diagramSpec;
    if (!spec || !spec.type) return "";
    const t = String(spec.type).toLowerCase();
    const lbls = spec.labels || {};
    const stroke = "#0f172a";
    if (t.includes("wheatstone")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 170" width="280" height="158" role="img" aria-label="Wheatstone Bridge"><line x1="35" y1="85" x2="150" y2="25" stroke="${stroke}" stroke-width="1.8"/><line x1="150" y1="25" x2="265" y2="85" stroke="${stroke}" stroke-width="1.8"/><line x1="35" y1="85" x2="150" y2="145" stroke="${stroke}" stroke-width="1.8"/><line x1="150" y1="145" x2="265" y2="85" stroke="${stroke}" stroke-width="1.8"/><line x1="150" y1="25" x2="150" y2="145" stroke="${stroke}" stroke-width="1.4" stroke-dasharray="4 3"/><circle cx="150" cy="85" r="14" fill="#ffffff" stroke="${stroke}" stroke-width="1.8"/><text x="145" y="90" font-size="12" font-weight="700" fill="${stroke}">G</text><text x="68" y="46" font-size="11" fill="${stroke}">${escapeHtml(lbls.R1 || "P")}</text><text x="208" y="46" font-size="11" fill="${stroke}">${escapeHtml(lbls.R2 || "Q")}</text><text x="68" y="132" font-size="11" fill="${stroke}">${escapeHtml(lbls.R3 || "R")}</text><text x="208" y="132" font-size="11" fill="${stroke}">${escapeHtml(lbls.R4 || "S")}</text><circle cx="35" cy="85" r="3.5" fill="${stroke}"/><circle cx="265" cy="85" r="3.5" fill="${stroke}"/><text x="18" y="89" font-size="11" font-weight="700" fill="${stroke}">A</text><text x="274" y="89" font-size="11" font-weight="700" fill="${stroke}">C</text></svg>`;
    }
    if (t.includes("lcr") || t.includes("rlc")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 130" width="320" height="122" role="img" aria-label="Series LCR Circuit"><line x1="22" y1="45" x2="55" y2="45" stroke="${stroke}" stroke-width="1.8"/><polyline points="55,45 63,32 71,58 79,32 87,58 95,32 103,45" fill="none" stroke="${stroke}" stroke-width="1.8"/><line x1="103" y1="45" x2="128" y2="45" stroke="${stroke}" stroke-width="1.8"/><path d="M128 45 C135 24, 146 24, 152 45 C158 24, 169 24, 175 45 C181 24, 192 24, 198 45" fill="none" stroke="${stroke}" stroke-width="1.8"/><line x1="198" y1="45" x2="238" y2="45" stroke="${stroke}" stroke-width="1.8"/><line x1="238" y1="27" x2="238" y2="63" stroke="${stroke}" stroke-width="2.2"/><line x1="250" y1="27" x2="250" y2="63" stroke="${stroke}" stroke-width="2.2"/><polyline points="250,45 312,45 312,102 22,102 22,45" fill="none" stroke="${stroke}" stroke-width="1.8"/><circle cx="168" cy="102" r="14" fill="#ffffff" stroke="${stroke}" stroke-width="1.8"/><text x="163" y="106" font-size="14" font-weight="700" fill="${stroke}">~</text><text x="70" y="24" font-size="11" fill="${stroke}">${escapeHtml(lbls.R || "R")}</text><text x="155" y="22" font-size="11" fill="${stroke}">${escapeHtml(lbls.L || "L")}</text><text x="235" y="20" font-size="11" fill="${stroke}">${escapeHtml(lbls.C || "C")}</text><text x="188" y="122" font-size="11" fill="${stroke}">${escapeHtml(lbls.V || "V = V₀ sin ωt")}</text></svg>`;
    }
    if (t.includes("capacitor")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 140" width="300" height="130" role="img" aria-label="Capacitor Network"><line x1="25" y1="70" x2="80" y2="70" stroke="${stroke}" stroke-width="1.8"/><line x1="80" y1="35" x2="80" y2="105" stroke="${stroke}" stroke-width="1.8"/><line x1="220" y1="35" x2="220" y2="105" stroke="${stroke}" stroke-width="1.8"/><line x1="220" y1="70" x2="295" y2="70" stroke="${stroke}" stroke-width="1.8"/><line x1="80" y1="35" x2="145" y2="35" stroke="${stroke}" stroke-width="1.8"/><line x1="155" y1="35" x2="220" y2="35" stroke="${stroke}" stroke-width="1.8"/><line x1="145" y1="20" x2="145" y2="50" stroke="${stroke}" stroke-width="2.2"/><line x1="155" y1="20" x2="155" y2="50" stroke="${stroke}" stroke-width="2.2"/><line x1="80" y1="105" x2="145" y2="105" stroke="${stroke}" stroke-width="1.8"/><line x1="155" y1="105" x2="220" y2="105" stroke="${stroke}" stroke-width="1.8"/><line x1="145" y1="90" x2="145" y2="120" stroke="${stroke}" stroke-width="2.2"/><line x1="155" y1="90" x2="155" y2="120" stroke="${stroke}" stroke-width="2.2"/><text x="142" y="16" font-size="11" fill="${stroke}">${escapeHtml(lbls.C1 || "C₁")}</text><text x="142" y="84" font-size="11" fill="${stroke}">${escapeHtml(lbls.C2 || "C₂")}</text><text x="12" y="74" font-size="11" font-weight="700" fill="${stroke}">A</text><text x="299" y="74" font-size="11" font-weight="700" fill="${stroke}">B</text></svg>`;
    }
    if (t.includes("resistor") || t.includes("circuit")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 140" width="300" height="130" role="img" aria-label="Resistor Circuit"><polyline points="40,35 120,35 128,23 136,47 144,23 152,47 160,35 280,35 280,105 170,105" fill="none" stroke="${stroke}" stroke-width="1.8"/><polyline points="40,35 40,105 150,105" fill="none" stroke="${stroke}" stroke-width="1.8"/><line x1="150" y1="88" x2="150" y2="122" stroke="${stroke}" stroke-width="2.4"/><line x1="168" y1="96" x2="168" y2="114" stroke="${stroke}" stroke-width="1.8"/><text x="132" y="18" font-size="11" fill="${stroke}">${escapeHtml(lbls.R || "R")}</text><text x="148" y="134" font-size="11" fill="${stroke}">${escapeHtml(lbls.V || "E")}</text></svg>`;
    }
    if (t.includes("rectifier") || t.includes("diode")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 150" width="320" height="140" role="img" aria-label="PN Junction Rectifier"><line x1="25" y1="45" x2="25" y2="105" stroke="${stroke}" stroke-width="1.8"/><line x1="65" y1="35" x2="65" y2="115" stroke="${stroke}" stroke-width="2"/><line x1="72" y1="35" x2="72" y2="115" stroke="${stroke}" stroke-width="2"/><line x1="85" y1="35" x2="85" y2="115" stroke="${stroke}" stroke-width="2"/><line x1="85" y1="42" x2="140" y2="42" stroke="${stroke}" stroke-width="1.8"/><polygon points="140,30 140,54 164,42" fill="${stroke}"/><line x1="164" y1="29" x2="164" y2="55" stroke="${stroke}" stroke-width="2.2"/><polyline points="164,42 260,42 260,65 250,71 270,79 250,87 270,95 260,101 260,115 85,115" fill="none" stroke="${stroke}" stroke-width="1.8"/><text x="145" y="23" font-size="11" fill="${stroke}">D</text><text x="276" y="84" font-size="11" fill="${stroke}">${escapeHtml(lbls.RL || "R_L")}</text></svg>`;
    }
    if (t.includes("mirror")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 140" width="300" height="130" role="img" aria-label="Spherical Mirror Ray Diagram"><line x1="20" y1="75" x2="290" y2="75" stroke="${stroke}" stroke-width="1.2" stroke-dasharray="5 3"/><path d="M235 20 Q262 75 235 130" fill="none" stroke="${stroke}" stroke-width="2.4"/><line x1="75" y1="75" x2="75" y2="38" stroke="#1d4ed8" stroke-width="2.2"/><polyline points="75,38 248,38 155,75" fill="none" stroke="#dc2626" stroke-width="1.4"/><line x1="75" y1="38" x2="245" y2="75" fill="none" stroke="#dc2626" stroke-width="1.4"/><circle cx="165" cy="75" r="2.8" fill="${stroke}"/><circle cx="110" cy="75" r="2.8" fill="${stroke}"/><text x="161" y="92" font-size="11" fill="${stroke}">F</text><text x="106" y="92" font-size="11" fill="${stroke}">C</text><text x="255" y="72" font-size="11" fill="${stroke}">P</text></svg>`;
    }
    if (t.includes("lens") || t.includes("optics")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 135" width="300" height="126" role="img" aria-label="Optical Lens Diagram"><line x1="15" y1="68" x2="305" y2="68" stroke="${stroke}" stroke-width="1.2" stroke-dasharray="5 3"/><path d="M160 16 Q180 68 160 120 Q140 68 160 16 Z" fill="rgba(59,130,246,0.08)" stroke="${stroke}" stroke-width="1.8"/><line x1="65" y1="68" x2="65" y2="32" stroke="#1d4ed8" stroke-width="2.2"/><polyline points="65,32 160,32 272,102" fill="none" stroke="#dc2626" stroke-width="1.5"/><line x1="65" y1="32" x2="272" y2="102" stroke="#dc2626" stroke-width="1.5"/><line x1="272" y1="68" x2="272" y2="102" stroke="#059669" stroke-width="2.2"/><text x="155" y="131" font-size="11" fill="${stroke}">O</text><text x="206" y="83" font-size="11" fill="${stroke}">${escapeHtml(lbls.F || "F")}</text><text x="58" y="83" font-size="11" fill="${stroke}">A</text><text x="268" y="61" font-size="11" fill="${stroke}">A'</text></svg>`;
    }
    if (t.includes("prism")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 150" width="250" height="144" role="img" aria-label="Glass Prism"><polygon points="130,20 55,125 205,125" fill="rgba(59,130,246,0.06)" stroke="${stroke}" stroke-width="1.9"/><polyline points="20,94 90,76 170,76 238,108" fill="none" stroke="#dc2626" stroke-width="1.7"/><text x="125" y="45" font-size="12" font-weight="700" fill="${stroke}">${escapeHtml(lbls.A || "A")}</text><text x="115" y="114" font-size="11" fill="${stroke}">${escapeHtml(lbls.mu || "μ")}</text></svg>`;
    }
    if (t.includes("magnetic") || t.includes("solenoid") || t.includes("loop")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 150" width="280" height="140" role="img" aria-label="Magnetic Field Loop"><rect x="65" y="30" width="120" height="90" fill="none" stroke="${stroke}" stroke-width="2"/><text x="115" y="78" font-size="13" fill="#0369a1">×  ×  ×</text><text x="115" y="56" font-size="13" fill="#0369a1">×  ×  ×</text><text x="115" y="102" font-size="13" fill="#0369a1">×  ×  ×</text><text x="200" y="78" font-size="12" font-weight="700" fill="${stroke}">${escapeHtml(lbls.B || "B (inward)")}</text><text x="118" y="22" font-size="11" fill="${stroke}">${escapeHtml(lbls.I || "I →")}</text></svg>`;
    }
    if (t.includes("energy_level") || t.includes("bohr")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 160" width="265" height="150" role="img" aria-label="Atomic Energy Levels"><line x1="55" y1="24" x2="235" y2="24" stroke="${stroke}" stroke-width="1.6"/><line x1="55" y1="54" x2="235" y2="54" stroke="${stroke}" stroke-width="1.6"/><line x1="55" y1="92" x2="235" y2="92" stroke="${stroke}" stroke-width="1.6"/><line x1="55" y1="138" x2="235" y2="138" stroke="${stroke}" stroke-width="1.8"/><line x1="125" y1="24" x2="125" y2="90" stroke="#dc2626" stroke-width="1.6"/><polygon points="121,84 129,84 125,92" fill="#dc2626"/><line x1="175" y1="54" x2="175" y2="136" stroke="#2563eb" stroke-width="1.6"/><polygon points="171,130 179,130 175,138" fill="#2563eb"/><text x="16" y="28" font-size="10" fill="${stroke}">n=4</text><text x="16" y="58" font-size="10" fill="${stroke}">n=3</text><text x="16" y="96" font-size="10" fill="${stroke}">n=2</text><text x="16" y="142" font-size="10" fill="${stroke}">n=1</text></svg>`;
    }
    if (t.includes("lpp")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 180" width="265" height="170" role="img" aria-label="LPP Feasible Region"><line x1="40" y1="150" x2="260" y2="150" stroke="${stroke}" stroke-width="1.5"/><line x1="40" y1="15" x2="40" y2="165" stroke="${stroke}" stroke-width="1.5"/><polygon points="40,150 40,68 112,86 155,150" fill="rgba(16,185,129,0.22)" stroke="#059669" stroke-width="1.5"/><line x1="40" y1="45" x2="175" y2="150" stroke="${stroke}" stroke-width="1.3"/><line x1="40" y1="100" x2="235" y2="62" stroke="${stroke}" stroke-width="1.3"/><text x="248" y="144" font-size="11" fill="${stroke}">X</text><text x="46" y="24" font-size="11" fill="${stroke}">Y</text><text x="108" y="79" font-size="10" font-weight="700" fill="#047857">P</text></svg>`;
    }
    if (t.includes("vi") || t.includes("photoelectric") || t.includes("graph")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 165" width="265" height="156" role="img" aria-label="Coordinate Graph"><line x1="42" y1="138" x2="258" y2="138" stroke="${stroke}" stroke-width="1.5"/><line x1="42" y1="18" x2="42" y2="148" stroke="${stroke}" stroke-width="1.5"/><line x1="42" y1="138" x2="225" y2="42" stroke="#2563eb" stroke-width="2"/><line x1="88" y1="138" x2="245" y2="56" stroke="#dc2626" stroke-width="1.8" stroke-dasharray="5 3"/><text x="242" y="153" font-size="11" fill="${stroke}">${escapeHtml(lbls.x || "X")}</text><text x="48" y="26" font-size="11" fill="${stroke}">${escapeHtml(lbls.y || "Y")}</text></svg>`;
    }
    if (t.includes("parabola") || t.includes("area") || t.includes("curve")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 270 165" width="255" height="156" role="img" aria-label="Area Bounded by Curve"><line x1="25" y1="132" x2="250" y2="132" stroke="${stroke}" stroke-width="1.5"/><line x1="70" y1="16" x2="70" y2="148" stroke="${stroke}" stroke-width="1.5"/><path d="M70 132 Q132 32 218 28 L218 132 Z" fill="rgba(99,102,241,0.16)" stroke="none"/><path d="M70 132 Q132 32 218 28" fill="none" stroke="#4f46e5" stroke-width="2"/><line x1="218" y1="28" x2="218" y2="132" stroke="${stroke}" stroke-width="1.4" stroke-dasharray="4 3"/><text x="236" y="126" font-size="11" fill="${stroke}">X</text><text x="76" y="25" font-size="11" fill="${stroke}">Y</text></svg>`;
    }
    if (t.includes("triangle") || t.includes("circle") || t.includes("geometry")) {
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 160" width="240" height="152" role="img" aria-label="Geometric Figure"><polygon points="125,22 45,134 205,134" fill="rgba(14,165,233,0.08)" stroke="${stroke}" stroke-width="1.9"/><text x="121" y="16" font-size="11" font-weight="700" fill="${stroke}">A</text><text x="33" y="144" font-size="11" font-weight="700" fill="${stroke}">B</text><text x="208" y="144" font-size="11" font-weight="700" fill="${stroke}">C</text></svg>`;
    }
    return "";
  }

  function renderMarkdownTableHtml(md) {
    const raw = String(md || "").trim();
    if (!raw || !raw.includes("|")) return "";
    const lines = raw.split(/\r?\n/).map((l) => l.trim()).filter((l) => l.includes("|"));
    if (lines.length < 2) return "";
    const parseRow = (ln) => ln.replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
    const headers = parseRow(lines[0]);
    const hasSep = /^[\s|:-]+$/.test(lines[1]);
    const bodyRows = (hasSep ? lines.slice(2) : lines.slice(1)).map(parseRow);
    return `<div style="overflow-x:auto; margin:0.4rem 0;"><table style="width:100%; border-collapse:collapse; font-size:0.84rem; border:1px solid rgba(148,163,184,0.35);">
      <thead><tr>${headers.map((h) => `<th style="padding:0.35rem 0.5rem; border:1px solid rgba(148,163,184,0.35); background:rgba(99,102,241,0.12); text-align:left;">${escapeHtml(h)}</th>`).join("")}</tr></thead>
      <tbody>${bodyRows.map((r) => `<tr>${r.map((c) => `<td style="padding:0.32rem 0.5rem; border:1px solid rgba(148,163,184,0.28);">${escapeHtml(c)}</td>`).join("")}</tr>`).join("")}</tbody>
    </table></div>`;
  }

  function renderQuestionDiagramSvg(q) {
    const parts = [];
    if (q?.tableMarkdown) {
      const tblHtml = renderMarkdownTableHtml(q.tableMarkdown);
      if (tblHtml) parts.push(tblHtml);
    }
    const primarySrc = (typeof q?.diagramImage === "string" && q.diagramImage.trim().startsWith("data:image/"))
      ? q.diagramImage.trim()
      : (q?.diagramAssetPath ? `./api/pyq/asset?path=${encodeURIComponent(q.diagramAssetPath)}` : "");
    if (primarySrc) {
      const cap = q.diagramDescription ? `<span class="q-diagram-caption">${escapeHtml(q.diagramDescription)}</span>` : "";
      parts.push(`<div class="q-diagram-box"><img class="q-diagram-img" src="${escapeHtml(primarySrc)}" alt="${escapeHtml(q.diagramDescription || "Extracted question diagram")}" />${cap}</div>`);
    } else {
      const svg = getQuestionDiagramSvgMarkup(q);
      if (svg) {
        const cap = q?.diagramDescription ? `<span class="q-diagram-caption">${escapeHtml(q.diagramDescription)}</span>` : "";
        parts.push(`<div class="q-diagram-box">${svg}${cap}</div>`);
      }
    }
    for (const sd of (q?.secondaryDiagrams || [])) {
      const sSrc = (sd?.image && String(sd.image).startsWith("data:image/")) ? sd.image : (sd?.assetPath ? `./api/pyq/asset?path=${encodeURIComponent(sd.assetPath)}` : "");
      if (sSrc) {
        parts.push(`<div class="q-diagram-box"><img class="q-diagram-img" src="${escapeHtml(sSrc)}" alt="${escapeHtml(sd.description || sd.label || "Secondary figure")}" /><span class="q-diagram-caption">${escapeHtml(sd.label || "")} ${escapeHtml(sd.description || "")}</span></div>`);
      }
    }
    const optImgs = (q?.optionDiagrams || []).filter((od) => (od?.image && String(od.image).startsWith("data:image/")) || od?.assetPath);
    if (optImgs.length) {
      parts.push(`<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(110px, 1fr)); gap:0.45rem; margin:0.4rem 0;">${optImgs.map((od) => {
        const oSrc = (od.image && String(od.image).startsWith("data:image/")) ? od.image : `./api/pyq/asset?path=${encodeURIComponent(od.assetPath)}`;
        return `<div class="q-diagram-box" style="margin:0; padding:0.3rem;"><strong class="small">${escapeHtml(od.label || "")}</strong><img class="q-diagram-img" style="max-height:110px;" src="${escapeHtml(oSrc)}" alt="Option ${escapeHtml(od.label || "")}" /></div>`;
      }).join("")}</div>`);
    }
    return parts.join("");
  }

  function buildPaperSheetHtml(rawPaper, { interactive = true, paperIndex = state.activePaperIndex } = {}) {
    const paper = window.EXAMPOINT_BROWSER_CLIENT?.normalizePaperMath
      ? window.EXAMPOINT_BROWSER_CLIENT.normalizePaperMath(structuredClone(rawPaper))
      : rawPaper;

    const practiceOn = interactive && el.practiceModeToggle.checked;
    const showAllSolutions = interactive && el.showAllSolutionsToggle.checked;
    const answers = interactive ? getActiveQuizAnswers() : {};
    const instructionsHtml = (paper.generalInstructions || [])
      .map((inst) => `<li>${escapeHtml(inst)}</li>`)
      .join("");

    const sectionsHtml = (paper.sections || [])
      .map((sec, secIdx) => {
        const questionsHtml = (sec.questions || [])
          .map((q) => {
            const qKey = `q_${q.number}`;
            const options = q.options || [];
            const selectedOpt = answers[qKey];
            const isMcq = options.length > 0;

            const optionsHtml = isMcq
              ? `<div class="options-grid">${options
                .map((opt, idx) => {
                  const letter = String.fromCharCode(65 + idx);
                  let cls = "option-btn";
                  if (practiceOn && selectedOpt !== undefined) {
                    const isCorrect =
                      opt.trim().toLowerCase() === String(q.correctAnswer || "").trim().toLowerCase() ||
                      String(q.correctAnswer || "").trim().toLowerCase().startsWith(letter.toLowerCase() + ")");
                    if (selectedOpt === opt) {
                      cls += isCorrect ? " selected-correct" : " selected-wrong";
                    } else if (isCorrect) {
                      cls += " selected-correct";
                    }
                  }
                  const cleanOpt = String(opt || "").replace(/^(?:\(?[A-Da-d][).:\-]\s*)+/, "").trim() || opt;
                  return `<button type="button" class="${cls}" data-qkey="${escapeHtml(qKey)}" data-opt="${escapeHtml(opt)}"><strong>${letter}.</strong> ${formatMathHtml(cleanOpt)}</button>`;
                })
                .join("")}</div>`
              : "";

            const shouldShowSolution = showAllSolutions || (practiceOn && selectedOpt !== undefined);
            const orQ = q.orQuestion && q.orQuestion.questionText ? q.orQuestion : null;

            const vStat = q.verificationReport?.status || "";
            const vBadge =
              vStat === "verified"
                ? `<span class="q-verify-pill verified no-print" title="${escapeHtml((q.verificationReport?.checksRun || []).join(", "))}">Independently Verified</span>`
                : vStat === "failed"
                  ? `<span class="q-verify-pill failed no-print">Verification Failed</span>`
                  : vStat === "manual_review"
                    ? `<span class="q-verify-pill manual no-print">Manual Review</span>`
                    : "";
            const pyqOrig = q.pyqTrace?.origin;
            const originLabel = q.originLabel || q.pyqTrace?.originLabel || (
              pyqOrig === "verified_pyq_match"
                ? (q.pyqTrace?.classification === "Exact repetition" || Number(q.pyqTrace?.similarity || 0) >= 0.89 ? "Original PYQ" : "Adapted PYQ")
                : "AI-generated practice question"
            );
            const pyqBadge =
              pyqOrig === "verified_pyq_match"
                ? `<span class="freq-badge">${escapeHtml(originLabel)} (${escapeHtml(q.pyqTrace.matchedYear || "Archive")})</span>`
                : `<span class="pill no-print">${escapeHtml(originLabel)}</span>`;

            const histRec = q.historicalRecord || q.pyqTrace?.historicalRecord || null;
            const histBlockHtml =
              pyqOrig === "verified_pyq_match" && histRec
                ? `<div class="q-history-record">
                    <strong>${escapeHtml(originLabel)}</strong> · <em>${escapeHtml(histRec.classification || q.pyqTrace?.classification || "Verified PYQ")}</em>
                    <div><strong>Appeared in:</strong> ${escapeHtml((histRec.appearedYears || []).length ? histRec.appearedYears.join(", ") : "Year Unspecified")} · <strong>Exact sets:</strong> ${escapeHtml(histRec.exactRepetitionCount ?? 1)} · <strong>Conceptual variants:</strong> ${escapeHtml(histRec.conceptualRepetitionCount ?? 0)}</div>
                    ${(histRec.sourceReferences || []).length ? `<div class="muted" style="margin-top:0.2rem;"><strong>Source references:</strong> ${escapeHtml(histRec.sourceReferences.join(" | "))}</div>` : ""}
                  </div>`
                : `<div class="q-history-record unverified no-print"><strong>Source Classification:</strong> ${escapeHtml(q.sourceReferenceText || `${originLabel} — Source not verified in local PYQ archive`)}</div>`;

            return `
              <div class="question-card" id="${interactive ? `card-${escapeHtml(qKey)}` : `p${paperIndex}-card-${escapeHtml(qKey)}`}">
                <div class="q-head-keep">
                  <div class="q-meta">
                    <div class="q-tags">
                      <strong>Q${escapeHtml(q.number)}.</strong>
                      <span class="pill">${escapeHtml(q.type || "Question")}</span>
                      <span class="pill">${escapeHtml(q.chapter || "")}</span>
                      <span class="pill">${escapeHtml(q.difficulty || "")}</span>
                      ${pyqBadge}
                      ${vBadge}
                    </div>
                    <div class="muted">[${escapeHtml(q.marks ?? 1)} Mark${Number(q.marks ?? 1) === 1 ? "" : "s"}${q.negativeMarks ? ` | -${escapeHtml(q.negativeMarks)}` : ""}]</div>
                  </div>
                  ${histBlockHtml}
                  <div class="q-body">${formatMathHtml(q.questionText)}</div>
                  ${renderQuestionDiagramSvg(q)}
                  ${optionsHtml}
                </div>
                ${orQ
                ? `<div class="or-divider">OR</div>
                       <div class="or-block">${formatMathHtml(orQ.questionText)}${renderQuestionDiagramSvg(orQ)}</div>`
                : ""
              }
                ${interactive ? `
                <div class="no-print" style="display:flex; flex-wrap:wrap; gap:0.5rem; align-items:center;">
                  <button type="button" class="btn btn-ghost toggle-sol-btn" data-target="sol-${escapeHtml(qKey)}" style="padding:0.35rem 0.7rem; font-size:0.8rem;">
                    ${shouldShowSolution ? "Hide Solution" : "Show Answer & Solution"}
                  </button>
                  <button type="button" class="btn btn-secondary edit-q-btn" data-qnum="${escapeHtml(q.number)}" style="padding:0.35rem 0.7rem; font-size:0.8rem;">
                    Edit / Key
                  </button>
                  <button type="button" class="btn btn-ghost regen-q-btn" data-qnum="${escapeHtml(q.number)}" style="padding:0.35rem 0.7rem; font-size:0.8rem;">
                    Regenerate Q
                  </button>
                </div>
                <div id="sol-${escapeHtml(qKey)}" class="solution-box ${shouldShowSolution ? "" : "hidden"}">
                  <strong>Answer:</strong> ${formatMathHtml(q.correctAnswer || "")}
                  <div style="margin-top:0.35rem;"><strong>Suggested Solution / Marking Breakdown:</strong>\n${formatMathHtml(q.stepByStepSolution || "")}</div>
                  ${orQ
                  ? `<div style="margin-top:0.55rem; padding-top:0.45rem; border-top:1px dashed rgba(16,185,129,0.4);"><strong>OR Answer:</strong> ${formatMathHtml(orQ.correctAnswer || "")}\n<strong>Suggested Solution:</strong> ${formatMathHtml(orQ.stepByStepSolution || "")}</div>`
                  : ""
                }
                </div>` : ""}
              </div>
            `;
          })
          .join("");

        return `
          <div class="section-block">
            <div class="section-banner" style="display:flex; justify-content:space-between; align-items:center; gap:0.75rem;">
              <div>
                <h3>${escapeHtml(sec.sectionName)}</h3>
                ${sec.description ? `<p class="muted">${escapeHtml(sec.description)}</p>` : ""}
              </div>
              ${interactive ? `<button type="button" class="btn btn-ghost regen-sec-btn no-print" data-secidx="${secIdx}" style="padding:0.32rem 0.7rem; font-size:0.78rem;">Regenerate Section</button>` : ""}
            </div>
            ${questionsHtml}
          </div>
        `;
      })
      .join("");

    const includeMarking = el.includeMarkingSchemeToggle?.checked ?? true;
    const markingSchemeHtml = (paper.sections || [])
      .map((sec) => {
        const items = (sec.questions || [])
          .map((q) => {
            const orQ = q.orQuestion && q.orQuestion.questionText ? q.orQuestion : null;
            return `
              <div style="margin-bottom:0.55rem;">
                <div><strong>Q${escapeHtml(q.number)}.</strong> ${formatMathHtml(q.correctAnswer || "")}</div>
                <div class="small">${formatMathHtml(q.stepByStepSolution || "")}</div>
                ${orQ
                ? `<div class="small" style="margin-top:0.2rem;"><em>(OR)</em> <strong>${formatMathHtml(orQ.correctAnswer || "")}</strong> — ${formatMathHtml(orQ.stepByStepSolution || "")}</div>`
                : ""
              }
              </div>
            `;
          })
          .join("");
        return `<h3>${escapeHtml(sec.sectionName)}</h3>${items}`;
      })
      .join("");

    return `
      <div class="paper-header">
        <div class="practice-disclaimer-bar">${escapeHtml(paper.practiceDisclaimer || "PRACTICE SAMPLE PAPER (AI-GENERATED RESEARCH MATERIAL — NOT AN OFFICIAL EXAMINATION PAPER)")}</div>
        <div class="board-official-strip">
          <span><strong>Roll No.:</strong> ___________________</span>
          <span><strong>QP / Set Code:</strong> ${escapeHtml(paper.qpCode || paper.setLabel || "SET-A")}</span>
          <span><strong>Session:</strong> ${escapeHtml(paper.appearingYear || el.appearingYearSelect.value)}</span>
        </div>
        <h1>${escapeHtml(paper.paperTitle || `${paper.exam} Sample Paper`)}</h1>
        <div class="paper-meta-row">
          <span><strong>Exam:</strong> ${escapeHtml(paper.exam)}</span>
          <span><strong>Subject:</strong> ${escapeHtml(paper.subject)}</span>
          <span><strong>Time Allowed:</strong> ${escapeHtml(paper.durationMinutes ?? 180)} Mins</span>
          <span><strong>Maximum Marks:</strong> ${escapeHtml(paper.maxMarks ?? 70)}</span>
          ${paper.compositionStats
        ? `<span class="freq-badge no-print">${escapeHtml(paper.compositionStats.totalQuestions)} Qs (${escapeHtml(paper.compositionStats.mcqCount)} MCQs · ${escapeHtml(paper.compositionStats.subjectiveCount)} Subjective)</span>`
        : ""
      }
          ${paper.auditMeta?.verified
        ? `<span class="pill no-print" title="Every question was independently re-solved and audited for arithmetic &amp; solvability">Math-Audited${paper.auditMeta.patchedCount ? ` (${paper.auditMeta.patchedCount} fixed)` : ""}</span>`
        : ""
      }
        </div>
        ${instructionsHtml
        ? `<div class="instructions-box"><strong>General Instructions:</strong><ul>${instructionsHtml}</ul></div>`
        : ""
      }
        ${paper.predictionDisclaimer
        ? `<div class="instructions-box" style="margin-top:0.55rem; border-color:rgba(245,158,11,0.45);"><strong>Note:</strong> ${escapeHtml(paper.predictionDisclaimer)}</div>`
        : ""
      }
        ${paper.unitWeightageSummary && Object.keys(paper.unitWeightageSummary).length
        ? `<div class="instructions-box no-print" style="margin-top:0.55rem;"><strong>Official Unit / Chapter Marks Distribution:</strong> <span class="muted">${Object.entries(paper.unitWeightageSummary).map(([u, m]) => `${escapeHtml(u)}: ${escapeHtml(m)}M`).join(" · ")}</span></div>`
        : ""
      }
      </div>
      ${sectionsHtml}
      <div class="print-only-marking ${includeMarking ? "include-marking" : ""}">
        <div class="paper-header">
          <h1>${escapeHtml(paper.answerKeyTitle || (paper.sourceOrigin === "official_board_sqp" ? `OFFICIAL MARKING SCHEME & SOLUTIONS (${paper.qpCode || paper.setLabel || "SET-A"})` : `SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS (${paper.qpCode || paper.setLabel || "SET-A"})`))}</h1>
          <div class="paper-meta-row">
            <span><strong>${escapeHtml(paper.exam)} — ${escapeHtml(paper.subject)}</strong></span>
            <span><strong>Maximum Marks:</strong> ${escapeHtml(paper.maxMarks ?? 70)}</span>
          </div>
        </div>
        ${markingSchemeHtml}
      </div>
    `;
  }

  function getSelectedBundlePapers() {
    if (!state.papers.length) return [];
    if (state.selectedDownloadIndices instanceof Set && state.selectedDownloadIndices.size > 0) {
      return state.papers.filter((_, idx) => state.selectedDownloadIndices.has(idx));
    }
    const val = el.downloadCountSelect?.value || "all";
    if (val === "all") return state.papers;
    const count = Math.max(1, Math.min(Number(val) || state.papers.length, state.papers.length));
    return state.papers.slice(0, count);
  }

  function renderDownloadSetChecklist() {
    if (!el.downloadSetChecklist) return;
    const total = state.papers.length;
    if (!total) {
      el.downloadSetChecklist.classList.add("hidden");
      el.downloadSetChecklist.innerHTML = "";
      return;
    }
    if (!(state.selectedDownloadIndices instanceof Set) || state.selectedDownloadIndices.size === 0) {
      state.selectedDownloadIndices = new Set(state.papers.map((_, i) => i));
    }
    el.downloadSetChecklist.classList.remove("hidden");
    el.downloadSetChecklist.innerHTML =
      `<span class="set-types-label">Included in PDF / DOCX download:</span>` +
      state.papers
        .map((p, idx) => {
          const checked = state.selectedDownloadIndices.has(idx);
          const lbl = p.setLabel || `Paper ${idx + 1}`;
          const focus = p.focusTitle || "";
          return `<label class="download-set-item"><input type="checkbox" data-dl-idx="${idx}" ${checked ? "checked" : ""} /><span><strong>${escapeHtml(lbl)}${focus ? ":" : ""}</strong> ${escapeHtml(focus)}</span></label>`;
        })
        .join("");

    el.downloadSetChecklist.querySelectorAll('input[type="checkbox"][data-dl-idx]').forEach((cb) => {
      cb.addEventListener("change", () => {
        const idx = Number(cb.dataset.dlIdx);
        if (!state.selectedDownloadIndices) state.selectedDownloadIndices = new Set();
        if (cb.checked) {
          state.selectedDownloadIndices.add(idx);
        } else if (state.selectedDownloadIndices.size > 1) {
          state.selectedDownloadIndices.delete(idx);
        } else {
          cb.checked = true;
          return;
        }
        if (el.downloadCountSelect) {
          const selCnt = state.selectedDownloadIndices.size;
          el.downloadCountSelect.value = selCnt === state.papers.length ? "all" : String(selCnt);
        }
        syncExportCountControls(false);
      });
    });
  }

  function syncExportCountControls(applySelectToChecklist = false) {
    const total = state.papers.length;
    if (!el.downloadCountSelect) return;
    const val = el.downloadCountSelect.value || "all";
    const allOpt = el.downloadCountSelect.querySelector('option[value="all"]');
    if (allOpt) allOpt.textContent = total ? `All Generated (${total} ${total === 1 ? "Set" : "Sets"})` : "All Generated";
    Array.from(el.downloadCountSelect.options).forEach((opt) => {
      if (opt.value !== "all") {
        opt.disabled = total > 0 && Number(opt.value) > total;
      }
    });
    if (val !== "all" && total > 0 && Number(val) > total) {
      el.downloadCountSelect.value = "all";
    }
    if (applySelectToChecklist && total > 0) {
      const selVal = el.downloadCountSelect.value;
      const targetCnt = selVal === "all" ? total : Math.max(1, Math.min(Number(selVal) || total, total));
      state.selectedDownloadIndices = new Set(Array.from({ length: targetCnt }, (_, i) => i));
    }
    renderDownloadSetChecklist();
    const selectedCnt = getSelectedBundlePapers().length || total;
    if (el.printAllBtn) {
      el.printAllBtn.textContent =
        selectedCnt <= 1 ? "Download 1 Selected (PDF)" : selectedCnt === total && total === 5 ? "Download All 5 (PDF)" : `Download ${selectedCnt} Selected (PDF)`;
    }
    if (el.exportDocxBtn) {
      el.exportDocxBtn.textContent =
        selectedCnt <= 1 ? "1 Selected (.DOCX)" : selectedCnt === total && total === 5 ? "All 5 (.DOCX)" : `${selectedCnt} Selected (.DOCX)`;
    }
  }

  function renderQualityReport(rawPaper) {
    if (!el.qualityReportPanel) return;
    if (!rawPaper) {
      el.qualityReportPanel.classList.add("hidden");
      return;
    }
    const qa =
      rawPaper.qualityReport ||
      (window.EXAMPOINT_BROWSER_CLIENT?.computeQualityReportBrowser
        ? window.EXAMPOINT_BROWSER_CLIENT.computeQualityReportBrowser(rawPaper)
        : null);
    if (!qa) {
      el.qualityReportPanel.classList.add("hidden");
      return;
    }
    el.qualityReportPanel.classList.remove("hidden");
    el.qualityReportPanel.classList.toggle("qa-blocked", !qa.ready);

    const bd = qa.breakdown || {};
    const metricLabels = [
      ["patternCompliance", "Exam Pattern"],
      ["syllabusAndCoverage", "Syllabus & Chapters"],
      ["pyqAuthenticity", "PYQ Evidence"],
      ["mathPhysicsAccuracy", "Math / Physics Solver"],
      ["diversityAndQuality", "Diversity & Clarity"],
      ["answerKeyAccuracy", "Answer Key Integrity"],
      ["pdfPresentation", "PDF Notation"],
    ];
    const metricsHtml = metricLabels
      .map(([k, lbl]) => {
        const m = bd[k] || { score: 0, max: 10 };
        return `<div class="qa-metric-box"><strong>${lbl}:</strong> ${escapeHtml(m.score)} / ${escapeHtml(m.max)}</div>`;
      })
      .join("");
    const critHtml = (qa.criticalErrors || []).length
      ? `<div style="margin-top:0.5rem;"><strong>Critical Blockers (${qa.criticalErrors.length}):</strong><ul class="qa-err-list">${qa.criticalErrors
        .slice(0, 8)
        .map((e) => `<li>${escapeHtml(e)}</li>`)
        .join("")}</ul></div>`
      : "";
    const warnHtml = (qa.warnings || []).length
      ? `<div class="muted small" style="margin-top:0.45rem;"><strong>Warnings:</strong> ${escapeHtml(qa.warnings.slice(0, 3).join(" | "))}</div>`
      : "";
    const vstats = qa.verificationStats || {};
    const vSummary = vstats.totalQuestions
      ? `<span class="pill">${vstats.independentlyVerified || 0} Solver-Verified · ${vstats.manualReviewNeeded || 0} Manual Review · ${vstats.failedVerification || 0} Failed</span>`
      : "";
    const ivr = qa.internalVerificationReport || null;
    const ivrHtml = ivr
      ? `<div class="info-box small" style="margin-top:0.65rem;">
          <strong>Internal PYQ &amp; Accuracy Verification Report (${escapeHtml(ivr.windowYears || 15)}-Yr Main-Board Window):</strong>
          Uploaded PYQ Papers: <strong>${escapeHtml(ivr.totalPyqPapersUploaded ?? 0)}</strong> (Excluded Sample/Compartment: <strong>${escapeHtml(ivr.excludedNonBoardRecords ?? 0)}</strong>) · Extracted PYQs: <strong>${escapeHtml(ivr.totalQuestionsExtracted ?? 0)}</strong> · Avg OCR Confidence: <strong>${escapeHtml(ivr.averageOcrConfidence ?? 0)}</strong> · Paper Verified-Source Qs: <strong>${escapeHtml(ivr.questionsWithVerifiedSources ?? 0)}</strong> · Unverified Qs: <strong>${escapeHtml(ivr.unverifiedQuestions ?? 0)}</strong> · Exact Duplicates: <strong>${escapeHtml(ivr.exactDuplicatesDetected?.historicalClusters ?? 0)}</strong> hist / <strong>${escapeHtml(ivr.exactDuplicatesDetected?.intraPaperOverlaps ?? 0)}</strong> intra · Conceptual Similarities: <strong>${escapeHtml(ivr.conceptualSimilaritiesDetected ?? 0)}</strong>
          ${(ivr.missingYears || []).length ? `<div class="muted" style="margin-top:0.25rem;"><strong>Missing Board Years in Window:</strong> ${escapeHtml(ivr.missingYears.join(", "))}</div>` : ""}
        </div>`
      : "";

    el.qualityReportPanel.innerHTML = `
      <div class="qa-report-head">
        <div>
          <h3 style="margin:0;">Automated 100-Point Quality Assurance Report</h3>
          <div class="muted small">Deterministic checks across official structure, SymPy/Physics verification, syllabus &amp; PYQ evidence ${vSummary}</div>
        </div>
        <span class="qa-score-badge ${qa.ready ? "ready" : "blocked"}">${escapeHtml(qa.score)} / 100 · ${escapeHtml(qa.statusLabel)}</span>
      </div>
      <div class="qa-bars-grid">${metricsHtml}</div>
      ${ivrHtml}
      ${critHtml}
      ${warnHtml}
    `;
  }

  // Rendering: Sample Paper Studio
  function renderPaper() {
    syncExportCountControls(false);
    renderPaperSwitcher();
    const rawPaper = getActivePaper();
    if (!rawPaper) {
      el.paperSheet.innerHTML = `<p class="muted">No sample paper generated yet.</p>`;
      renderQualityReport(null);
      return;
    }
    renderQualityReport(rawPaper);
    el.paperBadge.textContent =
      state.currentMode === "live" ? `${state.papers.length} AI Sets` : `${state.papers.length} Preview Sets`;
    el.paperSheet.innerHTML = buildPaperSheetHtml(rawPaper, { interactive: true, paperIndex: state.activePaperIndex });

    updateQuizScore();

    // Wire MCQ option clicks
    el.paperSheet.querySelectorAll(".option-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!el.practiceModeToggle.checked) return;
        const qKey = btn.dataset.qkey;
        const activeAnswers = getActiveQuizAnswers();
        if (activeAnswers[qKey] !== undefined) return;
        activeAnswers[qKey] = btn.dataset.opt;
        renderPaper();
      });
    });

    // Wire individual solution toggles
    el.paperSheet.querySelectorAll(".toggle-sol-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const box = document.getElementById(btn.dataset.target);
        if (!box) return;
        const willHide = !box.classList.contains("hidden");
        box.classList.toggle("hidden", willHide);
        btn.textContent = willHide ? "Show Answer & Solution" : "Hide Solution";
      });
    });

    // Wire inline question editing, section & single-question regeneration
    el.paperSheet.querySelectorAll(".edit-q-btn").forEach((btn) => {
      btn.addEventListener("click", () => openQuestionEditModal(Number(btn.dataset.qnum)));
    });
    el.paperSheet.querySelectorAll(".regen-q-btn").forEach((btn) => {
      btn.addEventListener("click", () => regenerateSingleQuestion(Number(btn.dataset.qnum)));
    });
    el.paperSheet.querySelectorAll(".regen-sec-btn").forEach((btn) => {
      btn.addEventListener("click", () => regenerateSection(Number(btn.dataset.secidx)));
    });
  }

  let _editingQNum = null;
  function findQuestionInPaper(paper, qNum) {
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        if (Number(q.number) === Number(qNum)) return q;
      }
    }
    return null;
  }

  function openQuestionEditModal(qNum) {
    const paper = getActivePaper();
    const q = findQuestionInPaper(paper, qNum);
    if (!q || !el.questionEditModal) return;
    _editingQNum = qNum;
    el.questionEditMeta.textContent = `Q${qNum} · ${q.chapter || ""} (${q.marks || 1} Marks · ${q.type || "Question"})`;
    el.editQText.value = q.questionText || "";
    el.editQOptions.value = (q.options || []).join("\n");
    el.editQAnswer.value = q.correctAnswer || "";
    el.editQSolution.value = q.stepByStepSolution || "";
    el.editQOrText.value = q.orQuestion?.questionText || "";
    el.questionEditModal.classList.remove("hidden");
  }

  function closeQuestionEditModal() {
    _editingQNum = null;
    el.questionEditModal?.classList.add("hidden");
  }

  async function saveEditedQuestion() {
    const paper = getActivePaper();
    const q = findQuestionInPaper(paper, _editingQNum);
    if (!paper || !q) return;
    q.questionText = el.editQText.value.trim();
    const opts = el.editQOptions.value
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    q.options = opts;
    q.correctAnswer = el.editQAnswer.value.trim();
    q.stepByStepSolution = el.editQSolution.value.trim();
    const orTxt = el.editQOrText.value.trim();
    if (orTxt) {
      q.orQuestion = {
        ...(q.orQuestion || {}),
        questionText: orTxt,
      };
    } else {
      q.orQuestion = null;
    }

    const activeIdx = state.activePaperIndex;
    if (!state.staticHostMode) {
      try {
        const resp = await fetch("./api/paper/validate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            paper,
            isBoardStandard: el.questionsPerPaperSelect?.value === "board-standard",
          }),
        });
        const data = await resp.json();
        if (resp.ok && data.paper) {
          state.papers[activeIdx] = data.paper;
        }
      } catch (_) { }
    } else if (window.EXAMPOINT_BROWSER_CLIENT?.computeQualityReportBrowser) {
      paper.qualityReport = window.EXAMPOINT_BROWSER_CLIENT.computeQualityReportBrowser(paper);
    }
    closeQuestionEditModal();
    renderPaper();
    showBanner(`Updated Q${q.number} and re-ran independent validation & QA scoring.`, "success");
  }

  async function regenerateSingleQuestion(qNum) {
    const paper = getActivePaper();
    if (!paper) return;
    if (!hasLiveKey()) {
      openApiModal();
      return;
    }
    const instruction = window.prompt(
      `Regenerate Q${qNum} (${paper.subject}): enter any guidance (e.g. 'use Bayes theorem instead' or leave default):`,
      "Generate a fresh, unambiguous, syllabus-compliant replacement question distinct from other questions."
    );
    if (instruction === null) return;
    showBanner(`Regenerating & verifying Q${qNum} with math/physics audit...`, "info");
    try {
      let data;
      if (state.staticHostMode) {
        data = await window.EXAMPOINT_BROWSER_CLIENT.regenerateSingleQuestionBrowser({
          paper,
          questionNumber: qNum,
          instruction,
          model: el.modelSelect.value,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/paper/regenerate-question", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            paper,
            questionNumber: qNum,
            instruction,
            model: el.modelSelect.value,
            apiKey: getSavedApiKey(),
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      state.papers[state.activePaperIndex] = data.paper;
      closeQuestionEditModal();
      renderPaper();
      showBanner(`Q${qNum} regenerated, re-verified, and Quality Report updated (${data.qualityReport?.score ?? "?"}/100).`, "success");
    } catch (err) {
      showBanner(`Failed to regenerate Q${qNum}: ${err.message}`, "error");
    }
  }

  let _stagedPyqPreview = null;
  let _stagedSourceBase64 = "";

  function buildAutoVerifyBadgeHtml(q) {
    const st = String(q?.autoVerifyStatus || "").trim();
    if (!st) return "";
    const cls = st === "Verified" ? "verified" : (st === "Failed verification" ? "failed" : "manual");
    const histCnt = Array.isArray(q?.correctionHistory) ? q.correctionHistory.length : 0;
    return `<span class="q-verify-pill ${cls}" title="Automatic PDF Verifier status${histCnt ? ` · ${histCnt} reprocessing attempt(s)` : ""}">PDF Check: ${escapeHtml(st)}</span>`;
  }

  function buildCorrectionHistoryHtml(q) {
    const hist = Array.isArray(q?.correctionHistory) ? q.correctionHistory : [];
    const repIssues = Array.isArray(q?.autoVerifyReport?.issues) ? q.autoVerifyReport.issues : [];
    if (!hist.length && !repIssues.length) return "";
    const issueHtml = repIssues.length
      ? `<div class="small" style="color:#f59e0b; margin-top:0.2rem;">Checks flagged: ${escapeHtml(repIssues.map((i) => i.message).join(" | "))}</div>`
      : "";
    const histHtml = hist.length
      ? `<details class="small" style="margin-top:0.25rem;"><summary class="muted">Correction History (${hist.length} attempt${hist.length === 1 ? "" : "s"})</summary><ul style="margin:0.25rem 0 0 1.1rem;">${hist.map((h) => `<li>Attempt #${escapeHtml(h.attempt)}: ${escapeHtml(h.previousStatus)} → ${escapeHtml(h.candidateStatus)} (${escapeHtml(h.actionTaken)}${(h.appliedFields || []).length ? `: ${escapeHtml(h.appliedFields.join(", "))}` : ""}${h.rejectedReason ? ` · ${escapeHtml(h.rejectedReason)}` : ""})</li>`).join("")}</ul></details>`
      : "";
    return issueHtml + histHtml;
  }

  function buildDocAuthenticityBadgeHtml(status) {
    const st = String(status || "Unverified").trim() || "Unverified";
    const cls = st === "Officially verified"
      ? "verified"
      : (st === "Rejected" ? "failed" : "manual");
    return `<span class="q-verify-pill ${cls}" title="Document authenticity status">${escapeHtml(st)}</span>`;
  }

  function buildPyqQuestionCardHtml(q) {
    const vst = q.verificationStatus || "pending_review";
    const badgeCls = vst === "verified" ? "verified" : vst === "flagged_uncertain" ? "failed" : "manual";
    const codeParts = [
      q.examYear || "Year Unspecified",
      q.paperCode ? `Code ${q.paperCode}` : (q.paperSetCode || ""),
      q.setNumber ? `Set ${q.setNumber}` : "",
      `${q.marks || 1}M`,
    ].filter(Boolean).join(" · ");
    const hasBBox = Array.isArray(q.sourceBBox) && q.sourceBBox.length === 4;
    const rawDiffHtml = q.wasTextCorrected && q.rawExtractedText
      ? `<details class="small" style="margin-top:0.25rem;"><summary class="muted">Original Raw Extraction (Pre-Correction Snapshot)</summary><div class="small muted" style="white-space:pre-line; padding:0.35rem 0.5rem; border-left:2px solid rgba(148,163,184,0.35); margin-top:0.2rem;">${escapeHtml(q.rawExtractedText)}</div></details>`
      : "";
    return `
      <div class="concept-item" data-pyqid="${escapeHtml(q.id)}">
        <div class="concept-head">
          <strong>${q.originalQNo ? `${escapeHtml(q.originalQNo)} · ` : ""}${escapeHtml(q.chapter || "General")} ${q.topic ? `· ${escapeHtml(q.topic)}` : ""}</strong>
          <div style="display:flex; gap:0.35rem; flex-wrap:wrap; align-items:center;">
            ${buildDocAuthenticityBadgeHtml(q.docAuthenticityStatus)}
            ${buildAutoVerifyBadgeHtml(q)}
            <span class="q-verify-pill ${badgeCls}">${escapeHtml(vst)}</span>
            <span class="freq-badge">${escapeHtml(codeParts)}</span>
          </div>
        </div>
        <div style="font-size:0.9rem; margin:0.35rem 0; white-space:pre-line;">${formatMathHtml(q.questionText)}</div>
        ${renderQuestionDiagramSvg(q)}
        <div class="small muted">Source: ${escapeHtml(q.sourcePdf || "Upload")} (Page ${escapeHtml(q.pageNumber || 1)}${hasBBox ? ` · Loc [${q.sourceBBox.join(",")}]` : ""}) ${q.diagramAssetPath ? `· Diagram: ${escapeHtml(q.diagramAssetPath.split("/").pop())}` : ""} · Kind: ${escapeHtml(q.repetitionKind || "Exact historical PYQ")} ${q.verifiedAnswer ? `· Ans: ${formatMathHtml(q.verifiedAnswer)}` : ""}</div>
        ${rawDiffHtml}
        ${q.reviewReason ? `<div class="small" style="color:#f59e0b; margin-top:0.25rem;">Flag Reason: ${escapeHtml(q.reviewReason)}</div>` : ""}
        ${buildCorrectionHistoryHtml(q)}
        <div class="no-print" style="display:flex; flex-wrap:wrap; gap:0.4rem; margin-top:0.45rem;">
          <button type="button" class="btn btn-secondary pyq-edit-btn" data-qid="${escapeHtml(q.id)}" style="padding:0.26rem 0.55rem; font-size:0.76rem;" title="Edit this extracted question manually to correct wording, options, answer or metadata">Edit</button>
          <button type="button" class="btn btn-secondary pyq-action-btn" data-qid="${escapeHtml(q.id)}" data-status="verified" style="padding:0.26rem 0.55rem; font-size:0.76rem;">Approve</button>
          <button type="button" class="btn btn-ghost pyq-action-btn" data-qid="${escapeHtml(q.id)}" data-status="flagged_uncertain" style="padding:0.26rem 0.55rem; font-size:0.76rem;">Flag Diagram / Text</button>
          <button type="button" class="btn btn-accent pyq-fix-one-btn" data-qid="${escapeHtml(q.id)}" data-src="${escapeHtml(q.sourcePdf || "")}" style="padding:0.26rem 0.55rem; font-size:0.76rem;">Fix Now (AI)</button>
          <button type="button" class="btn btn-danger-ghost pyq-delete-btn" data-qid="${escapeHtml(q.id)}" style="padding:0.26rem 0.55rem; font-size:0.76rem; margin-left:auto;">Delete</button>
        </div>
      </div>`;
  }

  function wirePyqQuestionCardActions(containerEl) {
    if (!containerEl) return;
    containerEl.querySelectorAll(".pyq-edit-btn").forEach((btn) => {
      btn.addEventListener("click", () => openPyqEditModal(Number(btn.dataset.qid)));
    });
    containerEl.querySelectorAll(".pyq-action-btn").forEach((btn) => {
      btn.addEventListener("click", () => verifyPyqRecord(Number(btn.dataset.qid), btn.dataset.status));
    });
    containerEl.querySelectorAll(".pyq-fix-one-btn").forEach((btn) => {
      btn.addEventListener("click", () => repairFlaggedQuestions({ questionIds: [Number(btn.dataset.qid)], sourcePdf: btn.dataset.src || "", autoVerify: true }));
    });
    containerEl.querySelectorAll(".pyq-delete-btn").forEach((btn) => {
      btn.addEventListener("click", () => deletePyqRecord(Number(btn.dataset.qid)));
    });
  }

  let _editingPyqId = null;
  let _lastPostCheckContext = null;

  function renderPyqPostCheckCard(result = {}) {
    if (!el.pyqPostCheckCard) return;
    const sources = Array.isArray(result.sources) ? result.sources : [];
    const flagged = Array.isArray(result.remainingFlagged) ? result.remainingFlagged : [];
    const checked = Number(result.checkedCount || 0);
    const corrected = Number(result.correctedCount || 0);
    const verified = Number(result.verifiedCount || 0);
    const pending = Number(result.pendingCount || 0);
    const deepNote = result.deterministicOnly
      ? "Deterministic check + source-backed re-extraction ran (no API key was configured, so AI vision repair was skipped)."
      : "Deterministic cleanup + independent source-backed verification/reprocessing ran automatically.";
    _lastPostCheckContext = {
      sources,
      checkedCount: checked,
      correctedCount: corrected,
      verifiedCount: verified,
      pendingCount: pending,
      deterministicOnly: Boolean(result.deterministicOnly),
      note: result.note || "",
      remainingFlagged: flagged,
    };
    el.pyqPostCheckCard.classList.remove("hidden");
    if (el.pyqPostCheckSubtitle) {
      el.pyqPostCheckSubtitle.textContent = `Double-checked ${checked} extracted question(s) across ${sources.length || "the uploaded"} source(s). ${deepNote}${result.note ? ` ${result.note}` : ""}`;
    }
    if (el.pyqPostCheckSummary) {
      el.pyqPostCheckSummary.innerHTML = `
        <div class="qa-bars-grid" style="margin-bottom:0.55rem;">
          <div class="qa-metric-box"><strong>Checked:</strong> ${escapeHtml(checked)}</div>
          <div class="qa-metric-box"><strong>Safe auto-fixes applied:</strong> ${escapeHtml(corrected)}</div>
          <div class="qa-metric-box"><strong>Verified clean:</strong> ${escapeHtml(verified)}</div>
          <div class="qa-metric-box"><strong>Pending:</strong> ${escapeHtml(pending)}</div>
          <div class="qa-metric-box"><strong>Needs your edit:</strong> ${escapeHtml(flagged.length)}</div>
        </div>
        ${flagged.length
          ? `<div class="info-box small"><strong>Action needed:</strong> ${flagged.length} question(s) could not be fully corrected automatically. Click <strong>Edit &amp; Fix</strong> below to make them accurate and mark them verified.</div>`
          : `<div class="info-box small"><strong>Double-check passed:</strong> all extracted questions are clean and verified. You can still click <strong>Edit</strong> on any question card if you want to refine wording or metadata.</div>`}`;
    }
    if (el.pyqPostCheckEditFirstBtn) {
      el.pyqPostCheckEditFirstBtn.classList.toggle("hidden", flagged.length === 0);
      el.pyqPostCheckEditFirstBtn.textContent = flagged.length ? `Edit Flagged Question (${flagged.length})` : "Edit Flagged Question";
    }
    if (el.pyqPostCheckFlaggedList) {
      el.pyqPostCheckFlaggedList.innerHTML = flagged.length
        ? flagged
            .map(
              (q) => `<div class="concept-item" data-pyqid="${escapeHtml(q.id)}">
                <div class="concept-head">
                  <strong>${escapeHtml(q.originalQNo || "Question")} · ${escapeHtml(q.sourcePdf || "Upload")}${q.pageNumber ? ` (Page ${escapeHtml(q.pageNumber)})` : ""}</strong>
                  <span class="q-verify-pill failed">Needs Edit</span>
                </div>
                <div class="small" style="margin:0.25rem 0; white-space:pre-line;">${escapeHtml(String(q.questionText || "").slice(0, 320))}${String(q.questionText || "").length > 320 ? "..." : ""}</div>
                ${(q.issues || []).length ? `<div class="small" style="color:#f59e0b;">${escapeHtml((q.issues || []).slice(0, 5).join(" | "))}</div>` : ""}
                <div class="no-print" style="margin-top:0.35rem;">
                  <button type="button" class="btn btn-accent small pyq-post-edit-btn" data-qid="${escapeHtml(q.id)}" style="padding:0.26rem 0.6rem; font-size:0.78rem;">Edit &amp; Fix</button>
                </div>
              </div>`
            )
            .join("")
        : "";
      el.pyqPostCheckFlaggedList.querySelectorAll(".pyq-post-edit-btn").forEach((btn) => {
        btn.addEventListener("click", () => openPyqEditModal(Number(btn.dataset.qid)));
      });
    }
  }

  function refreshPostCheckAfterEdit() {
    const ctx = _lastPostCheckContext;
    if (!ctx) return;
    const srcSet = new Set((ctx.sources || []).map((s) => String(s || "").trim()));
    if (!srcSet.size) return;
    const flaggedToItem = (q) => {
      const issues = [];
      for (const it of q.autoVerifyReport?.issues || []) {
        if (it?.message) issues.push(String(it.message));
      }
      if (!issues.length && q.reviewReason) issues.push(...String(q.reviewReason).split("|").map((s) => s.trim()).filter(Boolean));
      return {
        id: q.id,
        sourcePdf: q.sourcePdf || "",
        originalQNo: q.originalQNo || "",
        pageNumber: q.pageNumber || 1,
        questionText: String(q.questionText || ""),
        issues,
      };
    };
    const liveById = new Map(_latestBankAllQuestions.map((q) => [Number(q.id), q]));

    // Keep previously reported flagged items even when an active bank filter hides them
    // from the current loaded list; drop them only once the live record is actually verified/clean.
    const merged = new Map();
    for (const item of ctx.remainingFlagged || []) {
      const qid = Number(item?.id);
      if (!qid) continue;
      const live = liveById.get(qid);
      if (live) {
        if (live.verificationStatus === "verified" && !live.needsManualReview) continue;
        merged.set(qid, flaggedToItem(live));
      } else {
        merged.set(qid, item);
      }
    }
    for (const q of _latestBankAllQuestions) {
      if (!srcSet.has(String(q.sourcePdf || "").trim())) continue;
      if (q.verificationStatus === "flagged_uncertain" || q.needsManualReview) {
        merged.set(Number(q.id), flaggedToItem(q));
      }
    }
    const remainingFlagged = [...merged.values()];
    const scopedLive = _latestBankAllQuestions.filter((q) => srcSet.has(String(q.sourcePdf || "").trim()));
    const verifiedLive = scopedLive.filter((q) => q.verificationStatus === "verified").length;
    const useLive = scopedLive.length > 0;
    const verifiedNow = useLive ? verifiedLive : Number(ctx.verifiedCount || 0);
    const pendingNow = useLive
      ? Math.max(0, scopedLive.length - verifiedLive - remainingFlagged.length)
      : Math.max(0, Number(ctx.pendingCount || 0));
    renderPyqPostCheckCard({
      ...ctx,
      verifiedCount: verifiedNow,
      pendingCount: pendingNow,
      remainingFlagged,
    });
  }

  function openPyqEditModal(qid) {
    const q = _latestBankAllQuestions.find((x) => Number(x.id) === Number(qid));
    if (!q || !el.pyqEditModal) {
      showBanner("Question details are not loaded yet. Refresh the PYQ Bank and try again.", "error");
      return;
    }
    _editingPyqId = Number(qid);
    if (el.pyqEditMeta) {
      el.pyqEditMeta.textContent = `${q.originalQNo ? `${q.originalQNo} · ` : ""}${q.examYear || "Year?"} · ${q.sourcePdf || "Upload"} (Page ${q.pageNumber || 1}) · Status: ${q.verificationStatus || "pending_review"}`;
    }
    const issueList = [];
    for (const it of q.autoVerifyReport?.issues || []) {
      if (it?.message) issueList.push(String(it.message));
    }
    if (q.reviewReason) {
      for (const part of String(q.reviewReason).split("|")) {
        const p = part.trim();
        if (p && !issueList.includes(p)) issueList.push(p);
      }
    }
    if (el.pyqEditIssues) {
      if (issueList.length) {
        el.pyqEditIssues.innerHTML = `<strong>Detected issues to correct:</strong><ul style="margin:0.3rem 0 0 1.1rem;">${issueList.slice(0, 8).map((m) => `<li>${escapeHtml(m)}</li>`).join("")}</ul>`;
        el.pyqEditIssues.classList.remove("hidden");
      } else {
        el.pyqEditIssues.innerHTML = "";
        el.pyqEditIssues.classList.add("hidden");
      }
    }
    el.pyqEditQText.value = q.questionText || "";
    el.pyqEditOptions.value = (q.options || []).join("\n");
    el.pyqEditAnswer.value = q.verifiedAnswer || "";
    el.pyqEditSolution.value = q.solutionText || "";
    el.pyqEditChapter.value = q.chapter || "";
    el.pyqEditTopic.value = q.topic || "";
    el.pyqEditMarks.value = q.marks != null ? String(q.marks) : "";
    el.pyqEditYear.value = q.examYear != null ? String(q.examYear) : "";
    el.pyqEditSetCode.value = q.paperSetCode || [q.paperCode, q.setNumber].filter(Boolean).join("/") || "";
    el.pyqEditQNo.value = q.originalQNo || "";
    el.pyqEditModal.classList.remove("hidden");
    el.pyqEditQText?.focus();
  }

  function closePyqEditModal() {
    _editingPyqId = null;
    el.pyqEditModal?.classList.add("hidden");
  }

  async function savePyqEdit(markVerified = true) {
    const qid = Number(_editingPyqId || 0);
    if (!qid) return;
    const questionText = el.pyqEditQText.value.trim();
    if (questionText.length < 4) {
      showBanner("Question text is too short. Please enter the complete question before saving.", "error");
      return;
    }
    const options = el.pyqEditOptions.value.split("\n").map((s) => s.trim()).filter(Boolean);
    const marksRaw = el.pyqEditMarks.value.trim();
    const yearRaw = el.pyqEditYear.value.trim();
    const patch = {
      questionText,
      options,
      verifiedAnswer: el.pyqEditAnswer.value.trim(),
      solutionText: el.pyqEditSolution.value.trim(),
      chapter: el.pyqEditChapter.value.trim(),
      topic: el.pyqEditTopic.value.trim(),
      marks: marksRaw ? Number(marksRaw) : undefined,
      examYear: yearRaw ? Number(yearRaw) : undefined,
      paperSetCode: el.pyqEditSetCode.value.trim(),
      originalQNo: el.pyqEditQNo.value.trim(),
    };
    const nextStatus = markVerified ? "verified" : "flagged_uncertain";
    const reviewReason = markVerified ? "" : "Kept flagged for review after manual edit.";
    if (el.pyqEditSaveVerifyBtn) el.pyqEditSaveVerifyBtn.disabled = true;
    if (el.pyqEditSaveFlagBtn) el.pyqEditSaveFlagBtn.disabled = true;
    try {
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.updatePyqRecordBrowser(qid, nextStatus, patch);
        if (!data) throw new Error(`PYQ record #${qid} not found in browser bank.`);
      } else {
        const resp = await fetch("./api/pyq/verify-record", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ questionId: qid, verificationStatus: nextStatus, reviewReason, ...patch }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      const savedQ = data?.question || {};
      closePyqEditModal();
      await loadPyqBank();
      refreshPostCheckAfterEdit();
      if (markVerified && savedQ.verificationStatus !== "verified") {
        showBanner(
          `Saved, but Q#${qid} stays flagged: ${savedQ.reviewReason || "remove Hindi text or fix the remaining issue before verifying."}`,
          "error"
        );
      } else if (markVerified) {
        showBanner(`Question #${qid} saved and marked verified.`, "success");
      } else {
        showBanner(`Question #${qid} saved and kept flagged for your review.`, "info");
      }
    } catch (err) {
      showBanner(`Could not save edited question: ${err.message}`, "error");
    } finally {
      if (el.pyqEditSaveVerifyBtn) el.pyqEditSaveVerifyBtn.disabled = false;
      if (el.pyqEditSaveFlagBtn) el.pyqEditSaveFlagBtn.disabled = false;
    }
  }

  async function updateDocumentAuthenticity(sourcePdf, opts = {}) {
    if (state.staticHostMode) {
      showBanner("Document authenticity registry is backed by the local Python server archive.", "info");
      return;
    }
    const examName = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const windowYears = Number(el.yearsSelect?.value || 15);
    let bodyPayload = {
      sourcePdf,
      examName,
      subject,
      windowYears,
      ...opts,
    };
    if (opts.promptForEvidence) {
      const urlIn = window.prompt(
        `Attach Official Board Evidence URL for ${sourcePdf}\n(Must be from cbse.gov.in, cbseacademic.nic.in, ncert.nic.in, jkbose.nic.in, etc. Leave blank to keep unconfirmed.)`,
        opts.currentUrl || ""
      );
      if (urlIn === null) return;
      const codeIn = window.prompt(`Confirm Paper Code / Set Number (optional, e.g. 65/1/2):`, opts.currentSet || "");
      if (codeIn === null) return;
      bodyPayload.officialSourceUrl = urlIn.trim();
      if (codeIn.trim()) bodyPayload.paperSetCode = codeIn.trim();
      if (urlIn.trim()) bodyPayload.requestedStatus = "Officially verified";
    }
    try {
      const resp = await fetch("./api/pyq/document-authenticity", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(bodyPayload),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      showBanner(
        `${sourcePdf}: Authenticity status -> ${data.authenticityStatus}. ${data.authenticityReason || ""}`,
        data.deniedOfficialPromotion ? "info" : "success"
      );
      await loadPyqBank();
    } catch (err) {
      showBanner(`Authenticity update failed: ${err.message}`, "error");
    }
  }

  function renderPdfVaults(allQs, exam, subject, srcDocsDetailed = []) {
    if (!el.pyqPdfVaultsContainer) return;
    const byPdf = new Map();
    const docMetaBySrc = new Map((srcDocsDetailed || []).map((d) => [String(d.sourcePdf || "").trim(), d]));
    for (const q of allQs) {
      const src = String(q.sourcePdf || "Uploaded_Paper").trim() || "Uploaded_Paper";
      if (!byPdf.has(src)) byPdf.set(src, []);
      byPdf.get(src).push(q);
    }

    if (el.pyqVaultSummarySubtitle) {
      el.pyqVaultSummarySubtitle.textContent = byPdf.size
        ? `${byPdf.size} dedicated PDF database(s) for ${exam} (${subject}) · ${allQs.length} unique questions total`
        : `No PDF databases created yet for ${exam} (${subject}). Drag & drop a PDF above and click Extract & Create PDF Database(s).`;
    }
    if (el.pyqAnalyticsSummaryTitle) {
      el.pyqAnalyticsSummaryTitle.textContent = `Cross-PDF Frequency Insights & Global Filter (${byPdf.size} PDFs · ${allQs.length} Questions)`;
    }

    if (!byPdf.size) {
      el.pyqPdfVaultsContainer.innerHTML = `<div class="info-box small">No extracted PDF databases yet for <strong>${escapeHtml(exam)} (${escapeHtml(subject)})</strong>. Upload a past paper PDF above — Exampoint AI will create a dedicated database for it right here.</div>`;
      return;
    }

    const cardsHtml = [...byPdf.entries()]
      .map(([srcName, list]) => {
        const sorted = [...list].sort((a, b) => {
          const na = Number(String(a.originalQNo || "").match(/\d+/)?.[0] || 9999);
          const nb = Number(String(b.originalQNo || "").match(/\d+/)?.[0] || 9999);
          return na - nb || Number(a.id || 0) - Number(b.id || 0);
        });
        const verCnt = sorted.filter((q) => q.verificationStatus === "verified").length;
        const flgCnt = sorted.filter((q) => q.verificationStatus === "flagged_uncertain").length;
        const pendCnt = sorted.filter((q) => (q.verificationStatus || "pending_review") === "pending_review").length;
        const yr = sorted.find((q) => q.examYear)?.examYear || null;
        const qpCode = sorted.find((q) => q.paperSetCode)?.paperSetCode || "";
        const pCodeOnly = sorted.find((q) => q.paperCode)?.paperCode || "";
        const sNumOnly = sorted.find((q) => q.setNumber)?.setNumber || "";
        const cat = sorted.find((q) => q.paperCategory)?.paperCategory || "main_board";
        const docRec = docMetaBySrc.get(srcName);
        const authSt = docRec?.authenticityStatus || sorted.find((q) => q.docAuthenticityStatus)?.docAuthenticityStatus || "Unverified";
        const authReason = docRec?.authenticityReason || "";
        const offUrl = docRec?.officialEvidence?.officialSourceUrl || sorted.find((q) => q.officialEvidence?.officialSourceUrl)?.officialEvidence?.officialSourceUrl || "";
        const chapters = [...new Set(sorted.map((q) => q.chapter).filter(Boolean))].slice(0, 4);
        const allVerified = verCnt === sorted.length && sorted.length > 0;

        return `
          <div class="pdf-vault-card" data-vault-src="${escapeHtml(srcName)}">
            <div class="pdf-vault-head">
              <div>
                <strong style="font-size:1rem;">${escapeHtml(srcName)}</strong>
                <div class="pdf-vault-meta">
                  <span class="freq-badge">${sorted.length} Unique Q(s)</span>
                  ${buildDocAuthenticityBadgeHtml(authSt)}
                  <span class="q-verify-pill ${allVerified ? "verified" : flgCnt ? "failed" : "manual"}">${verCnt}/${sorted.length} Verified${flgCnt ? ` · ${flgCnt} Flagged` : pendCnt ? ` · ${pendCnt} Pending` : ""}</span>
                  ${yr ? `<span class="pill small">Year ${escapeHtml(yr)}</span>` : ""}
                  ${pCodeOnly ? `<span class="pill small">Code ${escapeHtml(pCodeOnly)}</span>` : (qpCode ? `<span class="pill small">Code ${escapeHtml(qpCode)}</span>` : "")}
                  ${sNumOnly ? `<span class="pill small">Set ${escapeHtml(sNumOnly)}</span>` : ""}
                  <span class="pill small">${escapeHtml(cat === "main_board" ? "Main Board PYQ" : cat)}</span>
                  ${docRec?.archiveIntact ? `<span class="pill small">Original PDF Archived</span>` : ""}
                </div>
                ${authReason ? `<div class="small muted" style="margin-top:0.25rem;">${escapeHtml(authReason)}</div>` : ""}
                ${chapters.length ? `<div class="small muted" style="margin-top:0.25rem;">Chapters: ${escapeHtml(chapters.join(" · "))}</div>` : ""}
              </div>
              <div class="pdf-vault-actions">
                <button type="button" class="btn btn-primary small vault-sbs-btn" data-src="${escapeHtml(srcName)}">Review Side-by-Side</button>
                <button type="button" class="btn btn-secondary small vault-autoverify-btn" data-src="${escapeHtml(srcName)}" title="Independently compare all questions, equations, symbols, units, tables &amp; diagrams against original PDF">Auto-Verify PDF</button>
                <button type="button" class="btn btn-secondary small vault-auth-btn" data-src="${escapeHtml(srcName)}" data-url="${escapeHtml(offUrl)}" data-set="${escapeHtml(qpCode)}" title="Attach official board URL (cbseacademic.nic.in / cbse.gov.in) to confirm authenticity">Attach Official Proof</button>
                ${authSt !== "Rejected" ? `<button type="button" class="btn btn-ghost small vault-reject-doc-btn" data-src="${escapeHtml(srcName)}" title="Exclude sample, compartment, supplementary, or coaching paper from PYQ corpus">Reject Non-Board</button>` : ""}
                ${flgCnt ? `<button type="button" class="btn btn-accent small vault-fix-btn" data-src="${escapeHtml(srcName)}">Fix Flagged (${flgCnt})</button>` : ""}
                <button type="button" class="btn btn-secondary small vault-verify-btn" data-src="${escapeHtml(srcName)}" ${allVerified ? "disabled" : ""}>${allVerified ? "All Verified ✓" : "One-Stop Verify All"}</button>
                <button type="button" class="btn btn-secondary small vault-export-btn" data-src="${escapeHtml(srcName)}">Export PDF DB</button>
                <button type="button" class="btn btn-danger-ghost small vault-del-btn" data-src="${escapeHtml(srcName)}">Delete DB</button>
              </div>
            </div>
            <details class="pdf-vault-qs-drawer">
              <summary>Open Questions in This PDF Database (${sorted.length})</summary>
              <div class="concept-list" style="margin-top:0.65rem;">
                ${sorted.map(buildPyqQuestionCardHtml).join("")}
              </div>
            </details>
          </div>`;
      })
      .join("");

    el.pyqPdfVaultsContainer.innerHTML = cardsHtml;
    wirePyqQuestionCardActions(el.pyqPdfVaultsContainer);

    el.pyqPdfVaultsContainer.querySelectorAll(".vault-sbs-btn").forEach((b) =>
      b.addEventListener("click", () => openSideBySideModal(b.dataset.src || ""))
    );
    el.pyqPdfVaultsContainer.querySelectorAll(".vault-autoverify-btn").forEach((b) =>
      b.addEventListener("click", () => runAutoPdfVerification(b.dataset.src || ""))
    );
    el.pyqPdfVaultsContainer.querySelectorAll(".vault-auth-btn").forEach((b) =>
      b.addEventListener("click", () => updateDocumentAuthenticity(b.dataset.src || "", {
        promptForEvidence: true,
        currentUrl: b.dataset.url || "",
        currentSet: b.dataset.set || "",
      }))
    );
    el.pyqPdfVaultsContainer.querySelectorAll(".vault-reject-doc-btn").forEach((b) =>
      b.addEventListener("click", () => updateDocumentAuthenticity(b.dataset.src || "", {
        requestedStatus: "Rejected",
      }))
    );
    el.pyqPdfVaultsContainer.querySelectorAll(".vault-fix-btn").forEach((b) =>
      b.addEventListener("click", () => repairFlaggedQuestions({ sourcePdf: b.dataset.src || "", autoVerify: true }))
    );
    el.pyqPdfVaultsContainer.querySelectorAll(".vault-verify-btn").forEach((b) =>
      b.addEventListener("click", () => verifyAllPendingPyqs({ sourcePdfOverride: b.dataset.src || "" }))
    );
    el.pyqPdfVaultsContainer.querySelectorAll(".vault-del-btn").forEach((b) =>
      b.addEventListener("click", () => deletePyqByScope({ sourcePdf: b.dataset.src || "" }))
    );
    el.pyqPdfVaultsContainer.querySelectorAll(".vault-export-btn").forEach((b) =>
      b.addEventListener("click", () => {
        const src = b.dataset.src || "";
        const slug = src.replace(/\.[^.]+$/, "").replace(/[^a-z0-9]+/gi, "_").replace(/^_+|_+$/g, "") || "pdf_pyq";
        if (state.staticHostMode) {
          const subset = allQs.filter((q) => String(q.sourcePdf || "").trim() === src);
          downloadFile(
            `${slug}_database.json`,
            JSON.stringify({ databaseType: "single_pdf_database", sourcePdf: src, exam, subject, questionCount: subset.length, questions: subset }, null, 2),
            "application/json;charset=utf-8"
          );
        } else {
          window.open(`./api/pyq/export?exam=${encodeURIComponent(exam)}&subject=${encodeURIComponent(subject)}&sourcePdf=${encodeURIComponent(src)}`, "_blank");
        }
      })
    );
  }

  async function loadPyqBank() {
    if (!el.pyqEvidenceSummary || !el.pyqQuestionList) return;
    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const statusFilter = el.pyqStatusFilter?.value || "";
    const windowYears = Number(el.yearsSelect?.value || 15);
    try {
      let data;
      if (state.staticHostMode) {
        const cli = window.EXAMPOINT_BROWSER_CLIENT;
        data = {
          questions: cli.listPyqBankBrowser({ examName: exam, subject, statusFilter }),
          evidence: cli.analyzeEvidenceBrowser({ examName: exam, subject, windowYears }),
        };
      } else {
        const resp = await fetch(
          `./api/pyq/bank?exam=${encodeURIComponent(exam)}&subject=${encodeURIComponent(subject)}&status=${encodeURIComponent(statusFilter)}&windowYears=${encodeURIComponent(windowYears)}`
        );
        data = await resp.json();
      }
      const ev = data.evidence || {};
      const allQs = data.questions || [];
      const sourceDocs = [...new Set([...(ev.sourceDocuments || []), ...allQs.map((q) => q.sourcePdf).filter(Boolean)])];
      _latestBankAllQuestions = allQs;
      _latestBankSources = sourceDocs;
      const prevSourceFilter = el.pyqSourceFilter?.value || "";
      if (el.pyqSourceFilter) {
        el.pyqSourceFilter.innerHTML = `<option value="">All Source Documents (${sourceDocs.length})</option>` + sourceDocs
          .map((docName) => `<option value="${escapeHtml(docName)}">${escapeHtml(docName)}</option>`)
          .join("");
        el.pyqSourceFilter.value = sourceDocs.includes(prevSourceFilter) ? prevSourceFilter : "";
      }
      const selectedSource = el.pyqSourceFilter?.value || "";
      const qs = selectedSource ? allQs.filter((q) => String(q.sourcePdf || "") === selectedSource) : allQs;
      if (el.pyqBankBadge) el.pyqBankBadge.textContent = String(ev.verifiedQuestionCount ?? allQs.length);
      const flaggedInScope = qs.filter((q) => q.verificationStatus === "flagged_uncertain").length;
      if (el.pyqFixFlaggedBtn) {
        el.pyqFixFlaggedBtn.textContent = `Fix Flagged Qs (${flaggedInScope})`;
        el.pyqFixFlaggedBtn.classList.toggle("hidden", flaggedInScope === 0);
      }

      renderPdfVaults(allQs, exam, subject, ev.sourceDocumentsDetailed || []);

      const freqsHtml = (ev.conceptFrequencies || []).length
        ? `<div style="margin-top:0.75rem;"><strong>Verified Concept Frequencies:</strong><div class="concept-list" style="margin-top:0.45rem;">${ev.conceptFrequencies
          .slice(0, 8)
          .map(
            (c) => `<div class="concept-item"><div class="concept-head"><strong>${escapeHtml(c.concept)}</strong><span class="freq-badge">${escapeHtml(c.totalVerifiedAppearances)} yr(s) · ${escapeHtml(c.frequencyPercent)}%</span></div><div class="small muted">Years: ${escapeHtml((c.yearsList || []).join(", "))} (${escapeHtml(c.calculationNote || "")})</div></div>`
          )
          .join("")}</div></div>`
        : "";

      const winInfo = ev.windowInfo || {};
      const ocrSum = ev.ocrSummary || {};
      const repIndexHtml = (ev.questionRepetitionIndex || []).length
        ? `<div style="margin-top:0.75rem;"><strong>3-Category Question Repetition Analysis (Exact vs. Conceptual vs. Pattern — Strictly Separated):</strong><div class="concept-list" style="margin-top:0.45rem;">${ev.questionRepetitionIndex
          .slice(0, 12)
          .map((r) => {
            const ex = r.exactRepetition || {};
            const con = r.conceptualRepetition || {};
            const pat = r.patternRepetition || {};
            const fmtCatLine = (label, catObj) => {
              const cnt = Number(catObj?.totalPaperSetAppearances || 0);
              if (!cnt || (label === "Exact repetition" && cnt <= 1 && (con.totalPaperSetAppearances || pat.totalPaperSetAppearances))) return "";
              const yrs = (catObj.examinationYears || []).join(", ") || "Unspecified";
              const sameYrNotes = (catObj.sameYearMultiSetYears || []).length
                ? ` · Multi-set in same yr: ${escapeHtml(catObj.sameYearMultiSetYears.join(", "))}`
                : "";
              const refsTxt = (catObj.sourceReferences || [])
                .slice(0, 4)
                .map((s) => `${s.year || "Yr?"} [${s.paperCode || "Code?"}${s.setNumber ? ` Set ${s.setNumber}` : ""}] ${s.qNo || "Q?"} · ${s.sourcePdf || ""} ${s.pageRef || ""}`.trim())
                .join(" | ");
              const evSum = catObj.supportingEvidence?.summary || "";
              const conf = Number(catObj.matchingConfidence || 0);
              return `<div class="small" style="margin-top:0.25rem; padding:0.25rem 0.45rem; border-left:2px solid rgba(99,102,241,0.45);">
                <strong>${escapeHtml(label)}:</strong> ${escapeHtml(cnt)} paper-set appearance(s) across ${escapeHtml(catObj.totalDistinctYears || 0)} distinct year(s) [${escapeHtml(yrs)}]${sameYrNotes}${conf ? ` · Confidence ${escapeHtml((conf * 100).toFixed(0))}%` : ""}
                <div class="muted">${refsTxt ? `Sources: ${escapeHtml(refsTxt)}` : ""}${evSum ? ` · Evidence: ${escapeHtml(evSum)}` : ""}</div>
              </div>`;
            };
            return `<div class="concept-item">
                <div class="concept-head">
                  <strong>${escapeHtml(r.chapter || "General")} · ${escapeHtml(r.patternTag || "Pattern")} (${escapeHtml(r.matchCategory || "Standalone")})</strong>
                  <div style="display:flex; gap:0.3rem; flex-wrap:wrap;">
                    <span class="freq-badge">Exact: ${escapeHtml(r.exactRepetitionCount || 0)} (${escapeHtml(r.exactDistinctYearsCount ?? 0)} yr)</span>
                    <span class="freq-badge">Conceptual: ${escapeHtml(r.conceptualRepetitionCount || 0)} (${escapeHtml(r.conceptualDistinctYearsCount ?? 0)} yr)</span>
                    <span class="freq-badge">Pattern: ${escapeHtml(r.patternRepetitionCount || 0)} (${escapeHtml(r.patternDistinctYearsCount ?? 0)} yr)</span>
                  </div>
                </div>
                <div class="small" style="margin:0.25rem 0;">${formatMathHtml((r.questionText || "").slice(0, 190))}${(r.questionText || "").length > 190 ? "..." : ""}</div>
                ${fmtCatLine("Exact repetition", ex)}
                ${fmtCatLine("Conceptual repetition", con)}
                ${fmtCatLine("Pattern repetition", pat)}
              </div>`;
          })
          .join("")}</div></div>`
        : "";

      const mostRepeatedList = Array.isArray(ev.mostRepeatedQuestions) ? ev.mostRepeatedQuestions : [];
      if (el.pyqMostRepeatedSummary) {
        if (!mostRepeatedList.length) {
          el.pyqMostRepeatedSummary.innerHTML = `<p class="muted" style="margin:0;">${ev.sufficientData
            ? "No repeated questions detected yet across the analyzed documents."
            : "Not enough analyzed documents/questions yet to confirm repetitions. Upload at least two historical papers (or a ZIP archive containing multiple papers) to generate evidence-backed most repeated questions."}</p>`;
        } else {
          el.pyqMostRepeatedSummary.innerHTML = `<div class="concept-list">${mostRepeatedList.slice(0, 12).map((r) => {
            const refs = (r.sourceReferences || []).slice(0, 6).map((s) => {
              const yr = s.year || "Year?";
              const code = s.paperCode && s.paperCode !== "Unspecified" ? ` [${s.paperCode}]` : "";
              const setTxt = s.setNumber ? ` Set ${s.setNumber}` : "";
              const src = s.sourcePdf || "Upload";
              const pg = s.pageRef ? ` · ${s.pageRef}` : "";
              return `${yr}${code}${setTxt} · ${s.qNo || "Q?"} · ${src}${pg}`;
            }).join(" | ");
            const evSum = r.supportingEvidence?.summary || "";
            const conf = Number(r.matchingConfidence || 0);
            return `<div class="concept-item">
                <div class="concept-head">
                  <strong>${escapeHtml(r.matchCategory || "Repetition")} · ${escapeHtml(r.chapter || "General")}${r.topic ? ` · ${escapeHtml(r.topic)}` : ""}</strong>
                  <div style="display:flex; gap:0.3rem; flex-wrap:wrap;">
                    <span class="freq-badge">Exact: ${escapeHtml(r.exactRepetitionCount || 0)}</span>
                    <span class="freq-badge">Conceptual: ${escapeHtml(r.conceptualRepetitionCount || 0)}</span>
                    <span class="freq-badge">Pattern: ${escapeHtml(r.patternRepetitionCount || 0)}</span>
                  </div>
                </div>
                <div class="small" style="margin:0.25rem 0;">${formatMathHtml((r.questionText || "").slice(0, 220))}${(r.questionText || "").length > 220 ? "..." : ""}</div>
                <div class="small muted">Sources: ${escapeHtml(refs || "No source references available")}${evSum ? ` · Evidence: ${escapeHtml(evSum)}` : ""}${conf ? ` · Confidence ${escapeHtml((conf * 100).toFixed(0))}%` : ""}</div>
              </div>`;
          }).join("")}</div>`;
        }
      }

      el.pyqEvidenceSummary.innerHTML = `
        <div class="card-head" style="margin-bottom:0.5rem;">
          <div>
            <h2>Historical Evidence &amp; Internal QA Status — ${escapeHtml(exam)} (${escapeHtml(subject)})</h2>
            <p class="muted">${escapeHtml(ev.status || "Insufficient historical data")} · <strong>${escapeHtml(ev.verifiedQuestionCount || 0)}</strong> main-board Q(s) across <strong>${escapeHtml(ev.verifiedPaperCount || 0)}</strong> paper(s) (${escapeHtml(ev.approvedVerifiedCount || 0)} Verified · ${escapeHtml(ev.flaggedReviewCount || 0)} Flagged · Excluded Non-Board: ${escapeHtml(winInfo.excludedNonBoardCount || 0)})</p>
          </div>
          <span class="pill">${ev.sufficientData ? "Evidence Ready" : "Insufficient Data"}</span>
        </div>
        <div class="qa-bars-grid" style="margin-bottom:0.55rem;">
          <div class="qa-metric-box"><strong>Window:</strong> ${escapeHtml(winInfo.startYear || 2012)}–${escapeHtml(winInfo.endYear || 2026)} (${escapeHtml(winInfo.windowYears || windowYears)} Yrs)</div>
          <div class="qa-metric-box"><strong>Avg OCR Conf:</strong> ${escapeHtml(ocrSum.averageOcrConfidence ?? 0)}</div>
          <div class="qa-metric-box"><strong>Verified Sources:</strong> ${escapeHtml(ocrSum.verifiedSourceCount ?? 0)}</div>
          <div class="qa-metric-box"><strong>Exact Clusters:</strong> ${escapeHtml((ev.exactDuplicateClusters || []).length)}</div>
          <div class="qa-metric-box"><strong>Conceptual Clusters:</strong> ${escapeHtml((ev.conceptualClusters || []).length)}</div>
          <div class="qa-metric-box"><strong>Pattern Clusters:</strong> ${escapeHtml((ev.patternClusters || []).length)}</div>
          <div class="qa-metric-box"><strong>Incomplete Metadata:</strong> ${escapeHtml(ocrSum.incompleteMetadataCount ?? 0)}</div>
        </div>
        ${(winInfo.missingYears || []).length ? `<div class="small muted" style="margin-bottom:0.45rem;"><strong>Missing Board Years (${winInfo.missingYears.length}):</strong> ${escapeHtml(winInfo.missingYears.join(", "))}</div>` : ""}
        <div class="info-box small"><strong>Calculation Method:</strong> ${escapeHtml(ev.calculationMethod || "Only verified main-board appearances in uploaded historical papers are counted.")}</div>
        ${repIndexHtml}
        ${freqsHtml}
      `;

      el.pyqQuestionList.innerHTML = qs.length
        ? qs.slice(0, 80).map(buildPyqQuestionCardHtml).join("")
        : `<p class="muted">No historical questions matching filter for ${escapeHtml(exam)} (${escapeHtml(subject)}).</p>`;

      wirePyqQuestionCardActions(el.pyqQuestionList);
      if (!state.staticHostMode) {
        try {
          const jResp = await fetch(`./api/pyq/jobs?exam=${encodeURIComponent(exam)}&subject=${encodeURIComponent(subject)}`);
          if (jResp.ok) {
            const jData = await jResp.json();
            const latestJob = (jData.jobs || [])[0];
            if (latestJob) {
              _activePyqJobId = latestJob.job?.jobId || _activePyqJobId;
              renderPyqJobDashboard(latestJob);
            }
          }
        } catch (_) { }
        loadQualityDashboard();
      } else {
        const localJobs = loadBrowserJobs();
        const latestLocal = localJobs.find((j) => j.job?.examName === exam && j.job?.subject === subject);
        if (latestLocal) renderPyqJobDashboard(latestLocal);
        if (el.qualityDashboardBody) el.qualityDashboardBody.innerHTML = `<p class="muted">Quality dashboard is available in local server mode (Python backend). Static mode keeps extraction local-browser only.</p>`;
      }
    } catch (err) {
      el.pyqEvidenceSummary.innerHTML = `<p class="muted">Could not load PYQ bank: ${escapeHtml(err.message)}</p>`;
    }
  }

  async function deletePyqRecord(qid) {
    if (!qid) return;
    try {
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.deletePyqRecordBrowser(qid);
        if (!data) throw new Error(`PYQ Record #${qid} not found.`);
      } else {
        const resp = await fetch("./api/pyq/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ questionId: qid, examName: getEffectiveExamName(), subject: getEffectiveSubjectName() }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      await loadPyqBank();
      showBanner(`Deleted PYQ Record #${qid}${data.deleted?.deletedJobs ? " and cleared its empty source document traceability" : ""}.`, "success");
    } catch (err) {
      showBanner(`Delete failed: ${err.message}`, "error");
    }
  }

  async function deletePyqByScope({ sourcePdf = "", statusFilter = "", clearAllSubject = false } = {}) {
    const examName = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const effSource = clearAllSubject ? "" : (sourcePdf || el.pyqSourceFilter?.value || "");
    const effStatus = clearAllSubject ? "" : (statusFilter || el.pyqStatusFilter?.value || "");
    const scopeLabel = clearAllSubject
      ? `ALL stored historical questions and source traceability for ${examName} (${subject})`
      : effSource
        ? `ALL stored questions and traceability from "${effSource}"${effStatus ? ` with status "${effStatus}"` : ""}`
        : effStatus
          ? `ALL "${effStatus}" questions (and empty traceability) in ${examName} (${subject})`
          : `ALL stored historical questions and traceability for ${examName} (${subject})`;
    if (typeof window.confirm === "function" && !window.confirm(`Delete ${scopeLabel}? This cannot be undone.`)) {
      return;
    }
    try {
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.deletePyqBulkBrowser({
          examName,
          subject,
          sourcePdf: effSource,
          statusFilter: effStatus,
          deleteAll: false,
        });
      } else {
        const resp = await fetch("./api/pyq/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            examName,
            subject,
            sourcePdf: effSource,
            verificationStatus: effStatus,
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      if (el.pyqSourceFilter && (clearAllSubject || effSource)) el.pyqSourceFilter.value = "";
      await loadPyqBank();
      const d = data.deleted || {};
      showBanner(`Deleted ${d.deletedQuestions || 0} stored PYQ(s) and ${d.deletedJobs || 0} source traceability record(s).`, "success");
    } catch (err) {
      showBanner(`Delete failed: ${err.message}`, "error");
    }
  }

  async function verifyPyqRecord(qid, nextStatus, { silentBanner = false } = {}) {
    try {
      let data;
      const reviewReason = nextStatus === "flagged_uncertain" ? "Flagged by reviewer (incorrect diagram or wording — click Fix Flagged Qs to repair)" : undefined;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.updatePyqRecordBrowser(qid, nextStatus);
        if (!data) throw new Error(`PYQ Record #${qid} not found.`);
      } else {
        const resp = await fetch("./api/pyq/verify-record", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ questionId: qid, verificationStatus: nextStatus, reviewReason }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      await loadPyqBank();
      if (!silentBanner) {
        if (nextStatus === "flagged_uncertain") {
          showBanner(`Flagged Q#${qid}. When ready, click 'Fix Flagged Qs' or 'One-Stop Verify All PDF Qs' to repair its diagram & wording from the PDF.`, "info");
        } else {
          showBanner(`PYQ Record #${qid} updated to '${data.question?.verificationStatus}'.`, "success");
        }
      }
    } catch (err) {
      showBanner(`Record update failed: ${err.message}`, "error");
    }
  }

  async function repairFlaggedQuestions({ questionIds = [], sourcePdf = "", autoVerify = false, note = "" } = {}) {
    const examName = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const effSource = sourcePdf || el.pyqSourceFilter?.value || "";
    const apiKey = getSavedApiKey();
    const model = el.modelSelect.value;

    if (state.staticHostMode && !hasLiveKey()) {
      openApiModal();
      showBanner("Add your Nematron API key in API Settings to repair flagged diagrams/questions.", "error");
      return { repairedCount: 0 };
    }

    if (el.pyqFixFlaggedBtn) el.pyqFixFlaggedBtn.disabled = true;
    if (el.sbsFixFlaggedBtn) el.sbsFixFlaggedBtn.disabled = true;
    if (el.pyqVerifyAllBtn) el.pyqVerifyAllBtn.disabled = true;
    if (el.sbsVerifyPdfBtn) el.sbsVerifyPdfBtn.disabled = true;

    try {
      showBanner(
        questionIds.length
          ? `Repairing ${questionIds.length} selected question(s) & diagram crop(s) from original PDF page...`
          : `Processing all flagged question(s) & diagrams for ${effSource || subject}...`,
        "info"
      );

      let resData;
      if (state.staticHostMode) {
        // Pre-render only the exact PDF pages referenced by the flagged questions for crisp Vision diagram repair
        const idSet = questionIds.length ? new Set(questionIds.map(Number)) : null;
        const targets = _latestBankAllQuestions.filter((q) => {
          if (idSet) return idSet.has(Number(q.id));
          if (q.verificationStatus !== "flagged_uncertain") return false;
          if (effSource && String(q.sourcePdf || "").trim() !== effSource) return false;
          return true;
        });
        const pageImagesMap = {};
        const docGroups = new Map();
        for (const t of targets) {
          const sName = String(t.sourcePdf || "").trim();
          const pn = Number(String(t.pageRef || "").match(/\d+/)?.[0] || 1);
          if (!docGroups.has(sName)) docGroups.set(sName, new Set());
          docGroups.get(sName).add(pn);
        }
        for (const [sName, pSet] of docGroups.entries()) {
          const doc = _activePdfDocsByName.get(sName);
          if (doc) {
            const slice = await renderPdfPageSubset(doc, [...pSet], 2.1, { compactForBatch: true });
            for (const rp of slice) pageImagesMap[rp.pageNumber] = rp.imageDataUrl;
          }
        }
        resData = await window.EXAMPOINT_BROWSER_CLIENT.repairFlaggedQuestionsBrowser({
          questionIds,
          examName,
          subject,
          sourcePdf: effSource,
          pageImagesMap,
          repairNote: note || "Diagram or question wording flagged as incorrect; re-crop diagram accurately from PDF page and verify clean English text.",
          autoVerify,
          model,
          apiKey,
        });
      } else {
        const resp = await fetch("./api/pyq/repair-flagged", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            questionIds,
            examName,
            subject,
            sourcePdf: effSource,
            autoVerify,
            repairNote: note || "Diagram or question wording flagged as incorrect; re-crop diagram accurately from PDF page and verify clean English text.",
            model,
            apiKey,
          }),
        });
        resData = await resp.json();
        if (!resp.ok) throw new Error(resData.error || `HTTP ${resp.status}`);
      }

      await loadPyqBank();
      if (el.pyqSideBySideModal && !el.pyqSideBySideModal.classList.contains("hidden")) {
        await renderSideBySideModal();
      }
      showBanner(
        `Repaired ${resData.repairedCount || 0} flagged question(s) & diagram(s)${autoVerify ? " and marked Verified" : ""}!`,
        resData.repairedCount ? "success" : "info"
      );
      return resData;
    } catch (err) {
      showBanner(`Flag repair failed: ${err.message}`, "error");
      return { repairedCount: 0, error: err.message };
    } finally {
      if (el.pyqFixFlaggedBtn) el.pyqFixFlaggedBtn.disabled = false;
      if (el.sbsFixFlaggedBtn) el.sbsFixFlaggedBtn.disabled = false;
      if (el.pyqVerifyAllBtn) el.pyqVerifyAllBtn.disabled = false;
      if (el.sbsVerifyPdfBtn) el.sbsVerifyPdfBtn.disabled = false;
    }
  }

  async function runAutoPdfVerification(sourcePdf = "") {
    const src = String(sourcePdf || el.pyqSourceFilter?.value || "").trim();
    if (!src) {
      showBanner("Select a specific PDF database first to run automatic PDF verification.", "error");
      return;
    }
    if (state.staticHostMode) {
      showBanner("Full independent PDF verification against archived binary PDFs requires the local Python server (`python3 server.py`).", "info");
      return;
    }
    if (el.sbsAutoVerifyPdfBtn) el.sbsAutoVerifyPdfBtn.disabled = true;
    showBanner(`Running independent PDF verification on ${src} (checking numbering, options, equations, symbols, units, tables & diagrams)...`, "info");
    try {
      const resp = await fetch("./api/pyq/verify-pdf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sourcePdf: src,
          examName: getEffectiveExamName(),
          subject: getEffectiveSubjectName(),
          maxRetries: 2,
          model: el.modelSelect.value,
          apiKey: getSavedApiKey(),
        }),
      });
      const json = await resp.json();
      if (!resp.ok) throw new Error(json.error || `HTTP ${resp.status}`);
      const rep = json.report || {};
      const sc = rep.statusCounts || {};
      await loadPyqBank();
      if (el.pyqSideBySideModal && !el.pyqSideBySideModal.classList.contains("hidden")) {
        await renderSideBySideModal();
      }
      const missCnt = (rep.missingQuestionsInPdf || []).length;
      showBanner(
        `Auto-Verify complete for ${src}: Verified=${sc["Verified"] || 0}, Uncertain=${sc["Uncertain"] || 0}, Failed=${sc["Failed verification"] || 0}, Needs Reprocessing=${sc["Needs reprocessing"] || 0}${missCnt ? `, Missing Qs in PDF=${missCnt}` : ""} (Applied ${rep.correctionsApplied || 0}, Rejected ${rep.correctionsRejected || 0}).`,
        rep.allQuestionsVerified ? "success" : "info"
      );
    } catch (err) {
      showBanner(`Automatic PDF verification failed: ${err.message}`, "error");
    } finally {
      if (el.sbsAutoVerifyPdfBtn) el.sbsAutoVerifyPdfBtn.disabled = false;
    }
  }

  async function verifyAllPendingPyqs({ sourcePdfOverride = null } = {}) {
    const examName = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const sourcePdf = sourcePdfOverride !== null ? sourcePdfOverride : (el.pyqSourceFilter?.value || "");
    if (el.pyqVerifyAllBtn) el.pyqVerifyAllBtn.disabled = true;
    if (el.sbsVerifyPdfBtn) el.sbsVerifyPdfBtn.disabled = true;
    try {
      // One-Stop Step 1: If any flagged items exist in scope, automatically repair them first via Nematron Vision
      const flaggedInScope = _latestBankAllQuestions.filter(
        (q) => q.verificationStatus === "flagged_uncertain" && (!sourcePdf || String(q.sourcePdf || "").trim() === sourcePdf)
      );
      let repairedCnt = 0;
      if (flaggedInScope.length) {
        const rep = await repairFlaggedQuestions({ sourcePdf, autoVerify: true });
        repairedCnt = Number(rep?.repairedCount || 0);
      }

      // One-Stop Step 2: Promote all remaining clean pending_review items to verified
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.verifyAllPendingBrowser({ examName, subject, sourcePdf });
      } else {
        const resp = await fetch("./api/pyq/verify-all", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ examName, subject, sourcePdf }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      await loadPyqBank();
      const promoted = Number(data.verifiedCount || 0);
      showBanner(
        `One-Stop Complete: ${promoted + repairedCnt} question(s) verified (${repairedCnt} flagged item(s) repaired & verified)!`,
        promoted + repairedCnt ? "success" : "info"
      );
      if (el.pyqSideBySideModal && !el.pyqSideBySideModal.classList.contains("hidden")) {
        await renderSideBySideModal();
      }
    } catch (err) {
      showBanner(`One-Stop verify failed: ${err.message}`, "error");
    } finally {
      if (el.pyqVerifyAllBtn) el.pyqVerifyAllBtn.disabled = false;
      if (el.sbsVerifyPdfBtn) el.sbsVerifyPdfBtn.disabled = false;
    }
  }

  let _latestBankAllQuestions = [];
  let _latestBankSources = [];
  const _activePdfDocsByName = new Map();
  let _sbsState = {
    sourcePdf: "",
    pageNum: 1,
    totalPages: 1,
    zoom: 1.0,
    activeQid: null,
    errorCursor: -1,
    scrollLockUntil: 0,
    pageObserver: null,
    errorIds: [],
  };

  function closeSideBySideModal() {
    if (_sbsState.pageObserver) {
      _sbsState.pageObserver.disconnect();
      _sbsState.pageObserver = null;
    }
    el.pyqSideBySideModal?.classList.add("hidden");
  }

  function updateSbsZoom(nextZoom) {
    const clamped = Math.max(0.55, Math.min(2.0, Math.round(Number(nextZoom || 1) * 100) / 100));
    _sbsState.zoom = clamped;
    if (el.sbsPdfPageContainer) {
      el.sbsPdfPageContainer.style.setProperty("--sbs-zoom", String(clamped));
    }
    if (el.sbsZoomLabel) {
      el.sbsZoomLabel.innerHTML = `<strong>${Math.round(clamped * 100)}%</strong>`;
    }
  }

  function updateSbsPageIndicator(pNum) {
    _sbsState.pageNum = Math.max(1, Math.min(_sbsState.totalPages, Number(pNum || 1)));
    if (el.sbsPageIndicator) {
      el.sbsPageIndicator.innerHTML = `<strong>Page ${_sbsState.pageNum} / ${_sbsState.totalPages}</strong>`;
    }
    if (el.sbsPrevPageBtn) el.sbsPrevPageBtn.disabled = _sbsState.pageNum <= 1;
    if (el.sbsNextPageBtn) el.sbsNextPageBtn.disabled = _sbsState.pageNum >= _sbsState.totalPages;
    el.sbsPdfPageContainer?.querySelectorAll(".sbs-page-sheet").forEach((node) => {
      node.classList.toggle("is-active", Number(node.dataset.page) === _sbsState.pageNum);
    });
  }

  function highlightSbsPair(qid, { scrollLeft = false, scrollRight = false, pageOverride = null } = {}) {
    const targetId = String(qid || "");
    _sbsState.activeQid = targetId;
    el.sbsQuestionsContainer?.querySelectorAll(".sbs-q-card").forEach((card) => {
      card.classList.toggle("is-active", String(card.dataset.qid) === targetId);
    });
    el.sbsPdfPageContainer?.querySelectorAll(".sbs-bbox-overlay").forEach((box) => {
      box.classList.toggle("is-active", String(box.dataset.qid) === targetId);
    });
    const cardEl = targetId
      ? el.sbsQuestionsContainer?.querySelector(`.sbs-q-card[data-qid="${CSS.escape(targetId)}"]`)
      : null;
    const pNum = Number(pageOverride || cardEl?.dataset?.page || 1);
    if (pNum >= 1) updateSbsPageIndicator(pNum);

    if (scrollRight && cardEl) {
      _sbsState.scrollLockUntil = performance.now() + 450;
      cardEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    if (scrollLeft && pNum >= 1) {
      const boxEl = targetId
        ? el.sbsPdfPageContainer?.querySelector(`.sbs-bbox-overlay[data-qid="${CSS.escape(targetId)}"]`)
        : null;
      const sheetEl = el.sbsPdfPageContainer?.querySelector(`.sbs-page-sheet[data-page="${pNum}"]`);
      const targetLeft = boxEl || sheetEl;
      if (targetLeft) {
        _sbsState.scrollLockUntil = performance.now() + 450;
        targetLeft.scrollIntoView({ behavior: "smooth", block: boxEl ? "center" : "start" });
      }
    }
  }

  function scrollSbsToPage(pNum, { scrollLeft = true, scrollRight = true } = {}) {
    const targetP = Math.max(1, Math.min(_sbsState.totalPages, Number(pNum || 1)));
    updateSbsPageIndicator(targetP);
    _sbsState.scrollLockUntil = performance.now() + 450;
    if (scrollLeft) {
      const sheet = el.sbsPdfPageContainer?.querySelector(`.sbs-page-sheet[data-page="${targetP}"]`);
      sheet?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    if (scrollRight) {
      const anchor = el.sbsQuestionsContainer?.querySelector(`.sbs-right-page-anchor[data-page="${targetP}"]`);
      anchor?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  async function jumpToNextSbsError() {
    const errIds = _sbsState.errorIds || [];
    if (!errIds.length) {
      showBanner("No flagged, uncertain, or failed questions remain in this PDF!", "success");
      return;
    }
    if (el.sbsQuestionScopeSelect && el.sbsQuestionScopeSelect.value !== "all") {
      el.sbsQuestionScopeSelect.value = "all";
      await renderSideBySideModal();
    }
    _sbsState.errorCursor = (_sbsState.errorCursor + 1) % errIds.length;
    const targetId = errIds[_sbsState.errorCursor];
    if (el.sbsNextErrorBtn) {
      el.sbsNextErrorBtn.textContent = `Next Error (${_sbsState.errorCursor + 1}/${errIds.length})`;
    }
    highlightSbsPair(targetId, { scrollLeft: true, scrollRight: true });
  }

  async function openSideBySideModal(preferredSource = "") {
    if (!el.pyqSideBySideModal) return;
    if (!_latestBankSources.length && !_latestBankAllQuestions.length) {
      await loadPyqBank();
    }
    const sources = _latestBankSources.length
      ? _latestBankSources
      : [...new Set(_latestBankAllQuestions.map((q) => q.sourcePdf).filter(Boolean))];
    if (!sources.length) {
      showBanner("No extracted PDF questions found in PYQ Bank yet. Extract a PDF first.", "info");
      return;
    }
    const cleanPref = String(preferredSource || el.pyqSourceFilter?.value || "").replace(/^\[PDF \d+\/\d+\]\s*/, "").trim();
    _sbsState.sourcePdf = sources.includes(cleanPref) ? cleanPref : sources[0];
    _sbsState.pageNum = 1;
    _sbsState.errorCursor = -1;
    _sbsState.activeQid = null;
    updateSbsZoom(_sbsState.zoom || 1.0);
    el.pyqSideBySideModal.classList.remove("hidden");
    await renderSideBySideModal();
  }

  async function renderSideBySideModal() {
    if (!el.pyqSideBySideModal || el.pyqSideBySideModal.classList.contains("hidden")) return;
    if (_sbsState.pageObserver) {
      _sbsState.pageObserver.disconnect();
      _sbsState.pageObserver = null;
    }
    const sources = _latestBankSources.length
      ? _latestBankSources
      : [...new Set(_latestBankAllQuestions.map((q) => q.sourcePdf).filter(Boolean))];
    if (el.sbsSourceSelect) {
      el.sbsSourceSelect.innerHTML = sources
        .map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`)
        .join("");
      if (!sources.includes(_sbsState.sourcePdf) && sources.length) _sbsState.sourcePdf = sources[0];
      el.sbsSourceSelect.value = _sbsState.sourcePdf;
    }

    const src = _sbsState.sourcePdf;
    const getQPage = (q) => Number(q.pageNumber || String(q.pageRef || "").match(/\d+/)?.[0] || 1);
    const qsForPdf = _latestBankAllQuestions
      .filter((q) => String(q.sourcePdf || "").trim() === src)
      .sort((a, b) => {
        const pa = getQPage(a);
        const pb = getQPage(b);
        if (pa !== pb) return pa - pb;
        const na = Number(String(a.originalQNo || "").match(/\d+/)?.[0] || 9999);
        const nb = Number(String(b.originalQNo || "").match(/\d+/)?.[0] || 9999);
        return na - nb || Number(a.id || 0) - Number(b.id || 0);
      });

    const maxPageFromQs = qsForPdf.reduce((mx, q) => Math.max(mx, getQPage(q)), 1);
    const cachedDoc = _activePdfDocsByName.get(src) || null;
    _sbsState.totalPages = Math.max(1, cachedDoc?.numPages || maxPageFromQs || 1);
    updateSbsZoom(_sbsState.zoom || 1.0);
    updateSbsPageIndicator(_sbsState.pageNum);

    const qsByPage = new Map();
    for (const q of qsForPdf) {
      const pn = getQPage(q);
      if (!qsByPage.has(pn)) qsByPage.set(pn, []);
      qsByPage.get(pn).push(q);
    }

    const isErrItem = (q) =>
      q.verificationStatus === "flagged_uncertain" ||
      q.autoVerifyStatus === "Failed verification" ||
      q.autoVerifyStatus === "Uncertain" ||
      q.autoVerifyStatus === "Needs reprocessing";
    const errQs = qsForPdf.filter(isErrItem);
    _sbsState.errorIds = errQs.map((q) => String(q.id));
    if (el.sbsNextErrorBtn) {
      el.sbsNextErrorBtn.textContent = errQs.length ? `Next Error (${errQs.length})` : "No Errors ✓";
      el.sbsNextErrorBtn.disabled = errQs.length === 0;
    }

    if (el.sbsStatsBadge) {
      const verCnt = qsForPdf.filter((q) => q.verificationStatus === "verified").length;
      const flgCnt = errQs.length;
      el.sbsStatsBadge.textContent = `${qsForPdf.length} Unique Qs (${verCnt} Verified${flgCnt ? ` · ${flgCnt} Flagged` : ""})`;
      if (el.sbsFixFlaggedBtn) {
        el.sbsFixFlaggedBtn.textContent = `Fix Flagged Qs (${flgCnt})`;
        el.sbsFixFlaggedBtn.classList.toggle("hidden", flgCnt === 0);
      }
    }

    const pageSummaryPill = (pn) => {
      const list = qsByPage.get(pn) || [];
      if (!list.length) return `<span class="q-verify-pill manual">0 Extracted Qs</span>`;
      const bad = list.filter(isErrItem).length;
      const ver = list.filter((q) => q.verificationStatus === "verified").length;
      if (bad > 0) return `<span class="q-verify-pill failed">${bad} Error/Flagged · ${list.length} Qs</span>`;
      if (ver === list.length) return `<span class="q-verify-pill verified">Page Verified ✓ (${list.length} Qs)</span>`;
      return `<span class="q-verify-pill manual">${ver}/${list.length} Verified</span>`;
    };

    const renderPageBBoxesHtml = (pn) => {
      const list = qsByPage.get(pn) || [];
      return list
        .filter((q) => Array.isArray(q.diagramBBox) && q.diagramBBox.length === 4)
        .map((q) => {
          let [y0, x0, y1, x1] = q.diagramBBox.map(Number);
          if ([y0, x0, y1, x1].every(Number.isFinite)) {
            if (Math.max(Math.abs(y0), Math.abs(x0), Math.abs(y1), Math.abs(x1)) <= 1.05) {
              y0 *= 1000; x0 *= 1000; y1 *= 1000; x1 *= 1000;
            }
            const top = Math.max(0, Math.min(y0, y1) / 10).toFixed(2);
            const left = Math.max(0, Math.min(x0, x1) / 10).toFixed(2);
            const h = Math.max(2, Math.abs(y1 - y0) / 10).toFixed(2);
            const w = Math.max(2, Math.abs(x1 - x0) / 10).toFixed(2);
            const actCls = String(_sbsState.activeQid) === String(q.id) ? " is-active" : "";
            return `<div class="sbs-bbox-overlay${actCls}" data-qid="${escapeHtml(q.id)}" data-page="${pn}" style="top:${top}%; left:${left}%; width:${w}%; height:${h}%;" title="Click to highlight ${escapeHtml(q.originalQNo || `Q#${q.id}`)} &amp; inspect diagram"><span class="sbs-bbox-tag">${escapeHtml(q.originalQNo || `Q#${q.id}`)}</span></div>`;
          }
          return "";
        })
        .join("");
    };

    // Left pane: Continuous Vertical PDF Pages
    if (el.sbsLeftTitle) {
      el.sbsLeftTitle.textContent = `Original PDF — Continuous Vertical Pages (${_sbsState.totalPages} Page${_sbsState.totalPages === 1 ? "" : "s"})`;
    }
    if (el.sbsPdfPageContainer) {
      const pageNumbers = Array.from({ length: _sbsState.totalPages }, (_, i) => i + 1);
      if (cachedDoc || (!state.staticHostMode && src)) {
        el.sbsPdfPageContainer.innerHTML = pageNumbers
          .map((pn) => {
            const imgMarkup = cachedDoc
              ? `<div class="muted small" style="padding:2rem; text-align:center;" data-pdf-placeholder="${pn}">Loading Page ${pn} of ${_sbsState.totalPages}...</div>`
              : `<img class="sbs-page-img" loading="lazy" data-page="${pn}" src="${escapeHtml(`./api/pyq/source-page-image?sourcePdf=${encodeURIComponent(src)}&exam=${encodeURIComponent(getEffectiveExamName())}&subject=${encodeURIComponent(getEffectiveSubjectName())}&page=${pn}`)}" alt="Archived PDF Page ${pn}" title="Click to enlarge Page ${pn}" onerror="this.outerHTML='<p class=\\'muted small\\' style=\\'padding:1rem;\\'>Page ${pn} archive unavailable. Click <strong>Load Local PDF to View Pages</strong> above.</p>'" />`;
            return `
              <div class="sbs-page-sheet ${pn === _sbsState.pageNum ? "is-active" : ""}" data-page="${pn}">
                <div class="sbs-page-sheet-head">
                  <strong>Page ${pn} / ${_sbsState.totalPages}</strong>
                  ${pageSummaryPill(pn)}
                </div>
                <div class="sbs-page-canvas-wrap" data-page-wrap="${pn}">
                  ${imgMarkup}
                  ${renderPageBBoxesHtml(pn)}
                </div>
              </div>`;
          })
          .join("");

        if (cachedDoc && typeof IntersectionObserver !== "undefined") {
          const renderedSet = new Set();
          const renderOnePage = async (pn) => {
            if (renderedSet.has(pn)) return;
            renderedSet.add(pn);
            const wrap = el.sbsPdfPageContainer?.querySelector(`[data-page-wrap="${pn}"]`);
            const placeholder = wrap?.querySelector(`[data-pdf-placeholder="${pn}"]`);
            if (!wrap || !placeholder) return;
            try {
              const slice = await renderPdfPageSubset(cachedDoc, [pn], 2.0, { compactForBatch: false });
              const imgUrl = slice[0]?.imageDataUrl || "";
              if (imgUrl) {
                const im = document.createElement("img");
                im.className = "sbs-page-img";
                im.dataset.page = String(pn);
                im.src = imgUrl;
                im.alt = `Original PDF Page ${pn}`;
                im.title = `Click to enlarge Page ${pn}`;
                placeholder.replaceWith(im);
              } else {
                placeholder.textContent = `Could not render Page ${pn}.`;
              }
            } catch (err) {
              placeholder.textContent = `Render error on Page ${pn}: ${err.message}`;
            }
          };
          _sbsState.pageObserver = new IntersectionObserver(
            (entries) => {
              for (const ent of entries) {
                if (ent.isIntersecting) {
                  const p = Number(ent.target.dataset.page || 1);
                  renderOnePage(p);
                }
              }
            },
            { root: el.sbsPdfPageContainer, rootMargin: "500px 0px" }
          );
          el.sbsPdfPageContainer.querySelectorAll(".sbs-page-sheet").forEach((s) => _sbsState.pageObserver.observe(s));
          renderOnePage(_sbsState.pageNum);
        }

        el.sbsPdfPageContainer.querySelectorAll(".sbs-bbox-overlay").forEach((box) => {
          box.addEventListener("click", (e) => {
            e.stopPropagation();
            const qid = box.dataset.qid;
            highlightSbsPair(qid, { scrollLeft: false, scrollRight: true });
            const matchedQ = qsForPdf.find((item) => String(item.id) === String(qid));
            const zoomSrc = (matchedQ?.diagramImage && String(matchedQ.diagramImage).startsWith("data:image/"))
              ? matchedQ.diagramImage
              : (matchedQ?.diagramAssetPath ? `./api/pyq/asset?path=${encodeURIComponent(matchedQ.diagramAssetPath)}` : "");
            const lightbox = document.getElementById("diagramLightbox");
            const lightboxImg = document.getElementById("diagramLightboxImg");
            if (zoomSrc && lightbox && lightboxImg) {
              lightboxImg.src = zoomSrc;
              if (el.diagramLightboxCaption) {
                el.diagramLightboxCaption.textContent = `${matchedQ.originalQNo || `Q#${qid}`} Diagram (${matchedQ.pageRef || `Page ${box.dataset.page}`})`;
              }
              lightbox.classList.remove("hidden");
            }
          });
        });
      } else {
        el.sbsPdfPageContainer.innerHTML = `<div class="info-box small"><strong>Original PDF not cached in this browser tab.</strong><br/>Click <strong>Load Local PDF to View Pages</strong> in the toolbar above and select <em>${escapeHtml(src)}</em> to display continuous vertical PDF pages (zero re-extraction required).</div>`;
      }
    }

    // Right pane: Continuous Vertical Structured Questions
    const scope = el.sbsQuestionScopeSelect?.value || "all";
    const shownQs = scope === "page"
      ? (qsByPage.get(_sbsState.pageNum) || [])
      : qsForPdf;

    if (el.sbsRightTitle) {
      el.sbsRightTitle.textContent = scope === "all"
        ? `Extracted Questions — Continuous Scroll (${shownQs.length} Unique across ${_sbsState.totalPages} Pages)`
        : `Extracted Questions on Page ${_sbsState.pageNum} (${shownQs.length} of ${qsForPdf.length} total)`;
    }

    if (el.sbsQuestionsContainer) {
      if (!shownQs.length) {
        el.sbsQuestionsContainer.innerHTML = `<p class="muted small">${scope === "page" ? `No extracted questions linked to Page ${_sbsState.pageNum}. Switch to "All Pages (Continuous Scroll)" or scroll/step pages.` : "No extracted questions found for this PDF."}</p>`;
      } else {
        // Group questions continuously by PDF page number
        const groupedPages = [];
        for (const q of shownQs) {
          const pn = getQPage(q);
          let grp = groupedPages[groupedPages.length - 1];
          if (!grp || grp.pageNumber !== pn) {
            grp = { pageNumber: pn, items: [] };
            groupedPages.push(grp);
          }
          grp.items.push(q);
        }

        el.sbsQuestionsContainer.innerHTML = groupedPages
          .map((grp) => {
            const cardsHtml = grp.items
              .map((q) => {
                const diagMarkup = renderQuestionDiagramSvg(q);
                const hasSideDiag = Boolean(diagMarkup);
                const errStateCls = q.autoVerifyStatus === "Failed verification" || q.verificationStatus === "flagged_uncertain"
                  ? " is-error"
                  : (q.autoVerifyStatus === "Uncertain" || q.autoVerifyStatus === "Needs reprocessing" ? " is-uncertain" : "");
                const actCls = String(_sbsState.activeQid) === String(q.id) ? " is-active" : "";
                return `
                  <div class="concept-item sbs-q-card${errStateCls}${actCls}" data-qid="${escapeHtml(q.id)}" data-page="${grp.pageNumber}" style="margin-bottom:0.6rem;">
                    <div class="concept-head">
                      <strong>${escapeHtml(q.originalQNo || `Q#${q.id}`)}${q.sectionLabel ? ` · ${escapeHtml(q.sectionLabel)}` : ""} · ${escapeHtml(q.chapter || "General")} (${escapeHtml(q.marks || 1)}M · ${escapeHtml(q.pageRef || `Page ${grp.pageNumber}`)}${q.paperCode ? ` · Code ${escapeHtml(q.paperCode)}` : ""}${q.setNumber ? ` Set ${escapeHtml(q.setNumber)}` : ""})</strong>
                      <span style="display:flex; gap:0.3rem; flex-wrap:wrap;">
                        ${buildDocAuthenticityBadgeHtml(q.docAuthenticityStatus)}
                        ${buildAutoVerifyBadgeHtml(q)}
                        <span class="q-verify-pill ${q.verificationStatus === "verified" ? "verified" : q.verificationStatus === "flagged_uncertain" ? "failed" : "manual"}">${escapeHtml(q.verificationStatus || "pending_review")}</span>
                      </span>
                    </div>
                    <div class="sbs-q-content-grid${hasSideDiag ? " has-side-diagram" : ""}" style="margin-top:0.35rem;">
                      <div>
                        <div class="small" style="white-space:pre-line;">${formatMathHtml(q.questionText || "")}</div>
                        ${(q.options || []).length ? `<div class="small muted" style="margin-top:0.25rem;">Options: ${formatMathHtml(q.options.join(" | "))}</div>` : ""}
                        ${q.reviewReason ? `<div class="small" style="color:#f59e0b; margin-top:0.25rem;">Flag: ${escapeHtml(q.reviewReason)}</div>` : ""}
                        ${buildCorrectionHistoryHtml(q)}
                      </div>
                      ${hasSideDiag ? `<div class="sbs-q-diagram-aside">${diagMarkup}</div>` : ""}
                    </div>
                    <div style="margin-top:0.45rem; display:flex; gap:0.4rem; flex-wrap:wrap;">
                      <button type="button" class="btn btn-ghost sbs-act-focus" data-qid="${escapeHtml(q.id)}" data-page="${grp.pageNumber}" style="padding:0.2rem 0.5rem; font-size:0.75rem;">Locate on Page ${grp.pageNumber}</button>
                      <button type="button" class="btn btn-secondary sbs-act-verify" data-qid="${escapeHtml(q.id)}" style="padding:0.2rem 0.5rem; font-size:0.75rem;">Verify</button>
                      <button type="button" class="btn btn-secondary sbs-act-flag" data-qid="${escapeHtml(q.id)}" style="padding:0.2rem 0.5rem; font-size:0.75rem;">Flag</button>
                      <button type="button" class="btn btn-accent sbs-act-fix" data-qid="${escapeHtml(q.id)}" style="padding:0.2rem 0.5rem; font-size:0.75rem;">Fix Diagram / AI Repair</button>
                      <button type="button" class="btn btn-danger-ghost sbs-act-del" data-qid="${escapeHtml(q.id)}" style="padding:0.2rem 0.5rem; font-size:0.75rem; margin-left:auto;">Delete</button>
                    </div>
                  </div>`;
              })
              .join("");

            return `
              <div class="sbs-right-page-group" data-page="${grp.pageNumber}">
                <div class="sbs-right-page-anchor" data-page="${grp.pageNumber}">
                  <span>Page ${grp.pageNumber} of ${_sbsState.totalPages}</span>
                  ${pageSummaryPill(grp.pageNumber)}
                </div>
                ${cardsHtml}
              </div>`;
          })
          .join("");

        el.sbsQuestionsContainer.querySelectorAll(".sbs-q-card").forEach((card) => {
          card.addEventListener("click", (e) => {
            if (e.target.closest("button, details, summary, .q-diagram-img")) return;
            highlightSbsPair(card.dataset.qid, { scrollLeft: true, scrollRight: false, pageOverride: card.dataset.page });
          });
        });
        el.sbsQuestionsContainer.querySelectorAll(".sbs-act-focus").forEach((b) =>
          b.addEventListener("click", (e) => {
            e.stopPropagation();
            highlightSbsPair(b.dataset.qid, { scrollLeft: true, scrollRight: false, pageOverride: b.dataset.page });
          })
        );
        el.sbsQuestionsContainer.querySelectorAll(".sbs-act-verify").forEach((b) =>
          b.addEventListener("click", async (e) => {
            e.stopPropagation();
            await verifyPyqRecord(Number(b.dataset.qid), "verified");
            await renderSideBySideModal();
          })
        );
        el.sbsQuestionsContainer.querySelectorAll(".sbs-act-flag").forEach((b) =>
          b.addEventListener("click", async (e) => {
            e.stopPropagation();
            await verifyPyqRecord(Number(b.dataset.qid), "flagged_uncertain");
            await renderSideBySideModal();
          })
        );
        el.sbsQuestionsContainer.querySelectorAll(".sbs-act-fix").forEach((b) =>
          b.addEventListener("click", async (e) => {
            e.stopPropagation();
            await repairFlaggedQuestions({ questionIds: [Number(b.dataset.qid)], sourcePdf: _sbsState.sourcePdf, autoVerify: true });
          })
        );
        el.sbsQuestionsContainer.querySelectorAll(".sbs-act-del").forEach((b) =>
          b.addEventListener("click", async (e) => {
            e.stopPropagation();
            await deletePyqRecord(Number(b.dataset.qid));
            await renderSideBySideModal();
          })
        );
      }
    }
  }

  function renderPyqStagingPreview(preview) {
    _stagedPyqPreview = preview;
    if (!el.pyqStagingCard || !el.pyqStagingBody) return;
    if (!preview) {
      el.pyqStagingCard.classList.add("hidden");
      el.pyqStagingBody.innerHTML = "";
      return;
    }
    el.pyqStagingCard.classList.remove("hidden");
    if (el.pyqStagingStats) {
      el.pyqStagingStats.textContent = `Source: ${preview.sourcePdf} · Tested ${preview.testedPageCount}/${preview.totalPages} page(s) · Extracted ${preview.extractedCount} English-only Q(s) · Hindi segments excluded: ${preview.hindiSegmentsExcluded} · Remaining Devanagari alerts: ${preview.devanagariRemainingCount} · Flagged for manual review: ${preview.flaggedCount}`;
    }
    const pagesHtml = (preview.previewPages || [])
      .map((pg) => {
        const qsHtml = (pg.extractedQuestions || [])
          .map(
            (q, idx) => `
              <div class="concept-item" style="margin-bottom:0.45rem;">
                <div class="concept-head">
                  <strong>${escapeHtml(q.originalQNo || `Item ${idx + 1}`)} · ${escapeHtml(q.questionType || "Subjective")} (${escapeHtml(q.marks || 1)}M)</strong>
                  <span class="q-verify-pill ${q.needsManualReview ? "failed" : "verified"}">${q.needsManualReview ? "Flagged Manual Review" : `Clean English-Only (${q.extractionConfidence ?? 0.9})`}</span>
                </div>
                <div class="small" style="white-space:pre-line; margin:0.25rem 0;">${formatMathHtml(q.questionText)}</div>
                ${renderQuestionDiagramSvg(q)}
                ${(q.options || []).length ? `<div class="small muted">Options: ${formatMathHtml(q.options.join(" | "))}</div>` : ""}
                ${q.reviewReason ? `<div class="small" style="color:#f59e0b;">Note: ${escapeHtml(q.reviewReason)}</div>` : ""}
              </div>`
          )
          .join("");
        const pageImgHtml = pg.pageImagePreview
          ? `<img class="pyq-page-preview-img" src="${escapeHtml(pg.pageImagePreview)}" alt="High-DPI page preview ${escapeHtml(pg.pageNumber)}" title="Click to zoom original PDF page" />`
          : "";
        return `
          <div class="two-col" style="margin-bottom:0.85rem; align-items:start;">
            <div class="info-box small" style="white-space:pre-wrap; max-height:460px; overflow:auto;">
              <strong>Original Page ${escapeHtml(pg.pageNumber)} (${escapeHtml(pg.pageRef)}) ${pg.hasDevanagariOnOriginalPage ? "· Bilingual Hindi+English Detected" : ""}</strong>
              ${pageImgHtml}
              <details style="margin-top:0.4rem;">
                <summary class="muted">Extracted Page Text Snippet</summary>
                <div style="margin-top:0.3rem;">${escapeHtml(pg.originalExcerpt || "")}</div>
              </details>
            </div>
            <div>
              <div class="small muted" style="margin-bottom:0.35rem;"><strong>Extracted English-Only Questions (${(pg.extractedQuestions || []).length})</strong></div>
              ${qsHtml || '<p class="muted small">No questions extracted on this page.</p>'}
            </div>
          </div>`;
      })
      .join("");
    el.pyqStagingBody.innerHTML = pagesHtml;
  }

  function parsePageFilterList(filterStr, maxPages) {
    if (!filterStr) return Array.from({ length: maxPages }, (_, i) => i + 1);
    const out = new Set();
    for (const raw of String(filterStr).split(",")) {
      const tok = raw.trim();
      if (/^\d+-\d+$/.test(tok)) {
        const [a, b] = tok.split("-").map(Number);
        for (let p = Math.max(1, a); p <= Math.min(maxPages, b); p += 1) out.add(p);
      } else if (/^\d+$/.test(tok)) {
        const p = Number(tok);
        if (p >= 1 && p <= maxPages) out.add(p);
      }
    }
    return out.size ? [...out].sort((a, b) => a - b) : Array.from({ length: maxPages }, (_, i) => i + 1);
  }

  async function openPdfDocWithPdfJs(file) {
    if (!file || (!/\.pdf$/i.test(file.name || "") && file.type !== "application/pdf") || !window.pdfjsLib) return null;
    try {
      const ab = await file.arrayBuffer();
      try {
        if (!window.pdfjsLib.GlobalWorkerOptions.workerSrc) {
          window.pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
        }
        return await window.pdfjsLib.getDocument({ data: ab.slice(0) }).promise;
      } catch (_) {
        // Fallback when CDN worker is blocked or offline so page count & canvas rendering still succeed
        return await window.pdfjsLib.getDocument({ data: ab, disableWorker: true }).promise;
      }
    } catch (_) {
      return null;
    }
  }

  async function renderPdfPageSubset(doc, pageNumbers, scale = 2.1, opts = {}) {
    if (!doc || !Array.isArray(pageNumbers) || !pageNumbers.length) return [];
    const compact = Boolean(opts.compactForBatch);
    const useScale = compact ? Math.min(scale, 2.05) : scale;
    const rendered = [];
    for (const pNum of pageNumbers) {
      if (pNum < 1 || pNum > doc.numPages) continue;
      const page = await doc.getPage(pNum);
      let textContentStr = "";
      try {
        const tc = await page.getTextContent();
        const items = (tc.items || []).filter((it) => String(it.str || "").trim() || it.hasEOL);
        // Group PDF.js text items by rounded visual Y coordinate so equations, tables, and lines keep structure
        const lineBuckets = new Map();
        for (const it of items) {
          const yKey = Math.round(((it.transform && it.transform[5]) || 0) / 4) * 4;
          if (!lineBuckets.has(yKey)) lineBuckets.set(yKey, []);
          lineBuckets.get(yKey).push({ x: (it.transform && it.transform[4]) || 0, str: it.str || "" });
        }
        const sortedYs = [...lineBuckets.keys()].sort((a, b) => b - a);
        textContentStr = sortedYs
          .map((yk) =>
            lineBuckets
              .get(yk)
              .sort((a, b) => a.x - b.x)
              .map((cell) => cell.str)
              .join(" ")
              .replace(/[ \t]{2,}/g, " ")
              .trim()
          )
          .filter(Boolean)
          .join("\n");
      } catch (_) { }
      const viewport = page.getViewport({ scale: useScale });
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(viewport.width);
      canvas.height = Math.round(viewport.height);
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      await page.render({ canvasContext: ctx, viewport }).promise;
      const imgUrl = compact ? canvas.toDataURL("image/jpeg", 0.90) : canvas.toDataURL("image/png");
      rendered.push({
        pageNumber: pNum,
        imageDataUrl: imgUrl,
        text: textContentStr,
        width: canvas.width,
        height: canvas.height,
      });
    }
    return rendered;
  }

  async function renderPdfPagesHighDpi(file, pageFilterStr) {
    const doc = await openPdfDocWithPdfJs(file);
    if (!doc) return [];
    const pagesToRender = parsePageFilterList(pageFilterStr, doc.numPages);
    const bounded = pageFilterStr ? pagesToRender : pagesToRender.slice(0, 8);
    return renderPdfPageSubset(doc, bounded, 2.5);
  }

  async function readSelectedPyqPayload() {
    const file = el.pyqFileInput?.files?.[0];
    const plainText = el.pyqPasteInput?.value?.trim() || "";
    const pageFilter = el.pyqPagesInput?.value?.trim() || "";
    let fileBase64 = "";
    let mimeType = "";
    let renderedPages = [];
    if (file) {
      mimeType = file.type || "";
      fileBase64 = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ""));
        reader.onerror = reject;
        reader.readAsDataURL(file);
      });
      renderedPages = await renderPdfPagesHighDpi(file, pageFilter);
    }
    return {
      filename: file ? file.name : "Pasted_PYQ_Excerpt.txt",
      fileBase64,
      mimeType,
      renderedPages,
      plainText,
      board: getEffectiveExamName(),
      examName: getEffectiveExamName(),
      subject: getEffectiveSubjectName(),
      academicSession: el.appearingYearSelect?.value || "",
      examYear: el.pyqYearInput?.value ? Number(el.pyqYearInput.value) : null,
      paperSetCode: el.pyqSetInput?.value?.trim() || "",
      paperCategory: el.pyqCategorySelect?.value || "",
      officialSourceUrl: el.pyqOfficialUrlInput?.value?.trim() || "",
      windowYears: Number(el.yearsSelect?.value || 15),
      pageNumbers: pageFilter,
      model: el.modelSelect.value,
      apiKey: getSavedApiKey(),
    };
  }

  async function previewBilingualPyq() {
    const file = el.pyqFileInput?.files?.[0];
    const plainText = el.pyqPasteInput?.value?.trim() || "";
    if (!file && !plainText) {
      showBanner("Select a PDF/image file or paste a bilingual/English paper excerpt to preview.", "error");
      return;
    }
    if (file && isZipFile(file)) {
      showBanner("ZIP archives are analyzed via 'Extract & Create PDF Database(s)' — all supported documents inside are processed automatically.", "info");
      return;
    }
    if (state.staticHostMode && !hasLiveKey()) {
      openApiModal();
      showBanner("Add your Nematron API key in API Settings to extract PDF/image PYQs in browser mode.", "error");
      return;
    }
    el.pyqPreviewBtn.disabled = true;
    showBanner("Running Bilingual English-Only extraction preview (original document unchanged)...", "info");
    try {
      const payload = await readSelectedPyqPayload();
      _stagedSourceBase64 = payload.fileBase64 && payload.fileBase64.length <= 18_000_000 ? payload.fileBase64 : "";
      let data;
      if (state.staticHostMode) {
        data = await window.EXAMPOINT_BROWSER_CLIENT.previewBilingualExtractionBrowser(payload);
      } else {
        const resp = await fetch("./api/pyq/preview-extract", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      renderPyqStagingPreview(data.preview);
      showBanner(
        `Preview ready: ${data.preview.extractedCount} English-only Q(s) extracted (${data.preview.flaggedCount} flagged, ${data.preview.devanagariRemainingCount} with remaining Devanagari). Inspect side-by-side and click 'Approve & Save Clean Questions'.`,
        data.preview.devanagariRemainingCount ? "info" : "success"
      );
    } catch (err) {
      showBanner(`Preview extraction failed: ${err.message}`, "error");
    } finally {
      el.pyqPreviewBtn.disabled = false;
    }
  }

  async function commitStagedPyqs() {
    if (!_stagedPyqPreview?.questions?.length) return;
    el.pyqCommitBtn.disabled = true;
    try {
      const commitPayload = {
        questions: _stagedPyqPreview.questions,
        filename: _stagedPyqPreview.sourcePdf,
        board: getEffectiveExamName(),
        examName: getEffectiveExamName(),
        subject: getEffectiveSubjectName(),
        academicSession: el.appearingYearSelect?.value || "",
        examYear: el.pyqYearInput?.value ? Number(el.pyqYearInput.value) : null,
        paperSetCode: el.pyqSetInput?.value?.trim() || "",
        paperCategory: el.pyqCategorySelect?.value || _stagedPyqPreview.paperCategory || "",
        officialSourceUrl: el.pyqOfficialUrlInput?.value?.trim() || "",
        fileBase64: _stagedSourceBase64 || "",
        windowYears: Number(el.yearsSelect?.value || 15),
        totalPages: _stagedPyqPreview.totalPages || 1,
        ocrUsed: Boolean(_stagedPyqPreview.ocrUsed),
        approveClean: true,
      };
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.commitReviewedQuestionsBrowser(commitPayload);
      } else {
        const resp = await fetch("./api/pyq/commit-batch", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(commitPayload),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      const c = data.commit || {};
      renderPyqStagingPreview(null);
      if (el.pyqFileInput) el.pyqFileInput.value = "";
      setQueuedPyqFiles([], { append: false });
      if (el.pyqPasteInput) el.pyqPasteInput.value = "";
      await loadPyqBank();
      showBanner(
        `Committed ${c.inserted || 0} PYQ(s) to Verified Bank (${c.duplicatesOrVariationsLinked || 0} duplicates/variations linked, ${c.flaggedForReview || 0} quarantined for review).`,
        "success"
      );
    } catch (err) {
      showBanner(`Commit failed: ${err.message}`, "error");
    } finally {
      el.pyqCommitBtn.disabled = false;
    }
  }

  let _latestResearchReport = null;
  let _latestResearchMarkdown = "";

  async function loadQualityDashboard() {
    if (!el.qualityDashboardBody) return;
    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const years = Number(el.yearsSelect?.value || 15);
    try {
      const resp = await fetch(`./api/pyq/quality-dashboard?exam=${encodeURIComponent(exam)}&subject=${encodeURIComponent(subject)}&windowYears=${encodeURIComponent(years)}`);
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      renderQualityDashboard(data.dashboard || {});
    } catch (err) {
      el.qualityDashboardBody.innerHTML = `<p class="muted">Could not load quality dashboard: ${escapeHtml(err.message)}</p>`;
    }
  }

  function renderQualityDashboard(d) {
    if (!el.qualityDashboardBody) return;
    const totals = d.totals || {};
    const src = d.sourceDocumentsSummary || {};
    const rep = d.repetitionSummary || {};
    const cv = d.confidenceVsVerification || {};
    const conf = (cv.confidenceScores || {});
    const ver = (cv.actualVerificationResults || {});
    const infra = d.infrastructure || {};
    const integrity = infra.databaseIntegrity || {};
    const cache = infra.apiCache || {};
    const logs = infra.recentLogs || [];
    const yearCov = d.yearWiseCoverage || [];
    const chapterDist = d.chapterDistribution || [];

    if (el.qualityDashboardSubtitle) {
      el.qualityDashboardSubtitle.textContent = `Live quality for ${d.examName || getEffectiveExamName()} (${d.subject || getEffectiveSubjectName()}) · ${totals.totalUploadedPdfs || 0} PDFs · ${totals.totalQuestionsExtracted || 0} extracted questions`;
    }

    const yearCovHtml = yearCov.length ? `
      <div style="margin-top:0.75rem;">
        <strong>Year-wise Examination Coverage</strong>
        <div class="small muted" style="margin-top:0.25rem;">Covered years show uploaded paper sets; missing years are listed explicitly.</div>
        <div style="display:flex; flex-wrap:wrap; gap:0.35rem; margin-top:0.45rem;">
          ${yearCov.map((y) => `<span class="pill" style="${y.covered ? '' : 'opacity:0.55; border-style:dashed;'}">${escapeHtml(y.year)}: ${y.covered ? `${escapeHtml(y.questionCount)} Qs / ${escapeHtml(y.distinctSetsCount)} set(s)` : 'Missing'}</span>`).join('')}
        </div>
      </div>` : '';

    const chapterHtml = chapterDist.length ? `
      <div style="margin-top:0.75rem;">
        <strong>Chapter-wise Question Distribution (verified bank)</strong>
        <div class="concept-list" style="margin-top:0.45rem;">
          ${chapterDist.slice(0, 10).map((c) => `
            <div class="concept-item">
              <div class="concept-head">
                <strong>${escapeHtml(c.chapter || 'General')}</strong>
                <span class="freq-badge">${escapeHtml(c.questions || 0)} Qs · ${escapeHtml(c.marksSharePercent || 0)}% marks share</span>
              </div>
              <div class="small muted">Years: ${escapeHtml((c.years || []).join(', ') || 'N/A')}</div>
            </div>`).join('')}
        </div>
      </div>` : '';

    const logsHtml = logs.length ? `
      <div style="margin-top:0.75rem;">
        <strong>Recent Processing Logs</strong>
        <div class="concept-list" style="margin-top:0.45rem; max-height:220px; overflow:auto;">
          ${logs.slice(0, 12).map((l) => `
            <div class="concept-item">
              <div class="concept-head">
                <strong>[${escapeHtml(l.level || 'INFO')}] ${escapeHtml(l.stage || 'stage')}</strong>
                <span class="small muted">${new Date((l.createdAt || 0) * 1000).toLocaleString()}</span>
              </div>
              <div class="small muted">${escapeHtml(l.message || '')}${l.sourcePdf ? ` · ${escapeHtml(l.sourcePdf)}` : ''}</div>
            </div>`).join('')}
        </div>
      </div>` : `<div class="small muted" style="margin-top:0.75rem;">No processing logs recorded yet.</div>`;

    el.qualityDashboardBody.innerHTML = `
      <div class="qa-bars-grid">
        <div class="qa-metric-box"><strong>Total Uploaded PDFs</strong><div>${escapeHtml(totals.totalUploadedPdfs || 0)}</div></div>
        <div class="qa-metric-box"><strong>Total Pages Processed</strong><div>${escapeHtml(totals.totalPagesProcessed || 0)} (${escapeHtml(totals.pagesCompleted || 0)} done · ${escapeHtml(totals.pagesPending || 0)} pending · ${escapeHtml(totals.pagesFailed || 0)} failed)</div></div>
        <div class="qa-metric-box"><strong>Total Questions Extracted</strong><div>${escapeHtml(totals.totalQuestionsExtracted || 0)}</div></div>
        <div class="qa-metric-box"><strong>Verified Questions</strong><div>${escapeHtml(totals.verifiedQuestions || 0)} (manual ${escapeHtml(totals.verifiedManualCount || 0)} · auto ${escapeHtml(totals.verifiedAutoCount || 0)})</div></div>
        <div class="qa-metric-box"><strong>Needs Reprocessing</strong><div>${escapeHtml(totals.needsReprocessing || 0)}</div></div>
        <div class="qa-metric-box"><strong>Uncertain Extractions</strong><div>${escapeHtml(totals.uncertainExtractions || 0)}</div></div>
        <div class="qa-metric-box"><strong>Failed Verifications</strong><div>${escapeHtml(totals.failedVerifications || 0)}</div></div>
        <div class="qa-metric-box"><strong>Missing/Incorrect Diagrams</strong><div>${escapeHtml(totals.missingOrIncorrectDiagrams || 0)}</div></div>
      </div>

      <div class="info-box small" style="margin-top:0.75rem;">
        <strong>Confidence vs. Actual Verification (shown separately):</strong>
        <div style="margin-top:0.35rem;"><span class="pill">Extractor Confidence (self-reported)</span> Avg ${escapeHtml(conf.averageConfidence ?? 0)} · High ${escapeHtml(conf.highConfidenceCount || 0)} · Med ${escapeHtml(conf.mediumConfidenceCount || 0)} · Low ${escapeHtml(conf.lowConfidenceCount || 0)}</div>
        <div style="margin-top:0.35rem;"><span class="pill">Actual Verification Results</span> Verified ${escapeHtml(ver.verifiedCount || 0)} · Needs Reprocessing ${escapeHtml(ver.needsReprocessingCount || 0)} · Uncertain ${escapeHtml(ver.uncertainCount || 0)} · Failed ${escapeHtml(ver.failedVerificationCount || 0)} · Pending ${escapeHtml(ver.pendingCount || 0)}</div>
        <div class="muted" style="margin-top:0.35rem;">High-confidence but verification-issue count: ${escapeHtml(ver.highConfidenceButVerificationIssueCount || 0)} (confidence is not treated as verification).</div>
      </div>

      <div class="qa-bars-grid" style="margin-top:0.75rem;">
        <div class="qa-metric-box"><strong>Source Documents</strong><div>${escapeHtml(src.totalDocuments || 0)} total · ${escapeHtml(src.verifiedSourceDocuments || 0)} verified · ${escapeHtml(src.unverifiedSourceDocuments || 0)} unverified</div></div>
        <div class="qa-metric-box"><strong>Authenticity Breakdown</strong><div>Official ${escapeHtml(src.officiallyVerifiedDocuments || 0)} · Source-verified ${escapeHtml(src.sourceVerifiedOfficialUnconfirmedDocuments || 0)} · Rejected ${escapeHtml(src.rejectedSourceDocuments || 0)}</div></div>
        <div class="qa-metric-box"><strong>Repetition (separate categories)</strong><div>Exact ${escapeHtml(rep.exactClustersCount || 0)} clusters (${escapeHtml(rep.exactRepeatedInstances || 0)} refs) · Conceptual ${escapeHtml(rep.conceptualClustersCount || 0)} (${escapeHtml(rep.conceptualVariantInstances || 0)}) · Pattern ${escapeHtml(rep.patternClustersCount || 0)} (${escapeHtml(rep.patternInstances || 0)})</div></div>
        <div class="qa-metric-box"><strong>Infrastructure</strong><div>DB ${integrity.ok ? 'OK' : 'Check'} · Cache ${escapeHtml(cache.activeEntries || 0)}/${escapeHtml(cache.totalEntries || 0)} (hits ${escapeHtml(cache.totalHits || 0)}) · Active jobs ${escapeHtml(infra.activeJobsCount || 0)}</div></div>
      </div>

      ${yearCovHtml}
      ${chapterHtml}
      ${logsHtml}
    `;
  }

  async function loadResearchReport() {
    if (!el.researchReportBody) return;
    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const appearingYear = el.appearingYearSelect.value;
    const years = Number(el.yearsSelect.value || 15);
    try {
      let data;
      if (state.staticHostMode) {
        data = window.EXAMPOINT_BROWSER_CLIENT.generateResearchReportBrowser({
          exam,
          subject,
          appearingYear,
          years,
          papers: state.papers,
        });
      } else {
        const resp = await fetch("./api/research-report", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            exam,
            subject,
            appearingYear,
            years,
            papers: state.papers,
            analysisContext: state.currentAnalysis,
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      _latestResearchReport = data.report;
      _latestResearchMarkdown = data.markdown || "";
      const rep = data.report;
      const qa = rep.qaSummary || {};

      const sectionsHtml = (rep.sections || [])
        .map(
          (s) => `
          <div class="concept-item" style="margin-bottom:0.6rem;">
            <div class="concept-head"><strong>${escapeHtml(s.number)}. ${escapeHtml(s.title)}</strong></div>
            ${s.content ? `<div class="small" style="margin-top:0.25rem; line-height:1.55;">${escapeHtml(s.content)}</div>` : ""}
            ${(s.items || []).length ? `<ul class="small" style="margin:0.35rem 0 0 1.2rem;">${s.items.map((it) => `<li>${escapeHtml(it)}</li>`).join("")}</ul>` : ""}
          </div>`
        )
        .join("");

      const qaPapersHtml = (qa.papers || [])
        .map(
          (p) => `
          <div class="qa-metric-box" style="padding:0.6rem;">
            <strong>${escapeHtml(p.setLabel)} · ${escapeHtml(p.mode)}</strong>
            <div>Score: <strong>${escapeHtml(p.score)} / 100</strong> (${escapeHtml(p.statusLabel)})</div>
            <div class="small muted">Solver-Verified: ${escapeHtml(p.verificationStats?.independentlyVerified ?? 0)} | Academic Review: ${escapeHtml(p.verificationStats?.manualReviewNeeded ?? 0)} | Critical: ${escapeHtml((p.criticalErrors || []).length)}</div>
          </div>`
        )
        .join("");

      el.researchReportBody.innerHTML = `
        <div class="paper-header">
          <div class="practice-disclaimer-bar">${escapeHtml(rep.institution || "Exampoint AI Research Studio")}</div>
          <h1>${escapeHtml(rep.reportTitle)}</h1>
          <div class="paper-meta-row">
            <span><strong>Documented Historical Papers:</strong> ${escapeHtml(rep.evidenceSummary?.verifiedPaperCount ?? 0)}</span>
            <span><strong>Verified Questions:</strong> ${escapeHtml(rep.evidenceSummary?.verifiedQuestionCount ?? 0)}</span>
            <span><strong>Generated Sample Sets:</strong> ${escapeHtml(qa.paperCount ?? 0)}</span>
            <span><strong>Bundle Avg QA Score:</strong> ${escapeHtml(qa.averageQualityScore ?? 0)} / 100</span>
          </div>
        </div>
        ${qaPapersHtml ? `<div style="margin:0.85rem 0;"><h3>Deliverable 6: Sample-Paper Bundle Quality-Assurance Summary</h3><div class="qa-bars-grid">${qaPapersHtml}</div></div>` : ""}
        <div>${sectionsHtml}</div>
      `;
    } catch (err) {
      el.researchReportBody.innerHTML = `<p class="muted">Could not generate Research Report: ${escapeHtml(err.message)}</p>`;
    }
  }

  let _activePyqJobId = "";
  let _activePdfDocForJob = null;
  const BROWSER_JOBS_KEY = "exampoint_browser_pyq_jobs_v1";

  function loadBrowserJobs() {
    try {
      return JSON.parse(localStorage.getItem(BROWSER_JOBS_KEY) || "[]");
    } catch (_) {
      return [];
    }
  }

  function saveBrowserJob(jobState) {
    try {
      const jobs = loadBrowserJobs().filter((j) => j.job?.jobId !== jobState.job?.jobId);
      jobs.unshift(jobState);
      localStorage.setItem(BROWSER_JOBS_KEY, JSON.stringify(jobs.slice(0, 8)));
    } catch (_) { }
  }

  function renderPyqJobDashboard(statusObj) {
    if (!el.pyqJobDashboard) return;
    if (!statusObj || !statusObj.coverage) {
      el.pyqJobDashboard.classList.add("hidden");
      return;
    }
    el.pyqJobDashboard.classList.remove("hidden");
    const j = statusObj.job || {};
    const c = statusObj.coverage || {};
    const doneBatches = j.batchesCompleted ?? 0;
    const totalBatches = j.totalBatches ?? 1;

    if (el.pyqJobTitle) {
      el.pyqJobTitle.textContent = `PDF Extraction Coverage — ${j.filename || "Uploaded PDF"}`;
    }
    if (el.pyqJobSubtitle) {
      const stLabel = c.allPagesClean
        ? "100% Pages Completed & Verified Clean"
        : `${j.status || "in_progress"} — ${c.failedPages || 0} failed, ${c.pendingPages || 0} pending, ${c.needsReviewPages || 0} needs review`;
      el.pyqJobSubtitle.textContent = `Job ${j.jobId || ""} · Batches ${doneBatches}/${totalBatches} (batch size ${j.batchSize || 4}) · Status: ${stLabel}`;
    }
    if (el.pyqJobMetrics) {
      el.pyqJobMetrics.innerHTML = `
        <div class="qa-metric-box"><strong>Total pages:</strong> ${escapeHtml(c.totalPages ?? 0)}</div>
        <div class="qa-metric-box"><strong>Completed:</strong> ${escapeHtml(c.completedPages ?? 0)}</div>
        <div class="qa-metric-box"><strong>Pending:</strong> ${escapeHtml(c.pendingPages ?? 0)}</div>
        <div class="qa-metric-box"><strong>Failed:</strong> ${escapeHtml(c.failedPages ?? 0)}</div>
        <div class="qa-metric-box"><strong>Needs review:</strong> ${escapeHtml(c.needsReviewPages ?? 0)}</div>
        <div class="qa-metric-box"><strong>Page coverage:</strong> ${escapeHtml(c.coveragePercent ?? 0)}%</div>
        <div class="qa-metric-box"><strong>Questions extracted:</strong> ${escapeHtml(c.questionsExtracted ?? 0)}</div>
      `;
    }
    if (el.pyqJobProgressBar) {
      el.pyqJobProgressBar.style.width = `${Math.max(0, Math.min(100, Number(c.coveragePercent || 0)))}%`;
    }
    if (el.pyqJobPageStrip) {
      const pills = (statusObj.pageStatuses || [])
        .map(
          (ps) =>
            `<span class="page-cov-pill ${escapeHtml(ps.status)}" title="Page ${escapeHtml(ps.pageNumber)}: ${escapeHtml(ps.status)} (${escapeHtml(ps.extractedCount || 0)} Qs) ${escapeHtml(ps.errorMessage || ps.reason || "")}">P${escapeHtml(ps.pageNumber)}: ${escapeHtml(ps.extractedCount || 0)}Q</span>`
        )
        .join("");
      const miss = (c.missingPages || []).length ? `<div style="color:#f87171; margin-bottom:0.35rem;"><strong>Missing page records:</strong> ${escapeHtml(c.missingPages.join(", "))}</div>` : "";
      el.pyqJobPageStrip.innerHTML = `${miss}<div class="page-cov-strip">${pills}</div>`;
    }
  }

  function inferPaperMetaFromFilename(filename = "") {
    const clean = String(filename || "");
    const ym = clean.match(/(?:199[5-9]|20[0-2]\d)/);
    const cm = clean.match(/\b(\d{2})[-_/ ](\d)[-_ /](\d)\b/);
    return {
      inferredYear: ym ? Number(ym[0]) : null,
      inferredCode: cm ? `${cm[1]}/${cm[2]}/${cm[3]}` : "",
    };
  }

  let _queuedPyqEntries = [];
  const MAX_PYQ_UPLOAD_BYTES = 250_000_000;

  function isZipFile(file) {
    if (!file) return false;
    return /\.zip$/i.test(String(file.name || "")) || /zip/i.test(String(file.type || ""));
  }

  function makeQueuedPyqEntry(file, idx) {
    const tooBig = Number(file?.size || 0) > MAX_PYQ_UPLOAD_BYTES;
    return {
      id: `qf_${Date.now()}_${idx}`,
      file,
      isZip: isZipFile(file),
      status: tooBig ? "error" : "queued",
      statusText: tooBig ? "Exceeds 250 MB limit" : "Queued",
      jobId: "",
      extractedCount: 0,
      errorMessage: tooBig ? "File exceeds the 250 MB upload limit." : "",
    };
  }

  function setQueuedPyqFiles(filesList, { append = false } = {}) {
    const incoming = Array.from(filesList || []).filter((f) => f && f.name);
    if (!append) {
      _queuedPyqEntries = incoming.map((file, idx) => makeQueuedPyqEntry(file, idx));
    } else {
      for (const file of incoming) {
        if (_queuedPyqEntries.some((e) => e.file.name === file.name && e.file.size === file.size)) continue;
        _queuedPyqEntries.push(makeQueuedPyqEntry(file, _queuedPyqEntries.length));
      }
    }
    renderSelectedPyqFiles();
  }

  function renderSelectedPyqFiles() {
    if (!el.pyqFileSelectionList) return;
    if (!_queuedPyqEntries.length && (el.pyqFileInput?.files || []).length) {
      setQueuedPyqFiles(el.pyqFileInput.files, { append: false });
      return;
    }
    if (!_queuedPyqEntries.length) {
      el.pyqFileSelectionList.innerHTML = "";
      el.pyqFileSelectionList.classList.add("hidden");
      return;
    }
    const totalMb = (_queuedPyqEntries.reduce((s, e) => s + Number(e.file.size || 0), 0) / (1024 * 1024)).toFixed(1);
    const chips = _queuedPyqEntries
      .map((entry, idx) => {
        const f = entry.file;
        const { inferredYear, inferredCode } = inferPaperMetaFromFilename(f.name);
        const mb = Math.max(0.1, Number(f.size || 0) / (1024 * 1024)).toFixed(1);
        const tags = [entry.isZip ? "ZIP archive" : "", inferredYear ? `Year ${inferredYear}` : "", inferredCode ? `Code ${inferredCode}` : "", `${mb} MB`, entry.statusText || "Queued"]
          .filter(Boolean)
          .join(" · ");
        const actionBtn =
          entry.status === "error"
            ? `<button type="button" class="pyq-chip-btn pyq-chip-retry" data-qfid="${escapeHtml(entry.id)}" title="Retry this failed PDF">Retry</button>`
            : entry.status === "queued"
              ? `<button type="button" class="pyq-chip-btn pyq-chip-remove" data-qfid="${escapeHtml(entry.id)}" title="Remove from queue">&times;</button>`
              : "";
        return `<span class="pyq-file-chip ${escapeHtml(entry.status)}" title="${escapeHtml(entry.errorMessage || tags)}"><strong>#${idx + 1}</strong> ${escapeHtml(f.name)} <span class="muted">(${escapeHtml(tags)})</span>${actionBtn}</span>`;
      })
      .join("");
    el.pyqFileSelectionList.innerHTML = `<div style="width:100%; margin-bottom:0.25rem;"><strong>${_queuedPyqEntries.length} file(s) queued</strong> (${totalMb} MB total):</div>${chips}`;
    el.pyqFileSelectionList.classList.remove("hidden");

    el.pyqFileSelectionList.querySelectorAll(".pyq-chip-remove").forEach((btn) => {
      btn.addEventListener("click", () => {
        const qid = btn.dataset.qfid;
        _queuedPyqEntries = _queuedPyqEntries.filter((e) => e.id !== qid);
        renderSelectedPyqFiles();
      });
    });
    el.pyqFileSelectionList.querySelectorAll(".pyq-chip-retry").forEach((btn) => {
      btn.addEventListener("click", () => {
        const qid = btn.dataset.qfid;
        const found = _queuedPyqEntries.find((e) => e.id === qid);
        if (found) runBatchPyqExtraction({ retryEntry: found });
      });
    });
  }

  async function runWithConcurrency(items, workerFn, concurrency = 2) {
    const queue = items.map((item, idx) => ({ item, idx }));
    const workers = Array.from({ length: Math.max(1, Math.min(concurrency, items.length)) }, async () => {
      while (queue.length) {
        const next = queue.shift();
        if (!next) break;
        await workerFn(next.item, next.idx);
      }
    });
    await Promise.all(workers);
  }

  async function runBatchPyqExtraction({ retryOnly = false, retryEntry = null } = {}) {
    if (!_queuedPyqEntries.length && (el.pyqFileInput?.files || []).length) {
      setQueuedPyqFiles(el.pyqFileInput.files, { append: false });
    }
    const plainText = el.pyqPasteInput?.value?.trim() || "";
    if (!retryOnly && !retryEntry && !_queuedPyqEntries.length && !plainText) {
      showBanner("Select or drag & drop one or more PDF/image files first.", "error");
      return;
    }
    if (state.staticHostMode) {
      const pending = retryEntry ? [retryEntry] : _queuedPyqEntries;
      const zipEntries = pending.filter((e) => e && (e.isZip || isZipFile(e.file)));
      if (zipEntries.length && zipEntries.length === pending.filter(Boolean).length) {
        showBanner("ZIP archive analysis requires the local server mode (run `python3 server.py`). Static browser mode cannot unpack ZIP archives.", "error");
        return;
      }
    }
    if (state.staticHostMode && !hasLiveKey()) {
      openApiModal();
      showBanner("Add your Nematron API key in API Settings to extract PDF/image PYQs.", "error");
      return;
    }
    const batchSize = Math.max(1, Math.min(Number(el.pyqBatchSizeInput?.value || 4), 8));
    const examName = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const explicitYear = el.pyqYearInput?.value ? Number(el.pyqYearInput.value) : null;
    const explicitSetCode = el.pyqSetInput?.value?.trim() || "";
    const paperCategory = el.pyqCategorySelect?.value || "";
    const windowYears = Number(el.yearsSelect?.value || 15);
    const skipDuplicates = Boolean(el.pyqSkipDuplicatesToggle?.checked) && !retryOnly && !retryEntry;
    const model = el.modelSelect.value;
    const apiKey = getSavedApiKey();

    if (el.pyqBatchExtractBtn) el.pyqBatchExtractBtn.disabled = true;
    if (el.pyqIngestBtn) el.pyqIngestBtn.disabled = true;
    if (el.pyqRetryJobBtn) el.pyqRetryJobBtn.disabled = true;

    const workQueue = retryEntry
      ? [retryEntry]
      : retryOnly
        ? [(_queuedPyqEntries.find((e) => e.jobId === _activePyqJobId) || null)]
        : (_queuedPyqEntries.length ? _queuedPyqEntries : [null]);
    if (el.pyqJobDashboard) {
      el.pyqJobDashboard.classList.remove("hidden");
      if (el.pyqJobTitle) {
        el.pyqJobTitle.textContent = workQueue.length > 1
          ? `Overdrive Queue (0/${workQueue.length} PDFs) — Initializing...`
          : `Extracting PDF — ${workQueue[0]?.file ? workQueue[0].file.name : "Uploaded Paper"}`;
      }
      if (el.pyqJobSubtitle) el.pyqJobSubtitle.textContent = "Inspecting pages and launching parallel Overdrive batch extraction...";
    }

    const readFileAsDataUrl = (f) =>
      new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ""));
        reader.onerror = reject;
        reader.readAsDataURL(f);
      });

    let totalQsAllFiles = 0;
    let cleanFilesCount = 0;
    const fileFailures = [];

    try {
      for (let fIdx = 0; fIdx < workQueue.length; fIdx += 1) {
        const entry = workQueue[fIdx];
        const file = entry?.file || null;
        const filePrefix = workQueue.length > 1 ? `[PDF ${fIdx + 1}/${workQueue.length}] ` : "";
        const { inferredYear, inferredCode } = file ? inferPaperMetaFromFilename(file.name) : { inferredYear: null, inferredCode: "" };
        const examYear = explicitYear || inferredYear || null;
        const paperSetCode = explicitSetCode || inferredCode || "";

        if (entry) {
          entry.status = "running";
          entry.statusText = "Extracting...";
          entry.errorMessage = "";
          renderSelectedPyqFiles();
        }

        try {
          if (file && Number(file.size || 0) > MAX_PYQ_UPLOAD_BYTES) {
            throw new Error("File exceeds the 250 MB upload limit.");
          }
          if (file && isZipFile(file) && state.staticHostMode) {
            throw new Error("ZIP archive analysis requires the local server mode (python3 server.py). Static browser mode cannot unpack ZIP archives.");
          }
          if (state.staticHostMode) {
            if (skipDuplicates && file) {
              const dupRes = window.EXAMPOINT_BROWSER_CLIENT.isDuplicateSourceBrowser({ filename: file.name, examName, subject });
              if (dupRes.duplicate) {
                if (entry) {
                  entry.status = "skipped";
                  entry.statusText = `Skipped (${dupRes.count} Qs in bank)`;
                  renderSelectedPyqFiles();
                }
                cleanFilesCount += 1;
                continue;
              }
            }
            let doc = null;
            if (file) {
              doc = await openPdfDocWithPdfJs(file);
              _activePdfDocForJob = doc;
              if (doc) _activePdfDocsByName.set(file.name, doc);
            }
            const totalPages = doc ? doc.numPages : 1;
            const jobId = (retryOnly || retryEntry) && (entry?.jobId || _activePyqJobId) ? (entry?.jobId || _activePyqJobId) : `bjob_${Date.now()}_${fIdx}`;
            _activePyqJobId = jobId;
            if (entry) entry.jobId = jobId;
            let existingJob = loadBrowserJobs().find((j) => j.job?.jobId === jobId);
            if (!existingJob || (!retryOnly && !retryEntry)) {
              const allPageNums = Array.from({ length: totalPages }, (_, i) => i + 1);
              existingJob = {
                job: {
                  jobId,
                  filename: file ? `${filePrefix}${file.name}` : "Pasted_Text.txt",
                  examName,
                  subject,
                  totalPages,
                  batchSize,
                  batchesCompleted: 0,
                  totalBatches: Math.ceil(totalPages / batchSize),
                  status: "running",
                },
                pageStatuses: allPageNums.map((pn) => ({ pageNumber: pn, status: "pending", extractedCount: 0, reason: "", errorMessage: "" })),
                pendingPageNumbers: allPageNums,
                failedPageNumbers: [],
                needsReviewPageNumbers: [],
              };
            }
            const computeCov = (st) => {
              const ps = st.pageStatuses || [];
              const comp = ps.filter((x) => x.status === "completed").length;
              const fail = ps.filter((x) => x.status === "failed").length;
              const rev = ps.filter((x) => x.status === "needs_review").length;
              const pend = ps.filter((x) => x.status === "pending" || x.status === "processing").length;
              const qSum = ps.reduce((s, x) => s + Number(x.extractedCount || 0), 0);
              let pct = Number(((comp / Math.max(1, ps.length)) * 100).toFixed(1));
              if ((fail + rev + pend > 0) && pct >= 100) pct = 99.9;
              st.pendingPageNumbers = ps.filter((x) => x.status === "pending").map((x) => x.pageNumber);
              st.failedPageNumbers = ps.filter((x) => x.status === "failed").map((x) => x.pageNumber);
              st.needsReviewPageNumbers = ps.filter((x) => x.status === "needs_review").map((x) => x.pageNumber);
              st.coverage = {
                totalPages: ps.length,
                completedPages: comp,
                pendingPages: pend,
                failedPages: fail,
                needsReviewPages: rev,
                questionsExtracted: qSum,
                coveragePercent: pct,
                allPagesClean: fail + rev + pend === 0,
              };
              saveBrowserJob(st);
              renderPyqJobDashboard(st);
            };
            computeCov(existingJob);

            const queuePages = [...new Set([...(existingJob.pendingPageNumbers || []), ...(existingJob.failedPageNumbers || [])])].sort((a, b) => a - b);
            const browserChunks = [];
            for (let i = 0; i < queuePages.length; i += batchSize) browserChunks.push(queuePages.slice(i, i + batchSize));
            const fallbackB64 = !doc && file ? await readFileAsDataUrl(file) : "";

            await runWithConcurrency(
              browserChunks,
              async (chunk, bIdx) => {
                showBanner(`${filePrefix}Overdrive extracting pages ${chunk[0]}–${chunk[chunk.length - 1]} of ${totalPages}...`, "info");
                chunk.forEach((pn) => {
                  const pObj = existingJob.pageStatuses.find((x) => x.pageNumber === pn);
                  if (pObj) pObj.status = "processing";
                });
                computeCov(existingJob);
                try {
                  const renderedSlice = doc ? await renderPdfPageSubset(doc, chunk, 1.85, { compactForBatch: true }) : [];
                  const prevRes = await window.EXAMPOINT_BROWSER_CLIENT.previewBilingualExtractionBrowser({
                    filename: file ? file.name : "Pasted_Text.txt",
                    examName,
                    subject,
                    examYear,
                    paperSetCode,
                    plainText: bIdx === 0 ? plainText : "",
                    fileBase64: !renderedSlice.length ? fallbackB64 : "",
                    mimeType: file ? file.type || "" : "",
                    renderedPages: renderedSlice,
                    totalPages: renderedSlice.length || chunk.length,
                    batchSize: Math.min(batchSize, 3),
                    model,
                    apiKey,
                  });
                  window.EXAMPOINT_BROWSER_CLIENT.commitReviewedQuestionsBrowser({
                    questions: prevRes.preview.questions || [],
                    filename: file ? file.name : "Pasted_Text.txt",
                    examName,
                    subject,
                    examYear,
                    paperSetCode,
                    paperCategory,
                    totalPages,
                    ocrUsed: prevRes.preview.ocrUsed,
                    approveClean: false,
                  });
                  for (const pn of chunk) {
                    const pObj = existingJob.pageStatuses.find((x) => x.pageNumber === pn);
                    const pgQs = (prevRes.preview.questions || []).filter((q) => {
                      const m = String(q.pageRef || q.pageNumber || "").match(/\d+/);
                      const parsedPn = m ? Number(m[0]) : 0;
                      return (parsedPn || chunk[0]) === pn;
                    });
                    const anyRev = pgQs.some((q) => q.needsManualReview);
                    if (pObj) {
                      pObj.status = anyRev ? "needs_review" : "completed";
                      pObj.extractedCount = pgQs.length;
                      pObj.reason = pgQs.length ? `Extracted ${pgQs.length} Q(s)` : "No questions on page";
                      pObj.errorMessage = "";
                    }
                  }
                } catch (err) {
                  for (const pn of chunk) {
                    const pObj = existingJob.pageStatuses.find((x) => x.pageNumber === pn);
                    if (pObj) {
                      pObj.status = "failed";
                      pObj.errorMessage = err.message || String(err);
                    }
                  }
                  if (el.pyqJobSubtitle) el.pyqJobSubtitle.textContent = `${filePrefix}Batch error: ${err.message || err}`;
                  if (/API_KEY_INVALID|API key not valid|HTTP 401/i.test(err.message || "")) throw err;
                }
                existingJob.job.batchesCompleted += 1;
                computeCov(existingJob);
              },
              2
            );

            const qExt = Number(existingJob.coverage?.questionsExtracted || 0);
            totalQsAllFiles += qExt;
            if (existingJob.coverage?.allPagesClean) {
              cleanFilesCount += 1;
              if (entry) {
                entry.status = "done";
                entry.extractedCount = qExt;
                entry.statusText = `Done · ${qExt} Qs`;
                renderSelectedPyqFiles();
              }
            } else {
              const fErr = `${existingJob.coverage?.failedPages || 0} page(s) failed`;
              fileFailures.push({ name: existingJob.job.filename, error: fErr });
              if (entry) {
                entry.status = "error";
                entry.statusText = fErr;
                entry.errorMessage = fErr;
                renderSelectedPyqFiles();
              }
            }
            await loadPyqBank();
            continue;
          }

          if (file && isZipFile(file)) {
            showBanner(`${filePrefix}Uploading ZIP archive (${(Number(file.size || 0) / (1024 * 1024)).toFixed(1)} MB) & analyzing all supported files inside...`, "info");
            if (el.pyqMostRepeatedSubtitle) {
              el.pyqMostRepeatedSubtitle.textContent = `Unpacking and inspecting every supported document inside ${file.name}...`;
            }
            const zipMetaPayload = {
              filename: file.name,
              mimeType: file.type || "application/zip",
              board: examName,
              examName,
              subject,
              academicSession: el.appearingYearSelect?.value || "",
              examYear: explicitYear,
              paperSetCode: explicitSetCode,
              paperCategory,
              officialSourceUrl: el.pyqOfficialUrlInput?.value?.trim() || "",
              batchSize,
              resume: true,
              skipDuplicates,
            };
            const zipResp = await fetch("./api/pyq/job/start", {
              method: "POST",
              headers: {
                "Content-Type": file.type || "application/zip",
                "X-Exampoint-Meta": encodeURIComponent(JSON.stringify(zipMetaPayload)),
              },
              body: file,
            });
            const zipData = await zipResp.json();
            if (!zipResp.ok) throw new Error(zipData.error || `HTTP ${zipResp.status}`);
            const zipDocs = Array.isArray(zipData.documents) ? zipData.documents : [];
            const zipSkipped = Array.isArray(zipData.skipped) ? zipData.skipped : [];
            if (!zipDocs.length) {
              const skipNote = zipSkipped.slice(0, 3).map((s) => `${s.path || "entry"}: ${s.reason || "skipped"}`).join("; ");
              throw new Error(`No supported documents found inside ZIP archive${skipNote ? ` (${skipNote})` : "."}`);
            }
            if (entry) {
              entry.status = "running";
              entry.statusText = `Analyzing ZIP 0/${zipDocs.length}...`;
              renderSelectedPyqFiles();
            }
            let zipQs = 0;
            const zipFailures = [];
            for (let dIdx = 0; dIdx < zipDocs.length; dIdx += 1) {
              const child = zipDocs[dIdx];
              const childStart = child.start || {};
              const childName = child.filename || child.entryPath || `Entry ${dIdx + 1}`;
              const childLabel = childName.split("/").slice(-1)[0] || childName;
              if (entry) {
                entry.status = "running";
                entry.statusText = `Analyzing ZIP ${dIdx + 1}/${zipDocs.length}: ${childLabel}`;
                renderSelectedPyqFiles();
              }
              try {
                if (childStart.alreadyCompleted) {
                  zipQs += Number(childStart.coverage?.questionsExtracted || 0);
                  continue;
                }
                const childJobId = childStart.job?.jobId;
                if (!childJobId) throw new Error("Missing child extraction job id.");
                _activePyqJobId = childJobId;
                if (entry) entry.jobId = childJobId;
                if (el.pyqJobTitle) {
                  el.pyqJobTitle.textContent = `ZIP Archive — ${file.name} (${dIdx + 1}/${zipDocs.length}: ${childLabel})`;
                }
                renderPyqJobDashboard(childStart);
                const childBatches = Array.isArray(childStart.batches) ? childStart.batches : [];
                await runWithConcurrency(
                  childBatches,
                  async (pNums, bIdx) => {
                    showBanner(
                      `${filePrefix}ZIP [${dIdx + 1}/${zipDocs.length}] ${childLabel}: batch ${bIdx + 1}/${childBatches.length} (Pages ${pNums[0]}-${pNums[pNums.length - 1]})...`,
                      "info"
                    );
                    const bResp = await fetch("./api/pyq/job/process-batch", {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({
                        jobId: childJobId,
                        pageNumbers: pNums,
                        batchId: `zb_${dIdx + 1}_${bIdx + 1}_${pNums[0]}_${pNums[pNums.length - 1]}`,
                        plainText: "",
                        windowYears,
                        model,
                        apiKey,
                      }),
                    });
                    const bData = await bResp.json();
                    if (!bResp.ok) throw new Error(bData.error || `HTTP ${bResp.status}`);
                    renderPyqJobDashboard(bData);
                  },
                  2
                );
                const childFinalResp = await fetch(`./api/pyq/job/status?jobId=${encodeURIComponent(childJobId)}`);
                const childFinal = await childFinalResp.json();
                if (!childFinalResp.ok) throw new Error(childFinal.error || `HTTP ${childFinalResp.status}`);
                renderPyqJobDashboard(childFinal);
                const cc = childFinal.coverage || {};
                zipQs += Number(cc.questionsExtracted || 0);
                if (!cc.allPagesClean) {
                  zipFailures.push(`${childName} (${cc.failedPages || 0} failed / ${cc.needsReviewPages || 0} review)`);
                }
              } catch (childErr) {
                zipFailures.push(`${childName} (${childErr.message || childErr})`);
                if (/API_KEY_INVALID|API key not valid|HTTP 401/i.test(childErr.message || "")) throw childErr;
              }
            }
            totalQsAllFiles += zipQs;
            const skippedNote = zipSkipped.length ? ` ${zipSkipped.length} unsupported/unsafe entry(ies) skipped.` : "";
            if (el.pyqMostRepeatedSubtitle) {
              const skipReasons = zipSkipped.length
                ? ` Skipped: ${zipSkipped.slice(0, 3).map((s) => `${s.path || "entry"} (${s.reason || "skipped"})`).join("; ")}${zipSkipped.length > 3 ? `, +${zipSkipped.length - 3} more` : ""}.`
                : "";
              el.pyqMostRepeatedSubtitle.textContent = `ZIP archive "${file.name}" analyzed: ${zipDocs.length} supported document(s) processed, ${zipQs} question(s) extracted across the archive.${skipReasons}`;
            }

            // Automatic post-extraction double-check, safe auto-fix & manual edit handoff
            let postCheck = null;
            let postCheckError = "";
            const zipSourceNames = zipDocs.map((d) => String(d.filename || d.entryPath || "").trim()).filter(Boolean);
            if (zipSourceNames.length) {
              try {
                postCheck = await runArchivePostVerification({
                  sources: zipSourceNames,
                  fileName: file.name,
                  entry,
                  filePrefix,
                  examName,
                  subject,
                  model,
                  apiKey,
                });
              } catch (pcErr) {
                postCheckError = pcErr?.message || String(pcErr);
              }
            }
            await loadPyqBank();
            if (postCheck) refreshPostCheckAfterEdit();

            const postFlagged = Number(postCheck?.flaggedCount || 0);
            const postFixed = Number(postCheck?.correctedCount || 0);
            const postChecked = Number(postCheck?.checkedCount || 0);
            if (postCheckError) {
              showBanner(
                `${filePrefix}ZIP extracted ${zipQs} question(s), but automatic double-check failed: ${postCheckError}. You can still open Verified PYQ Bank and click Edit on any question to correct it manually.`,
                "error"
              );
            }

            if (zipFailures.length) {
              const zErr = `${zipFailures.length}/${zipDocs.length} file(s) had issues: ${zipFailures.slice(0, 3).join("; ")}${skippedNote}`;
              fileFailures.push({ name: file.name, error: zErr });
              if (entry) {
                entry.status = "error";
                entry.statusText = `${zipQs} Qs from ${zipDocs.length - zipFailures.length}/${zipDocs.length} files${postFlagged ? ` · ${postFlagged} need edit` : ""}`;
                entry.errorMessage = zErr;
                renderSelectedPyqFiles();
              }
            } else {
              cleanFilesCount += 1;
              if (entry) {
                entry.status = "done";
                entry.extractedCount = zipQs;
                entry.statusText = postCheckError
                  ? `Done · ${zipQs} Qs · auto-check failed (editable)`
                  : (postFlagged ? `Done · ${zipQs} Qs · ${postFlagged} need edit` : `Done · ${zipQs} Qs · double-checked ✓`);
                renderSelectedPyqFiles();
              }
              if (!postCheckError) {
                if (postCheck && postFlagged > 0) {
                  showBanner(
                    `${filePrefix}ZIP double-check complete: ${postChecked} question(s) checked, ${postFixed} auto-fixed. ${postFlagged} question(s) still need your review — use "Edit & Fix" in the Post-Extraction Double-Check card.${skippedNote}`,
                    "info"
                  );
                } else if (postCheck) {
                  showBanner(
                    `${filePrefix}ZIP archive analyzed & double-checked: ${zipDocs.length} supported file(s), ${zipQs} question(s) imported, ${postChecked} checked, ${postFixed} auto-fixed, all verified.${skippedNote}`,
                    "success"
                  );
                } else {
                  showBanner(`${filePrefix}ZIP archive analyzed: ${zipDocs.length} supported file(s) processed, ${zipQs} question(s) imported.${skippedNote}`, "success");
                }
              }
            }
            continue;
          }

          let startData;
          const targetJobId = retryEntry?.jobId || (retryOnly ? _activePyqJobId : "");
          if ((retryOnly || retryEntry) && targetJobId) {
            const sResp = await fetch(`./api/pyq/job/status?jobId=${encodeURIComponent(targetJobId)}`);
            startData = await sResp.json();
            if (!sResp.ok) throw new Error(startData.error || `HTTP ${sResp.status}`);
            const rem = [...new Set([...(startData.pendingPageNumbers || []), ...(startData.failedPageNumbers || [])])].sort((a, b) => a - b);
            startData.batches = [];
            for (let i = 0; i < rem.length; i += batchSize) startData.batches.push(rem.slice(i, i + batchSize));
          } else {
            const doc = file ? await openPdfDocWithPdfJs(file) : null;
            _activePdfDocForJob = doc;
            if (doc && file) _activePdfDocsByName.set(file.name, doc);
            showBanner(`${filePrefix}Uploading & inspecting all pages for ${file ? file.name : "text input"}...`, "info");
            const metaPayload = {
              filename: file ? file.name : "Pasted_PYQ_Excerpt.txt",
              mimeType: file ? file.type || "" : "",
              plainText,
              board: examName,
              examName,
              subject,
              academicSession: el.appearingYearSelect?.value || "",
              examYear,
              paperSetCode,
              paperCategory,
              officialSourceUrl: el.pyqOfficialUrlInput?.value?.trim() || "",
              batchSize,
              resume: true,
              skipDuplicates,
              clientTotalPages: doc ? doc.numPages : null,
            };
            const stResp = file
              ? await fetch("./api/pyq/job/start", {
                method: "POST",
                headers: {
                  "Content-Type": file.type || "application/pdf",
                  "X-Exampoint-Meta": encodeURIComponent(JSON.stringify(metaPayload)),
                },
                body: file,
              })
              : await fetch("./api/pyq/job/start", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(metaPayload),
              });
            startData = await stResp.json();
            if (!stResp.ok) throw new Error(startData.error || `HTTP ${stResp.status}`);
          }

          const jobId = startData.job.jobId;
          _activePyqJobId = jobId;
          if (entry) entry.jobId = jobId;

          if (startData.alreadyCompleted) {
            if (entry) {
              entry.status = "skipped";
              entry.statusText = `Skipped (${startData.coverage?.questionsExtracted || 0} Qs already imported)`;
              renderSelectedPyqFiles();
            }
            renderPyqJobDashboard(startData);
            cleanFilesCount += 1;
            continue;
          }

          if (workQueue.length > 1) startData.job.filename = `${filePrefix}${startData.job.filename}`;
          renderPyqJobDashboard(startData);

          const batches = startData.batches || [];
          await runWithConcurrency(
            batches,
            async (pNums, bIdx) => {
              showBanner(
                `${filePrefix}Overdrive batch ${bIdx + 1}/${batches.length} (Pages ${pNums[0]}–${pNums[pNums.length - 1]} of ${startData.coverage.totalPages})...`,
                "info"
              );
              const bResp = await fetch("./api/pyq/job/process-batch", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  jobId,
                  pageNumbers: pNums,
                  batchId: `b_${bIdx + 1}_${pNums[0]}_${pNums[pNums.length - 1]}`,
                  plainText: bIdx === 0 ? plainText : "",
                  windowYears,
                  model,
                  apiKey,
                }),
              });
              const bData = await bResp.json();
              if (!bResp.ok) throw new Error(bData.error || `HTTP ${bResp.status}`);
              if (workQueue.length > 1 && bData.job) bData.job.filename = `${filePrefix}${bData.job.filename}`;
              renderPyqJobDashboard(bData);
            },
            2
          );

          const finalResp = await fetch(`./api/pyq/job/status?jobId=${encodeURIComponent(jobId)}`);
          const finalData = await finalResp.json();
          if (workQueue.length > 1 && finalData.job) finalData.job.filename = `${filePrefix}${finalData.job.filename}`;
          renderPyqJobDashboard(finalData);
          const c = finalData.coverage || {};
          const qExt = Number(c.questionsExtracted || 0);
          totalQsAllFiles += qExt;
          if (c.allPagesClean) {
            cleanFilesCount += 1;
            if (entry) {
              entry.status = "done";
              entry.extractedCount = qExt;
              entry.statusText = `Done · ${qExt} Qs`;
              renderSelectedPyqFiles();
            }
          } else {
            const fErr = `${c.failedPages || 0} failed / ${c.needsReviewPages || 0} review`;
            fileFailures.push({ name: file ? file.name : jobId, error: fErr });
            if (entry) {
              entry.status = "error";
              entry.statusText = fErr;
              entry.errorMessage = fErr;
              renderSelectedPyqFiles();
            }
          }
          await loadPyqBank();
        } catch (fileErr) {
          const fname = file ? file.name : "Input";
          fileFailures.push({ name: fname, error: fileErr.message || String(fileErr) });
          if (entry) {
            entry.status = "error";
            entry.statusText = "Failed";
            entry.errorMessage = fileErr.message || String(fileErr);
            renderSelectedPyqFiles();
          }
          if (el.pyqJobSubtitle) {
            el.pyqJobSubtitle.textContent = `${filePrefix}Error on ${fname}: ${fileErr.message}`;
          }
          if (/API_KEY_INVALID|API key not valid|HTTP 401/i.test(fileErr.message || "")) {
            throw fileErr;
          }
        }
      }

      if (workQueue.length === 1 && !fileFailures.length) {
        showBanner(`Extraction complete: 100% pages processed, ${totalQsAllFiles} question(s) imported into Verified PYQ Bank!`, "success");
      } else if (!fileFailures.length) {
        showBanner(`Overdrive Archive Complete: all ${workQueue.length} PDF(s) extracted cleanly (${totalQsAllFiles} total questions imported)!`, "success");
      } else {
        const failTxt = fileFailures.map((f) => `${f.name} (${f.error})`).join("; ");
        showBanner(`Finished ${cleanFilesCount}/${workQueue.length} file(s) clean (${totalQsAllFiles} Qs). Needs attention: ${failTxt}`, "error");
      }
    } catch (err) {
      if (el.pyqJobSubtitle) el.pyqJobSubtitle.textContent = `Interrupted: ${err.message}. Click 'Resume / Retry Failed Pages' or check API Settings.`;
      showBanner(`PDF extraction error: ${err.message}`, "error");
      if (/API_KEY_INVALID|API key not valid|HTTP 401/i.test(err.message || "")) openApiModal();
    } finally {
      if (el.pyqBatchExtractBtn) el.pyqBatchExtractBtn.disabled = false;
      if (el.pyqIngestBtn) el.pyqIngestBtn.disabled = false;
      if (el.pyqRetryJobBtn) el.pyqRetryJobBtn.disabled = false;
    }
  }

  async function runArchivePostVerification({ sources = [], fileName = "archive.zip", entry = null, filePrefix = "", examName = "", subject = "", model = "", apiKey = "" } = {}) {
    const cleanSources = (sources || []).map((s) => String(s || "").trim()).filter(Boolean);
    if (!cleanSources.length) return null;
    if (entry) {
      entry.status = "running";
      entry.statusText = `Double-checking ${cleanSources.length} document(s)...`;
      renderSelectedPyqFiles();
    }
    if (el.pyqJobTitle) el.pyqJobTitle.textContent = `Post-Extraction Double-Check — ${fileName}`;
    if (el.pyqJobSubtitle) {
      el.pyqJobSubtitle.textContent = "Re-checking every extracted question against its source, auto-fixing safe issues, and preparing manual edit access for anything unresolved...";
    }
    showBanner(`${filePrefix}Double-checking extracted questions from ${fileName} and auto-fixing detected problems...`, "info");
    const resp = await fetch("./api/pyq/archive/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sources: cleanSources,
        examName,
        subject,
        model,
        apiKey,
        maxRetries: 2,
        autoVerifyClean: true,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
    renderPyqPostCheckCard({
      sources: cleanSources,
      checkedCount: data.checkedCount || 0,
      correctedCount: data.correctedCount || 0,
      verifiedCount: data.verifiedCount || 0,
      pendingCount: data.pendingCount || 0,
      remainingFlagged: data.remainingFlagged || [],
      deterministicOnly: Boolean(data.deterministicOnly),
    });
    if (el.pyqJobSubtitle) {
      el.pyqJobSubtitle.textContent = `Double-check finished: ${data.checkedCount || 0} checked, ${data.correctedCount || 0} auto-fixed, ${data.flaggedCount || 0} need manual edit.`;
    }
    return data;
  }

  async function handlePyqIngest() {
    await runBatchPyqExtraction({ retryOnly: false });
  }

  async function recalculateEditedQuestionKey() {
    const paper = getActivePaper();
    const q = findQuestionInPaper(paper, _editingQNum);
    if (!paper || !q) return;
    if (state.staticHostMode && !hasLiveKey()) {
      openApiModal();
      showBanner("Add your Nematron API key in API Settings to recalculate & verify answers in browser mode.", "error");
      return;
    }
    q.questionText = el.editQText.value.trim();
    q.options = el.editQOptions.value.split("\n").map((s) => s.trim()).filter(Boolean);
    q.correctAnswer = el.editQAnswer.value.trim();
    q.stepByStepSolution = el.editQSolution.value.trim();
    el.recalcEditQBtn.disabled = true;
    try {
      let data;
      if (state.staticHostMode) {
        data = await window.EXAMPOINT_BROWSER_CLIENT.verifySingleQuestionBrowser({
          paper,
          questionNumber: _editingQNum,
          model: el.modelSelect.value,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/paper/verify-question", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            paper,
            questionNumber: _editingQNum,
            model: el.modelSelect.value,
            apiKey: getSavedApiKey(),
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      state.papers[state.activePaperIndex] = data.paper;
      const updatedQ = findQuestionInPaper(data.paper, _editingQNum);
      if (updatedQ) {
        el.editQAnswer.value = updatedQ.correctAnswer || "";
        el.editQSolution.value = updatedQ.stepByStepSolution || "";
      }
      renderPaper();
      const method = data.recomputeInfo?.verified ? data.recomputeInfo.method : (data.recomputeInfo?.method || "T=0 Audit");
      showBanner(`Q${_editingQNum} answer key recalculated & verified (${method}; score ${data.qualityReport?.score ?? "?"}/100).`, "success");
    } catch (err) {
      showBanner(`Answer recalculation failed: ${err.message}`, "error");
    } finally {
      el.recalcEditQBtn.disabled = false;
    }
  }

  async function regenerateSection(secIdx) {
    const paper = getActivePaper();
    const sec = (paper?.sections || [])[secIdx];
    if (!paper || !sec) return;
    if (!hasLiveKey()) {
      openApiModal();
      return;
    }
    const instruction = window.prompt(
      `Regenerate ${sec.sectionName}: enter optional focus (e.g. 'more application numericals') or keep default:`,
      "Regenerate this section with fresh, distinct, high-yield board-standard questions."
    );
    if (instruction === null) return;
    showBanner(`Regenerating ${sec.sectionName} (${(sec.questions || []).length} questions) + QA audit...`, "info");
    try {
      let data;
      if (state.staticHostMode) {
        data = await window.EXAMPOINT_BROWSER_CLIENT.regenerateSectionBrowser({
          paper,
          sectionIndex: secIdx,
          instruction,
          model: el.modelSelect.value,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/paper/regenerate-section", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            paper,
            sectionIndex: secIdx,
            instruction,
            model: el.modelSelect.value,
            apiKey: getSavedApiKey(),
          }),
        });
        data = await resp.json();
        if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
      }
      state.papers[state.activePaperIndex] = data.paper;
      renderPaper();
      showBanner(`${sec.sectionName} regenerated & QA updated (${data.qualityReport?.score ?? "?"}/100).`, "success");
    } catch (err) {
      showBanner(`Failed to regenerate section: ${err.message}`, "error");
    }
  }

  function updateQuizScore() {
    const paper = getActivePaper();
    if (!paper || !el.practiceModeToggle.checked) {
      el.quizScorePill.classList.add("hidden");
      return;
    }

    const answers = getActiveQuizAnswers();
    let totalMcqMarks = 0;
    let earnedMarks = 0;
    let answered = 0;

    for (const sec of paper.sections || []) {
      for (const q of sec.questions || []) {
        if ((q.options || []).length > 0) {
          const marks = Number(q.marks ?? 4);
          const neg = Number(q.negativeMarks ?? 0);
          totalMcqMarks += marks;
          const chosen = answers[`q_${q.number}`];
          if (chosen !== undefined) {
            answered += 1;
            const correct = chosen.trim().toLowerCase() === String(q.correctAnswer || "").trim().toLowerCase();
            earnedMarks += correct ? marks : -neg;
          }
        }
      }
    }

    if (totalMcqMarks > 0) {
      el.quizScorePill.textContent = `MCQ Score: ${earnedMarks} / ${totalMcqMarks} (${answered} answered)`;
      el.quizScorePill.classList.remove("hidden");
    } else {
      el.quizScorePill.classList.add("hidden");
    }
  }

  // History persistence
  function loadHistory() {
    try {
      state.history = JSON.parse(localStorage.getItem(STORAGE_KEY_HISTORY) || "[]");
    } catch (_) {
      state.history = [];
    }
    renderHistory();
  }

  function saveToHistory(entry) {
    state.history.unshift({
      id: `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
      createdAt: new Date().toLocaleString(),
      ...entry,
    });
    state.history = state.history.slice(0, 20);
    localStorage.setItem(STORAGE_KEY_HISTORY, JSON.stringify(state.history));
    renderHistory();
  }

  function renderHistory() {
    el.historyBadge.textContent = String(state.history.length);
    if (!state.history.length) {
      el.historyList.innerHTML = `<p class="muted">No saved live analyses or sample papers yet. Run an analysis or generate a paper to save it here automatically.</p>`;
      return;
    }

    el.historyList.innerHTML = state.history
      .map(
        (item) => `
          <div class="history-item">
            <div style="display:flex; justify-content:space-between; gap:0.5rem;">
              <strong>${escapeHtml(item.exam)} — ${escapeHtml(item.subject)}</strong>
              <span class="pill">${escapeHtml(item.kind === "paper" ? `${(item.papers || []).length || 1} Sample Paper(s)` : "10-Yr Analysis")}</span>
            </div>
            <div class="small muted">${escapeHtml(item.createdAt)} · ${escapeHtml(item.model || "")}</div>
            <div style="display:flex; gap:0.5rem; margin-top:0.25rem;">
              <button type="button" class="btn btn-secondary load-history-btn" data-id="${escapeHtml(item.id)}" style="padding:0.4rem 0.75rem; font-size:0.82rem;">Open</button>
              <button type="button" class="btn btn-ghost delete-history-btn" data-id="${escapeHtml(item.id)}" style="padding:0.4rem 0.75rem; font-size:0.82rem;">Delete</button>
            </div>
          </div>
        `
      )
      .join("");

    el.historyList.querySelectorAll(".load-history-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const found = state.history.find((h) => h.id === btn.dataset.id);
        if (!found) return;
        state.currentMode = "live";
        state.currentSyllabus = found.syllabus || null;
        renderSyllabus();
        if (found.analysis) {
          state.currentAnalysis = found.analysis;
          state.currentGrounding = found.grounding || null;
          renderAnalysis();
        }
        if (found.papers && found.papers.length) {
          state.papers = found.papers;
          state.activePaperIndex = 0;
          state.quizAnswers = {};
          renderPaper();
        } else if (found.paper) {
          state.papers = [found.paper];
          state.activePaperIndex = 0;
          state.quizAnswers = {};
          renderPaper();
        }
        switchTab(found.kind === "paper" ? "paper" : "analysis");
      });
    });

    el.historyList.querySelectorAll(".delete-history-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.history = state.history.filter((h) => h.id !== btn.dataset.id);
        localStorage.setItem(STORAGE_KEY_HISTORY, JSON.stringify(state.history));
        renderHistory();
      });
    });
  }

  function renderSyllabus() {
    const syl = state.currentSyllabus;
    if (!syl) {
      el.syllabusCard.classList.add("hidden");
      el.paperSyllabusStrip.classList.add("hidden");
      return;
    }

    el.syllabusCard.classList.remove("hidden");
    el.syllabusCardTitle.textContent = syl.syllabusTitle || `Official Syllabus — ${syl.exam} (${syl.subject})`;
    el.syllabusCardSubtitle.textContent = syl.effectiveBoardNotice || "Prescribed units and deleted topics";
    el.syllabusYearPill.textContent = syl.appearingYear || el.appearingYearSelect.value;

    const unitsHtml = (syl.includedUnits || [])
      .map((u) => {
        const chHtml = (u.chapters || [])
          .map(
            (c) =>
              `<div class="small" style="margin-top:0.25rem;"><strong>${escapeHtml(c.chapter)}:</strong> ${escapeHtml((c.includedTopics || []).join(", "))}</div>`
          )
          .join("");
        return `
          <div class="chapter-item" style="margin-bottom:0.55rem;">
            <div class="chapter-top">
              <span class="chapter-title">${escapeHtml(u.unit)}</span>
              <span class="pill">${escapeHtml(u.marksWeightage || "Prescribed")}</span>
            </div>
            ${chHtml}
          </div>
        `;
      })
      .join("");

    const deleted = syl.deletedOrExcludedTopics || [];
    const deletedHtml = deleted.length
      ? `<div class="info-box small" style="margin-top:0.6rem;"><strong>Excluded / Deleted for ${escapeHtml(syl.appearingYear || "")} (Filtered out of Sample Papers):</strong> ${escapeHtml(deleted.join(" · "))}</div>`
      : `<div class="small muted" style="margin-top:0.5rem;">No deleted topics flagged for this academic year.</div>`;

    el.syllabusBody.innerHTML = `${unitsHtml}${deletedHtml}`;

    el.paperSyllabusStrip.classList.remove("hidden");
    el.paperSyllabusStrip.innerHTML = `
      <strong>Syllabus Locked (${escapeHtml(syl.appearingYear || "")}):</strong> ${escapeHtml(syl.syllabusTitle || `${syl.exam} ${syl.subject}`)}
      ${deleted.length ? `<div class="small muted" style="margin-top:0.25rem;">Excluded topics omitted from all 5 papers: ${escapeHtml(deleted.slice(0, 5).join(", "))}</div>` : ""}
    `;
  }

  // Live API Calls
  async function runFetchSyllabus() {
    hideBanner();
    if (!hasLiveKey()) {
      openApiModal();
      showBanner("Add your Nematron API key to fetch the official syllabus for your appearing year.", "error");
      return;
    }

    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const appearingYear = el.appearingYearSelect.value;
    const model = el.modelSelect.value;

    switchTab("analysis");
    el.loadingTitle.textContent = `Fetching ${appearingYear} syllabus for ${exam} (${subject})...`;
    el.loadingSubtitle.textContent = `Retrieving prescribed chapters and deleted/excluded topics via ${model}.`;
    el.analysisLoading.classList.remove("hidden");
    el.fetchSyllabusBtn.disabled = true;

    try {
      let json;
      if (state.staticHostMode) {
        json = await window.EXAMPOINT_BROWSER_CLIENT.fetchSyllabusBrowser({
          exam,
          subject,
          appearingYear,
          model,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/syllabus", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            exam,
            subject,
            appearingYear,
            model,
            apiKey: getSavedApiKey(),
          }),
        });
        json = await resp.json();
        if (!resp.ok) {
          throw new Error(json.error || `HTTP ${resp.status}`);
        }
      }

      state.currentSyllabus = json.syllabus;
      if (json.grounding) {
        state.currentGrounding = json.grounding;
        renderSources(state.currentGrounding);
      }
      renderSyllabus();
      showBanner(`Fetched ${appearingYear} syllabus for ${exam} (${subject}). Sample papers will strictly follow this syllabus.`, "success");
    } catch (err) {
      showBanner(`Syllabus fetch failed: ${err.message}`, "error");
    } finally {
      el.analysisLoading.classList.add("hidden");
      el.fetchSyllabusBtn.disabled = false;
    }
  }

  async function runAnalysis() {
    hideBanner();
    if (!hasLiveKey()) {
      openApiModal();
      showBanner("Add your Nematron API key to fetch real-time 10-year papers across the internet.", "error");
      return;
    }

    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const years = Number(el.yearsSelect.value || 15);
    const appearingYear = el.appearingYearSelect.value;
    const model = el.modelSelect.value;
    const customFocus = el.customFocusInput.value.trim();

    switchTab("analysis");
    el.loadingTitle.textContent = `Searching ${years}-year papers & ${appearingYear} syllabus for ${exam} (${subject})...`;
    el.loadingSubtitle.textContent = `Running analysis with ${model}. This typically takes 12–30 seconds.`;
    el.analysisLoading.classList.remove("hidden");
    const stopClock = startElapsedClock(el.analysisElapsedBadge);
    el.analyzeBtn.disabled = true;

    try {
      let json;
      if (state.staticHostMode) {
        json = await window.EXAMPOINT_BROWSER_CLIENT.analyzePyqsBrowser({
          exam,
          subject,
          years,
          appearingYear,
          syllabusContext: state.currentSyllabus,
          customFocus,
          model,
          apiKey: getSavedApiKey(),
        });
      } else {
        const resp = await fetch("./api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            exam,
            subject,
            years,
            appearingYear,
            syllabusContext: state.currentSyllabus,
            customFocus,
            model,
            apiKey: getSavedApiKey(),
          }),
        });
        json = await resp.json();
        if (!resp.ok) {
          throw new Error(json.error || `HTTP ${resp.status}`);
        }
      }

      state.currentMode = "live";
      state.currentAnalysis = json.analysis;
      state.currentGrounding = json.grounding;
      renderAnalysis();

      saveToHistory({
        kind: "analysis",
        exam,
        subject,
        model: json.grounding?.effectiveModel || json.model,
        analysis: json.analysis,
        syllabus: state.currentSyllabus,
        grounding: json.grounding,
      });

      showBanner(
        `Live ${years}-year analysis complete for ${exam} (${subject}, ${appearingYear}) using ${json.grounding?.effectiveModel || json.model}.`,
        "success"
      );
    } catch (err) {
      showBanner(`Analysis failed: ${err.message}`, "error");
    } finally {
      stopClock();
      el.analysisLoading.classList.add("hidden");
      el.analyzeBtn.disabled = false;
    }
  }

  function startElapsedClock(badgeEl) {
    if (!badgeEl) return () => { };
    const startedAt = Date.now();
    const renderTick = () => {
      const totalSec = Math.max(0, Math.floor((Date.now() - startedAt) / 1000));
      const mm = String(Math.floor(totalSec / 60)).padStart(2, "0");
      const ss = String(totalSec % 60).padStart(2, "0");
      badgeEl.textContent = `${mm}:${ss}`;
    };
    renderTick();
    const id = setInterval(renderTick, 1000);
    return () => clearInterval(id);
  }

  async function runGeneratePaper(opts = {}) {
    const appendNextOnly = Boolean(opts && opts.appendNextOnly);
    hideBanner();
    if (!hasLiveKey()) {
      openApiModal();
      showBanner("Add your Google Nematron API key to generate custom AI-predicted sample papers.", "error");
      return;
    }

    const exam = getEffectiveExamName();
    const subject = getEffectiveSubjectName();
    const years = Number(el.yearsSelect.value || 15);
    const appearingYear = el.appearingYearSelect.value;
    const model = el.modelSelect.value;
    const paperMode = el.paperModeSelect.value;
    const difficulty = el.difficultySelect.value;
    const generatedPapers = appendNextOnly ? [...state.papers] : [];
    const chosenSetIndices = appendNextOnly
      ? [Number.isInteger(opts.nextSetIndex) ? opts.nextSetIndex : generatedPapers.length]
      : [...(state.selectedSetIndices.length ? state.selectedSetIndices : [0])];
    const paperCount = appendNextOnly ? generatedPapers.length + 1 : chosenSetIndices.length;
    const questionCountRaw = el.questionsPerPaperSelect.value || "board-standard";
    const maxMcqsRaw = el.maxMcqSelect.value ?? "board-standard";
    const qDesc = questionCountRaw === "board-standard" ? "official board-standard questions & sections" : `${questionCountRaw} questions each`;

    switchTab("paper");
    el.paperLoadingTitle.textContent = `Fetching ${appearingYear} syllabus & preparing ${appendNextOnly ? "next sample paper" : `${paperCount} selected sample paper${paperCount > 1 ? "s" : ""}`}...`;
    el.paperLoadingSubtitle.textContent = `Grounded in authentic ${years}-year PYQs (${2026 - years + 1}–2026), generating one-by-one (${qDesc}) with T=0 re-solve + adversarial critic.`;
    if (el.paperStageBadge) el.paperStageBadge.textContent = "Starting";
    el.paperLoading.classList.remove("hidden");
    const stopClock = startElapsedClock(el.paperElapsedBadge);
    el.generatePaperBtn.disabled = true;
    el.quickGenerateBtn.disabled = true;

    try {
      let syllabusCtx = state.currentSyllabus;
      const baseReq = {
        exam,
        subject,
        years,
        appearingYear,
        paperMode,
        difficulty,
        questionCount: questionCountRaw === "board-standard" ? "board-standard" : Number(questionCountRaw),
        maxMcqs: maxMcqsRaw === "board-standard" ? "board-standard" : Number(maxMcqsRaw),
        model,
        analysisContext: state.currentAnalysis,
        apiKey: getSavedApiKey(),
      };

      if (!syllabusCtx || !syllabusCtx.includedUnits) {
        el.paperLoadingTitle.textContent = `Fetching ${appearingYear} syllabus & preparing sequential Set 1 of ${paperCount}...`;
        el.paperLoadingSubtitle.textContent = `Generating & verifying one by one (${qDesc}, T=0 re-solve + adversarial critic) so every set is 100% accurate.`;
        if (state.staticHostMode) {
          const sylRes = await window.EXAMPOINT_BROWSER_CLIENT.fetchSyllabusBrowser(baseReq);
          syllabusCtx = sylRes.syllabus;
        } else {
          const sResp = await fetch("./api/syllabus", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(baseReq),
          });
          const sJson = await sResp.json();
          if (!sResp.ok) throw new Error(sJson.error || `HTTP ${sResp.status}`);
          syllabusCtx = sJson.syllabus;
        }
        if (syllabusCtx) {
          state.currentSyllabus = syllabusCtx;
          renderSyllabus();
        }
      }

      let lastModel = model;
      let mergedGrounding = state.currentGrounding || { searchQueries: [], webSources: [] };
      const avoidQuestions = [];
      for (const existingPaper of generatedPapers) {
        for (const sec of existingPaper.sections || []) {
          for (const q of sec.questions || []) {
            if (q?.questionText) avoidQuestions.push(String(q.questionText).slice(0, 110));
          }
        }
      }

      for (let pos = 0; pos < chosenSetIndices.length; pos += 1) {
        const setIdx = chosenSetIndices[pos];
        const setLetter = String.fromCharCode(65 + (setIdx % 26));
        const setTypeName = SET_TYPE_NAMES[setIdx % SET_TYPE_NAMES.length] || `Set ${setLetter}`;
        const jobId = `job_${Date.now()}_${pos}`;
        const updateStageUi = (stage, detail) => {
          if (stage && el.paperStageBadge) el.paperStageBadge.textContent = stage;
          if (detail) {
            const prefix = generatedPapers.length > 0 ? `${generatedPapers.length} verified set(s) ready above · ` : "";
            el.paperLoadingSubtitle.textContent = `${prefix}${detail}`;
          }
        };
        el.paperLoadingTitle.textContent = `Generating & Auditing Sample Paper ${pos + 1} of ${chosenSetIndices.length} (Set ${setLetter}: ${setTypeName})...`;
        updateStageUi("Stage 2/4 · Drafting", `Preparing Set ${setLetter} (${setTypeName}) — ${qDesc}...`);

        const onePayload = {
          ...baseReq,
          paperCount: 1,
          setIndex: setIdx,
          totalPapers: paperCount,
          syllabusContext: syllabusCtx,
          avoidQuestions: avoidQuestions.slice(-45),
          jobId,
        };

        let oneJson;
        if (state.staticHostMode) {
          oneJson = await window.EXAMPOINT_BROWSER_CLIENT.generateSinglePaperBrowser({
            ...onePayload,
            onProgress: updateStageUi,
          });
        } else {
          const pollTimer = setInterval(async () => {
            try {
              const pr = await fetch(`./api/progress?id=${encodeURIComponent(jobId)}`);
              if (pr.ok) {
                const pj = await pr.json();
                if (pj?.stage || pj?.detail) updateStageUi(pj.stage, pj.detail);
              }
            } catch (_) { }
          }, 1200);
          try {
            const resp = await fetch("./api/generate-paper", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(onePayload),
            });
            oneJson = await resp.json();
            if (!resp.ok) throw new Error(oneJson.error || `HTTP ${resp.status}`);
          } finally {
            clearInterval(pollTimer);
          }
        }

        const p = oneJson.paper;
        if (!p) throw new Error(`Set ${setLetter} returned empty paper.`);
        generatedPapers.push(p);
        for (const sec of p.sections || []) {
          for (const q of sec.questions || []) {
            if (q?.questionText) avoidQuestions.push(String(q.questionText).slice(0, 110));
          }
        }
        if (oneJson.grounding) {
          mergedGrounding = oneJson.grounding;
          state.currentGrounding = mergedGrounding;
          renderSources(mergedGrounding);
        }
        lastModel = oneJson.grounding?.effectiveModel || oneJson.model || lastModel;

        state.currentMode = "live";
        state.papers = [...generatedPapers];
        state.selectedDownloadIndices = new Set(state.papers.map((_, i) => i));
        if (pos === 0 || appendNextOnly) {
          state.activePaperIndex = appendNextOnly ? generatedPapers.length - 1 : 0;
          if (!appendNextOnly && pos === 0) state.quizAnswers = {};
        }
        renderPaper();
      }

      saveToHistory({
        kind: "paper",
        exam,
        subject,
        model: lastModel,
        analysis: state.currentAnalysis,
        syllabus: state.currentSyllabus,
        grounding: mergedGrounding,
        papers: state.papers,
      });

      const firstStats = state.papers[0]?.compositionStats;
      showBanner(
        `Generated & verified ${state.papers.length} official-standard sample paper${state.papers.length === 1 ? "" : "s"} one-by-one${firstStats ? ` (${firstStats.totalQuestions} Qs/paper)` : ""} for ${exam} (${subject}, ${appearingYear})!`,
        "success"
      );
    } catch (err) {
      showBanner(
        generatedPapers.length
          ? `Stopped after ${generatedPapers.length} verified set(s): ${err.message}`
          : `Sample paper generation failed: ${err.message}`,
        "error"
      );
    } finally {
      stopClock();
      el.paperLoading.classList.add("hidden");
      el.generatePaperBtn.disabled = false;
      el.quickGenerateBtn.disabled = false;
    }
  }

  // Pre-export 5-set Verification Gate & Export Helpers
  function allPapersAlreadyVerified(papersList) {
    if (!papersList || !papersList.length) return false;
    return papersList.every((p) => {
      const issues = window.EXAMPOINT_BROWSER_CLIENT?.findIntegrityIssuesBrowser
        ? window.EXAMPOINT_BROWSER_CLIENT.findIntegrityIssuesBrowser(p)
        : [];
      return Boolean(p?.auditMeta?.verified) && issues.length === 0;
    });
  }

  async function verifyPapersBundle(force = false) {
    if (!state.papers.length) return false;
    if (!force && allPapersAlreadyVerified(state.papers)) {
      return true;
    }
    if (!hasLiveKey()) {
      showBanner("Preview papers are unverified demo samples. Add a Nematron API key and generate live papers for full T=0 math verification.", "error");
      return false;
    }

    const model = el.modelSelect.value;
    const appearingYear = el.appearingYearSelect.value;
    el.paperLoadingTitle.textContent = `Auditing & verifying all ${state.papers.length} sample paper sets...`;
    el.paperLoadingSubtitle.textContent = `Re-solving every question, checking solvability, MCQ options, and answer keys across Sets A–E before export.`;
    el.paperLoading.classList.remove("hidden");
    el.verifyAllBtn.disabled = true;
    el.exportDocxBtn.disabled = true;
    el.exportSingleDocxBtn.disabled = true;

    try {
      let json;
      if (state.staticHostMode) {
        const verified = await window.EXAMPOINT_BROWSER_CLIENT.verifyPapersBundleBrowser({
          apiKey: getSavedApiKey(),
          model,
          papers: state.papers,
          appearingYear,
          force,
        });
        json = { papers: verified };
      } else {
        const resp = await fetch("./api/verify-papers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            papers: state.papers,
            appearingYear,
            model,
            force,
            apiKey: getSavedApiKey(),
          }),
        });
        json = await resp.json();
        if (!resp.ok) throw new Error(json.error || `HTTP ${resp.status}`);
      }

      state.papers = json.papers || state.papers;
      renderPaper();
      const totalPatched = state.papers.reduce((acc, p) => acc + Number(p?.auditMeta?.patchedCount || 0), 0);
      const allOk = allPapersAlreadyVerified(state.papers);
      showBanner(
        allOk
          ? `All ${state.papers.length} sample paper sets passed independent solvability, option, and answer-key verification (${totalPatched} fixes applied)!`
          : `Audit completed across ${state.papers.length} sets (${totalPatched} fixes applied). Review any flagged set badge above.`,
        allOk ? "success" : "info"
      );
      return true;
    } catch (err) {
      showBanner(`Pre-export verification failed: ${err.message}`, "error");
      return false;
    } finally {
      el.paperLoading.classList.add("hidden");
      el.verifyAllBtn.disabled = false;
      el.exportDocxBtn.disabled = false;
      el.exportSingleDocxBtn.disabled = false;
    }
  }

  async function rasterizeSvgToPngDataUrl(svgStr) {
    if (!svgStr) return "";
    try {
      const withNs = svgStr.includes("xmlns=") ? svgStr : svgStr.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"');
      const blob = new Blob([withNs], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const img = await new Promise((resolve, reject) => {
        const im = new Image();
        im.onload = () => resolve(im);
        im.onerror = reject;
        im.src = url;
      });
      URL.revokeObjectURL(url);
      const scale = 2.2;
      const w = Math.max(240, Math.round((img.naturalWidth || 340) * scale));
      const h = Math.max(140, Math.round((img.naturalHeight || 200) * scale));
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(img, 0, 0, w, h);
      return canvas.toDataURL("image/png");
    } catch (_) {
      return "";
    }
  }

  async function attachRasterizedDiagramsForExport(papers) {
    const cloned = structuredClone(papers || []);
    for (const p of cloned) {
      for (const sec of p?.sections || []) {
        for (const q of sec?.questions || []) {
          if (!q.diagramImage && !q.diagramPng) {
            const svg = getQuestionDiagramSvgMarkup(q);
            if (svg) q.diagramPng = await rasterizeSvgToPngDataUrl(svg);
          }
          if (q?.orQuestion && !q.orQuestion.diagramImage && !q.orQuestion.diagramPng) {
            const oSvg = getQuestionDiagramSvgMarkup(q.orQuestion);
            if (oSvg) q.orQuestion.diagramPng = await rasterizeSvgToPngDataUrl(oSvg);
          }
        }
      }
    }
    return cloned;
  }

  function downloadFile(filename, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  async function exportPaperDocx(onlyActive = false) {
    if (!state.papers.length) return;
    hideBanner();
    let targetPapers = onlyActive ? [getActivePaper()].filter(Boolean) : getSelectedBundlePapers();
    if (!targetPapers.length) return;
    if (state.currentMode === "live" && !allPapersAlreadyVerified(targetPapers)) {
      const ok = await verifyPapersBundle(false);
      if (!ok) return;
      targetPapers = onlyActive ? [getActivePaper()].filter(Boolean) : getSelectedBundlePapers();
    }

    el.exportDocxBtn.disabled = true;
    el.exportSingleDocxBtn.disabled = true;
    try {
      const includeSolutions = el.includeMarkingSchemeToggle?.checked ?? true;
      const exportPapers = await attachRasterizedDiagramsForExport(targetPapers);
      let blob;
      if (state.staticHostMode) {
        blob = window.EXAMPOINT_BROWSER_CLIENT.buildDocxBlobBrowser(exportPapers, includeSolutions);
      } else {
        const resp = await fetch("./api/export-docx", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            papers: exportPapers,
            includeSolutions,
          }),
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          throw new Error(err.error || `HTTP ${resp.status}`);
        }
        blob = await resp.blob();
      }
      const first = targetPapers[0];
      const safeSlug = `${first.exam}_${first.subject}`.toLowerCase().replace(/[^a-z0-9]+/g, "_");
      const setTag = onlyActive ? `_${(first.setLabel || "set").toLowerCase().replace(/[^a-z0-9]+/g, "_")}` : `_${targetPapers.length}_sets`;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${safeSlug}${setTag}_board_sample_paper.docx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      showBanner(`DOCX export failed: ${err.message}`, "error");
    } finally {
      el.exportDocxBtn.disabled = false;
      el.exportSingleDocxBtn.disabled = false;
    }
  }

  function runPdfForgeAnimation({ title, subtitle }) {
    if (!el.pdfCompileOverlay) return Promise.resolve();
    const steps = [el.pdfForgeStep1, el.pdfForgeStep2, el.pdfForgeStep3].filter(Boolean);
    const setStage = (pct, activeIdx) => {
      if (el.pdfForgeProgressBar) el.pdfForgeProgressBar.style.width = `${pct}%`;
      if (el.pdfForgePercent) el.pdfForgePercent.textContent = `${pct}%`;
      steps.forEach((stepEl, i) => {
        stepEl.classList.toggle("done", i < activeIdx);
        stepEl.classList.toggle("active", i === activeIdx);
      });
    };

    if (el.pdfForgeTitle) el.pdfForgeTitle.textContent = title;
    if (el.pdfForgeSubtitle) el.pdfForgeSubtitle.textContent = subtitle;
    setStage(12, 0);
    el.pdfCompileOverlay.classList.remove("hidden");

    return new Promise((resolve) => {
      const timers = [];
      let finished = false;
      const finish = () => {
        if (finished) return;
        finished = true;
        timers.forEach((t) => clearTimeout(t));
        if (el.pdfForgeSkipBtn) {
          el.pdfForgeSkipBtn.removeEventListener("click", finish);
        }
        el.pdfCompileOverlay.classList.add("hidden");
        resolve();
      };

      if (el.pdfForgeSkipBtn) {
        el.pdfForgeSkipBtn.addEventListener("click", finish, { once: true });
      }

      timers.push(setTimeout(() => setStage(46, 1), 450));
      timers.push(setTimeout(() => setStage(82, 2), 1050));
      timers.push(setTimeout(() => setStage(100, 3), 1550));
      timers.push(setTimeout(finish, 1850));
    });
  }

  async function printPapersPdf(printAll = false) {
    if (!state.papers.length) return;
    let targetPapers = printAll ? getSelectedBundlePapers() : [getActivePaper()].filter(Boolean);
    if (!targetPapers.length) return;
    if (state.currentMode === "live" && !allPapersAlreadyVerified(targetPapers)) {
      const ok = await verifyPapersBundle(false);
      if (!ok) return;
      targetPapers = printAll ? getSelectedBundlePapers() : [getActivePaper()].filter(Boolean);
      if (!allPapersAlreadyVerified(targetPapers)) {
        showBanner("Audit finished with flagged blockers shown above. Review or fix flagged items before exporting PDF.", "error");
        return;
      }
    }

    const first = targetPapers[0];
    const layoutMode = el.pdfLayoutMode?.value || "full";
    const layoutCls =
      layoutMode === "questions" ? "print-questions-only" :
        layoutMode === "key" ? "print-key-only" :
          layoutMode === "solutions" ? "print-solutions-only" : "";
    const forgeTitle = printAll
      ? `Forging ${targetPapers.length}-Set ${first?.exam || "Board"} PDF Bundle...`
      : `Forging ${first?.setLabel || "Active"} ${first?.subject || "Sample Paper"} PDF...`;
    const forgeSubtitle = `${first?.exam || ""} · ${first?.subject || ""} (${targetPapers.length} verified paper${targetPapers.length > 1 ? "s" : ""} · ${layoutMode} layout)`;

    const clearLayoutCls = () => {
      document.body.classList.remove("print-questions-only", "print-key-only", "print-solutions-only");
    };
    clearLayoutCls();
    if (layoutCls) document.body.classList.add(layoutCls);

    if (printAll) {
      if (window._printCleanupTimer) clearTimeout(window._printCleanupTimer);
      el.allPapersPrintSheet.innerHTML = targetPapers
        .map(
          (p, idx) =>
            `<article class="paper-sheet card print-paper-bundle-item">${buildPaperSheetHtml(p, {
              interactive: false,
              paperIndex: idx,
            })}</article>`
        )
        .join("");
      document.body.classList.add("printing-all");
      const cleanup = () => {
        if (window._printCleanupTimer) {
          clearTimeout(window._printCleanupTimer);
          window._printCleanupTimer = null;
        }
        document.body.classList.remove("printing-all");
        clearLayoutCls();
        el.allPapersPrintSheet.innerHTML = "";
        window.removeEventListener("afterprint", cleanup);
      };
      window.addEventListener("afterprint", cleanup);
      window._printCleanupTimer = setTimeout(cleanup, 180000);
      await runPdfForgeAnimation({ title: forgeTitle, subtitle: forgeSubtitle });
      window.print();
    } else {
      document.body.classList.remove("printing-all");
      el.allPapersPrintSheet.innerHTML = "";
      const cleanupSingle = () => {
        clearLayoutCls();
        window.removeEventListener("afterprint", cleanupSingle);
      };
      window.addEventListener("afterprint", cleanupSingle);
      await runPdfForgeAnimation({ title: forgeTitle, subtitle: forgeSubtitle });
      window.print();
    }
  }

  async function printSpecialReport(clsName, title, subtitle) {
    document.body.classList.remove("printing-analysis", "printing-pyq", "printing-research", "printing-all");
    document.body.classList.add(clsName);
    const cleanup = () => {
      document.body.classList.remove("printing-analysis", "printing-pyq", "printing-research");
      window.removeEventListener("afterprint", cleanup);
    };
    window.addEventListener("afterprint", cleanup);
    await runPdfForgeAnimation({ title, subtitle });
    window.print();
  }

  async function exportPaperMarkdown() {
    if (!state.papers.length) return;
    if (state.currentMode === "live" && !allPapersAlreadyVerified(state.papers)) {
      const ok = await verifyPapersBundle(false);
      if (!ok) return;
    }
    const first = state.papers[0];
    const includeSolutions = el.includeMarkingSchemeToggle?.checked ?? true;
    const lines = [];

    state.papers.forEach((rawP, idx) => {
      const p = window.EXAMPOINT_BROWSER_CLIENT?.normalizePaperMath
        ? window.EXAMPOINT_BROWSER_CLIENT.normalizePaperMath(structuredClone(rawP))
        : rawP;
      if (idx > 0) lines.push("\n---\n");
      lines.push(
        `# ${p.paperTitle || `${p.exam} Sample Paper ${idx + 1}`}`,
        `- **Exam:** ${p.exam} | **Subject:** ${p.subject} | **QP Code:** ${p.qpCode || p.setLabel || "SET-A"}`,
        `- **Time Allowed:** ${p.durationMinutes} mins | **Maximum Marks:** ${p.maxMarks}`,
        "",
        "## General Instructions",
        ...(p.generalInstructions || []).map((i) => `- ${i}`),
        ""
      );

      for (const sec of p.sections || []) {
        lines.push(`## ${sec.sectionName}`);
        if (sec.description) lines.push(`_${sec.description}_`, "");
        for (const q of sec.questions || []) {
          lines.push(`**Q${q.number}.** ${q.questionText} **[${q.marks} Mark${Number(q.marks) === 1 ? "" : "s"}]**`, "");
          if ((q.options || []).length) {
            q.options.forEach((opt, i) => lines.push(`- **(${String.fromCharCode(65 + i)})** ${opt}`));
            lines.push("");
          }
          if (q.orQuestion && q.orQuestion.questionText) {
            lines.push(`**OR**`, "", `${q.orQuestion.questionText} **[${q.marks} Mark${Number(q.marks) === 1 ? "" : "s"}]**`, "");
          }
        }
      }

      if (includeSolutions) {
        const mdHeading =
          p.sourceOrigin === "official_board_sqp"
            ? `Official Marking Scheme & Solutions (${p.qpCode || p.setLabel || "SET-A"})`
            : `SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS (${p.qpCode || p.setLabel || "SET-A"})`;
        lines.push("", `## ${mdHeading}`, "");
        for (const sec of p.sections || []) {
          for (const q of sec.questions || []) {
            lines.push(`- **Q${q.number}:** ${q.correctAnswer} — ${q.stepByStepSolution}`);
            if (q.orQuestion && q.orQuestion.correctAnswer) {
              lines.push(`  - **OR:** ${q.orQuestion.correctAnswer} — ${q.orQuestion.stepByStepSolution}`);
            }
          }
        }
      }
    });

    const safeSlug = `${first.exam}_${first.subject}`.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    downloadFile(`${safeSlug}_${state.papers.length}_board_sample_papers.md`, lines.join("\n"), "text/markdown;charset=utf-8");
  }

  async function exportPaperJson() {
    if (!state.papers.length) return;
    if (state.currentMode === "live" && !allPapersAlreadyVerified(state.papers)) {
      const ok = await verifyPapersBundle(false);
      if (!ok) return;
    }
    const normalized = state.papers.map((rawP) =>
      window.EXAMPOINT_BROWSER_CLIENT?.normalizePaperMath
        ? window.EXAMPOINT_BROWSER_CLIENT.normalizePaperMath(structuredClone(rawP))
        : rawP
    );
    const first = normalized[0];
    const safeSlug = `${first.exam}_${first.subject}`.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    downloadFile(
      `${safeSlug}_${normalized.length}_sample_papers.json`,
      JSON.stringify({ papers: normalized }, null, 2),
      "application/json;charset=utf-8"
    );
  }

  // Modal & Theme
  function openApiModal() {
    el.apiKeyInput.value = getSavedApiKey();
    el.apiModal.classList.remove("hidden");
  }

  function closeApiModal() {
    el.apiModal.classList.add("hidden");
  }

  function initTheme() {
    const saved = localStorage.getItem(STORAGE_KEY_THEME) || "dark";
    document.documentElement.setAttribute("data-theme", saved);
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "dark";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem(STORAGE_KEY_THEME, next);
  }

  // Bootstrap
  async function init() {
    initTheme();
    loadHistory();

    try {
      const [healthRes, examsRes] = await Promise.all([fetch("./api/health"), fetch("./api/exams")]);
      if (!healthRes.ok || !examsRes.ok) {
        throw new Error("Static host detected");
      }
      const health = await healthRes.json();
      const examsData = await examsRes.json();
      state.staticHostMode = false;
      state.serverKeyConfigured = Boolean(health.serverKeyConfigured);
      state.models = health.models || [];
      state.exams = examsData.exams || [];
    } catch (_) {
      state.staticHostMode = true;
      state.serverKeyConfigured = false;
      state.models = window.EXAMPOINT_STATIC_CATALOG?.models || [];
      state.exams = window.EXAMPOINT_STATIC_CATALOG?.exams || [];
    }

    populateModelSelect();
    populateExamSelect();
    updateApiStatusUI();
    loadDemoForExam(el.examSelect.value);
    loadPyqBank();

    // Event bindings
    el.examSelect.addEventListener("change", onExamChanged);
    el.subjectSelect.addEventListener("change", onSubjectChanged);
    el.appearingYearSelect.addEventListener("change", onAppearingYearChanged);
    el.fetchSyllabusBtn.addEventListener("click", runFetchSyllabus);
    const syncYearWindowLabel = () => {
      const yrs = Number(el.yearsSelect?.value || 15);
      const span = el.analyzeBtn?.querySelector("span");
      if (span) span.textContent = `Analyze ${yrs}-Yr Trends`;
    };
    syncYearWindowLabel();
    el.yearsSelect?.addEventListener("change", () => {
      syncYearWindowLabel();
      loadPyqBank();
    });
    el.analyzeBtn.addEventListener("click", runAnalysis);
    el.quickGenerateBtn.addEventListener("click", runGeneratePaper);
    el.generatePaperBtn.addEventListener("click", runGeneratePaper);

    const renderSetTypeChips = () => {
      const selected = new Set(state.selectedSetIndices);
      const count = selected.size;
      if (el.setTypesChipGroup) {
        el.setTypesChipGroup.querySelectorAll(".set-type-chip").forEach((btn) => {
          btn.classList.toggle("active", selected.has(Number(btn.dataset.setIdx)));
        });
      }
      if (el.setTypesPromptLabel) {
        el.setTypesPromptLabel.textContent =
          count === 1
            ? `Choose which 1 sample paper type to generate (${SET_TYPE_NAMES[state.selectedSetIndices[0]]}):`
            : count === 5
              ? "All 5 sample paper types selected (Sets A–E):"
              : `Choose which ${count} sample paper types to generate (${count} selected):`;
      }
      const btnText =
        count === 1
          ? `Generate 1 Paper (${SET_TYPE_NAMES[state.selectedSetIndices[0]]})`
          : `Generate ${count} Sample Papers`;
      if (el.generatePaperBtn) el.generatePaperBtn.textContent = btnText;
      if (el.quickGenerateLabel) el.quickGenerateLabel.textContent = btnText;
    };

    const syncPaperCountUi = (val) => {
      const n = Math.max(1, Math.min(Number(val || 5), 5));
      if (el.paperCountSelect) el.paperCountSelect.value = String(n);
      if (el.quickPaperCountSelect) el.quickPaperCountSelect.value = String(n);
      let next = [...state.selectedSetIndices];
      if (n === 5) {
        next = [0, 1, 2, 3, 4];
      } else if (next.length > n) {
        next = next.slice(0, n);
      } else if (next.length < n) {
        for (let i = 0; i < 5 && next.length < n; i += 1) {
          if (!next.includes(i)) next.push(i);
        }
        next.sort((a, b) => a - b);
      }
      state.selectedSetIndices = next;
      renderSetTypeChips();
    };

    el.paperCountSelect.addEventListener("change", (e) => syncPaperCountUi(e.target.value));
    el.quickPaperCountSelect?.addEventListener("change", (e) => syncPaperCountUi(e.target.value));
    el.setTypesChipGroup?.querySelectorAll(".set-type-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const idx = Number(chip.dataset.setIdx);
        const curCount = state.selectedSetIndices.length;
        if (curCount === 1) {
          state.selectedSetIndices = [idx];
        } else if (state.selectedSetIndices.includes(idx)) {
          state.selectedSetIndices = state.selectedSetIndices.filter((x) => x !== idx);
        } else {
          state.selectedSetIndices = [...state.selectedSetIndices, idx].sort((a, b) => a - b);
        }
        const n = state.selectedSetIndices.length;
        if (el.paperCountSelect) el.paperCountSelect.value = String(n);
        if (el.quickPaperCountSelect) el.quickPaperCountSelect.value = String(n);
        renderSetTypeChips();
      });
    });
    syncPaperCountUi(el.paperCountSelect?.value || 5);

    el.tabs.forEach((tab) => {
      tab.addEventListener("click", () => switchTab(tab.dataset.tab));
    });

    el.practiceModeToggle.addEventListener("change", renderPaper);
    el.showAllSolutionsToggle.addEventListener("change", renderPaper);
    el.includeMarkingSchemeToggle.addEventListener("change", renderPaper);
    el.downloadCountSelect?.addEventListener("change", () => syncExportCountControls(true));
    el.verifyAllBtn.addEventListener("click", () => verifyPapersBundle(true));
    el.printAllBtn.addEventListener("click", () => printPapersPdf(true));
    el.printSingleBtn.addEventListener("click", () => printPapersPdf(false));
    el.exportDocxBtn.addEventListener("click", () => exportPaperDocx(false));
    el.exportSingleDocxBtn.addEventListener("click", () => exportPaperDocx(true));
    el.exportMdBtn.addEventListener("click", exportPaperMarkdown);
    el.exportJsonBtn.addEventListener("click", exportPaperJson);
    el.printAnalysisReportBtn?.addEventListener("click", () =>
      printSpecialReport("printing-analysis", "Forging Chapter-Wise PYQ Analysis Report (PDF)...", `${getEffectiveExamName()} · ${getEffectiveSubjectName()}`)
    );
    el.printPyqReportBtn?.addEventListener("click", () =>
      printSpecialReport("printing-pyq", "Forging Verified PYQ Frequency Report (PDF)...", `${getEffectiveExamName()} · ${getEffectiveSubjectName()}`)
    );
    el.pyqPreviewBtn?.addEventListener("click", previewBilingualPyq);
    el.pyqCommitBtn?.addEventListener("click", commitStagedPyqs);
    el.pyqDiscardStagingBtn?.addEventListener("click", () => renderPyqStagingPreview(null));
    el.pyqStatusFilter?.addEventListener("change", loadPyqBank);
    el.pyqSourceFilter?.addEventListener("change", loadPyqBank);
    el.pyqVerifyAllBtn?.addEventListener("click", () => verifyAllPendingPyqs({}));
    el.pyqFixFlaggedBtn?.addEventListener("click", () => repairFlaggedQuestions({ autoVerify: true }));
    el.pyqBankReviewBtn?.addEventListener("click", () => openSideBySideModal(""));
    el.pyqOpenReviewBtn?.addEventListener("click", () => {
      const firstSrc = _queuedPyqEntries.find((e) => e.file)?.file?.name || _latestBankSources[0] || "";
      openSideBySideModal(firstSrc);
    });
    el.sbsCloseBtn?.addEventListener("click", closeSideBySideModal);
    el.sbsFixFlaggedBtn?.addEventListener("click", () => repairFlaggedQuestions({ sourcePdf: _sbsState.sourcePdf, autoVerify: true }));
    el.pyqSideBySideModal?.addEventListener("click", (e) => {
      if (e.target === el.pyqSideBySideModal) closeSideBySideModal();
    });
    el.sbsSourceSelect?.addEventListener("change", () => {
      _sbsState.sourcePdf = el.sbsSourceSelect.value;
      _sbsState.pageNum = 1;
      renderSideBySideModal();
    });
    el.sbsQuestionScopeSelect?.addEventListener("change", renderSideBySideModal);
    el.sbsPrevPageBtn?.addEventListener("click", () => {
      if (_sbsState.pageNum > 1) {
        if ((el.sbsQuestionScopeSelect?.value || "all") === "page") {
          _sbsState.pageNum -= 1;
          renderSideBySideModal();
        } else {
          scrollSbsToPage(_sbsState.pageNum - 1, { scrollLeft: true, scrollRight: Boolean(el.sbsSyncScrollToggle?.checked) });
        }
      }
    });
    el.sbsNextPageBtn?.addEventListener("click", () => {
      if (_sbsState.pageNum < _sbsState.totalPages) {
        if ((el.sbsQuestionScopeSelect?.value || "all") === "page") {
          _sbsState.pageNum += 1;
          renderSideBySideModal();
        } else {
          scrollSbsToPage(_sbsState.pageNum + 1, { scrollLeft: true, scrollRight: Boolean(el.sbsSyncScrollToggle?.checked) });
        }
      }
    });
    el.sbsZoomOutBtn?.addEventListener("click", () => updateSbsZoom((_sbsState.zoom || 1.0) - 0.15));
    el.sbsZoomInBtn?.addEventListener("click", () => updateSbsZoom((_sbsState.zoom || 1.0) + 0.15));
    el.sbsZoomResetBtn?.addEventListener("click", () => updateSbsZoom(1.0));
    el.sbsNextErrorBtn?.addEventListener("click", jumpToNextSbsError);

    // Bidirectional Synchronized / Independent Scroll Listeners
    el.sbsPdfPageContainer?.addEventListener("scroll", () => {
      const box = el.sbsPdfPageContainer;
      if (!box) return;
      const boxTop = box.getBoundingClientRect().top + 80;
      let visiblePage = _sbsState.pageNum;
      box.querySelectorAll(".sbs-page-sheet").forEach((sheet) => {
        if (sheet.getBoundingClientRect().top <= boxTop) {
          visiblePage = Number(sheet.dataset.page || visiblePage);
        }
      });
      if (visiblePage !== _sbsState.pageNum) {
        updateSbsPageIndicator(visiblePage);
        if (el.sbsSyncScrollToggle?.checked && performance.now() > (_sbsState.scrollLockUntil || 0)) {
          _sbsState.scrollLockUntil = performance.now() + 250;
          const rightAnchor = el.sbsQuestionsContainer?.querySelector(`.sbs-right-page-anchor[data-page="${visiblePage}"]`);
          rightAnchor?.scrollIntoView({ behavior: "auto", block: "start" });
        }
      }
    });

    el.sbsQuestionsContainer?.addEventListener("scroll", () => {
      const box = el.sbsQuestionsContainer;
      if (!box) return;
      const boxTop = box.getBoundingClientRect().top + 70;
      let visiblePage = _sbsState.pageNum;
      box.querySelectorAll(".sbs-right-page-anchor").forEach((anc) => {
        if (anc.getBoundingClientRect().top <= boxTop) {
          visiblePage = Number(anc.dataset.page || visiblePage);
        }
      });
      if (visiblePage !== _sbsState.pageNum) {
        updateSbsPageIndicator(visiblePage);
        if (el.sbsSyncScrollToggle?.checked && performance.now() > (_sbsState.scrollLockUntil || 0)) {
          _sbsState.scrollLockUntil = performance.now() + 250;
          const leftSheet = el.sbsPdfPageContainer?.querySelector(`.sbs-page-sheet[data-page="${visiblePage}"]`);
          leftSheet?.scrollIntoView({ behavior: "auto", block: "start" });
        }
      }
    });
    el.sbsVerifyPdfBtn?.addEventListener("click", async () => {
      if (el.pyqSourceFilter) el.pyqSourceFilter.value = _sbsState.sourcePdf;
      await verifyAllPendingPyqs({ sourcePdfOverride: _sbsState.sourcePdf });
    });
    el.sbsAutoVerifyPdfBtn?.addEventListener("click", async () => {
      if (el.pyqSourceFilter) el.pyqSourceFilter.value = _sbsState.sourcePdf;
      await runAutoPdfVerification(_sbsState.sourcePdf);
    });
    el.sbsRelinkPdfInput?.addEventListener("change", async () => {
      const f = el.sbsRelinkPdfInput?.files?.[0];
      if (!f) return;
      const d = await openPdfDocWithPdfJs(f);
      if (d) {
        _activePdfDocsByName.set(_sbsState.sourcePdf || f.name, d);
        _sbsState.pageNum = 1;
        await renderSideBySideModal();
        showBanner(`Linked local PDF (${d.numPages} pages) for side-by-side preview!`, "success");
      }
    });
    el.pyqDeleteFilteredBtn?.addEventListener("click", () => deletePyqByScope({}));
    el.pyqClearSubjectBtn?.addEventListener("click", () => deletePyqByScope({ clearAllSubject: true }));
    el.pyqExportBtn?.addEventListener("click", () => {
      const ex = getEffectiveExamName();
      const sb = getEffectiveSubjectName();
      if (state.staticHostMode) {
        const cli = window.EXAMPOINT_BROWSER_CLIENT;
        const payload = {
          exam: ex,
          subject: sb,
          evidence: cli.analyzeEvidenceBrowser({ examName: ex, subject: sb }),
          questions: cli.listPyqBankBrowser({ examName: ex, subject: sb }),
        };
        downloadFile("verified_pyq_bank.json", JSON.stringify(payload, null, 2), "application/json;charset=utf-8");
      } else {
        window.open(`./api/pyq/export?exam=${encodeURIComponent(ex)}&subject=${encodeURIComponent(sb)}`, "_blank");
      }
    });
    el.pyqFileInput?.addEventListener("change", () => setQueuedPyqFiles(el.pyqFileInput.files, { append: false }));
    if (el.pyqDropzone) {
      el.pyqDropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        el.pyqDropzone.classList.add("dragover");
      });
      el.pyqDropzone.addEventListener("dragleave", () => el.pyqDropzone.classList.remove("dragover"));
      el.pyqDropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        el.pyqDropzone.classList.remove("dragover");
        if (e.dataTransfer?.files?.length) setQueuedPyqFiles(e.dataTransfer.files, { append: true });
      });
    }
    el.pyqBatchExtractBtn?.addEventListener("click", () => runBatchPyqExtraction({ retryOnly: false }));
    el.pyqRetryJobBtn?.addEventListener("click", () => runBatchPyqExtraction({ retryOnly: true }));
    el.pyqRefreshJobBtn?.addEventListener("click", async () => {
      if (_activePyqJobId && !state.staticHostMode) {
        const resp = await fetch(`./api/pyq/job/status?jobId=${encodeURIComponent(_activePyqJobId)}`);
        if (resp.ok) renderPyqJobDashboard(await resp.json());
      } else {
        await loadPyqBank();
      }
    });
    el.pyqIngestBtn?.addEventListener("click", handlePyqIngest);
    el.pyqRefreshBtn?.addEventListener("click", loadPyqBank);
    el.refreshQualityDashboardBtn?.addEventListener("click", loadQualityDashboard);
    el.refreshResearchBtn?.addEventListener("click", loadResearchReport);
    el.printResearchReportBtn?.addEventListener("click", async () => {
      await loadResearchReport();
      await printSpecialReport("printing-research", "Forging Academic Research & QA Report (PDF)...", `${getEffectiveExamName()} · ${getEffectiveSubjectName()}`);
    });
    el.exportResearchMdBtn?.addEventListener("click", async () => {
      await loadResearchReport();
      if (_latestResearchMarkdown) {
        downloadFile("exampoint_academic_research_report.md", _latestResearchMarkdown, "text/markdown;charset=utf-8");
      }
    });
    el.exportResearchJsonBtn?.addEventListener("click", async () => {
      await loadResearchReport();
      if (_latestResearchReport) {
        downloadFile("exampoint_research_and_qa_deliverables.json", JSON.stringify(_latestResearchReport, null, 2), "application/json;charset=utf-8");
      }
    });
    el.closeEditQModalBtn?.addEventListener("click", closeQuestionEditModal);
    el.cancelEditQBtn?.addEventListener("click", closeQuestionEditModal);
    el.saveEditQBtn?.addEventListener("click", saveEditedQuestion);
    el.recalcEditQBtn?.addEventListener("click", recalculateEditedQuestionKey);
    el.regenEditQBtn?.addEventListener("click", () => {
      if (_editingQNum) regenerateSingleQuestion(_editingQNum);
    });

    el.closePyqEditModalBtn?.addEventListener("click", closePyqEditModal);
    el.pyqEditCancelBtn?.addEventListener("click", closePyqEditModal);
    el.pyqEditSaveVerifyBtn?.addEventListener("click", () => savePyqEdit(true));
    el.pyqEditSaveFlagBtn?.addEventListener("click", () => savePyqEdit(false));
    el.pyqEditModal?.addEventListener("click", (e) => {
      if (e.target === el.pyqEditModal) closePyqEditModal();
    });
    el.pyqPostCheckEditFirstBtn?.addEventListener("click", () => {
      const first = _lastPostCheckContext?.remainingFlagged?.[0];
      if (first?.id) openPyqEditModal(Number(first.id));
    });

    el.clearHistoryBtn.addEventListener("click", () => {
      state.history = [];
      localStorage.removeItem(STORAGE_KEY_HISTORY);
      renderHistory();
    });

    el.apiStatusBtn.addEventListener("click", openApiModal);
    el.closeModalBtn.addEventListener("click", closeApiModal);
    el.apiModal.addEventListener("click", (e) => {
      if (e.target === el.apiModal) closeApiModal();
    });

    el.saveKeyBtn.addEventListener("click", () => {
      const val = el.apiKeyInput.value.trim();
      if (val) {
        localStorage.setItem(STORAGE_KEY_API, val);
      } else {
        localStorage.removeItem(STORAGE_KEY_API);
      }
      updateApiStatusUI();
      closeApiModal();
      showBanner(
        hasLiveKey()
          ? "Nematron API key saved! Click 'Fetch & Analyze 15-Yr Papers' to run live analysis."
          : "API key cleared; running in Preview Mode.",
        "success"
      );
    });

    el.removeKeyBtn.addEventListener("click", () => {
      localStorage.removeItem(STORAGE_KEY_API);
      el.apiKeyInput.value = "";
      updateApiStatusUI();
      closeApiModal();
    });

    el.themeToggleBtn.addEventListener("click", toggleTheme);

    const lightbox = document.getElementById("diagramLightbox");
    const lightboxImg = document.getElementById("diagramLightboxImg");
    const lightboxClose = document.getElementById("diagramLightboxClose");
    const closeLightbox = () => lightbox?.classList.add("hidden");
    lightboxClose?.addEventListener("click", closeLightbox);
    lightbox?.addEventListener("click", (e) => {
      if (e.target === lightbox) closeLightbox();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        if (lightbox && !lightbox.classList.contains("hidden")) closeLightbox();
        else if (el.pyqEditModal && !el.pyqEditModal.classList.contains("hidden")) closePyqEditModal();
        else closeSideBySideModal();
      }
    });
    document.addEventListener("click", (e) => {
      const targetImg = e.target?.closest?.(".q-diagram-img, .pyq-page-preview-img, .sbs-page-img");
      if (targetImg && lightbox && lightboxImg) {
        lightboxImg.src = targetImg.src;
        if (el.diagramLightboxCaption) {
          el.diagramLightboxCaption.textContent = targetImg.alt || "Enlarged Diagram Preview";
        }
        lightbox.classList.remove("hidden");
      }
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
