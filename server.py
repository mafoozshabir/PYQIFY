#!/usr/bin/env python3
"""
PYQIFY - Local Web Server & Google Nematron Search Grounding Proxy.

Zero third-party dependencies: runs using Python 3.9+ standard library.
Serves the frontend from ./public and exposes JSON API endpoints for
10-year PYQ analysis and AI-predicted sample paper generation powered by
Google Nematron API + Google Search Grounding.
"""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import docx_exporter
import exam_configs
import pdf_verifier
import pyq_engine
import research_report
import verifiers

PYQ_BANK = pyq_engine.PyqBank()

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR
ENV_PATH = BASE_DIR / ".env"
ALLOWED_STATIC_FILES = {
    "index.html",
    "styles.css",
    "app.js",
    "demo_data.js",
    "gemini_client.js",
    "nemotron_client.js",
}

DEFAULT_MODEL = "smart-hybrid"
CORE_FLASH_MODEL = "nemotron-3-flash-preview"
AUDIT_REASONING_MODEL = "nemotron-3-flash-preview"
FAST_LITE_MODEL = "nemotron-3.1-flash-lite"
FALLBACK_MODEL = "nemotron-flash-lite-latest"

AVAILABLE_MODELS = [
    {
        "id": "smart-hybrid",
        "label": "Smart Hybrid AI (Nematron 3-Flash + 3.1-Flash-Lite + SymPy — Recommended)",
        "description": "Drafts, audits & repairs diagrams with Nematron 3-Flash (instant fallback to 3.1-Flash-Lite on quota) + fast batch OCR on 3.1-Flash-Lite + SymPy proof",
    },
    {
        "id": "nemotron-3.1-flash-lite",
        "label": "Nematron 3.1 Flash-Lite (Fastest — High Quota)",
        "description": "Fast, zero-wait model backed by SymPy & Physics deterministic verification",
    },
    {
        "id": "nemotron-3-flash-preview",
        "label": "Nematron 3 Flash Preview (Deep STEM Reasoning & Vision)",
        "description": "Strongest Flash mathematical & visual reasoning (auto-falls back cleanly if RPM-throttled)",
    },
    {
        "id": "nemotron-flash-lite-latest",
        "label": "Nematron Flash-Lite Latest (Reliable Backup)",
        "description": "Rolling latest high-quota Flash-Lite alias",
    },
    {
        "id": "nemotron-flash-latest",
        "label": "Nematron Flash Latest",
        "description": "Rolling latest Nematron Flash alias",
    },
    {
        "id": "nemotron-3.1-pro-preview",
        "label": "Nematron 3.1 Pro Preview (Pro Reasoning Tier)",
        "description": "Deep reasoning model (requires paid/Pro quota tier)",
    },
]


def resolve_stage_model(selected_model: str, stage: str = "draft") -> str:
    """Resolve optimal Nematron model for the requested pipeline stage under smart-hybrid routing."""
    cleaned = validate_model_name(selected_model or DEFAULT_MODEL)
    if cleaned in ("nemotron-3.5-flash", "nemotron-2.5-flash"):
        return CORE_FLASH_MODEL
    if cleaned in ("nemotron-3.5-flash-lite", "nemotron-2.5-flash-lite"):
        return FAST_LITE_MODEL
    if cleaned != "smart-hybrid":
        return cleaned
    st = (stage or "draft").lower()
    if st in ("ocr-vision", "ocr-complex"):
        return CORE_FLASH_MODEL
    if st in ("ocr", "extract", "syllabus"):
        return FAST_LITE_MODEL
    if st in ("audit", "critic", "repair", "rank-booster", "jee-advanced"):
        return AUDIT_REASONING_MODEL
    return CORE_FLASH_MODEL

EXAM_CATALOG = exam_configs.EXAM_CATALOG


def load_dotenv(path: Path, override: bool = False) -> None:
    """Load simple KEY=VALUE pairs from .env into os.environ."""
    if not path.is_file():
        return
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and value and (override or key not in os.environ):
                os.environ[key] = value
    except OSError:
        pass


def get_server_api_key() -> str:
    """Resolve the server-side API key from .env or environment (NEMOTRON_API_KEY with legacy GEMINI_API_KEY fallback)."""
    load_dotenv(ENV_PATH, override=True)
    return (
        os.environ.get("NEMOTRON_API_KEY", "").strip()
        or os.environ.get("GEMINI_API_KEY", "").strip()
    )


def get_api_key(payload: dict) -> str:
    """Resolve API key from request payload or server environment."""
    user_key = str(payload.get("apiKey") or "").strip()
    if user_key:
        return user_key
    return get_server_api_key()


def validate_model_name(model: str, service: str = "nemotron") -> str:
    """Ensure model name contains only safe identifier characters."""
    cleaned = (model or DEFAULT_MODEL).strip()
    if service in ("nemotron", "nvidia", "google", "gemini"):
        if not re.fullmatch(r"[a-zA-Z0-9._/-]+", cleaned):
            raise ValueError("Invalid Nematron model identifier.")
    else:
        raise ValueError(f"Unknown service: {service}")
    return cleaned


# Backward-compatible mapping when a user supplies a Google Gemini API key
# while the UI shows the renamed Nematron model labels.
GOOGLE_MODEL_ALIASES = {
    "nemotron-3-flash-preview": "gemini-3-flash-preview",
    "nemotron-3.1-flash-lite": "gemini-3.1-flash-lite",
    "nemotron-flash-lite-latest": "gemini-flash-lite-latest",
    "nemotron-flash-latest": "gemini-flash-latest",
    "nemotron-3.1-pro-preview": "gemini-3.1-pro-preview",
}


def resolve_api_provider(api_key: str, service: str = "nemotron") -> str:
    """Detect whether a key should use NVIDIA NIM (OpenAI-compatible) or Google Gemini REST."""
    svc = (service or "nemotron").strip().lower()
    if svc in ("google", "gemini"):
        return "google"
    key = str(api_key or "").strip()
    if key.startswith("AIza"):
        return "google"
    # NVIDIA NIM keys start with nvapi-; unknown/custom keys default to the
    # OpenAI-compatible NVIDIA endpoint used by this project.
    return "nvidia"


def _nvidia_user_content(prompt: str, extra_parts: list[dict] | None = None):
    """Convert Gemini-style parts into OpenAI/NVIDIA chat content."""
    parts = extra_parts or []
    if not parts:
        return prompt
    content: list[dict] = [{"type": "text", "text": prompt}]
    for part in parts:
        if not isinstance(part, dict):
            continue
        inline = part.get("inlineData") or part.get("inline_data") or {}
        if inline:
            mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
            data = inline.get("data") or ""
            if data:
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{data}"},
                    }
                )
            continue
        text = part.get("text")
        if text:
            content.append({"type": "text", "text": str(text)})
    return content


def _nvidia_response_to_gemini(raw: dict) -> dict:
    """Adapt an OpenAI-compatible chat/completions response to the internal Gemini shape."""
    if not isinstance(raw, dict):
        return {"candidates": []}
    if raw.get("candidates"):
        return raw
    choices = raw.get("choices") or []
    if not choices:
        err = raw.get("error")
        msg = err.get("message") if isinstance(err, dict) else str(err or "Empty NVIDIA response")
        return {"candidates": [], "error": {"message": msg}, "promptFeedback": {"blockReason": msg}}
    first = choices[0] or {}
    message = first.get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        text = "\n".join(
            str(p.get("text") or "") for p in content if isinstance(p, dict) and p.get("text")
        ).strip()
    else:
        text = str(content or "").strip()
    if not text and message.get("reasoning_content"):
        text = str(message.get("reasoning_content") or "").strip()
    finish_raw = str(first.get("finish_reason") or "stop").lower()
    finish_map = {
        "stop": "STOP",
        "length": "MAX_TOKENS",
        "content_filter": "SAFETY",
        "tool_calls": "STOP",
        "function_call": "STOP",
    }
    return {
        "candidates": [
            {
                "index": 0,
                "content": {"role": "model", "parts": ([{"text": text}] if text else [])},
                "finishReason": finish_map.get(finish_raw, finish_raw.upper()),
            }
        ],
        "usageMetadata": raw.get("usage") or {},
        "_provider": "nvidia",
    }


def extract_json_from_text(text: str) -> dict:
    """Parse JSON from Nematron response text, tolerating markdown fences and LaTeX escapes."""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Nematron returned an empty response.")

    def _try_parse(candidate: str):
        repaired = docx_exporter.repair_json_latex_escapes(candidate)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError:
            return json.loads(candidate)

    try:
        return _try_parse(cleaned)
    except json.JSONDecodeError:
        pass

    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fenced:
        candidate = fenced.group(1).strip()
        try:
            return _try_parse(candidate)
        except json.JSONDecodeError:
            pass

    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidate = cleaned[first_brace : last_brace + 1]
        try:
            return _try_parse(candidate)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Could not parse structured JSON from model output: {exc}") from exc

    raise ValueError("Model response did not contain a valid JSON object.")


def extract_grounding_sources(response_json: dict) -> dict:
    """Extract search queries and clickable web sources from Nematron groundingMetadata."""
    candidates = response_json.get("candidates") or []
    if not candidates:
        return {"searchQueries": [], "webSources": []}

    metadata = candidates[0].get("groundingMetadata") or {}
    queries = metadata.get("webSearchQueries") or []
    chunks = metadata.get("groundingChunks") or []

    seen_urls = set()
    sources = []
    for chunk in chunks:
        web = chunk.get("web") or {}
        url = (web.get("uri") or "").strip()
        title = (web.get("title") or "").strip() or url
        if url and url not in seen_urls:
            seen_urls.add(url)
            sources.append({"title": title, "url": url})

    return {
        "searchQueries": queries,
        "webSources": sources,
    }


_PACE_LOCK = threading.Lock()
_LAST_DISPATCH_TS = 0.0
_ADAPTIVE_GAP = 0.35
_MODEL_COOLDOWN: dict[str, float] = {}
_SEARCH_COOLDOWN_UNTIL = 0.0
_SYLLABUS_CACHE: dict[tuple[str, str, str], tuple[float, dict, dict]] = {}
_JOB_PROGRESS: dict[str, dict] = {}


def _set_job_progress(job_id: str, stage: str, detail: str) -> None:
    if not job_id:
        return
    with _PACE_LOCK:
        _JOB_PROGRESS[job_id] = {
            "stage": stage,
            "detail": detail,
            "updatedAt": time.monotonic(),
        }
        if len(_JOB_PROGRESS) > 64:
            oldest = sorted(_JOB_PROGRESS.items(), key=lambda kv: kv[1].get("updatedAt", 0))[:16]
            for k, _ in oldest:
                _JOB_PROGRESS.pop(k, None)


def _pace_nemotron_dispatch() -> None:
    """Space outgoing Nematron API calls smoothly; slows slightly after 429 to stay inside 15 RPM."""
    global _LAST_DISPATCH_TS
    with _PACE_LOCK:
        now = time.monotonic()
        wait_s = (_LAST_DISPATCH_TS + _ADAPTIVE_GAP) - now
        if wait_s > 0:
            time.sleep(wait_s)
        _LAST_DISPATCH_TS = time.monotonic()


def _post_generate_content(
    api_key: str,
    model: str,
    prompt: str,
    system_instruction: str,
    temperature: float,
    use_search: bool,
    timeout: int,
    extra_parts: list[dict] = None,
    service: str = "nemotron",
) -> dict:
    """Execute a single LLM request using the provider matching the API key."""
    _pace_nemotron_dispatch()
    safe_model = validate_model_name(model, service=service)
    provider = resolve_api_provider(api_key, service=service)

    if provider == "nvidia":
        endpoint = os.environ.get("NEMOTRON_API_URL", "").strip() or "https://integrate.api.nvidia.com/v1/chat/completions"
        messages: list[dict] = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": _nvidia_user_content(prompt, extra_parts)})
        body: dict = {
            "model": safe_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 32768,
            "stream": False,
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
    else:
        google_model = GOOGLE_MODEL_ALIASES.get(safe_model, safe_model)
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(google_model, safe='')}:generateContent"
        )
        gen_config = {
            "temperature": temperature,
            "maxOutputTokens": 32768,
        }
        if not use_search:
            gen_config["responseMimeType"] = "application/json"
        user_parts: list[dict] = [{"text": prompt}]
        if extra_parts:
            user_parts.extend(extra_parts)
        body = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": user_parts}],
            "generationConfig": gen_config,
        }
        if use_search:
            body["tools"] = [{"google_search": {}}]
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        return _nvidia_response_to_gemini(raw) if provider == "nvidia" else raw
    except urllib.error.HTTPError as err:
        err_body = err.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(err_body)
            err_obj = err_json.get("error")
            if isinstance(err_obj, dict):
                message = err_obj.get("message") or err_body
            elif err_obj:
                message = str(err_obj)
            else:
                message = err_json.get("detail") or err_body
        except json.JSONDecodeError:
            message = err_body or str(err)
        raise RuntimeError(f"Nematron API HTTP {err.code}: {message}") from err
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        raise RuntimeError(f"Network/timeout error contacting Nematron API ({safe_model}): {err}") from err


