/**
 * Pure-browser Nematron REST API + Board DOCX exporter for static hosting (GitHub Pages).
 * Automatically used when the optional Python backend (/api/*) is not running.
 */
(() => {
  "use strict";

  const DEFAULT_MODEL = "smart-hybrid";
  const CORE_FLASH_MODEL = "nemotron-3-flash-preview";
  const AUDIT_REASONING_MODEL = "nemotron-3-flash-preview";
  const FAST_LITE_MODEL = "nemotron-3.1-flash-lite";
  const FALLBACK_MODEL = "nemotron-flash-lite-latest"

  function resolveStageModelBrowser(selectedModel, stage = "draft") {
    const cleaned = validateModelName(selectedModel || DEFAULT_MODEL);
    if (cleaned === "nemotron-3.5-flash" || cleaned === "nemotron-2.5-flash") return CORE_FLASH_MODEL;
    if (cleaned === "nemotron-3.5-flash-lite" || cleaned === "nemotron-2.5-flash-lite") return FAST_LITE_MODEL;
    if (cleaned !== "smart-hybrid") return cleaned;
    const st = String(stage || "draft").toLowerCase();
    if (["ocr-vision", "ocr-complex"].includes(st)) return CORE_FLASH_MODEL;
    if (["ocr", "extract", "syllabus"].includes(st)) return FAST_LITE_MODEL;
    if (["audit", "critic", "repair", "rank-booster", "jee-advanced"].includes(st)) return AUDIT_REASONING_MODEL;
    return CORE_FLASH_MODEL;
  }

  const PAPER_SET_BLUEPRINTS = [
    {
      setLabel: "Paper 1 (Set A)",
      focusTitle: "HIGH MOCK",
      directive: "Simulate a realistic full-length official examination: strictly follow board/exam blueprint marks, section counts, balanced 20% Easy / 60% Medium / 20% Hard spread, full unit coverage, internal OR choices, and zero trivial duplication.",
    },
    {
      setLabel: "Paper 2 (Set B)",
      focusTitle: "MOST REPEATED QUESTIONS",
      directive: "Prioritize verified historical recurring questions, modified wording variants, recurring archetypes, and repeatedly tested concepts. Cite only verified historical years/sets if backed by uploaded archives; otherwise label honestly as Newly AI-generated question.",
    },
    {
      setLabel: "Paper 3 (Set C)",
      focusTitle: "COMPETENCY-BASED",
      directive: "Prioritize conceptual understanding, real-world application scenarios, analytical reasoning, graph/data interpretation, Assertion-Reason logic rigor, and competency-oriented case studies within official exam limits.",
    },
    {
      setLabel: "Paper 4 (Set D)",
      focusTitle: "NUMERICAL AND MULTI-STEP",
      directive: "Emphasize multi-step quantitative problem solving, algebraic/calculus calculations, physical formula combinations, SI unit conversions, vector/sign precision, and clean backward-designed exact numerical results.",
    },
    {
      setLabel: "Paper 5 (Set E)",
      focusTitle: "RANK BOOSTER CHALLENGE",
      directive: "Elevate cognitive demand to higher-order multi-concept synthesis, non-trivial boundary cases, challenging derivations, and subtle conceptual MCQ distractors strictly appropriate to the selected exam—always 100% solvable and unambiguous.",
    },
  ];

  function validateModelName(model) {
    const cleaned = String(model || DEFAULT_MODEL).trim();
    if (!/^[a-zA-Z0-9._/-]+$/.test(cleaned)) {
      throw new Error("Invalid Nematron model identifier.");
    }
    return cleaned;
  }

  const GOOGLE_MODEL_ALIASES = {
    "nemotron-3-flash-preview": "gemini-3-flash-preview",
    "nemotron-3.1-flash-lite": "gemini-3.1-flash-lite",
    "nemotron-flash-lite-latest": "gemini-flash-lite-latest",
    "nemotron-flash-latest": "gemini-flash-latest",
    "nemotron-3.1-pro-preview": "gemini-3.1-pro-preview",
  };

  function resolveApiProvider(apiKey) {
    const key = String(apiKey || "").trim();
    if (key.startsWith("AIza")) return "google";
    return "nvidia";
  }

  function nvidiaUserContent(prompt, extraParts) {
    const parts = Array.isArray(extraParts) ? extraParts : [];
    if (!parts.length) return prompt;
    const content = [{ type: "text", text: prompt }];
    for (const part of parts) {
      if (!part || typeof part !== "object") continue;
      const inline = part.inlineData || part.inline_data || null;
      if (inline) {
        const mime = inline.mimeType || inline.mime_type || "image/png";
        const data = inline.data || "";
        if (data) content.push({ type: "image_url", image_url: { url: `data:${mime};base64,${data}` } });
        continue;
      }
      if (part.text) content.push({ type: "text", text: String(part.text) });
    }
    return content;
  }

  function nvidiaResponseToGemini(raw) {
    if (!raw || typeof raw !== "object") return { candidates: [] };
    if (Array.isArray(raw.candidates) && raw.candidates.length) return raw;
    const choices = Array.isArray(raw.choices) ? raw.choices : [];
    if (!choices.length) {
      const err = raw.error;
      const msg = (err && typeof err === "object" ? err.message : String(err || "")) || "Empty NVIDIA response";
      return { candidates: [], error: { message: msg }, promptFeedback: { blockReason: msg } };
    }
    const first = choices[0] || {};
    const msg = first.message || {};
    let text = "";
    if (Array.isArray(msg.content)) {
      text = msg.content.map((p) => (p && typeof p === "object" ? String(p.text || "") : "")).filter(Boolean).join("\n").trim();
    } else {
      text = String(msg.content || "").trim();
    }
    if (!text && msg.reasoning_content) text = String(msg.reasoning_content || "").trim();
    const finishRaw = String(first.finish_reason || "stop").toLowerCase();
    const finishMap = { stop: "STOP", length: "MAX_TOKENS", content_filter: "SAFETY", tool_calls: "STOP", function_call: "STOP" };
    return {
      candidates: [
        {
          index: 0,
          content: { role: "model", parts: text ? [{ text }] : [] },
          finishReason: finishMap[finishRaw] || finishRaw.toUpperCase(),
        },
      ],
      usageMetadata: raw.usage || {},
      _provider: "nvidia",
    };
  }

  const SUPERSCRIPTS = {
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "-": "⁻", "−": "⁻", "n": "ⁿ",
  };
  const SUBSCRIPTS = {
    "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄",
    "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
    "+": "₊", "-": "₋", "−": "₋",
  };

  function toSuperscript(str) {
    return String(str).replace(/[0-9+\-−n]/g, (c) => SUPERSCRIPTS[c] || c);
  }
  function toSubscript(str) {
    return String(str).replace(/[0-9+\-−]/g, (c) => SUBSCRIPTS[c] || c);
  }

  function repairJsonLatexEscapes(rawText) {
    let out = String(rawText || "");
    out = out.replace(
      /(?<!\\)\\(times|theta|tau|tan|to|triangle|triangleleft|textbf|textit|text|textstyle|therefore|top|tilde|tfrac|frac|forall|flat|fbox|beta|binom|bar|big|Big|bullet|boxed|because|begin|bot|boldsymbol|bmatrix|bowtie|bigotimes|bigoplus|pmatrix|vmatrix|substack|rho|right|rightarrow|Rightarrow|rangle|rceil|rfloor|rm|neq|ne|nu|nabla|notin|ni|natural|newline|nmid|nleq|ngeq)\b/g,
      "\\\\$1"
    );
    out = out.replace(/(?<!\\)\\(?!(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))/g, "\\\\");
    return out;
  }

  function normalizeMathText(text) {
    if (text === null || text === undefined) return "";
    let s = String(text);

    // Recover control characters produced by unescaped JSON \t, \f, \b, \r, \n in LaTeX
    const tabMap = {
      imes: "×", heta: "θ", au: "τ", an: "tan", o: "→",
      riangle: "△", riangleleft: "◁", herefore: "∴", ext: "", extbf: "", extit: "", extstyle: "", frac: "\\frac",
    };
    s = s.replace(
      /\x09(imes|heta|au|an\b|o\b|riangleleft|riangle|herefore|extstyle|extbf|extit|ext|frac)/g,
      (_, k) => tabMap[k] || k
    );
    s = s.replace(/\x0c(rac)\b/g, "\\frac");
    s = s.replace(/\x0c(orall)\b/g, "∀");
    s = s.replace(/\x08(eta)\b/g, "β");
    s = s.replace(/\x08(ecause)\b/g, "∵");
    s = s.replace(/\x08(inom)\b/g, "\\binom");
    s = s.replace(/\x08(matrix|oldsymbol)\b/g, "\\b$1");
    s = s.replace(/\x0d(ho|ightarrow|ight|angle|ceil|floor)/g, (_, k) => ({ ho: "ρ", ightarrow: "→", ight: "", angle: "⟩", ceil: "⌉", floor: "⌋" }[k]));
    s = s.replace(/\x0a(otin|eq|abla|u|leq|geq)\b/g, (_, k) => ({ otin: "∉", eq: "≠", abla: "∇", u: "ν", leq: "≰", geq: "≱" }[k]));

    // Clean PDF ligatures
    s = s.replace(/\ufb01/g, "fi").replace(/\ufb02/g, "fl");

    // Strip $...$ or $$...$$ delimiters
    s = s.replace(/\$\$([^$]+)\$\$/g, "$1");
    s = s.replace(/\$([^$\n]+)\$/g, "$1");
    s = s.replace(/\\binom\s*\{([^{}]+)\}\s*\{([^{}]+)\}/g, "C($1, $2)");
    const bbMap = { R: "ℝ", N: "ℕ", Z: "ℤ", Q: "ℚ", C: "ℂ" };
    s = s.replace(/\\mathbb\s*\{([RNZQC])\}/g, (_, k) => bbMap[k] || k);

    // Convert braceless and nested \frac, \dfrac, \tfrac, \cfrac
    s = s.replace(/\\(?:d|t|c)?frac\s+([A-Za-z0-9\-−])\s+([A-Za-z0-9])(?![A-Za-z0-9])/g, "$1/$2");
    s = s.replace(/\\(?:d|t|c)?frac\s*(-?[0-9])\s*([0-9])(?![0-9])/g, "$1/$2");
    s = s.replace(/\\(?:d|t|c)?frac\s*\{([^{}]+)\}\s*([A-Za-z0-9])(?![A-Za-z0-9])/g, "($1)/$2");
    s = s.replace(/\\(?:d|t|c)?frac\s*([A-Za-z0-9])\s*\{([^{}]+)\}/g, "$1/($2)");
    for (let i = 0; i < 5; i += 1) {
      const nextS = s.replace(/\\(?:d|t|c)?frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}/g, (_, a, b) => {
        const ac = a.trim();
        const bc = b.trim();
        const simple = /^[\-−]?[A-Za-z0-9.π]+$/.test(ac) && /^[A-Za-z0-9.π]+$/.test(bc);
        return simple ? `${ac}/${bc}` : `(${ac})/(${bc})`;
      });
      if (nextS === s) break;
      s = nextS;
    }

    // Convert \sqrt[n]{x}, \sqrt{x}, and braceless \sqrt2
    s = s.replace(/\\sqrt\s*\[([^\]]+)\]\s*\{([^{}]+)\}/g, "($2)^(1/$1)");
    s = s.replace(/\\sqrt\s*\{([^{}]+)\}/g, (_, x) =>
      /^[A-Za-z0-9]+$/.test(x.trim()) ? `√${x}` : `√(${x})`
    );
    s = s.replace(/\\sqrt\s*([A-Za-z0-9]+)/g, "√$1");
    s = s.replace(/\\(?:text|mathrm|mathbf|mathit|textbf|textit|boldsymbol|operatorname|mathcal|boxed)\s*\{([^{}]+)\}/g, "$1");
    s = s.replace(/\\(?:vec|overrightarrow)\s*\{([^{}]+)\}/g, "$1⃗");
    s = s.replace(/\\(?:hat|widehat)\s*\{([^{}]+)\}/g, "$1̂");
    s = s.replace(/\\(?:bar|overline|widetilde)\s*\{([^{}]+)\}/g, "$1̄");

    const replacements = [
      [/\\times\b/g, "×"],
      [/\\div\b/g, "÷"],
      [/\\cdot\b/g, "·"],
      [/\\pm\b/g, "±"],
      [/\\mp\b/g, "∓"],
      [/\\(?:leq?|leqslant)\b/g, "≤"],
      [/\\(?:geq?|geqslant)\b/g, "≥"],
      [/\\(?:neq?|not\s*=)\b/g, "≠"],
      [/\\(?:approx|simeq)\b/g, "≈"],
      [/\\equiv\b/g, "≡"],
      [/\\doteq\b/g, "≐"],
      [/\\propto\b/g, "∝"],
      [/\\infty\b/g, "∞"],
      [/\\rightarrow\b|\\to\b/g, "→"],
      [/\\leftarrow\b/g, "←"],
      [/\\leftrightarrow\b/g, "↔"],
      [/\\Rightarrow\b|\\implies\b/g, "⇒"],
      [/\\Leftrightarrow\b|\\iff\b/g, "⇔"],
      [/\\degree\b|\^\s*\{\s*\\circ\s*\}|\^\s*\\circ\b|\\circ\b/g, "°"],
      [/\\therefore\b/g, "∴"],
      [/\\because\b/g, "∵"],
      [/\\forall\b/g, "∀"],
      [/\\exists\b/g, "∃"],
      [/\\(?:notin|not\s*\\in)\b/g, "∉"],
      [/\\in\b/g, "∈"],
      [/\\subseteq\b/g, "⊆"],
      [/\\subset\b/g, "⊂"],
      [/\\cup\b/g, "∪"],
      [/\\cap\b/g, "∩"],
      [/\\emptyset\b|\\varnothing\b/g, "∅"],
      [/\\triangle\b/g, "△"],
      [/\\angle(?![A-Za-z])/g, "∠"],
      [/\\perp(?![A-Za-z])/g, "⊥"],
      [/\\parallel(?![A-Za-z])/g, "∥"],
      [/\\cong(?![A-Za-z])/g, "≅"],
      [/\\sim(?![A-Za-z])/g, "∼"],
      [/\\pi(?![A-Za-z])/g, "π"],
      [/\\theta(?![A-Za-z])/g, "θ"],
      [/\\alpha(?![A-Za-z])/g, "α"],
      [/\\beta(?![A-Za-z])/g, "β"],
      [/\\gamma(?![A-Za-z])/g, "γ"],
      [/\\delta(?![A-Za-z])/g, "δ"],
      [/\\Delta(?![A-Za-z])/g, "Δ"],
      [/\\lambda(?![A-Za-z])/g, "λ"],
      [/\\mu(?![A-Za-z])/g, "μ"],
      [/\\nu(?![A-Za-z])/g, "ν"],
      [/\\rho(?![A-Za-z])/g, "ρ"],
      [/\\sigma(?![A-Za-z])/g, "σ"],
      [/\\(?:varphi|phi)(?![A-Za-z])/g, "φ"],
      [/\\omega(?![A-Za-z])/g, "ω"],
      [/\\Omega(?![A-Za-z])/g, "Ω"],
      [/\\(?:varepsilon|epsilon)(?![A-Za-z])/g, "ε"],
      [/\\tau(?![A-Za-z])/g, "τ"],
      [/\\nabla(?![A-Za-z])/g, "∇"],
      [/\\hbar(?![A-Za-z])/g, "ℏ"],
      [/\\AA(?![A-Za-z])/g, "Å"],
      [/\\ell(?![A-Za-z])/g, "ℓ"],
      [/\\oint(?![A-Za-z])/g, "∮"],
      [/\\iint(?![A-Za-z])/g, "∬"],
      [/\\int(?![A-Za-z])/g, "∫"],
      [/\\sum(?![A-Za-z])/g, "∑"],
      [/\\prod(?![A-Za-z])/g, "∏"],
      [/\\partial(?![A-Za-z])/g, "∂"],
      [/\\langle(?![A-Za-z])/g, "⟨"],
      [/\\rangle(?![A-Za-z])/g, "⟩"],
      [/\\lfloor(?![A-Za-z])/g, "⌊"],
      [/\\rfloor(?![A-Za-z])/g, "⌋"],
      [/\\lceil(?![A-Za-z])/g, "⌈"],
      [/\\rceil(?![A-Za-z])/g, "⌉"],
      [/\\(?:lVert|rVert)(?![A-Za-z])/g, "‖"],
      [/\\(?:lvert|rvert)(?![A-Za-z])/g, "|"],
      [/\\(?:cdots|ldots|dots)(?![A-Za-z])/g, "…"],
      [/\\(sin|cos|tan|cot|sec|csc|log|ln|lim|max|min)(?![A-Za-z])/g, "$1"],
      [/\\(?:left|right)(?:\.|(?![A-Za-z]))/g, ""],
      [/\\(?:qquad|quad)(?![A-Za-z])/g, "  "],
      [/\\[,;:!]/g, " "],
      [/\\%/g, "%"],
      [/\\&/g, "&"],
    ];
    for (const [pat, rep] of replacements) {
      s = s.replace(pat, rep);
    }

    s = s.replace(/\^\{([0-9+\-−n]+)\}/g, (_, exp) => toSuperscript(exp));
    s = s.replace(/\^\{([^{}]+)\}/g, "^($1)");
    s = s.replace(/\^([+\-−]?[0-9]+)\b/g, (_, exp) => toSuperscript(exp));
    s = s.replace(/_\{([0-9+\-−]+)\}/g, (_, sub) => toSubscript(sub));
    s = s.replace(/_\{([A-Za-z0-9,+−-]+)\}/g, "_$1");
    s = s.replace(/_([0-9])(?![0-9A-Za-z])/g, (_, sub) => toSubscript(sub));
    s = s.replace(/([∫∑])([₀-₉])([A-Za-zπ0-9]+)\/([0-9]+)/g, "$1$2^($3/$4)");
    s = s.replace(/\\(?:displaystyle|textstyle|limits|nolimits)\b/g, "");
    s = s.replace(/\\([A-Za-z]+)/g, "$1");
    s = s.replace(/[ \t]{2,}/g, " ");
    return s.trim();
  }

  function normalizePaperMath(paper) {
    if (!paper || typeof paper !== "object") return paper;
    for (const k of ["paperTitle", "difficulty", "paperMode"]) {
      if (typeof paper[k] === "string") paper[k] = normalizeMathText(paper[k]);
    }
    if (Array.isArray(paper.generalInstructions)) {
      paper.generalInstructions = paper.generalInstructions.map((x) => normalizeMathText(x));
    }
    for (const sec of paper.sections || []) {
      if (!sec) continue;
      if (typeof sec.sectionName === "string") sec.sectionName = normalizeMathText(sec.sectionName);
      if (typeof sec.description === "string") sec.description = normalizeMathText(sec.description);
      for (const q of sec.questions || []) {
        if (!q) continue;
        for (const f of ["questionText", "correctAnswer", "stepByStepSolution", "pyqReference", "chapter"]) {
          if (typeof q[f] === "string") q[f] = normalizeMathText(q[f]);
        }
        if (Array.isArray(q.options)) {
          q.options = q.options.map((o) => normalizeMathText(o));
        }
        if (q.orQuestion && typeof q.orQuestion === "object") {
          for (const f of ["questionText", "correctAnswer", "stepByStepSolution"]) {
            if (typeof q.orQuestion[f] === "string") q.orQuestion[f] = normalizeMathText(q.orQuestion[f]);
          }
        }
      }
    }
    return paper;
  }

  function enforceMcqConsistency(paper) {
    normalizePaperMath(paper);
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        const opts = q?.options || [];
        if (!opts.length) continue;
        const ans = String(q.correctAnswer || "").trim();
        const m1 = ans.match(/^(?:option\s*)?\(?([A-Da-d])\)?\.?$/i);
        if (m1) {
          const idx = m1[1].toUpperCase().charCodeAt(0) - 65;
          if (idx >= 0 && idx < opts.length) {
            q.correctAnswer = opts[idx];
            continue;
          }
        }
        const m2 = ans.match(/^\(?([A-Da-d])[).:]\s*(.+)$/i);
        if (m2) {
          const idx = m2[1].toUpperCase().charCodeAt(0) - 65;
          if (idx >= 0 && idx < opts.length) q.correctAnswer = opts[idx];
        }
      }
    }
    return paper;
  }

  function extractJsonFromText(text) {
    const cleaned = String(text || "").trim();
    if (!cleaned) throw new Error("Nematron returned an empty response.");

    const tryParse = (cand) => {
      const repaired = repairJsonLatexEscapes(cand);
      try {
        return JSON.parse(repaired);
      } catch (_) {
        return JSON.parse(cand);
      }
    };

    try {
      return tryParse(cleaned);
    } catch (_) {}

    const fenced = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/i);
    if (fenced) {
      try {
        return tryParse(fenced[1].trim());
      } catch (_) {}
    }

    const first = cleaned.indexOf("{");
    const last = cleaned.lastIndexOf("}");
    if (first !== -1 && last > first) {
      return tryParse(cleaned.slice(first, last + 1));
    }
    throw new Error("Model response did not contain a valid JSON object.");
  }

  function extractGroundingSources(responseJson) {
    const candidates = responseJson?.candidates || [];
    if (!candidates.length) return { searchQueries: [], webSources: [] };
    const metadata = candidates[0].groundingMetadata || {};
    const queries = metadata.webSearchQueries || [];
    const chunks = metadata.groundingChunks || [];
    const seen = new Set();
    const sources = [];
    for (const chunk of chunks) {
      const web = chunk?.web || {};
      const url = String(web.uri || "").trim();
      const title = String(web.title || "").trim() || url;
      if (url && !seen.has(url)) {
        seen.add(url);
        sources.push({ title, url });
      }
    }
    return { searchQueries: queries, webSources: sources };
  }

  async function postGenerateContent({ apiKey, model, prompt, systemInstruction, temperature, useSearch, timeoutMs, extraParts = null }) {
    const safeModel = validateModelName(model);
    const provider = resolveApiProvider(apiKey);
    let endpoint;
    let headers;
    let body;
    if (provider === "nvidia") {
      endpoint = "https://integrate.api.nvidia.com/v1/chat/completions";
      const messages = [];
      if (systemInstruction) messages.push({ role: "system", content: systemInstruction });
      messages.push({ role: "user", content: nvidiaUserContent(prompt, extraParts) });
      body = {
        model: safeModel,
        messages,
        temperature,
        max_tokens: 32768,
        stream: false,
      };
      headers = {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${String(apiKey || "").trim()}`,
      };
    } else {
      const googleModel = GOOGLE_MODEL_ALIASES[safeModel] || safeModel;
      endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(googleModel)}:generateContent`;
      const generationConfig = {
        temperature,
        maxOutputTokens: 32768,
      };
      if (!useSearch) {
        generationConfig.responseMimeType = "application/json";
      }
      const userParts = [{ text: prompt }];
      if (Array.isArray(extraParts) && extraParts.length) {
        userParts.push(...extraParts);
      }
      body = {
        system_instruction: { parts: [{ text: systemInstruction }] },
        contents: [{ role: "user", parts: userParts }],
        generationConfig,
      };
      if (useSearch) {
        body.tools = [{ google_search: {} }];
      }
      headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": apiKey,
      };
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers,
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      const json = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const errObj = json?.error;
        const msg = (errObj && typeof errObj === "object" ? errObj.message : String(errObj || "")) || json?.detail || json?.message || `HTTP ${resp.status}`;
        throw new Error(`Nematron API HTTP ${resp.status}: ${msg}`);
      }
      return provider === "nvidia" ? nvidiaResponseToGemini(json) : json;
    } catch (err) {
      if (err.name === "AbortError") {
        throw new Error(`Request timed out contacting Nematron API (${safeModel}).`);
      }
      throw err;
    } finally {
      clearTimeout(timer);
    }
  }

  async function callNematronWithSearch({ apiKey, model, prompt, systemInstruction, temperature = 0.25, timeoutMs = 120000, useSearch = true, extraParts = null, stage = "draft" }) {
    const safeModel = resolveStageModelBrowser(model, stage);
    let responseJson = null;
    let lastError = null;
    let effectiveModel = safeModel;
    let fallbackNote = "";
    const cooldowns = callNematronWithSearch._cooldowns || (callNematronWithSearch._cooldowns = new Map());
    const searchCoolUntil = callNematronWithSearch._searchCoolUntil || 0;
    const searchCooled = Date.now() < searchCoolUntil;
    const activeAttempts = [];
    if (useSearch && !searchCooled) activeAttempts.push([safeModel, true, Math.min(timeoutMs, 38000)]);
    for (const cand of [safeModel, CORE_FLASH_MODEL, FAST_LITE_MODEL, FALLBACK_MODEL, "nemotron-flash-latest"]) {
      if (cand && !activeAttempts.some(([m, s]) => m === cand && !s)) {
        activeAttempts.push([cand, false, timeoutMs]);
      }
    }

    for (let i = 0; i < activeAttempts.length; i += 1) {
      const [candModel, candSearch, candTimeout] = activeAttempts[i];
      const cooledUntil = cooldowns.get(candModel) || 0;
      const hasAlt = activeAttempts.slice(i + 1).some(([m]) => m !== candModel && Date.now() >= (cooldowns.get(m) || 0));
      if (Date.now() < cooledUntil && hasAlt) continue;

      for (let rateTry = 0; rateTry < 2; rateTry += 1) {
        try {
          responseJson = await postGenerateContent({
            apiKey,
            model: candModel,
            prompt,
            systemInstruction,
            temperature,
            useSearch: candSearch,
            timeoutMs: candTimeout,
            extraParts,
          });
          effectiveModel = candModel;
          if (!candSearch && useSearch && (lastError || searchCooled)) {
            fallbackNote = `Google Search Grounding unavailable on this API key/tier (${lastError || "search quota cooldown active"}); generated directly using ${effectiveModel}.`;
          }
          break;
        } catch (err) {
          lastError = err.message || String(err);
          if (lastError.includes("API_KEY_INVALID") || lastError.includes("API key not valid") || lastError.includes("HTTP 401")) {
            throw err;
          }
          const isRate = lastError.includes("HTTP 429") || lastError.includes("RESOURCE_EXHAUSTED");
          const isNotFound = lastError.includes("HTTP 404") || /is not found|no longer available/i.test(lastError);
          const isTransient = isRate || lastError.includes("HTTP 503") || /UNAVAILABLE|high demand|timed out/i.test(lastError);
          const isDaily = isRate && /free_tier_requests|perday|per_day|requests per day|limit:\s*0/i.test(lastError);
          if (candSearch && (isRate || /search|google_search/i.test(lastError))) {
            callNematronWithSearch._searchCoolUntil = Date.now() + 600000;
          }
          if (isRate || isNotFound) {
            cooldowns.set(candModel, Date.now() + (isDaily || isNotFound ? 600000 : 60000));
            if (isDaily || isNotFound || hasAlt) break;
          }
          if (isTransient && !candSearch && rateTry === 0 && !hasAlt) {
            const m = lastError.match(/retry in (\d+(?:\.\d+)?)s/i);
            const waitMs = isRate ? Math.min((m ? Number(m[1]) + 1.0 : 8) * 1000, 12000) : 3000;
            await new Promise((r) => setTimeout(r, waitMs));
            continue;
          }
          break;
        }
      }
      if (responseJson) break;
      if (i === activeAttempts.length - 1) throw new Error(lastError || "Nematron API failed.");
    }

    const candidates = responseJson?.candidates || [];
    if (!candidates.length) {
      const reason = responseJson?.promptFeedback?.blockReason;
      throw new Error(`Nematron returned no candidates${reason ? ` (blocked: ${reason})` : ""}.`);
    }
    const finishReason = String(candidates[0]?.finishReason || "STOP").toUpperCase();
    const isTruncated = finishReason === "MAX_TOKENS" || finishReason === "LENGTH";
    const parts = candidates[0]?.content?.parts || [];
    const answerParts = parts.filter((p) => p && !p.thought);
    const fullText = (answerParts.length ? answerParts : parts).map((p) => p.text || "").join("\n").trim();
    let parsed;
    try {
      parsed = extractJsonFromText(fullText);
    } catch (err) {
      if (isTruncated) {
        throw new Error(`Truncated Nematron response (finishReason=${finishReason}): ${err.message}`);
      }
      throw err;
    }
    const grounding = extractGroundingSources(responseJson);
    grounding.effectiveModel = effectiveModel;
    grounding.finishReason = finishReason;
    grounding.truncated = isTruncated;
    if (fallbackNote) grounding.fallbackNote = fallbackNote;
    return { parsed, grounding };
  }

  function resolveBoardBlueprint(exam, subject, syllabusCtx) {
    const ex = String(exam || "").toLowerCase();
    const sub = String(subject || "").toLowerCase();

    if (ex.includes("12th cbse")) {
      if (sub.includes("math")) {
        return {
          totalQuestions: 38,
          maxMarks: 80,
          durationMinutes: 180,
          officialMcqs: 20,
          strictExactCount: true,
          sectionsGuide:
            "Exact CBSE Class 12 Mathematics 80-Mark 5-Section Pattern (38 questions total — STRICT): Section A = Q1–Q18 MCQs + Q19–Q20 MUST BE Assertion-Reason (1M each, stating Assertion (A) and Reason (R) + standard 4 A-R options); Section B = Q21–Q25 VSA (2M each, at least 2 with `orQuestion`); Section C = Q26–Q31 SA (3M each, at least 3 with `orQuestion`); Section D = Q32–Q35 LA (5M each, at least 2 with `orQuestion`); Section E = Q36–Q38 Case Study (4M each, at least 2 with `orQuestion`).",
        };
      }
      if (["account", "econom", "business", "english"].some((k) => sub.includes(k))) {
        return {
          totalQuestions: 34,
          maxMarks: 80,
          durationMinutes: 180,
          officialMcqs: 20,
          strictExactCount: true,
          sectionsGuide:
            "Exact CBSE 80-Mark 5-Section Commerce/English Pattern (34 questions across 80 marks). Include OR choices (`orQuestion`) in 3/4/6-mark questions.",
        };
      }
      return {
        totalQuestions: 33,
        maxMarks: 70,
        durationMinutes: 180,
        officialMcqs: 16,
        strictExactCount: true,
        sectionsGuide:
          "Exact CBSE 70-Mark 5-Section Pattern (33 questions total): Section A = Q1–Q12 MCQs + Q13–Q16 MUST BE Assertion-Reason (1M each); Section B = 5×2M VSA (at least 1 OR); Section C = 7×3M SA (at least 1 OR); Section D = 2×4M Case-Study (at least 1 OR); Section E = 3×5M Long Answer (ALL 3 with internal OR choice via `orQuestion`).",
      };
    }

    if (ex.includes("jkbose")) {
      if (ex.includes("10")) {
        return {
          totalQuestions: 28,
          maxMarks: 80,
          durationMinutes: 180,
          officialMcqs: 10,
          strictExactCount: false,
          sectionsGuide:
            "Official JKBOSE Class 10 80-Mark 4-Section Pattern (Section A Objective/MCQ 1M, B VSA 2M, C SA 3M/4M, D Long Answer 5M with OR choices).",
        };
      }
      if (["physics", "chem", "bio"].some((k) => sub.includes(k))) {
        return {
          totalQuestions: 31,
          maxMarks: 70,
          durationMinutes: 180,
          officialMcqs: 10,
          strictExactCount: true,
          sectionsGuide:
            "Exact JKBOSE Class 11/12 70-Mark 4-Section Pattern (31 questions total): Section A = 10×1M Objective/MCQ; Section B = 9×2M VSA; Section C = 9×3M SA; Section D = 3×5M Long Answer (ALL 3 with internal OR choice via `orQuestion`).",
        };
      }
      return {
        totalQuestions: 28,
        maxMarks: 80,
        durationMinutes: 180,
        officialMcqs: 10,
        strictExactCount: false,
        sectionsGuide:
          "Official JKBOSE Class 11/12 80-Mark 4-Section Pattern (Section A Objective/MCQ 1M, Section B VSA 2M, Section C SA 3M/4M, Section D Long Answer 5M/6M with OR choices via `orQuestion`).",
      };
    }

    if (ex.includes("ncert")) {
      return {
        totalQuestions: 20,
        maxMarks: 50,
        durationMinutes: 90,
        officialMcqs: 6,
        strictExactCount: false,
        sectionsGuide:
          "NCERT Textbook & Exemplar Mastery Format (Classes 6–12): Section A = Concept MCQs/A-R (1M), Section B = Exercise Drills (2M–3M), Section C = Exemplar Analytical Problems (4M–5M with OR choices).",
      };
    }

    if (ex.includes("jee advanced")) {
      const isAll = sub.includes("all") || sub.includes("pcm");
      const total = isAll ? 54 : 18;
      return {
        totalQuestions: total,
        maxMarks: isAll ? 180 : 60,
        durationMinutes: isAll ? 180 : 60,
        officialMcqs: isAll ? 36 : 12,
        strictExactCount: false,
        sectionsGuide: `Official IIT JEE Advanced Pattern (${total} questions, ZERO OR choices): Single-Correct (+3/-1), Multi-Correct (+4/-2 partial), Numerical (+4/0) & Matching Lists.`,
      };
    }

    if (ex.includes("10th cbse")) {
      const total = sub.includes("science") ? 39 : sub.includes("math") ? 38 : 37;
      return {
        totalQuestions: total,
        maxMarks: 80,
        durationMinutes: 180,
        officialMcqs: 20,
        strictExactCount: true,
        sectionsGuide: `Exact CBSE Class 10 80-Mark 5-Section Pattern (${total} questions total: Section A 20×1M including Assertion-Reason, B 6×2M, C 7×3M, D 3×5M with OR choices, E 3×4M Case-Study).`,
      };
    }

    if (ex.includes("10th jkbose")) {
      return {
        totalQuestions: 28,
        maxMarks: 80,
        durationMinutes: 180,
        officialMcqs: 10,
        strictExactCount: false,
        sectionsGuide:
          "Official JKBOSE Class 10 80-Mark 4-Section Pattern (Section A Objective/MCQ 1M, B VSA 2M, C SA 3M/4M, D Long Answer 5M with OR choices).",
      };
    }

    if (ex.includes("jee main")) {
      const isAll = sub.includes("all") || sub.includes("pcm");
      const total = isAll ? 75 : 25;
      return {
        totalQuestions: total,
        maxMarks: total * 4,
        durationMinutes: isAll ? 180 : 60,
        officialMcqs: isAll ? 60 : 20,
        strictExactCount: true,
        sectionsGuide: `Official NTA JEE Main Pattern (${total} questions: ${isAll ? 60 : 20} MCQs + ${isAll ? 15 : 5} Numerical Value questions, +4/-1 marking).`,
      };
    }

    if (ex.includes("neet")) {
      const isAll = sub.includes("all") || sub.includes("pcb");
      const total = sub.includes("bio") || isAll ? 90 : 45;
      return {
        totalQuestions: total,
        maxMarks: total * 4,
        durationMinutes: total === 90 ? 90 : 45,
        officialMcqs: total,
        strictExactCount: true,
        sectionsGuide: `Official NTA NEET UG NCERT-based MCQ Pattern (${total} compulsory MCQs, +4/-1 marking).`,
      };
    }

    return {
      totalQuestions: 25,
      maxMarks: 100,
      durationMinutes: 180,
      officialMcqs: 10,
      strictExactCount: false,
      sectionsGuide: syllabusCtx?.paperFormatSummary || "Follow the official latest exam blueprint, marks distribution, and internal choice rules.",
    };
  }

  function formatSyllabusConstraints(syllabusCtx, appearingYear) {
    if (!syllabusCtx || typeof syllabusCtx !== "object") {
      return `- Strictly follow the official ${appearingYear} syllabus (including rationalized/updated deletions).`;
    }
    const lines = [`- Appearing Exam Year: ${syllabusCtx.appearingYear || appearingYear}`];
    if (syllabusCtx.effectiveBoardNotice) {
      lines.push(`- Official Syllabus Rule: ${syllabusCtx.effectiveBoardNotice}`);
    }
    const included = [];
    for (const unit of syllabusCtx.includedUnits || []) {
      for (const ch of unit?.chapters || []) {
        if (ch?.chapter) {
          const topics = (ch.includedTopics || []).slice(0, 5).join(", ");
          included.push(`${ch.chapter}${topics ? ` (${topics})` : ""}`);
        }
      }
    }
    if (included.length) {
      lines.push(`- ONLY USE THESE PRESCRIBED CHAPTERS/TOPICS: ${included.join("; ")}`);
    }
    const deleted = (syllabusCtx.deletedOrExcludedTopics || []).filter(Boolean);
    if (deleted.length) {
      lines.push(`- STRICTLY FORBIDDEN (DELETED/EXCLUDED IN ${appearingYear}): ${deleted.join("; ")}`);
    }
    return lines.join("\n");
  }

  async function fetchSyllabusBrowser(payload) {
    const exam = String(payload.exam || "12th CBSE").trim();
    const subject = String(payload.subject || "Physics").trim();
    const appearingYear = String(payload.appearingYear || "2026-27 (Appearing 2027)").trim();
    const cache = fetchSyllabusBrowser._cache || (fetchSyllabusBrowser._cache = new Map());
    const cacheKey = `${exam.toLowerCase()}||${subject.toLowerCase()}||${appearingYear.toLowerCase()}`;
    const cached = cache.get(cacheKey);
    if (cached && Date.now() - cached.ts < 3600000) {
      return {
        syllabus: structuredClone(cached.syllabus),
        grounding: { ...cached.grounding },
        model: cached.model,
      };
    }

    const systemInstruction =
      "You are PYQIFY, an official curriculum & exam syllabus specialist. " +
      "Use Google Search when available to verify the exact official prescribed syllabus, rationalized/deleted topics, and marks blueprint. Respond ONLY with valid JSON.";

    const prompt = `Fetch and structure the exact official syllabus for:
- Exam: ${exam}
- Subject / Stream: ${subject}
- Appearing Academic Year: ${appearingYear}

Return ONLY a single valid JSON object:
{
  "exam": "${exam}",
  "subject": "${subject}",
  "appearingYear": "${appearingYear}",
  "syllabusTitle": "Official ${exam} ${subject} Syllabus (${appearingYear})",
  "effectiveBoardNotice": "1-2 sentence summary of official syllabus status / rationalization for ${appearingYear}",
  "paperFormatSummary": "Official marks, duration, and subjective/objective structure for ${appearingYear}",
  "includedUnits": [
    {
      "unit": "Unit Name",
      "marksWeightage": "e.g. 16 marks or 15%",
      "chapters": [
        { "chapter": "Chapter Name", "includedTopics": ["Topic 1", "Topic 2", "Topic 3"] }
      ]
    }
  ],
  "deletedOrExcludedTopics": ["Explicitly deleted/excluded topic for ${appearingYear}"]
}`;

    const { parsed, grounding } = await callNematronWithSearch({
      apiKey: payload.apiKey,
      model: payload.model || DEFAULT_MODEL,
      prompt,
      systemInstruction,
      temperature: 0.15,
      timeoutMs: 60000,
    });
    const resolvedModel = grounding.effectiveModel || payload.model || DEFAULT_MODEL;
    if (parsed && parsed.includedUnits) {
      cache.set(cacheKey, { ts: Date.now(), syllabus: structuredClone(parsed), grounding: { ...grounding }, model: resolvedModel });
    }
    return { syllabus: parsed, grounding, model: resolvedModel };
  }

  async function analyzePyqsBrowser(payload) {
    const exam = String(payload.exam || "JEE Main").trim();
    const subject = String(payload.subject || "Physics").trim();
    const years = Math.max(3, Math.min(Number(payload.years || 15), 20));
    const endYear = 2026;
    const startYear = endYear - years + 1;
    const appearingYear = String(payload.appearingYear || "2026-27 (Appearing 2027)").trim();
    const customFocus = String(payload.customFocus || "").trim();
    const syllabusBlock = formatSyllabusConstraints(payload.syllabusContext, appearingYear);

    const systemInstruction =
      "You are PYQIFY, an expert exam psychometrician and PYQ analyst. " +
      "Use Google Search when available to fetch authentic previous year question papers, official exam blueprints, syllabus rationalizations, and chapter-wise frequencies across the requested span. Respond ONLY with valid JSON.";

    const prompt = `Perform a deep, authentic ${years}-year previous year question paper (PYQ) analysis using official past papers for:
- Exam: ${exam}
- Subject / Stream: ${subject}
- Authentic PYQ Archive Window: ${startYear} to ${endYear} (Last ${years} Years)
- Student Appearing Exam Year: ${appearingYear}
${syllabusBlock}
${customFocus ? `- Additional User Focus: ${customFocus}` : ""}

Return ONLY a single valid JSON object:
{
  "exam": "${exam}",
  "subject": "${subject}",
  "yearRange": "${startYear}-${endYear}",
  "examSummary": {
    "conductingBody": "string",
    "totalMarks": 100,
    "durationMinutes": 180,
    "markingScheme": "string",
    "paperPatternOverview": "2-3 sentence summary across ${startYear}-${endYear}",
    "keyTakeaway": "1 crisp actionable strategic takeaway"
  },
  "chapterWeightage": [
    {
      "chapter": "Chapter Name",
      "unit": "Unit Name",
      "avgQuestionsPerYear": 2.4,
      "weightagePercent": 12.5,
      "trend": "rising | stable | declining",
      "difficultyMix": { "easy": 30, "medium": 50, "hard": 20 },
      "highYieldSubtopics": ["Subtopic 1", "Subtopic 2", "Subtopic 3"]
    }
  ],
  "yearByYearTrend": [
    { "year": ${startYear}, "difficultyScore": 6.5, "dominantChapters": ["Chapter A", "Chapter B"], "notableShift": "Brief note" }
  ],
  "questionTypeBreakdown": [
    { "type": "Type", "percentage": 40, "marksPerQuestion": "e.g. 1-5 marks" }
  ],
  "mostRepeatedConcepts": [
    { "concept": "Concept", "chapter": "Chapter", "frequencyCount": 8, "totalYearsAnalyzed": ${years}, "lastAskedYear": ${endYear}, "tip": "Exam tip" }
  ],
  "predictedFocusNextExam": [
    { "topic": "Topic name", "priorityTier": "High Priority Topic | Core Recurring Unit", "reason": "Historical trend & syllabus basis (NEVER claim guaranteed % odds)" }
  ]
}

Rules:
- 8 to 12 entries in chapterWeightage; EVERY year from ${startYear} to ${endYear} in yearByYearTrend; 4-6 in questionTypeBreakdown; 6-8 concise English-only entries in mostRepeatedConcepts; 5-6 evidence-based entries in predictedFocusNextExam (NO fake percentages).`;

    const { parsed, grounding } = await callNematronWithSearch({
      apiKey: payload.apiKey,
      model: payload.model || DEFAULT_MODEL,
      prompt,
      systemInstruction,
      temperature: 0.2,
      timeoutMs: 110000,
    });
    return { analysis: parsed, grounding, model: grounding.effectiveModel || payload.model || DEFAULT_MODEL };
  }

  function countPaperQuestions(paper) {
    let total = 0;
    let mcqs = 0;
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        total += 1;
        const opts = q?.options || [];
        const qtype = String(q?.type || "").toLowerCase();
        if ((Array.isArray(opts) && opts.length > 0) || (qtype.includes("mcq") && !qtype.includes("non-mcq"))) {
          mcqs += 1;
        }
      }
    }
    return { total, mcqs, subjective: Math.max(0, total - mcqs) };
  }

  function validateAndAnnotatePaper(paper, expectedQuestions, maxMcqs, appearingYear, allowTolerance, cbseWeightage) {
    const { total, mcqs, subjective } = countPaperQuestions(paper);
    if (allowTolerance) {
      if (Math.abs(total - expectedQuestions) > 3) {
        throw new Error(`Generated paper had ${total} questions instead of ~${expectedQuestions}.`);
      }
    } else if (total !== expectedQuestions) {
      throw new Error(`Generated paper had ${total} questions instead of ${expectedQuestions}.`);
    }
    if (mcqs > maxMcqs) {
      throw new Error(`Generated paper had ${mcqs} MCQs, exceeding maximum allowed ${maxMcqs}.`);
    }
    const totalMarks = (paper?.sections || []).reduce(
      (sum, s) => sum + (s?.questions || []).reduce((qs, q) => qs + Number(q?.marks || 0), 0),
      0
    );
    const unitWeightageSummary = {};
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        const uKey = String(q?.unit || q?.chapter || "General").trim();
        unitWeightageSummary[uKey] = (unitWeightageSummary[uKey] || 0) + Number(q?.marks || 0);
      }
    }

    if (Array.isArray(cbseWeightage) && cbseWeightage.length) {
      const expectedTotal = cbseWeightage.reduce((a, u) => a + Number(u.marks || 0), 0);
      if (totalMarks !== expectedTotal) {
        throw new Error(`Total marks across questions was ${totalMarks} instead of official ${expectedTotal}.`);
      }
      const mismatches = [];
      for (const u of cbseWeightage) {
        const targetUnit = u.unit;
        const prefix = targetUnit.split(":")[0].trim().toLowerCase();
        let actual = unitWeightageSummary[targetUnit];
        if (actual === undefined) {
          actual = Object.entries(unitWeightageSummary)
            .filter(([k]) => k.toLowerCase().includes(targetUnit.toLowerCase()) || targetUnit.toLowerCase().includes(k.toLowerCase()) || k.toLowerCase().startsWith(prefix))
            .reduce((a, [, v]) => a + v, 0);
        }
        if (actual !== Number(u.marks)) {
          mismatches.push(`${targetUnit}: got ${actual}M, required ${u.marks}M`);
        }
      }
      if (mismatches.length) {
        throw new Error(`Official CBSE unit marks mismatch (${mismatches.join("; ")}). Adjust question units/splits to match EXACTLY.`);
      }
    }

    paper.appearingYear = paper.appearingYear || appearingYear;
    paper.unitWeightageSummary = unitWeightageSummary;
    paper.compositionStats = {
      totalQuestions: total,
      mcqCount: mcqs,
      subjectiveCount: subjective,
      totalMarks,
      appearingYear,
    };
    return paper;
  }

  const OFFICIAL_CBSE_WEIGHTAGES = {
    "12th cbse|physics": [
      { unit: "Unit I & II: Electrostatics + Current Electricity", chapters: ["Electric Charges and Fields", "Electrostatic Potential and Capacitance", "Current Electricity"], marks: 16, allocation: "3×1M + 1×2M + 2×3M + 1×5M" },
      { unit: "Unit III & IV: Magnetic Effects + EMI & AC", chapters: ["Moving Charges and Magnetism", "Magnetism and Matter", "Electromagnetic Induction", "Alternating Current"], marks: 17, allocation: "4×1M + 1×2M + 2×3M + 1×5M" },
      { unit: "Unit V & VI: Electromagnetic Waves + Optics", chapters: ["Electromagnetic Waves", "Ray Optics and Optical Instruments", "Wave Optics"], marks: 18, allocation: "4×1M + 1×2M + 1×3M + 1×4M + 1×5M" },
      { unit: "Unit VII & VIII: Dual Nature + Atoms & Nuclei", chapters: ["Dual Nature of Radiation and Matter", "Atoms", "Nuclei"], marks: 12, allocation: "3×1M + 1×2M + 1×3M + 1×4M" },
      { unit: "Unit IX: Electronic Devices", chapters: ["Semiconductor Electronics"], marks: 7, allocation: "2×1M + 1×2M + 1×3M" },
    ],
    "12th cbse|chemistry": [
      { unit: "Solutions", chapters: ["Solutions"], marks: 7, allocation: "2×1M + 1×2M + 1×3M" },
      { unit: "Electrochemistry", chapters: ["Electrochemistry"], marks: 9, allocation: "1×1M + 1×3M + 1×5M" },
      { unit: "Chemical Kinetics", chapters: ["Chemical Kinetics"], marks: 7, allocation: "2×1M + 1×5M" },
      { unit: "d- and f-Block Elements", chapters: ["d- and f-Block Elements"], marks: 7, allocation: "2×1M + 1×2M + 1×3M" },
      { unit: "Coordination Compounds", chapters: ["Coordination Compounds"], marks: 7, allocation: "1×1M + 1×2M + 1×4M" },
      { unit: "Haloalkanes and Haloarenes", chapters: ["Haloalkanes and Haloarenes"], marks: 6, allocation: "1×1M + 1×2M + 1×3M" },
      { unit: "Alcohols, Phenols and Ethers", chapters: ["Alcohols, Phenols and Ethers"], marks: 6, allocation: "3×1M + 1×3M" },
      { unit: "Aldehydes, Ketones and Carboxylic Acids", chapters: ["Aldehydes, Ketones and Carboxylic Acids"], marks: 8, allocation: "1×3M + 1×5M" },
      { unit: "Amines", chapters: ["Amines"], marks: 6, allocation: "1×1M + 1×2M + 1×3M" },
      { unit: "Biomolecules", chapters: ["Biomolecules"], marks: 7, allocation: "3×1M + 1×4M" },
    ],
    "12th cbse|mathematics": [
      { unit: "Unit I: Relations and Functions", chapters: ["Relations and Functions", "Inverse Trigonometric Functions"], marks: 8, allocation: "3×1M + 1×2M + 1×3M" },
      { unit: "Unit II: Algebra", chapters: ["Matrices", "Determinants"], marks: 10, allocation: "3×1M + 1×2M + 1×5M" },
      { unit: "Unit III: Calculus", chapters: ["Continuity & Differentiability", "Applications of Derivatives", "Integrals", "Applications of Integrals", "Differential Equations"], marks: 35, allocation: "8×1M + 2×2M + 3×3M + 2×5M + 1×4M" },
      { unit: "Unit IV: Vectors and 3D Geometry", chapters: ["Vectors", "Three-Dimensional Geometry"], marks: 14, allocation: "3×1M + 1×2M + 1×5M + 1×4M" },
      { unit: "Unit V: Linear Programming", chapters: ["Linear Programming"], marks: 5, allocation: "2×1M + 1×3M" },
      { unit: "Unit VI: Probability", chapters: ["Probability"], marks: 8, allocation: "1×1M + 1×3M + 1×4M" },
    ],
    "12th cbse|biology": [
      { unit: "Unit VI: Reproduction", chapters: ["Sexual Reproduction in Flowering Plants", "Human Reproduction", "Reproductive Health"], marks: 16, allocation: "4×1M + 1×2M + 2×3M + 1×4M" },
      { unit: "Unit VII: Genetics and Evolution", chapters: ["Principles of Inheritance", "Molecular Basis of Inheritance", "Evolution"], marks: 20, allocation: "3×1M + 1×2M + 2×3M + 1×4M + 1×5M" },
      { unit: "Unit VIII: Biology and Human Welfare", chapters: ["Human Health and Diseases", "Microbes in Human Welfare"], marks: 12, allocation: "3×1M + 2×2M + 1×5M" },
      { unit: "Unit IX: Biotechnology", chapters: ["Biotechnology Principles & Processes", "Applications"], marks: 12, allocation: "2×1M + 1×2M + 1×3M + 1×5M" },
      { unit: "Unit X: Ecology and Environment", chapters: ["Organisms and Populations", "Ecosystem", "Biodiversity"], marks: 10, allocation: "4×1M + 2×3M" },
    ],
    "12th cbse|computer science": [
      { unit: "Unit 1: Python Programming", chapters: ["Functions, File Handling, Stack"], marks: 40 },
      { unit: "Unit 2: Computer Networks", chapters: ["Computer Networks"], marks: 10 },
      { unit: "Unit 3: Database Management", chapters: ["SQL & Python-MySQL Connectivity"], marks: 20 },
    ],
    "12th cbse|accountancy": [
      { unit: "Part A Unit 1: Partnership Firms", chapters: ["Partnership Fundamentals, Goodwill, Admission, Retirement, Dissolution"], marks: 36 },
      { unit: "Part A Unit 2: Companies", chapters: ["Share Capital, Debentures"], marks: 24 },
      { unit: "Part B Unit 3: Financial Statements Analysis", chapters: ["Financial Statements & Ratios"], marks: 12 },
      { unit: "Part B Unit 4: Cash Flow Statement", chapters: ["Cash Flow Statement"], marks: 8 },
    ],
    "12th cbse|economics": [
      { unit: "Macro: National Income", chapters: ["National Income"], marks: 10 },
      { unit: "Macro: Money and Banking", chapters: ["Money and Banking"], marks: 6 },
      { unit: "Macro: Income & Employment", chapters: ["Aggregate Demand & Multiplier"], marks: 12 },
      { unit: "Macro: Government Budget", chapters: ["Government Budget"], marks: 6 },
      { unit: "Macro: Balance of Payments", chapters: ["Balance of Payments & Forex"], marks: 6 },
      { unit: "IED: 1947-90 & Reforms", chapters: ["Indian Economy 1947-91 & LPG"], marks: 12 },
      { unit: "IED: Current Challenges", chapters: ["Human Capital, Rural Dev, Employment, Sustainable Dev"], marks: 20 },
      { unit: "IED: Neighbours Comparison", chapters: ["India, China, Pakistan"], marks: 8 },
    ],
    "12th cbse|business studies": [
      { unit: "Part A: Nature, Principles & Environment", chapters: ["Management, Principles, Business Environment"], marks: 16 },
      { unit: "Part A: Planning & Organising", chapters: ["Planning, Organising"], marks: 14 },
      { unit: "Part A: Staffing, Directing & Controlling", chapters: ["Staffing, Directing, Controlling"], marks: 20 },
      { unit: "Part B: Financial Mgmt & Markets", chapters: ["Financial Management, Financial Markets"], marks: 15 },
      { unit: "Part B: Marketing & Consumer Protection", chapters: ["Marketing Management, Consumer Protection"], marks: 15 },
    ],
    "10th cbse|science": [
      { unit: "Unit I: Chemical Substances", chapters: ["Chemical Reactions, Acids/Bases, Metals, Carbon"], marks: 25 },
      { unit: "Unit II: World of Living", chapters: ["Life Processes, Control, Reproduction, Heredity"], marks: 25 },
      { unit: "Unit III: Effects of Current", chapters: ["Electricity, Magnetic Effects"], marks: 13 },
      { unit: "Unit IV: Natural Phenomena", chapters: ["Light, Human Eye"], marks: 12 },
      { unit: "Unit V: Natural Resources", chapters: ["Our Environment"], marks: 5 },
    ],
    "10th cbse|mathematics": [
      { unit: "Unit I: Number Systems", chapters: ["Real Numbers"], marks: 6 },
      { unit: "Unit II: Algebra", chapters: ["Polynomials, Linear Eq, Quadratics, AP"], marks: 20 },
      { unit: "Unit III: Coordinate Geometry", chapters: ["Coordinate Geometry"], marks: 6 },
      { unit: "Unit IV: Geometry", chapters: ["Triangles, Circles"], marks: 15 },
      { unit: "Unit V: Trigonometry", chapters: ["Trig Identities, Heights & Distances"], marks: 12 },
      { unit: "Unit VI: Mensuration", chapters: ["Areas Related to Circles, Surface Areas & Volumes"], marks: 10 },
      { unit: "Unit VII: Statistics & Probability", chapters: ["Statistics, Probability"], marks: 11 },
    ],
  };

  function resolveOfficialCbseWeightage(exam, subject) {
    const ex = String(exam || "").toLowerCase();
    const sub = String(subject || "").toLowerCase();
    if (!ex.includes("cbse")) return [];
    const bKey = ex.includes("12th") ? "12th cbse" : ex.includes("10th") ? "10th cbse" : "";
    if (!bKey) return [];
    for (const [key, table] of Object.entries(OFFICIAL_CBSE_WEIGHTAGES)) {
      const [kb, ks] = key.split("|");
      if (kb === bKey && (sub.includes(ks) || (ks === "mathematics" && sub.includes("math")))) {
        return table;
      }
    }
    return [];
  }

  function buildQuestionSlotSchedule(table, subject) {
    if (!table.length || !table.every((u) => u.allocation)) return [];
    const tiers = new Map();
    const re = /(\d+)\s*[×x]\s*(\d+)\s*M/g;
    for (const u of table) {
      let m;
      while ((m = re.exec(String(u.allocation || ""))) !== null) {
        const tier = Number(m[2]);
        if (!tiers.has(tier)) tiers.set(tier, []);
        tiers.get(tier).push([u.unit, Number(m[1])]);
      }
    }
    if (!tiers.size) return [];
    const subLower = String(subject || "").toLowerCase();
    const pref = subLower.includes("math") ? [1, 2, 3, 5, 4] : [1, 2, 3, 4, 5];
    const ordered = [
      ...pref.filter((t) => tiers.has(t)),
      ...Array.from(tiers.keys()).filter((t) => !pref.includes(t)).sort((a, b) => a - b),
    ];
    let qNum = 1;
    const lines = [];
    for (const tier of ordered) {
      const secStart = qNum;
      const slots = [];
      for (const [uName, cnt] of tiers.get(tier)) {
        const qEnd = qNum + cnt - 1;
        const range = qNum === qEnd ? `Q${qNum}` : `Q${qNum}-Q${qEnd}`;
        slots.push(`${range}: "${uName}"`);
        qNum = qEnd + 1;
      }
      lines.push(`  * ${tier}-Mark Questions (Q${secStart}-Q${qNum - 1}): ${slots.join("; ")}`);
    }
    return lines;
  }

  function formatWeightageConstraints(table, subject = "") {
    if (!table.length) return "";
    const total = table.reduce((a, u) => a + Number(u.marks || 0), 0);
    const lines = [
      `- MANDATORY OFFICIAL CBSE UNIT/CHAPTER MARKS WEIGHTAGE (Total = ${total} Marks — copy exact unit string onto each question and match every unit's exact marks):`,
      ...table.map((u) => `  * "${u.unit}" [${u.chapters.join(", ")}]: EXACTLY ${u.marks} marks${u.allocation ? ` | Recommended Split: ${u.allocation}` : ""}`),
    ];
    const sched = buildQuestionSlotSchedule(table, subject);
    if (sched.length) {
      lines.push("- EXACT QUESTION-NUMBER -> UNIT ASSIGNMENT SCHEDULE (assign every question number to the exact unit below so unit marks sum with ZERO error):");
      lines.push(...sched);
    }
    return lines.join("\n");
  }

  async function rebalanceCbseUnitWeightageBrowser({ apiKey, model, paper, cbseWeightage, appearingYear, mismatchReason, subject }) {
    const roster = [];
    for (const sec of paper.sections || []) {
      for (const q of sec.questions || []) {
        roster.push({
          number: q.number,
          section: sec.sectionName || sec.name || "",
          marks: q.marks,
          type: q.type,
          unit: q.unit,
          chapter: q.chapter,
        });
      }
    }
    const weightageBlock = formatWeightageConstraints(cbseWeightage, subject || paper.subject || "");
    const prompt = `Fix the unit weightage distribution in this ${paper.exam || "12th CBSE"} ${paper.subject || ""} (${appearingYear}) sample paper.

Detected unit marks error:
${mismatchReason}

${weightageBlock}

Current question roster:
${JSON.stringify(roster)}

TASK:
1. Keep the EXACT same question numbers, section placements, marks per question number, and question types.
2. Replace ONLY the minimum set of questions needed from over-allocated units with brand-new, self-contained, 100% solvable CBSE board questions from under-allocated units so EVERY official unit matches its EXACT required marks AND exact \`unit\` string.
3. Solve stepByStepSolution FIRST before filling options and correctAnswer (verbatim matching option string for MCQs). Use plain Unicode math (no $ or LaTeX backslashes, no unseen figures).

Return ONLY valid JSON:
{
  "replacements": [
    {
      "number": 1,
      "unit": "exact unit string from table",
      "chapter": "chapter name",
      "type": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer | Numerical",
      "marks": 1,
      "questionText": "self-contained question text",
      "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."],
      "stepByStepSolution": "complete calculation",
      "correctAnswer": "verbatim MCQ option or exact numerical/short answer",
      "orQuestion": null
    }
  ]
}`;
    const { parsed } = await callNematronWithSearch({
      apiKey,
      model,
      prompt,
      systemInstruction: "You are a CBSE Board Paper Moderation Specialist. Respond ONLY with JSON.",
      temperature: 0.1,
      useSearch: false,
      timeoutMs: 90000,
    });
    const byNum = new Map();
    for (const r of parsed?.replacements || []) {
      if (r && r.number != null) byNum.set(Number(r.number), normalizePaperMath({ sections: [{ questions: [r] }] }).sections[0].questions[0]);
    }
    if (!byNum.size) return paper;
    for (const sec of paper.sections || []) {
      sec.questions = (sec.questions || []).map((q) => {
        const rep = byNum.get(Number(q.number));
        if (!rep) return q;
        return { ...rep, number: q.number, marks: q.marks, type: rep.type || q.type };
      });
    }
    return enforceMcqConsistency(paper);
  }

  function mergeGrounding(list) {
    const seenQ = new Set();
    const searchQueries = [];
    const seenU = new Set();
    const webSources = [];
    let fallbackNote = "";
    let effectiveModel = "";

    for (const g of list) {
      if (!g) continue;
      if (g.fallbackNote && !fallbackNote) fallbackNote = g.fallbackNote;
      if (g.effectiveModel && !effectiveModel) effectiveModel = g.effectiveModel;
      for (const q of g.searchQueries || []) {
        if (q && !seenQ.has(q)) {
          seenQ.add(q);
          searchQueries.push(q);
        }
      }
      for (const s of g.webSources || []) {
        if (s?.url && !seenU.has(s.url)) {
          seenU.add(s.url);
          webSources.push(s);
        }
      }
    }
    const merged = { searchQueries, webSources };
    if (effectiveModel) merged.effectiveModel = effectiveModel;
    if (fallbackNote) merged.fallbackNote = fallbackNote;
    return merged;
  }

  async function generateMultiplePapersBrowser(payload) {
    const exam = String(payload.exam || "12th CBSE").trim();
    const subject = String(payload.subject || "Physics").trim();
    const years = Math.max(3, Math.min(Number(payload.years || 15), 20));
    const startYear = 2026 - years + 1;
    const appearingYear = String(payload.appearingYear || "2026-27 (Appearing 2027)").trim();
    const difficulty = String(payload.difficulty || "Balanced PYQ Match").trim();
    const paperMode = String(payload.paperMode || "High-Yield Predicted Mock").trim();
    const paperCount = Math.max(1, Math.min(Number(payload.paperCount || 5), 5));
    const model = payload.model || DEFAULT_MODEL;

    const notify = typeof payload.onProgress === "function" ? payload.onProgress : () => {};
    const groundings = [];
    let syllabusCtx = payload.syllabusContext;
    if (!syllabusCtx || !syllabusCtx.includedUnits) {
      notify("Stage 1/4 · Syncing Syllabus", `Fetching ${appearingYear} official ${exam} ${subject} syllabus...`);
      const sylRes = await fetchSyllabusBrowser(payload);
      syllabusCtx = sylRes.syllabus;
      groundings.push(sylRes.grounding);
    }

    const boardBp = resolveBoardBlueprint(exam, subject, syllabusCtx);
    const cbseWeightage = resolveOfficialCbseWeightage(exam, subject);
    const weightageBlock = formatWeightageConstraints(cbseWeightage, subject);
    const deletedTopicsBlock = formatDeletedTopicsConstraint(exam, subject, appearingYear);
    const rawQ = payload.questionCount;
    const isBoardStandard = rawQ === undefined || rawQ === null || rawQ === "" || rawQ === "board-standard";
    const questionCount = isBoardStandard ? boardBp.totalQuestions : Math.max(5, Math.min(Number(rawQ), 90));
    const allowTolerance = isBoardStandard && !boardBp.strictExactCount;

    const rawMcq = payload.maxMcqs;
    const isMcqStandard = rawMcq === undefined || rawMcq === null || rawMcq === "" || rawMcq === "board-standard";
    const maxMcqs = isMcqStandard
      ? isBoardStandard
        ? boardBp.officialMcqs
        : Math.min(boardBp.officialMcqs, questionCount)
      : Math.max(0, Math.min(Number(rawMcq), questionCount));

    const highYield = (payload.analysisContext?.chapterWeightage || [])
      .slice(0, 8)
      .filter((c) => c?.chapter)
      .map((c) => `${c.chapter} (${c.weightagePercent ?? "?"}%)`);

    const syllabusBlock = formatSyllabusConstraints(syllabusCtx, appearingYear);
    const evWin = analyzeEvidenceBrowser({ examName: exam, subject, windowYears: years });
    const bankCandidates = listPyqBankBrowser({ examName: exam, subject }).filter(
      (r) =>
        r.verificationStatus !== "rejected" &&
        !r.needsManualReview &&
        (r.paperCategory || "main_board") === "main_board" &&
        (!r.examYear || Number(r.examYear) >= startYear) &&
        !DEVANAGARI_RE.test(r.questionText || "")
    );
    const evChapters = (evWin.chapterDistribution || []).slice(0, 6).map((c) => `${c.chapter} (${c.marksPercent || 0}%)`);
    const pyqBankLine = bankCandidates.length
      ? `- VERIFIED ${years}-YEAR (${startYear}–2026) MAIN-BOARD PYQ CANDIDATES (prioritize authentic verified archetypes cleanly):\n  * ${bankCandidates.slice(0, 12).map((q) => `[Year: ${q.examYear || "N/A"} | Set: ${q.paperSetCode || "N/A"} | ${q.chapter || "Gen"} | ${q.marks || 1}M] ${String(q.questionText || "").slice(0, 150)}`).join("\n  * ")}`
      : "";
    const contextLine = highYield.length
      ? `- Ground in these top ${years}-year (${startYear}–2026) high-weightage chapters: ${highYield.join(", ")}`
      : evChapters.length
        ? `- Ground in these verified ${years}-year (${startYear}–2026) main-board chapters: ${evChapters.join(", ")}`
        : `- Ground in the highest-weightage chapters from authentic ${exam} papers of the last ${years} years (${startYear}–2026).`;

    const mcqRule = isMcqStandard
      ? `Official Board Blueprint (approx ${maxMcqs} MCQs/Assertion-Reason, rest subjective)`
      : maxMcqs === 0
      ? `ALL ${questionCount} questions MUST be subjective (0 MCQs; "options": [])`
      : `AT MOST ${maxMcqs} MCQs (with 4 options) AND at least ${questionCount - maxMcqs} SUBJECTIVE questions ("options": [])`;

    const baseSetIndex = Math.max(0, Number(payload.setIndex || 0));
    const totalPapersCtx = Math.max(paperCount, Number(payload.totalPapers || paperCount));
    const avoidQuestions = Array.isArray(payload.avoidQuestions)
      ? payload.avoidQuestions.map((x) => String(x || "").trim()).filter(Boolean).slice(0, 25)
      : [];
    const avoidBlock = avoidQuestions.length
      ? `- ORIGINALITY RULE — DO NOT REPEAT ANY OF THESE QUESTIONS FROM PREVIOUS SETS:\n  * ${avoidQuestions.join("\n  * ")}`
      : "";

    const generateOne = async (idx) => {
      const effectiveSetIdx = baseSetIndex + idx;
      const bp = PAPER_SET_BLUEPRINTS[effectiveSetIdx % PAPER_SET_BLUEPRINTS.length];
      const setLabel = bp.setLabel;
      const setLetter = String.fromCharCode(65 + (effectiveSetIdx % 26));
      const qpCode = `${subject.toLowerCase().includes("physics") ? "55" : subject.toLowerCase().includes("chem") ? "56" : "65"}/1/${setLetter}`;
      const title = `${setLabel}: ${bp.focusTitle} — ${exam} (${subject}, ${appearingYear})`;
      const blueprintGuide = isBoardStandard
        ? boardBp.sectionsGuide
        : `Organize ${questionCount} questions into official-style sections matching ${exam} (${mcqRule}).`;

      let correction = "";
      for (let attempt = 0; attempt < 3; attempt += 1) {
        const systemInstruction =
          "You are PYQIFY, an official national/state board examination paper setter. Match the exact standard, section structure, marks distribution, internal OR choices, question count, and prescribed syllabus. Respond ONLY with a single valid JSON object.";
        const prompt = `Generate an authentic, official board-standard practice sample question paper + separate SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS grounded in official syllabus & 15-year patterns (${startYear}–2026) in STRICT ENGLISH ONLY:
- Exam: ${exam}
- Subject: ${subject}
- Appearing Exam Year: ${appearingYear}
- Paper Set / QP Code: ${setLabel} (QP Code: ${qpCode}, ${bp.focusTitle})
- Set Variation Directive: ${bp.directive}
- Paper Mode: ${paperMode}
- Target Difficulty: ${difficulty}
- Official Blueprint: Max Marks = ${boardBp.maxMarks}, Duration = ${boardBp.durationMinutes} minutes
- EXACT Total Questions Required: ${questionCount}
- Section & Question Structure: ${blueprintGuide}
- Question Type Mix Rule: ${mcqRule}
- ASSERTION-REASON FORMAT: Whenever section blueprint calls for Assertion-Reason (e.g. Q19–Q20 Maths, Q13–Q16 Physics), EVERY such item MUST have "type": "Assertion-Reason", "questionText": "Assertion (A): ...\nReason (R): ...", and 4 standard A-R options ("Both Assertion (A) and Reason (R) are true and Reason (R) is the correct explanation...", etc.).
- INTERNAL CHOICE SLOTS & CLARITY: Populate complete "orQuestion" ({questionText, stepByStepSolution, correctAnswer}) on required Sec B/C/D/E slots (ZERO for JEE/NEET). Always specify "scalar projection" vs "vector projection" and "with/without replacement".
${weightageBlock}
${deletedTopicsBlock}
${syllabusBlock}
${pyqBankLine}
${contextLine}
${avoidBlock}
${correction ? `CRITICAL CORRECTION FROM PREVIOUS ATTEMPT: ${correction}` : ""}

Return ONLY a single valid JSON object:
{
  "paperTitle": "${title}",
  "setLabel": "${setLabel}",
  "qpCode": "${qpCode}",
  "focusTitle": "${bp.focusTitle}",
  "exam": "${exam}",
  "subject": "${subject}",
  "appearingYear": "${appearingYear}",
  "difficulty": "${difficulty}",
  "paperMode": "${paperMode}",
  "durationMinutes": ${boardBp.durationMinutes},
  "maxMarks": ${boardBp.maxMarks},
  "generalInstructions": [
    "All questions are compulsory. However, internal choices are provided in select questions.",
    "Strictly follows ${exam} ${subject} syllabus for ${appearingYear}.",
    "Total Questions: ${questionCount} | Maximum Marks: ${boardBp.maxMarks}."
  ],
  "sections": [
    {
      "sectionName": "Section A",
      "description": "Section description",
      "questions": [
        {
          "number": 1,
          "type": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer | Numerical",
          "marks": 1,
          "negativeMarks": 0,
          "chapter": "Prescribed Chapter Name",
          "unit": "Official Unit Name (from CBSE marks weightage table)",
          "difficulty": "Easy | Medium | Hard",
          "probabilityTag": "Newly AI-generated question",
          "pyqReference": "Synthesized from Official Blueprint (No Local Archive Match)",
          "questionText": "Full self-contained question text with ALL numerical values, physical constants (e.g. g = 9.8 m/s², π = 22/7), and complete geometric/circuit descriptions. If referencing a figure/circuit/graph, include an accurate inline SVG in svgDiagram or structured diagramSpec.",
          "svgDiagram": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 360 220' width='340' height='208'>...</svg> or null",
          "diagramSpec": null,
          "stepByStepSolution": "Work out EVERY arithmetic step explicitly from given numbers to final result BEFORE filling options/answer (2-4 concise lines).",
          "correctAnswer": "Exact final value or verbatim matching MCQ option text",
          "options": ["Option A", "Option B", "Option C", "Option D"],
          "orQuestion": null
        }
      ]
    }
  ]
}

STRICT RULES:
1. Number questions 1..${questionCount}. Total MUST equal ${questionCount}.
2. Subjective questions MUST have "options": [].
3. Include internal OR choices ("orQuestion": {"questionText": "...", "stepByStepSolution": "...", "correctAnswer": "..."} with ALL 3 non-empty fields; NEVER put (OR) inline in questionText) where standard for the board.
4. Count of MCQ questions MUST BE <= ${maxMcqs}.
5. DIAGRAM-BASED QUESTIONS (MANDATORY FOR BOARD FIDELITY): Real CBSE/JKBOSE/JEE/NEET papers include 3–6 figure/circuit/ray/graph-based questions. Enforce these subject minimums: Physics AT LEAST 4 (circuits, Wheatstone/LCR, capacitor/resistor network, lens/mirror/prism ray diagram, p-n rectifier, magnetic loop, or V-I/energy-level graph); Mathematics AT LEAST 2 (LPP feasible region, Applications of Integrals bounded curve, or geometry/graph); Chemistry/Biology/Science AT LEAST 2–3. For EVERY diagram question, populate EITHER crisp labeled <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="340" height="208">...</svg> in "svgDiagram" (explicit stroke="#0f172a" and labels matching questionText) OR compact "diagramSpec": {"type": "wheatstone_bridge | lcr_series | resistor_network | capacitor_network | lens | mirror | prism | rectifier | magnetic_loop | energy_levels | vi_graph | lpp_region | area_curves | triangle_geometry", "labels": {...}}. NEVER refer to an undrawn diagram without supplying svgDiagram or diagramSpec.
6. SOLVABILITY & ARITHMETIC ACCURACY (CRITICAL): Design numbers backward from clean exact results. Every required constant, value, condition, and "with replacement" / "without replacement" rule MUST appear in questionText. Double-check every +, -, ×, ÷, power, root, back-substitution, and unit conversion. For MCQs, correctAnswer MUST match ONE option verbatim and all 4 options must be distinct.
7. NEVER include deleted/excluded topics for ${appearingYear} (including ALL Strictly Forbidden Deleted Topics above). Write strictly in ENGLISH ONLY (zero Hindi/Devanagari script). Write clean NCERT/CBSE textbook steps in stepByStepSolution (no AI chatter/notes). For multi-part / Case Study questions with (i), (ii), state EVERY sub-part's answer in correctAnswer "(i) ...; (ii) ..." (never "See stepByStepSolution" or "Derivation steps shown" — always write the final derived formula/result!). Write math in plain Unicode (×, ÷, √, π, ±, ², ³, ⁻¹) — no raw $...$ or LaTeX backslashes.
8. CHAPTER MARKS ALLOCATION: Distribute compulsory question marks across units/chapters so the sum of marks per unit strictly matches the Official CBSE Unit/Chapter Marks Weightage table above (total = ${boardBp.maxMarks} marks).`;

        try {
          notify(
            `Stage 2/4 · Drafting Set ${setLetter}`,
            `Generating ${questionCount} ${exam} ${subject} questions matching official blueprint (attempt ${attempt + 1})...`
          );
          const { parsed, grounding } = await callNematronWithSearch({
            apiKey: payload.apiKey,
            model,
            prompt,
            systemInstruction,
            temperature: 0.32 + effectiveSetIdx * 0.04,
            timeoutMs: 140000,
            useSearch: false,
          });
          try {
            validateAndAnnotatePaper(
              parsed,
              questionCount,
              maxMcqs,
              appearingYear,
              allowTolerance,
              isBoardStandard ? cbseWeightage : null
            );
          } catch (vErr) {
            if (isBoardStandard && cbseWeightage.length && String(vErr.message || "").includes("Official CBSE unit marks mismatch")) {
              notify(
                "Stage 2/4 · Balancing Unit Marks",
                "Adjusting unit chapter distribution to match official CBSE marks weightage..."
              );
              const rebalanced = await rebalanceCbseUnitWeightageBrowser({
                apiKey: payload.apiKey,
                model,
                paper: parsed,
                cbseWeightage,
                appearingYear,
                mismatchReason: vErr.message,
                subject,
              });
              Object.assign(parsed, rebalanced);
              validateAndAnnotatePaper(
                parsed,
                questionCount,
                maxMcqs,
                appearingYear,
                allowTolerance,
                cbseWeightage
              );
            } else {
              throw vErr;
            }
          }
          const audited = await auditAndRepairPaperBrowser({ apiKey: payload.apiKey, model, paper: parsed, appearingYear, onProgress: notify });
          notify("Complete", `Set ${setLetter} verified and ready!`);
          return { idx, paper: audited, grounding };
        } catch (err) {
          const msg = err.message || String(err);
          if (msg.includes("API_KEY_INVALID") || msg.includes("HTTP 401")) throw err;
          correction = msg;
          if (attempt === 2) throw err;
          await new Promise((r) => setTimeout(r, 1400 * (attempt + 1)));
        }
      }
    };

    const ordered = new Array(paperCount);
    // Run in two small batches (3 + 2) to stay friendly to browser & free-tier RPM limits
    const firstBatch = await Promise.all(
      Array.from({ length: Math.min(3, paperCount) }, (_, i) => generateOne(i))
    );
    for (const item of firstBatch) {
      ordered[item.idx] = item.paper;
      groundings.push(item.grounding);
    }
    if (paperCount > 3) {
      const secondBatch = await Promise.all(
        Array.from({ length: paperCount - 3 }, (_, i) => generateOne(i + 3))
      );
      for (const item of secondBatch) {
        ordered[item.idx] = item.paper;
        groundings.push(item.grounding);
      }
    }

    const mergedGrounding = mergeGrounding(groundings);
    return {
      papers: ordered,
      syllabus: syllabusCtx,
      grounding: mergedGrounding,
      model: mergedGrounding.effectiveModel || model,
    };
  }

  // ---- Pure-JS Uncompressed ZIP OOXML (.docx) Builder ----
  function xmlEsc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&apos;");
  }

  function docxP(text, opts = {}) {
    const {
      bold = false,
      italic = false,
      align = "left",
      sizeHalfPts = 22,
      spaceBefore = 0,
      spaceAfter = 100,
      borderBottom = false,
      pageBreakBefore = false,
    } = opts;
    const ppr = [`<w:spacing w:before="${spaceBefore}" w:after="${spaceAfter}" w:line="260" w:lineRule="auto"/>`];
    if (align === "center" || align === "right" || align === "both") ppr.push(`<w:jc w:val="${align}"/>`);
    if (borderBottom) ppr.push('<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="334155"/></w:pBdr>');
    if (pageBreakBefore) ppr.push("<w:pageBreakBefore/>");

    const rpr = [`<w:sz w:val="${sizeHalfPts}"/><w:szCs w:val="${sizeHalfPts}"/>`];
    if (bold) rpr.push("<w:b/>");
    if (italic) rpr.push("<w:i/>");
    const rprXml = `<w:rPr>${rpr.join("")}</w:rPr>`;

    const lines = String(text || "").split(/\r?\n/);
    const runs = lines.map((line, i) => `${i > 0 ? "<w:r><w:br/></w:r>" : ""}<w:r>${rprXml}<w:t xml:space="preserve">${xmlEsc(line)}</w:t></w:r>`);
    return `<w:p><w:pPr>${ppr.join("")}</w:pPr>${runs.join("")}</w:p>`;
  }

  const CRC_TABLE = (() => {
    const table = new Uint32Array(256);
    for (let i = 0; i < 256; i += 1) {
      let c = i;
      for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      table[i] = c >>> 0;
    }
    return table;
  })();

  function crc32(bytes) {
    let crc = 0xffffffff;
    for (let i = 0; i < bytes.length; i += 1) {
      crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
    }
    return (crc ^ 0xffffffff) >>> 0;
  }

  function buildStoredZipBlob(files) {
    const enc = new TextEncoder();
    const parts = [];
    const central = [];
    let offset = 0;

    for (const f of files) {
      const nameBytes = enc.encode(f.name);
      const dataBytes = f.content instanceof Uint8Array ? f.content : enc.encode(f.content);
      const crc = crc32(dataBytes);
      const size = dataBytes.length;

      const lfh = new ArrayBuffer(30 + nameBytes.length);
      const lv = new DataView(lfh);
      lv.setUint32(0, 0x04034b50, true);
      lv.setUint16(4, 20, true);
      lv.setUint16(6, 0x0800, true); // UTF-8
      lv.setUint16(8, 0, true); // STORE
      lv.setUint16(10, 0, true);
      lv.setUint16(12, 0, true);
      lv.setUint32(14, crc, true);
      lv.setUint32(18, size, true);
      lv.setUint32(22, size, true);
      lv.setUint16(26, nameBytes.length, true);
      lv.setUint16(28, 0, true);
      new Uint8Array(lfh, 30).set(nameBytes);

      parts.push(new Uint8Array(lfh), dataBytes);

      const cdh = new ArrayBuffer(46 + nameBytes.length);
      const cv = new DataView(cdh);
      cv.setUint32(0, 0x02014b50, true);
      cv.setUint16(4, 20, true);
      cv.setUint16(6, 20, true);
      cv.setUint16(8, 0x0800, true);
      cv.setUint16(10, 0, true);
      cv.setUint16(12, 0, true);
      cv.setUint16(14, 0, true);
      cv.setUint32(16, crc, true);
      cv.setUint32(20, size, true);
      cv.setUint32(24, size, true);
      cv.setUint16(28, nameBytes.length, true);
      cv.setUint16(30, 0, true);
      cv.setUint16(32, 0, true);
      cv.setUint16(34, 0, true);
      cv.setUint16(36, 0, true);
      cv.setUint32(38, 0, true);
      cv.setUint32(42, offset, true);
      new Uint8Array(cdh, 46).set(nameBytes);

      central.push(new Uint8Array(cdh));
      offset += 30 + nameBytes.length + size;
    }

    const centralSize = central.reduce((a, b) => a + b.length, 0);
    const eocd = new ArrayBuffer(22);
    const ev = new DataView(eocd);
    ev.setUint32(0, 0x06054b50, true);
    ev.setUint16(4, 0, true);
    ev.setUint16(6, 0, true);
    ev.setUint16(8, files.length, true);
    ev.setUint16(10, files.length, true);
    ev.setUint32(12, centralSize, true);
    ev.setUint32(16, offset, true);
    ev.setUint16(20, 0, true);

    return new Blob([...parts, ...central, new Uint8Array(eocd)], {
      type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    });
  }

  const DELETED_CBSE_TOPICS = {
    "12th cbse|physics": {
      labels: [
        "Cyclotron", "Van de Graaff generator", "Potentiometer", "Metre bridge",
        "Carbon resistor colour code", "Earth's magnetism (dip/declination)",
        "Davisson-Germer experiment", "Radioactivity / decay law / half-life / mean life",
        "Transistors (amplifier/oscillator/switch)", "Zener diode as voltage regulator", "Logic gates",
      ],
      patterns: [
        /\bcyclotron\b/i, /\bvan de graaff\b/i, /\bpotentiometer\b/i, /\bmet(?:re|er)\s+bridge\b/i,
        /\bdavisson[\s-]+germer\b/i,
        /\b(?:alpha|beta|gamma)\s+decay\b|\bhalf[\s-]+life\b|\bdecay\s+constant\b|\bradioactive\s+decay\s+law\b/i,
        /\b(?:angle\s+of\s+dip|magnetic\s+declination|earth(?:'s)?\s+magnetism)\b/i,
        /\bzener\s+diode\b|\bvoltage\s+regulator\b|\btransistor\b|\blogic\s+gates?\b|\b(?:and|or|nand|nor|not)\s+gate\b/i,
      ],
    },
    "12th cbse|mathematics": {
      labels: [
        "Equations of Planes / angle between planes / distance of point from plane",
        "Rolle's Theorem & Mean Value Theorem", "Tangents and Normals", "Approximations",
        "Binary Operations", "Elementary row/column operations for inverse",
        "Scalar Triple Product", "Bernoulli Trials & Binomial Distribution",
      ],
      patterns: [
        /\b(?:equation\s+of\s+(?:a|the|two)\s+planes?|normal\s+vector\s+of\s+plane|angle\s+between\s+(?:two\s+)?planes?|coplanarity\s+of\s+(?:two\s+)?lines|distance\s+of\s+a\s+point\s+from\s+a\s+plane)\b/i,
        /\brolle(?:'s)?\s+theorem\b|\blagrange(?:'s)?\s+mean\s+value\b|\bmean\s+value\s+theorem\b/i,
        /\bequation\s+of\s+(?:the\s+)?tangent\b|\bequation\s+of\s+(?:the\s+)?normal\b|\btangents?\s+and\s+normals?\b/i,
        /\bbinary\s+operation\b/i, /\belementary\s+(?:row|column)\s+(?:transformation|operation)s?\b/i,
        /\bbernoulli\s+trials\b|\bbinomial\s+distribution\b/i, /\bscalar\s+triple\s+product\b/i,
      ],
    },
    "12th cbse|chemistry": {
      labels: ["Solid State", "Surface Chemistry", "Metallurgy", "p-Block Elements", "Polymers", "Chemistry in Everyday Life"],
      patterns: [
        /\bbragg(?:'s)?\s+equation\b|\bschottky\s+defect\b|\bfrenkel\s+defect\b|\bsolid\s+state\b/i,
        /\bellingham\s+diagram\b|\bzone\s+refining\b|\bfroth\s+floatation\b/i,
        /\bfreundlich\b|\bsurface\s+chemistry\b|\btyndall\s+effect\b/i,
        /\b(?:bakelite|nylon[\s-]?6|buna[\s-]?s|teflon|polymeri[sz]ation)\b/i,
        /\b(?:haber(?:'s)?\s+process|contact\s+process|ostwald\s+process|interhalogen|xenon\s+fluoride)\b/i,
      ],
    },
    "10th cbse|science": {
      labels: ["Periodic Classification of Elements", "Sources of Energy", "Management of Natural Resources", "Electric Motor & Generator"],
      patterns: [/\bdobereiner\b|\bnewland(?:'s)?\s+octaves\b|\bmendeleev\b/i, /\belectric\s+motor\b|\belectric\s+generator\b|\bfleming(?:'s)?\s+right[\s-]+hand\b/i],
    },
    "10th cbse|mathematics": {
      labels: ["Euclid's Division Lemma", "Cross-Multiplication Method", "Frustum of a Cone", "Ogive", "Geometrical Constructions"],
      patterns: [/\beuclid(?:'s)?\s+division\s+lemma\b|\bfrustum\s+of\s+a\s+cone\b|\bcross[\s-]+multiplication\s+method\b|\bogive\b/i],
    },
  };

  function resolveDeletedCbseTopics(exam, subject) {
    const ex = String(exam || "").toLowerCase();
    const sub = String(subject || "").toLowerCase();
    if (!ex.includes("cbse")) return { labels: [], patterns: [] };
    const bKey = ex.includes("12th") ? "12th cbse" : ex.includes("10th") ? "10th cbse" : "";
    if (!bKey) return { labels: [], patterns: [] };
    for (const [k, data] of Object.entries(DELETED_CBSE_TOPICS)) {
      const [kb, ks] = k.split("|");
      if (kb === bKey && (sub.includes(ks) || (ks === "mathematics" && sub.includes("math")))) return data;
    }
    return { labels: [], patterns: [] };
  }

  function formatDeletedTopicsConstraint(exam, subject, appearingYear) {
    const data = resolveDeletedCbseTopics(exam, subject);
    if (!data.labels.length) return "";
    return `- STRICTLY FORBIDDEN DELETED ${exam.toUpperCase()} ${subject.toUpperCase()} TOPICS FOR ${appearingYear} (NEVER ask ANY question on these deleted topics): ${data.labels.join(", ")}.`;
  }

  async function auditBatchBrowser({ apiKey, auditModel, exam, subject, appearingYear, batch }) {
    const deletedBlock = formatDeletedTopicsConstraint(exam, subject, appearingYear);
    const systemInstruction =
      "You are a senior CBSE/Board Exam Chief Moderator and Mathematician. Independently re-solve and adversarially check EVERY question before emitting the answer key. Respond ONLY with valid JSON.";
    const prompt = `Perform a strict zero-error moderation audit on EVERY question below for ${exam} ${subject} (${appearingYear}).
${deletedBlock}

For EACH question (and its orQuestion if present):
1. WRITE auditorCheck FIRST (private notes — NOT shown in student PDF): Check CBSE ${appearingYear} syllabus (replace deleted topics cleanly within same unit/chapter), solvability & explicit constants/with-without-replacement wording (rewrite broken/typo questions via fixedQuestionText instead of excusing them), and re-solve + BACK-SUBSTITUTE values back into equations.
2. fixedQuestionText: Clean corrected question text if flawed/ambiguous/deleted-topic, else null.
3. fixedOptions: 4 distinct mathematically sound MCQ options (check Assertion-Reason truth & explanation), else null.
4. verifiedSolution: Write ONLY clean CBSE Marking Scheme textbook steps (zero AI chatter — NEVER write "Wait,", "Note:", "Original answer was wrong", or "The original solution was correct").
5. verifiedCorrectAnswer (WRITTEN LAST — MUST MATCH verifiedSolution's exact result and verbatim MCQ option; cover all (i), (ii) sub-parts; NEVER "See stepByStepSolution").
6. fixedOrQuestion: Complete verified {questionText, stepByStepSolution, correctAnswer} if orQuestion was incomplete/flawed, else null.

Questions batch:
${JSON.stringify(batch)}

Return ONLY valid JSON:
{
  "results": [
    {
      "number": 1,
      "auditorCheck": "step-by-step solve + back-substitution & syllabus check",
      "fixedQuestionText": null,
      "fixedOptions": null,
      "verifiedSolution": "clean CBSE textbook Marking Scheme steps (NO meta-chatter)",
      "verifiedCorrectAnswer": "exact final answer matching verifiedSolution and verbatim MCQ option",
      "fixedOrQuestion": null,
      "diagramSpec": null,
      "svgDiagram": null
    }
  ]
}
Rules:
- Return one entry in results for EVERY question number in the batch.
- CRITICAL: If any item includes a non-empty detectedIssues field, you MUST NOT leave the faulty field as null — explicitly fix EVERY listed issue (e.g., for unseen figure references provide a clean labeled <svg viewBox="0 0 360 220">...</svg> in svgDiagram or rewrite fixedQuestionText self-contained; for "Duplicate MCQ options", provide 4 strictly unique values in fixedOptions and copy the right one into verifiedCorrectAnswer).
- Write math in plain Unicode (×, ÷, √, π, ±, ≤, ≥, ≠, ∈, △, ∠, ², ³, ⁻¹) — NO $ or LaTeX backslashes.`;

    const { parsed } = await callNematronWithSearch({
      apiKey,
      model: auditModel,
      prompt,
      systemInstruction,
      temperature: 0.0,
      timeoutMs: 120000,
      useSearch: false,
    });
    return parsed?.results || [];
  }

  async function criticVerifyPaperBrowser({ apiKey, model, paper, appearingYear }) {
    const auditModel = resolveStageModelBrowser(model, "audit");
    const exam = paper.exam || "";
    const subject = paper.subject || "";
    const deletedBlock = formatDeletedTopicsConstraint(exam, subject, appearingYear);
    const flaggedMap = new Map(findIntegrityIssuesBrowser(paper).map((r) => [r.number, r.reasons.join("; ")]));
    const compact = [];
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        compact.push({
          number: q.number,
          unit: q.unit,
          chapter: q.chapter,
          type: q.type,
          marks: q.marks,
          hasDiagram: hasRenderedDiagramBrowser(q),
          flaggedWarnings: flaggedMap.get(q.number) || "",
          questionText: q.questionText,
          options: q.options || [],
          correctAnswer: q.correctAnswer,
          stepByStepSolution: q.stepByStepSolution,
          orQuestion: q.orQuestion || null,
        });
      }
    }
    if (!compact.length) return [];
    const prompt = `Inspect this complete ${exam} ${subject} (${appearingYear}) sample paper & marking scheme as a strict external critic.
${deletedBlock}

Check EVERY question for: (A) wrong answer or contradiction between stepByStepSolution and correctAnswer/options or failed back-substitution; (B) unsolvable/missing data/missing replacement rule/deleted CBSE topic/writing typo; (C) AI meta-chatter or missing (i),(ii) sub-part answers.

Complete paper questions:
${JSON.stringify(compact)}

CRITICAL INSTRUCTION:
1. First, in "checked", examine EVERY question Q1..QN one-by-one: extract the exact final value at the end of stepByStepSolution into "solFinal", compare against correctAnswer ("ans"), and set "ok": false for ANY mismatch (e.g., solution ends with "= C" while correctAnswer is "2C"), missing sub-part, deleted topic, ambiguity, or bad writing!
2. Second, in "fixes", output a fix for EVERY question with "ok": false (or "fixes": [] ONLY if all "checked" items have "ok": true).

Return ONLY valid JSON:
{
  "checked": [
    {"n": 1, "solFinal": "final result from solution", "ans": "current correctAnswer", "ok": true}
  ],
  "fixes": [
    {
      "number": 1,
      "auditorCheck": "defect and verified fix",
      "fixedQuestionText": null,
      "fixedOptions": null,
      "verifiedSolution": "clean CBSE textbook steps (NO chatter)",
      "verifiedCorrectAnswer": "exact answer matching verifiedSolution and all sub-parts / verbatim MCQ option",
      "fixedOrQuestion": null
    }
  ]
}`;
    const { parsed } = await callNematronWithSearch({
      apiKey,
      model: auditModel,
      prompt,
      systemInstruction: "You are an independent adversarial board-exam reviewer ensuring ZERO errors before PDF export. Respond ONLY with JSON.",
      temperature: 0.0,
      timeoutMs: 120000,
      useSearch: false,
    });
    const fixes = parsed?.fixes || [];
    const fixMap = new Map();
    for (const f of fixes) if (f && f.number !== undefined && f.number !== null) fixMap.set(f.number, f);
    if (fixMap.size) {
      applyAuditItemsBrowser(paper, fixMap);
      enforceMcqConsistency(paper);
    }
    return fixes;
  }

  const UNSOLVABLE_FIGURE_RE = /\b(?:shown in (?:the )?(?:figure|diagram|graph)|(?:given|adjacent|following|above|below) (?:figure|diagram|graph)|figure (?:below|above|given)|refer to (?:the )?(?:figure|diagram|graph))\b/i;
  const RAW_LATEX_OR_CTRL_RE = /[\x08\x09\x0c\x0d]|\\[A-Za-z]+|\$/;
  const CHATTER_RE = /\b(?:wait,|the original (?:solution|answer|question)|original (?:answer|solution|question) .{0,45}(?:incorrect|wrong|correct)|assuming .{0,45}was intended|underdetermined|typo in the|cannot be solved|note:\s*original|see stepbystepsolution|refer to solution|derivation steps shown|given in solution)\b/i;
  const AMBIGUOUS_PROB_RE = /\b(?:balls|cards|marbles|items)\s+(?:are|is)\s+drawn\b/i;

  function hasRenderedDiagramBrowser(q) {
    if (!q || typeof q !== "object") return false;
    if (typeof q.diagramImage === "string" && q.diagramImage.startsWith("data:image/")) return true;
    if (q.diagramSpec && typeof q.diagramSpec === "object" && String(q.diagramSpec.type || "").trim()) return true;
    const svg = String(q.svgDiagram || "").trim();
    return svg.startsWith("<svg") && svg.includes("</svg>") && /<(?:line|path|circle|ellipse|rect|polygon|polyline)\b/i.test(svg);
  }

  function findIntegrityIssuesBrowser(paper) {
    const issues = [];
    const deleted = resolveDeletedCbseTopics(paper?.exam, paper?.subject);
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        const reasons = [];
        const qText = String(q?.questionText || "").trim();
        const ans = String(q?.correctAnswer || "").trim();
        const sol = String(q?.stepByStepSolution || "").trim();
        const opts = q?.options || [];

        if (!qText || !ans || !sol) reasons.push("Missing questionText, correctAnswer, or stepByStepSolution");
        if (UNSOLVABLE_FIGURE_RE.test(qText) && !hasRenderedDiagramBrowser(q)) reasons.push("References unseen diagram/figure/graph");
        if (CHATTER_RE.test(qText) || CHATTER_RE.test(ans) || CHATTER_RE.test(sol)) {
          reasons.push("Contains meta-commentary or placeholder answer instead of clean CBSE textbook text");
        }
        if (AMBIGUOUS_PROB_RE.test(qText) && !/\b(?:with replacement|without replacement|simultaneously|one by one without|successively without)\b/i.test(qText)) {
          reasons.push("Probability draw missing explicit replacement condition");
        }
        if (/\bprojection\b/i.test(qText) && !/\b(?:scalar|vector|orthogonal)\s+projection\b|\blength\s+of\s+(?:the\s+)?projection\b/i.test(qText)) {
          reasons.push("Vector projection wording must explicitly specify 'scalar projection' or 'vector projection'");
        }
        if (/assertion/i.test(String(q?.type || "")) && (!/\bAssertion\s*(?:\(\s*A\s*\))?\s*:/i.test(qText) || !/\bReason\s*(?:\(\s*R\s*\))?\s*:/i.test(qText))) {
          reasons.push("Assertion-Reason label used on ordinary MCQ without Assertion (A) / Reason (R)");
        }
        if (/\(i\)[\s\S]*\(ii\)/i.test(qText) && ans && !/\(i\)|;/i.test(ans)) {
          reasons.push("Multi-part answer must cover every sub-part (i), (ii), etc.");
        }
        if (deleted.patterns.some((re) => re.test(qText))) {
          reasons.push("References a deleted/rationalised CBSE syllabus topic");
        }
        if (opts.length) {
          const normOpts = opts.map((o) => String(o).replace(/\s+/g, " ").trim().toLowerCase());
          if (new Set(normOpts).size < opts.length) reasons.push("Duplicate MCQ options");
          if (!opts.includes(ans)) reasons.push("MCQ correctAnswer does not match any option verbatim");
        }
        if (q?.orQuestion?.questionText) {
          const oqT = String(q.orQuestion.questionText || "");
          const oqA = String(q.orQuestion.correctAnswer || "").trim();
          const oqS = String(q.orQuestion.stepByStepSolution || "").trim();
          if (UNSOLVABLE_FIGURE_RE.test(oqT) && !hasRenderedDiagramBrowser(q.orQuestion)) reasons.push("OR question references unseen diagram/figure/graph");
          if (!oqA || !oqS) reasons.push("OR question missing answer or solution");
          if (CHATTER_RE.test(oqT) || CHATTER_RE.test(oqA) || CHATTER_RE.test(oqS)) reasons.push("OR question contains meta-commentary");
          if (deleted.patterns.some((re) => re.test(oqT))) reasons.push("OR question references deleted CBSE topic");
          if ([oqT, oqA, oqS].some((v) => RAW_LATEX_OR_CTRL_RE.test(v))) reasons.push("OR question contains unnormalized LaTeX/control chars");
        }
        for (const val of [qText, ans, sol, ...opts]) {
          if (RAW_LATEX_OR_CTRL_RE.test(String(val))) {
            reasons.push("Contains unnormalized LaTeX or control characters");
            break;
          }
        }
        if (reasons.length) issues.push({ number: q?.number, reasons });
      }
    }
    return issues;
  }

  function applyAuditItemsBrowser(paper, verifiedByNum) {
    let patchedCount = 0;
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        const item = verifiedByNum.get(q.number);
        if (!item) continue;
        let changed = false;
        if (item.fixedQuestionText) {
          q.questionText = item.fixedQuestionText;
          changed = true;
        }
        if (Array.isArray(item.fixedOptions) && item.fixedOptions.length >= 2) {
          q.options = item.fixedOptions;
          changed = true;
        }
        if (item.verifiedCorrectAnswer !== undefined && item.verifiedCorrectAnswer !== null && String(item.verifiedCorrectAnswer).trim()) {
          if (String(item.verifiedCorrectAnswer).trim() !== String(q.correctAnswer || "").trim()) changed = true;
          q.correctAnswer = item.verifiedCorrectAnswer;
        }
        if (item.verifiedSolution && String(item.verifiedSolution).trim()) {
          q.stepByStepSolution = item.verifiedSolution;
        }
        if (item.diagramSpec && typeof item.diagramSpec === "object" && item.diagramSpec.type) {
          q.diagramSpec = item.diagramSpec;
          changed = true;
        }
        if (typeof item.svgDiagram === "string" && item.svgDiagram.trim().startsWith("<svg") && item.svgDiagram.includes("</svg>") && !/<script/i.test(item.svgDiagram)) {
          q.svgDiagram = item.svgDiagram.trim();
          changed = true;
        }
        if (item.fixedOrQuestion && typeof item.fixedOrQuestion === "object") {
          const existingOr = q.orQuestion && typeof q.orQuestion === "object" ? { ...q.orQuestion } : {};
          for (const [k, v] of Object.entries(item.fixedOrQuestion)) {
            if (v !== undefined && v !== null && String(v).trim()) existingOr[k] = v;
          }
          if (existingOr.questionText) {
            q.orQuestion = existingOr;
            changed = true;
          }
        }
        if (changed) patchedCount += 1;
      }
    }
    normalizePaperMath(paper);
    return patchedCount;
  }

  async function auditAndRepairPaperBrowser({ apiKey, model, paper, appearingYear, onProgress }) {
    const notify = typeof onProgress === "function" ? onProgress : () => {};
    enforceMcqConsistency(paper);
    const auditModel = resolveStageModelBrowser(model, "audit");
    const compact = [];
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        compact.push({
          number: q.number,
          unit: q.unit,
          chapter: q.chapter,
          type: q.type,
          marks: q.marks,
          questionText: q.questionText,
          options: q.options || [],
          correctAnswer: q.correctAnswer,
          stepByStepSolution: q.stepByStepSolution,
          orQuestion: q.orQuestion || null,
        });
      }
    }
    if (!compact.length) return paper;

    const batches = [];
    for (let i = 0; i < compact.length; i += 17) batches.push(compact.slice(i, i + 17));
    notify(
      "Stage 3/4 · Auditing Math & Keys",
      `Independently re-solving ${compact.length} questions across ${batches.length} parallel T=0 batch(es)...`
    );

    const verifiedByNum = new Map();
    let batchesOk = 0;
    await Promise.all(
      batches.map(async (batch) => {
        for (let rTry = 0; rTry < 2; rTry += 1) {
          try {
            const items = await auditBatchBrowser({
              apiKey,
              auditModel,
              exam: paper.exam || "",
              subject: paper.subject || "",
              appearingYear,
              batch,
            });
            batchesOk += 1;
            for (const item of items) {
              if (item && item.number !== undefined && item.number !== null) {
                verifiedByNum.set(item.number, item);
              }
            }
            break;
          } catch (_) {
            if (rTry === 0) await new Promise((r) => setTimeout(r, 800));
          }
        }
      })
    );

    let patchedCount = applyAuditItemsBrowser(paper, verifiedByNum);
    enforceMcqConsistency(paper);

    notify(
      "Stage 4/4 · Final Critic Verification",
      `Running whole-paper adversarial critic & consistency check on ${compact.length} questions...`
    );
    let criticOk = false;
    for (let cTry = 0; cTry < 2; cTry += 1) {
      try {
        const criticFixes = await criticVerifyPaperBrowser({ apiKey, model: auditModel, paper, appearingYear });
        patchedCount += criticFixes.length;
        criticOk = true;
        break;
      } catch (_) {}
    }

    let remaining = findIntegrityIssuesBrowser(paper);
    for (let rRound = 0; rRound < 2; rRound += 1) {
      if (!remaining.length) break;
      const flaggedNums = new Set(remaining.map((r) => r.number));
      const reasonsByNum = new Map(remaining.map((r) => [r.number, r.reasons.join("; ")]));
      const flaggedBatch = [];
      for (const sec of paper.sections || []) {
        for (const q of sec.questions || []) {
          if (flaggedNums.has(q.number)) {
            flaggedBatch.push({
              number: q.number,
              unit: q.unit,
              chapter: q.chapter,
              type: q.type,
              marks: q.marks,
              detectedIssues: reasonsByNum.get(q.number) || "",
              questionText: q.questionText,
              options: q.options || [],
              correctAnswer: q.correctAnswer,
              stepByStepSolution: q.stepByStepSolution,
              orQuestion: q.orQuestion || null,
            });
          }
        }
      }
      try {
        const fixItems = await auditBatchBrowser({
          apiKey,
          auditModel,
          exam: paper.exam || "",
          subject: paper.subject || "",
          appearingYear,
          batch: flaggedBatch,
        });
        const fixMap = new Map();
        for (const it of fixItems) {
          if (it && it.number !== undefined && it.number !== null) fixMap.set(it.number, it);
        }
        patchedCount += applyAuditItemsBrowser(paper, fixMap);
        enforceMcqConsistency(paper);
        remaining = findIntegrityIssuesBrowser(paper);
      } catch (_) {
        break;
      }
    }

    const qa = computeQualityReportBrowser(paper);
    paper.practiceDisclaimer = "PRACTICE SAMPLE PAPER (AI-GENERATED RESEARCH MATERIAL — NOT AN OFFICIAL EXAMINATION PAPER)";
    paper.answerKeyTitle =
      paper.sourceOrigin === "official_board_sqp"
        ? `OFFICIAL MARKING SCHEME & SOLUTIONS (${paper.qpCode || paper.setLabel || "SET-A"})`
        : `SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS (${paper.qpCode || paper.setLabel || "SET-A"})`;
    paper.qualityReport = qa;
    paper.auditMeta = {
      verified: batchesOk === batches.length && criticOk && qa.ready,
      criticVerified: criticOk,
      auditedBatches: batchesOk,
      totalBatches: batches.length,
      patchedCount,
      remainingIssues: remaining,
      qualityScore: qa.score,
    };
    return paper;
  }

  function computeQualityReportBrowser(paper) {
    const issues = findIntegrityIssuesBrowser(paper);
    const crit = [];
    const warns = [];
    issues.forEach((it) => {
      (it.reasons || []).forEach((r) => crit.push(`Q${it.number}: ${r}`));
    });
    const allQs = [];
    (paper?.sections || []).forEach((sec) => {
      (sec?.questions || []).forEach((q) => {
        allQs.push(q);
        const fv = `${q.questionText || ""} ${q.correctAnswer || ""} ${q.stepByStepSolution || ""} ${(q.options || []).join(" ")}`;
        if (/[\u0900-\u097F]/.test(fv)) {
          crit.push(`Q${q.number}: Contains Devanagari Hindi characters — papers must be strictly English-only.`);
        }
      });
    });
    const nQs = Math.max(1, allQs.length);
    const deletedHits = crit.filter((c) => /deleted/i.test(c)).length;
    const ambigHits = crit.filter((c) => /projection|replacement|diagram|ambiguous/i.test(c)).length;

    // Intra-paper redundancy scan
    const redundancies = [];
    const toks = (s) =>
      new Set(
        String(s || "")
          .toLowerCase()
          .split(/[^a-z0-9]+/)
          .filter((w) => w.length > 2 && !["the", "and", "for", "that", "find", "show", "let", "given"].includes(w))
      );
    for (let i = 0; i < allQs.length; i += 1) {
      const ti = toks(allQs[i].questionText);
      for (let j = i + 1; j < allQs.length; j += 1) {
        const tj = toks(allQs[j].questionText);
        let inter = 0;
        ti.forEach((w) => {
          if (tj.has(w)) inter += 1;
        });
        const union = ti.size + tj.size - inter;
        const sim = union ? inter / union : 0;
        const sameRel =
          /relation/i.test(allQs[i].questionText || "") &&
          /relation/i.test(allQs[j].questionText || "") &&
          sim >= 0.35;
        if (sim >= 0.65 || sameRel) {
          const msg = `Q${allQs[i].number} and Q${allQs[j].number} overlap heavily (${sim.toFixed(2)})`;
          redundancies.push({ q1: allQs[i].number, q2: allQs[j].number, similarity: Number(sim.toFixed(3)), reason: msg });
          crit.push(msg);
        }
      }
    }

    // Check CBSE 12th Maths specific Q19-Q20 Assertion-Reason & OR choice minimum counts in browser mode
    const exLow = String(paper?.exam || "").toLowerCase();
    const subLow = String(paper?.subject || "").toLowerCase();
    const orCnt = allQs.filter((q) => q?.orQuestion?.questionText).length;
    if (exLow.includes("12th cbse") && subLow.includes("math") && allQs.length === 38) {
      [19, 20].forEach((n) => {
        const q = allQs.find((x) => Number(x.number) === n);
        if (!q || !/Assertion\s*(?:\(\s*A\s*\))?\s*:/i.test(q.questionText || "")) {
          crit.push(`Q${n} must be an Assertion-Reason question (not an ordinary MCQ).`);
        }
      });
      if (orCnt < 7) {
        crit.push(`Missing mandatory internal OR choices (found ${orCnt}, CBSE 12 Maths requires at least 7–9 across Sections B–E).`);
      }
    }

    const patScore = Math.max(0, 15 - crit.filter((c) => /Assertion-Reason|internal OR/i.test(c)).length * 4);
    const sylScore = Math.max(0, 15 - deletedHits * 6);
    const pyqScore = 10; // Browser mode cannot verify against local SQLite archive
    const mathScore = Math.max(0, 20 - crit.filter((c) => /MCQ|answer|missing/i.test(c)).length * 4);
    const divScore = Math.max(0, 10 - redundancies.length * 4 - ambigHits * 3);
    const akScore = Math.max(0, 10 - (allQs.filter((q) => !q.correctAnswer || !q.stepByStepSolution).length * 4));
    const pdfScore = 10;
    const score = Number((patScore + sylScore + pyqScore + mathScore + divScore + akScore + pdfScore).toFixed(1));
    if (nQs > 0) warns.push("Browser-mode QA cannot run server SymPy symbolic checks or local SQLite PYQ archive matching.");

    const ev = analyzeEvidenceBrowser({ examName: paper?.exam || "", subject: paper?.subject || "" });
    return {
      score,
      maxScore: 100,
      ready: crit.length === 0,
      statusLabel: crit.length === 0 ? "READY FOR EXPORT" : "BLOCKED — FIX CRITICAL ERRORS",
      breakdown: {
        patternCompliance: { score: patScore, max: 15 },
        syllabusAndCoverage: { score: sylScore, max: 15 },
        pyqAuthenticity: { score: pyqScore, max: 20 },
        mathPhysicsAccuracy: { score: mathScore, max: 20 },
        diversityAndQuality: { score: divScore, max: 10 },
        answerKeyAccuracy: { score: akScore, max: 10 },
        pdfPresentation: { score: pdfScore, max: 10 },
      },
      internalVerificationReport: {
        totalPyqPapersUploaded: ev.verifiedPaperCount || 0,
        excludedNonBoardRecords: ev.windowInfo?.excludedNonBoardCount || 0,
        totalQuestionsExtracted: ev.verifiedQuestionCount || 0,
        averageOcrConfidence: ev.ocrSummary?.averageOcrConfidence || 0,
        questionsWithVerifiedSources: 0,
        unverifiedQuestions: allQs.length,
        exactDuplicatesDetected: {
          historicalClusters: (ev.exactDuplicateClusters || []).length,
          intraPaperOverlaps: redundancies.length,
        },
        conceptualSimilaritiesDetected: (ev.conceptualClusters || []).length,
        missingYears: ev.windowInfo?.missingYears || [],
        windowYears: ev.windowInfo?.windowYears || 15,
        chapterWisePyqDistribution: ev.chapterDistribution || [],
        frequencyAnalysis: ev.questionRepetitionIndex || [],
        answerValidationSummary: { verified: 0, manualReview: allQs.length, failed: crit.length, sympyAvailable: false },
      },
      criticalErrors: crit,
      warnings: warns,
      redundancies,
    };
  }

  async function verifyPapersBundleBrowser({ apiKey, model, papers, appearingYear, force = false }) {
    const out = papers.map((p) => structuredClone(p));
    const toVerify = [];
    out.forEach((p, idx) => {
      enforceMcqConsistency(p);
      const issues = findIntegrityIssuesBrowser(p);
      const alreadyOk = Boolean(p?.auditMeta?.verified) && issues.length === 0;
      if (force || !alreadyOk) toVerify.push({ idx, p });
    });

    for (let i = 0; i < toVerify.length; i += 2) {
      const slice = toVerify.slice(i, i + 2);
      await Promise.all(
        slice.map(async ({ idx, p }) => {
          out[idx] = await auditAndRepairPaperBrowser({
            apiKey,
            model,
            paper: p,
            appearingYear: p.appearingYear || appearingYear,
          });
        })
      );
    }
    return out;
  }

  function extractPngBytesAndEmusBrowser(qObj) {
    if (!qObj || typeof qObj !== "object") return null;
    const raw = String(qObj.diagramPng || qObj.diagramImage || "").trim();
    if (!raw.startsWith("data:image/png;base64,")) return null;
    try {
      const bin = atob(raw.split(",", 2)[1]);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i += 1) bytes[i] = bin.charCodeAt(i);
      if (bytes.length < 24 || bytes[0] !== 0x89 || bytes[1] !== 0x50) return null;
      const dv = new DataView(bytes.buffer);
      const wPx = dv.getUint32(16, false);
      const hPx = dv.getUint32(20, false);
      if (!wPx || !hPx) return null;
      let cx = Math.min(3657600, wPx * 9525);
      let cy = Math.max(250000, Math.round(cx * (hPx / wPx)));
      if (cy > 2900000) {
        cx = Math.round(cx * (2900000 / cy));
        cy = 2900000;
      }
      return { bytes, cx, cy };
    } catch (_) {
      return null;
    }
  }

  function docxDrawingParagraphBrowser(relId, picId, cx, cy) {
    return (
      '<w:p><w:pPr><w:spacing w:before="40" w:after="80"/><w:jc w:val="center"/></w:pPr>' +
      '<w:r><w:drawing>' +
      '<wp:inline distT="0" distB="0" distL="0" distR="0" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">' +
      `<wp:extent cx="${cx}" cy="${cy}"/><wp:docPr id="${picId}" name="Diagram ${picId}"/>` +
      '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">' +
      '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">' +
      `<pic:nvPicPr><pic:cNvPr id="${picId}" name="diagram_${picId}.png"/><pic:cNvPicPr/></pic:nvPicPr>` +
      `<pic:blipFill><a:blip r:embed="${relId}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>` +
      `<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="${cx}" cy="${cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>` +
      '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
    );
  }

  function buildDocxBlobBrowser(papers, includeSolutions = true) {
    const paras = [];
    const mediaEntries = [];
    const maybeAppendDiagram = (qObj) => {
      const dec = extractPngBytesAndEmusBrowser(qObj);
      if (dec) {
        const idx = mediaEntries.length + 1;
        const relId = `rIdImg${idx}`;
        mediaEntries.push({ target: `media/image${idx}.png`, content: dec.bytes });
        paras.push(docxDrawingParagraphBrowser(relId, idx, dec.cx, dec.cy));
        return;
      }
      if (qObj?.diagramDescription) paras.push(docxP(`[Diagram: ${qObj.diagramDescription}]`, { italic: true, align: "center", sizeHalfPts: 18, spaceAfter: 60 }));
    };
    papers.forEach((rawPaper, pIdx) => {
      const paper = normalizePaperMath(structuredClone(rawPaper));
      if (pIdx > 0) paras.push(docxP("", { pageBreakBefore: true, spaceAfter: 0 }));
      const exam = paper.exam || "Board Examination";
      const subject = paper.subject || "";
      const appearing = paper.appearingYear || "";
      const setCode = paper.qpCode || paper.setLabel || "SET-A";
      const duration = paper.durationMinutes || 180;
      const maxMarks = paper.maxMarks || 70;
      const title = paper.paperTitle || `${exam} Sample Paper — ${subject}`;

      paras.push(docxP(`SAMPLE QUESTION PAPER (${appearing})`.trim(), { bold: true, align: "center", sizeHalfPts: 26, spaceAfter: 40 }));
      paras.push(docxP(`${exam.toUpperCase()} — ${subject.toUpperCase()}`, { bold: true, align: "center", sizeHalfPts: 28, spaceAfter: 40 }));
      paras.push(docxP(title, { italic: true, align: "center", sizeHalfPts: 20, spaceAfter: 80 }));
      paras.push(docxP(`Roll No.: _____________________          QP / Set Code: ${setCode}`, { bold: true, align: "center", sizeHalfPts: 20, spaceAfter: 60 }));
      paras.push(
        docxP(`Time Allowed: ${duration} Minutes (${Number((duration / 60).toFixed(1))} Hours)          Maximum Marks: ${maxMarks}`, {
          bold: true,
          align: "center",
          sizeHalfPts: 22,
          spaceAfter: 140,
          borderBottom: true,
        })
      );

      const insts = paper.generalInstructions || [];
      if (insts.length) {
        paras.push(docxP("General Instructions:", { bold: true, sizeHalfPts: 22, spaceBefore: 80, spaceAfter: 60 }));
        insts.forEach((inst, i) => paras.push(docxP(`${i + 1}. ${inst}`, { sizeHalfPts: 20, spaceAfter: 60 })));
      }

      for (const sec of paper.sections || []) {
        paras.push(docxP((sec.sectionName || "Section").toUpperCase(), { bold: true, align: "center", sizeHalfPts: 24, spaceBefore: 180, spaceAfter: 40, borderBottom: true }));
        if (sec.description) paras.push(docxP(sec.description, { italic: true, align: "center", sizeHalfPts: 20, spaceAfter: 100 }));
        for (const q of sec.questions || []) {
          const mTag = q.marks !== undefined ? `  [${q.marks} Mark${String(q.marks) === "1" ? "" : "s"}]` : "";
          paras.push(docxP(`Q${q.number}. ${q.questionText || ""}${mTag}`, { sizeHalfPts: 22, spaceBefore: 80, spaceAfter: 60 }));
          maybeAppendDiagram(q);
          (q.options || []).forEach((opt, i) => {
            const cleanOpt = String(opt || "").replace(/^(?:\(?[A-Da-d][).:\-]\s*)+/, "").trim() || opt;
            paras.push(docxP(`    (${String.fromCharCode(65 + i)}) ${cleanOpt}`, { sizeHalfPts: 21, spaceAfter: 40 }));
          });
          if (q.orQuestion?.questionText) {
            paras.push(docxP("OR", { bold: true, align: "center", sizeHalfPts: 20, spaceBefore: 40, spaceAfter: 40 }));
            paras.push(docxP(`    ${q.orQuestion.questionText}${mTag}`, { sizeHalfPts: 22, spaceAfter: 80 }));
            maybeAppendDiagram(q.orQuestion);
          }
        }
      }

      if (includeSolutions) {
        const akHeading =
          paper.sourceOrigin === "official_board_sqp"
            ? `OFFICIAL MARKING SCHEME & SOLUTIONS — ${setCode}`
            : `SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS — ${setCode}`;
        paras.push(
          docxP(akHeading, {
            bold: true,
            align: "center",
            sizeHalfPts: 26,
            spaceAfter: 80,
            borderBottom: true,
            pageBreakBefore: true,
          })
        );
        for (const sec of paper.sections || []) {
          paras.push(docxP(sec.sectionName || "Section", { bold: true, sizeHalfPts: 22, spaceBefore: 120, spaceAfter: 60 }));
          for (const q of sec.questions || []) {
            paras.push(docxP(`Q${q.number}. Answer: ${q.correctAnswer || ""}`, { bold: true, sizeHalfPts: 21, spaceBefore: 60, spaceAfter: 30 }));
            if (q.stepByStepSolution) paras.push(docxP(`Marking Scheme / Steps: ${q.stepByStepSolution}`, { sizeHalfPts: 20, spaceAfter: 70 }));
            if (q.orQuestion?.correctAnswer || q.orQuestion?.stepByStepSolution) {
              paras.push(docxP(`Q${q.number} (OR) Answer: ${q.orQuestion.correctAnswer || ""}`, { bold: true, sizeHalfPts: 21, spaceAfter: 30 }));
              if (q.orQuestion.stepByStepSolution) {
                paras.push(docxP(`Marking Scheme / Steps: ${q.orQuestion.stepByStepSolution}`, { sizeHalfPts: 20, spaceAfter: 70 }));
              }
            }
          }
        }
      }
    });

    const documentXml =
      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
      '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>' +
      paras.join("") +
      '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>' +
      "</w:body></w:document>";

    const relsExtra = mediaEntries
      .map((m, idx) => `<Relationship Id="rIdImg${idx + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="${m.target}"/>`)
      .join("");

    return buildStoredZipBlob([
      {
        name: "[Content_Types].xml",
        content:
          '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>',
      },
      {
        name: "_rels/.rels",
        content:
          '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
      },
      {
        name: "word/_rels/document.xml.rels",
        content:
          `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>${relsExtra}</Relationships>`,
      },
      {
        name: "word/styles.xml",
        content:
          '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="100" w:line="260" w:lineRule="auto"/></w:pPr></w:style></w:styles>',
      },
      ...mediaEntries.map((m) => ({ name: `word/${m.target}`, content: m.content })),
      { name: "word/document.xml", content: documentXml },
    ]);
  }

  async function generateSinglePaperBrowser(payload) {
    const res = await generateMultiplePapersBrowser({ ...payload, paperCount: 1 });
    return {
      paper: (res.papers || [])[0],
      syllabus: res.syllabus,
      grounding: res.grounding,
      model: res.model,
    };
  }

  const BROWSER_PYQ_STORAGE_KEY = "exampoint_pyq_bank_v1";
  const DEVANAGARI_RE = /[\u0900-\u097F]/;

  function loadBrowserPyqBank() {
    try {
      const parsed = JSON.parse(localStorage.getItem(BROWSER_PYQ_STORAGE_KEY) || "{}");
      return {
        nextId: Number(parsed.nextId || 1),
        questions: Array.isArray(parsed.questions) ? parsed.questions : [],
        ingestJobs: Array.isArray(parsed.ingestJobs) ? parsed.ingestJobs : [],
      };
    } catch (_) {
      return { nextId: 1, questions: [], ingestJobs: [] };
    }
  }

  function saveBrowserPyqBank(db) {
    try {
      localStorage.setItem(BROWSER_PYQ_STORAGE_KEY, JSON.stringify(db));
    } catch (_) {
      // Recover gracefully from localStorage quota exhaustion by compacting heavy raster thumbnails on older records
      try {
        for (let i = (db.questions || []).length - 1; i >= 0; i -= 1) {
          if (db.questions[i].diagramImage) db.questions[i].diagramImage = "";
          if (i % 10 === 0) {
            try {
              localStorage.setItem(BROWSER_PYQ_STORAGE_KEY, JSON.stringify(db));
              return;
            } catch (_) {}
          }
        }
        localStorage.setItem(BROWSER_PYQ_STORAGE_KEY, JSON.stringify(db));
      } catch (_) {}
    }
  }

  function encodeMathOperatorsBrowser(text) {
    const ops = [
      ["+", "P"], ["-", "M"], ["=", "E"], ["<", "L"], [">", "G"], ["/", "D"], ["^", "U"],
      ["×", "X"], ["÷", "V"], ["∫", "I"], ["√", "R"], ["±", "B"], ["≤", "Q"], ["≥", "J"],
      ["≠", "N"], ["π", "PI"], ["θ", "TH"], ["α", "AL"], ["β", "BE"], ["γ", "GA"], ["Δ", "DL"],
      ["ω", "OM"], ["Ω", "OHM"], ["μ", "MU"], ["λ", "LA"], ["²", "S2"], ["³", "S3"],
    ];
    let s = String(text || "");
    for (const [sym, tok] of ops) s = s.split(sym).join(`_${tok}_`);
    return s;
  }

  function fingerprintTextBrowser(text) {
    return encodeMathOperatorsBrowser(normalizeMathText(String(text || "")).toLowerCase())
      .replace(/[^a-z0-9_]+/g, "")
      .slice(0, 120);
  }

  function auditBilingualEnglishOnlyBrowser(rawItem) {
    const item = { ...(rawItem || {}) };
    const stripPureHindiLines = (txt) => {
      const lines = String(txt || "").split(/\r?\n/);
      let stripped = 0;
      const kept = lines.filter((ln) => {
        const s = ln.trim();
        if (DEVANAGARI_RE.test(s) && !/[A-Za-z]{2,}/.test(s)) {
          stripped += 1;
          return false;
        }
        return true;
      });
      return { text: normalizeMathText(kept.join("\n")).trim(), stripped };
    };

    const qRes = stripPureHindiLines(item.questionText || "");
    let strippedTotal = qRes.stripped + Number(item.hindiCounterpartsExcluded || 0);
    const cleanOpts = (item.options || []).map((o) => {
      const r = stripPureHindiLines(o);
      strippedTotal += r.stripped;
      return r.text;
    }).filter(Boolean);
    const ansRes = stripPureHindiLines(item.verifiedAnswer || "");
    const solRes = stripPureHindiLines(item.solutionText || "");

    const reasons = [];
    if (item.englishMissingOrUnreadable) {
      reasons.push("Original English text flagged missing or unreadable — manual review required (never guessed/translated).");
    }
    const remainingHindi =
      DEVANAGARI_RE.test(qRes.text) ||
      cleanOpts.some((o) => DEVANAGARI_RE.test(o)) ||
      DEVANAGARI_RE.test(ansRes.text) ||
      DEVANAGARI_RE.test(solRes.text);
    if (remainingHindi) {
      reasons.push("Devanagari Hindi characters remain inline inside extracted text — requires manual cleanup.");
    }
    const latinCount = (qRes.text.match(/[A-Za-z]/g) || []).length;
    if (latinCount < 8) {
      reasons.push("Insufficient readable English text extracted (<8 Latin letters) — flagged for manual review.");
    }
    const conf = Math.max(0, Math.min(1, Number(item.extractionConfidence ?? 0.9)));
    if (conf < 0.72) {
      reasons.push(`Low extraction confidence (${conf.toFixed(2)}) — flagged for manual verification.`);
    }
    if (item.flagReason) reasons.push(String(item.flagReason));

    const needsManualReview = reasons.length > 0;
    const status = needsManualReview ? "flagged_uncertain" : (item.verificationStatus || "pending_review");
    return {
      ...item,
      questionText: qRes.text || item.questionText || "",
      options: cleanOpts,
      verifiedAnswer: ansRes.text,
      solutionText: solRes.text,
      extractionConfidence: Number(conf.toFixed(3)),
      hindiLinesStripped: strippedTotal,
      containsRemainingHindi: remainingHindi,
      needsManualReview,
      verificationStatus: status,
      reviewReason: [...new Set(reasons)].join(" | "),
    };
  }

  async function previewBilingualExtractionBrowser(payload) {
    if (!payload?.apiKey) {
      throw new Error("Add your Google Nematron API key in API Settings to extract PDF/image/text PYQs in browser mode.");
    }
    const filename = String(payload.filename || "Uploaded_PYQ").trim();
    const examName = String(payload.examName || "12th CBSE").trim();
    const subject = String(payload.subject || "Mathematics").trim();
    const pageFilter = String(payload.pageNumbers || "").trim();
    const plainText = String(payload.plainText || "").trim();
    const rawB64 = String(payload.fileBase64 || "").trim();
    let mimeType = String(payload.mimeType || "").trim();
    let b64Data = "";
    if (rawB64) {
      const m = rawB64.match(/^data:([^;]+);base64,(.*)$/s);
      if (m) {
        mimeType = mimeType || m[1];
        b64Data = m[2];
      } else {
        b64Data = rawB64;
      }
    }
    const renderedPages = Array.isArray(payload.renderedPages) ? payload.renderedPages : [];
    if (!plainText && !b64Data && !renderedPages.length) {
      throw new Error("Please select a PDF/image file or paste text first.");
    }
    const sysInst =
      "You are an academic document archivist processing BILINGUAL Hindi+English Indian board examination papers. " +
      "STRICT ENGLISH-ONLY MANDATE: Detect Hindi and English versions regardless of page layout. Retain ONLY the verbatim ORIGINAL ENGLISH wording exactly as printed. " +
      "COMPLETELY EXCLUDE ALL Hindi/Devanagari text. NEVER translate, paraphrase, rewrite, or extract Hindi counterparts separately! " +
      "PRESERVE MATH, UNITS & STRUCTURE: Keep equations, vectors, superscripts/subscripts, units, Assertion (A)+Reason (R), Case Study passages + all subparts inside one item, and record the printed `sectionLabel` (e.g. 'Section A'). " +
      "NO-SPLITTING RULE: Emit EXACTLY ONE JSON question item per main printed question number (Q1, Q2, ..., QN). Attach any internal 'OR' option separated by '[OR]', and NEVER emit section headings/instructions as separate questions. " +
      "TABLES & DIAGRAMS: Extract printed tables verbatim as GitHub-Flavored Markdown in `tableMarkdown`. PRESERVE ORIGINAL DIAGRAMS (DO NOT RECREATE WITH AI): For figures/circuits/graphs/tables, set hasDiagramOrTable: true, output bounding box diagramBBox: [ymin, xmin, ymax, xmax] (0-1000) enclosing ALL labels, arrows, axes ticks, terminals, and captions without cutting edges or swapping bboxes across questions, set diagramDescription, set svgDiagram: null when page image exists, plus `secondaryDiagrams: [{label, bbox, description}]` and `optionDiagrams: [{label, bbox}]`. " +
      "MULTI-PAGE CONTINUATIONS: Set `continuesFromPreviousPage: true` or `continuesToNextPage: true` when a question spans pages cleanly. If English text is missing/unreadable, set englishMissingOrUnreadable: true and flagReason. Respond ONLY with valid JSON.";

    const pageNote = pageFilter ? `Focus specifically on representative page(s): ${pageFilter}.` : "Extract all visible questions page-by-page.";
    const prompt = `Perform Bilingual Hindi+English -> ENGLISH-ONLY extraction for ${examName} ${subject} (${filename}).
${pageNote}
For EVERY question with a diagram/graph/circuit/table on the page image, include diagramBBox: [ymin, xmin, ymax, xmax] (0-1000), diagramDescription, tableMarkdown (for tables), secondaryDiagrams, optionDiagrams, and optionally clean svgDiagram.
Return ONLY valid JSON:
{
  "totalPages": ${Math.max(1, renderedPages.length || 1)},
  "pages": [
    {
      "pageNumber": 1,
      "originalExcerpt": "concise header/preview snippet showing bilingual layout detected on this page",
      "hasDevanagariOnOriginalPage": true,
      "questions": [
        {
          "originalQNo": "Q1",
          "sectionLabel": "Section A",
          "questionText": "verbatim ENGLISH wording only (NO Hindi characters; keep equations, units, subparts, diagram labels/descriptions)",
          "chapter": "best matching prescribed chapter",
          "topic": "specific concept/topic",
          "marks": 1,
          "questionType": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer",
          "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."],
          "tableMarkdown": "",
          "verifiedAnswer": "only if printed in document else ''",
          "extractionConfidence": 0.95,
          "sourceBBox": [ymin, xmin, ymax, xmax],
          "hasDiagramOrTable": false,
          "diagramBBox": [ymin, xmin, ymax, xmax],
          "diagramDescription": "",
          "secondaryDiagrams": [],
          "optionDiagrams": [],
          "svgDiagram": null,
          "continuesFromPreviousPage": false,
          "continuesToNextPage": false,
          "englishMissingOrUnreadable": false,
          "flagReason": "",
          "hindiCounterpartsExcluded": 1,
          "pageRef": "Page 1"
        }
      ]
    }
  ]
}
${plainText ? `\nDocument Excerpt:\n${plainText.slice(0, 22000)}` : ""}`;

    async function runPageBatchBrowser(batchPagesSlice) {
      const pageNumsStr = batchPagesSlice.map((rp) => rp.pageNumber).join(", ");
      const batchBlocks = batchPagesSlice
        .map((rp) =>
          rp.imageDataUrl
            ? `--- PAGE ${rp.pageNumber} (HYBRID IMAGE ATTACHED${rp.text ? " + TEXT" : ""}) ---${rp.text ? `\n${String(rp.text).slice(0, 15000)}` : ""}`
            : `--- PAGE ${rp.pageNumber} TEXT ---\n${String(rp.text || "").slice(0, 15000)}`
        )
        .join("\n");
      const batchPrompt = `Perform Bilingual Hindi+English -> ENGLISH-ONLY extraction for ${examName} ${subject} (${filename}).
Extract strictly for requested pageNumber(s): [${pageNumsStr}].
NO-SPLITTING RULE: Emit EXACTLY ONE JSON question item per main printed question number (Q1, Q2, ..., QN). Put current section header in sectionLabel; keep sub-parts (a)/(b)/(c) or (i)/(ii)/(iii) inside ONE questionText; keep internal OR choices inside the same item separated by '[OR]'; NEVER repeat Hindi translations or emit instructions/headers as questions.
CRITICAL COMPLETENESS RULE: Include a JSON entry inside "pages" for EVERY requested pageNumber ([${pageNumsStr}]). If a page is blank or instructions-only, set "questions": [] and "noQuestionsReason".
For EVERY question with a diagram/graph/circuit/table on a page image, include diagramBBox: [ymin, xmin, ymax, xmax] (0-1000), diagramDescription, tableMarkdown (for tables), secondaryDiagrams, optionDiagrams, and optionally clean svgDiagram.
Return ONLY valid JSON matching schema:
{
  "pages": [
    {
      "pageNumber": ${batchPagesSlice[0]?.pageNumber || 1},
      "noQuestionsReason": "",
      "originalExcerpt": "concise header/preview snippet",
      "hasDevanagariOnOriginalPage": true,
      "questions": [
        {
          "originalQNo": "Q1",
          "sectionLabel": "Section A",
          "questionText": "verbatim ENGLISH wording only (NO Hindi characters; keep equations, units, subparts, diagram labels/descriptions)",
          "chapter": "best matching prescribed chapter",
          "topic": "specific concept/topic",
          "marks": 1,
          "questionType": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer",
          "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."],
          "tableMarkdown": "",
          "verifiedAnswer": "",
          "extractionConfidence": 0.95,
          "sourceBBox": [ymin, xmin, ymax, xmax],
          "hasDiagramOrTable": false,
          "diagramBBox": [ymin, xmin, ymax, xmax],
          "diagramDescription": "",
          "secondaryDiagrams": [],
          "optionDiagrams": [],
          "svgDiagram": null,
          "continuesFromPreviousPage": false,
          "continuesToNextPage": false,
          "englishMissingOrUnreadable": false,
          "flagReason": "",
          "hindiCounterpartsExcluded": 1,
          "pageRef": "Page ${batchPagesSlice[0]?.pageNumber || 1}"
        }
      ]
    }
  ]
}
${batchBlocks}${plainText && !renderedPages.length ? `\nDocument Excerpt:\n${plainText.slice(0, 22000)}` : ""}`;

      const partsForBatch = batchPagesSlice
        .map((rp) => {
          const m = String(rp.imageDataUrl || "").match(/^data:([^;]+);base64,(.*)$/s);
          return m ? { inlineData: { mimeType: m[1], data: m[2] } } : null;
        })
        .filter(Boolean);
      const batchExtraParts = partsForBatch.length
        ? partsForBatch
        : (b64Data ? [{ inlineData: { mimeType: mimeType || "application/pdf", data: b64Data } }] : null);

      let parsedRes;
      let grounding;
      try {
        const res = await callNematronWithSearch({
          apiKey: payload.apiKey,
          model: payload.model || DEFAULT_MODEL,
          prompt: batchPrompt,
          systemInstruction: sysInst,
          temperature: 0.0,
          timeoutMs: 140000,
          useSearch: false,
          extraParts: batchExtraParts,
          stage: batchExtraParts?.length ? "ocr-vision" : "ocr",
        });
        parsedRes = res.parsed;
        grounding = res.grounding;
      } catch (err) {
        if (batchPagesSlice.length > 1 && /truncat|max_tokens|json|timeout|timed out/i.test(err.message || "")) {
          const mid = Math.max(1, Math.floor(batchPagesSlice.length / 2));
          const left = await runPageBatchBrowser(batchPagesSlice.slice(0, mid));
          const right = await runPageBatchBrowser(batchPagesSlice.slice(mid));
          return [...left, ...right];
        }
        throw err;
      }

      const returnedPages = Array.isArray(parsedRes?.pages)
        ? parsedRes.pages
        : [{ pageNumber: batchPagesSlice[0]?.pageNumber || 1, originalExcerpt: plainText.slice(0, 3500) || `[Multimodal OCR: ${filename}]`, hasDevanagariOnOriginalPage: true, questions: parsedRes?.questions || [] }];

      if (batchPagesSlice.length > 1 && (grounding?.truncated || returnedPages.length < batchPagesSlice.length)) {
        const mid = Math.max(1, Math.floor(batchPagesSlice.length / 2));
        const left = await runPageBatchBrowser(batchPagesSlice.slice(0, mid));
        const right = await runPageBatchBrowser(batchPagesSlice.slice(mid));
        return [...left, ...right];
      }
      return returnedPages;
    }

    const workUnits = renderedPages.length
      ? renderedPages
      : [{ pageNumber: 1, imageDataUrl: "", text: plainText }];
    const batchStep = Math.max(1, Math.min(Number(payload.batchSize || 3), 4));
    const pagesIn = [];
    for (let i = 0; i < workUnits.length; i += batchStep) {
      const chunk = workUnits.slice(i, i + batchStep);
      const chunkPages = await runPageBatchBrowser(chunk);
      pagesIn.push(...chunkPages);
    }

    async function cropNormalizedFromPageUrl(pageDataUrl, bbox) {
      if (!pageDataUrl || !Array.isArray(bbox) || bbox.length !== 4 || typeof document === "undefined") return "";
      let [y1, x1, y2, x2] = bbox.map((v) => Number(v));
      if (![y1, x1, y2, x2].every(Number.isFinite)) return "";
      const maxAbs = Math.max(Math.abs(y1), Math.abs(x1), Math.abs(y2), Math.abs(x2));
      if (maxAbs > 0 && maxAbs <= 1.05) {
        y1 *= 1000; x1 *= 1000; y2 *= 1000; x2 *= 1000;
      }
      const ymin = Math.max(0, Math.min(y1, y2));
      const ymax = Math.min(1000, Math.max(y1, y2));
      const xmin = Math.max(0, Math.min(x1, x2));
      const xmax = Math.min(1000, Math.max(x1, x2));
      if (ymax <= ymin + 4 || xmax <= xmin + 4) return "";
      try {
        const img = await new Promise((resolve, reject) => {
          const im = new Image();
          im.onload = () => resolve(im);
          im.onerror = reject;
          im.src = pageDataUrl;
        });
        const pad = 0.015;
        const nx0 = Math.max(0, xmin / 1000 - pad);
        const ny0 = Math.max(0, ymin / 1000 - pad);
        const nx1 = Math.min(1, xmax / 1000 + pad);
        const ny1 = Math.min(1, ymax / 1000 + pad);
        const sx = Math.round(nx0 * img.naturalWidth);
        const sy = Math.round(ny0 * img.naturalHeight);
        const sw = Math.max(16, Math.round((nx1 - nx0) * img.naturalWidth));
        const sh = Math.max(16, Math.round((ny1 - ny0) * img.naturalHeight));
        const canvas = document.createElement("canvas");
        canvas.width = sw;
        canvas.height = sh;
        const ctx = canvas.getContext("2d");
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, sw, sh);
        ctx.drawImage(img, sx, sy, sw, sh, 0, 0, sw, sh);
        const pngUrl = canvas.toDataURL("image/png");
        return pngUrl.length > 300000 ? canvas.toDataURL("image/jpeg", 0.90) : pngUrl;
      } catch (_) {
        return "";
      }
    }

    const pageImgMap = new Map(renderedPages.map((rp) => [Number(rp.pageNumber), rp.imageDataUrl]));
    const fallbackImgUrl = (!renderedPages.length && b64Data && (mimeType || "").startsWith("image/")) ? `data:${mimeType};base64,${b64Data}` : "";

    const previewPages = [];
    const allQuestions = [];
    let devRem = 0;
    let flaggedCnt = 0;
    let hindiExcluded = 0;

    const isBoilerplateNonQuestionBrowser = (qText, qNo = "") => {
      const s = String(qText || "").replace(/\s+/g, " ").trim();
      if (!s) return true;
      const alnum = s.replace(/[^a-zA-Z0-9]/g, "");
      const hasMath = /[=∫√²³^]|\\frac/.test(s);
      if (alnum.length < (hasMath ? 6 : 10)) return true;
      if (s.length < 220 && !hasMath && !s.includes("?")) {
        if (/^(?:general\s+instructions?|time\s+allowed|maximum\s+marks|this\s+question\s+paper\s+contains|section\s*[a-e]\b|p\.t\.o\.|all\s+questions\s+are\s+compulsory|use\s+of\s+calculators|read\s+the\s+following\s+instructions|note\s*:|for\s+visually\s+impaired)/i.test(s)) {
          return true;
        }
      }
      return false;
    };

    const canonicalQNoPartsBrowser = (oq) => {
      const s = String(oq || "").replace(/\s+/g, " ").trim();
      if (!s) return { base: "", sub: "", isOr: false };
      const isOr = /\bOR\b/i.test(s);
      const mb = s.match(/(?:Q\.?\s*|Question\s*)?(\d{1,3})\b/i);
      const base = mb ? mb[1] : "";
      const ms = s.match(/(?:\(([a-d]|[ivx]{1,4})\)|\.([a-d]))\s*$/i);
      const sub = ms ? String(ms[1] || ms[2] || "").toLowerCase() : "";
      return { base, sub, isOr };
    };

    const simScoresBrowser = (t1, t2) => {
      const stop = new Set(["the", "is", "of", "in", "and", "to", "for", "a", "an", "find", "what", "which", "on", "at", "by", "with"]);
      const tok = (t) => new Set((String(t || "").toLowerCase().match(/[a-z0-9]{2,}/g) || []).filter((w) => !stop.has(w)));
      const s1 = tok(t1);
      const s2 = tok(t2);
      if (!s1.size || !s2.size) return { jacc: 0, contain: 0 };
      let inter = 0;
      for (const w of s1) if (s2.has(w)) inter += 1;
      return {
        jacc: inter / Math.max(1, s1.size + s2.size - inter),
        contain: inter / Math.max(1, Math.min(s1.size, s2.size)),
      };
    };

    const dedupedAllQuestions = [];
    const byBaseNo = new Map();
    let filteredDupOrNoiseCount = 0;
    const perPageCleanMap = new Map();

    const NEEDS_DIAGRAM_RE = /\b(?:figure|fig\.?|circuit\s+diagram|circuit\s+shown|given\s+circuit|given\s+figure|shown\s+(?:in\s+the\s+)?(?:below|above|figure|diagram|graph)|adjacent\s+fig|following\s+(?:table|graph|figure)|ray\s+diagram|v-?i\s+graph|energy\s+level\s+diagram|plot\s+shown)\b/i;

    for (const pg of pagesIn) {
      const pNum = Number(pg.pageNumber || previewPages.length + 1);
      const pRef = `Page ${pNum}`;
      const pageImgPreview = pageImgMap.get(pNum) || fallbackImgUrl || "";
      const pgQs = Array.isArray(pg.questions) ? pg.questions : [];
      const auditedForPg = [];
      const seenBBoxes = [];
      const totalOnPg = Math.max(1, pgQs.length);
      for (let qIdx = 0; qIdx < pgQs.length; qIdx += 1) {
        const q = pgQs[qIdx];
        if (!q.needsManualReview && !DEVANAGARI_RE.test(q.questionText || "") && isBoilerplateNonQuestionBrowser(q.questionText, q.originalQNo)) {
          filteredDupOrNoiseCount += 1;
          continue;
        }
        let diagramImage = q.diagramImage || "";
        let flagReasonExtra = q.flagReason || "";
        let missingDiagFlag = Boolean(q.needsManualReview);
        const needsDiag = Boolean(q.hasDiagramOrTable || NEEDS_DIAGRAM_RE.test(q.questionText || ""));
        if (Array.isArray(q.diagramBBox) && q.diagramBBox.length === 4) {
          const nb = q.diagramBBox.map(Number);
          if (nb.every(Number.isFinite)) {
            const [y0, x0, y1, x1] = [Math.min(nb[0], nb[2]), Math.min(nb[1], nb[3]), Math.max(nb[0], nb[2]), Math.max(nb[1], nb[3])];
            const overlap = seenBBoxes.find((sb) => {
              if (sb.qno === (q.originalQNo || "")) return false;
              const ix = Math.max(0, Math.min(x1, sb.x1) - Math.max(x0, sb.x0));
              const iy = Math.max(0, Math.min(y1, sb.y1) - Math.max(y0, sb.y0));
              const inter = ix * iy;
              const union = Math.max(1, (x1 - x0) * (y1 - y0) + (sb.x1 - sb.x0) * (sb.y1 - sb.y0) - inter);
              return inter / union >= 0.70;
            });
            if (overlap) {
              missingDiagFlag = true;
              flagReasonExtra = `${flagReasonExtra ? `${flagReasonExtra} | ` : ""}Colliding diagram bbox across questions on Page ${pNum} — verify figure association.`;
            }
            seenBBoxes.push({ qno: q.originalQNo || "", y0, x0, y1, x1 });
          }
        }
        if (!diagramImage && pageImgPreview && Array.isArray(q.diagramBBox)) {
          diagramImage = await cropNormalizedFromPageUrl(pageImgPreview, q.diagramBBox);
        }
        if (!diagramImage && pageImgPreview && needsDiag && !String(q.tableMarkdown || "").trim()) {
          const bandH = Math.max(320, Math.round(920 / totalOnPg));
          const fy0 = Math.max(15, Math.min(975 - bandH, Math.round((qIdx / totalOnPg) * 860)));
          const fbBox = [fy0, 35, Math.min(985, fy0 + bandH), 965];
          diagramImage = await cropNormalizedFromPageUrl(pageImgPreview, fbBox);
          if (diagramImage) {
            missingDiagFlag = true;
            flagReasonExtra = `${flagReasonExtra ? `${flagReasonExtra} | ` : ""}Diagram bounding box missing or unreliable — retained original page crop for manual verification.`;
          }
        }
        const secondaryDiagrams = [];
        if (Array.isArray(q.secondaryDiagrams)) {
          for (let si = 0; si < q.secondaryDiagrams.length; si += 1) {
            const sd = q.secondaryDiagrams[si];
            const obj = sd && typeof sd === "object" && !Array.isArray(sd) ? { ...sd } : { label: `Fig ${si + 2}`, bbox: Array.isArray(sd) ? sd : null };
            if (!obj.image && pageImgPreview && Array.isArray(obj.bbox)) {
              obj.image = await cropNormalizedFromPageUrl(pageImgPreview, obj.bbox);
            }
            secondaryDiagrams.push(obj);
          }
        }
        const optionDiagrams = [];
        if (Array.isArray(q.optionDiagrams)) {
          for (let oi = 0; oi < q.optionDiagrams.length; oi += 1) {
            const od = q.optionDiagrams[oi];
            const obj = od && typeof od === "object" && !Array.isArray(od) ? { ...od } : { label: `(${String.fromCharCode(65 + (oi % 4))})`, bbox: Array.isArray(od) ? od : null };
            if (!obj.image && pageImgPreview && Array.isArray(obj.bbox)) {
              obj.image = await cropNormalizedFromPageUrl(pageImgPreview, obj.bbox);
            }
            optionDiagrams.push(obj);
          }
        }
        const cleanQ = auditBilingualEnglishOnlyBrowser({
          ...q,
          diagramImage,
          svgDiagram: diagramImage ? "" : (q.svgDiagram || ""),
          needsManualReview: missingDiagFlag,
          flagReason: flagReasonExtra,
          secondaryDiagrams,
          optionDiagrams,
          hasDiagramOrTable: Boolean(q.hasDiagramOrTable || diagramImage || q.svgDiagram || q.tableMarkdown || secondaryDiagrams.length || optionDiagrams.length),
          pageRef: q.pageRef || pRef,
          pageNumber: pNum,
          examName,
          subject,
          examYear: q.examYear || payload.examYear || null,
          academicSession: payload.academicSession || "",
          paperSetCode: q.paperSetCode || payload.paperSetCode || "",
          sourcePdf: filename,
        });
        const fpQ = fingerprintTextBrowser(cleanQ.questionText);
        const { base, sub, isOr } = canonicalQNoPartsBrowser(cleanQ.originalQNo);
        const secNorm = String(cleanQ.sectionLabel || "").toLowerCase().replace(/[^a-z0-9]/g, "");
        const baseKey = base ? `${secNorm}::${base}` : "";
        let matched = dedupedAllQuestions.find((ex) => ex._fp === fpQ)
          || (cleanQ.continuesFromPreviousPage && dedupedAllQuestions.length ? dedupedAllQuestions[dedupedAllQuestions.length - 1] : null)
          || (baseKey ? byBaseNo.get(baseKey) : null);
        if (!matched && !base) {
          matched = dedupedAllQuestions.find((ex) => {
            const { jacc, contain } = simScoresBrowser(cleanQ.questionText, ex.questionText);
            return jacc >= 0.70 || (contain >= 0.85 && Math.min(cleanQ.questionText.length, ex.questionText.length) >= 20);
          });
        }
        if (matched) {
          filteredDupOrNoiseCount += 1;
          const { jacc, contain } = simScoresBrowser(cleanQ.questionText, matched.questionText);
          if (fpQ === matched._fp || jacc >= 0.55 || contain >= 0.80) {
            if (cleanQ.questionText.length > matched.questionText.length + 15) {
              matched.questionText = cleanQ.questionText;
              matched._fp = fpQ;
            }
          } else if (isOr || /^\s*OR\b/i.test(cleanQ.questionText)) {
            if (!matched.questionText.includes("[OR]") && !matched.questionText.toLowerCase().includes(cleanQ.questionText.slice(0, 40).toLowerCase())) {
              matched.questionText = `${matched.questionText}\n[OR]\n${cleanQ.questionText}`;
            }
          } else if (cleanQ.continuesFromPreviousPage || sub || matched.questionText.length < 1200) {
            const tag = sub && !cleanQ.questionText.trim().startsWith("(") ? `(${sub}) ` : "";
            if (!matched.questionText.toLowerCase().includes(cleanQ.questionText.slice(0, 40).toLowerCase())) {
              matched.questionText = `${matched.questionText}\n${tag}${cleanQ.questionText}`;
            }
          }
          if (!matched.options?.length && cleanQ.options?.length) matched.options = cleanQ.options;
          if (!matched.tableMarkdown && cleanQ.tableMarkdown) {
            matched.tableMarkdown = cleanQ.tableMarkdown;
            matched.hasDiagramOrTable = true;
          }
          if (!matched.diagramImage && cleanQ.diagramImage) {
            matched.diagramImage = cleanQ.diagramImage;
            matched.hasDiagramOrTable = true;
          }
          if (!matched.secondaryDiagrams?.length && cleanQ.secondaryDiagrams?.length) {
            matched.secondaryDiagrams = cleanQ.secondaryDiagrams;
            matched.hasDiagramOrTable = true;
          }
          if (!matched.optionDiagrams?.length && cleanQ.optionDiagrams?.length) {
            matched.optionDiagrams = cleanQ.optionDiagrams;
            matched.hasDiagramOrTable = true;
          }
          continue;
        }
        cleanQ._fp = fpQ;
        dedupedAllQuestions.push(cleanQ);
        if (baseKey) byBaseNo.set(baseKey, cleanQ);
        if (cleanQ.containsRemainingHindi) devRem += 1;
        if (cleanQ.needsManualReview) flaggedCnt += 1;
        hindiExcluded += Number(cleanQ.hindiLinesStripped || 0);
        allQuestions.push(cleanQ);
        auditedForPg.push(cleanQ);
      }
      perPageCleanMap.set(pNum, auditedForPg);
      previewPages.push({
        pageNumber: pNum,
        pageRef: pRef,
        originalExcerpt: pg.originalExcerpt || (plainText ? plainText.slice(0, 3500) : `[Nematron Multimodal OCR processed Page ${pNum} of ${filename}]`),
        pageImagePreview: pageImgPreview,
        hasDevanagariOnOriginalPage: Boolean(pg.hasDevanagariOnOriginalPage ?? DEVANAGARI_RE.test(plainText)),
        extractedQuestions: auditedForPg,
      });
    }
    for (const q of allQuestions) delete q._fp;

    const effTotalPages = Number(payload.totalPages || renderedPages.length || previewPages.length || 1);
    const completedPg = Math.max(0, previewPages.length - flaggedCnt);
    let covPct = Number(((completedPg / Math.max(1, effTotalPages)) * 100).toFixed(1));
    if ((flaggedCnt > 0 || previewPages.length < effTotalPages) && covPct >= 100) covPct = 99.9;

    return {
      preview: {
        sourcePdf: filename,
        totalPages: effTotalPages,
        testedPageCount: previewPages.length,
        ocrUsed: Boolean(b64Data || renderedPages.some((rp) => rp.imageDataUrl)),
        extractedCount: allQuestions.length,
        flaggedCount: flaggedCnt,
        devanagariRemainingCount: devRem,
        hindiSegmentsExcluded: hindiExcluded,
        coverageSummary: {
          totalPages: effTotalPages,
          completedPages: completedPg,
          pendingPages: Math.max(0, effTotalPages - previewPages.length),
          failedPages: 0,
          needsReviewPages: flaggedCnt,
          coveragePercent: covPct,
        },
        previewPages,
        questions: allQuestions,
      },
    };
  }

  function listPyqBankBrowser({ examName = "", subject = "", statusFilter = "" } = {}) {
    const db = loadBrowserPyqBank();
    return db.questions.filter((q) => {
      if (examName && !String(q.examName || "").toLowerCase().includes(examName.toLowerCase())) return false;
      if (subject && !String(q.subject || "").toLowerCase().includes(subject.toLowerCase())) return false;
      if (statusFilter && q.verificationStatus !== statusFilter) return false;
      return true;
    });
  }

  function detectPaperCategoryBrowser(filename = "", headerText = "", explicitCategory = "") {
    const exp = String(explicitCategory || "").trim().toLowerCase();
    if (["main_board", "sample_paper", "compartment", "supplementary", "unofficial_coaching"].includes(exp)) return exp;
    const blob = ` ${filename} ${headerText.slice(0, 1200)} `.toLowerCase();
    if (/(?:^|[\s_\-.])(?:sample[\s_\-]*question[\s_\-]*paper|sample[\s_\-]*paper|sqp|model[\s_\-]*paper|pre[\s_\-]*board|mock[\s_\-]*test)(?:$|[\s_\-.])/.test(blob)) return "sample_paper";
    if (/(?:^|[\s_\-.])(?:compartment|comptt)(?:$|[\s_\-.])/.test(blob)) return "compartment";
    if (/(?:^|[\s_\-.])(?:supplementary|suppl)(?:$|[\s_\-.])/.test(blob)) return "supplementary";
    if (/(?:^|[\s_\-.])(?:allen|aakash|akash|pw|physics[\s_\-]*wallah|resonance|fiitjee|byju|vedantu|coaching|tuition)(?:$|[\s_\-.])/.test(blob)) return "unofficial_coaching";
    return "main_board";
  }

  function derivePatternTagBrowser(questionText = "", questionType = "", hasDiag = false) {
    const t = `${questionType} ${questionText}`.toLowerCase();
    if (t.includes("assertion")) return "Assertion-Reason";
    if (t.includes("case study") || t.includes("case-based")) return "Case-Based";
    if (hasDiag || /\b(?:figure|circuit diagram|ray diagram|graph shown|wheatstone|lcr)\b/.test(t)) return "Diagram / Circuit / Graph";
    if (/\b(?:derive|obtain an expression|deduce|state and prove|gauss.?s law)\b/.test(t)) return "Derivation / Theorem";
    if (/\b(?:calculate|find the value|evaluate|determine|compute)\b/.test(t) && /\d/.test(t)) return "Numerical Application";
    return "Conceptual Reasoning";
  }

  function analyzeEvidenceBrowser({ examName = "", subject = "", windowYears = 15, endYear = 2026 } = {}) {
    const winYrs = Math.max(3, Math.min(Number(windowYears || 15), 25));
    const winEnd = Number(endYear || 2026);
    const winStart = winEnd - winYrs + 1;

    const allActive = listPyqBankBrowser({ examName, subject }).filter((r) => r.verificationStatus !== "rejected");
    const excludedNonBoard = allActive.filter((r) => (r.paperCategory || "main_board") !== "main_board");
    const rows = allActive.filter(
      (r) =>
        (r.paperCategory || "main_board") === "main_board" &&
        (!r.examYear || (Number(r.examYear) >= winStart && Number(r.examYear) <= winEnd))
    );
    const flagged = rows.filter((r) => r.needsManualReview || r.verificationStatus === "flagged_uncertain");
    const verifiedClean = rows.filter((r) => r.verificationStatus === "verified");
    const avgOcrConf = rows.length
      ? Number((rows.reduce((s, r) => s + Number(r.extractionConfidence || 1), 0) / rows.length).toFixed(3))
      : 0;
    const paperKeys = new Set(rows.filter((r) => r.examYear).map((r) => `${r.examYear}::${r.paperSetCode || r.sourcePdf || "main"}`));
    const distinctYears = [...new Set(rows.map((r) => Number(r.examYear)).filter(Boolean))].sort((a, b) => a - b);
    const missingYears = [];
    for (let y = winStart; y <= winEnd; y += 1) {
      if (!distinctYears.includes(y)) missingYears.push(y);
    }
    const sourceDocuments = [...new Set(rows.map((r) => r.sourcePdf).filter(Boolean))].sort();
    const paperCount = paperKeys.size;
    const windowInfo = {
      windowYears: winYrs,
      startYear: winStart,
      endYear: winEnd,
      missingYears,
      excludedNonBoardCount: excludedNonBoard.length,
      excludedNonBoardDocuments: [...new Set(excludedNonBoard.map((r) => r.sourcePdf).filter(Boolean))].sort(),
    };
    const ocrSummary = {
      averageOcrConfidence: avgOcrConf,
      verifiedSourceCount: rows.filter((r) => r.sourcePdf && r.examYear).length,
      unverifiedCount: rows.length - verifiedClean.length,
      incompleteMetadataCount: rows.filter((r) => !r.examYear || !r.paperSetCode || !r.originalQNo).length,
    };

    if (rows.length < 3 || paperCount < 2) {
      return {
        sufficientData: false,
        status: "Insufficient historical data",
        verifiedQuestionCount: rows.length,
        approvedVerifiedCount: verifiedClean.length,
        flaggedReviewCount: flagged.length,
        verifiedPaperCount: paperCount,
        distinctYears,
        sourceDocuments,
        windowInfo,
        ocrSummary,
        calculationMethod: `Only MAIN BOARD papers inside ${winStart}–${winEnd} are counted (${excludedNonBoard.length} non-main-board excluded). Currently ${rows.length} question(s) across ${paperCount} paper(s).`,
        conceptFrequencies: [],
        chapterDistribution: [],
        topicDistribution: [],
        questionTypeDistribution: [],
        patternRepetitionSummary: [],
        exactDuplicateClusters: [],
        conceptualClusters: [],
        questionRepetitionIndex: [],
        variationClusters: [],
      };
    }

    const conceptYears = new Map();
    const chMap = new Map();
    const tpMap = new Map();
    const exMap = new Map();
    const conMap = new Map();
    const patMap = new Map();
    for (const r of rows) {
      const ck = r.topic || r.chapter || "Uncategorized";
      if (r.examYear) {
        if (!conceptYears.has(ck)) conceptYears.set(ck, new Set());
        conceptYears.get(ck).add(Number(r.examYear));
      }
      const ch = r.chapter || "General";
      if (!chMap.has(ch)) chMap.set(ch, { chapter: ch, questionCount: 0, totalMarks: 0, years: new Set() });
      const cr = chMap.get(ch);
      cr.questionCount += 1;
      cr.totalMarks += Number(r.marks || 1);
      if (r.examYear) cr.years.add(Number(r.examYear));

      const tp = `${ch}::${r.topic || "Core"}`;
      if (!tpMap.has(tp)) tpMap.set(tp, { chapter: ch, topic: r.topic || "Core", questionCount: 0, years: new Set() });
      const tr = tpMap.get(tp);
      tr.questionCount += 1;
      if (r.examYear) tr.years.add(Number(r.examYear));

      const ecid = r.exactClusterId || r.fingerprint;
      if (!exMap.has(ecid)) exMap.set(ecid, []);
      exMap.get(ecid).push(r);

      const ccid = r.conceptualClusterId || `${ch}::${r.topic || ecid}`;
      if (!conMap.has(ccid)) conMap.set(ccid, []);
      conMap.get(ccid).push(r);

      const pat = r.patternTag || derivePatternTagBrowser(r.questionText, r.questionType, r.hasDiagramOrTable);
      patMap.set(pat, (patMap.get(pat) || 0) + 1);
    }

    const exactDuplicateClusters = [...exMap.entries()]
      .filter(([, m]) => m.length > 1)
      .map(([clusterId, members]) => ({
        clusterId,
        category: "Exact repeated",
        canonicalQuestion: members[0].questionText.slice(0, 200),
        chapter: members[0].chapter,
        exactRepetitionCount: members.length,
        distinctYearsCount: new Set(members.map((m) => m.examYear).filter(Boolean)).size,
        years: [...new Set(members.map((m) => m.examYear).filter(Boolean))].sort(),
      }))
      .sort((a, b) => b.exactRepetitionCount - a.exactRepetitionCount);

    const conceptualClusters = [...conMap.entries()]
      .filter(([, m]) => m.length > 1 && new Set(m.map((x) => x.exactClusterId || x.fingerprint)).size > 1)
      .map(([clusterId, members]) => ({
        clusterId,
        category: "Conceptually repeated",
        concept: members[0].topic || members[0].chapter,
        chapter: members[0].chapter,
        conceptualRepetitionCount: members.length,
        distinctYearsCount: new Set(members.map((m) => m.examYear).filter(Boolean)).size,
        years: [...new Set(members.map((m) => m.examYear).filter(Boolean))].sort(),
      }))
      .sort((a, b) => b.conceptualRepetitionCount - a.conceptualRepetitionCount);

    const patternClusters = [...patMap.entries()]
      .map(([pattern, count]) => ({ pattern, count, matchCategory: "Pattern repetition" }))
      .filter((p) => p.count > 1);

    const summarizeBrowserCat = (members, matchCategory) => {
      const yrGroups = new Map();
      const refs = members.map((m) => {
        const y = m.examYear ? Number(m.examYear) : null;
        if (y) {
          if (!yrGroups.has(y)) yrGroups.set(y, []);
          yrGroups.get(y).push(m);
        }
        return {
          id: m.id,
          year: m.examYear,
          paperCode: m.paperCode || m.paperSetCode || "Code N/A",
          setNumber: m.setNumber || "",
          paperSetCode: m.paperSetCode || "Set N/A",
          qNo: m.originalQNo || "Q?",
          sourcePdf: m.sourcePdf || "Upload",
          pageRef: m.pageRef || (m.pageNumber ? `Page ${m.pageNumber}` : ""),
          matchCategory,
          matchingConfidence: matchCategory === "Exact repetition" ? 0.98 : 0.72,
          supportingEvidence: `${matchCategory} match in ${m.chapter || "subject"}`,
          label: `${m.examYear || "Year N/A"} - ${m.paperSetCode || m.sourcePdf || "Set N/A"} (${m.originalQNo || "Q?"})`,
        };
      });
      const orderedYears = [...yrGroups.keys()].sort((a, b) => a - b);
      const sameYearMultiSetYears = orderedYears.filter((y) => (yrGroups.get(y) || []).length > 1);
      return {
        matchCategory,
        totalPaperSetAppearances: members.length,
        totalDistinctYears: orderedYears.length,
        examinationYears: orderedYears,
        appearsAcrossDifferentYears: orderedYears.length > 1,
        sameYearMultiSetYears,
        originalQuestionNumbers: refs.map((x) => x.qNo),
        paperCodes: refs.map((x) => x.paperCode),
        setNumbers: refs.map((x) => x.setNumber),
        paperSetCodes: refs.map((x) => x.paperSetCode),
        sourcePdfs: refs.map((x) => x.sourcePdf),
        pageRefs: refs.map((x) => x.pageRef),
        matchingConfidence: refs.length ? refs[0].matchingConfidence : 0,
        supportingEvidence: { summary: `${matchCategory} across ${members.length} verified paper-set appearance(s)` },
        sourceReferences: refs,
      };
    };

    const questionRepetitionIndex = [...exMap.values()].map((exMembers) => {
      const r = exMembers[0];
      const ecid = r.exactClusterId || r.fingerprint;
      const ccid = r.conceptualClusterId || `${r.chapter || "General"}::${r.topic || ecid}`;
      const conMembers = (conMap.get(ccid) || []).filter((m) => (m.exactClusterId || m.fingerprint) !== ecid);
      const patTag = r.patternTag || derivePatternTagBrowser(r.questionText, r.questionType, r.hasDiagramOrTable);
      const exclIds = new Set([...exMembers, ...conMembers].map((m) => m.id));
      const patMembers = rows.filter((m) => !exclIds.has(m.id) && (m.patternTag || derivePatternTagBrowser(m.questionText, m.questionType, m.hasDiagramOrTable)) === patTag);

      const exCat = summarizeBrowserCat(exMembers, "Exact repetition");
      const conCat = summarizeBrowserCat(conMembers, "Conceptual repetition");
      const patCat = summarizeBrowserCat(patMembers, "Pattern repetition");
      const matchCategory = exMembers.length > 1 ? "Exact repetition" : (conMembers.length ? "Conceptual repetition" : (patMembers.length ? "Pattern repetition" : "Standalone historical PYQ"));
      const combinedYrs = [...new Set([...exMembers, ...conMembers].map((m) => Number(m.examYear)).filter(Boolean))].sort((a, b) => b - a);
      return {
        id: r.id,
        questionText: r.questionText,
        chapter: r.chapter,
        topic: r.topic,
        patternTag: patTag,
        matchCategory,
        exactRepetition: exCat,
        conceptualRepetition: conCat,
        patternRepetition: patCat,
        exactRepetitionCount: exCat.totalPaperSetAppearances,
        exactDistinctYearsCount: exCat.totalDistinctYears,
        conceptualRepetitionCount: conCat.totalPaperSetAppearances,
        conceptualDistinctYearsCount: conCat.totalDistinctYears,
        patternRepetitionCount: patCat.totalPaperSetAppearances,
        patternDistinctYearsCount: patCat.totalDistinctYears,
        distinctYearsCount: combinedYrs.length,
        appearedYears: exCat.examinationYears,
        sourceReferences: [...exCat.sourceReferences, ...conCat.sourceReferences],
        categoriesCombined: false,
      };
    }).sort((a, b) => (b.exactRepetitionCount > 1 ? b.exactRepetitionCount : 0) - (a.exactRepetitionCount > 1 ? a.exactRepetitionCount : 0) || b.conceptualRepetitionCount - a.conceptualRepetitionCount);

    const conceptFrequencies = [...conceptYears.entries()].map(([concept, yrSet]) => {
      const yearsList = [...yrSet].sort((a, b) => a - b);
      return {
        concept,
        yearsList,
        totalVerifiedAppearances: yearsList.length,
        frequencyPercent: Math.min(100, Number(((yearsList.length / Math.max(1, paperCount)) * 100).toFixed(1))),
        calculationNote: `${yearsList.length} verified year(s) across ${paperCount} main-board papers (${winStart}–${winEnd})`,
      };
    }).sort((a, b) => b.totalVerifiedAppearances - a.totalVerifiedAppearances);

    return {
      sufficientData: true,
      status: "Evidence Verified",
      verifiedQuestionCount: rows.length,
      approvedVerifiedCount: verifiedClean.length,
      flaggedReviewCount: flagged.length,
      verifiedPaperCount: paperCount,
      distinctYears,
      sourceDocuments,
      windowInfo,
      ocrSummary,
      calculationMethod: `Frequency % = (Verified distinct appearance years inside ${winStart}–${winEnd} / Total documented MAIN BOARD papers) × 100. Sample/compartment/coaching uploads are excluded; Exact and Conceptual repetitions are tracked separately.`,
      conceptFrequencies: conceptFrequencies.slice(0, 20),
      chapterDistribution: [...chMap.values()].map((c) => ({ ...c, yearsSeen: [...c.years].sort(), sharePercent: Number(((c.questionCount / rows.length) * 100).toFixed(1)) })),
      topicDistribution: [...tpMap.values()].map((t) => ({ ...t, yearsSeen: [...t.years].sort() })),
      patternRepetitionSummary: [...patMap.entries()].map(([pattern, count]) => ({ pattern, count, sharePercent: Number(((count / rows.length) * 100).toFixed(1)) })),
      patternClusters,
      exactDuplicateClusters,
      conceptualClusters,
      questionRepetitionIndex: questionRepetitionIndex.slice(0, 40),
      variationClusters: exactDuplicateClusters,
      categoriesCombined: false,
    };
  }

  function commitReviewedQuestionsBrowser({ questions = [], filename = "Uploaded_PYQ", examName = "12th CBSE", subject = "Mathematics", academicSession = "", examYear = null, paperSetCode = "", paperCategory = "", totalPages = 1, ocrUsed = false, approveClean = true } = {}) {
    const db = loadBrowserPyqBank();
    const effCat = detectPaperCategoryBrowser(filename, "", paperCategory);
    let inserted = 0;
    let duplicatesOrVariationsLinked = 0;
    let flaggedForReview = 0;
    for (const raw of questions) {
      const clean = auditBilingualEnglishOnlyBrowser(raw);
      const qsClean = String(clean.questionText || "").trim();
      const alnumLen = qsClean.replace(/[^a-zA-Z0-9]/g, "").length;
      if (!clean.needsManualReview && alnumLen < 6) continue;
      if (!clean.needsManualReview && qsClean.length < 220 && !/[=∫√²³^]|\\frac/.test(qsClean) && !qsClean.includes("?") &&
          /^(?:general\s+instructions?|time\s+allowed|maximum\s+marks|this\s+question\s+paper\s+contains|section\s*[a-e]\b|p\.t\.o\.|all\s+questions\s+are\s+compulsory)/i.test(qsClean)) {
        continue;
      }
      const fp = fingerprintTextBrowser(clean.questionText);
      const yr = clean.examYear || examYear || null;
      const sc = clean.paperSetCode || paperSetCode || "";
      const secNorm = String(clean.sectionLabel || "").toLowerCase().replace(/[^a-z0-9]/g, "");
      const mBase = String(clean.originalQNo || "").match(/(?:Q\.?\s*|Question\s*)?(\d{1,3})\b/i);
      const cBase = mBase ? mBase[1] : "";
      const dup = db.questions.find((x) => {
        if (x.fingerprint === fp && (x.examYear || null) === yr && (x.paperSetCode || "") === sc) return true;
        if (String(x.sourcePdf || "").trim() === String(clean.sourcePdf || filename).trim() &&
            String(x.examName || "").toLowerCase() === String(clean.examName || examName).toLowerCase() &&
            String(x.subject || "").toLowerCase() === String(clean.subject || subject).toLowerCase()) {
          if (x.fingerprint === fp) return true;
          const xSec = String(x.sectionLabel || "").toLowerCase().replace(/[^a-z0-9]/g, "");
          if (secNorm && xSec && secNorm !== xSec) return false;
          const xb = String(x.originalQNo || "").match(/(?:Q\.?\s*|Question\s*)?(\d{1,3})\b/i)?.[1] || "";
          if (cBase && xb && cBase === xb) return true;
        }
        return false;
      });
      if (dup) {
        if (clean.continuesFromPreviousPage && clean.questionText.length > 10 && !dup.questionText.includes(clean.questionText.slice(0, 35))) {
          dup.questionText = `${dup.questionText}\n${clean.questionText}`;
          dup.fingerprint = fingerprintTextBrowser(dup.questionText);
        }
        if (!dup.options?.length && clean.options?.length) dup.options = clean.options;
        if (!dup.tableMarkdown && clean.tableMarkdown) { dup.tableMarkdown = clean.tableMarkdown; dup.hasDiagramOrTable = true; }
        if (!dup.diagramImage && clean.diagramImage && String(clean.diagramImage).length <= 320000) { dup.diagramImage = clean.diagramImage; dup.hasDiagramOrTable = true; }
        if (!dup.secondaryDiagrams?.length && clean.secondaryDiagrams?.length) { dup.secondaryDiagrams = clean.secondaryDiagrams; dup.hasDiagramOrTable = true; }
        if (!dup.optionDiagrams?.length && clean.optionDiagrams?.length) { dup.optionDiagrams = clean.optionDiagrams; dup.hasDiagramOrTable = true; }
        duplicatesOrVariationsLinked += 1;
        continue;
      }
      const sameExact = db.questions.find((x) => x.fingerprint === fp && (x.paperCategory || "main_board") === "main_board");
      const sameConcept = sameExact ? null : db.questions.find((x) => (x.paperCategory || "main_board") === "main_board" && clean.chapter && clean.topic && String(x.chapter || "").toLowerCase() === clean.chapter.toLowerCase() && String(x.topic || "").toLowerCase() === clean.topic.toLowerCase());
      const exactClusterId = sameExact ? (sameExact.exactClusterId || sameExact.clusterId) : `ex_${fp.slice(0, 12)}`;
      const conceptualClusterId = sameConcept ? (sameConcept.conceptualClusterId || `${clean.chapter}::${clean.topic}`) : `${clean.chapter || "General"}::${clean.topic || exactClusterId}`;
      const clusterId = exactClusterId;
      if (sameExact || sameConcept) duplicatesOrVariationsLinked += 1;
      const verStatus = clean.needsManualReview ? "flagged_uncertain" : (approveClean ? "verified" : "pending_review");
      if (clean.needsManualReview) flaggedForReview += 1;
      db.questions.unshift({
        id: db.nextId++,
        examName: clean.examName || examName,
        subject: clean.subject || subject,
        academicSession: clean.academicSession || academicSession,
        examYear: yr,
        paperSetCode: sc,
        paperCategory: detectPaperCategoryBrowser(filename, clean.questionText, paperCategory),
        patternTag: clean.patternTag || derivePatternTagBrowser(clean.questionText, clean.questionType, clean.hasDiagramOrTable),
        exactClusterId,
        conceptualClusterId,
        originalQNo: clean.originalQNo || "",
        sectionLabel: clean.sectionLabel || "",
        chapter: clean.chapter || "",
        topic: clean.topic || "",
        marks: Number(clean.marks || 1),
        questionType: clean.questionType || "Subjective",
        questionText: clean.questionText,
        options: clean.options || [],
        tableMarkdown: clean.tableMarkdown || "",
        verifiedAnswer: clean.verifiedAnswer || "",
        solutionText: clean.solutionText || "",
        sourcePdf: clean.sourcePdf || filename,
        pageRef: clean.pageRef || "",
        pageNumber: Number(clean.pageNumber || 0),
        extractionConfidence: clean.extractionConfidence,
        verificationStatus: verStatus,
        needsManualReview: clean.needsManualReview,
        reviewReason: clean.reviewReason || "",
        hasDiagramOrTable: Boolean(clean.hasDiagramOrTable || clean.diagramImage || clean.svgDiagram || clean.diagramSpec || clean.tableMarkdown || (clean.secondaryDiagrams || []).length || (clean.optionDiagrams || []).length),
        diagramImage: String(clean.diagramImage || "").length <= 320000 ? String(clean.diagramImage || "") : "",
        secondaryDiagrams: Array.isArray(clean.secondaryDiagrams) ? clean.secondaryDiagrams : [],
        optionDiagrams: Array.isArray(clean.optionDiagrams) ? clean.optionDiagrams : [],
        svgDiagram: String(clean.svgDiagram || "").slice(0, 25000),
        diagramSpec: clean.diagramSpec || null,
        diagramDescription: String(clean.diagramDescription || "").slice(0, 500),
        languageAudit: clean.containsRemainingHindi ? "flagged_hindi_mixed" : "english_only",
        fingerprint: fp,
        clusterId,
        repetitionKind: sameConcept ? "Modified historical PYQ" : (sameExact ? "Exact historical PYQ" : "Original historical PYQ"),
      });
      inserted += 1;
    }
    db.ingestJobs.unshift({ sourcePdf: filename, examName, subject, examYear, paperSetCode, totalPages, extractedCount: inserted, ocrUsed, createdAt: Date.now() });
    saveBrowserPyqBank(db);
    return {
      commit: { inserted, duplicatesOrVariationsLinked, flaggedForReview },
      evidence: analyzeEvidenceBrowser({ examName, subject }),
      questions: listPyqBankBrowser({ examName, subject }),
    };
  }

  function updatePyqRecordBrowser(qid, nextStatus, patch = {}) {
    const db = loadBrowserPyqBank();
    const rec = db.questions.find((q) => Number(q.id) === Number(qid));
    if (!rec) return null;
    const p = patch && typeof patch === "object" ? patch : {};
    if (typeof p.questionText === "string") rec.questionText = p.questionText.trim();
    if (Array.isArray(p.options)) rec.options = p.options.map((o) => String(o || "").trim()).filter(Boolean);
    if (typeof p.verifiedAnswer === "string") rec.verifiedAnswer = p.verifiedAnswer.trim();
    if (typeof p.solutionText === "string") rec.solutionText = p.solutionText.trim();
    if (typeof p.chapter === "string") rec.chapter = p.chapter.trim();
    if (typeof p.topic === "string") rec.topic = p.topic.trim();
    if (p.marks !== undefined && p.marks !== null && p.marks !== "") rec.marks = Number(p.marks);
    if (p.examYear !== undefined && p.examYear !== null && p.examYear !== "") rec.examYear = Number(p.examYear);
    if (typeof p.paperSetCode === "string") rec.paperSetCode = p.paperSetCode.trim();
    if (typeof p.originalQNo === "string") rec.originalQNo = p.originalQNo.trim();
    rec.fingerprint = fingerprintTextBrowser(rec.questionText || "");
    rec.languageAudit = DEVANAGARI_RE.test(rec.questionText || "") ? "flagged_hindi_mixed" : "english_only";
    if (nextStatus === "verified" && DEVANAGARI_RE.test(rec.questionText || "")) {
      rec.verificationStatus = "flagged_uncertain";
      rec.needsManualReview = true;
      rec.reviewReason = "Cannot approve while Devanagari Hindi text remains.";
    } else {
      rec.verificationStatus = nextStatus;
      rec.needsManualReview = nextStatus === "flagged_uncertain";
      rec.reviewReason = nextStatus === "flagged_uncertain" ? "Kept flagged for review after manual edit." : "";
      if (nextStatus === "verified") {
        rec.autoVerifyStatus = "Verified";
        rec.autoVerifyReport = { status: "Verified", issues: [], checksRun: ["manual_review_edit"], note: "Manually corrected and verified by reviewer." };
      }
    }
    saveBrowserPyqBank(db);
    return { question: rec, evidence: analyzeEvidenceBrowser({ examName: rec.examName, subject: rec.subject }) };
  }

  async function repairFlaggedQuestionsBrowser({ questionIds = [], examName = "", subject = "", sourcePdf = "", pageImagesMap = {}, repairNote = "Incorrect or misaligned diagram/text; re-extract accurately from PDF page.", autoVerify = false, model = DEFAULT_MODEL, apiKey = "" } = {}) {
    if (!apiKey) throw new Error("Add your Google Nematron API key in API Settings to repair flagged diagrams/questions.");
    const db = loadBrowserPyqBank();
    const idSet = Array.isArray(questionIds) && questionIds.length ? new Set(questionIds.map(Number)) : null;
    const exLow = String(examName || "").toLowerCase();
    const subLow = String(subject || "").toLowerCase();
    const targets = (db.questions || []).filter((q) => {
      if (idSet) return idSet.has(Number(q.id));
      if (q.verificationStatus !== "flagged_uncertain") return false;
      if (exLow && String(q.examName || "").toLowerCase() !== exLow) return false;
      if (subLow && String(q.subject || "").toLowerCase() !== subLow) return false;
      if (sourcePdf && String(q.sourcePdf || "").trim() !== sourcePdf) return false;
      return true;
    });

    const cropFromUrl = async (pageDataUrl, bbox) => {
      if (!pageDataUrl || !Array.isArray(bbox) || bbox.length !== 4 || typeof document === "undefined") return "";
      const [ymin, xmin, ymax, xmax] = bbox.map(Number);
      if (![ymin, xmin, ymax, xmax].every(Number.isFinite) || ymax <= ymin + 10 || xmax <= xmin + 10) return "";
      try {
        const img = await new Promise((resolve, reject) => {
          const im = new Image();
          im.onload = () => resolve(im);
          im.onerror = reject;
          im.src = pageDataUrl;
        });
        const pad = 0.015;
        const nx0 = Math.max(0, xmin / 1000 - pad);
        const ny0 = Math.max(0, ymin / 1000 - pad);
        const nx1 = Math.min(1, xmax / 1000 + pad);
        const ny1 = Math.min(1, ymax / 1000 + pad);
        const sx = Math.round(nx0 * img.naturalWidth);
        const sy = Math.round(ny0 * img.naturalHeight);
        const sw = Math.max(24, Math.round((nx1 - nx0) * img.naturalWidth));
        const sh = Math.max(24, Math.round((ny1 - ny0) * img.naturalHeight));
        const canvas = document.createElement("canvas");
        canvas.width = sw;
        canvas.height = sh;
        const ctx = canvas.getContext("2d");
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, sw, sh);
        ctx.drawImage(img, sx, sy, sw, sh, 0, 0, sw, sh);
        return canvas.toDataURL("image/png");
      } catch (_) {
        return "";
      }
    };

    const repaired = [];
    for (const rec of targets) {
      const pn = Number(String(rec.pageRef || "").match(/\d+/)?.[0] || 1);
      const pageUrl = pageImagesMap?.[pn] || "";
      const m = String(pageUrl).match(/^data:([^;]+);base64,(.*)$/s);
      const extraParts = m ? [{ inlineData: { mimeType: m[1], data: m[2] } }] : null;
      const sysInst =
        "You are an expert Indian exam paper visual corrector & archivist. The user flagged ONE question because its diagram crop or wording/options had an error. " +
        "Inspect the PDF page image (or generate clean diagram SVG if image unavailable). Return ONLY valid JSON fixing this question in English-only (ZERO Hindi), " +
        "giving exact tight diagramBBox: [ymin, xmin, ymax, xmax] (0-1000) framing ONLY its diagram AND crisp inline svgDiagram (<svg ...>...</svg>).";
      const prompt = `Repair flagged question ${rec.originalQNo || ""} from ${rec.examName} ${rec.subject} (${rec.pageRef || "Page 1"}).
User flag note: ${repairNote}
Current extracted text:
${rec.questionText || ""}
Current diagramDescription: ${rec.diagramDescription || "none"}

Return ONLY valid JSON:
{
  "questionText": "clean verbatim English question text only (NO Hindi)",
  "options": ${JSON.stringify(rec.options || [])},
  "chapter": ${JSON.stringify(rec.chapter || "")},
  "topic": ${JSON.stringify(rec.topic || "")},
  "marks": ${Number(rec.marks || 1)},
  "verifiedAnswer": ${JSON.stringify(rec.verifiedAnswer || "")},
  "hasDiagramOrTable": true,
  "diagramBBox": [0, 0, 0, 0],
  "diagramDescription": "accurate concise description of diagram/circuit/graph",
  "svgDiagram": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 320 200'>...</svg> or null",
  "englishMissingOrUnreadable": false
}`;
      const { parsed } = await callNematronWithSearch({
        apiKey,
        model: model || DEFAULT_MODEL,
        prompt,
        systemInstruction: sysInst,
        temperature: 0.0,
        timeoutMs: 95000,
        useSearch: false,
        extraParts,
        stage: "draft",
      });
      const rep = parsed && typeof parsed === "object" ? parsed : {};
      const clean = auditBilingualEnglishOnlyBrowser({ ...rec, ...rep });
      let nextDiagImg = rec.diagramImage || "";
      if (pageUrl && Array.isArray(rep.diagramBBox)) {
        const cropped = await cropFromUrl(pageUrl, rep.diagramBBox);
        if (cropped) nextDiagImg = cropped;
      }
      const nextSvg = String(rep.svgDiagram != null ? rep.svgDiagram : (rec.svgDiagram || "")).trim();
      const stillFlagged = Boolean(clean.needsManualReview);
      rec.questionText = clean.questionText || rec.questionText;
      rec.options = clean.options || rec.options;
      rec.chapter = clean.chapter || rec.chapter;
      rec.topic = clean.topic || rec.topic;
      rec.marks = Number(clean.marks || rec.marks || 1);
      rec.verifiedAnswer = clean.verifiedAnswer || rec.verifiedAnswer;
      rec.diagramImage = String(nextDiagImg || "").length <= 220000 ? nextDiagImg : "";
      rec.svgDiagram = nextSvg.slice(0, 25000);
      rec.diagramDescription = String(rep.diagramDescription || rec.diagramDescription || "").slice(0, 500);
      rec.hasDiagramOrTable = Boolean(rec.diagramImage || (rec.svgDiagram && rec.svgDiagram.includes("<svg")) || rep.hasDiagramOrTable);
      rec.needsManualReview = stillFlagged;
      rec.verificationStatus = stillFlagged ? "flagged_uncertain" : (autoVerify ? "verified" : "pending_review");
      rec.reviewReason = stillFlagged ? (clean.reviewReason || "Needs manual check after repair") : "";
      rec.languageAudit = clean.containsRemainingHindi ? "flagged_hindi_mixed" : "english_only";
      rec.fingerprint = fingerprintTextBrowser(rec.questionText);
      repaired.push(rec);
    }

    saveBrowserPyqBank(db);
    return {
      repairedCount: repaired.length,
      skippedCount: Math.max(0, targets.length - repaired.length),
      repaired,
      evidence: analyzeEvidenceBrowser({ examName, subject }),
    };
  }

  function verifyAllPendingBrowser({ examName = "", subject = "", sourcePdf = "" } = {}) {
    const db = loadBrowserPyqBank();
    const exLow = String(examName || "").toLowerCase();
    const subLow = String(subject || "").toLowerCase();
    let verifiedCount = 0;
    for (const rec of db.questions || []) {
      if (exLow && String(rec.examName || "").toLowerCase() !== exLow) continue;
      if (subLow && String(rec.subject || "").toLowerCase() !== subLow) continue;
      if (sourcePdf && String(rec.sourcePdf || "").trim() !== sourcePdf) continue;
      if (rec.verificationStatus === "pending_review" && !rec.needsManualReview && !DEVANAGARI_RE.test(rec.questionText || "")) {
        rec.verificationStatus = "verified";
        verifiedCount += 1;
      }
    }
    saveBrowserPyqBank(db);
    return { verifiedCount, evidence: analyzeEvidenceBrowser({ examName, subject }) };
  }

  function isDuplicateSourceBrowser({ filename = "", examName = "", subject = "" } = {}) {
    const db = loadBrowserPyqBank();
    const fn = String(filename || "").trim();
    const exLow = String(examName || "").toLowerCase();
    const subLow = String(subject || "").toLowerCase();
    const matchingQs = (db.questions || []).filter(
      (q) =>
        String(q.sourcePdf || "").trim() === fn &&
        (!exLow || String(q.examName || "").toLowerCase() === exLow) &&
        (!subLow || String(q.subject || "").toLowerCase() === subLow)
    );
    return { duplicate: matchingQs.length > 0, count: matchingQs.length };
  }

  function deletePyqRecordBrowser(qid) {
    const db = loadBrowserPyqBank();
    const idx = db.questions.findIndex((q) => Number(q.id) === Number(qid));
    if (idx < 0) return null;
    const removed = db.questions[idx];
    db.questions.splice(idx, 1);
    const src = String(removed.sourcePdf || "").trim();
    const ex = String(removed.examName || "").toLowerCase();
    const sub = String(removed.subject || "").toLowerCase();
    let deletedJobs = 0;
    if (src) {
      const stillExists = db.questions.some(
        (q) =>
          String(q.sourcePdf || "").trim() === src &&
          String(q.examName || "").toLowerCase() === ex &&
          String(q.subject || "").toLowerCase() === sub
      );
      if (!stillExists) {
        const beforeJ = db.ingestJobs.length;
        db.ingestJobs = db.ingestJobs.filter(
          (j) =>
            !(
              String(j.sourcePdf || "").trim() === src &&
              String(j.examName || "").toLowerCase() === ex &&
              String(j.subject || "").toLowerCase() === sub
            )
        );
        deletedJobs = beforeJ - db.ingestJobs.length;
      }
    }
    saveBrowserPyqBank(db);
    return {
      deleted: { deletedQuestions: 1, deletedJobs, questionId: Number(qid) },
      evidence: analyzeEvidenceBrowser({ examName: removed.examName, subject: removed.subject }),
      questions: listPyqBankBrowser({ examName: removed.examName, subject: removed.subject }),
    };
  }

  function deletePyqBulkBrowser({ examName = "", subject = "", sourcePdf = "", statusFilter = "", deleteAll = false } = {}) {
    const db = loadBrowserPyqBank();
    const beforeQ = db.questions.length;
    const beforeJ = db.ingestJobs.length;
    if (deleteAll) {
      db.questions = [];
      db.ingestJobs = [];
    } else {
      const exLow = String(examName || "").toLowerCase();
      const subLow = String(subject || "").toLowerCase();
      const matchesScope = (item) => {
        if (exLow && !String(item.examName || "").toLowerCase().includes(exLow)) return false;
        if (subLow && !String(item.subject || "").toLowerCase().includes(subLow)) return false;
        if (sourcePdf && String(item.sourcePdf || "") !== sourcePdf) return false;
        return true;
      };
      db.questions = db.questions.filter((q) => {
        if (!matchesScope(q)) return true;
        if (statusFilter && String(q.verificationStatus || "") !== statusFilter) return true;
        return false;
      });
      if (!statusFilter) {
        db.ingestJobs = db.ingestJobs.filter((j) => !matchesScope(j));
      } else {
        db.ingestJobs = db.ingestJobs.filter((j) =>
          db.questions.some(
            (q) =>
              String(q.sourcePdf || "") === String(j.sourcePdf || "") &&
              String(q.examName || "").toLowerCase() === String(j.examName || "").toLowerCase() &&
              String(q.subject || "").toLowerCase() === String(j.subject || "").toLowerCase()
          )
        );
      }
    }
    saveBrowserPyqBank(db);
    return {
      deleted: { deletedQuestions: beforeQ - db.questions.length, deletedJobs: beforeJ - db.ingestJobs.length },
      evidence: analyzeEvidenceBrowser({ examName, subject }),
      questions: listPyqBankBrowser({ examName, subject, statusFilter }),
    };
  }

  function generateResearchReportBrowser({ exam = "12th CBSE", subject = "Mathematics", appearingYear = "2026-27 (Appearing 2027)", years = 15, papers = [] } = {}) {
    const ev = analyzeEvidenceBrowser({ examName: exam, subject });
    const paperSummaries = (papers || []).map((p, idx) => {
      const qa = p.qualityReport || computeQualityReportBrowser(p);
      return {
        index: idx + 1,
        setLabel: p.setLabel || `Paper ${idx + 1}`,
        mode: p.focusTitle || p.paperMode || "",
        score: qa.score,
        ready: qa.ready,
        statusLabel: qa.statusLabel,
        verificationStats: qa.verificationStats,
        criticalErrors: qa.criticalErrors || [],
        warnings: qa.warnings || [],
      };
    });
    const avgScore = paperSummaries.length
      ? Number((paperSummaries.reduce((a, b) => a + Number(b.score || 0), 0) / paperSummaries.length).toFixed(1))
      : 0;
    const sections = [
      { number: 1, title: "Research Objective", content: `PYQIFY Academic Research: analyze ${years}-year historical ${exam} ${subject} papers in strict English-only format and synthesize 5 distinct sample papers.` },
      { number: 2, title: "Examination and Subject", content: `${exam} — ${subject} (Session: ${appearingYear})` },
      { number: 3, title: "Historical Period Covered", content: ev.distinctYears.length ? `${ev.distinctYears[0]}–${ev.distinctYears[ev.distinctYears.length - 1]}` : "0 historical papers ingested in browser archive yet." },
      { number: 4, title: "Number of Authentic Papers Analysed", content: `${ev.verifiedPaperCount} paper(s), ${ev.verifiedQuestionCount} question(s) (${ev.approvedVerifiedCount} verified, ${ev.flaggedReviewCount} flagged).` },
      { number: 5, title: "Source Documents", items: ev.sourceDocuments.length ? ev.sourceDocuments : ["No historical documents committed in browser PYQ Bank yet."] },
      { number: 6, title: "Extraction Methodology (Bilingual English-Only Protocol)", content: "Extracts verbatim English wording via Nematron Multimodal PDF/OCR and isolates/excludes Devanagari Hindi without ever translating Hindi into English." },
      { number: 7, title: "Verification Methodology", content: "Bilingual confidence checks, manual sign-off queue, and pre-export quality assurance checks." },
      { number: 8, title: "Chapter-Wise Question Distribution", items: (ev.chapterDistribution || []).length ? ev.chapterDistribution.map((c) => `${c.chapter}: ${c.questionCount} PYQ(s) (${c.sharePercent}%)`) : ["Insufficient historical data in browser PYQ Bank."] },
      { number: 9, title: "Topic-Wise Question Distribution", items: (ev.topicDistribution || []).length ? ev.topicDistribution.slice(0, 15).map((t) => `${t.chapter} -> ${t.topic}: ${t.questionCount} record(s)`) : ["Insufficient historical data."] },
      { number: 10, title: "Frequently Recurring Questions", items: (ev.variationClusters || []).length ? ev.variationClusters.map((c) => `[${c.appearances}x | ${c.chapter}] ${c.canonicalQuestion}`) : ["Insufficient overlap records."] },
      { number: 11, title: "Frequently Recurring Concepts", items: (ev.conceptFrequencies || []).length ? ev.conceptFrequencies.map((c) => `${c.concept}: ${c.totalVerifiedAppearances} yr(s) (${c.frequencyPercent}%)`) : ["Insufficient historical data."] },
      { number: 12, title: "Historical Frequency Analysis", content: `${ev.status}. ${ev.calculationMethod}` },
      { number: 13, title: "Question-Selection Methodology", content: "Selects across official syllabus units, excludes deleted topics, avoids same-paper overlap, and honors active mode rules." },
      { number: 14, title: "Methodology for Each of the Five Sample-Paper Modes", items: PAPER_SET_BLUEPRINTS.map((b) => `${b.setLabel} — ${b.focusTitle}: ${b.directive}`) },
      { number: 15, title: "Syllabus and Examination-Pattern Verification", content: `Validated against ${exam} ${subject} (${appearingYear}) blueprint & deleted-topic rules.` },
      { number: 16, title: "Answer-Verification Process", content: `T=0 batch re-solving + whole-paper critic + integrity audit (${paperSummaries.length} paper(s), Avg QA Score: ${avgScore}/100).` },
      { number: 17, title: "Research Limitations", items: ["Static browser mode stores PYQ archive in localStorage; run `python3 server.py` for full SQLite + SymPy symbolic verification.", "Practice Sample Papers and Suggested Answer Keys are AI research materials, not official board exams."] },
    ];
    const report = {
      reportTitle: `Academic Research Report — ${exam} ${subject} (${appearingYear})`,
      institution: "PYQIFY Research Studio",
      exam,
      subject,
      appearingYear,
      evidenceSummary: ev,
      qaSummary: { paperCount: paperSummaries.length, averageQualityScore: avgScore, papers: paperSummaries },
      sections,
    };
    const mdLines = [`# ${report.reportTitle}`, ""];
    for (const s of sections) {
      mdLines.push(`## ${s.number}. ${s.title}`);
      if (s.content) mdLines.push(s.content);
      for (const it of s.items || []) mdLines.push(`- ${it}`);
      mdLines.push("");
    }
    return { report, markdown: mdLines.join("\n") };
  }

  async function regenerateSingleQuestionBrowser({ paper, questionNumber, instruction = "", model, apiKey }) {
    if (!apiKey) throw new Error("Add your Google Nematron API key in API Settings first.");
    const qNum = Number(questionNumber);
    let targetQ = null;
    const otherQs = [];
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        if (Number(q.number) === qNum) targetQ = q;
        else otherQs.push(`Q${q.number}: ${String(q.questionText || "").slice(0, 90)}`);
      }
    }
    if (!targetQ) throw new Error(`Question Q${qNum} not found in paper.`);
    const exam = paper.exam || "12th CBSE";
    const subject = paper.subject || "Mathematics";
    const appearingYear = paper.appearingYear || "2026-27 (Appearing 2027)";
    const deletedBlock = formatDeletedTopicsConstraint(exam, subject, appearingYear);
    const sysInst = "You are PYQIFY. Replace a single question cleanly keeping exact marks, unit, questionType, strict English-only text, zero ambiguity, and a verified step-by-step solution. Respond ONLY with JSON.";
    const prompt = `Replace ONLY Q${qNum} in this ${exam} ${subject} (${appearingYear}) paper.
${deletedBlock}
Current slot: unit="${targetQ.unit || ""}", chapter="${targetQ.chapter || ""}", type="${targetQ.type || "Subjective"}", marks=${targetQ.marks || 1}, hasOptions=${Boolean((targetQ.options || []).length)}, hasOrChoice=${Boolean(targetQ.orQuestion?.questionText)}.
Guidance: ${instruction || "Generate a fresh, unambiguous, syllabus-compliant replacement question distinct from other questions."}
Do NOT duplicate:\n${otherQs.slice(0, 22).join("\n")}
Return ONLY JSON:
{"question": {"number": ${qNum}, "type": "${targetQ.type || "Subjective"}", "marks": ${Number(targetQ.marks || 1)}, "chapter": "${targetQ.chapter || ""}", "unit": "${targetQ.unit || ""}", "difficulty": "${targetQ.difficulty || "Medium"}", "probabilityTag": "AI Regenerated", "pyqReference": "Regenerated Slot", "questionText": "...", "options": ${JSON.stringify(targetQ.options || [])}, "stepByStepSolution": "...", "correctAnswer": "...", "orQuestion": null}}`;
    const { parsed } = await callNematronWithSearch({ apiKey, model: model || DEFAULT_MODEL, prompt, systemInstruction: sysInst, temperature: 0.25, timeoutMs: 90000, useSearch: false });
    const newQ = parsed?.question;
    if (!newQ || !newQ.questionText) throw new Error("Model failed to return replacement question.");
    newQ.number = qNum;
    const audited = await auditQuestionBatchBrowser({ apiKey, model: model || DEFAULT_MODEL, exam, subject, appearingYear, batch: [newQ] });
    const cloned = structuredClone(paper);
    for (const sec of cloned.sections || []) {
      for (let i = 0; i < (sec.questions || []).length; i += 1) {
        if (Number(sec.questions[i].number) === qNum) sec.questions[i] = newQ;
      }
    }
    if (audited?.[0]) applyAuditItemsBrowser(cloned, new Map([[qNum, audited[0]]]));
    enforceMcqConsistencyBrowser(cloned);
    cloned.qualityReport = computeQualityReportBrowser(cloned);
    cloned.auditMeta = { ...(cloned.auditMeta || {}), verified: cloned.qualityReport.ready, qualityScore: cloned.qualityReport.score };
    return { paper: cloned, qualityReport: cloned.qualityReport };
  }

  async function verifySingleQuestionBrowser({ paper, questionNumber, model, apiKey }) {
    if (!apiKey) throw new Error("Add your Google Nematron API key in API Settings to re-verify answer keys in browser mode.");
    const qNum = Number(questionNumber);
    let targetQ = null;
    for (const sec of paper?.sections || []) {
      for (const q of sec?.questions || []) {
        if (Number(q.number) === qNum) targetQ = q;
      }
    }
    if (!targetQ) throw new Error(`Question Q${qNum} not found.`);
    const cloned = structuredClone(paper);
    const audited = await auditQuestionBatchBrowser({
      apiKey,
      model: model || DEFAULT_MODEL,
      exam: cloned.exam || "12th CBSE",
      subject: cloned.subject || "Mathematics",
      appearingYear: cloned.appearingYear || "2026-27 (Appearing 2027)",
      batch: [targetQ],
    });
    if (audited?.[0]) applyAuditItemsBrowser(cloned, new Map([[qNum, audited[0]]]));
    enforceMcqConsistencyBrowser(cloned);
    cloned.qualityReport = computeQualityReportBrowser(cloned);
    cloned.auditMeta = { ...(cloned.auditMeta || {}), verified: cloned.qualityReport.ready, qualityScore: cloned.qualityReport.score };
    return { paper: cloned, qualityReport: cloned.qualityReport, recomputeInfo: { verified: false, method: "T=0 Browser AI Audit" } };
  }

  async function regenerateSectionBrowser({ paper, sectionIndex, instruction = "", model, apiKey }) {
    if (!apiKey) throw new Error("Add your Google Nematron API key in API Settings first.");
    const cloned = structuredClone(paper);
    const secIdx = Number(sectionIndex);
    const targetSec = (cloned.sections || [])[secIdx];
    if (!targetSec) throw new Error("Invalid section index.");
    const slotSpecs = (targetSec.questions || []).map((q) => ({
      number: q.number,
      type: q.type,
      marks: q.marks,
      unit: q.unit,
      chapter: q.chapter,
      hasOrChoice: Boolean(q.orQuestion?.questionText),
    }));
    const otherQs = (cloned.sections || [])
      .filter((_, i) => i !== secIdx)
      .flatMap((s) => (s.questions || []).map((q) => `Q${q.number}: ${String(q.questionText || "").slice(0, 80)}`));
    const deletedBlock = formatDeletedTopicsConstraint(cloned.exam, cloned.subject, cloned.appearingYear);
    const sysInst = "You are PYQIFY. Regenerate all questions in this single section keeping exact question numbers, marks, units, Assertion-Reason structure, English-only wording, and internal OR slots. Respond ONLY with JSON.";
    const prompt = `Regenerate ONLY ${targetSec.sectionName} for ${cloned.exam} ${cloned.subject} (${cloned.appearingYear}).
${deletedBlock}
Guidance: ${instruction || "Regenerate this section with fresh, distinct, high-yield board-standard questions."}
Required question slots:\n${JSON.stringify(slotSpecs)}
Do NOT duplicate questions from other sections:\n${otherQs.slice(0, 25).join("\n")}
Return ONLY JSON: {"questions": [ ... ]}`;
    const { parsed } = await callNematronWithSearch({ apiKey, model: model || DEFAULT_MODEL, prompt, systemInstruction: sysInst, temperature: 0.28, timeoutMs: 120000, useSearch: false });
    const newQs = (parsed?.questions || []).filter((q) => q && typeof q === "object");
    if (newQs.length !== slotSpecs.length) throw new Error(`Expected ${slotSpecs.length} questions for section, got ${newQs.length}.`);
    newQs.forEach((nq, i) => {
      nq.number = slotSpecs[i].number;
      nq.marks = slotSpecs[i].marks;
      nq.unit = nq.unit || slotSpecs[i].unit;
      nq.type = nq.type || slotSpecs[i].type;
    });
    const audited = await auditQuestionBatchBrowser({ apiKey, model: model || DEFAULT_MODEL, exam: cloned.exam, subject: cloned.subject, appearingYear: cloned.appearingYear, batch: newQs });
    targetSec.questions = newQs;
    const byNum = new Map((audited || []).filter((x) => x?.number != null).map((x) => [x.number, x]));
    applyAuditItemsBrowser(cloned, byNum);
    enforceMcqConsistencyBrowser(cloned);
    cloned.qualityReport = computeQualityReportBrowser(cloned);
    cloned.auditMeta = { ...(cloned.auditMeta || {}), verified: cloned.qualityReport.ready, qualityScore: cloned.qualityReport.score };
    return { paper: cloned, qualityReport: cloned.qualityReport };
  }

  window.EXAMPOINT_BROWSER_CLIENT = {
    fetchSyllabusBrowser,
    analyzePyqsBrowser,
    generateSinglePaperBrowser,
    generateMultiplePapersBrowser,
    verifyPapersBundleBrowser,
    findIntegrityIssuesBrowser,
    computeQualityReportBrowser,
    buildDocxBlobBrowser,
    normalizePaperMath,
    previewBilingualExtractionBrowser,
    listPyqBankBrowser,
    analyzeEvidenceBrowser,
    commitReviewedQuestionsBrowser,
    updatePyqRecordBrowser,
    repairFlaggedQuestionsBrowser,
    verifyAllPendingBrowser,
    isDuplicateSourceBrowser,
    deletePyqRecordBrowser,
    deletePyqBulkBrowser,
    generateResearchReportBrowser,
    regenerateSingleQuestionBrowser,
    verifySingleQuestionBrowser,
    regenerateSectionBrowser,
  };
})();
