"""
Independent Automatic PDF Verification Engine for Exampoint AI.

Runs separately from the PDF extraction stage so the extractor never approves its own output.
Cross-checks every extracted question against independent source evidence:
  1. Archived original PDF binary & native layout text extraction (pypdf layout mode + XObjects)
  2. High-DPI (280-300 DPI) rendered original page PNGs & cropped diagram assets
  3. Native pixel-ink verification & bounding-box collision checks
  4. Independent OCR / multimodal visual verification callback (distinct from extractor)

Checks 11 failure dimensions:
  - Missing questions & subquestions
  - Missing MCQ options
  - Incorrect numerical values
  - Missing or incorrect mathematical symbols
  - Incorrect equations
  - Missing diagrams
  - Incorrect diagram associations
  - Truncated questions
  - Incorrect units
  - Missing tables
  - Incorrect numbering & page order

Assigns explicit verification statuses:
  - "Verified"
  - "Needs reprocessing"
  - "Uncertain"
  - "Failed verification"

When errors are detected:
  1. Locates the exact page and region in the archived source PDF.
  2. Reprocesses ONLY the affected region/page up to configurable `max_retries`.
  3. Compares each candidate extraction against original source evidence.
  4. Applies corrections ONLY when supported by evidence (rejecting unsupported mutations).
  5. Records full timestamped correction history per question and per verification run.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
from pathlib import Path
import re
import time
from typing import Any, Callable

try:
    from pypdf import PdfReader  # type: ignore
except ImportError:  # pragma: no cover
    PdfReader = None

try:
    from docx_exporter import normalize_math_text  # type: ignore
except ImportError:  # pragma: no cover
    def normalize_math_text(text: str) -> str:  # type: ignore
        return str(text or "")

import pyq_engine

VERIFY_STATUS_VERIFIED = "Verified"
VERIFY_STATUS_NEEDS_REPROCESS = "Needs reprocessing"
VERIFY_STATUS_UNCERTAIN = "Uncertain"
VERIFY_STATUS_FAILED = "Failed verification"

VERIFY_STATUSES = (
    VERIFY_STATUS_VERIFIED,
    VERIFY_STATUS_NEEDS_REPROCESS,
    VERIFY_STATUS_UNCERTAIN,
    VERIFY_STATUS_FAILED,
)

CHECK_NAMES = (
    "missing_questions_or_subquestions",
    "missing_mcq_options",
    "incorrect_numerical_values",
    "missing_or_incorrect_math_symbols",
    "incorrect_equations",
    "missing_diagrams",
    "incorrect_diagram_associations",
    "truncated_questions",
    "incorrect_units",
    "missing_tables",
    "incorrect_numbering_and_page_order",
)

_SUP_TO_ASCII = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ₀₁₂₃₄₅₆₇₈₉₊₋−", "0123456789+-n0123456789+--")
_CTRL_OR_REPLACE_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd]")
_RAW_LATEX_LEFTOVER_RE = re.compile(r"\\(?:frac|dfrac|tfrac|cfrac|sqrt|times|theta|alpha|beta|circ|vec|hat|mathbb)\b")
_MATH_SYMBOL_CHARS = ("π", "θ", "α", "β", "γ", "δ", "Δ", "λ", "μ", "ν", "ρ", "σ", "φ", "ω", "Ω", "ε", "τ", "∇", "∫", "∑", "√", "≤", "≥", "≠", "±", "∓", "×", "÷", "°", "∈", "∉", "∪", "∩", "→", "⇒", "∞", "∠", "△", "⊥", "∥")
_MULTI_CHAR_UNIT_RE = re.compile(
    r"(?<![A-Za-z])(?:"
    r"m/s²|m/s\^2|cm/s|km/h|m/s|"
    r"μF|uF|pF|nF|mF|μC|uC|mC|μA|uA|mA|kV|mV|"
    r"kΩ|MΩ|mΩ|Ω|Hz|kHz|MHz|GHz|eV|MeV|keV|°C|"
    r"cm⁻¹|m⁻¹|cm|mm|km|nm|μm|kg|mg|gm|kJ|kW|MW|Wb|Pa|atm|mol"
    r")(?![A-Za-z])"
)
_NUMBERED_UNIT_RE = re.compile(r"(?<=\d)\s*(?:F|C|A|V|N|J|W|K|T|H|g)(?![A-Za-z])")
_TRUNCATION_TAIL_RE = re.compile(
    r"(?:\b(?:and|or|of|the|a|an|in|on|at|by|to|for|with|from|which|that|find|calculate|determine|evaluate|show|prove|if|when|where|such)\s*$|[,+\-×÷=<>\[(]\s*$)",
    re.IGNORECASE,
)
_TABLE_CUE_RE = re.compile(
    r"\b(?:following\s+table|given\s+table|table\s+below|table\s+shows|match\s+(?:the\s+)?column|corner\s+point|frequency\s+distribution|truth\s+table)\b",
    re.IGNORECASE,
)
_MCQ_OPT_MARKER_RE = re.compile(r"\([A-D]\)|\b[A-D]\.\s+", re.MULTILINE)


def _normalize_for_compare(text: str) -> str:
    s = normalize_math_text(str(text or "")).translate(_SUP_TO_ASCII)
    s = s.replace("−", "-")
    return re.sub(r"\s+", " ", s).strip()


def _extract_numeric_tokens(text: str) -> set[str]:
    norm = _normalize_for_compare(text)
    # Keep binary subtraction separate from negative numbers (e.g. `x-2` -> subtraction, `=-2` -> negative 2)
    norm = re.sub(r"(?<=[A-Za-z0-9)\]])-(?=\d)", " - ", norm)
    toks = re.findall(r"-?\d+(?:\.\d+)?", norm)
    return {t.lstrip("+") for t in toks}


def _extract_unit_tokens(text: str) -> set[str]:
    norm = normalize_math_text(str(text or ""))
    found = set()
    for m in _MULTI_CHAR_UNIT_RE.findall(norm):
        found.add(m.replace("uF", "μF").replace("uC", "μC").replace("uA", "μA"))
    for m in _NUMBERED_UNIT_RE.findall(norm):
        found.add(m.strip())
    return found


def _extract_math_symbols(text: str) -> set[str]:
    norm = normalize_math_text(str(text or ""))
    return {sym for sym in _MATH_SYMBOL_CHARS if sym in norm}


def _extract_equations(text: str) -> list[str]:
    norm = _normalize_for_compare(text)
    eqs = re.findall(r"[A-Za-z0-9πθΩμΔ()\[\]^*/+\-\s]{1,30}(?:=|<=|>=|<|>)[A-Za-z0-9πθΩμΔ()\[\]^*/+\-\s]{1,30}", norm)
    return [re.sub(r"\s+", "", e) for e in eqs if re.search(r"[A-Za-z0-9]", e)]


def _balanced_brackets(text: str) -> bool:
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack: list[str] = []
    for idx, ch in enumerate(str(text or "")):
        if ch in pairs:
            # Skip unclosed ')' check for option labels like A) ONLY when no '(' precedes
            stack.append(pairs[ch])
        elif ch in (")", "]", "}"):
            if not stack:
                # Tolerate CBSE style `A)` / `1)` / `i)` markers without opening paren
                if ch == ")" and idx >= 1 and (text[idx - 1].isalnum()):
                    continue
                return False
            if stack[-1] == ch:
                stack.pop()
            else:
                return False
    return len(stack) == 0


def _clean_english_pdf_lines(page_text: str) -> list[str]:
    """Keep English/math lines from bilingual layout text so Hindi question lines do not fake missing counts."""
    out: list[str] = []
    for ln in str(page_text or "").splitlines():
        s = ln.strip()
        if not s:
            continue
        if pyq_engine._is_predominantly_hindi_line(s):
            continue
        out.append(s)
    return out


def _extract_pdf_qnos_from_page_text(page_text: str) -> list[dict[str, Any]]:
    """Detect printed English question numbers and their text spans on a native PDF page."""
    lines = _clean_english_pdf_lines(page_text)
    q_re = re.compile(r"^\s*(?:Q\.?\s*(\d{1,3})\.?|(\d{1,3})\.)\s+(.+)$", re.IGNORECASE)
    found: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for s in lines:
        if re.match(r"^\s*SECTION\s*[-–:]?\s*[A-E]\b", s, re.IGNORECASE) and len(s) < 60:
            continue
        m = q_re.match(s)
        if m:
            qnum = m.group(1) or m.group(2) or ""
            body = m.group(3).strip()
            if body and len(re.findall(r"[A-Za-z]", body)) >= 3:
                if current is not None:
                    found.append(current)
                current = {"qno": f"Q{qnum}", "num": int(qnum), "lines": [s]}
                continue
        if current is not None:
            current["lines"].append(s)
    if current is not None:
        found.append(current)
    for item in found:
        item["text"] = "\n".join(item["lines"]).strip()
    return found


def _locate_question_span_in_page_text(page_text: str, orig_qno: str, q_text: str) -> str:
    """Locate the native PDF text block matching orig_qno (or strongest text overlap)."""
    spans = _extract_pdf_qnos_from_page_text(page_text)
    if not spans:
        return ""
    base, _, _ = pyq_engine._canonical_qno_parts(orig_qno)
    candidates = [sp for sp in spans if base and str(sp["num"]) == base]
    if len(candidates) == 1:
        return candidates[0]["text"]
    pool = candidates or spans
    best_span = ""
    best_score = 0.0
    for sp in pool:
        jacc, contain = pyq_engine._similarity_scores(q_text, sp["text"])
        score = max(jacc, contain * 0.9)
        if score > best_score:
            best_score = score
            best_span = sp["text"]
    return best_span if (best_score >= 0.25 or len(candidates) == 1) else ""


def _subquestion_labels(text: str) -> set[str]:
    low = str(text or "").lower()
    romans = set(re.findall(r"(?:^|[\s\n])\((i{1,3}|iv|vi{0,3})\)(?=\s|$)", low))
    alphas = set(re.findall(r"(?:^|[\s\n])\(([a-d])\)(?=\s+[a-z])", low))
    # Exclude MCQ options (A)...(D) when followed directly by short numeric/choice values
    if all(x in ("a", "b", "c", "d") for x in alphas) and len(alphas) >= 3:
        alphas = set()
    return romans | alphas


def _image_digest(raw_data_url_or_bytes: str | bytes | None) -> str:
    if not raw_data_url_or_bytes:
        return ""
    if isinstance(raw_data_url_or_bytes, str):
        s = raw_data_url_or_bytes.strip()
        if ";base64," in s:
            try:
                b = base64.b64decode(s.split(",", 1)[1])
                return hashlib.sha256(b).hexdigest()[:16]
            except Exception:
                return ""
        return ""
    return hashlib.sha256(raw_data_url_or_bytes).hexdigest()[:16]


class PdfVerificationEngine:
    """
    Independent automatic verification & targeted region reprocessing engine for PDF PYQ extractions.
    Uses PyqBank strictly for archived PDFs, stored questions, crop assets, and history persistence.
    """

    def __init__(self, bank: pyq_engine.PyqBank) -> None:
        self.bank = bank

    def _load_source_pdf(self, source_pdf: str, exam_name: str = "", subject: str = "") -> tuple[bytes | None, Any, int, list[dict[str, Any]]]:
        """Load archived original PDF bytes and inspect every page natively without trusting prior extraction."""
        arch_path = ""
        with self.bank._connect() as conn:
            row = conn.execute(
                "SELECT archive_pdf_path FROM extraction_jobs WHERE filename = ? AND archive_pdf_path != '' ORDER BY updated_at DESC LIMIT 1",
                (source_pdf,),
            ).fetchone()
            if row and row["archive_pdf_path"]:
                arch_path = str(row["archive_pdf_path"])
            if not arch_path:
                qrow = conn.execute(
                    "SELECT archive_pdf_path FROM questions WHERE source_pdf = ? AND archive_pdf_path != '' ORDER BY id DESC LIMIT 1",
                    (source_pdf,),
                ).fetchone()
                if qrow and qrow["archive_pdf_path"]:
                    arch_path = str(qrow["archive_pdf_path"])
        if not arch_path:
            return None, None, 0, []
        full = Path(arch_path) if Path(arch_path).is_absolute() else (self.bank.db_path.parent / arch_path)
        if not full.exists():
            return None, None, 0, []
        try:
            raw_bytes = full.read_bytes()
        except OSError:
            return None, None, 0, []
        doc_kind = pyq_engine.resolve_document_kind(source_pdf, "")
        if raw_bytes[:5] == b"%PDF-" or doc_kind == "pdf":
            insp = self.bank.inspect_pdf_pages(raw_bytes)
            reader = None
            if PdfReader is not None:
                try:
                    reader = PdfReader(io.BytesIO(raw_bytes))
                except Exception:
                    reader = None
            return raw_bytes, reader, int(insp.get("totalPages") or 0), list(insp.get("pages") or [])
        if doc_kind == "image":
            return raw_bytes, None, 1, [
                {"pageNumber": 1, "charCount": 0, "isScanned": True, "hasVisualElements": True, "text": ""}
            ]
        if doc_kind in ("text", "docx"):
            derived = pyq_engine.derive_text_for_non_pdf(source_pdf, raw_bytes)
            if derived.strip():
                chunks = pyq_engine.split_text_document_pages(derived)
                pages = [
                    {
                        "pageNumber": idx + 1,
                        "charCount": len(chunk),
                        "isScanned": False,
                        "hasVisualElements": False,
                        "text": chunk,
                    }
                    for idx, chunk in enumerate(chunks)
                ]
                return raw_bytes, None, len(chunks), pages
            return raw_bytes, None, 0, []
        insp = self.bank.inspect_pdf_pages(raw_bytes)
        reader = None
        if PdfReader is not None:
            try:
                reader = PdfReader(io.BytesIO(raw_bytes))
            except Exception:
                reader = None
        return raw_bytes, reader, int(insp.get("totalPages") or 0), list(insp.get("pages") or [])

    def _locate_region_bbox(self, rec: dict[str, Any], index_on_page: int, total_on_page: int) -> list[int]:
        """Locate the source page region bounding box for a question cleanly."""
        bbox = rec.get("diagramBBox")
        norm = pyq_engine._normalize_bbox_coords(bbox) if bbox else None
        if norm is not None:
            # Expand slightly around the recorded bbox so clipped labels/equations/options are captured on reprocess
            return [
                max(10, int(norm[0]) - 60),
                max(20, int(norm[1]) - 40),
                min(990, int(norm[2]) + 60),
                min(980, int(norm[3]) + 40),
            ]
        band_h = max(320, int(920 / max(1, total_on_page)))
        y0 = max(10, min(975 - band_h, int((index_on_page / max(1, total_on_page)) * 860)))
        return [y0, 25, min(990, y0 + band_h), 975]

    @staticmethod
    def _build_issue(category: str, severity: str, message: str, detail: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "category": category,
            "severity": severity,  # "error" | "reprocess" | "uncertain"
            "message": message,
            "detail": detail or {},
        }

    def evaluate_question_against_source(
        self,
        rec: dict[str, Any],
        *,
        page_meta: dict[str, Any] | None,
        total_pages: int,
        page_png: bytes | None,
        same_page_peers: list[dict[str, Any]],
        same_paper_peers: list[dict[str, Any]],
        independent_verify_fn: Callable[[dict[str, Any], bytes | None, bytes | None, str], dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """
        Run all per-question checks independently against source PDF text, rendered page PNG, crop pixels,
        and optional independent OCR/visual analyzer. Returns {status, checksPassed, checksFailed, issues, evidenceUsed}.
        """
        issues: list[dict[str, Any]] = []
        checks_run: list[str] = []
        evidence_used: list[str] = []

        qtxt = str(rec.get("questionText") or "").strip()
        qtype = str(rec.get("questionType") or "").strip()
        opts = list(rec.get("options") or [])
        opt_diags = list(rec.get("optionDiagrams") or [])
        tbl_md = str(rec.get("tableMarkdown") or "").strip()
        oq = str(rec.get("originalQNo") or "").strip()
        sec = str(rec.get("sectionLabel") or "").strip()
        p_num = int(rec.get("pageNumber") or 0)
        if p_num <= 0 and rec.get("pageRef"):
            mp = re.search(r"(\d+)", str(rec["pageRef"]))
            if mp:
                p_num = int(mp.group(1))

        page_text = str((page_meta or {}).get("text") or "").strip()
        is_scanned = bool((page_meta or {}).get("isScanned", not bool(page_text)))
        if page_text:
            evidence_used.append("native_pdf_layout_text")
        if page_png:
            evidence_used.append("original_page_image_280dpi")

        source_span = _locate_question_span_in_page_text(page_text, oq, qtxt) if page_text else ""

        # Optional independent OCR / Visual analyzer (separate model stage, NEVER extraction self-approval)
        ind_report: dict[str, Any] = {}
        crop_bytes: bytes | None = None
        raw_diag = str(rec.get("diagramImage") or "").strip()
        if raw_diag.startswith("data:image/") and ";base64," in raw_diag:
            try:
                crop_bytes = base64.b64decode(raw_diag.split(",", 1)[1])
            except Exception:
                crop_bytes = None
        elif rec.get("diagramAssetPath"):
            crop_bytes = self.bank.get_crop_asset_bytes(str(rec["diagramAssetPath"]))

        if callable(independent_verify_fn) and (page_png or source_span or page_text):
            evidence_used.append("independent_visual_ocr_verifier")
            try:
                ind_report = independent_verify_fn(rec, page_png, crop_bytes, source_span or page_text) or {}
            except Exception as exc:
                issues.append(
                    self._build_issue(
                        "missing_or_incorrect_math_symbols",
                        "uncertain",
                        f"Independent visual verifier call failed ({exc}); manual check recommended.",
                    )
                )

        # Combine native PDF span + any independent visual OCR transcript as ground truth reference
        ind_text = str(ind_report.get("independentSourceText") or ind_report.get("sourceQuestionText") or "").strip()
        ref_text = ind_text or source_span

        # 1. Missing questions / subquestions (subpart coverage on this question)
        checks_run.append("missing_questions_or_subquestions")
        if not qtxt or len(re.findall(r"[A-Za-z]", qtxt)) < 5:
            issues.append(
                self._build_issue("missing_questions_or_subquestions", "reprocess", "Extracted question text is empty or critically incomplete.")
            )
        elif ref_text:
            ref_subs = _subquestion_labels(ref_text)
            ext_subs = _subquestion_labels(qtxt)
            missing_subs = sorted(ref_subs - ext_subs)
            if missing_subs:
                issues.append(
                    self._build_issue(
                        "missing_questions_or_subquestions",
                        "reprocess",
                        f"Subquestion(s) present in source PDF missing from extraction: {', '.join(missing_subs)}",
                        {"missingSubquestions": missing_subs},
                    )
                )

        # 2. Missing MCQ options
        checks_run.append("missing_mcq_options")
        src_has_mcq_opts = len(_MCQ_OPT_MARKER_RE.findall(ref_text)) >= 3 if ref_text else False
        if qtype in ("MCQ", "Assertion-Reason") or src_has_mcq_opts:
            opt_cnt = max(len(opts), len(opt_diags))
            if opt_cnt < 4:
                issues.append(
                    self._build_issue(
                        "missing_mcq_options",
                        "reprocess",
                        f"Expected 4 MCQ options for {qtype or 'MCQ'}, found {opt_cnt}.",
                        {"foundOptions": opt_cnt},
                    )
                )
            elif any(not str(o).strip() for o in opts):
                issues.append(self._build_issue("missing_mcq_options", "reprocess", "One or more MCQ options are blank."))

        # 3. Incorrect numerical values
        checks_run.append("incorrect_numerical_values")
        if ref_text:
            # Strip leading printed question number & trailing [Marks] badge before comparing numbers
            ref_body = re.sub(r"^\s*(?:Q\.?\s*\d{1,3}\.?|\d{1,3}\.)\s+", "", ref_text)
            ref_body = re.sub(r"\[(\d+)\s*(?:M|Marks?)?\]|\(\d+\s*Marks?\)", "", ref_body, flags=re.IGNORECASE)
            ext_body = re.sub(r"\[(\d+)\s*(?:M|Marks?)?\]|\(\d+\s*Marks?\)", "", f"{qtxt}\n{' '.join(opts)}\n{tbl_md}", flags=re.IGNORECASE)
            ref_nums = _extract_numeric_tokens(ref_body)
            ext_nums = _extract_numeric_tokens(ext_body)
            # Flag significant source numbers omitted or sign-flipped cleanly
            missing_nums = sorted(n for n in ref_nums if n not in ext_nums)
            if missing_nums:
                issues.append(
                    self._build_issue(
                        "incorrect_numerical_values",
                        "reprocess",
                        f"Numerical value(s) in source PDF missing/altered in extraction: {', '.join(missing_nums[:6])}",
                        {"missingNumbers": missing_nums[:8], "extractedNumbers": sorted(ext_nums)[:8]},
                    )
                )

        # 4. Missing or incorrect mathematical symbols
        checks_run.append("missing_or_incorrect_math_symbols")
        if _CTRL_OR_REPLACE_RE.search(qtxt) or any(_CTRL_OR_REPLACE_RE.search(str(o)) for o in opts):
            issues.append(
                self._build_issue(
                    "missing_or_incorrect_math_symbols",
                    "reprocess",
                    "Corrupted control characters or replacement glyph (U+FFFD) present in extracted text.",
                )
            )
        if _RAW_LATEX_LEFTOVER_RE.search(qtxt):
            issues.append(
                self._build_issue(
                    "missing_or_incorrect_math_symbols",
                    "reprocess",
                    "Unnormalized raw LaTeX command remains in extracted text.",
                )
            )
        if ref_text:
            ref_syms = _extract_math_symbols(ref_text)
            ext_syms = _extract_math_symbols(f"{qtxt}\n{' '.join(opts)}\n{tbl_md}")
            missing_syms = sorted(ref_syms - ext_syms)
            if missing_syms:
                issues.append(
                    self._build_issue(
                        "missing_or_incorrect_math_symbols",
                        "reprocess",
                        f"Mathematical symbol(s) in source missing from extraction: {' '.join(missing_syms)}",
                        {"missingSymbols": missing_syms},
                    )
                )

        # 5. Incorrect equations
        checks_run.append("incorrect_equations")
        if not _balanced_brackets(qtxt):
            issues.append(
                self._build_issue(
                    "incorrect_equations",
                    "reprocess",
                    "Unbalanced brackets/parentheses in mathematical expression.",
                )
            )
        if re.search(r"(?:^|\s)[=<>≤≥≠]\s*$|\b(?:lhs|rhs)\b.*=\s*$", _normalize_for_compare(qtxt)):
            issues.append(
                self._build_issue("incorrect_equations", "reprocess", "Equation has missing operand around relational operator.")
            )
        if ref_text:
            ref_eqs = _extract_equations(ref_text)
            ext_eqs = _extract_equations(f"{qtxt} {' '.join(opts)}")
            for req in ref_eqs:
                if req not in ext_eqs:
                    # Check if operator flipped (+ <-> -, < <-> >) or RHS dropped
                    issues.append(
                        self._build_issue(
                            "incorrect_equations",
                            "reprocess",
                            f"Equation mismatch vs original source PDF: expected `{req}`.",
                            {"expectedEquation": req, "extractedEquations": ext_eqs[:4]},
                        )
                    )
                    break

        # 6. Missing diagrams
        checks_run.append("missing_diagrams")
        needs_diag = bool(rec.get("hasDiagramOrTable") or pyq_engine._QUESTION_NEEDS_DIAGRAM_RE.search(qtxt) or ind_report.get("diagramRequiredOnPage"))
        if needs_diag and not tbl_md:
            if not crop_bytes and not opt_diags:
                issues.append(
                    self._build_issue("missing_diagrams", "reprocess", "Question requires a diagram/figure, but no diagram image is linked.")
                )
            elif crop_bytes and page_png:
                crop_ink = pyq_engine._png_nonwhite_ratio(crop_bytes)
                if crop_ink < 0.001 and pyq_engine._png_nonwhite_ratio(page_png) >= 0.004:
                    issues.append(
                        self._build_issue("missing_diagrams", "reprocess", "Linked diagram crop is visually blank on a non-blank PDF page.")
                    )

        # 7. Incorrect diagram associations
        checks_run.append("incorrect_diagram_associations")
        norm_b = pyq_engine._normalize_bbox_coords(rec.get("diagramBBox")) if rec.get("diagramBBox") else None
        if norm_b is not None:
            for peer in same_page_peers:
                if peer.get("id") == rec.get("id"):
                    continue
                if str(peer.get("originalQNo") or "") == oq and oq:
                    continue
                pb = pyq_engine._normalize_bbox_coords(peer.get("diagramBBox")) if peer.get("diagramBBox") else None
                if pb is not None and pyq_engine._bbox_iou(norm_b, pb) >= 0.70:
                    issues.append(
                        self._build_issue(
                            "incorrect_diagram_associations",
                            "reprocess",
                            f"Diagram bounding box overlaps (>=70% IoU) with peer {peer.get('originalQNo') or peer.get('id')} on Page {p_num}.",
                        )
                    )
                    break
        my_dig = _image_digest(raw_diag or crop_bytes)
        if my_dig and not rec.get("diagramAssetPath", "").endswith("_fb.png"):
            for peer in same_paper_peers:
                if peer.get("id") == rec.get("id"):
                    continue
                if str(peer.get("originalQNo") or "") == oq and oq:
                    continue
                p_dig = _image_digest(peer.get("diagramImage"))
                if p_dig and p_dig == my_dig:
                    issues.append(
                        self._build_issue(
                            "incorrect_diagram_associations",
                            "reprocess",
                            f"Identical diagram image shared with different question {peer.get('originalQNo') or peer.get('id')}.",
                        )
                    )
                    break
        if ind_report.get("diagramMismatch") is True or ind_report.get("diagramMatchesQuestion") is False:
            issues.append(
                self._build_issue(
                    "incorrect_diagram_associations",
                    "reprocess",
                    str(ind_report.get("diagramIssueNote") or "Independent visual verifier reported diagram does not match question."),
                )
            )

        # 8. Truncated questions
        checks_run.append("truncated_questions")
        clean_q_tail = re.sub(r"\[(\d+)\s*(?:M|Marks?)?\]|\(\d+\s*Marks?\)", "", qtxt, flags=re.IGNORECASE).strip()
        combined_ext_len = len(f"{clean_q_tail} {' '.join(str(o) for o in opts)}".strip())
        ref_clean_len = len(
            re.sub(r"\[(\d+)\s*(?:M|Marks?)?\]|\(\d+\s*Marks?\)", "", re.sub(r"^\s*(?:Q\.?\s*\d{1,3}\.?|\d{1,3}\.)\s+", "", ref_text), flags=re.IGNORECASE).strip()
        )
        if _TRUNCATION_TAIL_RE.search(clean_q_tail):
            issues.append(
                self._build_issue("truncated_questions", "reprocess", "Question stem ends mid-sentence or at a dangling operator.")
            )
        elif ref_text and ref_clean_len >= 40 and combined_ext_len < 0.62 * ref_clean_len:
            issues.append(
                self._build_issue(
                    "truncated_questions",
                    "reprocess",
                    f"Extracted text is significantly shorter ({combined_ext_len} chars) than source PDF span ({ref_clean_len} chars).",
                )
            )
        if rec.get("continuesToNextPage"):
            issues.append(
                self._build_issue("truncated_questions", "reprocess", "Question marked continuing onto next page without merged tail.")
            )

        # 9. Incorrect units
        checks_run.append("incorrect_units")
        if ref_text:
            ref_units = _extract_unit_tokens(ref_text)
            ext_units = _extract_unit_tokens(f"{qtxt}\n{' '.join(opts)}\n{tbl_md}")
            missing_units = sorted(ref_units - ext_units)
            if missing_units:
                issues.append(
                    self._build_issue(
                        "incorrect_units",
                        "reprocess",
                        f"Unit mismatch/omission vs original PDF: expected {', '.join(missing_units)}.",
                        {"missingUnits": missing_units, "extractedUnits": sorted(ext_units)},
                    )
                )

        # 10. Missing tables
        checks_run.append("missing_tables")
        src_has_table = bool(ind_report.get("tablePresentInSource")) or bool(ref_text and _TABLE_CUE_RE.search(ref_text))
        q_mentions_table = bool(_TABLE_CUE_RE.search(qtxt))
        if (src_has_table or q_mentions_table) and not tbl_md:
            issues.append(
                self._build_issue("missing_tables", "reprocess", "Source/question references a table, but structured tableMarkdown is missing.")
            )

        # 11. Incorrect numbering & page order (per-question page range check; sequence checked at paper level too)
        checks_run.append("incorrect_numbering_and_page_order")
        if total_pages > 0 and (p_num <= 0 or p_num > total_pages):
            issues.append(
                self._build_issue(
                    "incorrect_numbering_and_page_order",
                    "reprocess",
                    f"Question pageNumber ({p_num}) is outside valid PDF page range 1..{total_pages}.",
                )
            )

        # Independent verdict: also check if page is scanned without independent visual OCR or native text!
        if is_scanned and not page_text and not ind_text and not issues:
            evidence_used.append("no_embedded_text_or_independent_ocr")
            issues.append(
                self._build_issue(
                    "missing_or_incorrect_math_symbols",
                    "uncertain",
                    "Scanned page has zero embedded text and no independent OCR audit ran — cannot mark Verified.",
                )
            )

        if any(i["severity"] == "error" for i in issues):
            status = VERIFY_STATUS_FAILED
        elif any(i["severity"] == "reprocess" for i in issues):
            status = VERIFY_STATUS_NEEDS_REPROCESS
        elif any(i["severity"] == "uncertain" for i in issues) or not evidence_used:
            status = VERIFY_STATUS_UNCERTAIN
        else:
            status = VERIFY_STATUS_VERIFIED

        # Independent explicit verdict override if visual auditor returned explicit failed/uncertain issues
        for iv_msg in (ind_report.get("issues") or []):
            if str(iv_msg).strip():
                issues.append(self._build_issue("incorrect_numerical_values", "reprocess", str(iv_msg).strip()))
                status = VERIFY_STATUS_NEEDS_REPROCESS

        return {
            "status": status,
            "issues": issues,
            "checksRun": checks_run,
            "evidenceUsed": evidence_used,
            "pageNumber": p_num,
            "sourceSpanFound": bool(source_span),
            "independentReport": ind_report,
        }

    def _audit_collection_structure(
        self,
        records: list[dict[str, Any]],
        pages_meta: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Verify missing printed questions/subquestions & question numbering / page ordering across the whole PDF."""
        # Collect all printed English Q# across original PDF pages
        pdf_qnos_by_page: dict[int, list[dict[str, Any]]] = {}
        expected_q_nums: list[tuple[int, int]] = []
        for pm in pages_meta:
            pn = int(pm.get("pageNumber") or 0)
            txt = str(pm.get("text") or "")
            if not txt:
                continue
            qlist = _extract_pdf_qnos_from_page_text(txt)
            pdf_qnos_by_page[pn] = qlist
            for qitem in qlist:
                expected_q_nums.append((pn, int(qitem["num"])))

        extracted_nums_by_sec: dict[str, list[tuple[int, int, dict[str, Any]]]] = {}
        extracted_all_nums: set[int] = set()
        page_order_issues: list[dict[str, Any]] = []
        prev_page_for_sec: dict[str, int] = {}

        # Sort by id / insertion order or check monotonicity across extracted page order
        for rec in records:
            pno = int(rec.get("pageNumber") or 0)
            if pno <= 0 and rec.get("pageRef"):
                mp = re.search(r"(\d+)", str(rec["pageRef"]))
                pno = int(mp.group(1)) if mp else 0
            sec = str(rec.get("sectionLabel") or "").strip()
            base, _, _ = pyq_engine._canonical_qno_parts(rec.get("originalQNo") or "")
            if base and base.isdigit():
                bnum = int(base)
                extracted_all_nums.add(bnum)
                extracted_nums_by_sec.setdefault(sec, []).append((pno, bnum, rec))
            if sec in prev_page_for_sec and pno > 0 and pno < prev_page_for_sec[sec]:
                page_order_issues.append(
                    {
                        "questionId": rec.get("id"),
                        "originalQNo": rec.get("originalQNo"),
                        "category": "incorrect_numbering_and_page_order",
                        "message": f"{rec.get('originalQNo')} pageNumber {pno} regressed below prior page {prev_page_for_sec[sec]} in {sec or 'document'}.",
                    }
                )
            if pno > 0:
                prev_page_for_sec[sec] = pno

        # Detect missing printed questions from PDF layout text vs extracted bank
        missing_questions: list[dict[str, Any]] = []
        for pn, qnum in expected_q_nums:
            if qnum not in extracted_all_nums:
                missing_questions.append(
                    {
                        "pageNumber": pn,
                        "originalQNo": f"Q{qnum}",
                        "category": "missing_questions_or_subquestions",
                        "message": f"Printed Q{qnum} detected on Page {pn} of source PDF is missing from extracted records.",
                    }
                )

        # Detect numbering skips / backward Q# within same section
        numbering_anomalies: list[dict[str, Any]] = list(page_order_issues)
        for sec, seq in extracted_nums_by_sec.items():
            seen_in_sec: set[int] = set()
            prev_n = 0
            for pno, bnum, rec in seq:
                if bnum in seen_in_sec:
                    numbering_anomalies.append(
                        {
                            "questionId": rec.get("id"),
                            "originalQNo": rec.get("originalQNo"),
                            "category": "incorrect_numbering_and_page_order",
                            "message": f"Duplicate question number Q{bnum} within section '{sec or 'default'}'.",
                        }
                    )
                if prev_n > 0 and bnum < prev_n:
                    numbering_anomalies.append(
                        {
                            "questionId": rec.get("id"),
                            "originalQNo": rec.get("originalQNo"),
                            "category": "incorrect_numbering_and_page_order",
                            "message": f"Out-of-order numbering: Q{bnum} appears after Q{prev_n} in '{sec or 'default'}'.",
                        }
                    )
                seen_in_sec.add(bnum)
                prev_n = bnum

        return {
            "missingQuestions": missing_questions,
            "numberingAndPageOrderIssues": numbering_anomalies,
            "pdfPrintedQuestionCount": len(expected_q_nums),
        }

    def _is_candidate_evidence_supported(
        self,
        old_rec: dict[str, Any],
        cand: dict[str, Any],
        page_meta: dict[str, Any] | None,
        page_png: bytes | None,
        old_eval: dict[str, Any],
        new_eval: dict[str, Any],
    ) -> tuple[bool, list[str], str]:
        """
        Accept reprocessed candidate fields ONLY when supported by original PDF/visual evidence
        and strictly reducing or resolving verified issues without inventing content.
        """
        if not cand or not isinstance(cand, dict):
            return False, [], "Empty reprocessed output."

        old_txt = str(old_rec.get("questionText") or "")
        new_txt = str(cand.get("questionText") or old_txt).strip()
        if pyq_engine.contains_hindi_text(new_txt):
            return False, [], "Rejected candidate containing inline Devanagari Hindi characters."

        page_text = str((page_meta or {}).get("text") or "").strip()
        has_source_support = bool(cand.get("evidenceSupported", False) or cand.get("diagramBBox") or page_text)
        if not has_source_support and page_png is None:
            return False, [], "No independent source text or page image available to corroborate candidate."

        applied: list[str] = []
        old_cats = {i["category"] for i in old_eval["issues"]}
        new_cats = {i["category"] for i in new_eval["issues"]}

        # Block any candidate introducing a NEW failing category OR inventing numbers not found in source PDF
        introduced = new_cats - old_cats
        if introduced:
            return False, [], f"Candidate introduced new unverified issue(s): {', '.join(sorted(introduced))}"

        if page_text:
            src_span = _locate_question_span_in_page_text(page_text, str(old_rec.get("originalQNo") or ""), new_txt) or page_text
            src_nums = _extract_numeric_tokens(src_span)
            old_nums = _extract_numeric_tokens(f"{old_txt}\n{' '.join(old_rec.get('options') or [])}")
            cand_nums = _extract_numeric_tokens(f"{new_txt}\n{' '.join(cand.get('options') or [])}")
            hallucinated_nums = sorted(cand_nums - src_nums - old_nums)
            if src_nums and hallucinated_nums:
                return (
                    False,
                    [],
                    f"Candidate introduced uncorroborated numerical value(s) not present in source PDF: {', '.join(hallucinated_nums[:5])}",
                )

        if len(new_eval["issues"]) < len(old_eval["issues"]) or new_eval["status"] == VERIFY_STATUS_VERIFIED:
            if new_txt != old_txt and new_txt:
                applied.append("questionText")
            if list(cand.get("options") or []) != list(old_rec.get("options") or []):
                applied.append("options")
            if str(cand.get("tableMarkdown") or "") != str(old_rec.get("tableMarkdown") or ""):
                applied.append("tableMarkdown")
            if str(cand.get("diagramImage") or "") != str(old_rec.get("diagramImage") or ""):
                applied.append("diagramImage")
            if cand.get("diagramBBox") and cand.get("diagramBBox") != old_rec.get("diagramBBox"):
                applied.append("diagramBBox")
            return bool(applied) or (new_eval["status"] == VERIFY_STATUS_VERIFIED), applied, "Supported by independent source evidence."

        return False, [], f"Candidate did not resolve existing error(s): {', '.join(sorted(new_cats))}"

    def verify_pdf_extraction(
        self,
        *,
        source_pdf: str,
        exam_name: str = "",
        subject: str = "",
        max_retries: int = 2,
        independent_verify_fn: Callable[[dict[str, Any], bytes | None, bytes | None, str], dict[str, Any]] | None = None,
        reprocess_region_fn: Callable[[dict[str, Any], bytes | None, bytes | None, str, list[dict[str, Any]], int], dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """
        Execute the full separate verification workflow for an archived & extracted PDF:
          Locate -> Independent Check (all 11 dimensions) -> Reprocess affected region (up to max_retries)
          -> Compare against source -> Apply only evidence-supported corrections -> Persist history & statuses.
        """
        if not source_pdf:
            raise ValueError("sourcePdf is required for PDF verification.")
        retries_cap = max(0, min(int(max_retries if max_retries is not None else 2), 5))

        all_rows = self.bank.list_questions(exam_name=exam_name, subject=subject, limit=2000)
        target_rows = [r for r in all_rows if str(r.get("sourcePdf") or "").strip() == source_pdf]
        if not target_rows:
            raise ValueError(f"No extracted questions found in PYQ bank for '{source_pdf}'.")

        target_rows.sort(key=lambda r: (int(r.get("pageNumber") or 9999), int(r.get("id") or 0)))

        raw_bytes, _, total_pages, pages_meta = self._load_source_pdf(source_pdf, exam_name, subject)
        pages_by_num = {int(pm["pageNumber"]): pm for pm in pages_meta}
        page_png_cache: dict[int, bytes | None] = {}

        def _get_page_png(pn: int) -> bytes | None:
            if pn < 1:
                return None
            if pn not in page_png_cache:
                rendered = None
                if raw_bytes:
                    if raw_bytes[:5] == b"%PDF-" or pyq_engine.resolve_document_kind(source_pdf, "") == "pdf":
                        rendered = pyq_engine.render_pdf_page_png(raw_bytes, pn, dpi=280)
                    if rendered is None:
                        rendered = self.bank.get_archived_pdf_page_image(
                            source_pdf=source_pdf,
                            page_num=pn,
                            exam_name=exam_name,
                            subject=subject,
                            dpi=280,
                        )
                page_png_cache[pn] = rendered
            return page_png_cache[pn]

        # Group by page for same-page peer diagram collision checks
        rows_by_page: dict[int, list[dict[str, Any]]] = {}
        for r in target_rows:
            pn = int(r.get("pageNumber") or 0)
            if pn <= 0 and r.get("pageRef"):
                mp = re.search(r"(\d+)", str(r["pageRef"]))
                pn = int(mp.group(1)) if mp else 1
            rows_by_page.setdefault(pn, []).append(r)

        structure_audit = self._audit_collection_structure(target_rows, pages_meta)
        struct_issues_by_qid: dict[int, list[dict[str, Any]]] = {}
        for ni in structure_audit["numberingAndPageOrderIssues"]:
            if ni.get("questionId"):
                struct_issues_by_qid.setdefault(int(ni["questionId"]), []).append(ni)

        verified_results: list[dict[str, Any]] = []
        status_counts = {st: 0 for st in VERIFY_STATUSES}
        total_corrections_applied = 0
        total_corrections_rejected = 0

        for idx_r, rec in enumerate(target_rows):
            qid = int(rec["id"])
            pn = int(rec.get("pageNumber") or 0)
            if pn <= 0 and rec.get("pageRef"):
                mp = re.search(r"(\d+)", str(rec["pageRef"]))
                pn = int(mp.group(1)) if mp else 1
            pm = pages_by_num.get(pn)
            p_png = _get_page_png(pn)
            page_peers = rows_by_page.get(pn, [])
            pos_on_page = next((i for i, x in enumerate(page_peers) if x.get("id") == qid), 0)

            working = dict(rec)
            history: list[dict[str, Any]] = list(rec.get("correctionHistory") or [])
            attempts_used = 0

            eval_res = self.evaluate_question_against_source(
                working,
                page_meta=pm,
                total_pages=total_pages or max(pages_by_num.keys() or [1]),
                page_png=p_png,
                same_page_peers=page_peers,
                same_paper_peers=target_rows,
                independent_verify_fn=independent_verify_fn,
            )
            # Attach collection-level numbering / page-order defects cleanly
            for si in struct_issues_by_qid.get(qid, []):
                eval_res["issues"].append(
                    self._build_issue("incorrect_numbering_and_page_order", "error", si["message"])
                )
                eval_res["status"] = VERIFY_STATUS_FAILED

            # Configurable Reprocessing Loop when issues exist
            if eval_res["status"] in (VERIFY_STATUS_NEEDS_REPROCESS, VERIFY_STATUS_FAILED) and retries_cap > 0:
                for attempt in range(1, retries_cap + 1):
                    attempts_used = attempt
                    reg_bbox = self._locate_region_bbox(working, pos_on_page, len(page_peers))
                    reg_png = pyq_engine.crop_png_normalized(p_png, reg_bbox) if p_png else None
                    page_text_str = str((pm or {}).get("text") or "")
                    reg_text = _locate_question_span_in_page_text(page_text_str, working.get("originalQNo") or "", working.get("questionText") or "") or page_text_str

                    cand_patch: dict[str, Any] = {}
                    if callable(reprocess_region_fn):
                        try:
                            cand_patch = reprocess_region_fn(working, p_png, reg_png, reg_text, eval_res["issues"], attempt) or {}
                        except Exception as exc:
                            history.append(
                                {
                                    "attempt": attempt,
                                    "timestamp": round(time.time(), 3),
                                    "pageNumber": pn,
                                    "regionBBox": reg_bbox,
                                    "previousStatus": eval_res["status"],
                                    "candidateStatus": eval_res["status"],
                                    "detectedIssues": [i["message"] for i in eval_res["issues"]],
                                    "actionTaken": "reprocess_callback_failed",
                                    "appliedFields": [],
                                    "rejectedReason": str(exc),
                                }
                            )
                            break
                    elif reg_text or reg_png:
                        # Deterministic source-backed repair attempt for text/options/subparts from native layout text
                        cand_patch = {}
                        if reg_text and len(reg_text) > len(str(working.get("questionText") or "")) + 8:
                            parsed_det = pyq_engine.fallback_extract_bilingual_page_text(reg_text, f"Page {pn}")
                            base_w, _, _ = pyq_engine._canonical_qno_parts(working.get("originalQNo") or "")
                            match_det = next(
                                (p for p in parsed_det if pyq_engine._canonical_qno_parts(p.get("originalQNo") or "")[0] == base_w),
                                parsed_det[0] if len(parsed_det) == 1 else None,
                            )
                            if match_det:
                                cand_patch.update(match_det)
                                cand_patch["evidenceSupported"] = True
                        if any(i["category"] == "missing_diagrams" for i in eval_res["issues"]) and reg_png:
                            cand_patch["diagramImage"] = f"data:image/png;base64,{base64.b64encode(reg_png).decode('ascii')}"
                            cand_patch["diagramAssetPath"] = self.bank.save_diagram_crop_asset(
                                reg_png, source_pdf, pn, f"{working.get('originalQNo') or qid}_fb"
                            )
                            cand_patch["hasDiagramOrTable"] = True
                            cand_patch["evidenceSupported"] = True

                    candidate = {**working, **cand_patch}
                    # Re-crop diagram if candidate returned a new diagramBBox
                    if p_png and cand_patch.get("diagramBBox") and not cand_patch.get("diagramImage"):
                        new_crop = pyq_engine.crop_png_normalized(p_png, cand_patch["diagramBBox"])
                        if new_crop:
                            candidate["diagramImage"] = f"data:image/png;base64,{base64.b64encode(new_crop).decode('ascii')}"
                            candidate["diagramAssetPath"] = self.bank.save_diagram_crop_asset(
                                new_crop, source_pdf, pn, f"{working.get('originalQNo') or qid}_ver{attempt}"
                            )
                            candidate["hasDiagramOrTable"] = True
                            candidate["svgDiagram"] = ""
                    candidate = pyq_engine.audit_bilingual_english_only(candidate)

                    cand_eval = self.evaluate_question_against_source(
                        candidate,
                        page_meta=pm,
                        total_pages=total_pages or max(pages_by_num.keys() or [1]),
                        page_png=p_png,
                        same_page_peers=page_peers,
                        same_paper_peers=target_rows,
                        independent_verify_fn=independent_verify_fn,
                    )
                    # Preserve collection-level numbering / page-order defects unless numbering/page actually changed
                    for si in struct_issues_by_qid.get(qid, []):
                        cand_eval["issues"].append(
                            self._build_issue("incorrect_numbering_and_page_order", "error", si["message"])
                        )
                        cand_eval["status"] = VERIFY_STATUS_FAILED
                    # Preserve colliding diagram association unless explicit independent visual bbox replaced it
                    if (
                        any(i["category"] == "incorrect_diagram_associations" for i in eval_res["issues"])
                        and not callable(reprocess_region_fn)
                        and not any(i["category"] == "incorrect_diagram_associations" for i in cand_eval["issues"])
                    ):
                        cand_eval["issues"].append(
                            self._build_issue(
                                "incorrect_diagram_associations",
                                "uncertain",
                                "Colliding diagram bbox cannot be resolved without independent visual re-cropping.",
                            )
                        )
                        if cand_eval["status"] == VERIFY_STATUS_VERIFIED:
                            cand_eval["status"] = VERIFY_STATUS_UNCERTAIN
                    supported, applied_fields, decision_msg = self._is_candidate_evidence_supported(
                        working, candidate, pm, p_png, eval_res, cand_eval
                    )
                    if supported and applied_fields:
                        total_corrections_applied += 1
                        prev_st = eval_res["status"]
                        working = candidate
                        eval_res = cand_eval
                        history.append(
                            {
                                "attempt": attempt,
                                "timestamp": round(time.time(), 3),
                                "pageNumber": pn,
                                "regionBBox": reg_bbox,
                                "previousStatus": prev_st,
                                "candidateStatus": cand_eval["status"],
                                "detectedIssues": [i["message"] for i in eval_res["issues"]],
                                "actionTaken": "applied_evidence_backed_correction",
                                "appliedFields": applied_fields,
                                "rejectedReason": "",
                                "evidenceSummary": decision_msg,
                            }
                        )
                        if eval_res["status"] == VERIFY_STATUS_VERIFIED:
                            break
                    else:
                        total_corrections_rejected += 1
                        history.append(
                            {
                                "attempt": attempt,
                                "timestamp": round(time.time(), 3),
                                "pageNumber": pn,
                                "regionBBox": reg_bbox,
                                "previousStatus": eval_res["status"],
                                "candidateStatus": cand_eval["status"],
                                "detectedIssues": [i["message"] for i in eval_res["issues"]],
                                "actionTaken": "rejected_unsupported_or_insufficient_correction",
                                "appliedFields": [],
                                "rejectedReason": decision_msg,
                            }
                        )

            # Finalize status after retries: never silently accept unresolved errors!
            final_status = eval_res["status"]
            if final_status == VERIFY_STATUS_NEEDS_REPROCESS and retries_cap > 0:
                # Reprocessing exhausted without resolving contradiction -> mark Failed verification or Uncertain
                final_status = (
                    VERIFY_STATUS_UNCERTAIN
                    if not eval_res["sourceSpanFound"] and not callable(independent_verify_fn)
                    else VERIFY_STATUS_FAILED
                )

            status_counts[final_status] = status_counts.get(final_status, 0) + 1

            # Map strictly to DB review gate so unresolved items stay flagged and are never marked clean verified
            if final_status == VERIFY_STATUS_VERIFIED:
                db_ver_status = "verified"
                db_manual_flag = 0
                db_reason = ""
            else:
                db_ver_status = "flagged_uncertain"
                db_manual_flag = 1
                db_reason = " | ".join(i["message"] for i in eval_res["issues"][:4]) or f"Auto-verification status: {final_status}"

            report_obj = {
                "status": final_status,
                "issues": eval_res["issues"],
                "checksRun": eval_res["checksRun"],
                "evidenceUsed": eval_res["evidenceUsed"],
                "attempts": attempts_used,
                "verifiedAt": round(time.time(), 3),
            }

            with self.bank._connect() as conn:
                conn.execute(
                    """
                    UPDATE questions
                    SET question_text = ?, options_json = ?, table_markdown = ?,
                        diagram_image = ?, diagram_bbox_json = ?, diagram_asset_path = ?,
                        svg_diagram = ?, has_diagram_or_table = ?,
                        verification_status = ?, needs_manual_review = ?, review_reason = ?,
                        auto_verify_status = ?, auto_verify_report_json = ?,
                        correction_history_json = ?, verify_attempts = ?,
                        fingerprint = ?, archetype_sig = ?
                    WHERE id = ?
                    """,
                    (
                        working["questionText"],
                        json.dumps(working.get("options") or [], ensure_ascii=False),
                        str(working.get("tableMarkdown") or ""),
                        str(working.get("diagramImage") or "")[:450000],
                        json.dumps(working["diagramBBox"]) if isinstance(working.get("diagramBBox"), (list, tuple)) and len(working["diagramBBox"]) == 4 else "",
                        str(working.get("diagramAssetPath") or ""),
                        str(working.get("svgDiagram") or "")[:30000],
                        1 if working.get("hasDiagramOrTable") else 0,
                        db_ver_status,
                        db_manual_flag,
                        db_reason[:500],
                        final_status,
                        json.dumps(report_obj, ensure_ascii=False),
                        json.dumps(history, ensure_ascii=False),
                        attempts_used,
                        pyq_engine.compute_fingerprint(working["questionText"]),
                        pyq_engine.compute_structural_signature(working["questionText"]),
                        qid,
                    ),
                )
            verified_results.append(
                {
                    "id": qid,
                    "originalQNo": working.get("originalQNo") or "",
                    "pageNumber": pn,
                    "autoVerifyStatus": final_status,
                    "verificationStatus": db_ver_status,
                    "issues": eval_res["issues"],
                    "evidenceUsed": eval_res["evidenceUsed"],
                    "attempts": attempts_used,
                    "correctionHistory": history,
                }
            )

        run_summary = {
            "sourcePdf": source_pdf,
            "examName": exam_name or target_rows[0].get("examName") or "",
            "subject": subject or target_rows[0].get("subject") or "",
            "totalQuestionsChecked": len(target_rows),
            "totalPagesInPdf": total_pages,
            "maxRetries": retries_cap,
            "statusCounts": status_counts,
            "missingQuestionsInPdf": structure_audit["missingQuestions"],
            "numberingAndPageOrderIssues": structure_audit["numberingAndPageOrderIssues"],
            "pdfPrintedQuestionCount": structure_audit["pdfPrintedQuestionCount"],
            "correctionsApplied": total_corrections_applied,
            "correctionsRejected": total_corrections_rejected,
            "allQuestionsVerified": (
                status_counts.get(VERIFY_STATUS_VERIFIED, 0) == len(target_rows)
                and len(structure_audit["missingQuestions"]) == 0
                and len(structure_audit["numberingAndPageOrderIssues"]) == 0
            ),
            "results": verified_results,
            "verifiedAt": round(time.time(), 3),
        }

        with self.bank._connect() as conn:
            conn.execute(
                """
                INSERT INTO pdf_verification_runs (
                    source_pdf, exam_name, subject, total_questions,
                    verified_count, needs_reprocessing_count, uncertain_count, failed_count,
                    missing_questions_count, corrections_applied, corrections_rejected,
                    report_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_pdf,
                    run_summary["examName"],
                    run_summary["subject"],
                    len(target_rows),
                    status_counts.get(VERIFY_STATUS_VERIFIED, 0),
                    status_counts.get(VERIFY_STATUS_NEEDS_REPROCESS, 0),
                    status_counts.get(VERIFY_STATUS_UNCERTAIN, 0),
                    status_counts.get(VERIFY_STATUS_FAILED, 0),
                    len(structure_audit["missingQuestions"]),
                    total_corrections_applied,
                    total_corrections_rejected,
                    json.dumps(
                        {
                            "missingQuestionsInPdf": structure_audit["missingQuestions"],
                            "numberingAndPageOrderIssues": structure_audit["numberingAndPageOrderIssues"],
                            "statusCounts": status_counts,
                        },
                        ensure_ascii=False,
                    ),
                    run_summary["verifiedAt"],
                ),
            )

        return run_summary