def call_nemotron_with_search(
    api_key: str,
    model: str,
    prompt: str,
    system_instruction: str,
    temperature: float = 0.25,
    timeout: int = 140,
    use_search: bool = True,
    extra_parts: list[dict] = None,
) -> tuple[dict, dict]:
    """Call Nematron generateContent with optional Google Search grounding and rate-limit retry/fallback."""
    safe_model = resolve_stage_model(model, "draft")
    fallback_note = ""
    effective_model = safe_model
    response_json = None

    # Deterministic cache: avoid redundant non-vision API calls (no search, no inline images/files).
    cache_key = ""
    if not use_search and not extra_parts and temperature <= 0.2:
        cache_payload = {
            "v": 1,
            "model": safe_model,
            "prompt": prompt,
            "system": system_instruction,
            "temperature": round(float(temperature), 3),
        }
        cache_key = hashlib.sha256(json.dumps(cache_payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        cached = PYQ_BANK.get_cached_api_response(cache_key)
        if cached and isinstance(cached.get("response"), dict):
            cached_resp = cached["response"]
            cands = cached_resp.get("candidates") or []
            if cands:
                parts = cands[0].get("content", {}).get("parts") or []
                answer_parts = [p for p in parts if isinstance(p, dict) and not p.get("thought")] or parts
                text_chunks = [p.get("text", "") for p in answer_parts if "text" in p]
                full_text = "\n".join(text_chunks).strip()
                try:
                    parsed_cached = extract_json_from_text(full_text)
                    grounding_cached = extract_grounding_sources(cached_resp)
                    grounding_cached["effectiveModel"] = cached.get("modelName") or safe_model
                    grounding_cached["finishReason"] = str(cands[0].get("finishReason") or "STOP").upper()
                    grounding_cached["truncated"] = False
                    grounding_cached["cacheHit"] = True
                    return parsed_cached, grounding_cached
                except Exception:
                    pass

    global _SEARCH_COOLDOWN_UNTIL
    attempts = []
    search_cooled = time.monotonic() < _SEARCH_COOLDOWN_UNTIL
    if use_search and not search_cooled:
        attempts.append((safe_model, True, min(timeout, 38)))
    for cand in (safe_model, CORE_FLASH_MODEL, FAST_LITE_MODEL, FALLBACK_MODEL, "nemotron-flash-latest"):
        if cand and not any(m == cand and not s for (m, s, _) in attempts):
            attempts.append((cand, False, timeout))

    last_error = None
    for idx, (cand_model, cand_search, cand_timeout) in enumerate(attempts):
        with _PACE_LOCK:
            cooled_until = _MODEL_COOLDOWN.get(cand_model, 0.0)
        has_alt = any(
            m != cand_model and time.monotonic() >= _MODEL_COOLDOWN.get(m, 0.0)
            for (m, _, _) in attempts[idx + 1 :]
        )
        if time.monotonic() < cooled_until and has_alt:
            continue

        for rate_try in range(2):
            try:
                response_json = _post_generate_content(
                    api_key=api_key,
                    model=cand_model,
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=temperature,
                    use_search=cand_search,
                    timeout=cand_timeout,
                    extra_parts=extra_parts,
                )
                effective_model = cand_model
                if not cand_search and use_search and (last_error is not None or search_cooled):
                    reason = last_error or "search quota cooldown active"
                    fallback_note = (
                        f"Google Search Grounding unavailable on this API key/tier ({reason}); "
                        f"generated directly using {effective_model}."
                    )
                break
            except RuntimeError as exc:
                last_error = str(exc)
                if "API_KEY_INVALID" in last_error or "API key not valid" in last_error or "HTTP 401" in last_error:
                    raise
                is_rate_limit = "HTTP 429" in last_error or "RESOURCE_EXHAUSTED" in last_error
                is_transient = "HTTP 503" in last_error or "UNAVAILABLE" in last_error or "high demand" in last_error.lower() or "timed out" in last_error.lower()
                err_low = last_error.lower()
                is_not_found = "HTTP 404" in last_error or "is not found" in err_low or "no longer available" in err_low
                is_daily_exhausted = is_rate_limit and any(
                    tok in err_low for tok in ("free_tier_requests", "perday", "per_day", "requests per day", "limit: 0")
                )
                if cand_search and (is_rate_limit or "search" in err_low or "google_search" in err_low):
                    _SEARCH_COOLDOWN_UNTIL = time.monotonic() + 600.0
                if is_rate_limit or is_not_found:
                    with _PACE_LOCK:
                        _MODEL_COOLDOWN[cand_model] = time.monotonic() + (600.0 if (is_daily_exhausted or is_not_found) else 60.0)
                    if is_daily_exhausted or is_not_found or has_alt:
                        break
                    global _ADAPTIVE_GAP
                    with _PACE_LOCK:
                        _ADAPTIVE_GAP = min(1.2, _ADAPTIVE_GAP + 0.4)
                if (is_rate_limit or is_transient) and not cand_search and rate_try == 0 and not has_alt:
                    m_delay = re.search(r"retry in (\d+(?:\.\d+)?)s", last_error, re.IGNORECASE)
                    wait_s = min(float(m_delay.group(1)) + 1.0, 12.0) if (is_rate_limit and m_delay) else (8.0 if is_rate_limit else 3.0)
                    time.sleep(wait_s)
                    continue
                break
        if response_json is not None:
            break
        if idx == len(attempts) - 1:
            raise RuntimeError(last_error or "Nematron API failed.")

    if response_json is None:
        raise RuntimeError(last_error or "Nematron API failed.")

    candidates = response_json.get("candidates") or []
    if not candidates:
        block_reason = response_json.get("promptFeedback", {}).get("blockReason")
        raise RuntimeError(
            f"Nematron returned no candidates{f' (blocked: {block_reason})' if block_reason else ''}."
        )

    finish_reason = str(candidates[0].get("finishReason") or "STOP").upper()
    is_truncated = finish_reason in ("MAX_TOKENS", "LENGTH")
    parts = candidates[0].get("content", {}).get("parts") or []
    answer_parts = [p for p in parts if isinstance(p, dict) and not p.get("thought")] or parts
    text_chunks = [p.get("text", "") for p in answer_parts if "text" in p]
    full_text = "\n".join(text_chunks).strip()

    try:
        parsed = extract_json_from_text(full_text)
    except Exception as exc:
        if is_truncated:
            raise RuntimeError(f"Truncated Nematron response (finishReason={finish_reason}): {exc}") from exc
        raise
    grounding = extract_grounding_sources(response_json)
    grounding["effectiveModel"] = effective_model
    grounding["finishReason"] = finish_reason
    grounding["truncated"] = is_truncated
    if fallback_note:
        grounding["fallbackNote"] = fallback_note
    if cache_key and not is_truncated:
        try:
            PYQ_BANK.set_cached_api_response(cache_key, response_json, cache_kind="nemotron_json", model_name=effective_model, ttl_seconds=86400)
        except Exception:
            pass
    return parsed, grounding


def build_syllabus_prompt(payload: dict) -> tuple[str, str]:
    """Construct prompt to fetch the official syllabus for a specific appearing academic year."""
    exam = str(payload.get("exam") or "12th CBSE").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    years = int(payload.get("years") or 15)
    years = max(3, min(years, 20))
    start_year = 2026 - years + 1
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()

    system_instruction = (
        "You are PYQIFY, an official curriculum & exam syllabus specialist. "
        "Use Google Search when available to verify the exact official prescribed syllabus, "
        "rationalized/deleted topics, and chapter-wise marks blueprint for the requested academic year. "
        "Respond ONLY with valid JSON."
    )

    prompt = f"""Fetch and structure the exact official syllabus for the student's appearing exam year:
- Exam: {exam}
- Subject / Stream: {subject}
- Appearing Academic Year: {appearing_year}

Account specifically for that academic year's official curriculum (e.g., CBSE rationalized NCERT syllabus, JKBOSE Soft/Hard Zone syllabus, NTA JEE/NEET syllabus updates for {appearing_year}).

Return ONLY a single valid JSON object matching this schema:
{{
  "exam": "{exam}",
  "subject": "{subject}",
  "appearingYear": "{appearing_year}",
  "syllabusTitle": "Official {exam} {subject} Syllabus ({appearing_year})",
  "effectiveBoardNotice": "1-2 sentence summary of official syllabus status / rationalization for {appearing_year}",
  "paperFormatSummary": "Official marks, duration, and subjective/objective structure for {appearing_year}",
  "includedUnits": [
    {{
      "unit": "Unit Name",
      "marksWeightage": "e.g. 16 marks or 15%",
      "chapters": [
        {{
          "chapter": "Chapter Name",
          "includedTopics": ["Topic 1", "Topic 2", "Topic 3"]
        }}
      ]
    }}
  ],
  "deletedOrExcludedTopics": [
    "Explicitly deleted/excluded topic or chapter for {appearing_year} (so sample papers NEVER ask it)"
  ]
}}

Rules:
- List ALL active units and chapters prescribed for {appearing_year}.
- Be explicit in `deletedOrExcludedTopics` (if nothing was deleted for this exam/year, return `[]`).
"""
    return system_instruction, prompt


def fetch_syllabus(api_key: str, model: str, payload: dict) -> tuple[dict, dict]:
    """Fetch official syllabus for the requested exam, subject, and appearing year (cached 1h)."""
    exam = str(payload.get("exam") or "12th CBSE").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
    cache_key = (exam.lower(), subject.lower(), appearing_year.lower())
    cached = _SYLLABUS_CACHE.get(cache_key)
    if cached and (time.monotonic() - cached[0]) < 3600.0:
        return json.loads(json.dumps(cached[1])), dict(cached[2])
    sys_inst, prompt = build_syllabus_prompt(payload)
    syl, grounding = call_nemotron_with_search(
        api_key=api_key,
        model=model,
        prompt=prompt,
        system_instruction=sys_inst,
        temperature=0.15,
        timeout=60,
    )
    if isinstance(syl, dict) and syl.get("includedUnits"):
        _SYLLABUS_CACHE[cache_key] = (time.monotonic(), json.loads(json.dumps(syl)), dict(grounding))
    return syl, grounding


def format_syllabus_constraints(syllabus_ctx: dict, appearing_year: str) -> str:
    """Format fetched syllabus JSON into strict prompt instructions."""
    if not isinstance(syllabus_ctx, dict) or not syllabus_ctx:
        return f"- Strictly follow the official {appearing_year} syllabus (including rationalized/updated deletions)."

    lines = [f"- Appearing Exam Year: {syllabus_ctx.get('appearingYear') or appearing_year}"]
    if syllabus_ctx.get("effectiveBoardNotice"):
        lines.append(f"- Official Syllabus Rule: {syllabus_ctx['effectiveBoardNotice']}")

    included_chapters = []
    for unit in syllabus_ctx.get("includedUnits") or []:
        if not isinstance(unit, dict):
            continue
        for ch in unit.get("chapters") or []:
            if isinstance(ch, dict) and ch.get("chapter"):
                topics = ", ".join((ch.get("includedTopics") or [])[:5])
                included_chapters.append(f"{ch['chapter']}{f' ({topics})' if topics else ''}")
    if included_chapters:
        lines.append(f"- ONLY USE THESE PRESCRIBED CHAPTERS/TOPICS: {'; '.join(included_chapters)}")

    deleted = [str(d) for d in (syllabus_ctx.get("deletedOrExcludedTopics") or []) if d]
    if deleted:
        lines.append(f"- STRICTLY FORBIDDEN (DELETED/EXCLUDED IN {appearing_year}): {'; '.join(deleted)}")

    return "\n".join(lines)


def build_analysis_prompt(payload: dict) -> tuple[str, str]:
    """Construct system instruction and user prompt for 15-year authentic PYQ analysis."""
    exam = str(payload.get("exam") or "JEE Main").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    years = int(payload.get("years") or 15)
    years = max(3, min(years, 20))
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
    custom_focus = str(payload.get("customFocus") or "").strip()
    syllabus_ctx = payload.get("syllabusContext") or {}

    end_year = 2026
    start_year = end_year - years + 1

    system_instruction = (
        "You are PYQIFY, an expert Indian & international exam psychometrician and PYQ analyst. "
        "You MUST use the Google Search tool when available to fetch authentic previous year question papers "
        "(official CBSE/JKBOSE/NTA/IIT/CISCE past papers, marking schemes, and question archives), "
        "official syllabus rationalizations, and real chapter-wise question frequencies across the requested "
        "15-year span. Respond ONLY with valid JSON matching the exact schema requested—no markdown prose outside JSON."
    )

    syllabus_block = format_syllabus_constraints(syllabus_ctx, appearing_year)

    prompt = f"""Perform a deep, authentic {years}-year previous year question paper (PYQ) analysis using official past papers for:
- Exam: {exam}
- Subject / Stream: {subject}
- Authentic PYQ Archive Window: {start_year} to {end_year} (Last {years} Years)
- Student Appearing Exam Year: {appearing_year}
{syllabus_block}
{f"- Additional User Focus: {custom_focus}" if custom_focus else ""}

Fetch and synthesize data from authentic {exam} {subject} official question papers ({start_year}–{end_year}, including CBSE All-India/Delhi sets, JKBOSE Soft/Hard Zone sets, or NTA multi-shift papers as applicable):
1. Official {exam} pattern, total marks, duration, marking scheme, and prescribed syllabus for {appearing_year}.
2. Real chapter-wise / unit-wise weightage percentages and average number of questions asked across authentic {start_year}–{end_year} papers (filtering predictions strictly to {appearing_year}'s active syllabus).
3. Year-by-year difficulty shifts for EVERY year from {start_year} to {end_year}, noting actual paper trends (e.g., 2012–2016 descriptive shifts, 2019–2020 objective intro, 2021–2022 COVID/term changes, 2023–2026 competency & NCERT rationalization).
4. Most frequently repeated authentic PYQ concepts/derivations over the last {years} years and high-probability focus topics for {appearing_year}.

Return ONLY a single valid JSON object with this exact structure:
{{
  "exam": "{exam}",
  "subject": "{subject}",
  "yearRange": "{start_year}-{end_year}",
  "examSummary": {{
    "conductingBody": "string",
    "totalMarks": 100,
    "durationMinutes": 180,
    "markingScheme": "string",
    "paperPatternOverview": "2-3 sentence summary of latest official pattern and how it evolved over {start_year}-{end_year}",
    "keyTakeaway": "1 crisp actionable strategic takeaway for students"
  }},
  "chapterWeightage": [
    {{
      "chapter": "Chapter or Topic Name",
      "unit": "Broader Unit Name",
      "avgQuestionsPerYear": 2.4,
      "weightagePercent": 12.5,
      "trend": "rising | stable | declining",
      "difficultyMix": {{ "easy": 30, "medium": 50, "hard": 20 }},
      "highYieldSubtopics": ["Subtopic 1", "Subtopic 2", "Subtopic 3"]
    }}
  ],
  "yearByYearTrend": [
    {{
      "year": {start_year},
      "difficultyScore": 6.5,
      "dominantChapters": ["Chapter A", "Chapter B"],
      "notableShift": "Brief factual note on that year's paper trend"
    }}
  ],
  "questionTypeBreakdown": [
    {{
      "type": "e.g. Conceptual / Numerical / Case-Study / NCERT Direct",
      "percentage": 40,
      "marksPerQuestion": "e.g. +4/-1 or 1-5 marks"
    }}
  ],
  "mostRepeatedConcepts": [
    {{
      "concept": "Specific recurring theorem, reaction, derivation, or problem archetype",
      "chapter": "Chapter Name",
      "frequencyCount": 8,
      "totalYearsAnalyzed": {years},
      "lastAskedYear": {end_year},
      "tip": "Concise exam-hall tip"
    }}
  ],
  "predictedFocusNextExam": [
    {{
      "topic": "Topic name",
      "priorityTier": "High Priority Topic | Core Recurring Unit",
      "reason": "Historical trend & syllabus basis (NEVER claim guaranteed appearance percentages like '95% chance')"
    }}
  ]
}}

Rules:
- Provide 8 to 12 realistic, well-ordered entries in `chapterWeightage` (sorted descending by `weightagePercent`, summing reasonably to ~80-100% of the paper).
- Provide an entry for EVERY year from {start_year} to {end_year} in `yearByYearTrend` (difficultyScore on a 1.0 to 10.0 scale).
- Provide 4 to 6 entries in `questionTypeBreakdown` summing to 100.
- Provide 6 to 8 entries in `mostRepeatedConcepts` in strict English-only notation.
- Provide 5 to 6 entries in `predictedFocusNextExam` without inventing fake guarantee percentages.
- Ensure all strings are valid JSON (escape quotes and use plain text or simple Unicode symbols like Δ, ∫, →, ± instead of unescaped LaTeX backslashes).
"""
    return system_instruction, prompt


PAPER_SET_BLUEPRINTS = [
    {
        "setLabel": "Paper 1 (Set A)",
        "focusTitle": "HIGH MOCK",
        "modeKey": "HIGH MOCK",
        "directive": "Simulate a realistic full-length official examination: strictly follow board/exam blueprint marks, section counts, balanced 20% Easy / 60% Medium / 20% Hard spread, full unit coverage, internal OR choices, and zero trivial duplication.",
    },
    {
        "setLabel": "Paper 2 (Set B)",
        "focusTitle": "MOST REPEATED QUESTIONS",
        "modeKey": "MOST REPEATED QUESTIONS",
        "directive": "Prioritize verified historical recurring questions, modified wording variants, recurring archetypes, and repeatedly tested concepts from authentic past papers. Tag only genuinely verified PYQs with their real year/set/paper reference; mark freshly synthesized syllabus items honestly as Newly AI-generated question.",
    },
    {
        "setLabel": "Paper 3 (Set C)",
        "focusTitle": "COMPETENCY-BASED",
        "modeKey": "COMPETENCY-BASED",
        "directive": "Prioritize conceptual understanding, real-world application scenarios, analytical reasoning, graph/data interpretation, Assertion-Reason logic rigor, and competency-oriented case studies within official exam limits.",
    },
    {
        "setLabel": "Paper 4 (Set D)",
        "focusTitle": "NUMERICAL AND MULTI-STEP",
        "modeKey": "NUMERICAL AND MULTI-STEP",
        "directive": "Emphasize multi-step quantitative problem solving, algebraic/calculus calculations, physical formula combinations, SI unit conversions, vector/sign precision, and clean backward-designed exact numerical results.",
    },
    {
        "setLabel": "Paper 5 (Set E)",
        "focusTitle": "RANK BOOSTER CHALLENGE",
        "modeKey": "RANK BOOSTER CHALLENGE",
        "directive": "Elevate cognitive demand to higher-order multi-concept synthesis, non-trivial boundary cases, challenging derivations, and subtle conceptual MCQ distractors strictly appropriate to the selected exam—always 100% solvable and unambiguous.",
    },
]


EXTRA_PAPER_MODE_DIRECTIVES = {
    "CONCEPTUAL UNDERSTANDING": "Focus deeply on conceptual explanations, laws, principles, qualitative reasoning, Assertion-Reason logic, and conceptual variations across recurring concepts (without fabricating historical claims).",
    "PREDICTED PRACTICE": "Synthesize a forward-looking board-level practice paper grounded in verified historical chapter weightage and recurring concepts inside the examination window; NEVER claim historical repetition guarantees future exam appearance.",
}


def resolve_official_cbse_weightage(exam: str, subject: str) -> list[dict]:
    """Return official CBSE chapter/unit marks distribution from exam_configs."""
    return exam_configs.resolve_official_cbse_weightage(exam, subject)


def resolve_deleted_cbse_topics(exam: str, subject: str) -> dict:
    return exam_configs.resolve_deleted_topics(exam, subject)


def format_deleted_topics_constraint(exam: str, subject: str, appearing_year: str) -> str:
    data = resolve_deleted_cbse_topics(exam, subject)
    if not data["labels"]:
        return ""
    return (
        f"- STRICTLY FORBIDDEN DELETED {exam.upper()} {subject.upper()} TOPICS FOR {appearing_year} "
        f"(NEVER ask ANY question on these rationalised/deleted chapters/topics): "
        + ", ".join(data["labels"])
        + "."
    )


def build_question_slot_schedule(weightage_table: list[dict], subject: str = "") -> list[str]:
    """Build exact Q-number -> unit slot lines when allocations sum to a complete board paper."""
    if not weightage_table or not all(u.get("allocation") for u in weightage_table):
        return []
    tiers: dict[int, list[tuple[str, int]]] = {}
    for u in weightage_table:
        for cnt_str, m_str in re.findall(r"(\d+)\s*[×x]\s*(\d+)\s*M", str(u.get("allocation") or "")):
            tiers.setdefault(int(m_str), []).append((u["unit"], int(cnt_str)))
    if not tiers:
        return []
    sub_lower = subject.lower()
    order = [1, 2, 3, 5, 4] if "math" in sub_lower else [1, 2, 3, 4, 5]
    ordered_marks = [m for m in order if m in tiers] + sorted(m for m in tiers if m not in order)
    q_num = 1
    lines: list[str] = []
    for m in ordered_marks:
        slots = []
        sec_start = q_num
        for unit_name, cnt in tiers[m]:
            q_end = q_num + cnt - 1
            q_range = f"Q{q_num}" if q_num == q_end else f"Q{q_num}-Q{q_end}"
            slots.append(f'{q_range}: "{unit_name}"')
            q_num = q_end + 1
        sec_end = q_num - 1
        lines.append(f"  * {m}-Mark Questions (Q{sec_start}-Q{sec_end}): " + "; ".join(slots))
    return lines


def format_weightage_constraints(weightage_table: list[dict], subject: str = "") -> str:
    """Format official CBSE unit/chapter marks table as mandatory allocation constraints."""
    if not weightage_table:
        return ""
    total = sum(int(u.get("marks") or 0) for u in weightage_table)
    lines = [f"- MANDATORY OFFICIAL CBSE UNIT/CHAPTER MARKS WEIGHTAGE (Total = {total} Marks — copy the exact `unit` string below onto each question and match every unit's exact marks):"]
    for u in weightage_table:
        chs = ", ".join(u.get("chapters") or [])
        alloc = f" | Recommended Split: {u['allocation']}" if u.get("allocation") else ""
        lines.append(f"  * \"{u['unit']}\" [{chs}]: EXACTLY {u['marks']} marks{alloc}")
    schedule_lines = build_question_slot_schedule(weightage_table, subject)
    if schedule_lines:
        lines.append("- EXACT QUESTION-NUMBER -> UNIT ASSIGNMENT SCHEDULE (assign every question number to the exact unit below so unit marks sum with ZERO error):")
        lines.extend(schedule_lines)
    return "\n".join(lines)


def resolve_board_blueprint(exam: str, subject: str, syllabus_ctx: dict = None, appearing_year: str = "") -> dict:
    """Delegate authoritative board/competitive exam blueprint resolution to exam_configs."""
    return exam_configs.resolve_exam_blueprint(exam, subject, appearing_year, syllabus_ctx)


def build_paper_prompt(
    payload: dict,
    set_index: int = 0,
    total_papers: int = 1,
    syllabus_ctx: dict = None,
    correction_note: str = "",
) -> tuple[str, str]:
    """Construct system instruction and user prompt for official-standard AI sample paper generation."""
    exam = str(payload.get("exam") or "12th CBSE").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    years = int(payload.get("years") or 15)
    years = max(3, min(years, 20))
    start_year = 2026 - years + 1
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
    difficulty = str(payload.get("difficulty") or "Balanced PYQ Match").strip()
    paper_mode = str(payload.get("paperMode") or "High-Yield Predicted Mock").strip()
    analysis_context = payload.get("analysisContext") or {}
    active_syllabus = syllabus_ctx or payload.get("syllabusContext") or {}

    board_bp = resolve_board_blueprint(exam, subject, active_syllabus, appearing_year=appearing_year)
    cbse_weightage = resolve_official_cbse_weightage(exam, subject)
    weightage_block = format_weightage_constraints(cbse_weightage, subject)
    deleted_topics_block = format_deleted_topics_constraint(exam, subject, appearing_year)
    deleted_patterns = exam_configs.resolve_deleted_topics(exam, subject, appearing_year)["patterns"]
    blueprint = PAPER_SET_BLUEPRINTS[set_index % len(PAPER_SET_BLUEPRINTS)]
    set_label = blueprint["setLabel"]
    set_letter = chr(65 + (set_index % 26))
    qp_code = f"{'55' if 'physics' in subject.lower() else '56' if 'chem' in subject.lower() else '65'}/1/{set_letter}"
    mode_key = (
        paper_mode.upper()
        if str(paper_mode or "").upper() in EXTRA_PAPER_MODE_DIRECTIVES
        else (blueprint.get("modeKey") or blueprint["focusTitle"])
    )
    focus_title = mode_key if mode_key in EXTRA_PAPER_MODE_DIRECTIVES else blueprint["focusTitle"]
    directive = EXTRA_PAPER_MODE_DIRECTIVES.get(mode_key) or blueprint["directive"]

    cand_info = PYQ_BANK.select_research_candidates(
        mode=mode_key,
        exam_name=exam,
        subject=subject,
        deleted_patterns=deleted_patterns,
        window_years=years,
        limit=18,
    )
    verified_pyq_candidates = cand_info["candidates"]
    def _format_cand_line(q: dict) -> str:
        hr = q.get("historicalRecord") or {}
        yrs = hr.get("appearedYears") or ([q.get("examYear")] if q.get("examYear") else [])
        ex_c = hr.get("exactRepetitionCount", 1)
        con_c = hr.get("conceptualRepetitionCount", 0)
        refs = [r.get("label") for r in (hr.get("sourceReferences") or [])[:3] if isinstance(r, dict)]
        ref_str = "; ".join(refs) if refs else f"{q.get('examYear') or 'N/A'} - {q.get('paperSetCode') or 'Set N/A'} ({q.get('originalQNo') or '?'})"
        return (
            f"[ID#{q.get('id')} | Years: {yrs or ['N/A']} | DistinctYrs: {len(yrs)} | ExactCnt: {ex_c} | ConceptCnt: {con_c} | "
            f"Refs: {ref_str} | {q.get('chapter') or 'Gen'} | {q.get('marks')}M] {str(q.get('questionText') or '')[:165]}"
        )
    pyq_bank_block = (
        f"- VERIFIED MAIN-BOARD PYQ EVIDENCE FOR MODE '{mode_key}' (prioritize adapting/including these verified English-only PYQs with real traceability; {cand_info['omittedDeletedCount']} deleted-topic PYQ(s) auto-excluded; never claim guarantees of future appearance):\n  * "
        + "\n  * ".join(_format_cand_line(q) for q in verified_pyq_candidates)
        if verified_pyq_candidates
        else "- VERIFIED PYQ BANK STATUS: No local uploaded main-board past-paper PDFs matched this exam/subject yet. NEVER invent fake past-paper years, set codes, or percentages — tag `pyqReference` as 'Source not verified — AI Practice Question' and `probabilityTag` as 'AI Practice (Source Not Verified)'."
    )
    raw_q_count = payload.get("questionCount")
    if raw_q_count in (None, "", "board-standard"):
        question_count = board_bp["totalQuestions"]
        is_board_standard = True
    else:
        question_count = max(5, min(int(raw_q_count), 90))
        is_board_standard = False

    raw_max_mcqs = payload.get("maxMcqs")
    if raw_max_mcqs in (None, "", "board-standard"):
        max_mcqs = board_bp["officialMcqs"] if is_board_standard else min(board_bp["officialMcqs"], question_count)
        mcq_mode_label = f"Official Board Blueprint (approx {max_mcqs} MCQs/Assertion-Reason, rest subjective)"
    else:
        max_mcqs = max(0, min(int(raw_max_mcqs), question_count))
        mcq_mode_label = (
            f"ALL {question_count} questions MUST be subjective (0 MCQs; every question must have \"options\": [])"
            if max_mcqs == 0
            else f"AT MOST {max_mcqs} MCQs (with 4 choices in \"options\") AND at least {question_count - max_mcqs} SUBJECTIVE questions (with \"options\": [])."
        )

    high_yield_chapters = []
    if isinstance(analysis_context, dict):
        for ch in (analysis_context.get("chapterWeightage") or [])[:8]:
            if isinstance(ch, dict) and ch.get("chapter"):
                high_yield_chapters.append(
                    f"{ch['chapter']} ({ch.get('weightagePercent', '?')}%)"
                )

    system_instruction = (
        "You are PYQIFY, an official national/state board examination paper setter. "
        "Match the exact standard, rigor, section structure, marks distribution, internal OR choices, "
        "question count, and prescribed syllabus of official sample question papers released by the board. "
        "Respond ONLY with a single valid JSON object."
    )

    context_line = (
        f"- Ground in these top {years}-year ({start_year}–2026) authentic PYQ high-weightage chapters (active in {appearing_year} syllabus): {', '.join(high_yield_chapters)}"
        if high_yield_chapters
        else f"- Ground in the highest-weightage chapters from authentic {exam} papers of the last {years} years ({start_year}–2026) within the {appearing_year} syllabus."
    )
    syllabus_block = format_syllabus_constraints(active_syllabus, appearing_year)
    deleted_topics_block = format_deleted_topics_constraint(exam, subject, appearing_year)

    title_prefix = f"{set_label}: {focus_title} — {exam} ({subject}, {appearing_year})"

    blueprint_guide = board_bp["sectionsGuide"] if is_board_standard else (
        f"Organize {question_count} questions into official-style sections matching {exam} ({mcq_mode_label})."
    )
    avoid_questions = [str(x).strip() for x in (payload.get("avoidQuestions") or []) if str(x).strip()][:45]
    avoid_block = (
        "- ORIGINALITY RULE — DO NOT REPEAT ANY OF THESE QUESTIONS FROM PREVIOUS SETS IN THIS SERIES:\n  * "
        + "\n  * ".join(avoid_questions)
        if avoid_questions
        else ""
    )

    ar_nums = board_bp.get("assertionReasonNumbers") or []
    ar_note = (
        f"- MANDATORY ASSERTION-REASON FORMAT FOR Q{', Q'.join(str(n) for n in ar_nums)}: Each MUST have \"type\": \"Assertion-Reason\", \"questionText\": \"Assertion (A): <statement>\\nReason (R): <statement>\", and \"options\": {json.dumps(exam_configs.STANDARD_AR_OPTIONS)}."
        if is_board_standard and ar_nums
        else ""
    )
    or_hint = (
        "- MANDATORY INTERNAL CHOICE SLOTS: Populate `orQuestion` (`{questionText, stepByStepSolution, correctAnswer}`) on at least: "
        + (", ".join(f"{r['name']} (>={r['minOr']} OR)" for r in (board_bp.get("sectionRules") or []) if r.get("minOr")))
        if is_board_standard and board_bp.get("sectionRules")
        else ""
    )

    prompt = f"""Generate an authentic, official board-standard sample question paper + separate suggested answer key grounded in authentic PYQs from the last {years} years ({start_year}–2026):
- Exam: {exam}
- Subject: {subject}
- Authentic PYQ Archive Basis: Last {years} Years ({start_year}–2026 official board/exam papers)
- Appearing Exam Year: {appearing_year}
- Paper Set / QP Code: {set_label} (QP Code: {qp_code}, {focus_title})
- Set Variation Directive: {directive} (Ensure completely original questions distinct from other sets; never claim historical repetition guarantees future appearance)
- Paper Mode: {paper_mode}
- Target Difficulty: {difficulty}
- Official Blueprint: Max Marks = {board_bp["maxMarks"]}, Duration = {board_bp["durationMinutes"]} minutes
- EXACT Total Questions Required: {question_count}
- Section & Question Structure: {blueprint_guide}
- Question Type Mix Rule: {mcq_mode_label}
{ar_note}
{or_hint}
{weightage_block}
{deleted_topics_block}
{syllabus_block}
{context_line}
{pyq_bank_block}
{avoid_block}
{f"CRITICAL CORRECTION FROM PREVIOUS ATTEMPT: {correction_note}" if correction_note else ""}

Return ONLY a single valid JSON object with this exact schema:
{{
  "paperTitle": "{title_prefix}",
  "setLabel": "{set_label}",
  "qpCode": "{qp_code}",
  "focusTitle": "{focus_title}",
  "exam": "{exam}",
  "subject": "{subject}",
  "appearingYear": "{appearing_year}",
  "difficulty": "{difficulty}",
  "paperMode": "{paper_mode}",
  "durationMinutes": {board_bp["durationMinutes"]},
  "maxMarks": {board_bp["maxMarks"]},
  "generalInstructions": [
    "All questions are compulsory. However, internal choices are provided in select questions.",
    "This question paper strictly follows the {exam} {subject} syllabus for {appearing_year}.",
    "Total Questions: {question_count} | Maximum Marks: {board_bp["maxMarks"]} | Time Allowed: {round(board_bp["durationMinutes"] / 60, 1):g} Hours."
  ],
  "sections": [
    {{
      "sectionName": "Section A",
      "description": "16 questions of 1 mark each (12 MCQs + 4 Assertion-Reason)",
      "questions": [
        {{
          "number": 1,
          "type": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer | Numerical",
          "marks": 1,
          "negativeMarks": 0,
          "chapter": "Prescribed Chapter Name",
          "unit": "Official Unit Name (from CBSE marks weightage table)",
          "difficulty": "Easy | Medium | Hard",
          "probabilityTag": "{'Verified PYQ Match' if verified_pyq_candidates else 'AI Practice (No Local PYQ Archive)'}",
          "pyqReference": "{'Matched Year & Set from Archive' if verified_pyq_candidates else 'Synthesized from Official Blueprint'}",
          "questionText": "Full self-contained question text with ALL numerical values, physical constants (e.g. g = 9.8 m/s², π = 22/7), and complete geometric/circuit descriptions (for Assertion-Reason, include both Assertion (A) and Reason (R); for Case Study, include the brief passage and sub-parts (i), (ii), (iii)). If referencing a figure/circuit/graph, include an accurate inline SVG in `svgDiagram` or structured `diagramSpec`.",
          "svgDiagram": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 360 220' width='340' height='208'>...</svg> or null",
          "diagramSpec": null,
          "stepByStepSolution": "Work out EVERY arithmetic step explicitly from given numbers to final result BEFORE filling options/answer, with mark split e.g. Formula [1/2] -> Substitution -> Final Value [1/2].",
          "correctAnswer": "Exact final value or verbatim matching MCQ option text",
          "options": ["Option A", "Option B", "Option C", "Option D"],
          "orQuestion": null
        }}
      ]
    }}
  ]
}}

STRICT RULES (DO NOT VIOLATE):
1. Number questions sequentially from 1 to {question_count}. Total questions across all sections MUST equal EXACTLY {question_count}.
2. Match the official board section structure, marks per question (so total marks across compulsory questions = {board_bp["maxMarks"]}), and standard rigor.
3. ASSERTION-REASON ENFORCEMENT: Wherever the blueprint specifies Assertion-Reason (e.g., Q19–Q20 in 12th CBSE Maths; Q13–Q16 in 12th CBSE Physics), EVERY such question MUST contain both `"Assertion (A): ..."` and `"Reason (R): ..."` in `questionText`, `"type": "Assertion-Reason"`, and the 4 standard Assertion-Reason options. NEVER place an ordinary MCQ in an Assertion-Reason slot!
4. MANDATORY INTERNAL OR CHOICES: Strictly satisfy every section's minimum `orQuestion` count (e.g., 12th CBSE Maths requires AT LEAST 2 in Section B, 3 in Section C, 2 in Section D, and 2 in Section E via `"orQuestion": {{"questionText": "...", "stepByStepSolution": "...", "correctAnswer": "..."}}` with equal marks & comparable difficulty). ZERO OR choices for JEE/NEET!
5. ZERO INTRA-PAPER DUPLICATION: Every question within Q1..Q{question_count} MUST test a distinct concept/archetype (e.g., NEVER test the same equivalence relation example in both Q1 and Q21).
6. DIAGRAM-BASED QUESTIONS (MANDATORY FOR BOARD FIDELITY): Real CBSE/JKBOSE/JEE/NEET papers include 3–6 figure/circuit/ray/graph-based questions. Enforce these subject minimums:
   - Physics: AT LEAST 4 diagram/circuit/ray/graph questions (spread across MCQ, 2M/3M, and Case Study/5M — e.g. circuit/Wheatstone/LCR, capacitor/resistor network, lens/mirror/prism ray optics, p-n rectifier, magnetic loop, or V-I/photoelectric/energy-level graph).
   - Mathematics: AT LEAST 2 visual graph/region/geometry questions (LPP feasible shaded polygon, Applications of Integrals bounded area graph, piecewise/continuity graph, or vector/geometry figure).
   - Chemistry / Biology / Science / Competitive: AT LEAST 2–3 labeled figures/graphs.
   For EVERY diagram question, you MUST populate EITHER a crisp labeled inline `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="340" height="208">...</svg>` in `"svgDiagram"` (with explicit `stroke="#0f172a"` lines and labels matching `questionText`) OR a compact `"diagramSpec": {{"type": "wheatstone_bridge | lcr_series | resistor_network | capacitor_network | lens | mirror | prism | rectifier | magnetic_loop | energy_levels | vi_graph | lpp_region | area_curves | triangle_geometry", "labels": {{"R1": "...", "V": "..."}}}}`! NEVER refer to an undrawn diagram without supplying `"svgDiagram"` or `"diagramSpec"`.
7. SOLVABILITY & ARITHMETIC ACCURACY (CRITICAL): Design numbers backward from clean exact results so every calculation works cleanly. Always specify `"scalar projection"` or `"vector projection"` explicitly (never unqualified `"projection"`). Every required constant, value, condition, and replacement rule ("with replacement" or "without replacement") MUST appear in `questionText`. For every MCQ, `correctAnswer` MUST match ONE of the 4 strictly unique `options` verbatim.
8. ONLY include topics present in the {appearing_year} syllabus; NEVER ask deleted/excluded topics (including ALL topics listed in Strictly Forbidden Deleted Topics above).
9. Write clean textbook steps in `stepByStepSolution` (2-4 lines with mark-breakup like [1] + [1]) — NEVER write self-talk/notes to yourself. Never label an independently generated key as "Official CBSE Marking Scheme". For multi-part / Case Study questions with `(i)`, `(ii)`, etc., `correctAnswer` MUST state EVERY sub-part's answer `(i) ...; (ii) ...`.
10. Write ALL text strictly in ENGLISH ONLY (NEVER output Hindi/Devanagari characters). Write math in plain readable Unicode (`×`, `÷`, `√`, `π`, `Δ`, `θ`, `Ω`, `→`, `≤`, `≥`, `±`, `²`, `³`, `⁻¹`) — do NOT use raw `$...$` or LaTeX backslash commands.
11. CHAPTER MARKS ALLOCATION: Distribute compulsory question marks strictly according to the Official CBSE Unit/Chapter Marks Weightage table above (and total marks across all compulsory questions = {board_bp["maxMarks"]}).
"""
    return system_instruction, prompt


def count_paper_questions(paper: dict) -> tuple[int, int, int]:
    """Return (total_questions, mcq_count, subjective_count) for a generated paper."""
    total = 0
    mcqs = 0
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            total += 1
            opts = q.get("options") or []
            qtype = str(q.get("type") or "").lower()
            if (isinstance(opts, list) and len(opts) > 0) or ("mcq" in qtype and "non-mcq" not in qtype):
                mcqs += 1
    return total, mcqs, max(0, total - mcqs)


def enforce_mcq_consistency(paper: dict) -> dict:
    """Normalize math symbols, deduplicate options if needed, and align MCQ correctAnswer."""
    paper = docx_exporter.normalize_paper_math(paper)
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            opts = q.get("options") or []
            if not opts:
                continue
            ans = str(q.get("correctAnswer") or "").strip()
            m = re.fullmatch(r"(?:option\s*)?\(?([A-Da-d])\)?\.?", ans)
            if m:
                idx = ord(m.group(1).upper()) - 65
                if 0 <= idx < len(opts):
                    q["correctAnswer"] = opts[idx]
                    continue
            m2 = re.match(r"^\(?([A-Da-d])[).:]\s*(.+)$", ans)
            if m2:
                idx = ord(m2.group(1).upper()) - 65
                if 0 <= idx < len(opts):
                    q["correctAnswer"] = opts[idx]
                    continue
            # Case-insensitive or whitespace match to exact option string
            ans_norm = re.sub(r"\s+", " ", ans).lower()
            for opt in opts:
                if re.sub(r"\s+", " ", str(opt)).strip().lower() == ans_norm:
                    q["correctAnswer"] = opt
                    break
    return paper


def _audit_question_batch(
    api_key: str,
    audit_model: str,
    exam: str,
    subject: str,
    appearing_year: str,
    batch: list[dict],
) -> list[dict]:
    """Independently re-solve a batch of questions at T=0 with internal scratchpad + back-substitution."""
    deleted_block = format_deleted_topics_constraint(exam, subject, appearing_year)
    sys_inst = (
        "You are a senior CBSE/Board Exam Chief Moderator and Mathematician. "
        "Independently re-solve and adversarially check EVERY question before emitting the answer key. Respond ONLY with valid JSON."
    )
    prompt = f"""Perform a strict zero-error moderation audit on EVERY question below for {exam} {subject} ({appearing_year}).
{deleted_block}

For EACH question (and its `orQuestion` if present):
1. WRITE `auditorCheck` FIRST (private verification notes — NOT shown in student PDF):
   - Check CBSE {appearing_year} syllabus compliance (if it asks a deleted topic like Cyclotron, Potentiometer, Metre Bridge, Planes, Rolle's/MVT, Tangents & Normals, Binomial Distribution, Solid State, etc., mark it FLAWED and replace it cleanly inside the SAME `unit` & `chapter`!).
   - Check solvability & clarity: Are ALL numerical constants, conditions, "with/without replacement" rules, and data explicitly stated? Is there ANY typo/underdetermined equation (like `[x+y, 2] = [5, 2]` instead of `[x+y, y] = [5, 2]`) or grammatical error? If flawed, fix the question completely via `fixedQuestionText` — NEVER excuse a broken question inside the solution!
   - Re-solve independently from scratch AND BACK-SUBSTITUTE / CROSS-CHECK your answer (plug `(x, y, z)` back into all 3 equations, differentiate antiderivatives, verify sign conventions and units).
2. `fixedQuestionText`: Clean corrected question text if flawed/ambiguous/deleted-topic/grammatically broken, else `null`.
3. `fixedOptions`: For MCQs, 4 distinct mathematically sound options (for Assertion-Reason, check Assertion truth, Reason truth, and explanation validity cleanly), else `null`.
4. `verifiedSolution`: Write ONLY crisp CBSE Marking Scheme textbook steps (zero meta-chatter! NEVER write "Wait,", "Note:", "Original answer was wrong", "assuming typo", or "The original solution was correct"). Cover every `(i)`, `(ii)`, `(iii)` sub-part clearly.
5. `verifiedCorrectAnswer` (WRITTEN LAST — MUST MATCH `verifiedSolution`'s EXACT FINAL RESULT):
   - Never contradict `verifiedSolution`!
   - For MCQs, MUST copy the exact string from `fixedOptions` (or original `options`).
   - For multi-part / Case Studies with `(i), (ii)...`, list EVERY sub-part's final answer `(i) ...; (ii) ...` (NEVER write `"See stepByStepSolution"`).
6. `fixedOrQuestion`: If `orQuestion` exists, audit it with the exact same rigor (syllabus, solvability, back-substitution, clean textbook steps, consistent answer) and return `{{"questionText": "...", "stepByStepSolution": "...", "correctAnswer": "..."}}` with all 3 fields non-empty whenever any field is missing, flawed, or imprecise; else `null`.
7. `verificationExpr` (OPTIONAL DETERMINISTIC PROOF): Whenever a question involves numerical/symbolic calculus, algebra, determinant, matrix, vector, or Physics formula computation, provide `{{"kind": "eval | diff | integrate | definite_integrate | limit | det | physics_formula", "expr": "SymPy-parseable expression e.g. 3*x**2 or V/R", "var": "x", "bounds": [0, 1], "at": null, "vars": {{"V": 12, "R": 4}}, "expected": "exact numeric or algebraic value matching verifiedCorrectAnswer"}}` so SymPy can independently execute & prove it! Use `null` only for purely qualitative/proof questions.

Questions batch:
{json.dumps(batch, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "results": [
    {{
      "number": 1,
      "auditorCheck": "scratchpad: solved step-by-step + back-substitution/syllabus check",
      "fixedQuestionText": null,
      "fixedOptions": null,
      "verifiedSolution": "clean CBSE textbook Marking Scheme steps (NO meta-chatter)",
      "verifiedCorrectAnswer": "exact final answer matching verifiedSolution and verbatim MCQ option",
      "fixedOrQuestion": null,
      "diagramSpec": null,
      "svgDiagram": null,
      "verificationExpr": null
    }}
  ]
}}
Rules:
- Return one entry in `results` for EVERY question number in the batch.
- CRITICAL: If any item includes a non-empty `detectedIssues` field, you MUST NOT leave the faulty field as `null` — explicitly fix EVERY listed issue:
  * If `detectedIssues` mentions unseen diagram/figure/graph: either supply a crisp labeled `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 220" width="340" height="208">...</svg>` in `svgDiagram` (or structured `diagramSpec`) matching all values in `questionText`, OR rewrite `fixedQuestionText` self-contained without needing an external figure!
  * If `detectedIssues` mentions Assertion-Reason: rewrite `fixedQuestionText` to start with "Assertion (A): <true/false mathematical or physical statement>\nReason (R): <supporting or false statement>", set `fixedOptions` to exact standard 4 A-R choices {json.dumps(exam_configs.STANDARD_AR_OPTIONS)}, and set `verifiedCorrectAnswer` verbatim to the verified option.
  * If `detectedIssues` mentions internal OR choice: provide a full equivalent `fixedOrQuestion` `{{"questionText": "...", "stepByStepSolution": "...", "correctAnswer": "..."}}` within the same unit & marks.
  * If `detectedIssues` mentions redundant/overlap: replace `fixedQuestionText`, `verifiedSolution`, `verifiedCorrectAnswer` with a completely fresh subtopic in the same unit & chapter.
  * If `detectedIssues` mentions Duplicate MCQ options or projection/replacement ambiguity: fix all options/wording explicitly.
- Write all math in crisp plain Unicode (×, ÷, √, π, ±, ≤, ≥, ≠, ∈, △, ∠, ², ³, ⁻¹) — NO `$` or LaTeX backslashes."""

    res, _ = call_nemotron_with_search(
        api_key=api_key,
        model=audit_model,
        prompt=prompt,
        system_instruction=sys_inst,
        temperature=0.0,
        timeout=75,
        use_search=False,
    )
    return res.get("results") or []


def critic_verify_paper(api_key: str, model: str, paper: dict, appearing_year: str) -> tuple[dict, list[dict]]:
    """Final whole-paper adversarial critic pass inspecting Q+Options+Ans+Sol together before export."""
    audit_model = DEFAULT_MODEL if "lite" in str(model).lower() else model
    exam = str(paper.get("exam") or "")
    subject = str(paper.get("subject") or "")
    deleted_block = format_deleted_topics_constraint(exam, subject, appearing_year)
    flagged = {r["number"]: "; ".join(r["reasons"]) for r in find_integrity_issues(paper)}
    compact = []
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            compact.append(
                {
                    "number": q.get("number"),
                    "unit": q.get("unit"),
                    "chapter": q.get("chapter"),
                    "type": q.get("type"),
                    "marks": q.get("marks"),
                    "hasDiagram": verifiers._question_has_rendered_diagram(q),
                    "flaggedWarnings": flagged.get(q.get("number"), ""),
                    "questionText": q.get("questionText"),
                    "options": q.get("options") or [],
                    "correctAnswer": q.get("correctAnswer"),
                    "stepByStepSolution": q.get("stepByStepSolution"),
                    "orQuestion": q.get("orQuestion"),
                }
            )
    if not compact:
        return paper, []

    sys_inst = (
        "You are an independent adversarial board-exam reviewer checking a finished sample paper PDF for ZERO defects. "
        "Catch EVERY mistake in questions, calculations, answer keys, writing/grammar, ambiguity, or deleted CBSE syllabus topics. Respond ONLY with JSON."
    )
    prompt = f"""Inspect this complete {exam} {subject} ({appearing_year}) sample paper & marking scheme as a strict external critic.
{deleted_block}

Find ANY remaining defect in ANY question or OR-question:
A) WRONG ANSWER / CONTRADICTION: Does `correctAnswer` contradict `stepByStepSolution` or MCQ `options`? Does plugging `(x, y, z)` / values / derivatives back into the question FAIL? Is an Assertion-Reason answer wrong?
B) BROKEN / UNSOLVABLE / AMBIGUOUS QUESTION: Missing constants/values? Underdetermined equation? Probability draw missing "with/without replacement"? Unseen diagram reference? Deleted CBSE syllabus topic? Any grammar/writing typo? (If flawed or deleted topic, replace `fixedQuestionText` cleanly inside the SAME `unit` and `chapter`!)
C) INCOMPLETE OR UNPROFESSIONAL WRITING: Does `stepByStepSolution` contain AI meta-notes ("Wait", "Note:", "Original answer...", "The original solution was correct")? Is `correctAnswer` `"See stepByStepSolution"` or missing `(i)`/`(ii)` sub-part answers? Clean it completely!

Complete paper questions:
{json.dumps(compact, ensure_ascii=False)}

CRITICAL INSTRUCTION:
1. First, in `"checked"`, examine EVERY question Q1..QN one-by-one in order: extract the exact final value/option stated at the end of `stepByStepSolution` into `"solFinal"`, compare it against `correctAnswer` (`"ans"`), and mark `"ok": false` if there is ANY mismatch (e.g., solution ends with `= C` while `correctAnswer` is `'2C'`), missing sub-part, deleted topic, ambiguity, or bad writing!
2. Second, in `"fixes"`, output a complete corrected object for EVERY question where `"ok": false` (or `"fixes": []` ONLY if ALL questions in `"checked"` have `"ok": true`).

Return ONLY valid JSON:
{{
  "checked": [
    {{"n": 1, "solFinal": "final result from solution", "ans": "current correctAnswer", "ok": true}}
  ],
  "fixes": [
    {{
      "number": 1,
      "auditorCheck": "exact defect found and verified correction",
      "fixedQuestionText": "only if questionText needed fixing, else null",
      "fixedOptions": ["..."] or null,
      "verifiedSolution": "clean CBSE textbook solution (NO meta-chatter)",
      "verifiedCorrectAnswer": "exact final answer matching verifiedSolution and all sub-parts / verbatim MCQ option",
      "fixedOrQuestion": null
    }}
  ]
}}"""

    res, _ = call_nemotron_with_search(
        api_key=api_key,
        model=audit_model,
        prompt=prompt,
        system_instruction=sys_inst,
        temperature=0.0,
        timeout=75,
        use_search=False,
    )
    fixes = res.get("fixes") or []
    fix_map = {it["number"]: it for it in fixes if isinstance(it, dict) and it.get("number") is not None}
    if fix_map:
        _apply_audit_items(paper, fix_map)
        paper = enforce_mcq_consistency(paper)
    return paper, fixes


UNSOLVABLE_FIGURE_RE = re.compile(
    r"\b(?:shown in (?:the )?(?:figure|diagram|graph)|(?:given|adjacent|following|above|below) (?:figure|diagram|graph)|figure (?:below|above|given)|refer to (?:the )?(?:figure|diagram|graph))\b",
    re.IGNORECASE,
)
RAW_LATEX_OR_CTRL_RE = re.compile(r"[\x08\x09\x0c\x0d]|\\[A-Za-z]+|\$")
CHATTER_RE = re.compile(
    r"\b(?:wait,|the original (?:solution|answer|question)|original (?:answer|solution|question) .{0,45}(?:incorrect|wrong|correct)|assuming .{0,45}was intended|underdetermined|typo in the|cannot be solved|note:\s*original|see stepbystepsolution|refer to solution|derivation steps shown|given in solution)\b",
    re.IGNORECASE,
)
AMBIGUOUS_PROB_RE = re.compile(
    r"\b(?:balls|cards|marbles|items)\s+(?:are|is)\s+drawn\b",
    re.IGNORECASE,
)


def find_integrity_issues(paper: dict) -> list[dict]:
    """Deterministically detect unsolvable, deleted-topic, chatter, incomplete, or MCQ-mismatched questions."""
    issues: list[dict] = []
    deleted_data = resolve_deleted_cbse_topics(paper.get("exam") or "", paper.get("subject") or "")
    deleted_res = [re.compile(p, re.IGNORECASE) for p in deleted_data.get("patterns") or []]

    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            num = q.get("number")
            q_reasons: list[str] = []
            q_text = str(q.get("questionText") or "").strip()
            ans = str(q.get("correctAnswer") or "").strip()
            sol = str(q.get("stepByStepSolution") or "").strip()
            opts = q.get("options") or []

            if not q_text or not ans or not sol:
                q_reasons.append("Missing questionText, correctAnswer, or stepByStepSolution")
            if UNSOLVABLE_FIGURE_RE.search(q_text) and not verifiers._question_has_rendered_diagram(q):
                q_reasons.append("References unseen diagram/figure/graph")
            if CHATTER_RE.search(q_text) or CHATTER_RE.search(ans) or CHATTER_RE.search(sol):
                q_reasons.append("Contains meta-commentary or placeholder answer instead of clean CBSE textbook text")
            if AMBIGUOUS_PROB_RE.search(q_text) and not re.search(
                r"\b(?:with replacement|without replacement|simultaneously|one by one without|successively without)\b",
                q_text,
                re.IGNORECASE,
            ):
                q_reasons.append("Probability draw missing explicit 'with replacement' or 'without replacement' condition")
            if re.search(r"\(i\).*\(ii\)", q_text, re.DOTALL | re.IGNORECASE) and ans:
                if not re.search(r"\(i\)|;", ans, re.IGNORECASE):
                    q_reasons.append("Multi-part answer must cover every sub-part (i), (ii), etc.")
            for dre in deleted_res:
                if dre.search(q_text):
                    q_reasons.append("References a deleted/rationalised CBSE syllabus topic")
                    break

            if opts:
                norm_opts = [re.sub(r"\s+", " ", str(o)).strip().lower() for o in opts]
                if len(set(norm_opts)) < len(opts):
                    q_reasons.append("Duplicate MCQ options")
                if ans not in opts:
                    q_reasons.append("MCQ correctAnswer does not match any option verbatim")
            or_q = q.get("orQuestion")
            if isinstance(or_q, dict) and or_q.get("questionText"):
                oq_text = str(or_q.get("questionText") or "")
                oq_ans = str(or_q.get("correctAnswer") or "").strip()
                oq_sol = str(or_q.get("stepByStepSolution") or "").strip()
                if UNSOLVABLE_FIGURE_RE.search(oq_text) and not verifiers._question_has_rendered_diagram(or_q):
                    q_reasons.append("OR question references unseen diagram/figure/graph")
                if not oq_ans or not oq_sol:
                    q_reasons.append("OR question missing answer or solution")
                if CHATTER_RE.search(oq_text) or CHATTER_RE.search(oq_ans) or CHATTER_RE.search(oq_sol):
                    q_reasons.append("OR question contains meta-commentary or placeholder")
                for dre in deleted_res:
                    if dre.search(oq_text):
                        q_reasons.append("OR question references a deleted/rationalised CBSE syllabus topic")
                        break
                for ofv in (oq_text, oq_ans, oq_sol):
                    if RAW_LATEX_OR_CTRL_RE.search(ofv):
                        q_reasons.append("OR question contains unnormalized LaTeX or control characters")
                        break

            for field_val in [q_text, ans, sol] + list(opts):
                if RAW_LATEX_OR_CTRL_RE.search(str(field_val)):
                    q_reasons.append("Contains unnormalized LaTeX or control characters")
                    break

            if q_reasons:
                issues.append({"number": num, "reasons": q_reasons})
    return issues


def _apply_audit_items(paper: dict, verified_by_num: dict) -> int:
    """Apply audited fields onto matching question numbers and return count of modified questions."""
    patched_count = 0
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            item = verified_by_num.get(q.get("number"))
            if not item:
                continue
            changed = False
            if item.get("fixedQuestionText"):
                q["questionText"] = item["fixedQuestionText"]
                changed = True
            if isinstance(item.get("fixedOptions"), list) and len(item["fixedOptions"]) >= 2:
                q["options"] = item["fixedOptions"]
                changed = True
            new_ans = item.get("verifiedCorrectAnswer")
            if new_ans is not None and str(new_ans).strip():
                if str(new_ans).strip() != str(q.get("correctAnswer") or "").strip():
                    changed = True
                q["correctAnswer"] = new_ans
            new_sol = item.get("verifiedSolution")
            if new_sol and str(new_sol).strip():
                q["stepByStepSolution"] = new_sol
            if isinstance(item.get("verificationExpr"), dict) and item["verificationExpr"].get("expr"):
                q["verificationExpr"] = item["verificationExpr"]
            if isinstance(item.get("diagramSpec"), dict) and item["diagramSpec"].get("type"):
                q["diagramSpec"] = item["diagramSpec"]
            svg_val = str(item.get("svgDiagram") or "").strip()
            if svg_val.startswith("<svg") and "</svg>" in svg_val and "<script" not in svg_val.lower():
                q["svgDiagram"] = svg_val
                changed = True
            if isinstance(item.get("fixedOrQuestion"), dict) and item["fixedOrQuestion"]:
                existing_or = dict(q.get("orQuestion") or {}) if isinstance(q.get("orQuestion"), dict) else {}
                for k, v in item["fixedOrQuestion"].items():
                    if v is not None and str(v).strip():
                        existing_or[k] = v
                if existing_or.get("questionText"):
                    q["orQuestion"] = existing_or
                    changed = True
            if changed:
                patched_count += 1
    docx_exporter.normalize_paper_math(paper)
    return patched_count


def audit_and_repair_paper(api_key: str, model: str, paper: dict, appearing_year: str, job_id: str = "") -> dict:
    """Independently re-solve every question in parallel batches at T=0, then run integrity repair."""
    paper = enforce_mcq_consistency(paper)
    audit_model = resolve_stage_model(model, "audit")
    compact_questions = []
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            compact_questions.append(
                {
                    "number": q.get("number"),
                    "unit": q.get("unit"),
                    "chapter": q.get("chapter"),
                    "type": q.get("type"),
                    "marks": q.get("marks"),
                    "hasDiagram": verifiers._question_has_rendered_diagram(q),
                    "questionText": q.get("questionText"),
                    "options": q.get("options") or [],
                    "correctAnswer": q.get("correctAnswer"),
                    "stepByStepSolution": q.get("stepByStepSolution"),
                    "orQuestion": q.get("orQuestion"),
                }
            )

    if not compact_questions:
        return paper

    batches = [compact_questions[i : i + 17] for i in range(0, len(compact_questions), 17)]
    _set_job_progress(
        job_id,
        "Stage 3/4 · Auditing Math & Keys",
        f"Independently re-solving {len(compact_questions)} questions across {len(batches)} parallel T=0 batch(es)...",
    )
    verified_by_num: dict = {}
    batches_ok = 0

    def _audit_with_retry(b: list[dict]) -> list[dict]:
        for r_try in range(2):
            try:
                return _audit_question_batch(
                    api_key,
                    audit_model,
                    paper.get("exam") or "",
                    paper.get("subject") or "",
                    appearing_year,
                    b,
                )
            except Exception:
                if r_try == 1:
                    raise
                time.sleep(0.8)
        return []

    with ThreadPoolExecutor(max_workers=min(3, len(batches))) as pool:
        futs = [pool.submit(_audit_with_retry, b) for b in batches]
        for fut in as_completed(futs):
            try:
                items = fut.result()
                batches_ok += 1
                for item in items:
                    if isinstance(item, dict) and item.get("number") is not None:
                        verified_by_num[item["number"]] = item
            except Exception:
                pass

    patched_count = _apply_audit_items(paper, verified_by_num)
    paper = enforce_mcq_consistency(paper)

    # Final adversarial whole-paper critic pass with 1 retry on transient failure
    _set_job_progress(
        job_id,
        "Stage 4/4 · Final Critic Verification",
        f"Running whole-paper adversarial critic & consistency check on {len(compact_questions)} questions...",
    )
    critic_ok = False
    for _ in range(2):
        try:
            paper, critic_fixes = critic_verify_paper(api_key, audit_model, paper, appearing_year)
            patched_count += len(critic_fixes)
            critic_ok = True
            break
        except Exception:
            pass

    # Targeted final repair loop (up to 2 rounds) combining deterministic integrity + QA blockers (A-R slots, OR deficits, redundancies)
    def _collect_repair_targets(p_obj: dict, qa_obj: dict) -> list[dict]:
        err_map: dict[int, list[str]] = {}
        q_lookup: dict[int, dict] = {}
        for sec in p_obj.get("sections") or []:
            for q in sec.get("questions") or []:
                try:
                    q_lookup[int(q.get("number"))] = q
                except (TypeError, ValueError):
                    pass

        for r in find_integrity_issues(p_obj):
            err_map.setdefault(int(r["number"]), []).extend(r["reasons"])
        for cerr in qa_obj.get("criticalErrors") or []:
            s_err = str(cerr)
            m_q = re.match(r"Q(\d+)\b", s_err)
            if m_q:
                err_map.setdefault(int(m_q.group(1)), []).append(s_err)
            m_sec = re.match(r"(Section\s+[A-E]):\s*missing mandatory internal OR choices \(found (\d+), required at least (\d+)\)", s_err)
            if m_sec:
                sec_name, found_or, req_or = m_sec.group(1), int(m_sec.group(2)), int(m_sec.group(3))
                need = max(0, req_or - found_or)
                for sec in p_obj.get("sections") or []:
                    if sec_name.lower() in str(sec.get("sectionName") or "").lower():
                        for q in sec.get("questions") or []:
                            if need <= 0:
                                break
                            if not exam_configs._question_has_or_choice(q):
                                err_map.setdefault(int(q["number"]), []).append(f"Add mandatory equivalent internal OR choice (`fixedOrQuestion`) in {sec_name}")
                                need -= 1
        missing_chs = (qa_obj.get("patternStats") or {}).get("missingChapters") or []
        for idx_r, r_info in enumerate(qa_obj.get("redundancies") or []):
            q1_num = r_info.get("q1")
            q2_num = r_info.get("q2")
            if q2_num:
                q1_txt = str((q_lookup.get(int(q1_num)) or {}).get("questionText") or "")[:95]
                alt_ch = missing_chs[idx_r % len(missing_chs)] if missing_chs else "a completely distinct subtopic/theorem inside the same unit"
                err_map.setdefault(int(q2_num), []).append(
                    f"CRITICAL REDUNDANCY WITH Q{q1_num} ('{q1_txt}'): Rewrite Q{q2_num} FROM SCRATCH using {alt_ch} so it has ZERO overlap with Q{q1_num}."
                )
        return [{"number": k, "reasons": list(dict.fromkeys(v))} for k, v in err_map.items()]

    qa_report = verifiers.audit_and_score_paper_quality(paper, pyq_bank=PYQ_BANK)
    remaining = _collect_repair_targets(paper, qa_report)

    for _ in range(2):
        if not remaining:
            break
        flagged_nums = {r["number"] for r in remaining}
        reasons_by_num = {r["number"]: "; ".join(r["reasons"]) for r in remaining}
        flagged_batch = []
        for sec in paper.get("sections") or []:
            for q in sec.get("questions") or []:
                if q.get("number") in flagged_nums:
                    flagged_batch.append(
                        {
                            "number": q.get("number"),
                            "unit": q.get("unit"),
                            "chapter": q.get("chapter"),
                            "type": "Assertion-Reason" if any("Assertion-Reason" in r for r in reasons_by_num.get(q.get("number"), "").split(";")) else q.get("type"),
                            "marks": q.get("marks"),
                            "hasDiagram": verifiers._question_has_rendered_diagram(q),
                            "detectedIssues": reasons_by_num.get(q.get("number"), ""),
                            "questionText": q.get("questionText"),
                            "options": q.get("options") or [],
                            "correctAnswer": q.get("correctAnswer"),
                            "stepByStepSolution": q.get("stepByStepSolution"),
                            "orQuestion": q.get("orQuestion"),
                        }
                    )
        try:
            fix_items = _audit_question_batch(
                api_key,
                audit_model,
                paper.get("exam") or "",
                paper.get("subject") or "",
                appearing_year,
                flagged_batch,
            )
            fix_map = {it["number"]: it for it in fix_items if isinstance(it, dict) and it.get("number") is not None}
            patched_count += _apply_audit_items(paper, fix_map)
            # Ensure repaired Assertion-Reason slots hold canonical A-R type & standard options if A/R text exists
            for sec in paper.get("sections") or []:
                for q in sec.get("questions") or []:
                    if "assertion" in str(reasons_by_num.get(q.get("number"), "")).lower() and re.search(r"Assertion\s*(?:\(\s*A\s*\))?\s*:", str(q.get("questionText") or ""), re.I):
                        q["type"] = "Assertion-Reason"
                        if not q.get("options") or not any("explanation" in str(o).lower() for o in q.get("options") or []):
                            q["options"] = list(exam_configs.STANDARD_AR_OPTIONS)
            paper = enforce_mcq_consistency(paper)
            qa_report = verifiers.audit_and_score_paper_quality(paper, pyq_bank=PYQ_BANK)
            remaining = _collect_repair_targets(paper, qa_report)
        except Exception:
            break

    paper["practiceDisclaimer"] = "PRACTICE SAMPLE PAPER (AI-GENERATED RESEARCH MATERIAL — NOT AN OFFICIAL EXAMINATION PAPER)"
    mode_up = f"{paper.get('paperMode') or ''} {paper.get('focusTitle') or ''} {paper.get('paperTitle') or ''}".upper()
    if "PREDICTED" in mode_up:
        paper["predictionDisclaimer"] = (
            "PREDICTED PRACTICE DISCLOSURE: Grounded in historical chapter weightage and recurring trends only; "
            "NO question is guaranteed to appear in the board examination."
        )
    paper["answerKeyTitle"] = (
        f"OFFICIAL MARKING SCHEME & SOLUTIONS ({paper.get('qpCode') or paper.get('setLabel') or 'SET-A'})"
        if paper.get("sourceOrigin") == "official_board_sqp"
        else f"SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS ({paper.get('qpCode') or paper.get('setLabel') or 'SET-A'})"
    )
    paper["qualityReport"] = qa_report
    paper["auditMeta"] = {
        "verified": batches_ok == len(batches) and critic_ok and qa_report["ready"],
        "criticVerified": critic_ok,
        "auditedBatches": batches_ok,
        "totalBatches": len(batches),
        "patchedCount": patched_count,
        "remainingIssues": remaining,
        "qualityScore": qa_report["score"],
    }
    return paper


def rebalance_cbse_unit_weightage(
    api_key: str,
    model: str,
    paper: dict,
    cbse_weightage: list[dict],
    appearing_year: str,
    mismatch_reason: str,
    subject: str = "",
) -> dict:
    """Replace only over/under-allocated unit questions so official CBSE unit marks match exactly."""
    roster = []
    for sec in paper.get("sections") or []:
        sec_name = sec.get("sectionName") or sec.get("name") or ""
        for q in sec.get("questions") or []:
            roster.append(
                {
                    "number": q.get("number"),
                    "section": sec_name,
                    "marks": q.get("marks"),
                    "type": q.get("type"),
                    "unit": q.get("unit"),
                    "chapter": q.get("chapter"),
                }
            )
    weightage_block = format_weightage_constraints(cbse_weightage, subject or str(paper.get("subject") or ""))
    prompt = f"""Fix the unit weightage distribution in this generated {paper.get('exam', '12th CBSE')} {paper.get('subject', '')} ({appearing_year}) sample paper.

Detected unit marks error:
{mismatch_reason}

{weightage_block}

Current question roster:
{json.dumps(roster, ensure_ascii=False)}

TASK:
1. Keep the EXACT same question numbers, section placements, marks per question number, and question types (e.g., if replacing a 1-mark MCQ, output a 1-mark MCQ with 4 distinct options; if replacing a 3-mark subjective question, output a 3-mark subjective question with options: []).
2. Replace ONLY the minimum set of questions needed from over-allocated units with brand-new, self-contained, 100% solvable CBSE board questions from the under-allocated units so that EVERY official unit matches its EXACT required marks AND the exact `unit` string from the table above.
3. For every replacement question, solve it step-by-step FIRST before finalizing options and correctAnswer (and copy the exact matching option string into correctAnswer for MCQs).
4. Include any existing question whose `unit` label merely needs normalization (if its content already belongs to the target unit) or write a completely new question belonging to the target unit.

Return ONLY valid JSON:
{{
  "replacements": [
    {{
      "number": 1,
      "unit": "exact unit string from table",
      "chapter": "chapter name",
      "type": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer | Numerical",
      "marks": 1,
      "questionText": "clean Unicode math text (NO LaTeX backslashes or $ signs, NO unseen figures)",
      "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."] or [],
      "stepByStepSolution": "complete verified calculation/derivation",
      "correctAnswer": "for MCQ exact string from options; for subjective final answer",
      "orQuestion": null
    }}
  ]
}}"""
    repaired, _ = call_nemotron_with_search(
        api_key=api_key,
        model=model,
        prompt=prompt,
        system_instruction=(
            "You are a CBSE Board Paper Moderation Specialist. Fix unit marks mismatches by supplying "
            "mathematically verified replacement questions matching exact marks and units. Respond ONLY with JSON."
        ),
        temperature=0.1,
        timeout=90,
        use_search=False,
    )
    norm_rep = docx_exporter.normalize_paper_math(
        {"sections": [{"questions": [q for q in (repaired.get("replacements") or []) if isinstance(q, dict)]}]}
    )
    by_num = {
        int(q["number"]): q
        for q in norm_rep["sections"][0]["questions"]
        if q.get("number") is not None
    }
    if not by_num:
        return paper
    for sec in paper.get("sections") or []:
        new_qs = []
        for q in sec.get("questions") or []:
            try:
                num = int(q.get("number"))
            except (TypeError, ValueError):
                new_qs.append(q)
                continue
            if num in by_num:
                rep = dict(by_num[num])
                rep["number"] = q.get("number")
                rep["marks"] = q.get("marks")
                rep["type"] = rep.get("type") or q.get("type")
                new_qs.append(rep)
            else:
                new_qs.append(q)
        sec["questions"] = new_qs
    return enforce_mcq_consistency(paper)


def verify_papers_bundle(api_key: str, model: str, papers: list[dict], appearing_year: str, force: bool = False) -> list[dict]:
    """Audit and repair any unverified or flagged papers across a 1..5 paper bundle before export."""
    verified_papers = list(papers)
    to_verify = []
    for idx, p in enumerate(verified_papers):
        p = enforce_mcq_consistency(p)
        issues = find_integrity_issues(p)
        already_ok = bool((p.get("auditMeta") or {}).get("verified")) and len(issues) == 0
        if force or not already_ok:
            to_verify.append((idx, p))
        else:
            verified_papers[idx] = p

    if to_verify:
        with ThreadPoolExecutor(max_workers=min(2, len(to_verify))) as pool:
            futs = {
                pool.submit(audit_and_repair_paper, api_key, model, p, p.get("appearingYear") or appearing_year): idx
                for idx, p in to_verify
            }
            for fut in as_completed(futs):
                idx = futs[fut]
                verified_papers[idx] = fut.result()

    # Cross-set structural uniqueness warning/metadata across Sets A–E
    cross_dups = verifiers.audit_cross_set_uniqueness(verified_papers)
    if cross_dups:
        for p in verified_papers:
            qa = p.get("qualityReport") or {}
            qa.setdefault("warnings", []).append(
                f"Cross-set structural similarity noted between {cross_dups[0]['set1']} Q{cross_dups[0]['q1']} and {cross_dups[0]['set2']} Q{cross_dups[0]['q2']}."
            )
            p["qualityReport"] = qa

    return verified_papers


def validate_and_annotate_paper(
    paper: dict,
    expected_questions: int,
    max_mcqs: int,
    appearing_year: str,
    allow_tolerance: bool = False,
    cbse_weightage: list[dict] = None,
) -> dict:
    """Ensure paper obeys question count, max MCQ cap, and official CBSE unit marks."""
    total, mcqs, subjective = count_paper_questions(paper)
    if allow_tolerance:
        if abs(total - expected_questions) > 3:
            raise ValueError(
                f"Generated paper had {total} questions instead of ~{expected_questions}."
            )
    elif total != expected_questions:
        raise ValueError(
            f"Generated paper had {total} questions instead of {expected_questions}."
        )
    if mcqs > max_mcqs:
        raise ValueError(
            f"Generated paper had {mcqs} MCQs, exceeding maximum allowed {max_mcqs}."
        )

    total_marks = 0
    unit_marks: dict[str, int] = {}
    for sec in paper.get("sections") or []:
        for q in sec.get("questions") or []:
            m = int(q.get("marks") or 0)
            total_marks += m
            u_key = str(q.get("unit") or q.get("chapter") or "General").strip()
            unit_marks[u_key] = unit_marks.get(u_key, 0) + m

    if cbse_weightage:
        expected_total_marks = sum(int(u["marks"]) for u in cbse_weightage)
        if total_marks != expected_total_marks:
            raise ValueError(
                f"Total marks across questions was {total_marks} instead of official {expected_total_marks}."
            )
        mismatches = []
        for u in cbse_weightage:
            target_unit = u["unit"]
            target_prefix = target_unit.split(":")[0].strip().lower()
            actual = unit_marks.get(target_unit)
            if actual is None:
                actual = sum(
                    val for k, val in unit_marks.items()
                    if target_unit.lower() in k.lower() or k.lower() in target_unit.lower() or k.lower().startswith(target_prefix)
                )
            if actual != int(u["marks"]):
                mismatches.append(f"{target_unit}: got {actual}M, required {u['marks']}M")
        if mismatches:
            raise ValueError(
                "Official CBSE unit marks mismatch (" + "; ".join(mismatches) + "). Adjust question units/splits to match EXACTLY."
            )

    paper["appearingYear"] = paper.get("appearingYear") or appearing_year
    paper["unitWeightageSummary"] = unit_marks
    paper["compositionStats"] = {
        "totalQuestions": total,
        "mcqCount": mcqs,
        "subjectiveCount": subjective,
        "totalMarks": total_marks,
        "appearingYear": appearing_year,
    }
    return paper


def merge_grounding(grounding_list: list[dict]) -> dict:
    """Merge searchQueries, fallback notes, and deduplicate webSources across multiple calls."""
    seen_queries = set()
    queries = []
    seen_urls = set()
    sources = []
    fallback_note = ""
    effective_model = ""

    for g in grounding_list:
        if not isinstance(g, dict):
            continue
        if g.get("fallbackNote") and not fallback_note:
            fallback_note = g["fallbackNote"]
        if g.get("effectiveModel") and not effective_model:
            effective_model = g["effectiveModel"]
        for q in g.get("searchQueries") or []:
            if q and q not in seen_queries:
                seen_queries.add(q)
                queries.append(q)
        for s in g.get("webSources") or []:
            url = (s or {}).get("url") or ""
            if url and url not in seen_urls:
                seen_urls.add(url)
                sources.append(s)

    merged = {"searchQueries": queries, "webSources": sources}
    if effective_model:
        merged["effectiveModel"] = effective_model
    if fallback_note:
        merged["fallbackNote"] = fallback_note
    return merged


def generate_multiple_papers(api_key: str, model: str, payload: dict) -> tuple[list[dict], dict, dict]:
    """Fetch appearing-year syllabus if absent, then generate 1 to 5 official-standard papers in parallel."""
    exam = str(payload.get("exam") or "12th CBSE").strip()
    subject = str(payload.get("subject") or "Physics").strip()
    paper_count = int(payload.get("paperCount") or 5)
    paper_count = max(1, min(paper_count, 5))
    appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()

    job_id = str(payload.get("jobId") or "").strip()
    syllabus_ctx = payload.get("syllabusContext")
    groundings: list[dict] = []
    if not isinstance(syllabus_ctx, dict) or not syllabus_ctx.get("includedUnits"):
        _set_job_progress(job_id, "Stage 1/4 · Syncing Syllabus", f"Fetching {appearing_year} official {exam} {subject} syllabus...")
        syllabus_ctx, syl_grounding = fetch_syllabus(api_key, model, payload)
        groundings.append(syl_grounding)

    board_bp = resolve_board_blueprint(exam, subject, syllabus_ctx)
    cbse_weightage = resolve_official_cbse_weightage(exam, subject)
    raw_q_count = payload.get("questionCount")
    if raw_q_count in (None, "", "board-standard"):
        question_count = board_bp["totalQuestions"]
        allow_tolerance = not board_bp["strictExactCount"]
        is_board_standard = True
    else:
        question_count = max(5, min(int(raw_q_count), 90))
        allow_tolerance = False
        is_board_standard = False

    raw_max_mcqs = payload.get("maxMcqs")
    if raw_max_mcqs in (None, "", "board-standard"):
        max_mcqs = board_bp["officialMcqs"] if is_board_standard else min(board_bp["officialMcqs"], question_count)
    else:
        max_mcqs = max(0, min(int(raw_max_mcqs), question_count))

    base_set_index = max(0, int(payload.get("setIndex") or 0))
    total_papers_ctx = max(paper_count, int(payload.get("totalPapers") or paper_count))

    def _generate_one(idx: int) -> tuple[int, dict, dict]:
        effective_set_idx = base_set_index + idx
        last_exc = None
        correction = ""
        for attempt in range(3):
            set_letter = chr(65 + (effective_set_idx % 26))
            _set_job_progress(
                job_id,
                f"Stage 2/4 · Drafting Set {set_letter}",
                f"Generating {question_count} {exam} {subject} questions matching official blueprint (attempt {attempt + 1})...",
            )
            sys_inst, prompt = build_paper_prompt(
                payload,
                set_index=effective_set_idx,
                total_papers=total_papers_ctx,
                syllabus_ctx=syllabus_ctx,
                correction_note=correction,
            )
            try:
                draft_stage = "rank-booster" if (effective_set_idx == 4 or "advanced" in exam.lower()) else "draft"
                paper, grounding = call_nemotron_with_search(
                    api_key=api_key,
                    model=resolve_stage_model(model, draft_stage),
                    prompt=prompt,
                    system_instruction=sys_inst,
                    temperature=0.32 + (effective_set_idx * 0.04),
                    timeout=140,
                    use_search=False,
                )
                try:
                    validate_and_annotate_paper(
                        paper,
                        question_count,
                        max_mcqs,
                        appearing_year,
                        allow_tolerance=allow_tolerance,
                        cbse_weightage=cbse_weightage if is_board_standard else None,
                    )
                except ValueError as exc:
                    if is_board_standard and cbse_weightage and "Official CBSE unit marks mismatch" in str(exc):
                        _set_job_progress(
                            job_id,
                            "Stage 2/4 · Balancing Unit Marks",
                            "Adjusting unit chapter distribution to match official CBSE marks weightage...",
                        )
                        paper = rebalance_cbse_unit_weightage(
                            api_key=api_key,
                            model=model,
                            paper=paper,
                            cbse_weightage=cbse_weightage,
                            appearing_year=appearing_year,
                            mismatch_reason=str(exc),
                            subject=subject,
                        )
                        validate_and_annotate_paper(
                            paper,
                            question_count,
                            max_mcqs,
                            appearing_year,
                            allow_tolerance=allow_tolerance,
                            cbse_weightage=cbse_weightage,
                        )
                    else:
                        raise
                paper = audit_and_repair_paper(api_key, model, paper, appearing_year, job_id=job_id)
                _set_job_progress(job_id, "Complete", "Sample paper verified and ready!")
                return idx, paper, grounding
            except ValueError as exc:
                last_exc = exc
                correction = str(exc)
                if attempt < 2:
                    continue
                raise
            except RuntimeError as exc:
                last_exc = exc
                if attempt < 2 and "HTTP 401" not in str(exc) and "API_KEY_INVALID" not in str(exc):
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise
        raise last_exc  # pragma: no cover

    results: dict[int, dict] = {}

    with ThreadPoolExecutor(max_workers=min(2, paper_count)) as pool:
        futures = [pool.submit(_generate_one, i) for i in range(paper_count)]
        for fut in as_completed(futures):
            idx, paper, grounding = fut.result()
            results[idx] = paper
            groundings.append(grounding)

    ordered_papers = [results[i] for i in range(paper_count)]
    return ordered_papers, syllabus_ctx, merge_grounding(groundings)


class ExampointHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving static UI and Nematron API endpoints."""

    server_version = "ExampointAI/1.0"

    def log_message(self, format: str, *args) -> None:
        # Clean concise server logs
        sys.stderr.write(f"[Exampoint] {self.address_string()} - {format % args}\n")

    def _send_json(self, status_code: int, data: dict) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _prepare_vision_inline_part(self, img_bytes: bytes, mime_type: str = "image/png") -> dict:
        mtype = (mime_type or "image/png").strip() or "image/png"
        if len(img_bytes) > 1_200_000 and (mtype == "image/png" or img_bytes[:4] == b"\x89PNG"):
            try:
                import subprocess
                import tempfile
                with tempfile.TemporaryDirectory() as td:
                    src = os.path.join(td, "page.png")
                    dst = os.path.join(td, "page.jpg")
                    with open(src, "wb") as fh:
                        fh.write(img_bytes)
                    subprocess.run(
                        ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "92", src, "--out", dst],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=12,
                        check=False,
                    )
                    if os.path.exists(dst):
                        with open(dst, "rb") as fh:
                            jpg_bytes = fh.read()
                        if 1024 < len(jpg_bytes) < len(img_bytes):
                            return {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(jpg_bytes).decode("ascii")}}
            except Exception:
                pass
        return {"inlineData": {"mimeType": mtype, "data": base64.b64encode(img_bytes).decode("ascii")}}

    def _build_pdf_verification_callbacks(self, api_key_v: str, model_name: str):
        """Build independent visual verification & targeted reprocessing callbacks for a PDF/image/text source."""
        # Separate independent model tier (`audit`) so extractor never approves its own output
        audit_model = resolve_stage_model(str(model_name or DEFAULT_MODEL), "audit")

        def _independent_verify(rec: dict, page_png: bytes | None, crop_bytes: bytes | None, source_span: str) -> dict:
            sys_v = (
                "You are an independent QA auditor verifying an extracted examination question against the original PDF page image or source text. "
                "Do NOT assume the extracted text or diagram is correct. Independently read the question printed on the original source "
                "and compare numbers, negative signs, exponents, fractions, mathematical symbols, physical units, MCQ options, tables, and diagrams. "
                "Respond ONLY with valid JSON."
            )
            pr = f"""Independently verify {rec.get('originalQNo') or 'question'} on {rec.get('pageRef') or 'Page 1'} ({rec.get('examName')} {rec.get('subject')}).
Extracted Question Text:
{rec.get('questionText') or ''}
Extracted Options: {json.dumps(rec.get('options') or [])}
Extracted Table: {rec.get('tableMarkdown') or 'none'}
Native Source Span Reference:
{source_span[:4000]}

Return JSON:
{{
  "independentSourceText": "verbatim English text read independently from source page/text",
  "diagramRequiredOnPage": false,
  "diagramMatchesQuestion": true,
  "diagramIssueNote": "",
  "tablePresentInSource": false,
  "issues": []
}}"""
            parts = []
            if page_png:
                parts.append(self._prepare_vision_inline_part(page_png, "image/png"))
            if crop_bytes:
                parts.append(self._prepare_vision_inline_part(crop_bytes, "image/png"))
            res_obj, _ = call_nemotron_with_search(
                api_key=api_key_v,
                model=audit_model,
                prompt=pr,
                system_instruction=sys_v,
                temperature=0.0,
                timeout=90,
                use_search=False,
                extra_parts=parts or None,
            )
            return res_obj if isinstance(res_obj, dict) else {}

        def _reprocess_region(rec: dict, page_png: bytes | None, reg_png: bytes | None, reg_text: str, issues: list, attempt: int) -> dict:
            sys_r = (
                "You are performing targeted re-extraction of ONE specific failing region on a source page. "
                "Read ONLY the verbatim English wording, exact numbers, negative signs, exponents, symbols, units, 4 MCQ options, tables (`tableMarkdown`), "
                "and full diagram bbox `[ymin, xmin, ymax, xmax]` (0-1000 on full page) directly visible in the original page/region images or source text. Respond ONLY with valid JSON."
            )
            issue_list = "; ".join(str(i.get("message") or "") for i in issues)
            pr = f"""Reprocess attempt #{attempt} for {rec.get('originalQNo') or ''} ({rec.get('pageRef') or ''}).
Issues detected by independent verifier: {issue_list}
Native region text reference:
{reg_text[:4500]}

Return JSON:
{{
  "questionText": "...",
  "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."],
  "tableMarkdown": "",
  "diagramBBox": null,
  "hasDiagramOrTable": false,
  "evidenceSupported": true
}}"""
            parts = []
            if reg_png:
                parts.append(self._prepare_vision_inline_part(reg_png, "image/png"))
            if page_png:
                parts.append(self._prepare_vision_inline_part(page_png, "image/png"))
            res_obj, _ = call_nemotron_with_search(
                api_key=api_key_v,
                model=audit_model,
                prompt=pr,
                system_instruction=sys_r,
                temperature=0.0,
                timeout=90,
                use_search=False,
                extra_parts=parts or None,
            )
            return res_obj if isinstance(res_obj, dict) else {}

        return _independent_verify, _reprocess_region

    def _read_binary_job_upload(self, max_bytes: int = 250_000_000) -> tuple[bytes, dict]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Invalid Content-Length header.")
        if length <= 0 or length > max_bytes:
            raise ValueError("Uploaded file is empty or exceeds size limit.")
        raw_bytes = self.rfile.read(length)
        meta_hdr = (self.headers.get("X-Exampoint-Meta") or "").strip()
        meta: dict = {}
        if meta_hdr:
            try:
                meta = json.loads(urllib.parse.unquote(meta_hdr))
            except Exception:
                meta = {}
        if not isinstance(meta, dict):
            meta = {}
        return raw_bytes, meta

    def _read_json_body(self, max_bytes: int = 20_000_000) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Invalid Content-Length header.")
        if length <= 0 or length > max_bytes:
            raise ValueError("Request body is empty or exceeds size limit.")
        raw = self.rfile.read(length).decode("utf-8")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON payload: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "serverKeyConfigured": bool(get_server_api_key()),
                    "defaultModel": DEFAULT_MODEL,
                    "models": AVAILABLE_MODELS,
                    "sympyAvailable": verifiers._SYMPY_AVAILABLE,
                    "pypdfAvailable": pyq_engine.PdfReader is not None,
                },
            )
            return

        if path == "/api/exams":
            self._send_json(200, {"exams": EXAM_CATALOG})
            return

        if path == "/api/configs":
            self._send_json(
                200,
                {
                    "exams": exam_configs.EXAM_CATALOG,
                    "chapters": {
                        "12th_cbse_mathematics": exam_configs.CBSE_12_MATH_CHAPTERS,
                        "12th_cbse_physics": exam_configs.CBSE_12_PHYSICS_CHAPTERS,
                    },
                    "weightages": {
                        f"{k[0]}::{k[1]}": v for k, v in exam_configs.OFFICIAL_CBSE_WEIGHTAGES.items()
                    },
                },
            )
            return

        if path == "/api/pyq/bank":
            qs = urllib.parse.parse_qs(parsed.query or "")
            exam_name = (qs.get("exam") or [""])[0].strip()
            subject = (qs.get("subject") or [""])[0].strip()
            chapter = (qs.get("chapter") or [""])[0].strip()
            vstatus = (qs.get("status") or [""])[0].strip()
            try:
                win_years = int((qs.get("windowYears") or ["15"])[0])
            except (TypeError, ValueError):
                win_years = 15
            questions = PYQ_BANK.list_questions(
                exam_name=exam_name, subject=subject, chapter=chapter, verification_status=vstatus, limit=500
            )
            evidence = PYQ_BANK.analyze_evidence(exam_name=exam_name, subject=subject, window_years=win_years)
            self._send_json(200, {"questions": questions, "evidence": evidence})
            return

        if path == "/api/pyq/export":
            qs = urllib.parse.parse_qs(parsed.query or "")
            exam_name = (qs.get("exam") or [""])[0].strip()
            subject = (qs.get("subject") or [""])[0].strip()
            source_pdf = (qs.get("sourcePdf") or [""])[0].strip()
            questions = PYQ_BANK.list_questions(exam_name=exam_name, subject=subject, limit=2000)
            if source_pdf:
                questions = [q for q in questions if str(q.get("sourcePdf") or "").strip() == source_pdf]
            evidence = PYQ_BANK.analyze_evidence(exam_name=exam_name, subject=subject)
            payload_out = {
                "databaseType": "single_pdf_database" if source_pdf else "subject_pyq_bank",
                "sourcePdf": source_pdf or None,
                "exam": exam_name,
                "subject": subject,
                "questionCount": len(questions),
                "questions": questions,
            }
            if not source_pdf:
                payload_out["evidence"] = evidence
            slug = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(source_pdf).stem if source_pdf else "verified_pyq_bank").strip("_") or "pyq_bank"
            dl_name = f"{slug}_database.json" if source_pdf else "verified_pyq_bank.json"
            body = json.dumps(payload_out, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{dl_name}"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/pyq/job/status":
            qs = urllib.parse.parse_qs(parsed.query or "")
            job_id = (qs.get("jobId") or [""])[0].strip()
            if not job_id:
                self._send_json(400, {"error": "jobId query parameter required."})
                return
            try:
                status_obj = PYQ_BANK.get_extraction_job_status(job_id)
                self._send_json(200, status_obj)
            except ValueError as exc:
                self._send_json(404, {"error": str(exc)})
            return

        if path == "/api/pyq/jobs":
            qs = urllib.parse.parse_qs(parsed.query or "")
            exam_name = (qs.get("exam") or [""])[0].strip()
            subject = (qs.get("subject") or [""])[0].strip()
            jobs = PYQ_BANK.list_extraction_jobs(exam_name=exam_name, subject=subject, limit=12)
            self._send_json(200, {"jobs": jobs})
            return

        if path == "/api/pyq/quality-dashboard":
            qs = urllib.parse.parse_qs(parsed.query or "")
            exam_name = (qs.get("exam") or [""])[0].strip()
            subject = (qs.get("subject") or [""])[0].strip()
            try:
                win_years = max(3, min(int((qs.get("windowYears") or ["15"])[0]), 25))
            except (TypeError, ValueError):
                win_years = 15
            dashboard = PYQ_BANK.get_quality_dashboard(exam_name=exam_name, subject=subject, window_years=win_years)
            self._send_json(200, {"dashboard": dashboard})
            return

        if path == "/api/pyq/logs":
            qs = urllib.parse.parse_qs(parsed.query or "")
            job_id = (qs.get("jobId") or [""])[0].strip()
            source_pdf = (qs.get("sourcePdf") or [""])[0].strip()
            level = (qs.get("level") or [""])[0].strip()
            try:
                limit = max(1, min(int((qs.get("limit") or ["80"])[0]), 300))
            except (TypeError, ValueError):
                limit = 80
            logs = PYQ_BANK.get_processing_logs(job_id=job_id, source_pdf=source_pdf, level=level, limit=limit)
            self._send_json(200, {"logs": logs})
            return

        if path == "/api/pyq/source-documents":
            qs = urllib.parse.parse_qs(parsed.query or "")
            exam_name = (qs.get("exam") or [""])[0].strip()
            subject = (qs.get("subject") or [""])[0].strip()
            auth_filter = (qs.get("authenticityStatus") or [""])[0].strip()
            docs = PYQ_BANK.list_source_documents(
                exam_name=exam_name,
                subject=subject,
                authenticity_status=auth_filter,
            )
            self._send_json(
                200,
                {
                    "sourceDocuments": docs,
                    "authenticityStatuses": list(pyq_engine.VALID_DOC_AUTH_STATUSES),
                    "officialAuthorityDomains": list(pyq_engine.OFFICIAL_AUTHORITY_DOMAINS),
                },
            )
            return

        if path == "/api/pyq/question-traceability":
            qs = urllib.parse.parse_qs(parsed.query or "")
            try:
                qid = int((qs.get("id") or ["0"])[0])
            except (TypeError, ValueError):
                qid = 0
            trace = PYQ_BANK.get_question_traceability(qid) if qid else None
            if not trace:
                self._send_json(404, {"error": f"Question traceability not found for id={qid}."})
                return
            self._send_json(200, {"traceability": trace})
            return

        if path == "/api/pyq/source-page-image":
            qs = urllib.parse.parse_qs(parsed.query or "")
            source_pdf = (qs.get("sourcePdf") or [""])[0].strip()
            exam_name = (qs.get("exam") or [""])[0].strip()
            subject = (qs.get("subject") or [""])[0].strip()
            try:
                pno = max(1, int((qs.get("page") or ["1"])[0]))
            except (TypeError, ValueError):
                pno = 1
            img_bytes = PYQ_BANK.get_archived_pdf_page_image(
                source_pdf=source_pdf,
                page_num=pno,
                exam_name=exam_name,
                subject=subject,
                dpi=180,
            )
            if not img_bytes:
                self._send_json(404, {"error": "Archived PDF page image not found."})
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(img_bytes)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(img_bytes)
            return

        if path == "/api/pyq/asset":
            qs = urllib.parse.parse_qs(parsed.query or "")
            rel_path = (qs.get("path") or [""])[0].strip()
            img_bytes = PYQ_BANK.get_crop_asset_bytes(rel_path)
            if not img_bytes:
                self._send_json(404, {"error": "Diagram asset not found."})
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(img_bytes)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(img_bytes)
            return

        if path == "/api/progress":
            qs = urllib.parse.parse_qs(parsed.query or "")
            job_id = (qs.get("id") or [""])[0].strip()
            with _PACE_LOCK:
                prog = dict(_JOB_PROGRESS.get(job_id) or {})
            self._send_json(200, prog or {"stage": "", "detail": ""})
            return

        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        allowed_posts = (
            "/api/analyze",
            "/api/syllabus",
            "/api/generate-paper",
            "/api/generate-papers",
            "/api/verify-papers",
            "/api/export-docx",
            "/api/pyq/preview-extract",
            "/api/pyq/commit-batch",
            "/api/pyq/verify-record",
            "/api/pyq/verify-all",
            "/api/pyq/verify-pdf",
            "/api/pyq/archive/verify",
            "/api/pyq/repair-flagged",
            "/api/pyq/delete",
            "/api/pyq/document-authenticity",
            "/api/pyq/ingest",
            "/api/pyq/job/start",
            "/api/pyq/job/process-batch",
            "/api/research-report",
            "/api/paper/validate",
            "/api/paper/regenerate-question",
            "/api/paper/regenerate-section",
            "/api/paper/verify-question",
        )
        if path not in allowed_posts:
            self._send_json(404, {"error": f"Unknown API route: {path}"})
            return

        binary_raw_bytes: bytes | None = None
        try:
            ctype = (self.headers.get("Content-Type") or "").lower()
            if path == "/api/pyq/job/start" and ctype and not ctype.startswith("application/json"):
                binary_raw_bytes, payload = self._read_binary_job_upload(max_bytes=250_000_000)
                if not payload.get("mimeType"):
                    payload["mimeType"] = ctype.split(";", 1)[0].strip()
            else:
                huge_post = path in ("/api/pyq/job/start", "/api/pyq/ingest")
                large_post = path in ("/api/pyq/preview-extract", "/api/pyq/commit-batch", "/api/export-docx", "/api/pyq/job/process-batch")
                payload = self._read_json_body(max_bytes=95_000_000 if huge_post else (45_000_000 if large_post else 8_000_000))
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/pyq/job/start":
            filename = str(payload.get("filename") or "Uploaded_PYQ.pdf").strip()
            board = str(payload.get("board") or payload.get("examName") or "CBSE").strip()
            exam_name = str(payload.get("examName") or "12th CBSE").strip()
            subject = str(payload.get("subject") or "Physics").strip()
            academic_session = str(payload.get("academicSession") or "").strip()
            paper_set_code = str(payload.get("paperSetCode") or "").strip()
            paper_code = str(payload.get("paperCode") or "").strip()
            set_number = str(payload.get("setNumber") or "").strip()
            paper_cat = str(payload.get("paperCategory") or "").strip()
            off_url = str(payload.get("officialSourceUrl") or payload.get("officialEvidenceUrl") or "").strip()
            off_ref = str(payload.get("officialRef") or payload.get("officialEvidenceRef") or "").strip()
            plain_text = str(payload.get("plainText") or "").strip()
            mime_type = str(payload.get("mimeType") or "").strip()
            try:
                exam_year = int(payload.get("examYear")) if payload.get("examYear") not in (None, "", 0) else None
            except (TypeError, ValueError):
                exam_year = None
            try:
                batch_size = max(1, min(int(payload.get("batchSize") or 4), 8))
            except (TypeError, ValueError):
                batch_size = 4
            raw_bytes = binary_raw_bytes
            raw_b64 = str(payload.get("fileBase64") or "").strip()
            if raw_bytes is None and raw_b64:
                raw_bytes, parsed_mime = pyq_engine.decode_base64_payload(raw_b64)
                mime_type = mime_type or parsed_mime
            client_pages = int(payload.get("clientTotalPages") or 0) or None
            is_zip_upload = bool(raw_bytes) and (
                filename.lower().endswith(".zip")
                or "zip" in mime_type.lower()
                or raw_bytes[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
            )
            if is_zip_upload:
                try:
                    archive_res = PYQ_BANK.start_archive_extraction_jobs(
                        filename=filename,
                        raw_bytes=raw_bytes,
                        board=board,
                        exam_name=exam_name,
                        subject=subject,
                        exam_year=exam_year,
                        academic_session=academic_session,
                        paper_set_code=paper_set_code,
                        paper_code=paper_code,
                        set_number=set_number,
                        paper_category=paper_cat,
                        official_evidence_url=off_url,
                        official_evidence_ref=off_ref,
                        batch_size=batch_size,
                        resume=bool(payload.get("resume", True)),
                        skip_if_completed=bool(payload.get("skipDuplicates", False)),
                    )
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except Exception as exc:
                    self._send_json(500, {"error": f"Failed to analyze ZIP archive: {exc}"})
                    return
                self._send_json(200, archive_res)
                return
            job_res = PYQ_BANK.start_or_resume_extraction_job(
                filename=filename,
                raw_bytes=raw_bytes,
                plain_text=plain_text,
                mime_type=mime_type,
                board=board,
                exam_name=exam_name,
                subject=subject,
                exam_year=exam_year,
                academic_session=academic_session,
                paper_set_code=paper_set_code,
                paper_code=paper_code,
                set_number=set_number,
                paper_category=paper_cat,
                official_evidence_url=off_url,
                official_evidence_ref=off_ref,
                batch_size=batch_size,
                resume=bool(payload.get("resume", True)),
                client_total_pages=client_pages,
                skip_if_completed=bool(payload.get("skipDuplicates", False)),
            )
            self._send_json(200, job_res)
            return

        if path == "/api/research-report":
            exam_name = str(payload.get("exam") or "12th CBSE").strip()
            subject = str(payload.get("subject") or "Mathematics").strip()
            appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
            years_window = int(payload.get("years") or 15)
            papers = payload.get("papers") if isinstance(payload.get("papers"), list) else []
            analysis_ctx = payload.get("analysisContext") if isinstance(payload.get("analysisContext"), dict) else None
            rep = research_report.generate_academic_research_report(
                exam_name=exam_name,
                subject=subject,
                appearing_year=appearing_year,
                years_window=years_window,
                pyq_bank=PYQ_BANK,
                papers=papers,
                analysis_context=analysis_ctx,
            )
            rep_md = research_report.render_research_report_markdown(rep)
            self._send_json(200, {"report": rep, "markdown": rep_md})
            return

        if path == "/api/pyq/verify-record":
            qid = int(payload.get("questionId") or 0)
            if qid <= 0:
                self._send_json(400, {"error": "Valid questionId required."})
                return
            updated = PYQ_BANK.update_question_review(
                qid,
                verification_status=payload.get("verificationStatus"),
                question_text=payload.get("questionText"),
                verified_answer=payload.get("verifiedAnswer"),
                solution_text=payload.get("solutionText"),
                chapter=payload.get("chapter"),
                topic=payload.get("topic"),
                marks=payload.get("marks"),
                exam_year=payload.get("examYear"),
                paper_set_code=payload.get("paperSetCode"),
                original_q_no=payload.get("originalQNo"),
                review_reason=payload.get("reviewReason"),
                options=payload.get("options") if isinstance(payload.get("options"), list) else None,
            )
            if not updated:
                self._send_json(404, {"error": f"PYQ record #{qid} not found."})
                return
            evidence = PYQ_BANK.analyze_evidence(exam_name=updated["examName"], subject=updated["subject"])
            self._send_json(200, {"question": updated, "evidence": evidence})
            return

        if path == "/api/pyq/verify-all":
            exam_name = str(payload.get("examName") or "").strip()
            subject = str(payload.get("subject") or "").strip()
            source_pdf = str(payload.get("sourcePdf") or "").strip()
            res = PYQ_BANK.verify_all_pending(exam_name=exam_name, subject=subject, source_pdf=source_pdf)
            evidence = PYQ_BANK.analyze_evidence(exam_name=exam_name or "12th CBSE", subject=subject or "Mathematics")
            self._send_json(200, {**res, "evidence": evidence})
            return

        if path == "/api/pyq/verify-pdf":
            source_pdf = str(payload.get("sourcePdf") or "").strip()
            if not source_pdf:
                self._send_json(400, {"error": "sourcePdf is required for automatic PDF verification."})
                return
            exam_name = str(payload.get("examName") or "").strip()
            subject = str(payload.get("subject") or "").strip()
            try:
                max_retries = max(0, min(5, int(payload.get("maxRetries") if payload.get("maxRetries") is not None else 2)))
            except (TypeError, ValueError):
                max_retries = 2
            api_key_v = get_api_key(payload)
            det_only = bool(payload.get("deterministicOnly")) or not bool(api_key_v)
            engine = pdf_verifier.PdfVerificationEngine(PYQ_BANK)
            ind_fn, reproc_fn = (None, None) if det_only else self._build_pdf_verification_callbacks(
                api_key_v, str(payload.get("model") or DEFAULT_MODEL)
            )
            report = engine.verify_pdf_extraction(
                source_pdf=source_pdf,
                exam_name=exam_name,
                subject=subject,
                max_retries=max_retries,
                independent_verify_fn=ind_fn,
                reprocess_region_fn=reproc_fn,
            )
            eff_exam = report.get("examName") or exam_name or "12th CBSE"
            eff_subj = report.get("subject") or subject or "Mathematics"
            evidence = PYQ_BANK.analyze_evidence(exam_name=eff_exam, subject=eff_subj)
            questions = PYQ_BANK.list_questions(exam_name=eff_exam, subject=eff_subj, limit=500)
            self._send_json(200, {"report": report, "evidence": evidence, "questions": questions})
            return

        if path == "/api/pyq/archive/verify":
            sources = [str(s).strip() for s in (payload.get("sources") or []) if str(s).strip()]
            if not sources:
                self._send_json(400, {"error": "sources[] is required for archive post-extraction double-check."})
                return
            exam_name = str(payload.get("examName") or "").strip()
            subject = str(payload.get("subject") or "").strip()
            api_key_v = get_api_key(payload)
            det_only = bool(payload.get("deterministicOnly")) or not bool(api_key_v)
            try:
                max_retries = max(0, min(5, int(payload.get("maxRetries") if payload.get("maxRetries") is not None else 2)))
            except (TypeError, ValueError):
                max_retries = 2

            # Stage 1: deterministic cleanup & issue detection across every archive source
            det_res = PYQ_BANK.verify_and_fix_questions(
                sources=sources,
                exam_name=exam_name,
                subject=subject,
                auto_verify_clean=bool(payload.get("autoVerifyClean", True)),
            )

            # Stage 2: independent source-backed verification + evidence-supported auto-reprocessing
            source_reports: list[dict[str, Any]] = []
            if not bool(payload.get("skipDeepVerify")):
                engine = pdf_verifier.PdfVerificationEngine(PYQ_BANK)
                ind_fn, reproc_fn = (None, None) if det_only else self._build_pdf_verification_callbacks(
                    api_key_v, str(payload.get("model") or DEFAULT_MODEL)
                )
                per_src_checked = {str(p.get("sourcePdf") or ""): int(p.get("checkedCount") or 0) for p in det_res.get("perSource") or []}
                for src in sources:
                    if per_src_checked.get(src, 0) <= 0:
                        source_reports.append({"sourcePdf": src, "checkedCount": 0, "skipped": True, "reason": "No extracted questions"})
                        continue
                    try:
                        rep = engine.verify_pdf_extraction(
                            source_pdf=src,
                            exam_name=exam_name,
                            subject=subject,
                            max_retries=max_retries,
                            independent_verify_fn=ind_fn,
                            reprocess_region_fn=reproc_fn,
                        )
                        source_reports.append(
                            {
                                "sourcePdf": src,
                                "checkedCount": int(rep.get("totalQuestionsChecked") or 0),
                                "correctionsApplied": int(rep.get("correctionsApplied") or 0),
                                "correctionsRejected": int(rep.get("correctionsRejected") or 0),
                                "statusCounts": rep.get("statusCounts") or {},
                                "allQuestionsVerified": bool(rep.get("allQuestionsVerified")),
                                "missingQuestionsCount": len(rep.get("missingQuestionsInPdf") or []),
                                "numberingIssuesCount": len(rep.get("numberingAndPageOrderIssues") or []),
                            }
                        )
                    except Exception as exc:
                        source_reports.append({"sourcePdf": src, "error": str(exc)})

            # Final state for the archive scope: collect anything still requiring manual editing
            all_qs = PYQ_BANK.list_questions(exam_name=exam_name, subject=subject, limit=2000)
            src_set = set(sources)
            scoped_qs = [q for q in all_qs if str(q.get("sourcePdf") or "").strip() in src_set]
            remaining_flagged: list[dict[str, Any]] = []
            verified_count = 0
            pending_count = 0
            for q in scoped_qs:
                st = str(q.get("verificationStatus") or "pending_review")
                issues: list[str] = []
                for it in (q.get("autoVerifyReport") or {}).get("issues") or []:
                    msg = str(it.get("message") or "").strip() if isinstance(it, dict) else str(it).strip()
                    if msg:
                        issues.append(msg)
                if not issues and q.get("reviewReason"):
                    issues = [p.strip() for p in str(q["reviewReason"]).split("|") if p.strip()]
                if st == "flagged_uncertain" or q.get("needsManualReview"):
                    remaining_flagged.append(
                        {
                            "id": q.get("id"),
                            "sourcePdf": q.get("sourcePdf") or "",
                            "originalQNo": q.get("originalQNo") or "",
                            "pageNumber": q.get("pageNumber") or 1,
                            "questionText": str(q.get("questionText") or "")[:400],
                            "issues": issues[:8],
                        }
                    )
                elif st == "verified":
                    verified_count += 1
                else:
                    pending_count += 1

            self._send_json(
                200,
                {
                    "archive": True,
                    "checkedCount": int(det_res.get("checkedCount") or 0),
                    "correctedCount": int(det_res.get("correctedCount") or 0),
                    "verifiedCount": verified_count,
                    "pendingCount": pending_count,
                    "flaggedCount": len(remaining_flagged),
                    "remainingFlagged": remaining_flagged,
                    "sourceReports": source_reports,
                    "deterministic": {
                        "checkedCount": det_res.get("checkedCount") or 0,
                        "correctedCount": det_res.get("correctedCount") or 0,
                        "verifiedCount": det_res.get("verifiedCount") or 0,
                        "flaggedCount": det_res.get("flaggedCount") or 0,
                        "perSource": det_res.get("perSource") or [],
                    },
                    "deepVerifyRan": not bool(payload.get("skipDeepVerify")),
                    "deterministicOnly": det_only,
                },
            )
            return

        if path == "/api/pyq/repair-flagged":
            api_key_r = get_api_key(payload)
            if not api_key_r and not bool(payload.get("deterministicOnly")):
                self._send_json(401, {"error": "No Nematron API key provided. Enter your Google Nematron API key in API Settings."})
                return
            q_ids_raw = payload.get("questionIds")
            q_ids = [int(x) for x in q_ids_raw] if isinstance(q_ids_raw, list) and q_ids_raw else ([int(payload["questionId"])] if payload.get("questionId") else None)
            exam_name = str(payload.get("examName") or "").strip()
            subject = str(payload.get("subject") or "").strip()
            source_pdf = str(payload.get("sourcePdf") or "").strip()
            repair_note = str(payload.get("repairNote") or "Incorrect or misaligned diagram/text; re-extract accurately from PDF page.").strip()
            auto_verify = bool(payload.get("autoVerify", False))
            det_only = bool(payload.get("deterministicOnly")) or not bool(api_key_r)
            model_r = resolve_stage_model(str(payload.get("model") or DEFAULT_MODEL), "repair")

            def _llm_repair(rec: dict, page_png: bytes | None, note: str) -> dict:
                sys_i = (
                    "You are an expert Indian exam paper visual corrector & mathematical archivist. "
                    "The user flagged ONE specific extracted question because its diagram crop or wording/options had an error. "
                    "Inspect the original 300-DPI PDF page image carefully. Return ONLY valid JSON correcting THIS specific question cleanly in English-only (ZERO Hindi), "
                    "preserving ALL math symbols, superscripts, subscripts, fractions, negative signs, arrows, circuit connections, and axes labels. "
                    "PRESERVE THE ORIGINAL DIAGRAM CROP: provide exact bounding box diagramBBox: [ymin, xmin, ymax, xmax] (integers 0-1000) framing the complete diagram INCLUDING all labels, arrows, axes ticks, terminals, and figure captions. "
                    "Do NOT recreate the diagram using AI SVG when a source page image exists (set svgDiagram: null)."
                )
                pr = f"""Repair flagged question {rec.get('originalQNo') or ''} from {rec.get('examName')} {rec.get('subject')} ({rec.get('pageRef') or 'Page 1'}).
User flag note: {note}
Current extracted text:
{rec.get('questionText') or ''}
Current diagramDescription: {rec.get('diagramDescription') or 'none'}

Return ONLY valid JSON:
{{
  "questionText": "clean verbatim English question text only (NO Hindi)",
  "options": {json.dumps(rec.get('options') or [])},
  "chapter": "{rec.get('chapter') or ''}",
  "topic": "{rec.get('topic') or ''}",
  "marks": {rec.get('marks') or 1},
  "verifiedAnswer": "{str(rec.get('verifiedAnswer') or '').replace('"', '')}",
  "hasDiagramOrTable": true,
  "diagramBBox": [0, 0, 0, 0],
  "diagramDescription": "accurate concise description including all labels, values, axes, and arrows",
  "svgDiagram": null,
  "englishMissingOrUnreadable": false
}}"""
                extra = [self._prepare_vision_inline_part(page_png, "image/png")] if page_png else None
                parsed_res, _ = call_nemotron_with_search(
                    api_key=api_key_r,
                    model=model_r,
                    prompt=pr,
                    system_instruction=sys_i,
                    temperature=0.0,
                    timeout=90,
                    use_search=False,
                    extra_parts=extra,
                )
                return parsed_res if isinstance(parsed_res, dict) else {}

            rep_res = PYQ_BANK.repair_flagged_questions(
                question_ids=q_ids,
                exam_name=exam_name,
                subject=subject,
                source_pdf=source_pdf,
                repair_note=repair_note,
                auto_verify=auto_verify,
                llm_repair_fn=None if det_only else _llm_repair,
            )
            eff_exam = exam_name or (rep_res["repaired"][0]["examName"] if rep_res["repaired"] else "12th CBSE")
            eff_subj = subject or (rep_res["repaired"][0]["subject"] if rep_res["repaired"] else "Mathematics")
            evidence = PYQ_BANK.analyze_evidence(exam_name=eff_exam, subject=eff_subj)
            self._send_json(200, {**rep_res, "evidence": evidence})
            return

        if path == "/api/pyq/delete":
            qid = int(payload.get("questionId") or 0)
            exam_name = str(payload.get("examName") or "").strip()
            subject = str(payload.get("subject") or "").strip()
            source_pdf = str(payload.get("sourcePdf") or "").strip()
            vstatus = str(payload.get("verificationStatus") or payload.get("statusFilter") or "").strip()
            delete_all = bool(payload.get("deleteAll"))

            if qid > 0:
                removed = PYQ_BANK.delete_question(qid)
                if not removed:
                    self._send_json(404, {"error": f"PYQ record #{qid} not found."})
                    return
                ev_exam = exam_name or removed["examName"]
                ev_subj = subject or removed["subject"]
                evidence = PYQ_BANK.analyze_evidence(exam_name=ev_exam, subject=ev_subj)
                remaining = PYQ_BANK.list_questions(exam_name=ev_exam, subject=ev_subj, limit=500)
                self._send_json(200, {"deleted": {"deletedQuestions": 1, "deletedJobs": 0, "questionId": qid}, "evidence": evidence, "questions": remaining})
                return

            if not (delete_all or source_pdf or (exam_name and subject)):
                self._send_json(400, {"error": "Provide questionId, sourcePdf, (examName and subject), or deleteAll=true."})
                return

            del_res = PYQ_BANK.delete_by_filter(
                exam_name=exam_name,
                subject=subject,
                source_pdf=source_pdf,
                verification_status=vstatus,
                delete_all=delete_all,
            )
            evidence = PYQ_BANK.analyze_evidence(exam_name=exam_name, subject=subject)
            remaining = PYQ_BANK.list_questions(exam_name=exam_name, subject=subject, verification_status=vstatus, limit=500)
            self._send_json(200, {"deleted": del_res, "evidence": evidence, "questions": remaining})
            return

        if path == "/api/pyq/document-authenticity":
            source_pdf = str(payload.get("sourcePdf") or "").strip()
            if not source_pdf:
                self._send_json(400, {"error": "sourcePdf is required."})
                return
            exam_name = str(payload.get("examName") or "").strip()
            subject = str(payload.get("subject") or "").strip()
            win_years = int(payload.get("windowYears") or 15)
            raw_year = payload.get("examYear")
            try:
                upd_year = int(raw_year) if raw_year not in (None, "", 0) else None
            except (TypeError, ValueError):
                upd_year = None
            try:
                res_auth = PYQ_BANK.update_document_authenticity(
                    source_pdf=source_pdf,
                    exam_name=exam_name,
                    subject=subject,
                    paper_category=payload.get("paperCategory"),
                    paper_code=payload.get("paperCode"),
                    set_number=payload.get("setNumber"),
                    paper_set_code=payload.get("paperSetCode"),
                    exam_year=upd_year,
                    official_source_url=str(payload.get("officialSourceUrl") or payload.get("officialEvidenceUrl") or "").strip(),
                    official_ref=str(payload.get("officialRef") or "").strip(),
                    marking_scheme_url=str(payload.get("markingSchemeUrl") or "").strip(),
                    requested_status=str(payload.get("requestedStatus") or payload.get("authenticityStatus") or "").strip(),
                    window_years=win_years,
                )
            except ValueError as exc:
                self._send_json(404, {"error": str(exc)})
                return
            eff_exam = res_auth["sourceDocument"]["examName"] or exam_name or "12th CBSE"
            eff_subj = res_auth["sourceDocument"]["subject"] or subject or "Mathematics"
            evidence = PYQ_BANK.analyze_evidence(exam_name=eff_exam, subject=eff_subj, window_years=win_years)
            questions = PYQ_BANK.list_questions(exam_name=eff_exam, subject=eff_subj, limit=500)
            self._send_json(200, {**res_auth, "evidence": evidence, "questions": questions})
            return

        if path == "/api/pyq/commit-batch":
            questions = payload.get("questions") or []
            if not isinstance(questions, list) or not questions:
                self._send_json(400, {"error": "No approved questions provided to commit."})
                return
            exam_name = str(payload.get("examName") or "12th CBSE").strip()
            subject = str(payload.get("subject") or "Mathematics").strip()
            paper_cat = str(payload.get("paperCategory") or "").strip()
            win_years = int(payload.get("windowYears") or 15)
            arch_bytes = None
            raw_b64 = str(payload.get("fileBase64") or "").strip()
            if raw_b64:
                try:
                    arch_bytes, _ = pyq_engine.decode_base64_payload(raw_b64)
                except Exception:
                    arch_bytes = None
            commit_res = PYQ_BANK.commit_reviewed_questions(
                questions=questions,
                filename=str(payload.get("filename") or "Approved_PYQ_Batch").strip(),
                board=str(payload.get("board") or exam_name).strip(),
                exam_name=exam_name,
                level_class=str(payload.get("levelClass") or "").strip(),
                subject=subject,
                exam_year=payload.get("examYear"),
                academic_session=str(payload.get("academicSession") or "").strip(),
                paper_set_code=str(payload.get("paperSetCode") or "").strip(),
                paper_code=str(payload.get("paperCode") or "").strip(),
                set_number=str(payload.get("setNumber") or "").strip(),
                paper_category=paper_cat,
                official_evidence_url=str(payload.get("officialSourceUrl") or payload.get("officialEvidenceUrl") or "").strip(),
                official_evidence_ref=str(payload.get("officialRef") or "").strip(),
                raw_bytes=arch_bytes,
                total_pages=int(payload.get("totalPages") or 1),
                ocr_used=bool(payload.get("ocrUsed")),
                approve_clean=bool(payload.get("approveClean", True)),
            )
            evidence = PYQ_BANK.analyze_evidence(exam_name=exam_name, subject=subject, window_years=win_years)
            stored_qs = PYQ_BANK.list_questions(exam_name=exam_name, subject=subject, limit=500)
            self._send_json(200, {"commit": commit_res, "evidence": evidence, "questions": stored_qs})
            return

        if path == "/api/paper/validate":
            paper = payload.get("paper")
            if not isinstance(paper, dict):
                self._send_json(400, {"error": "Missing paper object to validate."})
                return
            paper = enforce_mcq_consistency(paper)
            is_bs = bool(payload.get("isBoardStandard", True))
            q_override = payload.get("questionCountOverride")
            m_override = payload.get("maxMcqsOverride")
            qa = verifiers.audit_and_score_paper_quality(
                paper,
                is_board_standard=is_bs,
                max_mcqs_override=m_override,
                question_count_override=q_override,
                pyq_bank=PYQ_BANK,
            )
            paper["qualityReport"] = qa
            paper["auditMeta"] = {**(paper.get("auditMeta") or {}), "verified": qa["ready"], "qualityScore": qa["score"]}
            self._send_json(200, {"paper": paper, "qualityReport": qa})
            return

        if path == "/api/export-docx":
            papers = payload.get("papers") or ([] if not payload.get("paper") else [payload["paper"]])
            if not isinstance(papers, list) or not papers:
                self._send_json(400, {"error": "No sample paper data provided for DOCX export."})
                return
            include_solutions = bool(payload.get("includeSolutions", True))
            try:
                docx_bytes = docx_exporter.build_papers_docx_bytes(papers, include_solutions=include_solutions)
            except Exception as exc:
                self._send_json(500, {"error": f"Failed to build DOCX: {exc}"})
                return
            first = papers[0]
            slug = re.sub(r"[^a-z0-9]+", "_", f"{first.get('exam', 'exam')}_{first.get('subject', 'paper')}".lower()).strip("_")
            filename = f"{slug}_{len(papers)}_board_sample_paper{'s' if len(papers) > 1 else ''}.docx"
            self.send_response(200)
            self.send_header(
                "Content-Type",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(docx_bytes)))
            self.end_headers()
            self.wfile.write(docx_bytes)
            return

        api_key = get_api_key(payload)
        if not api_key and path not in ("/api/pyq/preview-extract", "/api/pyq/job/process-batch"):
            self._send_json(
                401,
                {
                    "error": (
                        "No Nematron API key provided. Enter your Google Nematron API key in "
                        "API Settings or set NEMOTRON_API_KEY in .env."
                    )
                },
            )
            return

        model = str(payload.get("model") or DEFAULT_MODEL)

        try:
            if path == "/api/syllabus":
                syllabus, grounding = fetch_syllabus(
                    api_key=api_key,
                    model=model,
                    payload=payload,
                )
                self._send_json(
                    200,
                    {
                        "mode": "live-nemotron-search",
                        "model": validate_model_name(model),
                        "syllabus": syllabus,
                        "grounding": grounding,
                    },
                )
            elif path == "/api/analyze":
                sys_inst, prompt = build_analysis_prompt(payload)
                result, grounding = call_nemotron_with_search(
                    api_key=api_key,
                    model=model,
                    prompt=prompt,
                    system_instruction=sys_inst,
                    temperature=0.2,
                )
                self._send_json(
                    200,
                    {
                        "mode": "live-nemotron-search",
                        "model": validate_model_name(model),
                        "analysis": result,
                        "grounding": grounding,
                    },
                )
            elif path == "/api/generate-papers":
                papers, syllabus, grounding = generate_multiple_papers(
                    api_key=api_key,
                    model=model,
                    payload=payload,
                )
                self._send_json(
                    200,
                    {
                        "mode": "live-nemotron-search",
                        "model": validate_model_name(model),
                        "papers": papers,
                        "syllabus": syllabus,
                        "grounding": grounding,
                    },
                )
            elif path == "/api/verify-papers":
                papers_in = payload.get("papers") or []
                if not isinstance(papers_in, list) or not papers_in:
                    raise ValueError("No sample papers provided for verification.")
                appearing_year = str(payload.get("appearingYear") or "2026-27 (Appearing 2027)").strip()
                force = bool(payload.get("force", False))
                verified = verify_papers_bundle(api_key, model, papers_in, appearing_year, force=force)
                self._send_json(
                    200,
                    {
                        "mode": "live-nemotron-search",
                        "model": validate_model_name(model),
                        "papers": verified,
                    },
                )
            elif path == "/api/pyq/job/process-batch":
                job_id = str(payload.get("jobId") or "").strip()
                raw_pnums = payload.get("pageNumbers") or []
                page_numbers = [int(p) for p in raw_pnums if str(p).isdigit()]
                if not job_id or not page_numbers:
                    raise ValueError("jobId and non-empty pageNumbers array are required.")
                batch_id = str(payload.get("batchId") or f"b_{page_numbers[0]}_{page_numbers[-1]}").strip()
                plain_text = str(payload.get("plainText") or "").strip()
                approve_clean = bool(payload.get("approveClean", False))
                det_only = bool(payload.get("deterministicOnly")) or not bool(api_key)
                try:
                    max_retries = max(0, min(5, int(payload.get("maxRetries") if payload.get("maxRetries") is not None else 2)))
                except (TypeError, ValueError):
                    max_retries = 2
                rendered_pages: dict[int, bytes] = {}
                for rp in (payload.get("renderedPages") or []):
                    if isinstance(rp, dict) and rp.get("pageNumber") and rp.get("imageDataUrl"):
                        try:
                            p_bytes, _ = pyq_engine.decode_base64_payload(str(rp["imageDataUrl"]))
                            rendered_pages[int(rp["pageNumber"])] = p_bytes
                        except Exception:
                            pass

                job_snap = PYQ_BANK.get_extraction_job_status(job_id)
                j_exam = job_snap["job"]["examName"]
                j_subj = job_snap["job"]["subject"]
                bilingual_sys = (
                    "You are an academic document archivist processing BILINGUAL Hindi+English Indian examination papers. "
                    "STRICT ENGLISH-ONLY MANDATE: Extract and retain ONLY the verbatim ORIGINAL ENGLISH wording exactly as printed. "
                    "COMPLETELY EXCLUDE ALL Hindi/Devanagari text (NEVER translate Hindi, NEVER extract Hindi version alongside English). "
                    "PRESERVE MATH, UNITS & FORMATTING: Faithfully keep equations, vectors, superscripts, subscripts, units, Assertion (A) + Reason (R), and Case Study passages + all sub-questions together. "
                    "SECTION & NO-SPLITTING RULE: Record the current printed section header (e.g. 'Section A') in `sectionLabel` on each question, emit EXACTLY ONE JSON question item per main printed question number (Q1..QN), keep sub-parts (a)/(b)/(c) or (i)/(ii)/(iii) INSIDE ONE `questionText`, keep internal 'OR' choices inside the same item separated by '[OR]', and NEVER emit standalone section headers/instructions as questions. "
                    "TABLES & DIAGRAMS: Extract printed tables/matrices/match-columns accurately in GitHub-Flavored Markdown inside `tableMarkdown`. "
                    "PRESERVE ORIGINAL DIAGRAMS (NO AI RECREATION): For EVERY figure/circuit/graph/ray-diagram/table image, set `hasDiagramOrTable: true`, provide an exact generous bounding box `diagramBBox: [ymin, xmin, ymax, xmax]` (integers 0-1000) enclosing the ENTIRE diagram INCLUDING all arrows, axes labels, tick numbers, node letters, circuit terminals, units, and figure captions (never cut off labels or swap bboxes between questions!), and summarize labels in `diagramDescription`. Put extra figures (e.g. in OR options or case studies) in `secondaryDiagrams: [{label, bbox, description}]`, and graphical MCQ options in `optionDiagrams: [{label, bbox}]`. "
                    "MULTI-PAGE CONTINUATIONS: If a question starts on the previous page and finishes on this page, set `continuesFromPreviousPage: true`; if it spills onto the next page, set `continuesToNextPage: true`. NEVER invent missing text! "
                    "You MUST return an entry in `pages` for EVERY requested pageNumber, even if 0 questions exist (`questions: []`, `noQuestionsReason: '...'`). Respond ONLY with valid JSON."
                )

                def _llm_batch(page_inputs: list[dict]) -> dict:
                    page_nums_str = ", ".join(str(pi["pageNumber"]) for pi in page_inputs)
                    extra_parts = []
                    blocks = []
                    needs_vision_tier = False
                    for pi in page_inputs:
                        pn = pi["pageNumber"]
                        txt = str(pi.get("text") or "").strip()
                        has_img = bool(pi.get("imageBytes"))
                        if has_img:
                            extra_parts.append(self._prepare_vision_inline_part(pi["imageBytes"], pi.get("mimeType") or "image/png"))
                        if pi.get("isScanned") or pi.get("hasVisualElements"):
                            needs_vision_tier = True
                        if has_img and txt:
                            blocks.append(f"--- PAGE {pn} (HYBRID VISION IMAGE + EMBEDDED TEXT REFERENCE) ---\n{txt[:16000]}")
                        elif has_img:
                            blocks.append(f"--- PAGE {pn} (SCANNED/IMAGE PAGE ATTACHED) ---")
                        else:
                            blocks.append(f"--- PAGE {pn} EMBEDDED TEXT ---\n{txt[:16000]}")
                    pr = f"""Extract ONLY original ENGLISH questions from these {len(page_inputs)} page(s) ({page_nums_str}) of {j_exam} {j_subj}.
Inspect BOTH the attached high-DPI page image(s) AND text reference for symbols, superscripts/subscripts, tables, diagrams, graphs, circuits, Assertion-Reason pairs, Case Studies, and MCQ options.
NO-SPLITTING RULE: Emit EXACTLY ONE JSON question item per main printed question number. Keep sub-parts (a)/(b)/(c) or (i)/(ii)/(iii) inside ONE questionText; keep internal OR alternatives separated by '[OR]'. Put printed section title in sectionLabel.
CRITICAL COMPLETENESS RULE: Include a JSON object in `"pages"` for EVERY requested pageNumber ([{page_nums_str}]). Do NOT omit empty/instruction pages — set `"questions": []` and `"noQuestionsReason"`.
Return JSON:
{{
  "pages": [
    {{
      "pageNumber": 1,
      "noQuestionsReason": "",
      "questions": [
        {{
          "originalQNo": "Q1",
          "sectionLabel": "Section A",
          "questionText": "verbatim ENGLISH wording only (NO Hindi)",
          "chapter": "prescribed chapter",
          "topic": "topic",
          "marks": 1,
          "questionType": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer",
          "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."],
          "tableMarkdown": "",
          "verifiedAnswer": "",
          "extractionConfidence": 0.95,
          "sourceBBox": null,
          "hasDiagramOrTable": false,
          "diagramBBox": null,
          "diagramDescription": "",
          "secondaryDiagrams": [],
          "optionDiagrams": [],
          "continuesFromPreviousPage": false,
          "continuesToNextPage": false,
          "englishMissingOrUnreadable": false,
          "flagReason": "",
          "hindiCounterpartsExcluded": 1
        }}
      ]
    }}
  ]
}}
Document Batch Content:
{chr(10).join(blocks)}"""
                    parsed_res, gr = call_nemotron_with_search(
                        api_key=api_key,
                        model=resolve_stage_model(model, "ocr-vision" if (needs_vision_tier or extra_parts) else "ocr"),
                        prompt=pr,
                        system_instruction=bilingual_sys,
                        temperature=0.0,
                        timeout=120,
                        use_search=False,
                        extra_parts=extra_parts or None,
                    )
                    if gr.get("truncated"):
                        parsed_res["truncated"] = True
                    return parsed_res

                def _llm_single_page(txt: str, img_bytes: bytes | None, mtype: str, pref: str, pnum: int) -> dict:
                    pr = f"""Extract ONLY original ENGLISH questions from Page {pnum} ({pref}) of {j_exam} {j_subj}.
Inspect the attached page image carefully for superscripts/subscripts, mathematical symbols, circuits, graphs, tables (`tableMarkdown`), graphical MCQ options (`optionDiagrams`), secondary figures (`secondaryDiagrams`), and primary figure `diagramBBox: [ymin, xmin, ymax, xmax]` (0-1000).
If this page has zero questions (cover/instructions/blank), return `"questions": []` and set `"noQuestionsReason"`.
Return JSON: {{"pages": [{{"pageNumber": {pnum}, "noQuestionsReason": "", "questions": [{{"originalQNo": "Q1", "sectionLabel": "Section A", "questionText": "...", "chapter": "...", "topic": "...", "marks": 1, "questionType": "MCQ | Assertion-Reason | VSA | SA | Case Study | LA", "options": [], "tableMarkdown": "", "extractionConfidence": 0.92, "sourceBBox": null, "hasDiagramOrTable": false, "diagramBBox": null, "diagramDescription": "", "secondaryDiagrams": [], "optionDiagrams": [], "continuesFromPreviousPage": false, "continuesToNextPage": false, "englishMissingOrUnreadable": false, "flagReason": ""}}]}}]}}"""
                    if txt.strip():
                        pr += f"\nEmbedded Text Reference:\n{txt[:16000]}"
                    extra = [self._prepare_vision_inline_part(img_bytes, mtype or "image/png")] if img_bytes else None
                    parsed_res, gr = call_nemotron_with_search(
                        api_key=api_key,
                        model=resolve_stage_model(model, "ocr-vision" if img_bytes else "ocr"),
                        prompt=pr,
                        system_instruction=bilingual_sys,
                        temperature=0.0,
                        timeout=120,
                        use_search=False,
                        extra_parts=extra,
                    )
                    if gr.get("truncated"):
                        parsed_res["truncated"] = True
                    return parsed_res

                batch_res = PYQ_BANK.process_extraction_batch(
                    job_id=job_id,
                    page_numbers=page_numbers,
                    batch_id=batch_id,
                    rendered_pages=rendered_pages,
                    plain_text=plain_text,
                    approve_clean=approve_clean,
                    max_retries=max_retries,
                    llm_batch_fn=None if det_only else _llm_batch,
                    llm_page_fn=None if det_only else _llm_single_page,
                )
                try:
                    win_yrs = int(payload.get("windowYears") or 15)
                except (TypeError, ValueError):
                    win_yrs = 15
                evidence = PYQ_BANK.analyze_evidence(exam_name=j_exam, subject=j_subj, window_years=win_yrs)
                self._send_json(200, {**batch_res, "evidence": evidence})
            elif path in ("/api/pyq/ingest", "/api/pyq/preview-extract"):
                filename = str(payload.get("filename") or "Uploaded_PYQ").strip()
                board = str(payload.get("board") or payload.get("examName") or "CBSE").strip()
                exam_name = str(payload.get("examName") or "12th CBSE").strip()
                level_class = str(payload.get("levelClass") or "").strip()
                subject = str(payload.get("subject") or "Mathematics").strip()
                academic_session = str(payload.get("academicSession") or "").strip()
                exam_year = payload.get("examYear")
                try:
                    exam_year = int(exam_year) if exam_year not in (None, "", 0) else None
                except (TypeError, ValueError):
                    exam_year = None
                paper_set_code = str(payload.get("paperSetCode") or "").strip()
                plain_text = str(payload.get("plainText") or "").strip()
                raw_b64 = str(payload.get("fileBase64") or "").strip()
                raw_bytes = None
                mime_type = str(payload.get("mimeType") or "").strip()
                if raw_b64:
                    raw_bytes, parsed_mime = pyq_engine.decode_base64_payload(raw_b64)
                    mime_type = mime_type or parsed_mime

                rendered_pages: dict[int, bytes] = {}
                for rp in (payload.get("renderedPages") or []):
                    if isinstance(rp, dict) and rp.get("pageNumber") and rp.get("imageDataUrl"):
                        try:
                            p_bytes, _ = pyq_engine.decode_base64_payload(str(rp["imageDataUrl"]))
                            rendered_pages[int(rp["pageNumber"])] = p_bytes
                        except Exception:
                            pass

                raw_pages = payload.get("pageNumbers")
                page_numbers = None
                if isinstance(raw_pages, list) and raw_pages:
                    page_numbers = [int(p) for p in raw_pages if str(p).isdigit()]
                elif isinstance(raw_pages, str) and raw_pages.strip():
                    page_numbers = []
                    for tok in raw_pages.split(","):
                        tok = tok.strip()
                        if "-" in tok:
                            a, b = tok.split("-", 1)
                            if a.strip().isdigit() and b.strip().isdigit():
                                page_numbers.extend(range(int(a), int(b) + 1))
                        elif tok.isdigit():
                            page_numbers.append(int(tok))
                    page_numbers = sorted(set(page_numbers)) or None

                bilingual_sys = (
                    "You are an academic document archivist processing BILINGUAL Hindi+English Indian board examination papers. "
                    "STRICT ENGLISH-ONLY MANDATE: Detect Hindi and English versions of each question regardless of side-by-side column, top/bottom, or interleaved page layout. "
                    "Extract and retain ONLY the verbatim ORIGINAL ENGLISH version exactly as printed. "
                    "COMPLETELY EXCLUDE ALL Hindi/Devanagari text. NEVER translate, paraphrase, rewrite, or guess an English version from Hindi! "
                    "If the English version is missing, unreadable, cropped, or garbled, set `englishMissingOrUnreadable: true`, leave `questionText` empty/explanatory tag, and describe the reason in `flagReason`. "
                    "Preserve exact original question numbers (`originalQNo`), subparts (i)/(ii)/(a)/(b), marks, 4 MCQ options, negative signs, fractions, equations, symbols, superscripts/subscripts, scientific notation, tables, and diagram/graph labels. "
                    "PRESERVE ORIGINAL DIAGRAMS (DO NOT RECREATE): Whenever a question has a visual figure, circuit, ray diagram, or graph on the page image, set `hasDiagramOrTable: true`, give its full bounding box `[ymin, xmin, ymax, xmax]` in 0-1000 normalized page coordinates (`diagramBBox`) INCLUDING all arrows, node labels, axes, tick values, and captions, describe labels in `diagramDescription`, and set `svgDiagram: null`. Respond ONLY with valid JSON."
                )

                def _extract_txt(chunk_text: str, page_ref: str) -> list[dict]:
                    pr = f"""Extract ONLY the verbatim ORIGINAL ENGLISH examination questions from this bilingual Hindi+English page excerpt ({exam_name} {subject}, ref={page_ref}).
Return JSON:
{{
  "questions": [
    {{
      "originalQNo": "e.g. Q1 or Q21(a)",
      "questionText": "verbatim ENGLISH wording only (NO Hindi characters; preserve subparts, tables, equations, diagram labels/descriptions)",
      "chapter": "best matching prescribed chapter name",
      "topic": "specific concept/topic",
      "subtopic": "",
      "marks": 1,
      "questionType": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer",
      "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."],
      "verifiedAnswer": "only if answer key is printed in excerpt, else ''",
      "extractionConfidence": 0.95,
      "hasDiagramOrTable": false,
      "diagramBBox": null,
      "diagramDescription": "",
      "svgDiagram": null,
      "englishMissingOrUnreadable": false,
      "flagReason": "",
      "hindiCounterpartsExcluded": 1,
      "pageRef": "{page_ref}"
    }}
  ]
}}
Document Page Text:\n{chunk_text[:18000]}"""
                    parsed_res, _ = call_nemotron_with_search(api_key=api_key, model=resolve_stage_model(model, "ocr"), prompt=pr, system_instruction=bilingual_sys, temperature=0.0, timeout=90, use_search=False)
                    return [q for q in (parsed_res.get("questions") or []) if isinstance(q, dict)]

                def _extract_page_multimodal(chunk_text: str, page_img_bytes: bytes | None, mtype: str, page_ref: str) -> list[dict]:
                    pr = f"""Extract ONLY the verbatim ORIGINAL ENGLISH examination questions from this {exam_name} {subject} page ({page_ref}).
Inspect the page image carefully for ALL equations, superscripts/subscripts, tables (`tableMarkdown`), figures, circuits, ray diagrams, graphs, secondary figures (`secondaryDiagrams`), graphical MCQ options (`optionDiagrams`), and bounding boxes.
If a question includes a diagram/figure/graph/table, you MUST:
1) Set `"hasDiagramOrTable": true`
2) Set `"diagramBBox": [ymin, xmin, ymax, xmax]` (0-1000 enclosing the ENTIRE figure including all labels, arrows, axes ticks, and node letters)
3) Summarize labels/values in `"diagramDescription"`, extract printed tables in `"tableMarkdown"`, and keep `"svgDiagram": null` (preserve original figure crop cleanly without recreating via AI).
Exclude ALL Hindi/Devanagari text (never translate Hindi). Keep subparts, `[OR]` alternatives, Assertion-Reason, and Case Study passages intact.
Return JSON:
{{
  "questions": [
    {{
      "originalQNo": "Q1",
      "sectionLabel": "Section A",
      "questionText": "verbatim ENGLISH wording only",
      "chapter": "prescribed chapter",
      "topic": "topic",
      "marks": 1,
      "questionType": "MCQ | Assertion-Reason | Very Short Answer | Short Answer | Case Study | Long Answer",
      "options": ["(A) ...", "(B) ...", "(C) ...", "(D) ..."],
      "tableMarkdown": "",
      "verifiedAnswer": "",
      "extractionConfidence": 0.95,
      "hasDiagramOrTable": false,
      "diagramBBox": [ymin, xmin, ymax, xmax] or null,
      "diagramDescription": "",
      "secondaryDiagrams": [],
      "optionDiagrams": [],
      "svgDiagram": null,
      "continuesFromPreviousPage": false,
      "continuesToNextPage": false,
      "englishMissingOrUnreadable": false,
      "flagReason": "",
      "hindiCounterpartsExcluded": 1,
      "pageRef": "{page_ref}"
    }}
  ]
}}"""
                    if chunk_text.strip():
                        pr += f"\nEmbedded PDF Text Reference:\n{chunk_text[:16000]}"
                    extra = (
                        [self._prepare_vision_inline_part(page_img_bytes, mtype or "image/png")]
                        if page_img_bytes
                        else None
                    )
                    parsed_res, _ = call_nemotron_with_search(api_key=api_key, model=resolve_stage_model(model, "ocr-vision" if page_img_bytes else "ocr"), prompt=pr, system_instruction=bilingual_sys, temperature=0.0, timeout=120, use_search=False, extra_parts=extra)
                    return [q for q in (parsed_res.get("questions") or []) if isinstance(q, dict)]

                def _ocr_bytes(doc_bytes: bytes, mtype: str, page_ref: str) -> list[dict]:
                    return _extract_page_multimodal("", doc_bytes, mtype, page_ref)

                paper_cat = str(payload.get("paperCategory") or "").strip()
                use_llm = bool(api_key) and not bool(payload.get("deterministicOnly"))
                if path == "/api/pyq/preview-extract":
                    preview = PYQ_BANK.preview_document_extraction(
                        filename=filename,
                        raw_bytes=raw_bytes,
                        plain_text=plain_text,
                        mime_type=mime_type,
                        exam_name=exam_name,
                        subject=subject,
                        exam_year=exam_year,
                        academic_session=academic_session,
                        paper_set_code=paper_set_code,
                        paper_category=paper_cat,
                        page_numbers=page_numbers,
                        rendered_pages=rendered_pages,
                        llm_extract_text_fn=_extract_txt if use_llm else None,
                        llm_ocr_fn=_ocr_bytes if use_llm else None,
                        llm_page_fn=_extract_page_multimodal if use_llm else None,
                    )
                    self._send_json(200, {"preview": preview})
                else:
                    res = PYQ_BANK.ingest_document(
                        filename=filename,
                        raw_bytes=raw_bytes,
                        plain_text=plain_text,
                        mime_type=mime_type,
                        board=board,
                        exam_name=exam_name,
                        level_class=level_class,
                        subject=subject,
                        exam_year=exam_year,
                        academic_session=academic_session,
                        paper_set_code=paper_set_code,
                        paper_code=str(payload.get("paperCode") or "").strip(),
                        set_number=str(payload.get("setNumber") or "").strip(),
                        paper_category=paper_cat,
                        official_evidence_url=str(payload.get("officialSourceUrl") or payload.get("officialEvidenceUrl") or "").strip(),
                        official_evidence_ref=str(payload.get("officialRef") or "").strip(),
                        rendered_pages=rendered_pages,
                        llm_extract_text_fn=_extract_txt,
                        llm_ocr_fn=_ocr_bytes,
                        llm_page_fn=_extract_page_multimodal,
                    )
                    win_years = int(payload.get("windowYears") or 15)
                    evidence = PYQ_BANK.analyze_evidence(exam_name=exam_name, subject=subject, window_years=win_years)
                    self._send_json(200, {"ingest": res, "evidence": evidence, "questions": PYQ_BANK.list_questions(exam_name=exam_name, subject=subject, limit=500)})
            elif path == "/api/paper/regenerate-question":
                paper = payload.get("paper")
                q_num = int(payload.get("questionNumber") or 0)
                if not isinstance(paper, dict) or q_num <= 0:
                    raise ValueError("Valid paper object and questionNumber required.")
                instruction = str(payload.get("instruction") or "Generate a distinct, high-yield syllabus-compliant replacement question.").strip()
                exam = str(paper.get("exam") or "12th CBSE")
                subject = str(paper.get("subject") or "Mathematics")
                appearing_year = str(paper.get("appearingYear") or "2026-27 (Appearing 2027)")
                target_q = None
                other_qs = []
                for sec in paper.get("sections") or []:
                    for q in sec.get("questions") or []:
                        if int(q.get("number") or 0) == q_num:
                            target_q = q
                        else:
                            other_qs.append(f"Q{q.get('number')}: {str(q.get('questionText') or '')[:90]}")
                if target_q is None:
                    raise ValueError(f"Question Q{q_num} not found in paper.")
                deleted_block = format_deleted_topics_constraint(exam, subject, appearing_year)
                sys_i = "You are PYQIFY. Replace a single question cleanly keeping exact marks, unit, questionType, and zero ambiguity, plus a independently verified step-by-step solution. Respond ONLY with JSON."
                pr = f"""Replace ONLY Q{q_num} in this {exam} {subject} ({appearing_year}) sample paper.
{deleted_block}
Current slot metadata:
- number: {q_num}
- unit: {target_q.get('unit')}
- chapter: {target_q.get('chapter')}
- type: {target_q.get('type')}
- marks: {target_q.get('marks')}
- hasOptions: {bool(target_q.get('options'))}
- hasOrChoice: {bool(isinstance(target_q.get('orQuestion'), dict) and target_q['orQuestion'].get('questionText'))}
User regeneration guidance: {instruction}
Do NOT duplicate these existing paper questions:
{chr(10).join(other_qs[:25])}

Return ONLY valid JSON:
{{
  "question": {{
    "number": {q_num},
    "type": "{target_q.get('type') or 'Subjective'}",
    "marks": {int(target_q.get('marks') or 1)},
    "chapter": "{target_q.get('chapter') or ''}",
    "unit": "{target_q.get('unit') or ''}",
    "difficulty": "{target_q.get('difficulty') or 'Medium'}",
    "probabilityTag": "AI Regenerated",
    "pyqReference": "Regenerated Slot",
    "questionText": "complete self-contained question in Unicode math (explicitly say scalar/vector projection, with/without replacement; for Assertion-Reason include Assertion (A) and Reason (R) + 4 standard A-R options)",
    "options": {json.dumps(exam_configs.STANDARD_AR_OPTIONS if 'assertion' in str(target_q.get('type') or '').lower() else ([] if not target_q.get('options') else ['Option A', 'Option B', 'Option C', 'Option D']))},
    "stepByStepSolution": "complete crisp textbook steps",
    "correctAnswer": "exact final answer matching options/steps verbatim",
    "orQuestion": null
  }}
}}"""
                rep_json, _ = call_nemotron_with_search(api_key=api_key, model=model, prompt=pr, system_instruction=sys_i, temperature=0.25, timeout=90, use_search=False)
                new_q = rep_json.get("question")
                if not isinstance(new_q, dict) or not new_q.get("questionText"):
                    raise ValueError("Model failed to return replacement question JSON.")
                # Audit the single replacement at T=0
                audited_items = _audit_question_batch(api_key, DEFAULT_MODEL if "lite" in model.lower() else model, exam, subject, appearing_year, [new_q])
                new_q["number"] = q_num
                for sec in paper.get("sections") or []:
                    for idx_q, q in enumerate(sec.get("questions") or []):
                        if int(q.get("number") or 0) == q_num:
                            sec["questions"][idx_q] = new_q
                if audited_items:
                    _apply_audit_items(paper, {q_num: audited_items[0]})
                paper = enforce_mcq_consistency(paper)
                qa = verifiers.audit_and_score_paper_quality(paper, pyq_bank=PYQ_BANK)
                paper["qualityReport"] = qa
                paper["auditMeta"] = {**(paper.get("auditMeta") or {}), "verified": qa["ready"], "qualityScore": qa["score"]}
                self._send_json(200, {"paper": paper, "qualityReport": qa})
            elif path == "/api/paper/verify-question":
                paper = payload.get("paper")
                q_num = int(payload.get("questionNumber") or 0)
                if not isinstance(paper, dict) or q_num <= 0:
                    raise ValueError("Valid paper object and questionNumber required.")
                target_q = None
                for sec in paper.get("sections") or []:
                    for q in sec.get("questions") or []:
                        if int(q.get("number") or 0) == q_num:
                            target_q = q
                            break
                if target_q is None:
                    raise ValueError(f"Question Q{q_num} not found.")
                subject = str(paper.get("subject") or "")
                exam = str(paper.get("exam") or "")
                appearing_year = str(paper.get("appearingYear") or "2026-27 (Appearing 2027)")
                sympy_recalc = verifiers.recompute_question_answer(target_q, subject)
                if sympy_recalc.get("verified") and sympy_recalc.get("recomputedAnswer"):
                    target_q["correctAnswer"] = sympy_recalc["recomputedAnswer"]
                    target_q["stepByStepSolution"] = (
                        f"Deterministic Verification ({sympy_recalc['method']}):\nResult = {sympy_recalc['recomputedAnswer']}"
                    )
                else:
                    audited_items = _audit_question_batch(api_key, DEFAULT_MODEL if "lite" in model.lower() else model, exam, subject, appearing_year, [target_q])
                    if audited_items:
                        _apply_audit_items(paper, {q_num: audited_items[0]})
                paper = enforce_mcq_consistency(paper)
                qa = verifiers.audit_and_score_paper_quality(paper, pyq_bank=PYQ_BANK)
                paper["qualityReport"] = qa
                paper["auditMeta"] = {**(paper.get("auditMeta") or {}), "verified": qa["ready"], "qualityScore": qa["score"]}
                self._send_json(200, {"paper": paper, "qualityReport": qa, "recomputeInfo": sympy_recalc})
            elif path == "/api/paper/regenerate-section":
                paper = payload.get("paper")
                sec_idx = int(payload.get("sectionIndex") or 0)
                sections = paper.get("sections") or [] if isinstance(paper, dict) else []
                if not isinstance(paper, dict) or sec_idx < 0 or sec_idx >= len(sections):
                    raise ValueError("Valid paper and sectionIndex required.")
                target_sec = sections[sec_idx]
                exam = str(paper.get("exam") or "12th CBSE")
                subject = str(paper.get("subject") or "Mathematics")
                appearing_year = str(paper.get("appearingYear") or "2026-27 (Appearing 2027)")
                instruction = str(payload.get("instruction") or "Regenerate this section with completely fresh, distinct, high-yield board problems.").strip()
                deleted_block = format_deleted_topics_constraint(exam, subject, appearing_year)
                other_qs = [
                    f"Q{q.get('number')}: {str(q.get('questionText') or '')[:80]}"
                    for s_i, sec in enumerate(sections)
                    if s_i != sec_idx
                    for q in (sec.get("questions") or [])
                ]
                slot_specs = [
                    {
                        "number": q.get("number"),
                        "type": q.get("type"),
                        "marks": q.get("marks"),
                        "unit": q.get("unit"),
                        "chapter": q.get("chapter"),
                        "hasOrChoice": exam_configs._question_has_or_choice(q),
                    }
                    for q in (target_sec.get("questions") or [])
                ]
                sys_i = "You are PYQIFY. Regenerate all questions in this single section keeping exact question numbers, marks, units, Assertion-Reason structure, and internal OR slots. Respond ONLY with JSON."
                pr = f"""Regenerate ONLY {target_sec.get('sectionName')} for {exam} {subject} ({appearing_year}).
{deleted_block}
Guidance: {instruction}
Required question slots (preserve exact `number`, `marks`, `unit`, `type`, and include complete `orQuestion` wherever `hasOrChoice` is true):
{json.dumps(slot_specs, ensure_ascii=False)}
Do NOT duplicate these questions from other sections:
{chr(10).join(other_qs[:30])}
Return ONLY valid JSON: {{"questions": [ {{ "number": ..., "type": "...", "marks": ..., "unit": "...", "chapter": "...", "difficulty": "...", "probabilityTag": "AI Regenerated", "pyqReference": "Regenerated Section", "questionText": "...", "options": [...], "stepByStepSolution": "...", "correctAnswer": "...", "orQuestion": null }} ]}}"""
                sec_json, _ = call_nemotron_with_search(api_key=api_key, model=model, prompt=pr, system_instruction=sys_i, temperature=0.28, timeout=120, use_search=False)
                new_qs = [q for q in (sec_json.get("questions") or []) if isinstance(q, dict)]
                if len(new_qs) != len(slot_specs):
                    raise ValueError(f"Expected {len(slot_specs)} questions for section, got {len(new_qs)}.")
                for spec, nq in zip(slot_specs, new_qs):
                    nq["number"] = spec["number"]
                    nq["marks"] = spec["marks"]
                    nq["unit"] = nq.get("unit") or spec["unit"]
                    nq["type"] = nq.get("type") or spec["type"]
                audited_items = _audit_question_batch(api_key, DEFAULT_MODEL if "lite" in model.lower() else model, exam, subject, appearing_year, new_qs)
                target_sec["questions"] = new_qs
                _apply_audit_items(paper, {it["number"]: it for it in audited_items if isinstance(it, dict) and it.get("number") is not None})
                paper = enforce_mcq_consistency(paper)
                qa = verifiers.audit_and_score_paper_quality(paper, pyq_bank=PYQ_BANK)
                paper["qualityReport"] = qa
                paper["auditMeta"] = {**(paper.get("auditMeta") or {}), "verified": qa["ready"], "qualityScore": qa["score"]}
                self._send_json(200, {"paper": paper, "qualityReport": qa})
            else:
                single_payload = dict(payload)
                single_payload["paperCount"] = 1
                papers, syllabus, grounding = generate_multiple_papers(
                    api_key=api_key,
                    model=model,
                    payload=single_payload,
                )
                self._send_json(
                    200,
                    {
                        "mode": "live-nemotron-search",
                        "model": validate_model_name(model),
                        "paper": papers[0],
                        "syllabus": syllabus,
                        "grounding": grounding,
                    },
                )
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except RuntimeError as exc:
            err_msg = str(exc)
            if "API_KEY_INVALID" in err_msg or "API key not valid" in err_msg:
                src = (
                    "Browser API Settings key (open API Settings to update or clear it so .env is used)"
                    if str(payload.get("apiKey") or "").strip()
                    else ".env file (NEMOTRON_API_KEY)"
                )
                err_msg = f"{err_msg} [Key source checked: {src}]"
            self._send_json(502, {"error": err_msg})
        except Exception as exc:  # pragma: no cover - defensive fallback
            self._send_json(500, {"error": f"Unexpected server error: {exc}"})

    def _serve_static(self, raw_path: str) -> None:
        rel_path = raw_path.lstrip("/") or "index.html"
        if rel_path not in ALLOWED_STATIC_FILES:
            self.send_error(403 if ".." in rel_path or rel_path.startswith(".") else 404, "Not found")
            return

        target = (PUBLIC_DIR / rel_path).resolve()

        # Prevent path traversal outside PUBLIC_DIR
        try:
            target.relative_to(PUBLIC_DIR.resolve())
        except ValueError:
            self.send_error(403, "Forbidden")
            return

        if not target.is_file():
            self.send_error(404, "File not found")
            return

        mime_type, _ = mimetypes.guess_type(str(target))
        mime_type = mime_type or "application/octet-stream"
        if mime_type.startswith("text/") or mime_type in ("application/javascript", "application/json"):
            mime_type = f"{mime_type}; charset=utf-8"

        try:
            content = target.read_bytes()
        except OSError:
            self.send_error(500, "Failed to read file")
            return

        self.send_response(200)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    load_dotenv(ENV_PATH)
    port = int(os.environ.get("PORT", "8765"))
    host = os.environ.get("HOST", "127.0.0.1")
    server = ThreadingHTTPServer((host, port), ExampointHandler)
    print(f"PYQIFY running at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down PYQIFY server.", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
