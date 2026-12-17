"""
Verified Historical PYQ Question Bank, Bilingual English-Only Extractor,
Document/OCR Ingestion & Research Selection Engine for Exampoint AI.

Features:
- SQLite-backed centralized historical question bank with automatic schema migration.
- Bilingual Hindi+English -> STRICT English-Only extraction & side-by-side preview/approval
  staging workflow (never translates Hindi into English; flags missing/corrupt English).
- Source traceability: examination, level, session, year, paper/set code, original Q#, PDF page,
  extraction confidence, verification status, and official vs AI-generated distinction.
- Evidence-based research analytics (never fabricates frequencies or years) and mode-specific
  candidate selection across HIGH MOCK, MOST REPEATED QUESTIONS, COMPETENCY-BASED,
  NUMERICAL AND MULTI-STEP, and RANK BOOSTER CHALLENGE.
"""

from __future__ import annotations

import base64
from difflib import SequenceMatcher
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import tempfile
import time
from typing import Any, Callable
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
import zlib

try:
    from pypdf import PdfReader  # type: ignore
except ImportError:  # pragma: no cover
    PdfReader = None

try:
    from docx_exporter import normalize_math_text  # type: ignore
except ImportError:  # pragma: no cover
    def normalize_math_text(text: str) -> str:  # type: ignore
        return str(text or "")


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "exampoint_pyq.db"

# ZIP archive upload limits (safe expansion guards)
MAX_ARCHIVE_UPLOAD_BYTES = 250 * 1024 * 1024
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 1024 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 1000
MAX_ARCHIVE_NESTING_DEPTH = 2

_ARCHIVE_MIME_BY_EXT = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".text": "text/plain",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def archive_file_kind(filename: str = "") -> str:
    """Classify a file inside an uploaded archive by extension."""
    ext = Path(str(filename or "")).suffix.lower()
    if ext == ".pdf":
        return "pdf"
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        return "image"
    if ext in (".txt", ".md", ".csv", ".text"):
        return "text"
    if ext == ".docx":
        return "docx"
    if ext == ".zip":
        return "zip"
    return "unsupported"


def archive_mime_type(filename: str = "", fallback: str = "") -> str:
    ext = Path(str(filename or "")).suffix.lower()
    return _ARCHIVE_MIME_BY_EXT.get(ext) or fallback or "application/octet-stream"


def resolve_document_kind(filename: str = "", mime_type: str = "") -> str:
    """Resolve a document's extraction kind from filename extension and/or MIME type."""
    kind = archive_file_kind(filename)
    if kind != "unsupported":
        return kind
    mt = str(mime_type or "").strip().lower()
    if not mt:
        return "unsupported"
    if "pdf" in mt:
        return "pdf"
    if mt.startswith("image/"):
        return "image"
    if mt.startswith("text/"):
        return "text"
    if "wordprocessingml" in mt or "msword" in mt:
        return "docx"
    if "zip" in mt:
        return "zip"
    return "unsupported"


def decode_text_bytes(raw_bytes: bytes) -> str:
    """Decode plain-text document bytes robustly (UTF-8/UTF-16 with safe fallback)."""
    if not raw_bytes:
        return ""
    if raw_bytes[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return raw_bytes.decode("utf-16", errors="replace")
        except Exception:
            pass
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1", errors="replace")


def extract_docx_text_bytes(raw_bytes: bytes) -> str:
    """Extract paragraph text from a .docx archive using only the Python standard library."""
    if not raw_bytes:
        return ""
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            names = zf.namelist()
            xml_names = [n for n in names if n == "word/document.xml" or (n.startswith("word/") and n.endswith(".xml") and "document" in n)]
            if not xml_names:
                return ""
            xml_bytes = zf.read(xml_names[0])
            root = ET.fromstring(xml_bytes)
            text_parts: list[str] = []
            for p in root.iter():
                if p.tag.endswith("}p") or p.tag == "p":
                    chunks = []
                    for node in p.iter():
                        if node.tag.endswith("}t") or node.tag == "t":
                            if node.text:
                                chunks.append(node.text)
                        elif node.tag.endswith("}tab") or node.tag == "tab":
                            chunks.append("\t")
                        elif node.tag.endswith("}br") or node.tag == "br":
                            chunks.append("\n")
                    para_txt = "".join(chunks).strip()
                    if para_txt:
                        text_parts.append(para_txt)
            return "\n".join(text_parts).strip()
    except Exception:
        return ""


def split_text_document_pages(text: str, max_chars: int = 14000) -> list[str]:
    """Split a long text/document into page-sized chunks so extraction covers all of it."""
    cleaned = str(text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not cleaned:
        return [""]
    if len(cleaned) <= max_chars:
        return [cleaned]
    pages: list[str] = []
    current_lines: list[str] = []
    current_len = 0
    for line in cleaned.split("\n"):
        if len(line) > max_chars:
            if current_lines:
                pages.append("\n".join(current_lines).strip())
                current_lines = []
                current_len = 0
            for i in range(0, len(line), max_chars):
                pages.append(line[i : i + max_chars])
            continue
        addition = len(line) + (1 if current_lines else 0)
        if current_lines and current_len + addition > max_chars:
            pages.append("\n".join(current_lines).strip())
            current_lines = [line]
            current_len = len(line)
        else:
            current_lines.append(line)
            current_len += addition
    if current_lines:
        pages.append("\n".join(current_lines).strip())
    return [p for p in pages if p.strip()] or [cleaned[:max_chars]]


def derive_text_for_non_pdf(filename: str, raw_bytes: bytes | None) -> str:
    if not raw_bytes:
        return ""
    kind = archive_file_kind(filename)
    if kind == "text":
        return decode_text_bytes(raw_bytes)
    if kind == "docx":
        return extract_docx_text_bytes(raw_bytes)
    return ""


def infer_year_and_set_code_from_path(path: str = "") -> tuple[int | None, str]:
    """Best-effort metadata inference from a file/folder path; never invents values when absent."""
    text = str(path or "")
    ym = re.search(r"(?:^|[^0-9])((?:199[5-9]|20[0-2]\d))(?:[^0-9]|$)", text)
    cm = re.search(r"\b(\d{2})[-_/ ](\d)[-_ /](\d)\b", text)
    return (int(ym.group(1)) if ym else None, f"{cm.group(1)}/{cm.group(2)}/{cm.group(3)}" if cm else "")


def expand_zip_archive(
    raw_bytes: bytes,
    *,
    archive_name: str = "archive.zip",
    max_depth: int = MAX_ARCHIVE_NESTING_DEPTH,
) -> dict[str, Any]:
    """
    Safely inspect and unpack a ZIP archive completely in memory.
    Returns supported documents (PDF/image/text/DOCX) plus skipped entries with reasons.
    Guards against path traversal, encrypted entries, ZIP bombs, and excessive member counts.
    """
    if not raw_bytes:
        raise ValueError("Uploaded ZIP archive is empty.")
    if len(raw_bytes) > MAX_ARCHIVE_UPLOAD_BYTES:
        raise ValueError("Uploaded ZIP archive exceeds the 250 MB upload limit.")
    documents: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    stats = {
        "totalEntries": 0,
        "supportedEntries": 0,
        "nestedArchives": 0,
        "totalUncompressedBytes": 0,
    }

    def _walk(zip_bytes: bytes, prefix: str, depth: int) -> None:
        try:
            zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
        except zipfile.BadZipFile as exc:
            if depth == 0:
                raise ValueError("Uploaded file is not a valid ZIP archive.") from exc
            skipped.append({"path": prefix.rstrip("/") or "nested.zip", "reason": "Nested archive is not a valid ZIP file."})
            return
        with zf:
            for info in zf.infolist():
                stats["totalEntries"] += 1
                if stats["totalEntries"] > MAX_ARCHIVE_MEMBERS * 2:
                    skipped.append({"path": prefix.rstrip("/") or archive_name, "reason": f"Archive entry limit reached ({MAX_ARCHIVE_MEMBERS * 2} entries scanned)."})
                    return
                orig_name = str(info.filename or "")
                if info.is_dir() or orig_name.endswith("/"):
                    continue
                norm = orig_name.replace("\\", "/")
                # Strip leading ./ safely; reject traversal/absolute paths
                while norm.startswith("./"):
                    norm = norm[2:]
                parts = [p for p in norm.split("/") if p not in ("", ".")]
                if not parts or norm.startswith("/") or any(p == ".." for p in parts):
                    skipped.append({"path": orig_name, "reason": "Unsafe path (traversal/absolute path rejected)."})
                    continue
                if any(p == "__MACOSX" or p.startswith(".") for p in parts):
                    skipped.append({"path": orig_name, "reason": "Hidden/system archive metadata skipped."})
                    continue
                base = parts[-1]
                if base.lower() in ("thumbs.db", "desktop.ini"):
                    skipped.append({"path": orig_name, "reason": "System metadata file skipped."})
                    continue
                if info.flag_bits & 0x1:
                    skipped.append({"path": orig_name, "reason": "Encrypted file inside ZIP cannot be read."})
                    continue
                clean_name = "/".join(parts)
                display_path = f"{prefix}{clean_name}"
                kind = archive_file_kind(base)
                if kind == "zip":
                    if depth >= max_depth:
                        skipped.append({"path": display_path, "reason": "Nested ZIP depth limit reached."})
                        continue
                    if info.file_size > MAX_ARCHIVE_UPLOAD_BYTES:
                        raise ValueError("Nested ZIP inside archive exceeds the 250 MB limit.")
                    try:
                        nested_chunks: list[bytes] = []
                        nested_read = 0
                        with zf.open(info) as nfh:
                            while True:
                                chunk = nfh.read(1024 * 1024)
                                if not chunk:
                                    break
                                nested_read += len(chunk)
                                if nested_read > MAX_ARCHIVE_UPLOAD_BYTES:
                                    raise ValueError("Nested ZIP inside archive exceeds the 250 MB limit.")
                                if stats["totalUncompressedBytes"] + nested_read > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                                    raise ValueError("ZIP archive expands beyond the safe 1 GB analysis limit.")
                                nested_chunks.append(chunk)
                        nested_bytes = b"".join(nested_chunks)
                        stats["totalUncompressedBytes"] += len(nested_bytes)
                    except ValueError:
                        raise
                    except Exception as exc:
                        skipped.append({"path": display_path, "reason": f"Could not read nested ZIP: {exc}"})
                        continue
                    stats["nestedArchives"] += 1
                    _walk(nested_bytes, f"{display_path}/", depth + 1)
                    continue
                if kind == "unsupported":
                    skipped.append({"path": display_path, "reason": "Unsupported file type (supported: PDF, images PNG/JPG/WEBP, TXT/MD/CSV, DOCX)."})
                    continue
                if len(documents) >= MAX_ARCHIVE_MEMBERS:
                    skipped.append({"path": display_path, "reason": f"Archive member limit reached ({MAX_ARCHIVE_MEMBERS} files)."})
                    continue
                if info.file_size > MAX_ARCHIVE_UPLOAD_BYTES:
                    skipped.append({"path": display_path, "reason": "Individual file exceeds 250 MB."})
                    continue
                estimated_total = stats["totalUncompressedBytes"] + int(info.file_size or 0)
                if estimated_total > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                    raise ValueError("ZIP archive expands beyond the safe 1 GB analysis limit.")
                try:
                    chunks: list[bytes] = []
                    read_total = 0
                    oversized_member = False
                    with zf.open(info) as fh:
                        while True:
                            chunk = fh.read(1024 * 1024)
                            if not chunk:
                                break
                            read_total += len(chunk)
                            if read_total > MAX_ARCHIVE_UPLOAD_BYTES:
                                oversized_member = True
                                break
                            if stats["totalUncompressedBytes"] + read_total > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                                raise ValueError("ZIP archive expands beyond the safe 1 GB analysis limit.")
                            chunks.append(chunk)
                    if oversized_member:
                        skipped.append({"path": display_path, "reason": "Individual file exceeds 250 MB."})
                        continue
                    data = b"".join(chunks)
                except ValueError:
                    raise
                except Exception as exc:
                    skipped.append({"path": display_path, "reason": f"Could not extract file: {exc}"})
                    continue
                if not data:
                    skipped.append({"path": display_path, "reason": "Empty file skipped."})
                    continue
                if kind == "pdf" and b"%PDF" not in data[:2048]:
                    # Still allow extraction attempts for slightly malformed PDFs, but skip obvious non-PDF binaries
                    if not base.lower().endswith(".pdf"):
                        skipped.append({"path": display_path, "reason": "Not a valid PDF file."})
                        continue
                stats["totalUncompressedBytes"] += len(data)
                documents.append(
                    {
                        "filename": display_path,
                        "entryPath": orig_name,
                        "kind": kind,
                        "mimeType": archive_mime_type(base),
                        "sizeBytes": len(data),
                        "data": data,
                    }
                )
                stats["supportedEntries"] += 1

    _walk(raw_bytes, "", 0)
    return {
        "documents": documents,
        "skipped": skipped,
        "stats": stats,
        "archiveName": archive_name,
        "sizeBytes": len(raw_bytes),
    }

REPETITION_CLASSES = (
    "Exact repetition",
    "Conceptual repetition",
    "Pattern repetition",
    "Exact historical PYQ",
    "Modified historical PYQ",
    "Recurring question archetype",
    "Recurring concept",
    "Newly AI-generated question",
)

# Backwards-compatible alias map for any legacy records
_LEGACY_CLASS_MAP = {
    "Exact Repeated": "Exact repetition",
    "Exact repeated": "Exact repetition",
    "Exact": "Exact repetition",
    "Conceptually repeated": "Conceptual repetition",
    "Modified Wording": "Conceptual repetition",
    "Repeated Archetype": "Pattern repetition",
    "Question pattern repetition": "Pattern repetition",
    "Repeated Concept": "Conceptual repetition",
    "Formula Application": "Pattern repetition",
    "New AI Practice": "Newly AI-generated question",
}

ALLOWED_MAIN_PAPER_CATEGORIES = ("main_board",)
NON_MAIN_PAPER_CATEGORIES = (
    "sample_paper",
    "compartment",
    "supplementary",
    "unofficial_coaching",
)

AUTH_OFFICIALLY_VERIFIED = "Officially verified"
AUTH_SOURCE_VERIFIED_UNCONFIRMED = "Source verified, official status unconfirmed"
AUTH_UNVERIFIED = "Unverified"
AUTH_REJECTED = "Rejected"
VALID_DOC_AUTH_STATUSES = (
    AUTH_OFFICIALLY_VERIFIED,
    AUTH_SOURCE_VERIFIED_UNCONFIRMED,
    AUTH_UNVERIFIED,
    AUTH_REJECTED,
)

OFFICIAL_AUTHORITY_DOMAINS = (
    "cbse.gov.in",
    "cbseacademic.nic.in",
    "cbseit.in",
    "results.cbse.nic.in",
    "ncert.nic.in",
    "jkbose.nic.in",
    "jeemain.nta.nic.in",
    "neet.nta.nic.in",
    "exams.nta.ac.in",
    "jeeadv.ac.in",
)


def parse_paper_code_and_set(
    paper_set_code: str = "",
    paper_code: str = "",
    set_number: str = "",
) -> tuple[str, str, str]:
    """
    Parse combined code like '65/1/2' or 'Code 55/1 Set 3' into
    (combined_paper_set_code, paper_code, set_number) without inventing missing values.
    """
    comb = str(paper_set_code or "").strip()
    p_code = str(paper_code or "").strip()
    s_num = str(set_number or "").strip()

    if comb and (not p_code or not s_num):
        # Pattern 1: CBSE 3-part code '65/1/2' or '55/2/3' -> paperCode='65/1', setNumber='2'
        m3 = re.search(r"\b(\d{1,3}/\d{1,2})/(\d{1,2})\b", comb)
        if m3:
            if not p_code:
                p_code = m3.group(1)
            if not s_num:
                s_num = m3.group(2)
        else:
            # Pattern 2: 'Code 65/1' or '65/1' + optional 'Set 2' / 'Set-A'
            m_set = re.search(r"\bset[\s:\-_]*([A-Za-z0-9]+)\b", comb, re.IGNORECASE)
            if m_set and not s_num:
                s_num = m_set.group(1).strip()
            m_code = re.search(r"\b(\d{1,3}(?:/\d{1,2})+|[A-Z]{1,4}[-/]\d{2,4})\b", comb)
            if m_code and not p_code:
                p_code = m_code.group(1).strip()
            elif not p_code and not m_set and comb:
                p_code = comb
    if not comb:
        if p_code and s_num:
            comb = f"{p_code}/{s_num}" if "/" in p_code and s_num.isdigit() else f"{p_code} (Set {s_num})"
        else:
            comb = p_code or (f"Set {s_num}" if s_num else "")
    return comb, p_code, s_num


def validate_official_evidence(
    official_url: str = "",
    official_ref: str = "",
    marking_scheme_url: str = "",
) -> dict[str, Any]:
    """
    Independently verify whether supplied official evidence URLs belong to a genuine
    official examination authority domain (never fabricates official verification).
    """
    url = str(official_url or "").strip()
    ms_url = str(marking_scheme_url or "").strip()
    ref = str(official_ref or "").strip()

    def _is_official_host(u: str) -> str:
        if not u:
            return ""
        try:
            parsed = urllib.parse.urlparse(u)
            host = (parsed.hostname or "").strip().lower()
            if parsed.scheme in ("http", "https") and host:
                for dom in OFFICIAL_AUTHORITY_DOMAINS:
                    if host == dom or host.endswith("." + dom):
                        return dom
        except Exception:
            return ""
        return ""

    matched_dom = _is_official_host(url) or _is_official_host(ms_url)
    has_proof = bool(matched_dom)
    note = ""
    if has_proof:
        note = f"Corroborated by official authority domain ({matched_dom})."
    elif url or ms_url or ref:
        note = "Provided citation/URL is NOT on a verified official board authority domain; official authenticity remains unconfirmed."
    return {
        "hasOfficialProof": has_proof,
        "authorityDomain": matched_dom,
        "officialSourceUrl": url,
        "markingSchemeUrl": ms_url,
        "officialRef": ref,
        "note": note,
    }


def classify_document_authenticity(
    *,
    paper_category: str = "main_board",
    archive_pdf_path: str = "",
    file_sha256: str = "",
    db_root_dir: Path | None = None,
    exam_year: int | None = None,
    subject: str = "",
    paper_code: str = "",
    set_number: str = "",
    official_evidence: dict[str, Any] | None = None,
    explicit_status: str = "",
    window_years: int = 15,
    end_year: int = 2026,
) -> tuple[str, str]:
    """
    Classify document into strictly one of:
      1. 'Officially verified' (requires intact archive + main_board + within window + validated official domain proof)
      2. 'Source verified, official status unconfirmed' (intact original PDF archive + main_board + within window, no official proof)
      3. 'Unverified' (missing archived PDF binary, missing/undated year, or incomplete provenance)
      4. 'Rejected' (sample/compartment/supplementary/coaching paper, SHA integrity mismatch, or explicitly rejected)
    Never claims 'Officially verified' without supporting official authority evidence.
    """
    cat = str(paper_category or "main_board").strip().lower() or "main_board"
    if cat != "main_board":
        return AUTH_REJECTED, f"Excluded non-main-board category ({cat}); main board examination papers only."
    if explicit_status == AUTH_REJECTED:
        return AUTH_REJECTED, "Document explicitly rejected during authenticity review."

    archive_exists = False
    sha_valid = False
    if archive_pdf_path and db_root_dir is not None:
        arch_full = Path(archive_pdf_path) if Path(archive_pdf_path).is_absolute() else (db_root_dir / archive_pdf_path)
        if arch_full.is_file():
            archive_exists = True
            if file_sha256:
                try:
                    live_sha = hashlib.sha256(arch_full.read_bytes()).hexdigest()
                    sha_valid = (live_sha == file_sha256)
                except OSError:
                    sha_valid = False
                if not sha_valid:
                    return AUTH_REJECTED, "Original archived PDF failed SHA-256 integrity verification."
            else:
                sha_valid = True

    win_yrs = max(3, min(int(window_years or 15), 25))
    win_end = int(end_year or 2026)
    win_start = win_end - win_yrs + 1
    in_window = bool(exam_year and win_start <= int(exam_year) <= win_end)

    ev = official_evidence if isinstance(official_evidence, dict) else {}
    has_official_proof = bool(ev.get("hasOfficialProof") and ev.get("authorityDomain"))

    if archive_exists and sha_valid and in_window and str(subject or "").strip():
        if has_official_proof:
            return AUTH_OFFICIALLY_VERIFIED, (
                f"Intact PDF archive verified (SHA-256 match) and corroborated via official domain ({ev.get('authorityDomain')})."
            )
        base_note = "Original PDF archive intact (SHA-256 verified) within 15-year main-board window; official board authenticity unconfirmed."
        if explicit_status == AUTH_OFFICIALLY_VERIFIED:
            base_note = "Official verification denied without official board evidence. " + base_note
        elif not (paper_code or set_number):
            base_note += " (Paper code / set number not yet recorded.)"
        return AUTH_SOURCE_VERIFIED_UNCONFIRMED, base_note

    if not archive_exists:
        if explicit_status == AUTH_OFFICIALLY_VERIFIED:
            return AUTH_UNVERIFIED, "Cannot assign 'Officially verified' without archived original PDF and official evidence."
        return AUTH_UNVERIFIED, "Original uploaded PDF binary is not archived on disk (text/legacy record)."
    if not exam_year:
        return AUTH_UNVERIFIED, "Examination year is missing; cannot verify 15-year main-board window eligibility."
    if not in_window:
        return AUTH_UNVERIFIED, f"Examination year {exam_year} is outside the configured {win_yrs}-year range ({win_start}–{win_end})."
    return AUTH_UNVERIFIED, "Incomplete provenance metadata."


def detect_paper_category(filename: str = "", header_text: str = "", explicit_category: str = "") -> str:
    """
    Classify uploaded document strictly so sample papers, compartment papers,
    supplementary papers, and coaching material are EXCLUDED from main PYQ frequency counts.
    """
    exp = str(explicit_category or "").strip().lower()
    if exp in ("main_board", "sample_paper", "compartment", "supplementary", "unofficial_coaching"):
        return exp
    blob = f" {filename} {header_text[:1200]} ".lower()
    if re.search(r"(?:^|[\s_\-.])(?:sample[\s_\-]*question[\s_\-]*paper|sample[\s_\-]*paper|sqp|model[\s_\-]*paper|pre[\s_\-]*board|mock[\s_\-]*test)(?:$|[\s_\-.])", blob):
        return "sample_paper"
    if re.search(r"(?:^|[\s_\-.])(?:compartment|comptt)(?:$|[\s_\-.])", blob):
        return "compartment"
    if re.search(r"(?:^|[\s_\-.])(?:supplementary|suppl)(?:$|[\s_\-.])", blob):
        return "supplementary"
    if re.search(r"(?:^|[\s_\-.])(?:allen|aakash|akash|pw|physics[\s_\-]*wallah|resonance|fiitjee|byju|vedantu|coaching|tuition|practice[\s_\-]*sheet)(?:$|[\s_\-.])", blob):
        return "unofficial_coaching"
    return "main_board"


def derive_question_pattern_tag(question_text: str, question_type: str = "", has_diagram: bool = False) -> str:
    """Classify a question into Category C (Question Pattern Repetition) deterministically."""
    t = f"{question_type} {question_text}".lower()
    if "assertion" in t or ("assertion (a)" in t and "reason (r)" in t):
        return "Assertion-Reason"
    if "case study" in t or "case-based" in t or re.search(r"\(i\)[\s\S]*\(ii\)", t):
        return "Case-Based"
    if has_diagram or re.search(r"\b(?:figure|circuit diagram|ray diagram|graph shown|wheatstone|lcr)\b", t):
        return "Diagram / Circuit / Graph"
    if re.search(r"\b(?:derive|obtain an expression|deduce the formula|state and prove|gauss.?s law|biot.?savart|lens maker)\b", t):
        return "Derivation / Theorem"
    if re.search(r"\b(?:calculate|find the value|evaluate|determine the magnitude|how much|compute|numeric)\b", t) and re.search(r"\d", t):
        return "Numerical Application"
    return "Conceptual Reasoning"

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
DEVANAGARI_WORD_RE = re.compile(r"[\u0900-\u097F]+")
LATIN_LETTER_RE = re.compile(r"[A-Za-z]")


def contains_hindi_text(text: str) -> bool:
    """Return True if text contains Devanagari Unicode script."""
    return bool(DEVANAGARI_RE.search(str(text or "")))


_MATH_OP_TOKENS = (
    ("+", "_P_"), ("-", "_M_"), ("=", "_E_"), ("<", "_L_"), (">", "_G_"),
    ("/", "_D_"), ("^", "_U_"), ("×", "_X_"), ("÷", "_V_"), ("∫", "_INT_"),
    ("√", "_SQRT_"), ("±", "_PM_"), ("≤", "_LE_"), ("≥", "_GE_"), ("≠", "_NE_"),
    ("π", "_PI_"), ("θ", "_TH_"), ("α", "_AL_"), ("β", "_BE_"), ("γ", "_GA_"),
    ("Δ", "_DL_"), ("δ", "_DL_"), ("ω", "_OM_"), ("Ω", "_OHM_"), ("μ", "_MU_"),
    ("λ", "_LA_"), ("²", "_S2_"), ("³", "_S3_"), ("∞", "_INF_"),
)


def _encode_math_operators(text: str) -> str:
    s = normalize_math_text(str(text or ""))
    for sym, tok in _MATH_OP_TOKENS:
        if sym in s:
            s = s.replace(sym, tok)
    return s


def _normalize_text(text: str) -> str:
    s = normalize_math_text(str(text or "")).lower().strip()
    # Strip English possessives BEFORE stripping apostrophes so "Gauss's" -> "gauss", not "gausss"
    s = re.sub(r"([a-z0-9])['’]s\b", r"\1", s)
    s = re.sub(r"([a-z0-9]s)['’](?!\w)", r"\1", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[\"'`“”’]", "", s)
    return s


def compute_structural_signature(text: str) -> str:
    """Mask concrete numbers and single-letter identifiers to reveal mathematical/physical structure."""
    s = _encode_math_operators(_normalize_text(text)).lower()
    s = re.sub(r"-?\d+(?:\.\d+)?", " # ", s)
    s = re.sub(r"\b[a-z]\b", " VAR ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def compute_fingerprint(text: str) -> str:
    norm = re.sub(r"[^a-z0-9_]+", "", _encode_math_operators(_normalize_text(text)).lower())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:24]


_STOP_WORDS = {
    "the", "is", "are", "was", "were", "a", "an", "of", "in", "to", "for",
    "and", "or", "find", "show", "that", "if", "then", "let", "be", "given",
    "two", "one", "all", "such", "from", "with", "on", "at", "by", "as",
    "value", "evaluate", "prove", "determine", "calculate", "following",
    "obtain", "expression", "what", "which", "write", "state", "define",
    "using", "use", "apply", "check", "whether", "when", "where", "its",
}

_PRESERVE_S_WORDS = {
    "gauss", "lens", "flux", "mass", "less", "bias", "series", "axis",
    "roots", "radius", "focus", "basis", "status", "minus", "plus", "thus",
    "across", "class", "loss", "pass", "glass", "process", "excess", "stress",
}

_STEM_ALIASES = {
    "capacitor": "capacit",
    "capacitors": "capacit",
    "capacitance": "capacit",
    "resistor": "resist",
    "resistors": "resist",
    "resistance": "resist",
    "resistivity": "resistiv",
    "inductor": "induct",
    "inductors": "induct",
    "inductance": "induct",
    "charge": "charg",
    "charged": "charg",
    "charges": "charg",
    "charging": "charg",
    "enclose": "enclos",
    "enclosed": "enclos",
    "enclosing": "enclos",
    "reflexive": "reflex",
    "reflexivity": "reflex",
    "symmetric": "symmetr",
    "symmetry": "symmetr",
    "transitive": "transit",
    "transitivity": "transit",
    "differentiate": "differentiat",
    "differentiable": "differentiat",
    "differentiation": "differentiat",
    "derivative": "derivat",
    "derivatives": "derivat",
    "integrate": "integr",
    "integrals": "integr",
    "integration": "integr",
    "continuous": "continu",
    "continuity": "continu",
    "equival": "equival",
    "equivalent": "equival",
    "equivalence": "equival",
    "magnetic": "magnet",
    "magnetism": "magnet",
    "electrostatic": "electrostat",
    "electrostatics": "electrostat",
    "electric": "electr",
    "electrical": "electr",
    "spherical": "spher",
    "sphere": "spher",
    "cylindrical": "cylind",
    "cylinder": "cylind",
    "cubical": "cube",
    "theorem": "law",
}

_NAMED_CONCEPT_ANCHORS = (
    "gauss", "kirchhoff", "biot", "savart", "ampere", "faraday", "lenz", "ohm",
    "wheatstone", "potentiometer", "meter bridge", "lens maker", "snell", "huygens",
    "bohr", "broglie", "photoelectric", "einstein", "rolle", "lagrange", "cramer",
    "bayes", "bernoulli", "scalar projection", "vector projection", "drift velocity",
    "lcr", "transformer", "cyclotron", "galvanometer", "zener", "rectifier",
)

# Mutually exclusive physical / mathematical variant pairs that MUST NEVER merge as Exact repetition
_CONFLICT_OPPOSITE_PAIRS: tuple[tuple[set[str], set[str], str], ...] = (
    ({"series"}, {"parallel"}, "circuit configuration (series vs parallel)"),
    ({"forward"}, {"reverse"}, "bias polarity (forward vs reverse)"),
    ({"concave"}, {"convex"}, "mirror/lens geometry (concave vs convex)"),
    ({"increasing"}, {"decreasing"}, "monotonicity (increasing vs decreasing)"),
    ({"maximize", "maximise", "maximum", "maxima"}, {"minimize", "minimise", "minimum", "minima"}, "optimization extremum (max vs min)"),
    ({"reflexive"}, {"irreflexive"}, "relation property (reflexive vs irreflexive)"),
    ({"positive"}, {"negative"}, "sign/polarity (positive vs negative)"),
    ({"attractive"}, {"repulsive"}, "force direction (attractive vs repulsive)"),
    ({"converging", "convergent"}, {"diverging", "divergent"}, "convergence vs divergence"),
    ({"spherical", "sphere", "shell"}, {"wire", "rod", "line"}, "Gaussian geometry (sphere vs line/wire)"),
    ({"spherical", "sphere", "shell"}, {"sheet", "plane", "plate"}, "Gaussian geometry (sphere vs plane/sheet)"),
    ({"wire", "rod", "line"}, {"sheet", "plane", "plate"}, "Gaussian geometry (wire vs plane/sheet)"),
    ({"cubical", "cube"}, {"wire", "rod", "line", "sphere", "spherical"}, "Gaussian geometry (cube vs wire/sphere)"),
    ({"cube", "cubical"}, {"cylinder", "cylindrical"}, "Gaussian geometry (cube vs cylinder)"),
    ({"ac", "alternating"}, {"dc", "direct"}, "current type (AC vs DC)"),
)


def _stem_token(tok: str) -> str:
    w = tok.lower().strip()
    if w in _STEM_ALIASES:
        return _STEM_ALIASES[w]
    if len(w) > 5 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith("s") and w not in _PRESERVE_S_WORDS and not w.endswith("ss"):
        w = w[:-1]
    return _STEM_ALIASES.get(w, w)


def _extract_formula_tokens(text: str) -> set[str]:
    enc = _encode_math_operators(_normalize_text(text)).lower()
    # Compact spaces around encoded operators so "a <= b^2" stays ONE formula token "a_l__e_b_s2"
    enc_compact = re.sub(r"\s*(_(?:p|m|e|l|g|d|u|x|v|int|sqrt|pm|le|ge|ne|s2|s3)_)\s*", r"\1", enc)
    enc_compact = re.sub(r"_+(?=_)", "_", enc_compact)
    raw_chunks = re.findall(
        r"[a-z0-9_]+(?:_[a-z0-9]+_+[a-z0-9_]*)+|\b[a-z0-9]+_s[23]_\b|\b(?:sin|cos|tan|sec|cosec|cot|log|ln|exp|lim|det|adj)\b",
        enc_compact,
    )
    return {c.strip("_") for c in raw_chunks if len(c.strip("_")) >= 2}


def _extract_numeric_tokens(text: str) -> tuple[str, ...]:
    norm = _normalize_text(text)
    # Restore ASCII digits for Unicode superscripts/subscripts before extracting numeric tokens
    for usup, rep in (("²", "^2"), ("³", "^3"), ("¹", "^1"), ("⁰", "^0"), ("⁻", "-")):
        norm = norm.replace(usup, rep)
    nums = []
    for m in re.findall(r"(?<![a-z_])(-?\d+(?:\.\d+)?)(?![a-z])", norm):
        try:
            f = float(m)
            nums.append(str(int(f)) if f.is_integer() else f"{f:.4g}")
        except ValueError:
            nums.append(m)
    return tuple(nums)


def _extract_semantic_profile(text: str, chapter: str = "", topic: str = "", question_type: str = "") -> dict[str, Any]:
    norm = _normalize_text(text)
    raw_words = re.findall(r"[a-z0-9]+", norm)
    stemmed = {_stem_token(w) for w in raw_words if (len(w) > 1 or w in ("not",)) and w not in _STOP_WORDS}
    # Preserve negations explicitly as high-weight concept tokens
    for neg in ("not", "non", "neither", "nor", "never", "no"):
        if re.search(rf"\b{neg}\b", norm):
            stemmed.add(f"NEG_{neg}")
    raw_set = set(raw_words)
    # Add short domain acronyms if present
    for acro in ("r", "n", "z", "q"):
        if re.search(rf"\bon\s+{acro}\b", norm):
            stemmed.add(f"set_{acro}")
    formula_toks = _extract_formula_tokens(text)
    nums = _extract_numeric_tokens(text)
    pat_tag = derive_question_pattern_tag(text, question_type)
    return {
        "norm": norm,
        "rawWords": raw_set,
        "stemmed": stemmed,
        "formulaTokens": formula_toks,
        "numbers": nums,
        "chapter": str(chapter or "").strip().lower(),
        "topic": str(topic or "").strip().lower(),
        "patternTag": pat_tag,
    }


def _signed_hash_index(feature: str, dim: int = 96) -> tuple[int, float]:
    h = zlib.crc32(feature.encode("utf-8"))
    idx = h % dim
    sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
    return idx, sign


def compute_semantic_embedding(
    text: str,
    chapter: str = "",
    topic: str = "",
    dim: int = 96,
) -> list[float]:
    """
    Deterministic content-aware dense L2-normalized semantic vector combining:
      - stemmed domain unigrams & negation tokens
      - word bigrams
      - character 4-grams across content words (handles morphology & paraphrases)
      - normalized mathematical formula / operator signatures
      - light topic anchor (kept low-weight so same-topic unrelated problems remain separable)
    """
    prof = _extract_semantic_profile(text, chapter=chapter, topic=topic)
    vec = [0.0] * dim
    norm = prof["norm"]
    words = [w for w in re.findall(r"[a-z0-9]+", norm) if len(w) > 1 and w not in _STOP_WORDS]
    stems = [_stem_token(w) for w in words]

    def _add(feat: str, weight: float) -> None:
        idx, sgn = _signed_hash_index(feat, dim)
        vec[idx] += sgn * weight

    for st in stems:
        _add(f"u:{st}", 1.6)
        if len(st) >= 4:
            for i in range(len(st) - 3):
                _add(f"c4:{st[i:i+4]}", 0.55)
    for neg in (t for t in prof["stemmed"] if t.startswith("NEG_")):
        _add(neg, 1.8)
    for i in range(len(stems) - 1):
        _add(f"bg:{stems[i]}_{stems[i+1]}", 2.1)
    for ft in prof["formulaTokens"]:
        _add(f"fm:{ft}", 2.0)
    if topic:
        for tw in re.findall(r"[a-z0-9]+", topic.lower()):
            if len(tw) > 2 and tw not in _STOP_WORDS:
                _add(f"tp:{_stem_token(tw)}", 0.45)

    mag = math.sqrt(sum(v * v for v in vec))
    if mag <= 1e-9:
        return [0.0] * dim
    return [round(v / mag, 5) for v in vec]


def cosine_similarity(vec_a: list[float] | None, vec_b: list[float] | None) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(float(a) * float(b) for a, b in zip(vec_a, vec_b))
    return max(0.0, min(1.0, dot))


def _token_set(text: str) -> set[str]:
    return {_stem_token(t) for t in re.findall(r"[a-z0-9]+", _normalize_text(text)) if len(t) > 1 and t not in _STOP_WORDS}


def jaccard_similarity(a: str, b: str) -> float:
    ta = _token_set(a)
    tb = _token_set(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(1, len(ta | tb))


def structural_similarity(a: str, b: str) -> float:
    sa = compute_structural_signature(a)
    sb = compute_structural_signature(b)
    if not sa or not sb:
        return 0.0
    return SequenceMatcher(None, sa[:500], sb[:500]).ratio()


def _detect_pair_conflicts(prof_a: dict[str, Any], prof_b: dict[str, Any]) -> list[str]:
    """Detect concrete entity, numeric, or formula mismatches preventing false Exact merges."""
    conflicts: list[str] = []
    wa = prof_a["rawWords"]
    wb = prof_b["rawWords"]
    for left_set, right_set, label in _CONFLICT_OPPOSITE_PAIRS:
        a_l, a_r = bool(wa & left_set), bool(wa & right_set)
        b_l, b_r = bool(wb & left_set), bool(wb & right_set)
        if (a_l and b_r and not (a_r and b_l)) or (a_r and b_l and not (a_l and b_r)):
            conflicts.append(label)
    if prof_a["numbers"] != prof_b["numbers"] and (prof_a["numbers"] or prof_b["numbers"]):
        conflicts.append(f"numeric values ({list(prof_a['numbers'][:4])} vs {list(prof_b['numbers'][:4])})")
    # Check formula divergence when both contain explicit equations/inequalities
    fa, fb = prof_a["formulaTokens"], prof_b["formulaTokens"]
    if fa and fb and fa != fb:
        overlap = len(fa & fb) / max(1, len(fa | fb))
        if overlap < 0.75:
            conflicts.append("different algebraic/formula expressions")
    # Negation mismatch (e.g., "not transitive" vs "is transitive")
    na = {t for t in prof_a["stemmed"] if t.startswith("NEG_")}
    nb = {t for t in prof_b["stemmed"] if t.startswith("NEG_")}
    if na != nb:
        conflicts.append("negation/polarity difference")
    return conflicts


def _score_pair_similarity(
    text_a: str,
    text_b: str,
    chapter_a: str = "",
    chapter_b: str = "",
    topic_a: str = "",
    topic_b: str = "",
    emb_a: list[float] | None = None,
    emb_b: list[float] | None = None,
) -> dict[str, Any]:
    """Compute transparent text, structural, formula, and semantic similarity metrics for a question pair."""
    pa = _extract_semantic_profile(text_a, chapter=chapter_a, topic=topic_a)
    pb = _extract_semantic_profile(text_b, chapter=chapter_b, topic=topic_b)
    va = emb_a if emb_a else compute_semantic_embedding(text_a, chapter=chapter_a, topic=topic_a)
    vb = emb_b if emb_b else compute_semantic_embedding(text_b, chapter=chapter_b, topic=topic_b)

    fp_a = compute_fingerprint(text_a)
    fp_b = compute_fingerprint(text_b)
    seq_sim = SequenceMatcher(None, pa["norm"][:500], pb["norm"][:500]).ratio() if (pa["norm"] and pb["norm"]) else 0.0
    lex_sim = len(pa["stemmed"] & pb["stemmed"]) / max(1, len(pa["stemmed"] | pb["stemmed"])) if (pa["stemmed"] and pb["stemmed"]) else 0.0
    str_sim = structural_similarity(text_a, text_b)
    sem_cos = cosine_similarity(va, vb)
    shared = sorted(t for t in (pa["stemmed"] & pb["stemmed"]) if not t.startswith("NEG_") and len(t) > 2)
    shared_formulas = sorted(pa["formulaTokens"] & pb["formulaTokens"])
    conflicts = _detect_pair_conflicts(pa, pb)
    return {
        "exactFpMatch": fp_a == fp_b,
        "seqSim": round(seq_sim, 3),
        "lexSim": round(lex_sim, 3),
        "strSim": round(str_sim, 3),
        "semanticCosine": round(sem_cos, 3),
        "sharedConcepts": shared[:8],
        "sharedFormulas": shared_formulas[:4],
        "conflicts": conflicts,
        "sameChapter": bool(chapter_a and chapter_b and chapter_a.strip().lower() == chapter_b.strip().lower()),
        "sameTopic": bool(topic_a and topic_b and topic_a.strip().lower() == topic_b.strip().lower()),
        "samePattern": pa["patternTag"] == pb["patternTag"],
        "patternTag": pa["patternTag"],
    }


def classify_repetition(
    candidate_text: str,
    candidate_chapter: str,
    candidate_topic: str,
    existing_rows: list[dict[str, Any]],
    *,
    is_historical_extract: bool = False,
    candidate_embedding: list[float] | None = None,
) -> dict[str, Any]:
    """
    Compare a question against verified historical questions using text matching, dense semantic
    embeddings, structural formula signatures, and anti-merge conflict guards:
      1) Exact repetition: Identical normalized text/formula OR >= 0.90 sequence+semantic match with ZERO variant/numeric conflicts.
      2) Conceptual repetition: Same underlying core concept (semanticCosine >= 0.48 with >= 2 shared core concept/formula tokens, OR structural >= 0.72 inside same concept) WITHOUT merging unrelated questions from the same chapter/topic.
      3) Pattern repetition: Similar question format/structure when neither Exact nor Conceptual applies.
    Never combines categories into one count and never fabricates matches.
    """
    c_sig = compute_structural_signature(candidate_text)
    c_pat = derive_question_pattern_tag(candidate_text)
    c_emb = candidate_embedding or compute_semantic_embedding(candidate_text, chapter=candidate_chapter, topic=candidate_topic)
    c_fp = compute_fingerprint(candidate_text)

    best_exact: dict[str, Any] | None = None
    best_exact_metrics: dict[str, Any] | None = None
    best_exact_conf = 0.0

    best_concept: dict[str, Any] | None = None
    best_concept_metrics: dict[str, Any] | None = None
    best_concept_conf = 0.0

    for row in existing_rows:
        r_text = str(row.get("questionText") or row.get("question_text") or "")
        if not r_text:
            continue
        r_ch = str(row.get("chapter") or "")
        r_tp = str(row.get("topic") or "")
        r_emb = row.get("semanticEmbedding") if isinstance(row.get("semanticEmbedding"), list) else None

        m = _score_pair_similarity(
            candidate_text,
            r_text,
            chapter_a=candidate_chapter,
            chapter_b=r_ch,
            topic_a=candidate_topic,
            topic_b=r_tp,
            emb_a=c_emb,
            emb_b=r_emb,
        )

        # Category 1: Exact repetition (no numeric/polarity/geometry conflicts allowed unless fingerprint exact)
        is_exact = m["exactFpMatch"] or (
            not m["conflicts"] and m["seqSim"] >= 0.89 and m["semanticCosine"] >= 0.88 and m["lexSim"] >= 0.82
        )
        if is_exact:
            exact_conf = 1.0 if m["exactFpMatch"] else round((0.45 * m["seqSim"] + 0.35 * m["semanticCosine"] + 0.20 * m["lexSim"]), 3)
            if exact_conf > best_exact_conf:
                best_exact_conf = exact_conf
                best_exact = row
                best_exact_metrics = m
            continue

        # Category 2: Conceptual repetition (must prove shared conceptual substance — never merge solely on chapter+topic)
        # Prevent cross-chapter false conceptual links unless semantic & concept overlap are genuinely strong
        chap_conflict = bool(candidate_chapter and r_ch and candidate_chapter.strip().lower() != r_ch.strip().lower())
        shared_domain_cnt = len(m["sharedConcepts"]) + (2 * len(m["sharedFormulas"]))
        c_low = candidate_text.lower()
        r_low = r_text.lower()
        shared_anchors = [anc for anc in _NAMED_CONCEPT_ANCHORS if anc in c_low and anc in r_low]
        sem_ok = (
            (m["semanticCosine"] >= 0.44 and shared_domain_cnt >= 2)
            or (not chap_conflict and m["strSim"] >= 0.70 and (m["semanticCosine"] >= 0.36 or shared_domain_cnt >= 2))
            or (not chap_conflict and bool(shared_anchors) and len(m["sharedConcepts"]) >= 2 and m["semanticCosine"] >= 0.24)
        )
        if chap_conflict and m["semanticCosine"] < 0.62:
            sem_ok = False
        if sem_ok:
            con_conf = min(
                0.96,
                round(
                    0.50 * m["semanticCosine"]
                    + 0.25 * m["strSim"]
                    + 0.15 * m["lexSim"]
                    + (0.14 if shared_anchors else 0.0)
                    + (0.06 if not chap_conflict else 0.0)
                    + (0.04 if m["sameTopic"] else 0.0),
                    3,
                ),
            )
            if con_conf > best_concept_conf:
                best_concept_conf = con_conf
                best_concept = row
                best_concept_metrics = m

    if best_exact is not None and best_exact_metrics is not None:
        evidence = {
            "category": "Exact repetition",
            "method": "normalized_fingerprint_and_semantic_parity" if best_exact_metrics["exactFpMatch"] else "near_identical_text_and_embedding",
            "confidence": best_exact_conf,
            "semanticCosine": best_exact_metrics["semanticCosine"],
            "lexicalSimilarity": best_exact_metrics["lexSim"],
            "structuralSimilarity": best_exact_metrics["strSim"],
            "sequenceSimilarity": best_exact_metrics["seqSim"],
            "sharedConcepts": best_exact_metrics["sharedConcepts"],
            "sharedFormulas": best_exact_metrics["sharedFormulas"],
            "summary": (
                f"Identical wording/formula fingerprint match (conf={best_exact_conf:.2f}, seq={best_exact_metrics['seqSim']:.2f}, sem={best_exact_metrics['semanticCosine']:.2f})"
                if best_exact_metrics["exactFpMatch"]
                else f"Near-identical text & mathematical expression with zero parameter conflicts (seq={best_exact_metrics['seqSim']:.2f}, sem={best_exact_metrics['semanticCosine']:.2f}, lex={best_exact_metrics['lexSim']:.2f})"
            ),
        }
        return {
            "classification": "Exact repetition",
            "category": "exact_repetition",
            "similarity": best_exact_conf,
            "exactClusterId": best_exact.get("exactClusterId") or best_exact.get("clusterId") or best_exact.get("cluster_id"),
            "conceptualClusterId": best_exact.get("conceptualClusterId") or best_exact.get("clusterId") or best_exact.get("cluster_id"),
            "patternTag": c_pat,
            "matchedId": best_exact.get("id"),
            "matchedClusterId": best_exact.get("exactClusterId") or best_exact.get("clusterId") or best_exact.get("cluster_id"),
            "matchedYear": best_exact.get("examYear") or best_exact.get("exam_year"),
            "matchedSet": best_exact.get("paperSetCode") or best_exact.get("paper_set_code") or "",
            "matchedSource": best_exact.get("sourcePdf") or best_exact.get("source_pdf") or "",
            "matchedQNo": best_exact.get("originalQNo") or best_exact.get("original_q_no") or "",
            "matchingConfidence": best_exact_conf,
            "supportingEvidence": evidence,
        }

    if best_concept is not None and best_concept_metrics is not None and best_concept_conf >= 0.40:
        conflict_note = f"; differs in {', '.join(best_concept_metrics['conflicts'][:2])}" if best_concept_metrics["conflicts"] else ""
        shared_str = ", ".join(best_concept_metrics["sharedConcepts"][:5]) or "underlying structure"
        evidence = {
            "category": "Conceptual repetition",
            "method": "semantic_embedding_and_structural_concept_match",
            "confidence": best_concept_conf,
            "semanticCosine": best_concept_metrics["semanticCosine"],
            "lexicalSimilarity": best_concept_metrics["lexSim"],
            "structuralSimilarity": best_concept_metrics["strSim"],
            "sharedConcepts": best_concept_metrics["sharedConcepts"],
            "sharedFormulas": best_concept_metrics["sharedFormulas"],
            "variantDifferences": best_concept_metrics["conflicts"],
            "summary": f"Shared core concepts ({shared_str}){conflict_note} (sem={best_concept_metrics['semanticCosine']:.2f}, struct={best_concept_metrics['strSim']:.2f})",
        }
        return {
            "classification": "Conceptual repetition",
            "category": "conceptual_repetition",
            "similarity": best_concept_conf,
            "exactClusterId": None,
            "conceptualClusterId": best_concept.get("conceptualClusterId") or best_concept.get("clusterId") or best_concept.get("cluster_id"),
            "patternTag": c_pat,
            "matchedId": best_concept.get("id"),
            "matchedClusterId": best_concept.get("conceptualClusterId") or best_concept.get("clusterId") or best_concept.get("cluster_id"),
            "matchedYear": best_concept.get("examYear") or best_concept.get("exam_year"),
            "matchedSet": best_concept.get("paperSetCode") or best_concept.get("paper_set_code") or "",
            "matchedSource": best_concept.get("sourcePdf") or best_concept.get("source_pdf") or "",
            "matchedQNo": best_concept.get("originalQNo") or best_concept.get("original_q_no") or "",
            "matchingConfidence": best_concept_conf,
            "supportingEvidence": evidence,
        }

    top_stems = sorted(t for t in _extract_semantic_profile(candidate_text, candidate_chapter, candidate_topic)["stemmed"] if not t.startswith("NEG_") and len(t) > 2)[:5]
    # Include top distinctive stems in conceptual cluster key so unrelated topics within the same chapter get distinct cluster IDs!
    con_seed = f"{candidate_chapter.lower()}:{'_'.join(top_stems[:4])}:{c_sig[:60]}".encode("utf-8")
    return {
        "classification": "Pattern repetition" if is_historical_extract else "Newly AI-generated question",
        "category": "pattern_repetition" if is_historical_extract else "ai_generated",
        "similarity": round(max(best_exact_conf, best_concept_conf), 3),
        "exactClusterId": None,
        "conceptualClusterId": f"con_{hashlib.sha256(con_seed).hexdigest()[:12]}",
        "patternTag": c_pat,
        "matchedId": None,
        "matchedClusterId": None,
        "matchedYear": None,
        "matchedSet": "",
        "matchedSource": "",
        "matchedQNo": "",
        "matchingConfidence": 0.0,
        "supportingEvidence": {
            "category": "Pattern repetition" if is_historical_extract else "New",
            "method": "distinct_concept_pattern_anchor",
            "confidence": 0.0,
            "summary": f"No exact/conceptual historical peer matched; indexed under pattern '{c_pat}' with unique concept key.",
        },
    }


def _strip_isolated_devanagari_lines(text: str) -> tuple[str, int]:
    """
    Remove lines that are purely Devanagari Hindi lines while preserving all English,
    equations, option markers, and subparts untouched. Never translates Hindi!
    """
    lines = str(text or "").splitlines()
    kept: list[str] = []
    stripped_count = 0
    for ln in lines:
        s = ln.strip()
        if DEVANAGARI_RE.search(s) and not LATIN_LETTER_RE.search(s):
            stripped_count += 1
            continue
        kept.append(ln)
    return "\n".join(kept).strip(), stripped_count


def audit_bilingual_english_only(item: dict[str, Any]) -> dict[str, Any]:
    """
    Enforce the English-Only requirement on an extracted historical question without
    ever translating or guessing missing text:
    - Removes pure isolated Hindi lines only when English wording is intact.
    - Flags `needsManualReview=True` and `verificationStatus='flagged_uncertain'` if any
      inline Devanagari remains, if English text is missing/unreadable, or if confidence < 0.72.
    """
    q_raw = str(item.get("questionText") or item.get("question_text") or "").strip()
    opts_raw = item.get("options") or []
    ans_raw = str(item.get("verifiedAnswer") or item.get("correctAnswer") or "").strip()
    sol_raw = str(item.get("solutionText") or item.get("stepByStepSolution") or "").strip()

    stripped_lines = 0
    q_clean, c1 = _strip_isolated_devanagari_lines(q_raw)
    q_clean = normalize_math_text(q_clean)
    stripped_lines += c1

    clean_opts: list[str] = []
    for o in opts_raw:
        oc, co = _strip_isolated_devanagari_lines(str(o))
        oc = normalize_math_text(oc)
        stripped_lines += co
        if oc:
            clean_opts.append(oc)

    ans_clean, ca = _strip_isolated_devanagari_lines(ans_raw)
    ans_clean = normalize_math_text(ans_clean)
    sol_clean, cs = _strip_isolated_devanagari_lines(sol_raw)
    sol_clean = normalize_math_text(sol_clean)
    stripped_lines += ca + cs

    reasons: list[str] = []
    if item.get("englishMissingOrUnreadable"):
        reasons.append("Original English text flagged missing or unreadable by extractor — manual review required.")

    mixed_hindi_fields = []
    if contains_hindi_text(q_clean):
        mixed_hindi_fields.append("questionText")
    if any(contains_hindi_text(o) for o in clean_opts):
        mixed_hindi_fields.append("options")
    if contains_hindi_text(ans_clean) or contains_hindi_text(sol_clean):
        mixed_hindi_fields.append("answer/solution")
    if mixed_hindi_fields:
        reasons.append(
            f"Devanagari Hindi characters remain inline inside {', '.join(mixed_hindi_fields)} — never guessed/translated; requires manual cleanup."
        )

    ascii_letters = len(LATIN_LETTER_RE.findall(q_clean))
    if ascii_letters < 8:
        reasons.append("Insufficient readable English text extracted (<8 Latin letters) — flagged for manual review.")

    try:
        conf = float(item.get("extractionConfidence") if item.get("extractionConfidence") is not None else 0.9)
    except (TypeError, ValueError):
        conf = 0.65
    conf = max(0.0, min(1.0, conf))
    if conf < 0.72:
        reasons.append(f"Low extraction confidence ({conf:.2f}) — flagged for manual verification.")

    if item.get("flagReason"):
        reasons.append(str(item["flagReason"]).strip())

    needs_review = bool(reasons)
    status = "flagged_uncertain" if needs_review else str(item.get("verificationStatus") or "pending_review")
    if status not in ("pending_review", "verified", "flagged_uncertain", "rejected"):
        status = "flagged_uncertain" if needs_review else "pending_review"

    enriched = dict(item)
    enriched["questionText"] = q_clean
    enriched["options"] = clean_opts
    enriched["verifiedAnswer"] = ans_clean
    enriched["solutionText"] = sol_clean
    enriched["extractionConfidence"] = round(conf, 3)
    enriched["hindiLinesStripped"] = stripped_lines + int(item.get("hindiCounterpartsExcluded") or 0)
    enriched["containsRemainingHindi"] = bool(mixed_hindi_fields)
    enriched["needsManualReview"] = needs_review
    enriched["verificationStatus"] = status
    enriched["reviewReason"] = " | ".join(dict.fromkeys(reasons))
    return enriched


def _is_predominantly_hindi_line(s: str) -> bool:
    """True when line contains Devanagari script and no real English multi-letter prose (only single-letter math symbols allowed)."""
    dev_chars = len(DEVANAGARI_RE.findall(s))
    if dev_chars == 0:
        return False
    eng_words = [w for w in re.findall(r"[A-Za-z]{2,}", s) if w.lower() not in ("sin", "cos", "tan", "sec", "csc", "cot", "log", "det", "lim", "cm", "mm", "kg")]
    return dev_chars >= 2 and len(eng_words) == 0


def fallback_extract_bilingual_page_text(page_text: str, page_ref: str) -> list[dict[str, Any]]:
    """
    Deterministic regex fallback when an LLM extraction callback is not passed (e.g. offline/unit tests).
    Detects Hindi vs English lines cleanly regardless of order, retains section labels, Assertion-Reason
    pairs, inline/multi-line MCQ options, and original English question blocks verbatim.
    """
    raw_lines = [ln.rstrip() for ln in str(page_text or "").splitlines()]
    items: list[dict[str, Any]] = []
    q_start_re = re.compile(r"^\s*(?:Q\.?\s*(\d+)\.?|(\d+)\.)\s+(.*)$", re.IGNORECASE)
    section_re = re.compile(r"^\s*(SECTION\s*[-–:]?\s*[A-E])\b", re.IGNORECASE)
    multi_opt_re = re.compile(r"(?:^|\s)\(([A-D1-4])\)\s+")

    current_q: dict[str, Any] | None = None
    current_section = ""
    hindi_skipped = 0
    pending_hindi_qnos: dict[str, int] = {}
    emitted_qnos: set[str] = set()

    def _split_inline_options(line_str: str) -> tuple[str, list[str]]:
        matches = list(multi_opt_re.finditer(line_str))
        if len(matches) >= 2:
            prefix = line_str[: matches[0].start()].strip()
            opts = []
            for idx_m, m_obj in enumerate(matches):
                start_o = m_obj.end()
                end_o = matches[idx_m + 1].start() if idx_m + 1 < len(matches) else len(line_str)
                lbl = m_obj.group(1).upper()
                if lbl in ("1", "2", "3", "4"):
                    lbl = chr(64 + int(lbl))
                body_o = line_str[start_o:end_o].strip()
                if body_o:
                    opts.append(f"({lbl}) {body_o}")
            return prefix, opts
        return line_str, []

    def _flush():
        nonlocal current_q
        if current_q is not None:
            txt = "\n".join(current_q["lines"]).strip()
            if txt:
                qno_lbl = current_q["qno"]
                emitted_qnos.add(qno_lbl)
                h_cnt = current_q["hindi_count"] + pending_hindi_qnos.pop(qno_lbl, 0)
                missing_eng = not bool(LATIN_LETTER_RE.search(txt))
                is_ar = bool("assertion" in txt.lower() and "reason" in txt.lower())
                qtype = (
                    "Assertion-Reason"
                    if is_ar
                    else ("MCQ" if current_q["options"] or re.search(r"\([A-Da-d]\)|\b[a-d]\)", txt) else "Subjective")
                )
                raw_item = {
                    "originalQNo": qno_lbl,
                    "sectionLabel": current_q.get("section", ""),
                    "questionText": txt if txt else "[ENGLISH TEXT MISSING — ONLY HINDI DETECTED ON PAGE]",
                    "marks": current_q["marks"],
                    "questionType": qtype,
                    "options": current_q["options"],
                    "pageRef": page_ref,
                    "extractionConfidence": 0.35 if missing_eng else 0.92,
                    "englishMissingOrUnreadable": missing_eng,
                    "hindiCounterpartsExcluded": h_cnt,
                }
                items.append(audit_bilingual_english_only(raw_item))
            current_q = None

    for ln in raw_lines:
        s = ln.strip()
        if not s:
            continue
        m_sec = section_re.match(s)
        if m_sec and len(s) < 60:
            _flush()
            current_section = m_sec.group(1).title()
            continue
        has_dev = contains_hindi_text(s)
        is_hindi = _is_predominantly_hindi_line(s)
        m = q_start_re.match(s)

        if is_hindi:
            if m or current_q is None:
                _flush()
            hindi_skipped += 1
            if m:
                qno_lbl = f"Q{m.group(1) or m.group(2) or '?'}"
                pending_hindi_qnos[qno_lbl] = pending_hindi_qnos.get(qno_lbl, 0) + 1
            elif items:
                items[-1]["hindiLinesStripped"] = int(items[-1].get("hindiLinesStripped") or 0) + 1
            continue

        if m:
            _flush()
            qno = m.group(1) or m.group(2) or ""
            body = m.group(3).strip()
            m_marks = re.search(r"\[(\d+)\s*(?:M|Marks?)?\]|\((\d+)\s*Marks?\)", s, re.IGNORECASE)
            marks_val = float(m_marks.group(1) or m_marks.group(2)) if m_marks else 1.0
            prefix, inline_opts = _split_inline_options(body)
            current_q = {
                "qno": f"Q{qno}",
                "section": current_section,
                "lines": [prefix] if prefix else [],
                "options": inline_opts,
                "marks": marks_val,
                "hindi_count": 0,
            }
        elif current_q is not None:
            _, inline_opts = _split_inline_options(s)
            if inline_opts:
                current_q["options"].extend(inline_opts)
                continue
            m_opt = re.match(r"^(?:\(([A-Da-d1-4])\)|([A-Da-d])[.)])\s+(.+)$", s)
            if m_opt:
                raw_lbl = (m_opt.group(1) or m_opt.group(2) or "A").upper()
                if raw_lbl in ("1", "2", "3", "4"):
                    raw_lbl = chr(64 + int(raw_lbl))
                current_q["options"].append(f"({raw_lbl}) {m_opt.group(3).strip()}")
            else:
                current_q["lines"].append(s)
        elif has_dev:
            # Mixed Hindi+English line outside a clean English Q header -> flag cleanly
            current_q = {
                "qno": "",
                "section": current_section,
                "lines": [s],
                "options": [],
                "marks": 1.0,
                "hindi_count": 1,
            }

    _flush()

    # Emit flagged manual-review stubs for any Hindi Q# whose English version was missing from the page
    for orphan_qno, h_cnt in pending_hindi_qnos.items():
        if orphan_qno not in emitted_qnos:
            items.append(
                audit_bilingual_english_only(
                    {
                        "originalQNo": orphan_qno,
                        "questionText": "[ENGLISH TEXT MISSING — HINDI VERSION DETECTED ON PAGE]",
                        "pageRef": page_ref,
                        "extractionConfidence": 0.15,
                        "englishMissingOrUnreadable": True,
                        "hindiCounterpartsExcluded": h_cnt,
                    }
                )
            )
        else:
            for it in items:
                if it.get("originalQNo") == orphan_qno:
                    it["hindiLinesStripped"] = int(it.get("hindiLinesStripped") or 0) + h_cnt

    if not items and hindi_skipped > 0:
        items.append(
            audit_bilingual_english_only(
                {
                    "originalQNo": "?",
                    "questionText": "[NO ENGLISH VERSION FOUND ON THIS PAGE]",
                    "pageRef": page_ref,
                    "extractionConfidence": 0.1,
                    "englishMissingOrUnreadable": True,
                    "hindiCounterpartsExcluded": hindi_skipped,
                }
            )
        )
    return items


class PyqBank:
    """Centralized SQLite-backed Verified Historical Question Bank with schema migration."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA synchronous = NORMAL")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    board TEXT NOT NULL,
                    exam_name TEXT NOT NULL,
                    level_class TEXT DEFAULT '',
                    subject TEXT NOT NULL,
                    chapter TEXT DEFAULT '',
                    topic TEXT DEFAULT '',
                    subtopic TEXT DEFAULT '',
                    exam_year INTEGER,
                    academic_session TEXT DEFAULT '',
                    paper_set_code TEXT DEFAULT '',
                    paper_code TEXT DEFAULT '',
                    set_number TEXT DEFAULT '',
                    original_q_no TEXT DEFAULT '',
                    question_text TEXT NOT NULL,
                    raw_extracted_text TEXT DEFAULT '',
                    marks REAL DEFAULT 1,
                    question_type TEXT DEFAULT 'Subjective',
                    difficulty TEXT DEFAULT 'Medium',
                    source_pdf TEXT DEFAULT '',
                    page_ref TEXT DEFAULT '',
                    page_number INTEGER DEFAULT 0,
                    section_label TEXT DEFAULT '',
                    source_bbox_json TEXT DEFAULT '',
                    verified_answer TEXT DEFAULT '',
                    solution_text TEXT DEFAULT '',
                    options_json TEXT DEFAULT '[]',
                    table_markdown TEXT DEFAULT '',
                    extraction_confidence REAL DEFAULT 1.0,
                    verification_status TEXT DEFAULT 'pending_review',
                    needs_manual_review INTEGER DEFAULT 0,
                    review_reason TEXT DEFAULT '',
                    has_diagram_or_table INTEGER DEFAULT 0,
                    diagram_image TEXT DEFAULT '',
                    diagram_bbox_json TEXT DEFAULT '',
                    diagram_asset_path TEXT DEFAULT '',
                    secondary_diagrams_json TEXT DEFAULT '[]',
                    option_diagrams_json TEXT DEFAULT '[]',
                    svg_diagram TEXT DEFAULT '',
                    diagram_spec_json TEXT DEFAULT '',
                    diagram_description TEXT DEFAULT '',
                    language_audit TEXT DEFAULT 'english_only',
                    fingerprint TEXT NOT NULL,
                    archetype_sig TEXT NOT NULL,
                    cluster_id TEXT NOT NULL,
                    exact_cluster_id TEXT DEFAULT '',
                    conceptual_cluster_id TEXT DEFAULT '',
                    pattern_tag TEXT DEFAULT '',
                    paper_category TEXT DEFAULT 'main_board',
                    archive_pdf_path TEXT DEFAULT '',
                    file_sha256 TEXT DEFAULT '',
                    doc_authenticity_status TEXT DEFAULT 'Unverified',
                    official_evidence_json TEXT DEFAULT '{}',
                    semantic_embedding_json TEXT DEFAULT '[]',
                    match_confidence REAL DEFAULT 0.0,
                    match_evidence_json TEXT DEFAULT '{}',
                    repetition_kind TEXT DEFAULT 'Exact historical PYQ',
                    source_kind TEXT NOT NULL DEFAULT 'verified_pyq',
                    auto_verify_status TEXT DEFAULT '',
                    auto_verify_report_json TEXT DEFAULT '',
                    correction_history_json TEXT DEFAULT '[]',
                    verify_attempts INTEGER DEFAULT 0,
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_pyq_exam_sub ON questions(exam_name, subject);
                CREATE INDEX IF NOT EXISTS idx_pyq_year ON questions(exam_year);
                CREATE INDEX IF NOT EXISTS idx_pyq_cluster ON questions(cluster_id);
                CREATE INDEX IF NOT EXISTS idx_pyq_fp ON questions(fingerprint);

                CREATE TABLE IF NOT EXISTS source_documents (
                    doc_key TEXT PRIMARY KEY,
                    source_pdf TEXT NOT NULL,
                    board TEXT DEFAULT '',
                    exam_name TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    exam_year INTEGER,
                    academic_session TEXT DEFAULT '',
                    paper_set_code TEXT DEFAULT '',
                    paper_code TEXT DEFAULT '',
                    set_number TEXT DEFAULT '',
                    paper_category TEXT DEFAULT 'main_board',
                    archive_pdf_path TEXT DEFAULT '',
                    file_sha256 TEXT DEFAULT '',
                    authenticity_status TEXT DEFAULT 'Unverified',
                    authenticity_reason TEXT DEFAULT '',
                    official_evidence_json TEXT DEFAULT '{}',
                    total_pages INTEGER DEFAULT 1,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_src_docs_exam_sub ON source_documents(exam_name, subject);

                CREATE TABLE IF NOT EXISTS ingest_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_pdf TEXT NOT NULL,
                    board TEXT DEFAULT '',
                    exam_name TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    exam_year INTEGER,
                    paper_set_code TEXT DEFAULT '',
                    paper_category TEXT DEFAULT 'main_board',
                    archive_pdf_path TEXT DEFAULT '',
                    file_sha256 TEXT DEFAULT '',
                    total_pages INTEGER DEFAULT 1,
                    extracted_count INTEGER DEFAULT 0,
                    ocr_used INTEGER DEFAULT 0,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS extraction_jobs (
                    job_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_sha256 TEXT NOT NULL,
                    archive_pdf_path TEXT DEFAULT '',
                    board TEXT DEFAULT '',
                    exam_name TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    exam_year INTEGER,
                    academic_session TEXT DEFAULT '',
                    paper_set_code TEXT DEFAULT '',
                    paper_category TEXT DEFAULT 'main_board',
                    total_pages INTEGER NOT NULL,
                    batch_size INTEGER DEFAULT 4,
                    batches_completed INTEGER DEFAULT 0,
                    total_batches INTEGER DEFAULT 1,
                    status TEXT DEFAULT 'running',
                    last_error TEXT DEFAULT '',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS extraction_pages (
                    job_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    status TEXT DEFAULT 'pending',
                    is_scanned INTEGER DEFAULT 0,
                    char_count INTEGER DEFAULT 0,
                    extracted_count INTEGER DEFAULT 0,
                    ocr_confidence REAL DEFAULT 0.0,
                    reason TEXT DEFAULT '',
                    error_message TEXT DEFAULT '',
                    batch_id TEXT DEFAULT '',
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (job_id, page_number)
                );
                CREATE INDEX IF NOT EXISTS idx_ext_pages_status ON extraction_pages(job_id, status);

                CREATE TABLE IF NOT EXISTS pdf_verification_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_pdf TEXT NOT NULL,
                    exam_name TEXT DEFAULT '',
                    subject TEXT DEFAULT '',
                    total_questions INTEGER DEFAULT 0,
                    verified_count INTEGER DEFAULT 0,
                    needs_reprocessing_count INTEGER DEFAULT 0,
                    uncertain_count INTEGER DEFAULT 0,
                    failed_count INTEGER DEFAULT 0,
                    missing_questions_count INTEGER DEFAULT 0,
                    corrections_applied INTEGER DEFAULT 0,
                    corrections_rejected INTEGER DEFAULT 0,
                    report_json TEXT DEFAULT '{}',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS processing_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT DEFAULT '',
                    source_pdf TEXT DEFAULT '',
                    stage TEXT NOT NULL,
                    level TEXT DEFAULT 'INFO',
                    message TEXT NOT NULL,
                    details_json TEXT DEFAULT '{}',
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_proc_logs_job ON processing_logs(job_id, id DESC);
                CREATE INDEX IF NOT EXISTS idx_proc_logs_src ON processing_logs(source_pdf, id DESC);

                CREATE TABLE IF NOT EXISTS api_response_cache (
                    cache_key TEXT PRIMARY KEY,
                    cache_kind TEXT DEFAULT 'nemotron',
                    model_name TEXT DEFAULT '',
                    response_json TEXT NOT NULL,
                    hit_count INTEGER DEFAULT 0,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_api_cache_exp ON api_response_cache(expires_at);
                """
            )
            # Safe non-destructive migration for pre-existing DBs
            existing_cols = {
                row["name"] for row in conn.execute("PRAGMA table_info(questions)").fetchall()
            }
            migrations = [
                ("academic_session", "TEXT DEFAULT ''"),
                ("original_q_no", "TEXT DEFAULT ''"),
                ("page_number", "INTEGER DEFAULT 0"),
                ("section_label", "TEXT DEFAULT ''"),
                ("table_markdown", "TEXT DEFAULT ''"),
                ("extraction_confidence", "REAL DEFAULT 1.0"),
                ("verification_status", "TEXT DEFAULT 'pending_review'"),
                ("needs_manual_review", "INTEGER DEFAULT 0"),
                ("review_reason", "TEXT DEFAULT ''"),
                ("has_diagram_or_table", "INTEGER DEFAULT 0"),
                ("diagram_image", "TEXT DEFAULT ''"),
                ("diagram_bbox_json", "TEXT DEFAULT ''"),
                ("diagram_asset_path", "TEXT DEFAULT ''"),
                ("secondary_diagrams_json", "TEXT DEFAULT '[]'"),
                ("option_diagrams_json", "TEXT DEFAULT '[]'"),
                ("svg_diagram", "TEXT DEFAULT ''"),
                ("diagram_spec_json", "TEXT DEFAULT ''"),
                ("diagram_description", "TEXT DEFAULT ''"),
                ("language_audit", "TEXT DEFAULT 'english_only'"),
                ("exact_cluster_id", "TEXT DEFAULT ''"),
                ("conceptual_cluster_id", "TEXT DEFAULT ''"),
                ("pattern_tag", "TEXT DEFAULT ''"),
                ("paper_category", "TEXT DEFAULT 'main_board'"),
                ("archive_pdf_path", "TEXT DEFAULT ''"),
                ("file_sha256", "TEXT DEFAULT ''"),
                ("auto_verify_status", "TEXT DEFAULT ''"),
                ("auto_verify_report_json", "TEXT DEFAULT ''"),
                ("correction_history_json", "TEXT DEFAULT '[]'"),
                ("verify_attempts", "INTEGER DEFAULT 0"),
                ("paper_code", "TEXT DEFAULT ''"),
                ("set_number", "TEXT DEFAULT ''"),
                ("source_bbox_json", "TEXT DEFAULT ''"),
                ("raw_extracted_text", "TEXT DEFAULT ''"),
                ("doc_authenticity_status", "TEXT DEFAULT 'Unverified'"),
                ("official_evidence_json", "TEXT DEFAULT '{}'"),
                ("semantic_embedding_json", "TEXT DEFAULT '[]'"),
                ("match_confidence", "REAL DEFAULT 0.0"),
                ("match_evidence_json", "TEXT DEFAULT '{}'"),
            ]
            added_raw_col = "raw_extracted_text" not in existing_cols
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE questions ADD COLUMN {col_name} {col_def}")
            if added_raw_col:
                conn.execute("UPDATE questions SET raw_extracted_text = question_text WHERE raw_extracted_text = ''")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_pyq_page ON questions(source_pdf, page_number)")
            job_cols = {
                row["name"] for row in conn.execute("PRAGMA table_info(ingest_jobs)").fetchall()
            }
            for col_name, col_def in (
                ("paper_category", "TEXT DEFAULT 'main_board'"),
                ("archive_pdf_path", "TEXT DEFAULT ''"),
                ("file_sha256", "TEXT DEFAULT ''"),
                ("paper_code", "TEXT DEFAULT ''"),
                ("set_number", "TEXT DEFAULT ''"),
                ("authenticity_status", "TEXT DEFAULT 'Unverified'"),
            ):
                if col_name not in job_cols:
                    conn.execute(f"ALTER TABLE ingest_jobs ADD COLUMN {col_name} {col_def}")
            ext_job_cols = {
                row["name"] for row in conn.execute("PRAGMA table_info(extraction_jobs)").fetchall()
            }
            for col_name, col_def in (
                ("paper_code", "TEXT DEFAULT ''"),
                ("set_number", "TEXT DEFAULT ''"),
                ("authenticity_status", "TEXT DEFAULT 'Unverified'"),
                ("official_evidence_json", "TEXT DEFAULT '{}'"),
            ):
                if col_name not in ext_job_cols:
                    conn.execute(f"ALTER TABLE extraction_jobs ADD COLUMN {col_name} {col_def}")

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        rep_raw = row["repetition_kind"] or "Exact historical PYQ"
        rep_norm = _LEGACY_CLASS_MAP.get(rep_raw, rep_raw)
        row_keys = set(row.keys())
        p_ref = row["page_ref"] or ""
        p_num = int(row["page_number"] or 0) if "page_number" in row_keys else 0
        if p_num <= 0 and p_ref:
            mp = re.search(r"(\d+)", str(p_ref))
            if mp:
                p_num = int(mp.group(1))
        diag_bbox = None
        if "diagram_bbox_json" in row_keys and row["diagram_bbox_json"]:
            try:
                diag_bbox = json.loads(row["diagram_bbox_json"])
            except json.JSONDecodeError:
                diag_bbox = None
        sec_diags: list[Any] = []
        if "secondary_diagrams_json" in row_keys and row["secondary_diagrams_json"]:
            try:
                sec_diags = json.loads(row["secondary_diagrams_json"]) or []
            except json.JSONDecodeError:
                sec_diags = []
        opt_diags: list[Any] = []
        if "option_diagrams_json" in row_keys and row["option_diagrams_json"]:
            try:
                opt_diags = json.loads(row["option_diagrams_json"]) or []
            except json.JSONDecodeError:
                opt_diags = []
        auto_rep = None
        if "auto_verify_report_json" in row_keys and row["auto_verify_report_json"]:
            try:
                auto_rep = json.loads(row["auto_verify_report_json"])
            except json.JSONDecodeError:
                auto_rep = None
        corr_hist: list[Any] = []
        if "correction_history_json" in row_keys and row["correction_history_json"]:
            try:
                corr_hist = json.loads(row["correction_history_json"]) or []
            except json.JSONDecodeError:
                corr_hist = []
        src_bbox = None
        if "source_bbox_json" in row_keys and row["source_bbox_json"]:
            try:
                src_bbox = json.loads(row["source_bbox_json"])
            except json.JSONDecodeError:
                src_bbox = None
        off_ev: dict[str, Any] = {}
        if "official_evidence_json" in row_keys and row["official_evidence_json"]:
            try:
                parsed_ev = json.loads(row["official_evidence_json"])
                if isinstance(parsed_ev, dict):
                    off_ev = parsed_ev
            except json.JSONDecodeError:
                off_ev = {}
        sem_emb: list[float] = []
        if "semantic_embedding_json" in row_keys and row["semantic_embedding_json"]:
            try:
                parsed_emb = json.loads(row["semantic_embedding_json"])
                if isinstance(parsed_emb, list):
                    sem_emb = [float(x) for x in parsed_emb]
            except (json.JSONDecodeError, TypeError, ValueError):
                sem_emb = []
        match_ev: dict[str, Any] = {}
        if "match_evidence_json" in row_keys and row["match_evidence_json"]:
            try:
                parsed_mev = json.loads(row["match_evidence_json"])
                if isinstance(parsed_mev, dict):
                    match_ev = parsed_mev
            except json.JSONDecodeError:
                match_ev = {}
        match_conf = float(row["match_confidence"] or 0.0) if "match_confidence" in row_keys else 0.0
        comb_set, parsed_pcode, parsed_set = parse_paper_code_and_set(
            row["paper_set_code"] or "",
            (row["paper_code"] or "") if "paper_code" in row_keys else "",
            (row["set_number"] or "") if "set_number" in row_keys else "",
        )
        raw_txt = (row["raw_extracted_text"] or "") if "raw_extracted_text" in row_keys else ""
        if not raw_txt:
            raw_txt = row["question_text"] or ""
        doc_auth = (row["doc_authenticity_status"] or "") if "doc_authenticity_status" in row_keys else ""
        if not doc_auth:
            p_cat_row = row["paper_category"] or "main_board"
            if p_cat_row != "main_board":
                doc_auth = AUTH_REJECTED
            elif row["archive_pdf_path"] and row["exam_year"]:
                doc_auth = AUTH_SOURCE_VERIFIED_UNCONFIRMED
            else:
                doc_auth = AUTH_UNVERIFIED
        return {
            "id": row["id"],
            "board": row["board"],
            "examName": row["exam_name"],
            "levelClass": row["level_class"],
            "subject": row["subject"],
            "chapter": row["chapter"],
            "topic": row["topic"],
            "subtopic": row["subtopic"],
            "examYear": row["exam_year"],
            "academicSession": row["academic_session"] or "",
            "paperSetCode": comb_set or (row["paper_set_code"] or ""),
            "paperCode": parsed_pcode,
            "setNumber": parsed_set,
            "originalQNo": row["original_q_no"] or "",
            "sectionLabel": (row["section_label"] or "") if "section_label" in row_keys else "",
            "questionText": row["question_text"],
            "rawExtractedText": raw_txt,
            "wasTextCorrected": bool(raw_txt and row["question_text"] and raw_txt.strip() != row["question_text"].strip()),
            "marks": row["marks"],
            "questionType": row["question_type"],
            "difficulty": row["difficulty"],
            "sourcePdf": row["source_pdf"],
            "pageRef": p_ref,
            "pageNumber": p_num,
            "sourceBBox": src_bbox,
            "sourceLocation": {
                "sourcePdf": row["source_pdf"] or "",
                "archivePdfPath": row["archive_pdf_path"] or "",
                "fileSha256": row["file_sha256"] or "",
                "pageNumber": p_num,
                "pageRef": p_ref,
                "originalQNo": row["original_q_no"] or "",
                "bbox": src_bbox,
            },
            "verifiedAnswer": row["verified_answer"],
            "solutionText": row["solution_text"],
            "options": json.loads(row["options_json"] or "[]"),
            "tableMarkdown": (row["table_markdown"] or "") if "table_markdown" in row_keys else "",
            "extractionConfidence": row["extraction_confidence"] if row["extraction_confidence"] is not None else 1.0,
            "verificationStatus": row["verification_status"] or "pending_review",
            "needsManualReview": bool(row["needs_manual_review"]),
            "reviewReason": row["review_reason"] or "",
            "hasDiagramOrTable": bool(row["has_diagram_or_table"]),
            "diagramImage": row["diagram_image"] or "",
            "diagramBBox": diag_bbox,
            "diagramAssetPath": (row["diagram_asset_path"] or "") if "diagram_asset_path" in row_keys else "",
            "secondaryDiagrams": sec_diags,
            "optionDiagrams": opt_diags,
            "svgDiagram": row["svg_diagram"] or "",
            "diagramSpec": json.loads(row["diagram_spec_json"]) if row["diagram_spec_json"] else None,
            "diagramDescription": row["diagram_description"] or "",
            "languageAudit": row["language_audit"] or "english_only",
            "fingerprint": row["fingerprint"],
            "archetypeSig": row["archetype_sig"],
            "clusterId": row["cluster_id"],
            "exactClusterId": row["exact_cluster_id"] or row["cluster_id"],
            "conceptualClusterId": row["conceptual_cluster_id"] or row["cluster_id"],
            "patternTag": row["pattern_tag"] or derive_question_pattern_tag(row["question_text"], row["question_type"], bool(row["has_diagram_or_table"])),
            "paperCategory": row["paper_category"] or "main_board",
            "archivePdfPath": row["archive_pdf_path"] or "",
            "fileSha256": row["file_sha256"] or "",
            "docAuthenticityStatus": doc_auth,
            "officialEvidence": off_ev,
            "semanticEmbedding": sem_emb,
            "matchConfidence": match_conf,
            "matchEvidence": match_ev,
            "repetitionKind": rep_norm,
            "sourceKind": row["source_kind"],
            "autoVerifyStatus": (row["auto_verify_status"] or "") if "auto_verify_status" in row_keys else "",
            "autoVerifyReport": auto_rep,
            "correctionHistory": corr_hist,
            "verifyAttempts": int(row["verify_attempts"] or 0) if "verify_attempts" in row_keys else 0,
            "createdAt": row["created_at"],
        }

    @staticmethod
    def _extract_pdf_page_text_and_visuals(page_obj: Any) -> tuple[str, bool]:
        """Extract clean text (preferring layout mode when available) and detect embedded images/drawings."""
        txt = ""
        try:
            txt_layout = (page_obj.extract_text(extraction_mode="layout") or "").strip()
            txt_plain = (page_obj.extract_text() or "").strip()
            # Prefer layout text when comparable length; strip trailing spaces per line
            if txt_layout and len(txt_layout.replace(" ", "")) >= 0.8 * len(txt_plain.replace(" ", "")):
                txt = "\n".join(ln.rstrip() for ln in txt_layout.splitlines()).strip()
            else:
                txt = txt_plain
        except Exception:
            try:
                txt = (page_obj.extract_text() or "").strip()
            except Exception:
                txt = ""
        has_visual = False
        try:
            res = page_obj.get("/Resources")
            if res is not None:
                res_obj = res.get_object() if hasattr(res, "get_object") else res
                if isinstance(res_obj, dict) and "/XObject" in res_obj:
                    xobj = res_obj["/XObject"]
                    xobj = xobj.get_object() if hasattr(xobj, "get_object") else xobj
                    if isinstance(xobj, dict) and len(xobj) > 0:
                        has_visual = True
        except Exception:
            has_visual = False
        return txt, has_visual

    def inspect_pdf_pages(self, raw_bytes: bytes) -> dict[str, Any]:
        """Dynamically inspect every PDF page (zero hardcoded page limit) for exact count, text & embedded visuals."""
        if not raw_bytes:
            return {"totalPages": 0, "pages": [], "readerMode": "empty"}
        pages_meta: list[dict[str, Any]] = []
        if PdfReader is not None:
            try:
                reader = PdfReader(io.BytesIO(raw_bytes))
                total = len(reader.pages)
                for idx in range(total):
                    txt, has_visual = self._extract_pdf_page_text_and_visuals(reader.pages[idx])
                    char_cnt = len(txt)
                    pages_meta.append(
                        {
                            "pageNumber": idx + 1,
                            "charCount": char_cnt,
                            "isScanned": char_cnt < 80,
                            "hasVisualElements": has_visual,
                            "text": txt,
                        }
                    )
                return {"totalPages": total, "pages": pages_meta, "readerMode": "pypdf"}
            except Exception:
                pass
        # Fallback to native macOS PDFKit helper when pypdf cannot parse corrupted xref trailers
        n_native = count_pdf_pages_native(raw_bytes)
        if n_native > 0:
            for p_num in range(1, n_native + 1):
                pages_meta.append({"pageNumber": p_num, "charCount": 0, "isScanned": True, "hasVisualElements": True, "text": ""})
            return {"totalPages": n_native, "pages": pages_meta, "readerMode": "native_pdfkit"}
        return {"totalPages": 0, "pages": [], "readerMode": "unreadable"}

    @staticmethod
    def build_adaptive_batches(page_metas: list[dict[str, Any]], batch_size: int = 4) -> list[list[int]]:
        """Group pending/failed pages into adaptive batches (3-5 text pages, smaller 2-3 chunks for scanned/OCR pages)."""
        base_bs = max(1, min(int(batch_size or 4), 8))
        batches: list[list[int]] = []
        current: list[int] = []
        current_limit = base_bs
        for meta in page_metas:
            p_num = int(meta["pageNumber"])
            is_scan = bool(meta.get("isScanned"))
            page_limit = min(base_bs, 3) if is_scan else base_bs
            if not current:
                current = [p_num]
                current_limit = page_limit
            elif len(current) >= min(current_limit, page_limit) or (bool(meta.get("isScanned")) != bool(page_metas[0].get("isScanned")) and len(current) >= page_limit):
                batches.append(current)
                current = [p_num]
                current_limit = page_limit
            else:
                current.append(p_num)
        if current:
            batches.append(current)
        return batches

    def start_or_resume_extraction_job(
        self,
        *,
        filename: str,
        raw_bytes: bytes | None = None,
        plain_text: str = "",
        mime_type: str = "",
        board: str,
        exam_name: str,
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_code: str = "",
        set_number: str = "",
        paper_category: str = "",
        official_evidence_url: str = "",
        official_evidence_ref: str = "",
        explicit_authenticity_status: str = "",
        batch_size: int = 4,
        resume: bool = True,
        client_total_pages: int | None = None,
        skip_if_completed: bool = False,
    ) -> dict[str, Any]:
        """Create or resume a checkpointed SQLite extraction job covering every page dynamically."""
        now = time.time()
        eff_cat = detect_paper_category(filename, plain_text, paper_category)
        comb_set, parsed_pcode, parsed_set = parse_paper_code_and_set(paper_set_code, paper_code, set_number)
        off_ev = validate_official_evidence(official_url=official_evidence_url, official_ref=official_evidence_ref)
        raw_for_hash = raw_bytes if raw_bytes else plain_text.encode("utf-8", errors="ignore")
        sha_full = hashlib.sha256(raw_for_hash).hexdigest()

        if skip_if_completed:
            with self._connect() as conn:
                done_job = conn.execute(
                    """
                    SELECT job_id, filename FROM extraction_jobs
                    WHERE file_sha256 = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ? AND status = 'completed'
                    ORDER BY updated_at DESC LIMIT 1
                    """,
                    (sha_full, exam_name.lower(), subject.lower()),
                ).fetchone()
                if done_job:
                    q_cnt = conn.execute(
                        "SELECT COUNT(*) AS cnt FROM questions WHERE (file_sha256 = ? OR source_pdf = ?) AND LOWER(exam_name) = ? AND LOWER(subject) = ?",
                        (sha_full, str(done_job["filename"] or filename), exam_name.lower(), subject.lower()),
                    ).fetchone()
                    if q_cnt and int(q_cnt["cnt"]) > 0:
                        done_status = self.get_extraction_job_status(done_job["job_id"])
                        return {**done_status, "resumed": True, "alreadyCompleted": True, "batches": [], "pageMetadata": []}

        arch_path, arch_sha = self.archive_source_document(filename, raw_bytes)
        eff_sha = arch_sha or sha_full
        auth_status, auth_reason = classify_document_authenticity(
            paper_category=eff_cat,
            archive_pdf_path=arch_path,
            file_sha256=eff_sha,
            db_root_dir=self.db_path.parent,
            exam_year=exam_year,
            subject=subject,
            paper_code=parsed_pcode,
            set_number=parsed_set,
            official_evidence=off_ev,
            explicit_status=explicit_authenticity_status,
        )

        doc_kind = resolve_document_kind(filename, mime_type)
        is_pdf_doc = doc_kind == "pdf" or (bool(raw_bytes) and raw_bytes[:5] == b"%PDF-")
        if raw_bytes and is_pdf_doc:
            insp = self.inspect_pdf_pages(raw_bytes)
        elif raw_bytes and doc_kind in ("text", "docx"):
            derived_text = plain_text.strip() or derive_text_for_non_pdf(filename, raw_bytes)
            if derived_text:
                text_chunks = split_text_document_pages(derived_text)
                insp = {
                    "totalPages": len(text_chunks),
                    "pages": [
                        {"pageNumber": idx + 1, "charCount": len(chunk), "isScanned": False, "text": chunk}
                        for idx, chunk in enumerate(text_chunks)
                    ],
                }
            else:
                insp = {"totalPages": 0, "pages": []}
        elif raw_bytes and doc_kind == "image":
            insp = {"totalPages": 1, "pages": [{"pageNumber": 1, "charCount": 0, "isScanned": True, "text": ""}]}
        else:
            insp = {"totalPages": 0, "pages": []}
        total_pages = int(insp["totalPages"] or client_total_pages or 1)
        pages_meta = insp["pages"] or [
            {"pageNumber": p, "charCount": len(plain_text) if p == 1 and plain_text else 0, "isScanned": not bool(plain_text and p == 1)}
            for p in range(1, total_pages + 1)
        ]

        doc_record = self._upsert_source_document(
            source_pdf=filename or "Uploaded_PYQ.pdf",
            board=board,
            exam_name=exam_name,
            subject=subject,
            exam_year=exam_year,
            academic_session=academic_session,
            paper_set_code=comb_set,
            paper_code=parsed_pcode,
            set_number=parsed_set,
            paper_category=eff_cat,
            archive_pdf_path=arch_path,
            file_sha256=eff_sha if arch_path else "",
            authenticity_status=auth_status,
            authenticity_reason=auth_reason,
            official_evidence=off_ev,
            total_pages=total_pages,
        )

        with self._connect() as conn:
            existing_job = None
            if resume:
                existing_job = conn.execute(
                    """
                    SELECT * FROM extraction_jobs
                    WHERE file_sha256 = ? AND filename = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ? AND status != 'completed'
                    ORDER BY updated_at DESC LIMIT 1
                    """,
                    (sha_full, filename or "Uploaded_PYQ.pdf", exam_name.lower(), subject.lower()),
                ).fetchone()

            if existing_job:
                job_id = existing_job["job_id"]
                conn.execute(
                    "UPDATE extraction_jobs SET status = 'running', updated_at = ?, archive_pdf_path = COALESCE(NULLIF(archive_pdf_path, ''), ?), authenticity_status = ?, paper_code = COALESCE(NULLIF(paper_code, ''), ?), set_number = COALESCE(NULLIF(set_number, ''), ?) WHERE job_id = ?",
                    (now, arch_path, auth_status, parsed_pcode, parsed_set, job_id),
                )
                # Recover any crashed 'processing' pages back to 'pending' so resume never leaves stuck pages
                conn.execute(
                    "UPDATE extraction_pages SET status = 'pending', updated_at = ? WHERE job_id = ? AND status = 'processing'",
                    (now, job_id),
                )
            else:
                job_salt = hashlib.sha256(f"{filename}|{now}|{time.time_ns()}".encode("utf-8", errors="ignore")).hexdigest()[:8]
                job_id = f"job_{sha_full[:10]}_{int(now * 1000)}_{job_salt}"
                tmp_batches = self.build_adaptive_batches(pages_meta, batch_size=batch_size)
                conn.execute(
                    """
                    INSERT INTO extraction_jobs (
                        job_id, filename, file_sha256, archive_pdf_path, board, exam_name, subject,
                        exam_year, academic_session, paper_set_code, paper_code, set_number,
                        paper_category, authenticity_status, official_evidence_json,
                        total_pages, batch_size, batches_completed, total_batches, status, last_error, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 'running', '', ?, ?)
                    """,
                    (
                        job_id,
                        filename or "Uploaded_PYQ.pdf",
                        sha_full,
                        arch_path,
                        board,
                        exam_name,
                        subject,
                        exam_year,
                        academic_session,
                        comb_set,
                        parsed_pcode,
                        parsed_set,
                        eff_cat,
                        auth_status,
                        json.dumps(off_ev, ensure_ascii=False),
                        total_pages,
                        max(1, min(int(batch_size or 4), 8)),
                        len(tmp_batches),
                        now,
                        now,
                    ),
                )
                for pm in pages_meta:
                    conn.execute(
                        """
                        INSERT INTO extraction_pages (job_id, page_number, status, is_scanned, char_count, extracted_count, ocr_confidence, reason, error_message, batch_id, updated_at)
                        VALUES (?, ?, 'pending', ?, ?, 0, 0.0, '', '', '', ?)
                        """,
                        (job_id, int(pm["pageNumber"]), 1 if pm.get("isScanned") else 0, int(pm.get("charCount") or 0), now),
                    )

        status_info = self.get_extraction_job_status(job_id)
        remaining_nums = set(status_info["pendingPageNumbers"] + status_info["failedPageNumbers"])
        rem_metas = [pm for pm in pages_meta if int(pm["pageNumber"]) in remaining_nums]
        batches = self.build_adaptive_batches(rem_metas, batch_size=batch_size)
        self.log_processing_event(
            job_id=job_id,
            source_pdf=filename or "Uploaded_PYQ.pdf",
            stage="job_start",
            level="INFO",
            message=(
                f"Resumed extraction job {job_id} ({total_pages} pages, remaining={len(remaining_nums)})"
                if existing_job
                else f"Started extraction job {job_id} ({total_pages} pages, batch_size={batch_size}, auth={auth_status})"
            ),
            details={"totalPages": total_pages, "remainingPages": len(remaining_nums), "authenticityStatus": auth_status},
        )
        return {
            **status_info,
            "resumed": bool(existing_job),
            "sourceDocument": doc_record,
            "batches": batches,
            "pageMetadata": [{"pageNumber": pm["pageNumber"], "charCount": pm["charCount"], "isScanned": pm["isScanned"]} for pm in pages_meta],
        }

    def start_archive_extraction_jobs(
        self,
        *,
        filename: str,
        raw_bytes: bytes,
        board: str,
        exam_name: str,
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_code: str = "",
        set_number: str = "",
        paper_category: str = "",
        official_evidence_url: str = "",
        official_evidence_ref: str = "",
        batch_size: int = 4,
        resume: bool = True,
        skip_if_completed: bool = False,
    ) -> dict[str, Any]:
        """
        Safely expand an uploaded ZIP archive (up to 250 MB) and start/resume extraction jobs
        for every supported document inside it (PDF, image, text, DOCX, nested ZIPs).
        Each child job preserves the archive entry path as its source for evidence traceability.
        """
        expanded = expand_zip_archive(raw_bytes, archive_name=filename)
        skipped: list[dict[str, str]] = list(expanded["skipped"])
        archive_label = Path(str(filename or "archive.zip")).name or "archive.zip"
        documents_out: list[dict[str, Any]] = []
        for doc in expanded["documents"]:
            entry_path = str(doc.get("filename") or "")
            kind = str(doc.get("kind") or "unsupported")
            source_name = f"{archive_label}/{entry_path}" if entry_path else archive_label
            child_plain_text = ""
            if kind in ("text", "docx"):
                child_plain_text = derive_text_for_non_pdf(entry_path, doc.get("data") or b"")
                if not child_plain_text.strip():
                    skipped.append({"path": entry_path, "reason": "No extractable text found inside document."})
                    continue
            inferred_year, inferred_code = infer_year_and_set_code_from_path(entry_path)
            try:
                child_start = self.start_or_resume_extraction_job(
                    filename=source_name,
                    raw_bytes=doc.get("data") or b"",
                    plain_text=child_plain_text,
                    mime_type=str(doc.get("mimeType") or ""),
                    board=board,
                    exam_name=exam_name,
                    subject=subject,
                    exam_year=exam_year if exam_year is not None else inferred_year,
                    academic_session=academic_session,
                    paper_set_code=paper_set_code or inferred_code,
                    paper_code=paper_code if paper_set_code else "",
                    set_number=set_number if paper_set_code else "",
                    paper_category=paper_category,
                    official_evidence_url=official_evidence_url,
                    official_evidence_ref=official_evidence_ref,
                    batch_size=batch_size,
                    resume=resume,
                    skip_if_completed=skip_if_completed,
                )
            except Exception as exc:
                skipped.append({"path": entry_path, "reason": f"Could not start extraction job: {exc}"})
                continue
            documents_out.append(
                {
                    "entryPath": entry_path,
                    "filename": source_name,
                    "kind": kind,
                    "mimeType": str(doc.get("mimeType") or ""),
                    "sizeBytes": int(doc.get("sizeBytes") or 0),
                    "start": child_start,
                }
            )
        return {
            "archive": True,
            "archiveName": archive_label,
            "sizeBytes": int(expanded.get("sizeBytes") or len(raw_bytes or b"")),
            "stats": expanded.get("stats") or {},
            "skipped": skipped,
            "documents": documents_out,
        }

    def get_extraction_job_status(self, job_id: str) -> dict[str, Any]:
        """Compute exact verified page-level coverage; never reports 100% if any page is failed/pending/needs_review."""
        with self._connect() as conn:
            job = conn.execute("SELECT * FROM extraction_jobs WHERE job_id = ?", (job_id,)).fetchone()
            if not job:
                raise ValueError(f"Extraction job '{job_id}' not found.")
            rows = conn.execute(
                "SELECT * FROM extraction_pages WHERE job_id = ? ORDER BY page_number ASC",
                (job_id,),
            ).fetchall()

        total_pages = int(job["total_pages"] or len(rows))
        page_map = {int(r["page_number"]): r for r in rows}
        completed_pages = 0
        pending_pages: list[int] = []
        failed_pages: list[int] = []
        needs_review_pages: list[int] = []
        processing_pages: list[int] = []
        missing_pages: list[int] = []
        total_q = 0
        page_statuses: list[dict[str, Any]] = []

        for p_num in range(1, total_pages + 1):
            r = page_map.get(p_num)
            if r is None:
                missing_pages.append(p_num)
                pending_pages.append(p_num)
                page_statuses.append({"pageNumber": p_num, "status": "pending", "reason": "Missing page record"})
                continue
            st = str(r["status"] or "pending")
            total_q += int(r["extracted_count"] or 0)
            if st == "completed":
                completed_pages += 1
            elif st == "failed":
                failed_pages.append(p_num)
            elif st == "needs_review":
                needs_review_pages.append(p_num)
            elif st == "processing":
                processing_pages.append(p_num)
            else:
                pending_pages.append(p_num)
            page_statuses.append(
                {
                    "pageNumber": p_num,
                    "status": st,
                    "isScanned": bool(r["is_scanned"]),
                    "charCount": int(r["char_count"] or 0),
                    "extractedCount": int(r["extracted_count"] or 0),
                    "ocrConfidence": float(r["ocr_confidence"] or 0.0),
                    "reason": r["reason"] or "",
                    "errorMessage": r["error_message"] or "",
                    "batchId": r["batch_id"] or "",
                }
            )

        incomplete_total = len(pending_pages) + len(failed_pages) + len(needs_review_pages) + len(processing_pages)
        raw_pct = round((completed_pages / max(1, total_pages)) * 100.0, 1)
        # Never report 100% clean coverage if any page is failed, pending, processing, or needs_review
        if incomplete_total > 0 and raw_pct >= 100.0:
            raw_pct = 99.9

        processed_accounted = completed_pages + len(needs_review_pages) + len(failed_pages)
        return {
            "job": {
                "jobId": job["job_id"],
                "filename": job["filename"],
                "fileSha256": job["file_sha256"] or "",
                "board": job["board"] or "",
                "examName": job["exam_name"],
                "subject": job["subject"],
                "examYear": job["exam_year"],
                "academicSession": job["academic_session"] or "",
                "paperSetCode": job["paper_set_code"],
                "paperCode": (job["paper_code"] or "") if "paper_code" in job.keys() else "",
                "setNumber": (job["set_number"] or "") if "set_number" in job.keys() else "",
                "paperCategory": job["paper_category"],
                "authenticityStatus": (job["authenticity_status"] or AUTH_UNVERIFIED) if "authenticity_status" in job.keys() else AUTH_UNVERIFIED,
                "officialEvidence": json.loads(job["official_evidence_json"] or "{}") if ("official_evidence_json" in job.keys() and job["official_evidence_json"]) else {},
                "archivePdfPath": job["archive_pdf_path"],
                "totalPages": total_pages,
                "batchSize": int(job["batch_size"] or 4),
                "batchesCompleted": int(job["batches_completed"] or 0),
                "totalBatches": int(job["total_batches"] or 1),
                "status": job["status"],
                "lastError": job["last_error"] or "",
            },
            "coverage": {
                "totalPages": total_pages,
                "completedPages": completed_pages,
                "pendingPages": len(pending_pages),
                "failedPages": len(failed_pages),
                "needsReviewPages": len(needs_review_pages),
                "processingPages": len(processing_pages),
                "missingPages": missing_pages,
                "questionsExtracted": total_q,
                "coveragePercent": raw_pct,
                "processedAccountedPercent": round((processed_accounted / max(1, total_pages)) * 100.0, 1),
                "allPagesClean": incomplete_total == 0 and len(missing_pages) == 0,
            },
            "pendingPageNumbers": pending_pages,
            "failedPageNumbers": failed_pages,
            "needsReviewPageNumbers": needs_review_pages,
            "pageStatuses": page_statuses,
        }

    def list_extraction_jobs(self, *, exam_name: str = "", subject: str = "", limit: int = 12) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if exam_name:
            clauses.append("LOWER(exam_name) LIKE ?")
            params.append(f"%{exam_name.lower()}%")
        if subject:
            clauses.append("LOWER(subject) LIKE ?")
            params.append(f"%{subject.lower()}%")
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT job_id FROM extraction_jobs {where_sql} ORDER BY updated_at DESC LIMIT ?",
                [*params, max(1, min(limit, 50))],
            ).fetchall()
        out = []
        for r in rows:
            try:
                out.append(self.get_extraction_job_status(r["job_id"]))
            except Exception:
                pass
        return out

    def _attach_page_crops_shared(
        self,
        items_list: list[dict[str, Any]],
        p_img_bytes: bytes | None,
        source_filename: str,
        p_num: int = 1,
        *,
        preserve_svg: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Crop original diagrams, secondary OR figures, and graphical MCQ options cleanly from source PNGs.
        Detects overlapping multi-question bounding boxes and blank/missing bboxes when a diagram is needed,
        retaining a crisp original page-band crop and flagging for manual review instead of recreating with AI.
        """
        if not p_img_bytes or not items_list:
            return items_list

        page_ink_cache: bool | None = None

        def _page_has_ink() -> bool:
            nonlocal page_ink_cache
            if page_ink_cache is None:
                page_ink_cache = _png_nonwhite_ratio(p_img_bytes) >= 0.004
            return page_ink_cache

        seen_bboxes: list[tuple[int, str, tuple[float, float, float, float]]] = []
        total_qs = max(1, len(items_list))

        def _band_fallback_bbox(pos_idx: int) -> list[int]:
            band_h = max(320, int(920 / total_qs))
            y0 = max(15, min(975 - band_h, int((pos_idx / total_qs) * 860)))
            y1 = min(985, y0 + band_h)
            return [y0, 35, y1, 965]

        for idx_it, it in enumerate(items_list):
            qtag = str(it.get("originalQNo") or f"q{idx_it + 1}").strip()
            qtxt = str(it.get("questionText") or "")
            has_tbl = bool(str(it.get("tableMarkdown") or "").strip())
            needs_diag = bool(it.get("hasDiagramOrTable") or _QUESTION_NEEDS_DIAGRAM_RE.search(qtxt))
            bbox = it.get("diagramBBox")
            norm_b = _normalize_bbox_coords(bbox) if bbox else None

            if norm_b is not None:
                for prev_idx, prev_qtag, prev_b in seen_bboxes:
                    if prev_qtag != qtag and _bbox_iou(norm_b, prev_b) >= 0.70:
                        msg = "Colliding diagram bounding box across multiple questions on same page — verify correct figure association."
                        _append_review_flag(it, msg)
                        _append_review_flag(items_list[prev_idx], msg)
                seen_bboxes.append((idx_it, qtag, norm_b))

            cropped: bytes | None = None
            retained_fallback = False
            if norm_b is not None and not it.get("diagramImage"):
                cropped = crop_png_normalized(p_img_bytes, list(norm_b))
                if cropped and _png_nonwhite_ratio(cropped) < 0.001 and _page_has_ink():
                    fb_box = _band_fallback_bbox(idx_it)
                    fb_crop = crop_png_normalized(p_img_bytes, fb_box)
                    if fb_crop:
                        cropped = fb_crop
                        norm_b = tuple(fb_box)  # type: ignore[assignment]
                        it["diagramBBox"] = fb_box
                        retained_fallback = True
                        _append_review_flag(
                            it,
                            "Extracted diagram bbox hit an empty page area — retained original page crop for manual verification.",
                        )

            if cropped is None and not it.get("diagramImage") and needs_diag and not has_tbl:
                fb_box = _band_fallback_bbox(idx_it)
                fb_crop = crop_png_normalized(p_img_bytes, fb_box)
                if fb_crop:
                    cropped = fb_crop
                    norm_b = tuple(fb_box)  # type: ignore[assignment]
                    it["diagramBBox"] = fb_box
                    retained_fallback = True
                    _append_review_flag(
                        it,
                        "Diagram bounding box missing or invalid — retained original page crop for manual verification.",
                    )

            if cropped:
                it["diagramImage"] = f"data:image/png;base64,{base64.b64encode(cropped).decode('ascii')}"
                it["diagramAssetPath"] = self.save_diagram_crop_asset(
                    cropped,
                    source_filename,
                    p_num,
                    f"{qtag}_fb" if retained_fallback else f"{qtag}_main",
                )
                it["hasDiagramOrTable"] = True
                if not preserve_svg:
                    it["svgDiagram"] = ""
            elif it.get("diagramImage") and not preserve_svg:
                it["svgDiagram"] = ""

            sec_list = it.get("secondaryDiagrams")
            if isinstance(sec_list, list) and sec_list:
                enriched_sec = []
                for s_idx, sd in enumerate(sec_list):
                    s_bbox = sd.get("bbox") if isinstance(sd, dict) else (sd if isinstance(sd, (list, tuple)) else None)
                    s_obj = dict(sd) if isinstance(sd, dict) else {"label": f"Fig {s_idx + 2}", "bbox": s_bbox}
                    if s_bbox and not s_obj.get("image"):
                        scrop = crop_png_normalized(p_img_bytes, s_bbox)
                        if scrop:
                            s_obj["image"] = f"data:image/png;base64,{base64.b64encode(scrop).decode('ascii')}"
                            s_obj["assetPath"] = self.save_diagram_crop_asset(scrop, source_filename, p_num, f"{qtag}_sec{s_idx + 1}")
                            it["hasDiagramOrTable"] = True
                    enriched_sec.append(s_obj)
                it["secondaryDiagrams"] = enriched_sec

            opt_diags = it.get("optionDiagrams")
            if isinstance(opt_diags, list) and opt_diags:
                enriched_opts = []
                for o_idx, od in enumerate(opt_diags):
                    o_bbox = od.get("bbox") if isinstance(od, dict) else (od if isinstance(od, (list, tuple)) else None)
                    o_lbl = od.get("label") if isinstance(od, dict) else f"({chr(65 + (o_idx % 4))})"
                    o_obj = dict(od) if isinstance(od, dict) else {"label": o_lbl, "bbox": o_bbox}
                    if o_bbox and not o_obj.get("image"):
                        ocrop = crop_png_normalized(p_img_bytes, o_bbox)
                        if ocrop:
                            o_obj["image"] = f"data:image/png;base64,{base64.b64encode(ocrop).decode('ascii')}"
                            o_obj["assetPath"] = self.save_diagram_crop_asset(ocrop, source_filename, p_num, f"{qtag}_opt{o_idx + 1}")
                            it["hasDiagramOrTable"] = True
                    enriched_opts.append(o_obj)
                it["optionDiagrams"] = enriched_opts
        return items_list

    def process_extraction_batch(
        self,
        *,
        job_id: str,
        page_numbers: list[int],
        batch_id: str = "",
        rendered_pages: dict[int, bytes] | None = None,
        plain_text: str = "",
        approve_clean: bool = False,
        max_retries: int = 2,
        llm_batch_fn: Callable[[list[dict[str, Any]]], dict[str, Any]] | None = None,
        llm_page_fn: Callable[[str, bytes | None, str, str, int], dict[str, Any] | list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        """
        Process one page batch reliably with:
        - text vs scanned OCR dispatch
        - response completeness + truncation checking
        - recursive binary batch-splitting when truncated/incomplete
        - immediate SQLite checkpoint + duplicate-safe question commits.
        """
        status_snapshot = self.get_extraction_job_status(job_id)
        job = status_snapshot["job"]
        total_pages = int(job["totalPages"])
        req_pages = sorted({int(p) for p in page_numbers if 1 <= int(p) <= total_pages})
        if not req_pages:
            return status_snapshot

        bid = batch_id or f"b_{req_pages[0]}_{req_pages[-1]}"
        rendered_pages = dict(rendered_pages or {})

        raw_bytes: bytes | None = None
        if job.get("archivePdfPath"):
            arch_file = self.db_path.parent / str(job["archivePdfPath"])
            if arch_file.exists():
                raw_bytes = arch_file.read_bytes()

        job_filename = str(job.get("filename") or "")
        job_kind = resolve_document_kind(job_filename)
        is_pdf_bytes = bool(raw_bytes and (job_kind == "pdf" or raw_bytes[:5] == b"%PDF-"))
        reader = None
        if is_pdf_bytes and PdfReader is not None:
            try:
                reader = PdfReader(io.BytesIO(raw_bytes))
            except Exception:
                reader = None

        image_page_bytes: bytes | None = None
        image_mime = archive_mime_type(job_filename, "image/png") if job_kind == "image" else "image/png"
        if raw_bytes and job_kind == "image":
            image_page_bytes = raw_bytes
        doc_text_pages: list[str] = []
        if raw_bytes and job_kind in ("text", "docx"):
            derived_doc_text = derive_text_for_non_pdf(job_filename, raw_bytes)
            if derived_doc_text.strip():
                doc_text_pages = split_text_document_pages(derived_doc_text)

        now = time.time()
        with self._connect() as conn:
            for p_num in req_pages:
                conn.execute(
                    "UPDATE extraction_pages SET status = 'processing', batch_id = ?, updated_at = ? WHERE job_id = ? AND page_number = ?",
                    (bid, now, job_id, p_num),
                )

        def _read_page_text_and_visuals(p_num: int) -> tuple[str, bool]:
            if doc_text_pages and 1 <= p_num <= len(doc_text_pages):
                return doc_text_pages[p_num - 1].strip(), False
            if plain_text and p_num == 1 and not doc_text_pages:
                return plain_text.strip(), False
            if reader is not None and 1 <= p_num <= len(reader.pages):
                return self._extract_pdf_page_text_and_visuals(reader.pages[p_num - 1])
            return "", False

        def _attach_page_crops(items_list: list[dict[str, Any]], p_img_bytes: bytes | None, p_num: int = 1) -> list[dict[str, Any]]:
            return self._attach_page_crops_shared(items_list, p_img_bytes, job["filename"], p_num, preserve_svg=False)

        def _normalize_batch_result(res_obj: Any, expected_pages: list[int]) -> tuple[dict[int, list[dict[str, Any]]], dict[int, str], bool]:
            """Validate response completeness; return (questions_by_page, status_reasons_by_page, is_complete)."""
            if isinstance(res_obj, list):
                res_obj = {"questions": res_obj, "pageStatuses": [], "truncated": False}
            if not isinstance(res_obj, dict) or res_obj.get("truncated"):
                return {}, {}, False

            q_by_page: dict[int, list[dict[str, Any]]] = {p: [] for p in expected_pages}
            reason_by_page: dict[int, str] = {}

            raw_ps = res_obj.get("pageStatuses")
            if isinstance(raw_ps, list):
                for ps in raw_ps:
                    if isinstance(ps, dict) and ps.get("pageNumber") is not None:
                        try:
                            pn = int(ps["pageNumber"])
                            if pn in q_by_page and ps.get("reason"):
                                reason_by_page[pn] = str(ps["reason"]).strip()
                        except (TypeError, ValueError):
                            pass

            pages_arr = res_obj.get("pages")
            if isinstance(pages_arr, list) and pages_arr:
                for pg in pages_arr:
                    if not isinstance(pg, dict) or pg.get("pageNumber") is None:
                        continue
                    try:
                        pn = int(pg["pageNumber"])
                    except (TypeError, ValueError):
                        continue
                    if pn not in q_by_page:
                        continue
                    if pg.get("noQuestionsReason"):
                        reason_by_page[pn] = str(pg["noQuestionsReason"]).strip()
                    for q in (pg.get("questions") or []):
                        if isinstance(q, dict):
                            q_by_page[pn].append({**q, "pageNumber": pn, "pageRef": q.get("pageRef") or f"Page {pn}"})
                    if not q_by_page[pn] and pn not in reason_by_page:
                        reason_by_page[pn] = "Processed page (0 questions detected)"

            raw_qs = res_obj.get("questions")
            if isinstance(raw_qs, list):
                for q in raw_qs:
                    if not isinstance(q, dict):
                        continue
                    pn = q.get("pageNumber")
                    if pn is None and q.get("pageRef"):
                        m_p = re.search(r"(\d+)", str(q["pageRef"]))
                        if m_p:
                            pn = int(m_p.group(1))
                    if pn is None and len(expected_pages) == 1:
                        pn = expected_pages[0]
                    try:
                        pn_int = int(pn) if pn is not None else None
                    except (TypeError, ValueError):
                        pn_int = None
                    if pn_int in q_by_page:
                        q_by_page[pn_int].append({**q, "pageNumber": pn_int, "pageRef": q.get("pageRef") or f"Page {pn_int}"})

            # Strict completeness: if multi-page batch omitted a page (neither questions nor explicit pageStatus reason), reject batch as incomplete so it splits!
            if len(expected_pages) > 1:
                for p in expected_pages:
                    if not q_by_page[p] and p not in reason_by_page:
                        return q_by_page, reason_by_page, False
            return q_by_page, reason_by_page, True

        batch_questions: list[dict[str, Any]] = []
        page_outcomes: dict[int, dict[str, Any]] = {}

        def _execute_subbatch(sub_pages: list[int]) -> None:
            page_inputs = []
            has_scanned_in_sub = False
            for p_num in sub_pages:
                txt, has_vis = _read_page_text_and_visuals(p_num)
                is_scan = len(txt) < 80
                page_mime = "image/png"
                if job_kind == "image" and image_page_bytes and p_num == 1:
                    is_scan = True
                    has_vis = True
                    png = rendered_pages.get(p_num) or image_page_bytes
                    page_mime = image_mime or "image/png"
                elif doc_text_pages and txt:
                    is_scan = False
                    has_vis = False
                    png = rendered_pages.get(p_num)
                    page_mime = "image/png"
                else:
                    render_dpi = 280 if (is_scan or has_vis) else 240
                    png = rendered_pages.get(p_num) or (
                        render_pdf_page_png(raw_bytes, p_num, dpi=render_dpi) if (raw_bytes and reader is not None) else None
                    )
                if is_scan:
                    has_scanned_in_sub = True
                page_inputs.append(
                    {
                        "pageNumber": p_num,
                        "pageRef": f"Page {p_num}",
                        "text": txt,
                        "imageBytes": png,
                        "mimeType": page_mime,
                        "isScanned": is_scan,
                        "hasVisualElements": has_vis or is_scan,
                    }
                )

            last_err = ""
            parsed_q_map: dict[int, list[dict[str, Any]]] | None = None
            parsed_reasons: dict[int, str] = {}

            # Single-page vision mode OR multi-page batch call with configurable retries + split on truncation
            max_tries = max(1, min(int(max_retries or 2), 5))
            for attempt in range(max_tries):
                try:
                    if len(sub_pages) == 1 and llm_page_fn is not None and (page_inputs[0]["isScanned"] or page_inputs[0]["imageBytes"] is not None):
                        p0 = page_inputs[0]
                        raw_res = llm_page_fn(p0["text"], p0["imageBytes"], p0.get("mimeType") or "image/png", p0["pageRef"], p0["pageNumber"])
                    elif llm_batch_fn is not None:
                        raw_res = llm_batch_fn(page_inputs)
                    elif llm_page_fn is not None:
                        p0 = page_inputs[0]
                        raw_res = llm_page_fn(p0["text"], p0["imageBytes"], p0.get("mimeType") or "image/png", p0["pageRef"], p0["pageNumber"])
                    else:
                        # Deterministic fallback (no LLM key / offline test)
                        # For image-only jobs or empty text pages, skip deterministic text parsing
                        det_pages = []
                        for pi in page_inputs:
                            if job_kind == "image" and pi.get("imageBytes"):
                                det_pages.append({"pageNumber": pi["pageNumber"], "questions": [], "noQuestionsReason": "Image page requires vision extraction"})
                                continue
                            exs = fallback_extract_bilingual_page_text(pi["text"], pi["pageRef"])
                            det_pages.append(
                                {
                                    "pageNumber": pi["pageNumber"],
                                    "questions": exs,
                                    "noQuestionsReason": "" if exs else ("Blank / no text detected" if pi["isScanned"] else "No numbered questions detected on page"),
                                }
                            )
                        raw_res = {"pages": det_pages, "truncated": False}

                    q_map, r_map, is_complete = _normalize_batch_result(raw_res, sub_pages)
                    if not is_complete:
                        raise RuntimeError("Truncated or incomplete page batch response from extractor.")
                    parsed_q_map = q_map
                    parsed_reasons = r_map
                    break
                except Exception as exc:
                    last_err = str(exc)
                    is_trunc_or_timeout = any(
                        kw in last_err.lower() for kw in ("truncat", "max_tokens", "incomplete", "json", "timed out", "timeout")
                    )
                    self.log_processing_event(
                        job_id=job_id,
                        source_pdf=job.get("filename") or "",
                        stage="batch_retry" if attempt < max_tries - 1 else "batch_error",
                        level="WARNING",
                        message=f"Pages {sub_pages}: attempt {attempt + 1}/{max_tries} hit error: {last_err[:180]}",
                        details={"pages": sub_pages, "attempt": attempt + 1, "splitNext": bool(is_trunc_or_timeout and len(sub_pages) > 1)},
                    )
                    if is_trunc_or_timeout and len(sub_pages) > 1:
                        break  # Immediately split batch in half instead of retrying oversized payload!
                    if attempt < max_tries - 1:
                        time.sleep(1.0 * (attempt + 1))

            if parsed_q_map is None:
                if len(sub_pages) > 1:
                    mid = max(1, len(sub_pages) // 2)
                    self.log_processing_event(
                        job_id=job_id,
                        source_pdf=job.get("filename") or "",
                        stage="batch_split",
                        level="INFO",
                        message=f"Splitting oversized/incomplete batch {sub_pages} into {sub_pages[:mid]} and {sub_pages[mid:]}",
                    )
                    _execute_subbatch(sub_pages[:mid])
                    _execute_subbatch(sub_pages[mid:])
                    return
                p_only = sub_pages[0]
                self.log_processing_event(
                    job_id=job_id,
                    source_pdf=job.get("filename") or "",
                    stage="page_failed",
                    level="ERROR",
                    message=f"Page {p_only} failed after {max_tries} retry attempt(s): {last_err[:180]}",
                )
                page_outcomes[p_only] = {
                    "status": "failed",
                    "extractedCount": 0,
                    "ocrConfidence": 0.0,
                    "reason": "Extraction failed after retry",
                    "errorMessage": last_err[:400] or "Unknown batch extraction error",
                }
                return

            png_by_p = {pi["pageNumber"]: pi["imageBytes"] for pi in page_inputs}
            for p_num in sub_pages:
                raw_qs_for_p = parsed_q_map.get(p_num) or []
                _attach_page_crops(raw_qs_for_p, png_by_p.get(p_num), p_num)
                audited = [
                    audit_bilingual_english_only(
                        {
                            **it,
                            "pageRef": it.get("pageRef") or f"Page {p_num}",
                            "pageNumber": p_num,
                            "examName": job["examName"],
                            "subject": job["subject"],
                            "examYear": it.get("examYear") or job["examYear"],
                            "academicSession": it.get("academicSession") or "",
                            "paperSetCode": it.get("paperSetCode") or job["paperSetCode"],
                            "paperCategory": job["paperCategory"],
                            "sourcePdf": job["filename"],
                            "archivePdfPath": job["archivePdfPath"],
                        }
                    )
                    for it in raw_qs_for_p
                ]
                batch_questions.extend(audited)
                if not audited:
                    r_msg = parsed_reasons.get(p_num) or "No questions on page (instructions / cover / blank page)"
                    page_outcomes[p_num] = {
                        "status": "completed",
                        "extractedCount": 0,
                        "ocrConfidence": 1.0,
                        "reason": r_msg[:300],
                        "errorMessage": "",
                    }
                else:
                    any_rev = any(q.get("needsManualReview") for q in audited)
                    avg_c = round(sum(float(q.get("extractionConfidence") or 0.9) for q in audited) / len(audited), 3)
                    page_outcomes[p_num] = {
                        "status": "needs_review" if any_rev else "completed",
                        "extractedCount": len(audited),
                        "ocrConfidence": avg_c,
                        "reason": "Flagged for manual review (uncertain/mixed text)" if any_rev else f"Extracted {len(audited)} question(s)",
                        "errorMessage": "",
                    }

        _execute_subbatch(req_pages)

        deduped_batch = _deduplicate_paper_items(batch_questions)
        store_res = {"inserted": 0, "duplicatesOrVariationsLinked": 0, "flaggedForReview": 0}
        if deduped_batch:
            store_res = self.add_questions(
                deduped_batch,
                default_board=job.get("board") or job["examName"],
                default_exam=job["examName"],
                default_subject=job["subject"],
                default_session=job.get("academicSession") or "",
                default_source_pdf=job["filename"],
                default_paper_category=job.get("paperCategory") or "main_board",
                default_paper_code=job.get("paperCode") or "",
                default_set_number=job.get("setNumber") or "",
                default_doc_authenticity=job.get("authenticityStatus") or "",
                default_official_evidence=job.get("officialEvidence") or {},
                archive_pdf_path=job.get("archivePdfPath") or "",
                file_sha256=job.get("fileSha256") or "",
                source_kind="verified_pyq",
                auto_verify_clean=approve_clean,
            )

        t_done = time.time()
        with self._connect() as conn:
            for p_num, out in page_outcomes.items():
                conn.execute(
                    """
                    UPDATE extraction_pages
                    SET status = ?, extracted_count = ?, ocr_confidence = ?, reason = ?, error_message = ?, batch_id = ?, updated_at = ?
                    WHERE job_id = ? AND page_number = ?
                    """,
                    (
                        out["status"],
                        int(out["extractedCount"]),
                        float(out["ocrConfidence"]),
                        out["reason"],
                        out["errorMessage"],
                        bid,
                        t_done,
                        job_id,
                        p_num,
                    ),
                )
            counts_row = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN status = 'pending' OR status = 'processing' THEN 1 ELSE 0 END) AS rem_cnt,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS fail_cnt,
                    SUM(CASE WHEN status = 'needs_review' THEN 1 ELSE 0 END) AS rev_cnt
                FROM extraction_pages WHERE job_id = ?
                """,
                (job_id,),
            ).fetchone()
            rem_cnt = int(counts_row["rem_cnt"] or 0)
            fail_cnt = int(counts_row["fail_cnt"] or 0)
            rev_cnt = int(counts_row["rev_cnt"] or 0)
            if rem_cnt > 0:
                next_job_status = "running"
            elif fail_cnt > 0:
                next_job_status = "partial_failed"
            elif rev_cnt > 0:
                next_job_status = "completed_needs_review"
            else:
                next_job_status = "completed"

            last_err_msg = next((o["errorMessage"] for o in page_outcomes.values() if o["errorMessage"]), "")
            conn.execute(
                """
                UPDATE extraction_jobs
                SET batches_completed = batches_completed + 1, status = ?, last_error = CASE WHEN ? != '' THEN ? ELSE last_error END, updated_at = ?
                WHERE job_id = ?
                """,
                (next_job_status, last_err_msg, last_err_msg, t_done, job_id),
            )

        updated_status = self.get_extraction_job_status(job_id)
        self.log_processing_event(
            job_id=job_id,
            source_pdf=job.get("filename") or "",
            stage="batch_done",
            level="INFO" if next_job_status != "partial_failed" else "WARNING",
            message=f"Batch {bid} processed pages {req_pages}: +{store_res.get('inserted', 0)} inserted, job={next_job_status}",
            details={"pagesProcessed": req_pages, "inserted": store_res.get("inserted", 0), "coverage": updated_status["coverage"]["coveragePercent"]},
        )
        return {
            **updated_status,
            "batchResult": {
                "batchId": bid,
                "pagesProcessed": req_pages,
                "questionsExtractedInBatch": len(batch_questions),
                **store_res,
            },
        }

    def archive_source_document(self, filename: str, raw_bytes: bytes | None) -> tuple[str, str]:
        """Preserve original uploaded PDF/image bytes in a dedicated immutable archive directory."""
        if not raw_bytes:
            return "", ""
        sha = hashlib.sha256(raw_bytes).hexdigest()
        arch_dir = self.db_path.parent / "source_archives"
        arch_dir.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename or "upload.pdf").name)[:80] or "upload.pdf"
        dest = arch_dir / f"{sha[:12]}_{safe_name}"
        if dest.exists():
            # Verify existing archive wasn't truncated; never overwrite intact matching original
            try:
                existing_sha = hashlib.sha256(dest.read_bytes()).hexdigest()
                if existing_sha != sha:
                    dest = arch_dir / f"{sha[:16]}_{safe_name}"
            except OSError:
                pass
        if not dest.exists():
            dest.write_bytes(raw_bytes)
        return str(dest.relative_to(self.db_path.parent)), sha

    @staticmethod
    def _doc_key(exam_name: str, subject: str, source_pdf: str) -> str:
        return f"{exam_name.strip().lower()}::{subject.strip().lower()}::{source_pdf.strip()}"

    def _upsert_source_document(
        self,
        *,
        source_pdf: str,
        board: str,
        exam_name: str,
        subject: str,
        exam_year: int | None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_code: str = "",
        set_number: str = "",
        paper_category: str = "main_board",
        archive_pdf_path: str = "",
        file_sha256: str = "",
        authenticity_status: str = AUTH_UNVERIFIED,
        authenticity_reason: str = "",
        official_evidence: dict[str, Any] | None = None,
        total_pages: int = 1,
    ) -> dict[str, Any]:
        """Persist or refresh immutable source document provenance & authenticity metadata."""
        now = time.time()
        dk = self._doc_key(exam_name, subject, source_pdf)
        comb_set, p_code, s_num = parse_paper_code_and_set(paper_set_code, paper_code, set_number)
        ev_json = json.dumps(official_evidence or {}, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO source_documents (
                    doc_key, source_pdf, board, exam_name, subject, exam_year, academic_session,
                    paper_set_code, paper_code, set_number, paper_category, archive_pdf_path,
                    file_sha256, authenticity_status, authenticity_reason, official_evidence_json,
                    total_pages, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(doc_key) DO UPDATE SET
                    board = COALESCE(NULLIF(excluded.board, ''), source_documents.board),
                    exam_year = COALESCE(excluded.exam_year, source_documents.exam_year),
                    academic_session = COALESCE(NULLIF(excluded.academic_session, ''), source_documents.academic_session),
                    paper_set_code = COALESCE(NULLIF(excluded.paper_set_code, ''), source_documents.paper_set_code),
                    paper_code = COALESCE(NULLIF(excluded.paper_code, ''), source_documents.paper_code),
                    set_number = COALESCE(NULLIF(excluded.set_number, ''), source_documents.set_number),
                    paper_category = COALESCE(NULLIF(excluded.paper_category, ''), source_documents.paper_category),
                    archive_pdf_path = COALESCE(NULLIF(source_documents.archive_pdf_path, ''), excluded.archive_pdf_path),
                    file_sha256 = COALESCE(NULLIF(source_documents.file_sha256, ''), excluded.file_sha256),
                    authenticity_status = excluded.authenticity_status,
                    authenticity_reason = excluded.authenticity_reason,
                    official_evidence_json = excluded.official_evidence_json,
                    total_pages = MAX(source_documents.total_pages, excluded.total_pages),
                    updated_at = excluded.updated_at
                """,
                (
                    dk,
                    source_pdf,
                    board,
                    exam_name,
                    subject,
                    exam_year,
                    academic_session,
                    comb_set,
                    p_code,
                    s_num,
                    paper_category,
                    archive_pdf_path,
                    file_sha256,
                    authenticity_status,
                    authenticity_reason,
                    ev_json,
                    max(1, int(total_pages or 1)),
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM source_documents WHERE doc_key = ?", (dk,)).fetchone()
        return self._source_doc_to_dict(row)

    def _source_doc_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        ev = {}
        if row["official_evidence_json"]:
            try:
                parsed = json.loads(row["official_evidence_json"])
                if isinstance(parsed, dict):
                    ev = parsed
            except json.JSONDecodeError:
                ev = {}
        arch_path = str(row["archive_pdf_path"] or "").strip()
        sha_expected = str(row["file_sha256"] or "").strip()
        archive_intact = False
        if arch_path:
            full_p = Path(arch_path) if Path(arch_path).is_absolute() else (self.db_path.parent / arch_path)
            if full_p.is_file():
                if sha_expected:
                    try:
                        archive_intact = hashlib.sha256(full_p.read_bytes()).hexdigest() == sha_expected
                    except OSError:
                        archive_intact = False
                else:
                    archive_intact = True
        return {
            "docKey": row["doc_key"],
            "sourcePdf": row["source_pdf"],
            "board": row["board"] or "",
            "examName": row["exam_name"],
            "subject": row["subject"],
            "examYear": row["exam_year"],
            "academicSession": row["academic_session"] or "",
            "paperSetCode": row["paper_set_code"] or "",
            "paperCode": row["paper_code"] or "",
            "setNumber": row["set_number"] or "",
            "paperCategory": row["paper_category"] or "main_board",
            "archivePdfPath": arch_path,
            "fileSha256": sha_expected,
            "archiveIntact": archive_intact,
            "authenticityStatus": row["authenticity_status"] or AUTH_UNVERIFIED,
            "authenticityReason": row["authenticity_reason"] or "",
            "officialEvidence": ev,
            "totalPages": int(row["total_pages"] or 1),
            "createdAt": row["created_at"],
            "updatedAt": row["updated_at"],
        }

    def list_source_documents(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        authenticity_status: str = "",
    ) -> list[dict[str, Any]]:
        """List archived source documents and live archive integrity / authenticity status."""
        clauses: list[str] = []
        params: list[Any] = []
        if exam_name:
            clauses.append("LOWER(exam_name) LIKE ?")
            params.append(f"%{exam_name.lower()}%")
        if subject:
            clauses.append("LOWER(subject) LIKE ?")
            params.append(f"%{subject.lower()}%")
        if authenticity_status:
            clauses.append("authenticity_status = ?")
            params.append(authenticity_status)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM source_documents {where_sql} ORDER BY COALESCE(exam_year, 0) DESC, updated_at DESC",
                params,
            ).fetchall()
        return [self._source_doc_to_dict(r) for r in rows]

    def update_document_authenticity(
        self,
        *,
        source_pdf: str,
        exam_name: str = "",
        subject: str = "",
        paper_category: str | None = None,
        paper_code: str | None = None,
        set_number: str | None = None,
        paper_set_code: str | None = None,
        exam_year: int | None = None,
        official_source_url: str = "",
        official_ref: str = "",
        marking_scheme_url: str = "",
        requested_status: str = "",
        window_years: int = 15,
        end_year: int = 2026,
    ) -> dict[str, Any]:
        """
        Update document provenance & re-evaluate authenticity status strictly using verifiable rules.
        Refuses to promote a document to 'Officially verified' unless valid official authority proof exists.
        Propagates computed docAuthenticityStatus across matching questions in the bank.
        """
        with self._connect() as conn:
            clauses = ["source_pdf = ?"]
            params: list[Any] = [source_pdf]
            if exam_name:
                clauses.append("LOWER(exam_name) LIKE ?")
                params.append(f"%{exam_name.lower()}%")
            if subject:
                clauses.append("LOWER(subject) LIKE ?")
                params.append(f"%{subject.lower()}%")
            doc_row = conn.execute(
                f"SELECT * FROM source_documents WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC LIMIT 1",
                params,
            ).fetchone()
            q_sample = conn.execute(
                f"SELECT * FROM questions WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT 1",
                params,
            ).fetchone()

        if not doc_row and not q_sample:
            raise ValueError(f"Source document '{source_pdf}' not found.")

        eff_exam = str((doc_row["exam_name"] if doc_row else q_sample["exam_name"]) or exam_name).strip()
        eff_subj = str((doc_row["subject"] if doc_row else q_sample["subject"]) or subject).strip()
        eff_board = str((doc_row["board"] if doc_row else q_sample["board"]) or eff_exam).strip()
        eff_year = exam_year if exam_year is not None else (doc_row["exam_year"] if doc_row else q_sample["exam_year"])
        eff_cat = detect_paper_category(
            source_pdf,
            "",
            paper_category if paper_category is not None else ((doc_row["paper_category"] if doc_row else q_sample["paper_category"]) or "main_board"),
        )
        cur_comb = (doc_row["paper_set_code"] if doc_row else q_sample["paper_set_code"]) or ""
        cur_pcode = (doc_row["paper_code"] if doc_row else (q_sample["paper_code"] if "paper_code" in q_sample.keys() else "")) or ""
        cur_set = (doc_row["set_number"] if doc_row else (q_sample["set_number"] if "set_number" in q_sample.keys() else "")) or ""
        comb_set, eff_pcode, eff_set = parse_paper_code_and_set(
            paper_set_code if paper_set_code is not None else cur_comb,
            paper_code if paper_code is not None else cur_pcode,
            set_number if set_number is not None else cur_set,
        )
        arch_path = str((doc_row["archive_pdf_path"] if doc_row else q_sample["archive_pdf_path"]) or "").strip()
        sha_val = str((doc_row["file_sha256"] if doc_row else q_sample["file_sha256"]) or "").strip()

        prev_ev = {}
        raw_ev_json = (doc_row["official_evidence_json"] if doc_row else (q_sample["official_evidence_json"] if "official_evidence_json" in q_sample.keys() else "{}")) or "{}"
        try:
            prev_ev = json.loads(raw_ev_json) if raw_ev_json else {}
        except json.JSONDecodeError:
            prev_ev = {}
        off_ev = validate_official_evidence(
            official_url=official_source_url or prev_ev.get("officialSourceUrl") or "",
            official_ref=official_ref or prev_ev.get("officialRef") or "",
            marking_scheme_url=marking_scheme_url or prev_ev.get("markingSchemeUrl") or "",
        )

        auth_status, auth_reason = classify_document_authenticity(
            paper_category=eff_cat,
            archive_pdf_path=arch_path,
            file_sha256=sha_val,
            db_root_dir=self.db_path.parent,
            exam_year=eff_year,
            subject=eff_subj,
            paper_code=eff_pcode,
            set_number=eff_set,
            official_evidence=off_ev,
            explicit_status=requested_status,
            window_years=window_years,
            end_year=end_year,
        )

        doc_out = self._upsert_source_document(
            source_pdf=source_pdf,
            board=eff_board,
            exam_name=eff_exam,
            subject=eff_subj,
            exam_year=eff_year,
            paper_set_code=comb_set,
            paper_code=eff_pcode,
            set_number=eff_set,
            paper_category=eff_cat,
            archive_pdf_path=arch_path,
            file_sha256=sha_val,
            authenticity_status=auth_status,
            authenticity_reason=auth_reason,
            official_evidence=off_ev,
            total_pages=int(doc_row["total_pages"] if doc_row else 1),
        )
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE questions SET
                    paper_category = ?,
                    exam_year = COALESCE(?, exam_year),
                    paper_set_code = CASE WHEN ? != '' THEN ? ELSE paper_set_code END,
                    paper_code = CASE WHEN ? != '' THEN ? ELSE paper_code END,
                    set_number = CASE WHEN ? != '' THEN ? ELSE set_number END,
                    doc_authenticity_status = ?,
                    official_evidence_json = ?
                WHERE source_pdf = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ?
                """,
                (
                    eff_cat,
                    eff_year,
                    comb_set,
                    comb_set,
                    eff_pcode,
                    eff_pcode,
                    eff_set,
                    eff_set,
                    auth_status,
                    json.dumps(off_ev, ensure_ascii=False),
                    source_pdf,
                    eff_exam.lower(),
                    eff_subj.lower(),
                ),
            )
        return {
            "sourceDocument": doc_out,
            "authenticityStatus": auth_status,
            "authenticityReason": auth_reason,
            "officialEvidence": off_ev,
            "deniedOfficialPromotion": requested_status == AUTH_OFFICIALLY_VERIFIED and auth_status != AUTH_OFFICIALLY_VERIFIED,
        }

    def get_question_traceability(self, question_id: int) -> dict[str, Any] | None:
        """Return full source traceability record including intact PDF archive status and raw vs corrected text."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (int(question_id),)).fetchone()
            if not row:
                return None
            q = self._row_to_dict(row)
            doc_row = conn.execute(
                "SELECT * FROM source_documents WHERE doc_key = ?",
                (self._doc_key(q["examName"], q["subject"], q["sourcePdf"]),),
            ).fetchone()
        doc_info = self._source_doc_to_dict(doc_row) if doc_row else None
        return {
            "questionId": q["id"],
            "sourcePdf": q["sourcePdf"],
            "examYear": q["examYear"],
            "subject": q["subject"],
            "paperCode": q["paperCode"],
            "setNumber": q["setNumber"],
            "paperSetCode": q["paperSetCode"],
            "pageNumber": q["pageNumber"],
            "pageRef": q["pageRef"],
            "originalQNo": q["originalQNo"],
            "marks": q["marks"],
            "chapter": q["chapter"],
            "topic": q["topic"],
            "sourceBBox": q["sourceBBox"],
            "sourceLocation": q["sourceLocation"],
            "diagramReference": {
                "hasDiagramOrTable": q["hasDiagramOrTable"],
                "diagramAssetPath": q["diagramAssetPath"],
                "diagramBBox": q["diagramBBox"],
                "diagramDescription": q["diagramDescription"],
                "secondaryDiagramsCount": len(q["secondaryDiagrams"]),
            },
            "verificationStatus": q["verificationStatus"],
            "autoVerifyStatus": q["autoVerifyStatus"],
            "docAuthenticityStatus": q["docAuthenticityStatus"],
            "rawExtractedText": q["rawExtractedText"],
            "questionText": q["questionText"],
            "wasTextCorrected": q["wasTextCorrected"],
            "sourceDocument": doc_info,
        }

    def list_questions(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        chapter: str = "",
        source_kind: str = "",
        verification_status: str = "",
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if exam_name:
            clauses.append("LOWER(exam_name) LIKE ?")
            params.append(f"%{exam_name.lower()}%")
        if subject:
            clauses.append("LOWER(subject) LIKE ?")
            params.append(f"%{subject.lower()}%")
        if chapter:
            clauses.append("LOWER(chapter) LIKE ?")
            params.append(f"%{chapter.lower()}%")
        if source_kind:
            clauses.append("source_kind = ?")
            params.append(source_kind)
        if verification_status:
            clauses.append("verification_status = ?")
            params.append(verification_status)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM questions {where_sql} ORDER BY COALESCE(exam_year, 0) DESC, id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 2000)))
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def update_question_review(
        self,
        question_id: int,
        *,
        verification_status: str | None = None,
        question_text: str | None = None,
        verified_answer: str | None = None,
        solution_text: str | None = None,
        chapter: str | None = None,
        topic: str | None = None,
        marks: float | None = None,
        exam_year: int | None = None,
        paper_set_code: str | None = None,
        original_q_no: str | None = None,
        review_reason: str | None = None,
        options: list[str] | None = None,
        diagram_image: str | None = None,
        svg_diagram: str | None = None,
        diagram_description: str | None = None,
        has_diagram_or_table: bool | None = None,
        needs_manual_review: bool | None = None,
    ) -> dict[str, Any] | None:
        """Manually review, edit, approve, or flag an extracted historical question."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (int(question_id),)).fetchone()
            if not row:
                return None

            new_q_text = row["question_text"] if question_text is None else str(question_text).strip()
            new_ans = row["verified_answer"] if verified_answer is None else str(verified_answer).strip()
            new_sol = row["solution_text"] if solution_text is None else str(solution_text).strip()

            # Block silent approval if Hindi still remains inside edited question/answer text!
            if verification_status == "verified" and (
                contains_hindi_text(new_q_text) or contains_hindi_text(new_ans) or contains_hindi_text(new_sol)
            ):
                verification_status = "flagged_uncertain"
                review_reason = (review_reason or "") + " Cannot mark verified while Devanagari Hindi text remains."

            new_status = verification_status or row["verification_status"] or "pending_review"
            if needs_manual_review is not None:
                needs_rev = 1 if needs_manual_review else 0
            else:
                needs_rev = 1 if new_status == "flagged_uncertain" else (0 if new_status == "verified" else row["needs_manual_review"])
            fp = compute_fingerprint(new_q_text)
            sig = compute_structural_signature(new_q_text)
            new_opts_json = row["options_json"] if options is None else json.dumps(options, ensure_ascii=False)
            new_diag_img = row["diagram_image"] if diagram_image is None else str(diagram_image)[:450000]
            new_svg = row["svg_diagram"] if svg_diagram is None else str(svg_diagram)[:30000]
            new_diag_desc = row["diagram_description"] if diagram_description is None else str(diagram_description)[:600]
            new_has_diag = row["has_diagram_or_table"] if has_diagram_or_table is None else (1 if has_diagram_or_table else 0)

            new_comb_set, new_pcode, new_set_num = parse_paper_code_and_set(
                row["paper_set_code"] if paper_set_code is None else paper_set_code.strip(),
                row["paper_code"] if "paper_code" in row.keys() else "",
                row["set_number"] if "set_number" in row.keys() else "",
            )

            conn.execute(
                """
                UPDATE questions SET
                    question_text = ?, verified_answer = ?, solution_text = ?,
                    chapter = ?, topic = ?, marks = ?, exam_year = ?,
                    paper_set_code = ?, paper_code = ?, set_number = ?, original_q_no = ?, verification_status = ?,
                    needs_manual_review = ?, review_reason = ?,
                    options_json = ?, diagram_image = ?, svg_diagram = ?,
                    diagram_description = ?, has_diagram_or_table = ?,
                    fingerprint = ?, archetype_sig = ?,
                    language_audit = ?
                WHERE id = ?
                """,
                (
                    new_q_text,
                    new_ans,
                    new_sol,
                    row["chapter"] if chapter is None else chapter.strip(),
                    row["topic"] if topic is None else topic.strip(),
                    row["marks"] if marks is None else float(marks),
                    row["exam_year"] if exam_year is None else int(exam_year),
                    new_comb_set,
                    new_pcode,
                    new_set_num,
                    row["original_q_no"] if original_q_no is None else original_q_no.strip(),
                    new_status,
                    needs_rev,
                    row["review_reason"] if review_reason is None else review_reason.strip(),
                    new_opts_json,
                    new_diag_img,
                    new_svg,
                    new_diag_desc,
                    new_has_diag,
                    fp,
                    sig,
                    "flagged_hindi_mixed" if contains_hindi_text(new_q_text) else "english_only",
                    int(question_id),
                ),
            )
            if verification_status is not None and new_status == "verified":
                manual_report = {
                    "status": "Verified",
                    "issues": [],
                    "checksRun": ["manual_review_edit"],
                    "note": "Manually corrected and verified by reviewer.",
                    "verifiedAt": round(time.time(), 3),
                }
                conn.execute(
                    "UPDATE questions SET auto_verify_status = 'Verified', auto_verify_report_json = ?, review_reason = '' WHERE id = ?",
                    (json.dumps(manual_report, ensure_ascii=False), int(question_id)),
                )
            updated = conn.execute("SELECT * FROM questions WHERE id = ?", (int(question_id),)).fetchone()
        return self._row_to_dict(updated) if updated else None

    def verify_and_fix_questions(
        self,
        *,
        sources: list[str] | None = None,
        exam_name: str = "",
        subject: str = "",
        auto_verify_clean: bool = True,
    ) -> dict[str, Any]:
        """
        Deterministic post-extraction double-check for extracted historical questions.
        Safely cleans math/control characters and isolated Hindi lines, flags unresolved issues
        (missing MCQ options, missing diagrams, inline Hindi, unreadable text, low confidence),
        and promotes clean items to verified. Never fabricates missing content.
        """
        source_list = [str(s).strip() for s in (sources or []) if str(s).strip()]
        clauses: list[str] = []
        params: list[Any] = []
        if source_list:
            placeholders = ",".join("?" for _ in source_list)
            clauses.append(f"source_pdf IN ({placeholders})")
            params.extend(source_list)
        if exam_name:
            clauses.append("LOWER(exam_name) = ?")
            params.append(exam_name.lower())
        if subject:
            clauses.append("LOWER(subject) = ?")
            params.append(subject.lower())
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM questions {where_sql} ORDER BY id ASC",
                tuple(params),
            ).fetchall()

        results: list[dict[str, Any]] = []
        per_source: dict[str, dict[str, Any]] = {
            src: {"sourcePdf": src, "checkedCount": 0, "correctedCount": 0, "verifiedCount": 0, "flaggedCount": 0}
            for src in source_list
        }
        corrected_count = 0
        verified_count = 0
        flagged_count = 0
        flag_re = re.compile(
            r"\\(?:frac|dfrac|tfrac|cfrac|sqrt|times|theta|alpha|beta|circ|vec|hat|mathbb)\b"
        )
        ctrl_re = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd]")

        with self._connect() as conn:
            for row in rows:
                rec = self._row_to_dict(row)
                qid = int(rec["id"])
                src = str(rec.get("sourcePdf") or "").strip()
                old_text = str(rec.get("questionText") or "")
                old_opts = list(rec.get("options") or [])
                old_ans = str(rec.get("verifiedAnswer") or "")
                old_sol = str(rec.get("solutionText") or "")

                # Safe deterministic cleanup (no content invention)
                clean_text = normalize_math_text(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", old_text)).strip()
                clean_opts = [
                    normalize_math_text(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(o))).strip()
                    for o in old_opts
                ]
                clean_opts = [o for o in clean_opts if o]
                clean_ans = normalize_math_text(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", old_ans)).strip()
                clean_sol = normalize_math_text(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", old_sol)).strip()

                audited = audit_bilingual_english_only(
                    {
                        "questionText": clean_text,
                        "options": clean_opts,
                        "verifiedAnswer": clean_ans,
                        "solutionText": clean_sol,
                        "extractionConfidence": rec.get("extractionConfidence", 1.0),
                        "englishMissingOrUnreadable": "[ENGLISH TEXT MISSING" in clean_text.upper(),
                    }
                )
                new_text = str(audited.get("questionText") or "").strip()
                new_opts = list(audited.get("options") or [])
                new_ans = str(audited.get("verifiedAnswer") or "").strip()
                new_sol = str(audited.get("solutionText") or "").strip()

                issues: list[str] = []
                for part in str(audited.get("reviewReason") or "").split("|"):
                    p = part.strip()
                    if p and p not in issues:
                        issues.append(p)

                if ctrl_re.search(new_text) or any(ctrl_re.search(str(o)) for o in new_opts) or ctrl_re.search(new_ans) or ctrl_re.search(new_sol):
                    msg = "Corrupted control character or replacement glyph (U+FFFD) remains — manual correction required."
                    if msg not in issues:
                        issues.append(msg)
                if flag_re.search(new_text):
                    msg = "Unnormalized raw LaTeX command remains in question text — manual correction required."
                    if msg not in issues:
                        issues.append(msg)

                qtype = str(rec.get("questionType") or "").strip()
                looks_mcq = qtype in ("MCQ", "Assertion-Reason") or bool(re.search(r"\([A-D]\)|\b[A-D][.)]\s", new_text))
                if looks_mcq:
                    nonempty_opts = [o for o in new_opts if str(o).strip()]
                    if len(nonempty_opts) < 4:
                        msg = f"MCQ options incomplete ({len(nonempty_opts)}/4 found) — edit manually or use Fix Now (AI)."
                        if msg not in issues:
                            issues.append(msg)
                    elif any(not str(o).strip() for o in new_opts):
                        msg = "One or more MCQ options are blank — edit manually."
                        if msg not in issues:
                            issues.append(msg)

                has_visual = bool(
                    rec.get("diagramImage")
                    or rec.get("diagramAssetPath")
                    or rec.get("svgDiagram")
                    or rec.get("tableMarkdown")
                    or rec.get("secondaryDiagrams")
                    or rec.get("optionDiagrams")
                )
                needs_visual = bool(rec.get("hasDiagramOrTable")) or bool(_QUESTION_NEEDS_DIAGRAM_RE.search(new_text))
                if needs_visual and not has_visual:
                    msg = "Diagram/table required by question but visual asset is missing — edit manually or use Fix Now (AI)."
                    if msg not in issues:
                        issues.append(msg)

                was_flagged = str(rec.get("verificationStatus") or "") == "flagged_uncertain"
                safe_changed = (
                    new_text != old_text
                    or new_opts != old_opts
                    or new_ans != old_ans
                    or new_sol != old_sol
                )
                if issues:
                    new_status = "flagged_uncertain"
                    needs_rev = 1
                    auto_status = "Uncertain"
                    reason = " | ".join(issues)
                else:
                    new_status = "verified" if auto_verify_clean else ("pending_review" if was_flagged else str(rec.get("verificationStatus") or "pending_review"))
                    needs_rev = 0
                    auto_status = "Verified"
                    reason = ""
                if safe_changed:
                    corrected_count += 1
                if new_status == "verified":
                    verified_count += 1
                if issues:
                    flagged_count += 1
                report = {
                    "status": auto_status,
                    "issues": [{"category": "deterministic_post_check", "severity": "uncertain", "message": m} for m in issues],
                    "checksRun": [
                        "english_only_audit",
                        "math_normalization",
                        "mcq_options_completeness",
                        "diagram_asset_presence",
                        "confidence_check",
                    ],
                    "verifiedAt": round(time.time(), 3),
                    "stage": "deterministic_post_extraction_check",
                }
                conn.execute(
                    """
                    UPDATE questions SET
                        question_text = ?, options_json = ?, verified_answer = ?, solution_text = ?,
                        verification_status = ?, needs_manual_review = ?, review_reason = ?,
                        language_audit = ?, fingerprint = ?, archetype_sig = ?,
                        auto_verify_status = ?, auto_verify_report_json = ?
                    WHERE id = ?
                    """,
                    (
                        new_text,
                        json.dumps(new_opts, ensure_ascii=False),
                        new_ans,
                        new_sol,
                        new_status,
                        needs_rev,
                        reason[:500],
                        "flagged_hindi_mixed" if contains_hindi_text(new_text) else "english_only",
                        compute_fingerprint(new_text),
                        compute_structural_signature(new_text),
                        auto_status,
                        json.dumps(report, ensure_ascii=False),
                        qid,
                    ),
                )
                results.append(
                    {
                        "id": qid,
                        "sourcePdf": src,
                        "originalQNo": rec.get("originalQNo") or "",
                        "pageNumber": rec.get("pageNumber") or 1,
                        "issues": issues,
                        "corrected": safe_changed,
                        "status": new_status,
                    }
                )
                bucket = per_source.setdefault(
                    src,
                    {"sourcePdf": src, "checkedCount": 0, "correctedCount": 0, "verifiedCount": 0, "flaggedCount": 0},
                )
                bucket["checkedCount"] += 1
                if safe_changed:
                    bucket["correctedCount"] += 1
                if new_status == "verified":
                    bucket["verifiedCount"] += 1
                if issues:
                    bucket["flaggedCount"] += 1

        return {
            "checkedCount": len(results),
            "correctedCount": corrected_count,
            "verifiedCount": verified_count,
            "flaggedCount": flagged_count,
            "perSource": [per_source[src] for src in source_list] if source_list else list(per_source.values()),
            "results": results,
        }

    def repair_flagged_questions(
        self,
        *,
        question_ids: list[int] | None = None,
        exam_name: str = "",
        subject: str = "",
        source_pdf: str = "",
        repair_note: str = "",
        auto_verify: bool = False,
        llm_repair_fn: Any = None,
    ) -> dict[str, Any]:
        """Re-extract and repair flagged questions (re-cropping diagrams from archived PDF page PNGs & cleaning text)."""
        targets: list[dict[str, Any]] = []
        with self._connect() as conn:
            if question_ids:
                placeholders = ",".join("?" for _ in question_ids)
                rows = conn.execute(f"SELECT * FROM questions WHERE id IN ({placeholders})", tuple(int(x) for x in question_ids)).fetchall()
            else:
                clauses = ["verification_status = 'flagged_uncertain'"]
                params: list[Any] = []
                if exam_name:
                    clauses.append("LOWER(exam_name) = ?")
                    params.append(exam_name.lower())
                if subject:
                    clauses.append("LOWER(subject) = ?")
                    params.append(subject.lower())
                if source_pdf:
                    clauses.append("source_pdf = ?")
                    params.append(source_pdf)
                rows = conn.execute(f"SELECT * FROM questions WHERE {' AND '.join(clauses)} ORDER BY id ASC", tuple(params)).fetchall()
            targets = [self._row_to_dict(r) for r in rows]

        repaired_items: list[dict[str, Any]] = []
        skipped_ids: list[int] = []
        for rec in targets:
            m_pg = re.search(r"\d+", str(rec.get("pageRef") or ""))
            pno = int(m_pg.group(0)) if m_pg else 1
            page_png = self.get_archived_pdf_page_image(
                source_pdf=rec.get("sourcePdf") or "",
                page_num=pno,
                exam_name=rec.get("examName") or "",
                subject=rec.get("subject") or "",
                dpi=300,
            )
            repaired_raw: dict[str, Any] = {}
            if callable(llm_repair_fn):
                repaired_raw = llm_repair_fn(rec, page_png, repair_note) or {}
            merged = {**rec, **repaired_raw}
            clean = audit_bilingual_english_only(merged)

            new_diag_img = rec.get("diagramImage") or ""
            bbox = repaired_raw.get("diagramBBox") or repaired_raw.get("diagram_bbox")
            cropped_ok = False
            if page_png and isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                cropped = crop_png_normalized(page_png, bbox)
                if cropped:
                    new_diag_img = f"data:image/png;base64,{base64.b64encode(cropped).decode('ascii')}"
                    self.save_diagram_crop_asset(cropped, rec.get("sourcePdf") or "repair.pdf", pno, f"{rec.get('originalQNo') or rec.get('id')}_rep")
                    cropped_ok = True
            elif isinstance(repaired_raw.get("diagramImage"), str) and repaired_raw["diagramImage"].startswith("data:image/"):
                new_diag_img = repaired_raw["diagramImage"]

            svg_raw = str(repaired_raw.get("svgDiagram") if repaired_raw.get("svgDiagram") is not None else (rec.get("svgDiagram") or "")).strip()
            diag_desc = str(repaired_raw.get("diagramDescription") if repaired_raw.get("diagramDescription") is not None else (rec.get("diagramDescription") or "")).strip()
            needs_diag = bool(new_diag_img or (svg_raw and "<svg" in svg_raw.lower()) or merged.get("hasDiagramOrTable") or _QUESTION_NEEDS_DIAGRAM_RE.search(str(clean.get("questionText") or "")))
            if needs_diag and not new_diag_img and page_png:
                # Retain original page crop rather than recreating or leaving diagram blank
                fb_crop = crop_png_normalized(page_png, [80, 35, 860, 965]) or page_png
                if fb_crop:
                    new_diag_img = f"data:image/png;base64,{base64.b64encode(fb_crop).decode('ascii')}"
                    self.save_diagram_crop_asset(fb_crop, rec.get("sourcePdf") or "repair.pdf", pno, f"{rec.get('originalQNo') or rec.get('id')}_fb")
                    _append_review_flag(clean, "Diagram crop bbox unavailable during repair — retained original page crop for manual verification.")
            elif not cropped_ok and not new_diag_img and needs_diag:
                _append_review_flag(clean, "Original diagram crop unavailable — needs manual verification.")
            has_diag = bool(new_diag_img or (svg_raw and "<svg" in svg_raw.lower()) or needs_diag)
            still_flagged = bool(clean.get("needsManualReview"))
            next_status = "flagged_uncertain" if still_flagged else ("verified" if auto_verify else "pending_review")

            upd = self.update_question_review(
                int(rec["id"]),
                verification_status=next_status,
                question_text=clean.get("questionText"),
                verified_answer=clean.get("verifiedAnswer"),
                solution_text=clean.get("solutionText"),
                chapter=clean.get("chapter"),
                topic=clean.get("topic"),
                marks=clean.get("marks"),
                options=clean.get("options"),
                diagram_image=new_diag_img,
                svg_diagram=svg_raw,
                diagram_description=diag_desc,
                has_diagram_or_table=has_diag,
                needs_manual_review=still_flagged,
                review_reason="" if not still_flagged else (clean.get("reviewReason") or "Needs manual check after repair"),
            )
            if upd:
                repaired_items.append(upd)
            else:
                skipped_ids.append(int(rec["id"]))

        return {
            "repairedCount": len(repaired_items),
            "skippedCount": len(skipped_ids),
            "repaired": repaired_items,
            "skippedIds": skipped_ids,
        }

    def verify_all_pending(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        source_pdf: str = "",
    ) -> dict[str, int]:
        """Promote all clean pending_review records (zero Devanagari, zero manual-review flag) to verified."""
        clauses = ["verification_status = 'pending_review'", "COALESCE(needs_manual_review, 0) = 0", "COALESCE(language_audit, 'english_only') != 'flagged_hindi_mixed'"]
        params: list[Any] = []
        if exam_name:
            clauses.append("LOWER(exam_name) = ?")
            params.append(exam_name.lower())
        if subject:
            clauses.append("LOWER(subject) = ?")
            params.append(subject.lower())
        if source_pdf:
            clauses.append("source_pdf = ?")
            params.append(source_pdf)
        with self._connect() as conn:
            cur = conn.execute(
                f"UPDATE questions SET verification_status = 'verified' WHERE {' AND '.join(clauses)}",
                tuple(params),
            )
            verified_count = int(cur.rowcount or 0)
        return {"verifiedCount": verified_count}

    def save_diagram_crop_asset(self, img_bytes: bytes, source_pdf: str, page_num: int, tag: str) -> str:
        """Persist content-addressed deduplicated diagram/table/option PNG inside source_archives/crops."""
        if not img_bytes:
            return ""
        crops_dir = self.db_path.parent / "source_archives" / "crops"
        crops_dir.mkdir(parents=True, exist_ok=True)
        # Content-hash full image bytes so identical diagram crops never write duplicate files to disk
        digest = hashlib.sha256(img_bytes).hexdigest()[:16]
        safe_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", str(tag or "fig")).strip("_")[:24] or "fig"
        fname = f"{digest}_p{max(1, int(page_num or 1))}_{safe_tag}.png"
        out_path = crops_dir / fname
        try:
            if not out_path.exists():
                out_path.write_bytes(img_bytes)
            return f"source_archives/crops/{fname}"
        except OSError:
            return ""

    def log_processing_event(
        self,
        *,
        job_id: str = "",
        source_pdf: str = "",
        stage: str = "extract",
        level: str = "INFO",
        message: str = "",
        details: dict[str, Any] | None = None,
    ) -> int:
        """Record a persistent processing / retry / verification log entry in SQLite."""
        now = time.time()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO processing_logs (job_id, source_pdf, stage, level, message, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(job_id or "")[:80],
                    str(source_pdf or "")[:160],
                    str(stage or "extract")[:40],
                    str(level or "INFO").upper()[:16],
                    str(message or "")[:600],
                    json.dumps(details or {}, ensure_ascii=False)[:4000],
                    now,
                ),
            )
            return int(cur.lastrowid or 0)

    def get_processing_logs(
        self,
        *,
        job_id: str = "",
        source_pdf: str = "",
        level: str = "",
        limit: int = 80,
    ) -> list[dict[str, Any]]:
        """Retrieve recent persistent processing logs."""
        clauses: list[str] = []
        params: list[Any] = []
        if job_id:
            clauses.append("job_id = ?")
            params.append(job_id)
        if source_pdf:
            clauses.append("source_pdf = ?")
            params.append(source_pdf)
        if level:
            clauses.append("UPPER(level) = ?")
            params.append(level.upper())
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM processing_logs {where_sql} ORDER BY id DESC LIMIT ?",
                [*params, max(1, min(int(limit or 80), 300))],
            ).fetchall()
        out = []
        for r in rows:
            try:
                det = json.loads(r["details_json"] or "{}")
            except json.JSONDecodeError:
                det = {}
            out.append(
                {
                    "id": r["id"],
                    "jobId": r["job_id"] or "",
                    "sourcePdf": r["source_pdf"] or "",
                    "stage": r["stage"] or "",
                    "level": r["level"] or "INFO",
                    "message": r["message"] or "",
                    "details": det,
                    "createdAt": r["created_at"],
                }
            )
        return out

    def get_cached_api_response(self, cache_key: str) -> dict[str, Any] | None:
        """Retrieve a non-expired cached API JSON response by SHA-256 cache_key."""
        if not cache_key:
            return None
        now = time.time()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT response_json, model_name, expires_at FROM api_response_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
            if not row:
                return None
            if float(row["expires_at"] or 0) < now:
                conn.execute("DELETE FROM api_response_cache WHERE cache_key = ?", (cache_key,))
                return None
            conn.execute(
                "UPDATE api_response_cache SET hit_count = hit_count + 1 WHERE cache_key = ?",
                (cache_key,),
            )
        try:
            return {"response": json.loads(row["response_json"]), "modelName": row["model_name"] or ""}
        except json.JSONDecodeError:
            return None

    def set_cached_api_response(
        self,
        cache_key: str,
        response_obj: Any,
        *,
        cache_kind: str = "nemotron",
        model_name: str = "",
        ttl_seconds: int = 86400,
    ) -> None:
        """Persist a deterministic API response in SQLite cache to avoid redundant API calls."""
        if not cache_key or response_obj is None:
            return
        now = time.time()
        exp = now + max(60, int(ttl_seconds or 86400))
        ser = json.dumps(response_obj, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO api_response_cache (cache_key, cache_kind, model_name, response_json, hit_count, created_at, expires_at)
                VALUES (?, ?, ?, ?, 0, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    response_json = excluded.response_json,
                    model_name = excluded.model_name,
                    expires_at = excluded.expires_at
                """,
                (cache_key, cache_kind, model_name, ser, now, exp),
            )
            cnt_row = conn.execute("SELECT COUNT(*) AS cnt FROM api_response_cache").fetchone()
            if cnt_row and int(cnt_row["cnt"]) > 500:
                conn.execute("DELETE FROM api_response_cache WHERE expires_at < ?", (now,))

    def get_cache_stats(self) -> dict[str, Any]:
        now = time.time()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_entries,
                    SUM(CASE WHEN expires_at >= ? THEN 1 ELSE 0 END) AS active_entries,
                    COALESCE(SUM(hit_count), 0) AS total_hits
                FROM api_response_cache
                """,
                (now,),
            ).fetchone()
        return {
            "totalEntries": int(row["total_entries"] or 0) if row else 0,
            "activeEntries": int(row["active_entries"] or 0) if row else 0,
            "totalHits": int(row["total_hits"] or 0) if row else 0,
        }

    def check_database_integrity(self) -> dict[str, Any]:
        """Run SQLite quick_check + WAL & table statistics."""
        db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
        with self._connect() as conn:
            qchk = conn.execute("PRAGMA quick_check").fetchone()
            jmode = conn.execute("PRAGMA journal_mode").fetchone()
            counts = {}
            for tbl in ("questions", "source_documents", "extraction_jobs", "extraction_pages", "pdf_verification_runs", "processing_logs", "api_response_cache"):
                try:
                    c = conn.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}").fetchone()
                    counts[tbl] = int(c["cnt"] or 0) if c else 0
                except Exception:
                    counts[tbl] = 0
        chk_str = str(qchk[0] if qchk else "unknown")
        return {
            "ok": chk_str.lower() == "ok",
            "quickCheck": chk_str,
            "journalMode": str(jmode[0] if jmode else ""),
            "dbSizeBytes": int(db_size),
            "tableCounts": counts,
        }

    def get_quality_dashboard(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        window_years: int = 15,
        end_year: int = 2026,
    ) -> dict[str, Any]:
        """
        Comprehensive Quality & Processing Infrastructure Dashboard.
        Displays extractor confidence scores STRICTLY SEPARATELY from actual verification results.
        """
        win_yrs = max(3, min(int(window_years or 15), 25))
        win_end = int(end_year or 2026)
        win_start = win_end - win_yrs + 1

        all_qs = self.list_questions(exam_name=exam_name, subject=subject, source_kind="verified_pyq", limit=2000)
        docs = self.list_source_documents(exam_name=exam_name, subject=subject)
        ev = self.analyze_evidence(exam_name=exam_name, subject=subject, window_years=win_yrs, end_year=win_end)
        jobs = self.list_extraction_jobs(exam_name=exam_name, subject=subject, limit=25)
        logs = self.get_processing_logs(limit=40)
        integrity = self.check_database_integrity()
        cache_stats = self.get_cache_stats()

        uploaded_names = {d["sourcePdf"] for d in docs if d.get("sourcePdf")}
        for q in all_qs:
            if q.get("sourcePdf"):
                uploaded_names.add(str(q["sourcePdf"]))

        total_pages_processed = 0
        pages_completed = 0
        pages_pending = 0
        pages_failed = 0
        pages_needs_review = 0
        seen_job_srcs: set[str] = set()
        for jb in jobs:
            jinfo = jb.get("job") or {}
            cov = jb.get("coverage") or {}
            src_j = str(jinfo.get("filename") or "")
            if src_j:
                seen_job_srcs.add(src_j)
            total_pages_processed += int(cov.get("completedPages") or 0) + int(cov.get("needsReviewPages") or 0) + int(cov.get("failedPages") or 0)
            pages_completed += int(cov.get("completedPages") or 0)
            pages_pending += int(cov.get("pendingPages") or 0)
            pages_failed += int(cov.get("failedPages") or 0)
            pages_needs_review += int(cov.get("needsReviewPages") or 0)
        for d in docs:
            if d.get("sourcePdf") and d["sourcePdf"] not in seen_job_srcs:
                tp = int(d.get("totalPages") or 1)
                total_pages_processed += tp
                pages_completed += tp

        with self._connect() as conn:
            v_clauses: list[str] = []
            v_params: list[Any] = []
            if exam_name:
                v_clauses.append("LOWER(exam_name) LIKE ?")
                v_params.append(f"%{exam_name.lower()}%")
            if subject:
                v_clauses.append("LOWER(subject) LIKE ?")
                v_params.append(f"%{subject.lower()}%")
            v_where = f"WHERE {' AND '.join(v_clauses)}" if v_clauses else ""
            vrun_rows = conn.execute(
                f"SELECT * FROM pdf_verification_runs {v_where} ORDER BY id DESC LIMIT 10",
                v_params,
            ).fetchall()

        verified_manual_cnt = sum(1 for q in all_qs if q.get("verificationStatus") == "verified")
        verified_auto_cnt = sum(1 for q in all_qs if q.get("autoVerifyStatus") == "Verified")
        verified_questions_cnt = sum(
            1 for q in all_qs
            if (q.get("verificationStatus") == "verified" or q.get("autoVerifyStatus") == "Verified")
            and q.get("autoVerifyStatus") not in ("Needs reprocessing", "Uncertain", "Failed verification")
            and q.get("verificationStatus") != "flagged_uncertain"
        )
        needs_reprocessing_cnt = sum(1 for q in all_qs if q.get("autoVerifyStatus") == "Needs reprocessing")
        uncertain_cnt = sum(
            1 for q in all_qs
            if q.get("verificationStatus") == "flagged_uncertain"
            or q.get("autoVerifyStatus") == "Uncertain"
            or (q.get("needsManualReview") and q.get("autoVerifyStatus") not in ("Failed verification", "Needs reprocessing"))
        )
        failed_verification_cnt = sum(
            1 for q in all_qs
            if q.get("autoVerifyStatus") == "Failed verification" or q.get("verificationStatus") == "rejected"
        )
        pending_verification_cnt = sum(
            1 for q in all_qs
            if (q.get("verificationStatus") or "pending_review") == "pending_review" and not q.get("autoVerifyStatus")
        )

        missing_or_bad_diagrams = 0
        for q in all_qs:
            rep_issues = (q.get("autoVerifyReport") or {}).get("issues") or []
            has_diag_issue = any("diagram" in str(it.get("kind") or it.get("message") or "").lower() for it in rep_issues if isinstance(it, dict))
            txt_l = str(q.get("questionText") or "").lower()
            has_asset = bool(q.get("diagramImage") or q.get("diagramAssetPath") or q.get("svgDiagram") or q.get("tableMarkdown"))
            needs_vis = bool(q.get("hasDiagramOrTable") or _QUESTION_NEEDS_DIAGRAM_RE.search(txt_l))
            if has_diag_issue or (needs_vis and not has_asset):
                missing_or_bad_diagrams += 1

        confs = [float(q.get("extractionConfidence") or 0.0) for q in all_qs]
        avg_conf = round(sum(confs) / len(confs), 3) if confs else 0.0
        high_conf_cnt = sum(1 for c in confs if c >= 0.85)
        med_conf_cnt = sum(1 for c in confs if 0.65 <= c < 0.85)
        low_conf_cnt = sum(1 for c in confs if c < 0.65)
        high_conf_failed_cnt = sum(
            1 for q in all_qs
            if float(q.get("extractionConfidence") or 0.0) >= 0.85
            and (q.get("autoVerifyStatus") in ("Failed verification", "Needs reprocessing", "Uncertain") or q.get("verificationStatus") == "flagged_uncertain")
        )

        src_auth_counts = {
            AUTH_OFFICIALLY_VERIFIED: 0,
            AUTH_SOURCE_VERIFIED_UNCONFIRMED: 0,
            AUTH_UNVERIFIED: 0,
            AUTH_REJECTED: 0,
        }
        for d in docs:
            st = d.get("authenticityStatus") or AUTH_UNVERIFIED
            src_auth_counts[st] = src_auth_counts.get(st, 0) + 1
        if not docs and uploaded_names:
            src_auth_counts[AUTH_UNVERIFIED] = len(uploaded_names)

        year_buckets: dict[int, dict[str, Any]] = {}
        for q in all_qs:
            if not q.get("examYear"):
                continue
            yr = int(q["examYear"])
            b = year_buckets.setdefault(
                yr,
                {"year": yr, "questionCount": 0, "sets": set(), "sourcePdfs": set(), "categories": set()},
            )
            b["questionCount"] += 1
            if q.get("paperSetCode"):
                b["sets"].add(str(q["paperSetCode"]))
            if q.get("sourcePdf"):
                b["sourcePdfs"].add(str(q["sourcePdf"]))
            b["categories"].add(q.get("paperCategory") or "main_board")

        year_wise_coverage = []
        for yr in range(win_end, win_start - 1, -1):
            b = year_buckets.get(yr)
            year_wise_coverage.append(
                {
                    "year": yr,
                    "covered": bool(b),
                    "questionCount": b["questionCount"] if b else 0,
                    "distinctSetsCount": len(b["sets"]) if b else 0,
                    "paperSetCodes": sorted(b["sets"]) if b else [],
                    "sourcePdfs": sorted(b["sourcePdfs"]) if b else [],
                    "categories": sorted(b["categories"]) if b else [],
                }
            )

        exact_cl = ev.get("exactDuplicateClusters") or []
        con_cl = ev.get("conceptualClusters") or []
        pat_cl = ev.get("patternClusters") or []

        return {
            "examName": exam_name,
            "subject": subject,
            "totals": {
                "totalUploadedPdfs": len(uploaded_names),
                "totalPagesProcessed": total_pages_processed,
                "pagesCompleted": pages_completed,
                "pagesPending": pages_pending,
                "pagesFailed": pages_failed,
                "pagesNeedsReview": pages_needs_review,
                "totalQuestionsExtracted": len(all_qs),
                "verifiedQuestions": verified_questions_cnt,
                "verifiedManualCount": verified_manual_cnt,
                "verifiedAutoCount": verified_auto_cnt,
                "needsReprocessing": needs_reprocessing_cnt,
                "uncertainExtractions": uncertain_cnt,
                "failedVerifications": failed_verification_cnt,
                "pendingVerification": pending_verification_cnt,
                "missingOrIncorrectDiagrams": missing_or_bad_diagrams,
            },
            "sourceDocumentsSummary": {
                "totalDocuments": len(docs) or len(uploaded_names),
                "verifiedSourceDocuments": src_auth_counts[AUTH_OFFICIALLY_VERIFIED] + src_auth_counts[AUTH_SOURCE_VERIFIED_UNCONFIRMED],
                "officiallyVerifiedDocuments": src_auth_counts[AUTH_OFFICIALLY_VERIFIED],
                "sourceVerifiedOfficialUnconfirmedDocuments": src_auth_counts[AUTH_SOURCE_VERIFIED_UNCONFIRMED],
                "unverifiedSourceDocuments": src_auth_counts[AUTH_UNVERIFIED],
                "rejectedSourceDocuments": src_auth_counts[AUTH_REJECTED],
                "breakdown": src_auth_counts,
            },
            "repetitionSummary": {
                "categoriesCombined": False,
                "exactClustersCount": len(exact_cl),
                "exactRepeatedInstances": sum(int(c.get("exactRepetitionCount") or 0) for c in exact_cl),
                "conceptualClustersCount": len(con_cl),
                "conceptualVariantInstances": sum(int(c.get("conceptualRepetitionCount") or 0) for c in con_cl),
                "patternClustersCount": len(pat_cl),
                "patternInstances": sum(int(c.get("patternRepetitionCount") or 0) for c in pat_cl),
            },
            "confidenceVsVerification": {
                "displaySeparately": True,
                "confidenceScores": {
                    "label": "Extractor Self-Reported Confidence (NOT Independent Verification)",
                    "averageConfidence": avg_conf,
                    "highConfidenceCount": high_conf_cnt,
                    "mediumConfidenceCount": med_conf_cnt,
                    "lowConfidenceCount": low_conf_cnt,
                },
                "actualVerificationResults": {
                    "label": "Actual Independent Verification & Review Status",
                    "verifiedCount": verified_questions_cnt,
                    "needsReprocessingCount": needs_reprocessing_cnt,
                    "uncertainCount": uncertain_cnt,
                    "failedVerificationCount": failed_verification_cnt,
                    "pendingCount": pending_verification_cnt,
                    "highConfidenceButVerificationIssueCount": high_conf_failed_cnt,
                },
            },
            "chapterDistribution": ev.get("chapterDistribution") or [],
            "yearWiseCoverage": year_wise_coverage,
            "missingYears": (ev.get("windowInfo") or {}).get("missingYears") or [],
            "verificationRunsCount": len(vrun_rows),
            "latestVerificationRun": json.loads(vrun_rows[0]["report_json"] or "{}") if vrun_rows and vrun_rows[0]["report_json"] else None,
            "infrastructure": {
                "databaseIntegrity": integrity,
                "apiCache": cache_stats,
                "activeJobsCount": sum(1 for jb in jobs if (jb.get("job") or {}).get("status") == "running"),
                "recentLogs": logs[:25],
            },
        }

    def get_crop_asset_bytes(self, rel_path: str) -> bytes | None:
        """Safely read a stored diagram crop PNG strictly within source_archives/crops."""
        rel = str(rel_path or "").strip().lstrip("/")
        if not rel or ".." in rel:
            return None
        base_dir = (self.db_path.parent / "source_archives" / "crops").resolve()
        cand = (self.db_path.parent / rel).resolve()
        if base_dir not in cand.parents or not cand.is_file():
            return None
        try:
            return cand.read_bytes()
        except OSError:
            return None

    def get_archived_pdf_page_image(
        self,
        *,
        source_pdf: str,
        page_num: int = 1,
        exam_name: str = "",
        subject: str = "",
        dpi: int = 180,
    ) -> bytes | None:
        """Render the requested page of an archived PDF on disk as PNG bytes for side-by-side review."""
        if not source_pdf or page_num < 1:
            return None
        arch_path = ""
        with self._connect() as conn:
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
            return None
        arch_full = Path(arch_path) if Path(arch_path).is_absolute() else (self.db_path.parent / arch_path)
        if not arch_full.exists():
            return None
        try:
            raw_bytes = arch_full.read_bytes()
        except OSError:
            return None
        if raw_bytes[:5] == b"%PDF-":
            return render_pdf_page_png(raw_bytes, page_num, dpi=dpi)
        # Archive entries can be images (PNG/JPG/WEBP) as well as PDFs.
        arch_kind = resolve_document_kind(source_pdf, "") or resolve_document_kind(arch_full.name, "")
        if arch_kind == "image" and int(page_num) == 1:
            if raw_bytes[:8] == b"\x89PNG\r\n\x1a\n":
                return raw_bytes
            # Convert JPEG/WEBP to PNG via native macOS sips so downstream vision/crop code gets PNG bytes.
            try:
                with tempfile.TemporaryDirectory() as td:
                    src_p = os.path.join(td, "source_image")
                    out_p = os.path.join(td, "page.png")
                    Path(src_p).write_bytes(raw_bytes)
                    res = subprocess.run(
                        ["sips", "-s", "format", "png", src_p, "--out", out_p],
                        capture_output=True,
                        timeout=15,
                        check=False,
                    )
                    if res.returncode == 0 and os.path.exists(out_p):
                        return Path(out_p).read_bytes()
            except Exception:
                pass
            return raw_bytes
        return render_pdf_page_png(raw_bytes, page_num, dpi=dpi)

    def delete_question(self, question_id: int) -> dict[str, Any] | None:
        """Delete one stored PYQ record and prune its ingest_jobs traceability if no questions remain for that source."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (int(question_id),)).fetchone()
            if not row:
                return None
            info = self._row_to_dict(row)
            conn.execute("DELETE FROM questions WHERE id = ?", (int(question_id),))
            src = str(row["source_pdf"] or "").strip()
            ex = str(row["exam_name"] or "").strip()
            sub = str(row["subject"] or "").strip()
            if src:
                rem = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM questions WHERE source_pdf = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ?",
                    (src, ex.lower(), sub.lower()),
                ).fetchone()
                if not rem or int(rem["cnt"]) == 0:
                    conn.execute(
                        "DELETE FROM ingest_jobs WHERE source_pdf = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ?",
                        (src, ex.lower(), sub.lower()),
                    )
                    conn.execute(
                        "DELETE FROM source_documents WHERE source_pdf = ? AND LOWER(exam_name) = ? AND LOWER(subject) = ?",
                        (src, ex.lower(), sub.lower()),
                    )
        return info

    def delete_by_filter(
        self,
        *,
        exam_name: str = "",
        subject: str = "",
        source_pdf: str = "",
        verification_status: str = "",
        delete_all: bool = False,
    ) -> dict[str, int]:
        """Delete stored historical questions & ingest traceability matching filters (or entire bank when delete_all=True)."""
        with self._connect() as conn:
            if delete_all:
                cur_q = conn.execute("DELETE FROM questions")
                cur_j = conn.execute("DELETE FROM ingest_jobs")
                conn.execute("DELETE FROM source_documents")
                return {"deletedQuestions": int(cur_q.rowcount or 0), "deletedJobs": int(cur_j.rowcount or 0)}

            clauses: list[str] = []
            params: list[Any] = []
            if exam_name:
                clauses.append("LOWER(exam_name) LIKE ?")
                params.append(f"%{exam_name.lower()}%")
            if subject:
                clauses.append("LOWER(subject) LIKE ?")
                params.append(f"%{subject.lower()}%")
            if source_pdf:
                clauses.append("source_pdf = ?")
                params.append(source_pdf)
            if verification_status:
                clauses.append("verification_status = ?")
                params.append(verification_status)
            if not clauses:
                return {"deletedQuestions": 0, "deletedJobs": 0}

            where_sql = f"WHERE {' AND '.join(clauses)}"
            cur_q = conn.execute(f"DELETE FROM questions {where_sql}", params)

            deleted_jobs = 0
            if not verification_status:
                j_clauses: list[str] = []
                j_params: list[Any] = []
                if exam_name:
                    j_clauses.append("LOWER(exam_name) LIKE ?")
                    j_params.append(f"%{exam_name.lower()}%")
                if subject:
                    j_clauses.append("LOWER(subject) LIKE ?")
                    j_params.append(f"%{subject.lower()}%")
                if source_pdf:
                    j_clauses.append("source_pdf = ?")
                    j_params.append(source_pdf)
                if j_clauses:
                    cur_j = conn.execute(f"DELETE FROM ingest_jobs WHERE {' AND '.join(j_clauses)}", j_params)
                    conn.execute(f"DELETE FROM source_documents WHERE {' AND '.join(j_clauses)}", j_params)
                    deleted_jobs = int(cur_j.rowcount or 0)
            else:
                # Prune any ingest_jobs & source_documents whose source_pdf now has 0 remaining questions
                orphans = conn.execute(
                    """
                    SELECT j.id FROM ingest_jobs j
                    WHERE NOT EXISTS (
                        SELECT 1 FROM questions q
                        WHERE q.source_pdf = j.source_pdf
                          AND LOWER(q.exam_name) = LOWER(j.exam_name)
                          AND LOWER(q.subject) = LOWER(j.subject)
                    )
                    """
                ).fetchall()
                for orp in orphans:
                    conn.execute("DELETE FROM ingest_jobs WHERE id = ?", (orp["id"],))
                    deleted_jobs += 1
                conn.execute(
                    """
                    DELETE FROM source_documents
                    WHERE NOT EXISTS (
                        SELECT 1 FROM questions q
                        WHERE q.source_pdf = source_documents.source_pdf
                          AND LOWER(q.exam_name) = LOWER(source_documents.exam_name)
                          AND LOWER(q.subject) = LOWER(source_documents.subject)
                    )
                    """
                )

        return {"deletedQuestions": int(cur_q.rowcount or 0), "deletedJobs": deleted_jobs}

    def add_questions(
        self,
        items: list[dict[str, Any]],
        *,
        default_board: str = "",
        default_exam: str = "",
        default_level: str = "",
        default_subject: str = "",
        default_session: str = "",
        default_source_pdf: str = "",
        default_paper_category: str = "main_board",
        default_paper_code: str = "",
        default_set_number: str = "",
        default_doc_authenticity: str = "",
        default_official_evidence: dict[str, Any] | None = None,
        archive_pdf_path: str = "",
        file_sha256: str = "",
        source_kind: str = "verified_pyq",
        auto_verify_clean: bool = False,
    ) -> dict[str, Any]:
        """Insert structured questions into the bank with bilingual English-only enforcement, 3-tier repetition linking & deduplication."""
        existing = self.list_questions(exam_name=default_exam, subject=default_subject, source_kind="verified_pyq", limit=1200)
        inserted = 0
        duplicates_linked = 0
        flagged_count = 0
        added_ids: list[int] = []
        now = time.time()

        with self._connect() as conn:
            for raw_item in items:
                item = audit_bilingual_english_only(raw_item)
                q_text = item["questionText"]
                if len(q_text) < 4:
                    continue

                fp = compute_fingerprint(q_text)
                sig = compute_structural_signature(q_text)
                chapter = str(item.get("chapter") or "").strip()
                topic = str(item.get("topic") or "").strip()
                subtopic = str(item.get("subtopic") or "").strip()
                orig_qno = str(item.get("originalQNo") or item.get("original_q_no") or "").strip()
                acad_session = str(item.get("academicSession") or item.get("academic_session") or default_session).strip()

                exam_year = item.get("examYear") or item.get("exam_year")
                try:
                    exam_year = int(exam_year) if exam_year not in (None, "", 0) else None
                except (TypeError, ValueError):
                    exam_year = None
                set_code_raw = str(item.get("paperSetCode") or item.get("paper_set_code") or "").strip()
                pcode_raw = str(item.get("paperCode") or item.get("paper_code") or default_paper_code or "").strip()
                setnum_raw = str(item.get("setNumber") or item.get("set_number") or default_set_number or "").strip()
                set_code, parsed_pcode, parsed_setnum = parse_paper_code_and_set(set_code_raw, pcode_raw, setnum_raw)
                src_pdf = str(item.get("sourcePdf") or item.get("source_pdf") or default_source_pdf).strip()
                page_ref = str(item.get("pageRef") or item.get("page_ref") or "").strip()
                paper_cat = detect_paper_category(
                    src_pdf,
                    q_text,
                    str(item.get("paperCategory") or default_paper_category or ""),
                )
                has_diag = bool(
                    item.get("hasDiagramOrTable")
                    or item.get("diagramImage")
                    or item.get("svgDiagram")
                    or item.get("diagramSpec")
                    or item.get("tableMarkdown")
                    or item.get("secondaryDiagrams")
                    or item.get("optionDiagrams")
                )
                pat_tag = str(item.get("patternTag") or derive_question_pattern_tag(q_text, str(item.get("questionType") or item.get("type") or ""), has_diag)).strip()
                arch_path = str(item.get("archivePdfPath") or archive_pdf_path or "").strip()
                sha_val = str(item.get("fileSha256") or file_sha256 or "").strip()
                sec_label = str(item.get("sectionLabel") or item.get("section_label") or "").strip()
                table_md = str(item.get("tableMarkdown") or item.get("table_markdown") or "").strip()
                p_num_val = item.get("pageNumber") or item.get("page_number") or 0
                try:
                    p_num_int = int(p_num_val or 0)
                except (TypeError, ValueError):
                    p_num_int = 0
                if p_num_int <= 0 and page_ref:
                    m_pr = re.search(r"(\d+)", page_ref)
                    if m_pr:
                        p_num_int = int(m_pr.group(1))
                src_bbox_raw = item.get("sourceBBox") or item.get("source_bbox")
                src_bbox_json = json.dumps(src_bbox_raw) if isinstance(src_bbox_raw, (list, tuple)) and len(src_bbox_raw) == 4 else ""
                raw_extracted = str(item.get("rawExtractedText") or q_text).strip()
                item_ev = item.get("officialEvidence") if isinstance(item.get("officialEvidence"), dict) else (default_official_evidence or {})
                doc_auth_st, _ = classify_document_authenticity(
                    paper_category=paper_cat,
                    archive_pdf_path=arch_path,
                    file_sha256=sha_val,
                    db_root_dir=self.db_path.parent,
                    exam_year=exam_year,
                    subject=str(item.get("subject") or default_subject).strip(),
                    paper_code=parsed_pcode,
                    set_number=parsed_setnum,
                    official_evidence=item_ev,
                    explicit_status=str(item.get("docAuthenticityStatus") or default_doc_authenticity or ""),
                )
                diag_bbox_raw = item.get("diagramBBox")
                diag_bbox_json = json.dumps(diag_bbox_raw) if isinstance(diag_bbox_raw, (list, tuple)) and len(diag_bbox_raw) == 4 else ""
                diag_asset_path = str(item.get("diagramAssetPath") or item.get("diagram_asset_path") or "").strip()
                sec_diags_raw = item.get("secondaryDiagrams") if isinstance(item.get("secondaryDiagrams"), list) else []
                opt_diags_raw = item.get("optionDiagrams") if isinstance(item.get("optionDiagrams"), list) else []

                # Never invent missing metadata; flag missing critical provenance fields clearly for reviewer inspection
                missing_meta = []
                if source_kind == "verified_pyq":
                    if not exam_year:
                        missing_meta.append("examYear missing")
                    if not (set_code or parsed_pcode or parsed_setnum):
                        missing_meta.append("paperCode/setNumber missing")
                    if not orig_qno:
                        missing_meta.append("originalQNo missing")

                # Strict deduplication: never count duplicate document uploads OR redundant same-QNo/near-identical variants in the same PDF,
                # while cleanly merging cross-page / cross-batch continuations (missing options, tables, figures, OR choices, subparts)
                if not item["needsManualReview"] and _is_boilerplate_non_question(q_text, orig_qno):
                    continue
                sec_norm = re.sub(r"[^a-z0-9]", "", sec_label.lower())
                dup_row = conn.execute(
                    "SELECT id FROM questions WHERE fingerprint = ? AND COALESCE(exam_year, -1) = ? AND COALESCE(paper_set_code, '') = ?",
                    (fp, exam_year if exam_year is not None else -1, set_code),
                ).fetchone()
                matched_existing: dict[str, Any] | None = None
                if not dup_row and src_pdf:
                    base_qn, sub_qn, is_or_q = _canonical_qno_parts(orig_qno)
                    for ex_same in existing:
                        if str(ex_same.get("sourcePdf") or "").strip() != src_pdf:
                            continue
                        ex_sec_norm = re.sub(r"[^a-z0-9]", "", str(ex_same.get("sectionLabel") or "").lower())
                        if sec_norm and ex_sec_norm and sec_norm != ex_sec_norm:
                            continue
                        ex_base, _, _ = _canonical_qno_parts(ex_same.get("originalQNo") or "")
                        if base_qn and ex_base and base_qn == ex_base:
                            dup_row = {"id": ex_same.get("id")}
                            matched_existing = ex_same
                            break
                        if not base_qn or not ex_base:
                            jc, ct = _similarity_scores(q_text, ex_same.get("questionText") or "")
                            if jc >= 0.70 or (ct >= 0.85 and len(q_text) >= 20):
                                dup_row = {"id": ex_same.get("id")}
                                matched_existing = ex_same
                                break
                    # Explicit continuation onto immediately previous question in same sourcePdf across batch boundaries
                    if not dup_row and item.get("continuesFromPreviousPage"):
                        for ex_rev in reversed(existing):
                            if str(ex_rev.get("sourcePdf") or "").strip() == src_pdf:
                                dup_row = {"id": ex_rev.get("id")}
                                matched_existing = ex_rev
                                break
                if dup_row:
                    duplicates_linked += 1
                    if matched_existing is not None:
                        _, sub_qn, is_or_q = _canonical_qno_parts(orig_qno)
                        ex_txt = str(matched_existing.get("questionText") or "").strip()
                        ex_fp = matched_existing.get("fingerprint") or compute_fingerprint(ex_txt)
                        jc_m, ct_m = _similarity_scores(q_text, ex_txt)
                        new_txt = ex_txt
                        changed_merge = False
                        if fp != ex_fp and jc_m < 0.55 and ct_m < 0.80:
                            if is_or_q or re.match(r"^\s*OR\b", q_text, re.IGNORECASE):
                                if "[OR]" not in ex_txt and q_text[:40].lower() not in ex_txt.lower():
                                    new_txt = f"{ex_txt}\n[OR]\n{q_text}"
                                    changed_merge = True
                            elif item.get("continuesFromPreviousPage") or sub_qn or len(ex_txt) < 1200:
                                tag = f"({sub_qn}) " if sub_qn and not q_text.lstrip().startswith("(") else ""
                                if q_text[:40].lower() not in ex_txt.lower():
                                    new_txt = f"{ex_txt}\n{tag}{q_text}"
                                    changed_merge = True
                        elif len(q_text) > len(ex_txt) + 15:
                            new_txt = q_text
                            changed_merge = True
                        merged_opts = list(matched_existing.get("options") or [])
                        if not merged_opts and item["options"]:
                            merged_opts = list(item["options"])
                            changed_merge = True
                        merged_tbl = str(matched_existing.get("tableMarkdown") or "")
                        if not merged_tbl and table_md:
                            merged_tbl = table_md
                            changed_merge = True
                        merged_diag = str(matched_existing.get("diagramImage") or "")
                        merged_asset = str(matched_existing.get("diagramAssetPath") or "")
                        merged_bbox = matched_existing.get("diagramBBox")
                        if not merged_diag and item.get("diagramImage"):
                            merged_diag = str(item.get("diagramImage") or "")[:450000]
                            merged_asset = diag_asset_path or merged_asset
                            merged_bbox = diag_bbox_raw or merged_bbox
                            changed_merge = True
                        merged_sec_diags = list(matched_existing.get("secondaryDiagrams") or [])
                        if sec_diags_raw and not merged_sec_diags:
                            merged_sec_diags = sec_diags_raw
                            changed_merge = True
                        merged_opt_diags = list(matched_existing.get("optionDiagrams") or [])
                        if opt_diags_raw and not merged_opt_diags:
                            merged_opt_diags = opt_diags_raw
                            changed_merge = True
                        merged_pref = str(matched_existing.get("pageRef") or "").strip()
                        if page_ref and page_ref not in merged_pref:
                            merged_pref = f"{merged_pref}, {page_ref}".strip(", ")
                            changed_merge = True
                        if changed_merge:
                            new_fp = compute_fingerprint(new_txt)
                            conn.execute(
                                """
                                UPDATE questions
                                SET question_text = ?, fingerprint = ?, options_json = ?, table_markdown = ?,
                                    has_diagram_or_table = ?, diagram_image = ?, diagram_asset_path = ?, diagram_bbox_json = ?,
                                    secondary_diagrams_json = ?, option_diagrams_json = ?, page_ref = ?
                                WHERE id = ?
                                """,
                                (
                                    new_txt,
                                    new_fp,
                                    json.dumps(merged_opts, ensure_ascii=False),
                                    merged_tbl,
                                    1 if (matched_existing.get("hasDiagramOrTable") or has_diag or merged_diag or merged_tbl) else 0,
                                    merged_diag,
                                    merged_asset,
                                    json.dumps(merged_bbox) if merged_bbox else "",
                                    json.dumps(merged_sec_diags, ensure_ascii=False),
                                    json.dumps(merged_opt_diags, ensure_ascii=False),
                                    merged_pref,
                                    int(matched_existing["id"]),
                                ),
                            )
                            matched_existing["questionText"] = new_txt
                            matched_existing["fingerprint"] = new_fp
                            matched_existing["options"] = merged_opts
                            matched_existing["tableMarkdown"] = merged_tbl
                            matched_existing["diagramImage"] = merged_diag
                            matched_existing["diagramAssetPath"] = merged_asset
                            matched_existing["secondaryDiagrams"] = merged_sec_diags
                            matched_existing["optionDiagrams"] = merged_opt_diags
                            matched_existing["pageRef"] = merged_pref
                    continue

                c_emb = item.get("semanticEmbedding") if isinstance(item.get("semanticEmbedding"), list) and item.get("semanticEmbedding") else compute_semantic_embedding(q_text, chapter=chapter, topic=topic)
                match = classify_repetition(
                    q_text,
                    chapter,
                    topic,
                    [e for e in existing if (e.get("paperCategory") or "main_board") == "main_board"],
                    is_historical_extract=(source_kind == "verified_pyq"),
                    candidate_embedding=c_emb,
                )
                exact_cid = match.get("exactClusterId") or f"ex_{fp[:12]}"
                con_cid = match.get("conceptualClusterId") or f"con_{hashlib.sha256((chapter + ':' + topic + ':' + sig[:80]).lower().encode('utf-8')).hexdigest()[:12]}"
                cluster_id = match.get("matchedClusterId") or exact_cid
                rep_kind = match["classification"]
                match_conf = float(match.get("matchingConfidence") or 0.0)
                match_ev_obj = match.get("supportingEvidence") or {}
                if match.get("matchedClusterId"):
                    duplicates_linked += 1

                if item["needsManualReview"]:
                    ver_status = "flagged_uncertain"
                    flagged_count += 1
                elif auto_verify_clean:
                    ver_status = "verified"
                else:
                    ver_status = item["verificationStatus"]

                rev_reason = item["reviewReason"]
                if missing_meta:
                    meta_note = f"Incomplete metadata ({', '.join(missing_meta)})."
                    rev_reason = f"{rev_reason} | {meta_note}".strip(" |")

                lang_audit = "flagged_hindi_mixed" if item["containsRemainingHindi"] else "english_only"

                cur = conn.execute(
                    """
                    INSERT INTO questions (
                        board, exam_name, level_class, subject, chapter, topic, subtopic,
                        exam_year, academic_session, paper_set_code, paper_code, set_number, original_q_no, section_label,
                        question_text, raw_extracted_text, marks, question_type, difficulty,
                        source_pdf, page_ref, page_number, source_bbox_json, verified_answer, solution_text, options_json, table_markdown,
                        extraction_confidence, verification_status, needs_manual_review,
                        review_reason, has_diagram_or_table, diagram_image, diagram_bbox_json, diagram_asset_path,
                        secondary_diagrams_json, option_diagrams_json, svg_diagram, diagram_spec_json, diagram_description, language_audit,
                        fingerprint, archetype_sig, cluster_id, exact_cluster_id, conceptual_cluster_id, pattern_tag,
                        paper_category, archive_pdf_path, file_sha256, doc_authenticity_status, official_evidence_json,
                        semantic_embedding_json, match_confidence, match_evidence_json,
                        repetition_kind, source_kind, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(item.get("board") or default_board).strip() or default_exam,
                        str(item.get("examName") or item.get("exam") or default_exam).strip(),
                        str(item.get("levelClass") or default_level).strip(),
                        str(item.get("subject") or default_subject).strip(),
                        chapter,
                        topic,
                        subtopic,
                        exam_year,
                        acad_session,
                        set_code,
                        parsed_pcode,
                        parsed_setnum,
                        orig_qno,
                        sec_label,
                        q_text,
                        raw_extracted,
                        float(item.get("marks") or 1),
                        str(item.get("questionType") or item.get("type") or "Subjective").strip(),
                        str(item.get("difficulty") or "Medium").strip(),
                        src_pdf,
                        page_ref,
                        p_num_int,
                        src_bbox_json,
                        item["verifiedAnswer"],
                        item["solutionText"],
                        json.dumps(item["options"], ensure_ascii=False),
                        table_md,
                        float(item["extractionConfidence"]),
                        ver_status,
                        1 if item["needsManualReview"] else 0,
                        rev_reason,
                        1 if has_diag else 0,
                        str(item.get("diagramImage") or "")[:450000],
                        diag_bbox_json,
                        diag_asset_path,
                        json.dumps(sec_diags_raw, ensure_ascii=False),
                        json.dumps(opt_diags_raw, ensure_ascii=False),
                        str(item.get("svgDiagram") or "")[:30000],
                        json.dumps(item["diagramSpec"], ensure_ascii=False) if isinstance(item.get("diagramSpec"), dict) else "",
                        str(item.get("diagramDescription") or "")[:600],
                        lang_audit,
                        fp,
                        sig,
                        cluster_id,
                        exact_cid,
                        con_cid,
                        pat_tag,
                        paper_cat,
                        arch_path,
                        sha_val,
                        doc_auth_st,
                        json.dumps(item_ev, ensure_ascii=False),
                        json.dumps(c_emb),
                        match_conf,
                        json.dumps(match_ev_obj, ensure_ascii=False),
                        rep_kind,
                        source_kind,
                        now,
                    ),
                )
                new_id = int(cur.lastrowid)
                added_ids.append(new_id)
                inserted += 1
                existing.append(
                    {
                        "id": new_id,
                        "fingerprint": fp,
                        "clusterId": cluster_id,
                        "exactClusterId": exact_cid,
                        "conceptualClusterId": con_cid,
                        "semanticEmbedding": c_emb,
                        "patternTag": pat_tag,
                        "paperCategory": paper_cat,
                        "questionText": q_text,
                        "chapter": chapter,
                        "topic": topic,
                        "examYear": exam_year,
                        "paperSetCode": set_code,
                        "sourcePdf": src_pdf,
                        "originalQNo": orig_qno,
                        "sectionLabel": sec_label,
                        "pageRef": page_ref,
                        "options": item["options"],
                        "tableMarkdown": table_md,
                        "diagramImage": str(item.get("diagramImage") or "")[:450000],
                        "diagramAssetPath": diag_asset_path,
                        "diagramBBox": diag_bbox_raw,
                        "secondaryDiagrams": sec_diags_raw,
                        "optionDiagrams": opt_diags_raw,
                        "hasDiagramOrTable": has_diag,
                    }
                )

        return {
            "inserted": inserted,
            "duplicatesOrVariationsLinked": duplicates_linked,
            "flaggedForReview": flagged_count,
            "insertedIds": added_ids,
        }

    def analyze_evidence(
        self,
        *,
        exam_name: str,
        subject: str,
        window_years: int = 15,
        end_year: int = 2026,
    ) -> dict[str, Any]:
        """
        Compute strictly verified historical evidence from MAIN BOARD papers only within [end_year - window_years + 1 .. end_year].
        Separates Category A (Exact Repeated), Category B (Conceptually Repeated), and Category C (Question Pattern Repetition).
        Never fabricates years, frequency percentages, or sources.
        """
        win_yrs = max(3, min(int(window_years or 15), 25))
        win_end = int(end_year or 2026)
        win_start = win_end - win_yrs + 1

        all_rows = self.list_questions(exam_name=exam_name, subject=subject, source_kind="verified_pyq", limit=2000)
        active_rows = [
            r for r in all_rows
            if r.get("verificationStatus") != "rejected"
            and r.get("docAuthenticityStatus") != AUTH_REJECTED
        ]
        excluded_rejected_rows = [
            r for r in all_rows
            if r.get("verificationStatus") == "rejected"
            or r.get("docAuthenticityStatus") == AUTH_REJECTED
            or (r.get("paperCategory") or "main_board") != "main_board"
        ]
        excluded_non_board = [
            r for r in all_rows
            if r.get("verificationStatus") != "rejected"
            and (
                (r.get("paperCategory") or "main_board") != "main_board"
                or r.get("docAuthenticityStatus") == AUTH_REJECTED
            )
        ]
        excluded_non_board_docs = sorted({str(r["sourcePdf"]) for r in excluded_non_board if r.get("sourcePdf")})

        main_rows_all = [r for r in active_rows if (r.get("paperCategory") or "main_board") == "main_board"]
        out_of_window_rows = [r for r in main_rows_all if r.get("examYear") and (int(r["examYear"]) < win_start or int(r["examYear"]) > win_end)]
        missing_year_rows = [r for r in main_rows_all if not r.get("examYear")]
        rows = [
            r for r in main_rows_all
            if not r.get("examYear") or (win_start <= int(r["examYear"]) <= win_end)
        ]

        src_docs_detailed = self.list_source_documents(exam_name=exam_name, subject=subject)
        auth_breakdown = {
            AUTH_OFFICIALLY_VERIFIED: 0,
            AUTH_SOURCE_VERIFIED_UNCONFIRMED: 0,
            AUTH_UNVERIFIED: 0,
            AUTH_REJECTED: 0,
        }
        for r in all_rows:
            st_a = r.get("docAuthenticityStatus") or AUTH_UNVERIFIED
            if st_a in auth_breakdown:
                auth_breakdown[st_a] += 1
            else:
                auth_breakdown[AUTH_UNVERIFIED] += 1

        flagged_rows = [r for r in rows if r.get("needsManualReview") or r.get("verificationStatus") == "flagged_uncertain"]
        verified_clean_rows = [r for r in rows if r.get("verificationStatus") == "verified"]
        confs = [float(r.get("extractionConfidence") or 1.0) for r in rows]
        avg_ocr_conf = round(sum(confs) / len(confs), 3) if confs else 0.0
        incomplete_meta_cnt = sum(
            1 for r in rows if not r.get("examYear") or not r.get("paperSetCode") or not r.get("originalQNo")
        )

        distinct_papers = {
            (r["examYear"], r["paperSetCode"] or r["sourcePdf"] or "default")
            for r in rows
            if r.get("examYear") or r.get("sourcePdf")
        }
        distinct_years = sorted({int(r["examYear"]) for r in rows if r.get("examYear")})
        missing_years = [y for y in range(win_start, win_end + 1) if y not in distinct_years]
        source_docs = sorted({str(r["sourcePdf"]) for r in rows if r.get("sourcePdf")})
        paper_count = len(distinct_papers)

        window_info = {
            "windowYears": win_yrs,
            "startYear": win_start,
            "endYear": win_end,
            "missingYears": missing_years,
            "outOfWindowCount": len(out_of_window_rows),
            "missingYearQuestionCount": len(missing_year_rows),
            "excludedNonBoardCount": len(excluded_non_board),
            "excludedNonBoardDocuments": excluded_non_board_docs,
            "excludedRejectedTotalCount": len(excluded_rejected_rows),
        }
        ocr_summary = {
            "averageOcrConfidence": avg_ocr_conf,
            "verifiedSourceCount": sum(1 for r in rows if r.get("sourcePdf") and r.get("examYear")),
            "unverifiedCount": len(rows) - len(verified_clean_rows),
            "incompleteMetadataCount": incomplete_meta_cnt,
            "authenticityBreakdown": auth_breakdown,
        }

        if len(rows) < 3 or paper_count < 2:
            return {
                "sufficientData": False,
                "status": "Insufficient historical data",
                "verifiedQuestionCount": len(rows),
                "approvedVerifiedCount": len(verified_clean_rows),
                "flaggedReviewCount": len(flagged_rows),
                "verifiedPaperCount": paper_count,
                "distinctYears": distinct_years,
                "sourceDocuments": source_docs,
                "sourceDocumentsDetailed": src_docs_detailed,
                "authenticityBreakdown": auth_breakdown,
                "windowInfo": window_info,
                "ocrSummary": ocr_summary,
                "calculationMethod": (
                    f"Only verified MAIN BOARD papers inside the {win_yrs}-year window ({win_start}–{win_end}) are counted; "
                    f"sample/compartment/coaching uploads are excluded ({len(excluded_non_board)} excluded). "
                    f"Currently {len(rows)} extracted question(s) across {paper_count} year/paper(s) exist."
                ),
                "conceptFrequencies": [],
                "chapterDistribution": [],
                "topicDistribution": [],
                "questionTypeDistribution": [],
                "variationClusters": [],
                "exactDuplicateClusters": [],
                "conceptualClusters": [],
                "patternClusters": [],
                "patternRepetitionSummary": [],
                "questionRepetitionIndex": [],
                "mostRepeatedQuestions": [],
                "categoriesCombined": False,
            }

        concept_years: dict[str, dict[int, set[str]]] = {}
        chapter_counts: dict[str, dict[str, Any]] = {}
        topic_counts: dict[str, dict[str, Any]] = {}
        qtype_counts: dict[str, int] = {}
        pattern_counts: dict[str, dict[str, Any]] = {}
        exact_clusters: dict[str, list[dict[str, Any]]] = {}
        concept_clusters: dict[str, list[dict[str, Any]]] = {}

        for r in rows:
            concept_key = r["topic"] or r["chapter"] or "Uncategorized"
            yr = r.get("examYear")
            if yr:
                concept_years.setdefault(concept_key, {}).setdefault(int(yr), set()).add(
                    r.get("paperSetCode") or r.get("sourcePdf") or "Main"
                )
            ch_key = r["chapter"] or "General"
            c_rec = chapter_counts.setdefault(ch_key, {"chapter": ch_key, "questions": 0, "totalMarks": 0.0, "years": set()})
            c_rec["questions"] += 1
            c_rec["totalMarks"] += float(r.get("marks") or 0)
            if yr:
                c_rec["years"].add(int(yr))

            tp_key = f"{ch_key} :: {r['topic'] or 'Core Concept'}"
            t_rec = topic_counts.setdefault(tp_key, {"chapter": ch_key, "topic": r["topic"] or "Core Concept", "questions": 0, "years": set()})
            t_rec["questions"] += 1
            if yr:
                t_rec["years"].add(int(yr))

            qt = r.get("questionType") or "Subjective"
            qtype_counts[qt] = qtype_counts.get(qt, 0) + 1

            pat_tag = r.get("patternTag") or derive_question_pattern_tag(r.get("questionText") or "", qt, bool(r.get("hasDiagramOrTable")))
            p_rec = pattern_counts.setdefault(pat_tag, {"pattern": pat_tag, "count": 0, "years": set()})
            p_rec["count"] += 1
            if yr:
                p_rec["years"].add(int(yr))

            exact_clusters.setdefault(r.get("exactClusterId") or r["clusterId"], []).append(r)
            concept_clusters.setdefault(r.get("conceptualClusterId") or r["clusterId"], []).append(r)

        def _build_source_refs(
            members: list[dict[str, Any]],
            kind_label: str,
            anchor: dict[str, Any] | None = None,
        ) -> tuple[list[dict[str, Any]], float, dict[str, Any]]:
            refs: list[dict[str, Any]] = []
            confs: list[float] = []
            shared_concepts_union: set[str] = set()
            shared_formulas_union: set[str] = set()
            diffs_union: set[str] = set()
            base_q = anchor or (members[0] if members else {})

            for m in sorted(members, key=lambda x: (-(x.get("examYear") or 0), x.get("paperSetCode") or "", x.get("originalQNo") or "")):
                comb_set, p_code, s_num = parse_paper_code_and_set(
                    m.get("paperSetCode") or "",
                    m.get("paperCode") or "",
                    m.get("setNumber") or "",
                )
                p_num = int(m.get("pageNumber") or 0)
                p_ref = m.get("pageRef") or (f"Page {p_num}" if p_num else "")
                if anchor and m.get("id") != base_q.get("id"):
                    pm = _score_pair_similarity(
                        base_q.get("questionText") or "",
                        m.get("questionText") or "",
                        chapter_a=base_q.get("chapter") or "",
                        chapter_b=m.get("chapter") or "",
                        topic_a=base_q.get("topic") or "",
                        topic_b=m.get("topic") or "",
                        emb_a=base_q.get("semanticEmbedding") or None,
                        emb_b=m.get("semanticEmbedding") or None,
                    )
                    if kind_label == "Exact repetition":
                        pair_conf = 1.0 if pm["exactFpMatch"] else round((0.45 * pm["seqSim"] + 0.35 * pm["semanticCosine"] + 0.20 * pm["lexSim"]), 3)
                        pair_ev = (
                            f"Exact normalized match (sem={pm['semanticCosine']:.2f}, seq={pm['seqSim']:.2f})"
                            if pm["exactFpMatch"]
                            else f"Near-identical wording (sem={pm['semanticCosine']:.2f}, seq={pm['seqSim']:.2f}, lex={pm['lexSim']:.2f})"
                        )
                    elif kind_label == "Conceptual repetition":
                        b_low = str(base_q.get("questionText") or "").lower()
                        m_low = str(m.get("questionText") or "").lower()
                        sh_anc = [anc for anc in _NAMED_CONCEPT_ANCHORS if anc in b_low and anc in m_low]
                        pair_conf = min(
                            0.96,
                            round(
                                0.50 * pm["semanticCosine"]
                                + 0.25 * pm["strSim"]
                                + 0.15 * pm["lexSim"]
                                + (0.14 if sh_anc else 0.0)
                                + (0.06 if pm["sameChapter"] else 0.0)
                                + (0.04 if pm["sameTopic"] else 0.0),
                                3,
                            ),
                        )
                        pair_ev = f"Shared concepts [{', '.join(pm['sharedConcepts'][:4]) or 'core theme'}] (sem={pm['semanticCosine']:.2f}, struct={pm['strSim']:.2f})"
                    else:
                        pair_conf = min(0.90, round(0.55 + 0.25 * pm["strSim"] + 0.10 * pm["semanticCosine"], 3))
                        pair_ev = f"Shared exam format '{m.get('patternTag') or pm['patternTag']}' ({m.get('questionType') or 'Subjective'}, {m.get('marks') or 1}M)"
                    confs.append(pair_conf)
                    shared_concepts_union.update(pm["sharedConcepts"])
                    shared_formulas_union.update(pm["sharedFormulas"])
                    diffs_union.update(pm["conflicts"])
                else:
                    pair_conf = 1.0 if kind_label == "Exact repetition" else float(m.get("matchConfidence") or 0.0)
                    pair_ev = (m.get("matchEvidence") or {}).get("summary") or f"Anchor record for {kind_label}"

                yr_val = m.get("examYear")
                refs.append(
                    {
                        "id": m["id"],
                        "year": yr_val,
                        "paperCode": p_code or comb_set or "Unspecified",
                        "setNumber": s_num or "",
                        "paperSetCode": comb_set or "Unspecified",
                        "qNo": m.get("originalQNo") or "Q?",
                        "sourcePdf": m.get("sourcePdf") or "Upload",
                        "pageNumber": p_num,
                        "pageRef": p_ref,
                        "matchCategory": kind_label,
                        "matchingConfidence": round(pair_conf, 3),
                        "supportingEvidence": pair_ev,
                        "label": (
                            f"{yr_val or 'Year N/A'} - {p_code or comb_set or m.get('sourcePdf') or 'Code N/A'}"
                            f"{f' Set {s_num}' if s_num else ''} ({m.get('originalQNo') or 'Q?'}, "
                            f"{m.get('sourcePdf') or 'Upload'} {p_ref or 'Page ?'})"
                        ),
                    }
                )

            avg_conf = round(sum(confs) / len(confs), 3) if confs else (1.0 if (kind_label == "Exact repetition" and len(members) > 1) else 0.0)
            ev_obj = {
                "category": kind_label,
                "confidence": avg_conf,
                "sharedConcepts": sorted(shared_concepts_union)[:6],
                "sharedFormulas": sorted(shared_formulas_union)[:4],
                "variantDifferences": sorted(diffs_union)[:3],
                "summary": (
                    refs[0]["supportingEvidence"]
                    if len(refs) == 1
                    else f"{kind_label} across {len(members)} appearance(s): avg confidence {avg_conf:.2f}; shared [{', '.join(sorted(shared_concepts_union)[:5]) or 'verified source structure'}]"
                ) if refs else "No matched peers",
            }
            return refs, avg_conf, ev_obj

        def _summarize_category_occurrences(
            members: list[dict[str, Any]],
            kind_label: str,
            anchor: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            refs, avg_conf, ev_obj = _build_source_refs(members, kind_label, anchor=anchor)
            year_groups: dict[int, list[dict[str, Any]]] = {}
            for rf in refs:
                if rf.get("year"):
                    year_groups.setdefault(int(rf["year"]), []).append(rf)
            ordered_years = sorted(year_groups.keys())
            multi_set_breakdown = []
            for yr in ordered_years:
                items_y = year_groups[yr]
                multi_set_breakdown.append(
                    {
                        "year": yr,
                        "paperSetCount": len(items_y),
                        "multiSetInSameYear": len(items_y) > 1,
                        "sets": [it["paperSetCode"] for it in items_y],
                        "qNos": [it["qNo"] for it in items_y],
                        "sources": [it["sourcePdf"] for it in items_y],
                    }
                )
            same_year_multi_years = [b["year"] for b in multi_set_breakdown if b["multiSetInSameYear"]]
            return {
                "matchCategory": kind_label,
                "totalPaperSetAppearances": len(members),
                "totalDistinctYears": len(ordered_years),
                "examinationYears": ordered_years,
                "appearsAcrossDifferentYears": len(ordered_years) > 1,
                "sameYearMultiSetYears": same_year_multi_years,
                "extraSetsWithinSameYear": max(0, sum(len(year_groups[y]) for y in ordered_years) - len(ordered_years)),
                "sameYearMultiSetBreakdown": multi_set_breakdown,
                "originalQuestionNumbers": [rf["qNo"] for rf in refs],
                "paperCodes": [rf["paperCode"] for rf in refs],
                "setNumbers": [rf["setNumber"] for rf in refs],
                "paperSetCodes": [rf["paperSetCode"] for rf in refs],
                "sourcePdfs": [rf["sourcePdf"] for rf in refs],
                "pageRefs": [rf["pageRef"] for rf in refs],
                "matchingConfidence": avg_conf,
                "supportingEvidence": ev_obj,
                "sourceReferences": refs,
            }

        exact_dup_list: list[dict[str, Any]] = []
        for ecid, members in exact_clusters.items():
            if len(members) > 1:
                cat_summary = _summarize_category_occurrences(members, "Exact repetition", anchor=members[0])
                exact_dup_list.append(
                    {
                        "clusterId": ecid,
                        "category": "Exact repetition",
                        "matchCategory": "Exact repetition",
                        "canonicalQuestion": members[0]["questionText"][:200],
                        "chapter": members[0]["chapter"],
                        "topic": members[0]["topic"],
                        "exactRepetitionCount": cat_summary["totalPaperSetAppearances"],
                        "totalPaperSetAppearances": cat_summary["totalPaperSetAppearances"],
                        "distinctYearsCount": cat_summary["totalDistinctYears"],
                        "years": cat_summary["examinationYears"],
                        **{k: cat_summary[k] for k in (
                            "appearsAcrossDifferentYears",
                            "sameYearMultiSetYears",
                            "extraSetsWithinSameYear",
                            "sameYearMultiSetBreakdown",
                            "originalQuestionNumbers",
                            "paperCodes",
                            "setNumbers",
                            "paperSetCodes",
                            "sourcePdfs",
                            "pageRefs",
                            "matchingConfidence",
                            "supportingEvidence",
                            "sourceReferences",
                        )},
                    }
                )
        exact_dup_list.sort(key=lambda x: (-x["exactRepetitionCount"], -x["distinctYearsCount"]))

        conceptual_list: list[dict[str, Any]] = []
        for ccid, members in concept_clusters.items():
            # Strictly deduplicate identical phrasing copies so Conceptual clusters NEVER double-count exact duplicates
            distinct_by_ecid: dict[str, dict[str, Any]] = {}
            for m in members:
                ecid_m = m.get("exactClusterId") or m["fingerprint"]
                if ecid_m not in distinct_by_ecid:
                    distinct_by_ecid[ecid_m] = m
            variant_reps = list(distinct_by_ecid.values())
            if len(variant_reps) > 1:
                cat_summary = _summarize_category_occurrences(variant_reps, "Conceptual repetition", anchor=variant_reps[0])
                conceptual_list.append(
                    {
                        "clusterId": ccid,
                        "category": "Conceptual repetition",
                        "matchCategory": "Conceptual repetition",
                        "concept": variant_reps[0]["topic"] or variant_reps[0]["chapter"],
                        "chapter": variant_reps[0]["chapter"],
                        "canonicalQuestion": variant_reps[0]["questionText"][:200],
                        "conceptualRepetitionCount": cat_summary["totalPaperSetAppearances"],
                        "totalPaperSetAppearances": cat_summary["totalPaperSetAppearances"],
                        "distinctYearsCount": cat_summary["totalDistinctYears"],
                        "years": cat_summary["examinationYears"],
                        **{k: cat_summary[k] for k in (
                            "appearsAcrossDifferentYears",
                            "sameYearMultiSetYears",
                            "extraSetsWithinSameYear",
                            "sameYearMultiSetBreakdown",
                            "originalQuestionNumbers",
                            "paperCodes",
                            "setNumbers",
                            "paperSetCodes",
                            "sourcePdfs",
                            "pageRefs",
                            "matchingConfidence",
                            "supportingEvidence",
                            "sourceReferences",
                        )},
                    }
                )
        conceptual_list.sort(key=lambda x: (-x["conceptualRepetitionCount"], -x["distinctYearsCount"]))

        # Category 3: Pattern Repetition clusters (similar question structure / format excluding exact/conceptual duplicates)
        pattern_clusters_map: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for r in rows:
            pat_tag = r.get("patternTag") or derive_question_pattern_tag(r.get("questionText") or "", r.get("questionType") or "", bool(r.get("hasDiagramOrTable")))
            qtype = str(r.get("questionType") or "Subjective").strip() or "Subjective"
            pattern_clusters_map.setdefault((pat_tag, qtype), []).append(r)

        pattern_cluster_list: list[dict[str, Any]] = []
        for (pat_tag, qtype), p_members in pattern_clusters_map.items():
            if len(p_members) > 1:
                cat_summary = _summarize_category_occurrences(p_members, "Pattern repetition", anchor=p_members[0])
                pattern_cluster_list.append(
                    {
                        "clusterId": f"pat_{hashlib.sha256((pat_tag + ':' + qtype).encode('utf-8')).hexdigest()[:10]}",
                        "category": "Pattern repetition",
                        "matchCategory": "Pattern repetition",
                        "patternTag": pat_tag,
                        "questionType": qtype,
                        "patternRepetitionCount": cat_summary["totalPaperSetAppearances"],
                        "totalPaperSetAppearances": cat_summary["totalPaperSetAppearances"],
                        "distinctYearsCount": cat_summary["totalDistinctYears"],
                        "years": cat_summary["examinationYears"],
                        **{k: cat_summary[k] for k in (
                            "appearsAcrossDifferentYears",
                            "sameYearMultiSetYears",
                            "extraSetsWithinSameYear",
                            "sameYearMultiSetBreakdown",
                            "originalQuestionNumbers",
                            "paperCodes",
                            "setNumbers",
                            "paperSetCodes",
                            "sourcePdfs",
                            "pageRefs",
                            "matchingConfidence",
                            "supportingEvidence",
                            "sourceReferences",
                        )},
                    }
                )
        pattern_cluster_list.sort(key=lambda x: (-x["patternRepetitionCount"], -x["distinctYearsCount"]))

        # Per-question full 3-category repetition index (Exact vs Conceptual vs Pattern — NEVER combined)
        q_rep_index: list[dict[str, Any]] = []
        seen_ecids: set[str] = set()
        for r in rows:
            ecid = r.get("exactClusterId") or r["clusterId"]
            if ecid in seen_ecids:
                continue
            seen_ecids.add(ecid)
            ccid = r.get("conceptualClusterId") or ecid
            pat_tag = r.get("patternTag") or derive_question_pattern_tag(r["questionText"], r.get("questionType") or "")
            qtype = str(r.get("questionType") or "Subjective").strip() or "Subjective"

            ex_members = exact_clusters.get(ecid, [r])
            con_members = [m for m in concept_clusters.get(ccid, [r]) if (m.get("exactClusterId") or m["clusterId"]) != ecid]
            excluded_ids = {m["id"] for m in ex_members} | {m["id"] for m in con_members}
            pat_members = [m for m in pattern_clusters_map.get((pat_tag, qtype), []) if m["id"] not in excluded_ids]

            ex_cat = _summarize_category_occurrences(ex_members, "Exact repetition", anchor=r)
            con_cat = _summarize_category_occurrences(con_members, "Conceptual repetition", anchor=r)
            pat_cat = _summarize_category_occurrences(pat_members, "Pattern repetition", anchor=r)

            if len(ex_members) > 1:
                primary_cat = "Exact repetition"
                primary_cat_obj = ex_cat
            elif len(con_members) > 0:
                primary_cat = "Conceptual repetition"
                primary_cat_obj = con_cat
            elif len(pat_members) > 0:
                primary_cat = "Pattern repetition"
                primary_cat_obj = pat_cat
            else:
                primary_cat = "Standalone historical PYQ"
                primary_cat_obj = ex_cat

            # Legacy compatibility field for test_16 (distinct years covered by exact/conceptual peers)
            combined_years_legacy = sorted({int(m["examYear"]) for m in (ex_members + con_members) if m.get("examYear")})
            q_rep_index.append(
                {
                    "id": r["id"],
                    "questionText": r["questionText"],
                    "chapter": r["chapter"],
                    "topic": r["topic"],
                    "marks": r["marks"],
                    "questionType": qtype,
                    "patternTag": pat_tag,
                    "matchCategory": primary_cat,
                    "matchingConfidence": primary_cat_obj["matchingConfidence"],
                    "supportingEvidence": primary_cat_obj["supportingEvidence"],
                    # Strictly separate 3 categories — never merged into a single combined repetition sum
                    "exactRepetition": ex_cat,
                    "conceptualRepetition": con_cat,
                    "patternRepetition": pat_cat,
                    "exactRepetitionCount": ex_cat["totalPaperSetAppearances"],
                    "exactDistinctYearsCount": ex_cat["totalDistinctYears"],
                    "exactYears": ex_cat["examinationYears"],
                    "conceptualRepetitionCount": con_cat["totalPaperSetAppearances"],
                    "conceptualDistinctYearsCount": con_cat["totalDistinctYears"],
                    "conceptualYears": con_cat["examinationYears"],
                    "patternRepetitionCount": pat_cat["totalPaperSetAppearances"],
                    "patternDistinctYearsCount": pat_cat["totalDistinctYears"],
                    "patternYears": pat_cat["examinationYears"],
                    "distinctYearsCount": len(combined_years_legacy),
                    "appearedYears": primary_cat_obj["examinationYears"] or ex_cat["examinationYears"],
                    "originalQNos": primary_cat_obj["originalQuestionNumbers"],
                    "paperCodes": primary_cat_obj["paperCodes"],
                    "setNumbers": primary_cat_obj["setNumbers"],
                    "paperSetCodes": primary_cat_obj["paperSetCodes"],
                    "sourcePdfs": primary_cat_obj["sourcePdfs"],
                    "pageRefs": primary_cat_obj["pageRefs"],
                    "sourceReferences": ex_cat["sourceReferences"] + con_cat["sourceReferences"],
                    "categoriesCombined": False,
                }
            )
        q_rep_index.sort(
            key=lambda x: (
                -(x["exactRepetitionCount"] if x["exactRepetitionCount"] > 1 else 0),
                -x["exactDistinctYearsCount"],
                -x["conceptualRepetitionCount"],
                -x["patternRepetitionCount"],
            )
        )

        most_repeated_questions: list[dict[str, Any]] = []
        for rec in q_rep_index:
            if rec.get("matchCategory") == "Standalone historical PYQ" and int(rec.get("exactRepetitionCount") or 0) <= 1:
                continue
            primary_obj = rec.get("exactRepetition") or {}
            if rec.get("matchCategory") == "Conceptual repetition":
                primary_obj = rec.get("conceptualRepetition") or primary_obj
            elif rec.get("matchCategory") == "Pattern repetition":
                primary_obj = rec.get("patternRepetition") or primary_obj
            primary_refs = primary_obj.get("sourceReferences") if isinstance(primary_obj, dict) else []
            primary_ev = primary_obj.get("supportingEvidence") if isinstance(primary_obj, dict) else {}
            most_repeated_questions.append(
                {
                    "id": rec.get("id"),
                    "questionText": rec.get("questionText"),
                    "chapter": rec.get("chapter"),
                    "topic": rec.get("topic"),
                    "marks": rec.get("marks"),
                    "questionType": rec.get("questionType"),
                    "patternTag": rec.get("patternTag"),
                    "matchCategory": rec.get("matchCategory"),
                    "matchingConfidence": primary_obj.get("matchingConfidence") if isinstance(primary_obj, dict) else rec.get("matchingConfidence"),
                    "exactRepetitionCount": rec.get("exactRepetitionCount", 0),
                    "conceptualRepetitionCount": rec.get("conceptualRepetitionCount", 0),
                    "patternRepetitionCount": rec.get("patternRepetitionCount", 0),
                    "distinctYearsCount": int(primary_obj.get("totalDistinctYears") or 0) if isinstance(primary_obj, dict) else rec.get("distinctYearsCount", 0),
                    "appearedYears": primary_obj.get("examinationYears") if isinstance(primary_obj, dict) else rec.get("appearedYears", []),
                    "sourceReferences": primary_refs or rec.get("sourceReferences") or [],
                    "supportingEvidence": primary_ev or rec.get("supportingEvidence") or {},
                }
            )
        most_repeated_questions = most_repeated_questions[:20]

        freq_list: list[dict[str, Any]] = []
        for concept, yr_map in concept_years.items():
            ordered_years = sorted(yr_map.keys())
            total_app = len(ordered_years)
            pct = round((total_app / max(1, paper_count)) * 100.0, 1)
            freq_list.append(
                {
                    "concept": concept,
                    "appearances": [{"year": y, "sets": sorted(yr_map[y])} for y in ordered_years],
                    "yearsList": ordered_years,
                    "totalVerifiedAppearances": total_app,
                    "frequencyPercent": min(100.0, pct),
                    "calculationNote": f"{total_app} verified appearance year(s) across {paper_count} main-board papers ({win_start}–{win_end})",
                }
            )
        freq_list.sort(key=lambda x: (-x["totalVerifiedAppearances"], x["concept"]))

        ch_list = [
            {
                "chapter": c["chapter"],
                "questionCount": c["questions"],
                "totalMarks": round(c["totalMarks"], 1),
                "yearsSeen": sorted(c["years"]),
                "sharePercent": round((c["questions"] / max(1, len(rows))) * 100.0, 1),
            }
            for c in sorted(chapter_counts.values(), key=lambda x: (-x["totalMarks"], -x["questions"]))
        ]

        topic_list = [
            {
                "chapter": t["chapter"],
                "topic": t["topic"],
                "questionCount": t["questions"],
                "yearsSeen": sorted(t["years"]),
            }
            for t in sorted(topic_counts.values(), key=lambda x: (-x["questions"], x["chapter"]))
        ]

        qtype_list = [
            {"questionType": k, "count": v, "sharePercent": round((v / max(1, len(rows))) * 100.0, 1)}
            for k, v in sorted(qtype_counts.items(), key=lambda kv: -kv[1])
        ]

        pattern_summary = [
            {
                "pattern": p["pattern"],
                "count": p["count"],
                "sharePercent": round((p["count"] / max(1, len(rows))) * 100.0, 1),
                "yearsSeen": sorted(p["years"]),
            }
            for p in sorted(pattern_counts.values(), key=lambda x: -x["count"])
        ]

        var_clusters = []
        combined_clusters: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            cid_key = r.get("conceptualClusterId") or r["clusterId"]
            combined_clusters.setdefault(cid_key, []).append(r)
        for cid, members in combined_clusters.items():
            if len(members) > 1:
                var_clusters.append(
                    {
                        "clusterId": cid,
                        "canonicalQuestion": members[0]["questionText"][:180],
                        "chapter": members[0]["chapter"],
                        "appearances": len(members),
                        "years": sorted({m["examYear"] for m in members if m.get("examYear")}),
                        "variations": [
                            {
                                "id": m["id"],
                                "year": m["examYear"],
                                "set": m["paperSetCode"],
                                "qNo": m["originalQNo"],
                                "pageRef": m["pageRef"],
                                "kind": m["repetitionKind"],
                                "text": m["questionText"],
                            }
                            for m in members
                        ],
                    }
                )
        var_clusters.sort(key=lambda x: -x["appearances"])

        return {
            "sufficientData": True,
            "status": "Evidence Verified",
            "verifiedQuestionCount": len(rows),
            "approvedVerifiedCount": len(verified_clean_rows),
            "flaggedReviewCount": len(flagged_rows),
            "verifiedPaperCount": paper_count,
            "distinctYears": distinct_years,
            "sourceDocuments": source_docs,
            "sourceDocumentsDetailed": src_docs_detailed,
            "authenticityBreakdown": auth_breakdown,
            "windowInfo": window_info,
            "ocrSummary": ocr_summary,
            "calculationMethod": (
                f"Frequency % = (Verified distinct appearance years inside {win_start}–{win_end} / Total documented MAIN BOARD papers) × 100. "
                "Sample/compartment/coaching uploads are excluded; Exact Repetition and Conceptual Repetition are tracked strictly separately."
            ),
            "conceptFrequencies": freq_list[:25],
            "chapterDistribution": ch_list,
            "topicDistribution": topic_list[:40],
            "questionTypeDistribution": qtype_list,
            "patternRepetitionSummary": pattern_summary,
            "patternClusters": pattern_cluster_list[:25],
            "exactDuplicateClusters": exact_dup_list[:25],
            "conceptualClusters": conceptual_list[:25],
            "questionRepetitionIndex": q_rep_index[:50],
            "mostRepeatedQuestions": most_repeated_questions,
            "variationClusters": var_clusters[:25],
            "categoriesCombined": False,
        }

    def select_research_candidates(
        self,
        *,
        mode: str = "HIGH MOCK",
        exam_name: str,
        subject: str,
        deleted_patterns: list[str] | None = None,
        window_years: int = 15,
        end_year: int = 2026,
        limit: int = 18,
    ) -> dict[str, Any]:
        """
        Evidence-based candidate selector supporting ALL sample-paper modes strictly from MAIN BOARD PYQs.
        Attaches full separated Exact vs Conceptual historical appearance records on each candidate.
        """
        win_yrs = max(3, min(int(window_years or 15), 25))
        win_end = int(end_year or 2026)
        win_start = win_end - win_yrs + 1

        all_rows = self.list_questions(exam_name=exam_name, subject=subject, source_kind="verified_pyq", limit=1500)
        rows = [
            r for r in all_rows
            if r.get("verificationStatus") != "rejected"
            and r.get("docAuthenticityStatus") != AUTH_REJECTED
            and (r.get("paperCategory") or "main_board") == "main_board"
            and (not r.get("examYear") or (win_start <= int(r["examYear"]) <= win_end))
            and not r.get("needsManualReview")
            and not contains_hindi_text(r.get("questionText") or "")
        ]
        if not rows:
            return {"candidates": [], "omittedDeletedCount": 0, "mode": mode}

        del_res = [re.compile(p, re.IGNORECASE) for p in (deleted_patterns or [])]
        ex_groups: dict[str, list[dict[str, Any]]] = {}
        con_groups: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            ex_groups.setdefault(r.get("exactClusterId") or r["clusterId"], []).append(r)
            con_groups.setdefault(r.get("conceptualClusterId") or r["clusterId"], []).append(r)

        mode_up = str(mode or "HIGH MOCK").upper()

        def _score_row(r: dict[str, Any]) -> tuple[float, int]:
            txt = (r.get("questionText") or "").lower()
            qtype = (r.get("questionType") or "").lower()
            diff = (r.get("difficulty") or "Medium").lower()
            ecid = r.get("exactClusterId") or r["clusterId"]
            ccid = r.get("conceptualClusterId") or ecid
            ex_cnt = len(ex_groups.get(ecid, []))
            con_cnt = len([m for m in con_groups.get(ccid, []) if (m.get("exactClusterId") or m["clusterId"]) != ecid])
            ex_yrs = len({m["examYear"] for m in ex_groups.get(ecid, []) if m.get("examYear")})
            con_yrs = len({m["examYear"] for m in con_groups.get(ccid, []) if m.get("examYear")})
            ver_bonus = 2.0 if r.get("verificationStatus") == "verified" else 0.0

            if "REPEATED" in mode_up:
                return (ex_yrs * 14.0 + ex_cnt * 6.0 + con_yrs * 4.0 + ver_bonus, r.get("examYear") or 0)
            if "CONCEPTUAL" in mode_up:
                return (con_yrs * 10.0 + con_cnt * 5.0 + (4.0 if any(k in txt for k in ("explain", "why", "state", "derive", "interpret")) else 0.0) + ver_bonus, r.get("examYear") or 0)
            if "PREDICTED" in mode_up:
                recency = 4.0 if (r.get("examYear") or 0) >= (win_end - 3) else 1.0
                return ((ex_yrs + con_yrs) * 6.0 + recency + ver_bonus, r.get("examYear") or 0)
            if "COMPETENCY" in mode_up:
                comp_hits = sum(1 for kw in ("assertion", "reason", "case", "explain", "why", "justify", "deduce", "graph", "application", "real") if kw in txt or kw in qtype)
                return (comp_hits * 5.0 + ver_bonus + ex_yrs + con_yrs, r.get("examYear") or 0)
            if "NUMERICAL" in mode_up or "MULTI-STEP" in mode_up:
                num_hits = sum(1 for kw in ("calculate", "evaluate", "find", "determine", "solve", "integrate", "differentiate", "derive", "compute") if kw in txt)
                digit_bonus = 3.0 if re.search(r"\d", txt) else 0.0
                return (num_hits * 4.0 + digit_bonus + ver_bonus + float(r.get("marks") or 1), r.get("examYear") or 0)
            if "RANK" in mode_up or "BOOSTER" in mode_up:
                diff_bonus = 8.0 if "hard" in diff else (3.0 if float(r.get("marks") or 1) >= 4 else 0.0)
                return (diff_bonus + ver_bonus + float(r.get("marks") or 1), r.get("examYear") or 0)
            bal_bonus = 4.0 if "medium" in diff else 2.0
            return (bal_bonus + (ex_yrs + con_yrs) * 1.5 + ver_bonus, r.get("examYear") or 0)

        ranked = sorted(rows, key=_score_row, reverse=True)
        selected: list[dict[str, Any]] = []
        seen_clusters: set[str] = set()
        seen_concept_pairs: set[tuple[str, str]] = set()
        omitted_deleted = 0

        for r in ranked:
            q_text = r["questionText"]
            if any(dre.search(q_text) for dre in del_res):
                omitted_deleted += 1
                continue
            ecid = r.get("exactClusterId") or r["clusterId"]
            if ecid in seen_clusters:
                continue
            pair = (r["chapter"].lower(), r["topic"].lower()) if r["topic"] else (r["chapter"].lower(), r["archetypeSig"][:40])
            if "REPEATED" not in mode_up and pair in seen_concept_pairs:
                continue
            seen_clusters.add(ecid)
            seen_concept_pairs.add(pair)

            ccid = r.get("conceptualClusterId") or ecid
            ex_members = ex_groups.get(ecid, [r])
            con_members = [m for m in con_groups.get(ccid, []) if (m.get("exactClusterId") or m["clusterId"]) != ecid]
            combined = ex_members + con_members
            yrs_sorted = sorted({int(m["examYear"]) for m in combined if m.get("examYear")}, reverse=True)
            ex_yrs_sorted = sorted({int(m["examYear"]) for m in ex_members if m.get("examYear")}, reverse=True)
            con_yrs_sorted = sorted({int(m["examYear"]) for m in con_members if m.get("examYear")}, reverse=True)
            refs = [
                {
                    "year": m.get("examYear"),
                    "paperCode": m.get("paperCode") or m.get("paperSetCode") or "Code N/A",
                    "setNumber": m.get("setNumber") or "",
                    "paperSetCode": m.get("paperSetCode") or "Set N/A",
                    "qNo": m.get("originalQNo") or "Q?",
                    "sourcePdf": m.get("sourcePdf") or "Upload",
                    "pageRef": m.get("pageRef") or (f"Page {m.get('pageNumber')}" if m.get("pageNumber") else ""),
                    "matchCategory": "Exact repetition" if (m.get("exactClusterId") or m.get("clusterId")) == ecid else "Conceptual repetition",
                    "label": f"{m.get('examYear') or 'Year N/A'} - {m.get('paperSetCode') or m.get('sourcePdf') or 'Set N/A'} ({m.get('originalQNo') or 'Q?'})",
                }
                for m in sorted(combined, key=lambda x: (-(x.get("examYear") or 0), x.get("paperSetCode") or ""))
            ]
            enriched = dict(r)
            enriched["historicalAppearances"] = len(combined)
            enriched["historicalYears"] = yrs_sorted
            enriched["historicalRecord"] = {
                "appearedYears": yrs_sorted,
                "totalDistinctYears": len(yrs_sorted),
                "exactYears": ex_yrs_sorted,
                "exactDistinctYears": len(ex_yrs_sorted),
                "conceptualYears": con_yrs_sorted,
                "conceptualDistinctYears": len(con_yrs_sorted),
                "exactRepetitionCount": len(ex_members),
                "conceptualRepetitionCount": len(con_members),
                "patternTag": r.get("patternTag") or derive_question_pattern_tag(q_text, r.get("questionType") or ""),
                "sourceReferences": refs,
                "categoriesCombined": False,
            }
            selected.append(enriched)
            if len(selected) >= limit:
                break

        return {"candidates": selected, "omittedDeletedCount": omitted_deleted, "mode": mode}

    def select_diverse_candidates(self, *, exam_name: str, subject: str, deleted_patterns: list[str] = None, limit: int = 25) -> list[dict[str, Any]]:
        """Backwards-compatible wrapper returning diverse candidate list."""
        res = self.select_research_candidates(
            mode="HIGH MOCK",
            exam_name=exam_name,
            subject=subject,
            deleted_patterns=deleted_patterns,
            limit=limit,
        )
        return res["candidates"]

    def preview_document_extraction(
        self,
        *,
        filename: str,
        raw_bytes: bytes | None = None,
        plain_text: str = "",
        mime_type: str = "",
        exam_name: str,
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_category: str = "",
        page_numbers: list[int] | None = None,
        rendered_pages: dict[int, bytes] | None = None,
        llm_extract_text_fn: Callable[[str, str], list[dict[str, Any]]] | None = None,
        llm_ocr_fn: Callable[[bytes, str, str], list[dict[str, Any]]] | None = None,
        llm_page_fn: Callable[[str, bytes | None, str, str], list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        """
        Stage 1 (Non-destructive Preview): Extract English-Only questions AND high-DPI diagram crops
        from bilingual Hindi+English PDF/image/text WITHOUT committing to SQLite yet.
        Returns side-by-side high-resolution page previews + cropped diagram PNGs + audit flags.
        """
        fname_low = str(filename or "").lower()
        preview_pages: list[dict[str, Any]] = []
        total_pages = 1
        ocr_used = False
        rendered_pages = dict(rendered_pages or {})

        def _attach_page_crops(items_list: list[dict[str, Any]], page_img_bytes: bytes | None, p_num: int = 1) -> list[dict[str, Any]]:
            return self._attach_page_crops_shared(items_list, page_img_bytes, filename, p_num, preserve_svg=False)

        if raw_bytes or rendered_pages:
            is_pdf = fname_low.endswith(".pdf") or mime_type == "application/pdf"
            reader_ok = None
            if is_pdf and PdfReader is not None and raw_bytes:
                try:
                    reader_ok = PdfReader(io.BytesIO(raw_bytes))
                except Exception:
                    reader_ok = None
            if is_pdf and raw_bytes and (reader_ok is not None or count_pdf_pages_native(raw_bytes) > 0):
                total_pages = len(reader_ok.pages) if reader_ok is not None else count_pdf_pages_native(raw_bytes)
                target_pages = (
                    [p for p in page_numbers if 1 <= p <= total_pages]
                    if page_numbers
                    else list(range(1, total_pages + 1))
                )
                sparse_pages: list[int] = []
                sparse_imgs: dict[int, bytes] = {}
                for p_num in target_pages:
                    has_vis = False
                    if reader_ok is not None and 1 <= p_num <= len(reader_ok.pages):
                        p_txt, has_vis = self._extract_pdf_page_text_and_visuals(reader_ok.pages[p_num - 1])
                    else:
                        p_txt = ""
                    p_ref = f"Page {p_num}"
                    render_dpi = 280 if (has_vis or len(p_txt) < 80) else 240
                    page_png = rendered_pages.get(p_num) or render_pdf_page_png(raw_bytes, p_num, dpi=render_dpi)
                    page_preview_url = (
                        f"data:image/png;base64,{base64.b64encode(page_png).decode('ascii')}"
                        if page_png
                        else ""
                    )

                    if llm_page_fn and page_png:
                        ocr_used = ocr_used or len(p_txt) < 60
                        raw_items = llm_page_fn(p_txt, page_png, "image/png", p_ref)
                        _attach_page_crops(raw_items, page_png, p_num)
                        audited = [audit_bilingual_english_only({**it, "pageRef": it.get("pageRef") or p_ref, "pageNumber": p_num}) for it in raw_items]
                        preview_pages.append(
                            {
                                "pageNumber": p_num,
                                "pageRef": p_ref,
                                "originalExcerpt": p_txt[:3500] or f"[High-DPI rendered {p_ref}]",
                                "pageImagePreview": page_preview_url,
                                "hasDevanagariOnOriginalPage": contains_hindi_text(p_txt) or len(p_txt) < 60,
                                "extractedQuestions": audited,
                            }
                        )
                    elif len(p_txt) < 60:
                        sparse_pages.append(p_num)
                        if page_png:
                            sparse_imgs[p_num] = page_png
                        if llm_ocr_fn and not page_png:
                            continue  # handled by full-PDF OCR below
                        preview_pages.append(
                            {
                                "pageNumber": p_num,
                                "pageRef": p_ref,
                                "originalExcerpt": p_txt or "[Scanned / image-based page with minimal embedded text]",
                                "pageImagePreview": page_preview_url,
                                "hasDevanagariOnOriginalPage": contains_hindi_text(p_txt),
                                "extractedQuestions": [
                                    audit_bilingual_english_only(
                                        {
                                            "originalQNo": "?",
                                            "questionText": "[SCANNED PAGE — RUN WITH NEMOTRON API KEY FOR MULTIMODAL OCR]",
                                            "pageRef": p_ref,
                                            "pageNumber": p_num,
                                            "extractionConfidence": 0.1,
                                            "englishMissingOrUnreadable": True,
                                        }
                                    )
                                ],
                            }
                        )
                    else:
                        raw_items = (
                            llm_extract_text_fn(p_txt, p_ref)
                            if llm_extract_text_fn
                            else fallback_extract_bilingual_page_text(p_txt, p_ref)
                        )
                        _attach_page_crops(raw_items, page_png, p_num)
                        audited = [audit_bilingual_english_only({**it, "pageRef": it.get("pageRef") or p_ref, "pageNumber": p_num}) for it in raw_items]
                        preview_pages.append(
                            {
                                "pageNumber": p_num,
                                "pageRef": p_ref,
                                "originalExcerpt": p_txt[:3500],
                                "pageImagePreview": page_preview_url,
                                "hasDevanagariOnOriginalPage": contains_hindi_text(p_txt),
                                "extractedQuestions": audited,
                            }
                        )

                if sparse_pages and llm_ocr_fn:
                    ocr_used = True
                    for idx_s in range(0, len(sparse_pages), 3):
                        chunk_sp = sparse_pages[idx_s : idx_s + 3]
                        p_label = f"Pages {','.join(str(x) for x in chunk_sp)}"
                        ocr_items = llm_ocr_fn(raw_bytes, "application/pdf", p_label)
                        first_sp = chunk_sp[0]
                        _attach_page_crops(ocr_items, sparse_imgs.get(first_sp), first_sp)
                        audited = [audit_bilingual_english_only({**it, "pageNumber": it.get("pageNumber") or first_sp}) for it in ocr_items]
                        preview_pages.append(
                            {
                                "pageNumber": chunk_sp[0],
                                "pageRef": p_label,
                                "originalExcerpt": f"[Multimodal OCR processed scanned {p_label} of {filename}]",
                                "pageImagePreview": (
                                    f"data:image/png;base64,{base64.b64encode(sparse_imgs[first_sp]).decode('ascii')}"
                                    if sparse_imgs.get(first_sp)
                                    else ""
                                ),
                                "hasDevanagariOnOriginalPage": True,
                                "extractedQuestions": audited,
                            }
                        )
            elif rendered_pages and llm_page_fn:
                ocr_used = True
                total_pages = max(rendered_pages.keys())
                for p_num in sorted(rendered_pages.keys()):
                    p_ref = f"Page {p_num}"
                    page_png = rendered_pages[p_num]
                    raw_items = llm_page_fn("", page_png, "image/png", p_ref)
                    _attach_page_crops(raw_items, page_png, p_num)
                    audited = [audit_bilingual_english_only({**it, "pageRef": it.get("pageRef") or p_ref, "pageNumber": p_num}) for it in raw_items]
                    preview_pages.append(
                        {
                            "pageNumber": p_num,
                            "pageRef": p_ref,
                            "originalExcerpt": f"[High-DPI rendered {p_ref} of {filename}]",
                            "pageImagePreview": f"data:image/png;base64,{base64.b64encode(page_png).decode('ascii')}",
                            "hasDevanagariOnOriginalPage": True,
                            "extractedQuestions": audited,
                        }
                    )
            elif raw_bytes and llm_ocr_fn:
                ocr_used = True
                mtype = mime_type or ("application/pdf" if is_pdf else "image/png" if fname_low.endswith(".png") else "image/jpeg")
                ocr_items = llm_ocr_fn(raw_bytes, mtype, "Scanned Document")
                _attach_page_crops(ocr_items, raw_bytes if mtype.startswith("image/") else None, 1)
                audited = [audit_bilingual_english_only(it) for it in ocr_items]
                img_prev = (
                    f"data:{mtype};base64,{base64.b64encode(raw_bytes).decode('ascii')}"
                    if mtype.startswith("image/")
                    else ""
                )
                preview_pages.append(
                    {
                        "pageNumber": 1,
                        "pageRef": "Scanned Document",
                        "originalExcerpt": f"[Multimodal OCR processed {filename}]",
                        "pageImagePreview": img_prev,
                        "hasDevanagariOnOriginalPage": True,
                        "extractedQuestions": audited,
                    }
                )
        elif plain_text.strip():
            raw_items = (
                llm_extract_text_fn(plain_text.strip(), "Text Input")
                if llm_extract_text_fn
                else fallback_extract_bilingual_page_text(plain_text.strip(), "Text Input")
            )
            audited = [audit_bilingual_english_only({**it, "pageRef": it.get("pageRef") or "Text Input", "pageNumber": 1}) for it in raw_items]
            preview_pages.append(
                {
                    "pageNumber": 1,
                    "pageRef": "Text Input",
                    "originalExcerpt": plain_text.strip()[:3500],
                    "pageImagePreview": "",
                    "hasDevanagariOnOriginalPage": contains_hindi_text(plain_text),
                    "extractedQuestions": audited,
                }
            )

        all_extracted: list[dict[str, Any]] = []
        dev_remaining = 0
        flagged_cnt = 0
        hindi_excluded_lines = 0
        for pg in preview_pages:
            for q in pg["extractedQuestions"]:
                q["examName"] = exam_name
                q["subject"] = subject
                q["examYear"] = q.get("examYear") or exam_year
                q["academicSession"] = q.get("academicSession") or academic_session
                q["paperSetCode"] = q.get("paperSetCode") or paper_set_code
                q["sourcePdf"] = filename or "Uploaded Document"
                if q.get("containsRemainingHindi"):
                    dev_remaining += 1
                if q.get("needsManualReview"):
                    flagged_cnt += 1
                hindi_excluded_lines += int(q.get("hindiLinesStripped") or 0)
                all_extracted.append(q)

        eff_cat = detect_paper_category(filename, plain_text, paper_category)
        completed_preview = sum(1 for pg in preview_pages if pg.get("extractedQuestions"))
        failed_preview = sum(1 for pg in preview_pages if pg.get("failed"))
        needs_rev_preview = sum(1 for pg in preview_pages if any(q.get("needsManualReview") for q in (pg.get("extractedQuestions") or [])))
        cov_pct = round(((len(preview_pages) - failed_preview - needs_rev_preview) / max(1, total_pages)) * 100.0, 1)
        if (total_pages > len(preview_pages) or failed_preview or needs_rev_preview) and cov_pct >= 100.0:
            cov_pct = 99.9
        return {
            "sourcePdf": filename or "Uploaded Document",
            "paperCategory": eff_cat,
            "excludedFromMainFrequency": eff_cat != "main_board",
            "totalPages": total_pages,
            "testedPageCount": len(preview_pages),
            "ocrUsed": ocr_used,
            "extractedCount": len(all_extracted),
            "flaggedCount": flagged_cnt,
            "devanagariRemainingCount": dev_remaining,
            "hindiSegmentsExcluded": hindi_excluded_lines,
            "coverageSummary": {
                "totalPages": total_pages,
                "completedPages": max(0, len(preview_pages) - failed_preview - needs_rev_preview),
                "pendingPages": max(0, total_pages - len(preview_pages)),
                "failedPages": failed_preview,
                "needsReviewPages": needs_rev_preview,
                "coveragePercent": cov_pct,
            },
            "previewPages": preview_pages,
            "questions": all_extracted,
        }

    def commit_reviewed_questions(
        self,
        *,
        questions: list[dict[str, Any]],
        filename: str,
        board: str,
        exam_name: str,
        level_class: str = "",
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_code: str = "",
        set_number: str = "",
        paper_category: str = "",
        official_evidence_url: str = "",
        official_evidence_ref: str = "",
        explicit_authenticity_status: str = "",
        raw_bytes: bytes | None = None,
        total_pages: int = 1,
        ocr_used: bool = False,
        approve_clean: bool = True,
    ) -> dict[str, Any]:
        """Stage 2: Archive original source file and commit user-approved English-only questions into SQLite PYQ Bank."""
        eff_cat = detect_paper_category(filename, "", paper_category)
        comb_set, parsed_pcode, parsed_set = parse_paper_code_and_set(paper_set_code, paper_code, set_number)
        off_ev = validate_official_evidence(official_url=official_evidence_url, official_ref=official_evidence_ref)
        arch_path, sha_val = self.archive_source_document(filename, raw_bytes)
        auth_status, auth_reason = classify_document_authenticity(
            paper_category=eff_cat,
            archive_pdf_path=arch_path,
            file_sha256=sha_val,
            db_root_dir=self.db_path.parent,
            exam_year=exam_year,
            subject=subject,
            paper_code=parsed_pcode,
            set_number=parsed_set,
            official_evidence=off_ev,
            explicit_status=explicit_authenticity_status,
        )
        doc_rec = self._upsert_source_document(
            source_pdf=filename or "Approved Document",
            board=board,
            exam_name=exam_name,
            subject=subject,
            exam_year=exam_year,
            academic_session=academic_session,
            paper_set_code=comb_set,
            paper_code=parsed_pcode,
            set_number=parsed_set,
            paper_category=eff_cat,
            archive_pdf_path=arch_path,
            file_sha256=sha_val,
            authenticity_status=auth_status,
            authenticity_reason=auth_reason,
            official_evidence=off_ev,
            total_pages=total_pages,
        )
        store_res = self.add_questions(
            questions,
            default_board=board,
            default_exam=exam_name,
            default_level=level_class,
            default_subject=subject,
            default_session=academic_session,
            default_source_pdf=filename or "Approved Document",
            default_paper_category=eff_cat,
            default_paper_code=parsed_pcode,
            default_set_number=parsed_set,
            default_doc_authenticity=auth_status,
            default_official_evidence=off_ev,
            archive_pdf_path=arch_path,
            file_sha256=sha_val,
            source_kind="verified_pyq",
            auto_verify_clean=approve_clean,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO ingest_jobs (
                    source_pdf, board, exam_name, subject, exam_year, paper_set_code, paper_code, set_number,
                    paper_category, archive_pdf_path, file_sha256, authenticity_status, total_pages, extracted_count, ocr_used, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    filename or "Text/Upload",
                    board,
                    exam_name,
                    subject,
                    exam_year,
                    comb_set,
                    parsed_pcode,
                    parsed_set,
                    eff_cat,
                    arch_path,
                    sha_val,
                    auth_status,
                    total_pages,
                    store_res["inserted"],
                    1 if ocr_used else 0,
                    time.time(),
                ),
            )
        return {
            "sourcePdf": filename or "Approved Document",
            "paperCategory": eff_cat,
            "paperCode": parsed_pcode,
            "setNumber": parsed_set,
            "authenticityStatus": auth_status,
            "authenticityReason": auth_reason,
            "sourceDocument": doc_rec,
            "excludedFromMainFrequency": eff_cat != "main_board" or auth_status == AUTH_REJECTED,
            "archivePdfPath": arch_path,
            "totalPages": total_pages,
            "ocrUsed": ocr_used,
            "extractedCount": len(questions),
            **store_res,
        }

    def ingest_document(
        self,
        *,
        filename: str,
        raw_bytes: bytes | None = None,
        plain_text: str = "",
        mime_type: str = "",
        board: str,
        exam_name: str,
        level_class: str = "",
        subject: str,
        exam_year: int | None = None,
        academic_session: str = "",
        paper_set_code: str = "",
        paper_code: str = "",
        set_number: str = "",
        paper_category: str = "",
        official_evidence_url: str = "",
        official_evidence_ref: str = "",
        explicit_authenticity_status: str = "",
        rendered_pages: dict[int, bytes] | None = None,
        llm_extract_text_fn: Callable[[str, str], list[dict[str, Any]]] | None = None,
        llm_ocr_fn: Callable[[bytes, str, str], list[dict[str, Any]]] | None = None,
        llm_page_fn: Callable[[str, bytes | None, str, str], list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        """Direct extraction + bilingual validation + original PDF archiving + storage."""
        preview = self.preview_document_extraction(
            filename=filename,
            raw_bytes=raw_bytes,
            plain_text=plain_text,
            mime_type=mime_type,
            exam_name=exam_name,
            subject=subject,
            exam_year=exam_year,
            academic_session=academic_session,
            paper_set_code=paper_set_code,
            rendered_pages=rendered_pages,
            llm_extract_text_fn=llm_extract_text_fn,
            llm_ocr_fn=llm_ocr_fn,
            llm_page_fn=llm_page_fn,
        )
        eff_cat = detect_paper_category(filename, plain_text, paper_category)
        commit_res = self.commit_reviewed_questions(
            questions=preview["questions"],
            filename=filename,
            board=board,
            exam_name=exam_name,
            level_class=level_class,
            subject=subject,
            exam_year=exam_year,
            academic_session=academic_session,
            paper_set_code=paper_set_code,
            paper_code=paper_code,
            set_number=set_number,
            paper_category=eff_cat,
            official_evidence_url=official_evidence_url,
            official_evidence_ref=official_evidence_ref,
            explicit_authenticity_status=explicit_authenticity_status,
            raw_bytes=raw_bytes,
            total_pages=preview["totalPages"],
            ocr_used=preview["ocrUsed"],
            approve_clean=False,  # direct ingest puts clean rows into pending_review until verified
        )
        return {
            **commit_res,
            "previewPages": preview["previewPages"],
            "hindiSegmentsExcluded": preview["hindiSegmentsExcluded"],
            "devanagariRemainingCount": preview["devanagariRemainingCount"],
        }


_PDF_TOOL_BIN: str | None = None
_PDF_TOOL_TRIED = False

_OBJC_PDF_TOOL_SRC = r'''#import <Foundation/Foundation.h>
#import <PDFKit/PDFKit.h>
#import <AppKit/AppKit.h>

static NSData *pngDataFromBitmap(NSBitmapImageRep *rep) {
    return [rep representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
}

int main(int argc, const char * argv[]) {
    @autoreleasepool {
        if (argc < 2) return 2;
        NSString *cmd = [NSString stringWithUTF8String:argv[1]];
        if ([cmd isEqualToString:@"pages"] && argc >= 3) {
            NSString *pdfPath = [NSString stringWithUTF8String:argv[2]];
            PDFDocument *doc = [[PDFDocument alloc] initWithURL:[NSURL fileURLWithPath:pdfPath]];
            if (!doc) return 3;
            printf("%lu\n", (unsigned long)[doc pageCount]);
            return 0;
        } else if ([cmd isEqualToString:@"render"] && argc >= 5) {
            NSString *pdfPath = [NSString stringWithUTF8String:argv[2]];
            int pageIdx = atoi(argv[3]) - 1;
            NSString *outPath = [NSString stringWithUTF8String:argv[4]];
            double dpi = (argc >= 6) ? atof(argv[5]) : 240.0;
            if (dpi < 72.0) dpi = 240.0;
            NSURL *url = [NSURL fileURLWithPath:pdfPath];
            PDFDocument *doc = [[PDFDocument alloc] initWithURL:url];
            if (!doc || pageIdx < 0 || pageIdx >= (int)[doc pageCount]) return 3;
            PDFPage *page = [doc pageAtIndex:(NSUInteger)pageIdx];
            NSRect box = [page boundsForBox:kPDFDisplayBoxCropBox];
            if (NSIsEmptyRect(box)) box = [page boundsForBox:kPDFDisplayBoxMediaBox];
            NSInteger rot = (([page rotation] % 360) + 360) % 360;
            BOOL swapDims = (rot == 90 || rot == 270);
            double rotW = swapDims ? box.size.height : box.size.width;
            double rotH = swapDims ? box.size.width : box.size.height;
            double scale = dpi / 72.0;
            NSInteger pxW = MAX(100, (NSInteger)llround(rotW * scale));
            NSInteger pxH = MAX(100, (NSInteger)llround(rotH * scale));
            NSBitmapImageRep *rep = [[NSBitmapImageRep alloc]
                initWithBitmapDataPlanes:NULL
                              pixelsWide:pxW
                              pixelsHigh:pxH
                           bitsPerSample:8
                         samplesPerPixel:4
                                hasAlpha:YES
                                isPlanar:NO
                          colorSpaceName:NSCalibratedRGBColorSpace
                             bytesPerRow:0
                            bitsPerPixel:0];
            if (!rep) return 4;
            NSGraphicsContext *ctx = [NSGraphicsContext graphicsContextWithBitmapImageRep:rep];
            [NSGraphicsContext saveGraphicsState];
            [NSGraphicsContext setCurrentContext:ctx];
            CGContextRef cg = [ctx CGContext];
            CGContextSetRGBFillColor(cg, 1.0, 1.0, 1.0, 1.0);
            CGContextFillRect(cg, CGRectMake(0, 0, pxW, pxH));
            CGContextSetInterpolationQuality(cg, kCGInterpolationHigh);
            CGContextScaleCTM(cg, scale, scale);
            [page drawWithBox:kPDFDisplayBoxCropBox toContext:cg];
            [NSGraphicsContext restoreGraphicsState];
            NSData *png = pngDataFromBitmap(rep);
            return [png writeToFile:outPath atomically:YES] ? 0 : 5;
        } else if ([cmd isEqualToString:@"crop"] && argc >= 8) {
            NSString *srcPath = [NSString stringWithUTF8String:argv[2]];
            double ymin = atof(argv[3]) / 1000.0;
            double xmin = atof(argv[4]) / 1000.0;
            double ymax = atof(argv[5]) / 1000.0;
            double xmax = atof(argv[6]) / 1000.0;
            NSString *outPath = [NSString stringWithUTF8String:argv[7]];
            NSImage *img = [[NSImage alloc] initWithContentsOfFile:srcPath];
            if (!img) return 6;
            NSBitmapImageRep *srcRep = nil;
            for (NSImageRep *r in [img representations]) {
                if ([r isKindOfClass:[NSBitmapImageRep class]]) { srcRep = (NSBitmapImageRep *)r; break; }
            }
            if (!srcRep) {
                NSData *tiff = [img TIFFRepresentation];
                srcRep = [NSBitmapImageRep imageRepWithData:tiff];
            }
            if (!srcRep) return 7;
            NSInteger W = [srcRep pixelsWide];
            NSInteger H = [srcRep pixelsHigh];
            double pad = 0.015;
            xmin = MAX(0.0, xmin - pad); ymin = MAX(0.0, ymin - pad);
            xmax = MIN(1.0, xmax + pad); ymax = MIN(1.0, ymax + pad);
            if (xmax <= xmin + 0.004 || ymax <= ymin + 0.004) return 8;
            NSInteger cx = (NSInteger)llround(xmin * W);
            NSInteger cy = (NSInteger)llround(ymin * H);
            NSInteger cw = MAX(16, (NSInteger)llround((xmax - xmin) * W));
            NSInteger ch = MAX(16, (NSInteger)llround((ymax - ymin) * H));
            if (cx + cw > W) cw = W - cx;
            if (cy + ch > H) ch = H - cy;
            CGImageRef sub = CGImageCreateWithImageInRect([srcRep CGImage], CGRectMake(cx, cy, cw, ch));
            if (!sub) return 9;
            NSBitmapImageRep *outRep = [[NSBitmapImageRep alloc] initWithCGImage:sub];
            CGImageRelease(sub);
            NSData *png = pngDataFromBitmap(outRep);
            return [png writeToFile:outPath atomically:YES] ? 0 : 10;
        } else if ([cmd isEqualToString:@"ink"] && argc >= 3) {
            NSString *srcPath = [NSString stringWithUTF8String:argv[2]];
            NSImage *img = [[NSImage alloc] initWithContentsOfFile:srcPath];
            if (!img) return 6;
            NSBitmapImageRep *srcRep = nil;
            for (NSImageRep *r in [img representations]) {
                if ([r isKindOfClass:[NSBitmapImageRep class]]) { srcRep = (NSBitmapImageRep *)r; break; }
            }
            if (!srcRep) {
                NSData *tiff = [img TIFFRepresentation];
                srcRep = [NSBitmapImageRep imageRepWithData:tiff];
            }
            if (!srcRep) return 7;
            NSInteger W = [srcRep pixelsWide];
            NSInteger H = [srcRep pixelsHigh];
            NSInteger bpp = [srcRep samplesPerPixel];
            NSInteger bpr = [srcRep bytesPerRow];
            unsigned char *data = [srcRep bitmapData];
            if (!data || W <= 0 || H <= 0 || bpp < 3) return 7;
            NSInteger stepY = MAX(1, H / 48);
            NSInteger stepX = MAX(1, W / 96);
            NSInteger sampled = 0, nonwhite = 0;
            for (NSInteger y = 0; y < H; y += stepY) {
                unsigned char *row = data + y * bpr;
                for (NSInteger x = 0; x < W; x += stepX) {
                    sampled++;
                    unsigned char *px = row + x * bpp;
                    if (px[0] < 242 || px[1] < 242 || px[2] < 242) nonwhite++;
                }
            }
            printf("%.6f\n", sampled > 0 ? ((double)nonwhite / (double)sampled) : 1.0);
            return 0;
        }
        return 2;
    }
}
'''


def _is_boilerplate_non_question(q_text: str, orig_qno: str = "") -> bool:
    s = re.sub(r"\s+", " ", str(q_text or "")).strip()
    if not s:
        return True
    alnum = re.sub(r"[^a-zA-Z0-9]", "", s)
    has_math = any(sym in s for sym in ("=", "∫", "\\frac", "√", "²", "³", "^"))
    if len(alnum) < (6 if has_math else 10):
        return True
    if len(s) < 220 and not has_math and "?" not in s:
        low = s.lower()
        if re.match(
            r"^(?:general\s+instructions?|time\s+allowed|maximum\s+marks|this\s+question\s+paper\s+contains|"
            r"section\s*[a-e]\b|p\.t\.o\.|all\s+questions\s+are\s+compulsory|use\s+of\s+calculators|"
            r"read\s+the\s+following\s+instructions|note\s*:|for\s+visually\s+impaired)",
            low,
        ):
            return True
    return False


def _canonical_qno_parts(orig_qno: str) -> tuple[str, str, bool]:
    s = re.sub(r"\s+", " ", str(orig_qno or "")).strip()
    if not s:
        return "", "", False
    is_or = bool(re.search(r"\bOR\b", s, re.IGNORECASE))
    m_base = re.search(r"(?:Q\.?\s*|Question\s*)?(\d{1,3})\b", s, re.IGNORECASE)
    base = m_base.group(1) if m_base else ""
    m_sub = re.search(r"(?:\(([a-d]|[ivx]{1,4})\)|\.([a-d]))\s*$", s, re.IGNORECASE)
    sub = (m_sub.group(1) or m_sub.group(2) or "").lower() if m_sub else ""
    return base, sub, is_or


def _similarity_scores(t1: str, t2: str) -> tuple[float, float]:
    stop = {"the", "is", "of", "in", "and", "to", "for", "a", "an", "find", "what", "which", "on", "at", "by", "with"}
    w1 = {w for w in re.findall(r"[a-z0-9]{2,}", str(t1 or "").lower()) if w not in stop}
    w2 = {w for w in re.findall(r"[a-z0-9]{2,}", str(t2 or "").lower()) if w not in stop}
    if not w1 or not w2:
        return 0.0, 0.0
    inter = len(w1 & w2)
    jacc = inter / max(1, len(w1 | w2))
    contain = inter / max(1, min(len(w1), len(w2)))
    return jacc, contain


def _deduplicate_paper_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse same-question-number duplicates, split subparts/OR choices, multi-page continuations, and instruction noise."""
    cleaned_out: list[dict[str, Any]] = []
    by_base_q: dict[str, dict[str, Any]] = {}
    for raw in items:
        q_txt = str(raw.get("questionText") or "").strip()
        oq = str(raw.get("originalQNo") or "").strip()
        if not raw.get("needsManualReview") and not contains_hindi_text(q_txt) and _is_boilerplate_non_question(q_txt, oq):
            continue
        fp = compute_fingerprint(q_txt)
        base, sub, is_or = _canonical_qno_parts(oq)
        src = str(raw.get("sourcePdf") or "").strip()
        sec = str(raw.get("sectionLabel") or raw.get("section_label") or "").strip()
        sec_norm = re.sub(r"[^a-z0-9]", "", sec.lower())
        key_base = f"{src}::{sec_norm}::{base}" if base else ""

        matched = None
        # Check exact fingerprint first
        for ex in cleaned_out:
            if ex.get("_fp") == fp:
                matched = ex
                break
        # Explicit cross-page continuation merges onto immediately previous item in same PDF
        if matched is None and raw.get("continuesFromPreviousPage") and cleaned_out:
            prev_ex = cleaned_out[-1]
            if not src or str(prev_ex.get("sourcePdf") or "").strip() == src:
                matched = prev_ex
        # Check same canonical (source, section, Q-number)
        if matched is None and key_base and key_base in by_base_q:
            matched = by_base_q[key_base]
        # Check unnumbered high-overlap duplicate
        if matched is None and not base:
            for ex in cleaned_out:
                if str(ex.get("sourcePdf") or "").strip() != src:
                    continue
                jacc, contain = _similarity_scores(q_txt, ex.get("questionText") or "")
                if jacc >= 0.70 or (contain >= 0.85 and min(len(q_txt), len(ex.get("questionText") or "")) >= 20):
                    matched = ex
                    break

        if matched is not None:
            ex_txt = str(matched.get("questionText") or "").strip()
            jacc, contain = _similarity_scores(q_txt, ex_txt)
            if fp == matched.get("_fp") or jacc >= 0.55 or contain >= 0.80:
                if len(q_txt) > len(ex_txt) + 15:
                    matched["questionText"] = q_txt
                    matched["_fp"] = fp
            elif is_or or re.match(r"^\s*OR\b", q_txt, re.IGNORECASE):
                if "[OR]" not in ex_txt and q_txt[:40].lower() not in ex_txt.lower():
                    matched["questionText"] = f"{ex_txt}\n[OR]\n{q_txt}"
            elif raw.get("continuesFromPreviousPage") or sub or len(ex_txt) < 1200:
                tag = f"({sub}) " if sub and not q_txt.lstrip().startswith("(") else ""
                if q_txt[:40].lower() not in ex_txt.lower():
                    matched["questionText"] = f"{ex_txt}\n{tag}{q_txt}"
            if not matched.get("options") and raw.get("options"):
                matched["options"] = raw.get("options")
            if not matched.get("tableMarkdown") and raw.get("tableMarkdown"):
                matched["tableMarkdown"] = raw.get("tableMarkdown")
                matched["hasDiagramOrTable"] = True
            if not matched.get("diagramImage") and raw.get("diagramImage"):
                matched["diagramImage"] = raw.get("diagramImage")
                matched["diagramAssetPath"] = raw.get("diagramAssetPath") or matched.get("diagramAssetPath") or ""
                matched["diagramBBox"] = raw.get("diagramBBox") or matched.get("diagramBBox")
                matched["hasDiagramOrTable"] = True
            if raw.get("secondaryDiagrams") and not matched.get("secondaryDiagrams"):
                matched["secondaryDiagrams"] = raw.get("secondaryDiagrams")
                matched["hasDiagramOrTable"] = True
            if raw.get("optionDiagrams") and not matched.get("optionDiagrams"):
                matched["optionDiagrams"] = raw.get("optionDiagrams")
                matched["hasDiagramOrTable"] = True
            pref_new = str(raw.get("pageRef") or "").strip()
            pref_old = str(matched.get("pageRef") or "").strip()
            if pref_new and pref_new not in pref_old:
                matched["pageRef"] = f"{pref_old}, {pref_new}".strip(", ")
            continue

        entry = {**raw, "_fp": fp}
        cleaned_out.append(entry)
        if key_base:
            by_base_q[key_base] = entry

    for e in cleaned_out:
        e.pop("_fp", None)
    return cleaned_out


def _get_native_pdf_tool() -> str | None:
    """Compile and cache a tiny macOS PDFKit/CoreGraphics high-DPI renderer + cropper if clang is present."""
    global _PDF_TOOL_BIN, _PDF_TOOL_TRIED
    if _PDF_TOOL_TRIED:
        return _PDF_TOOL_BIN if (_PDF_TOOL_BIN and os.path.exists(_PDF_TOOL_BIN)) else None
    _PDF_TOOL_TRIED = True
    tmp_dir = Path(tempfile.gettempdir()) / "exampoint_pdf_tool_cache"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    bin_path = tmp_dir / "exampoint_pdf_tool_v5"
    if bin_path.exists() and os.access(bin_path, os.X_OK):
        _PDF_TOOL_BIN = str(bin_path)
        return _PDF_TOOL_BIN
    src_path = tmp_dir / "exampoint_pdf_tool_v5.m"
    src_path.write_text(_OBJC_PDF_TOOL_SRC, encoding="utf-8")
    try:
        res = subprocess.run(
            [
                "clang",
                "-O2",
                "-fobjc-arc",
                f"-fmodules-cache-path={tmp_dir}",
                "-framework",
                "Foundation",
                "-framework",
                "PDFKit",
                "-framework",
                "AppKit",
                str(src_path),
                "-o",
                str(bin_path),
            ],
            capture_output=True,
            text=True,
            timeout=25,
        )
        if res.returncode == 0 and bin_path.exists():
            _PDF_TOOL_BIN = str(bin_path)
            return _PDF_TOOL_BIN
    except Exception:
        pass
    return None


def count_pdf_pages_native(pdf_bytes: bytes) -> int:
    """Dynamically determine total PDF page count via native macOS PDFKit when pypdf cannot."""
    tool = _get_native_pdf_tool()
    if not tool or not pdf_bytes:
        return 0
    try:
        with tempfile.TemporaryDirectory() as d:
            pdf_p = os.path.join(d, "doc.pdf")
            Path(pdf_p).write_bytes(pdf_bytes)
            r = subprocess.run([tool, "pages", pdf_p], capture_output=True, text=True, timeout=15)
            if r.returncode == 0 and r.stdout.strip().isdigit():
                return int(r.stdout.strip())
    except Exception:
        pass
    return 0


def render_pdf_page_png(pdf_bytes: bytes, page_num: int, dpi: int = 240) -> bytes | None:
    """Render a 1-based PDF page cleanly onto crisp white PNG bytes at high DPI."""
    tool = _get_native_pdf_tool()
    if not tool or not pdf_bytes or page_num < 1:
        return None
    try:
        with tempfile.TemporaryDirectory() as d:
            pdf_p = os.path.join(d, "doc.pdf")
            png_p = os.path.join(d, f"p{page_num}.png")
            Path(pdf_p).write_bytes(pdf_bytes)
            r = subprocess.run(
                [tool, "render", pdf_p, str(page_num), png_p, str(dpi)],
                capture_output=True,
                timeout=20,
            )
            if r.returncode == 0 and os.path.exists(png_p):
                return Path(png_p).read_bytes()
    except Exception:
        return None
    return None


_QUESTION_NEEDS_DIAGRAM_RE = re.compile(
    r"\b(?:figure|fig\.?|circuit\s+diagram|circuit\s+shown|given\s+circuit|given\s+figure|"
    r"shown\s+(?:in\s+the\s+)?(?:below|above|figure|diagram|graph)|adjacent\s+fig|"
    r"following\s+(?:table|graph|figure)|ray\s+diagram|v-?i\s+graph|energy\s+level\s+diagram|plot\s+shown)\b",
    re.IGNORECASE,
)


def _bbox_iou(b1: tuple[float, float, float, float], b2: tuple[float, float, float, float]) -> float:
    y1 = max(b1[0], b2[0])
    x1 = max(b1[1], b2[1])
    y2 = min(b1[2], b2[2])
    x2 = min(b1[3], b2[3])
    if y2 <= y1 or x2 <= x1:
        return 0.0
    inter = (y2 - y1) * (x2 - x1)
    a1 = max(1.0, (b1[2] - b1[0]) * (b1[3] - b1[1]))
    a2 = max(1.0, (b2[2] - b2[0]) * (b2[3] - b2[1]))
    return inter / max(1.0, a1 + a2 - inter)


def _png_nonwhite_ratio(img_bytes: bytes | None) -> float:
    """Fast native AppKit ink-ratio check (<5ms) returning fraction of non-white pixels (1.0 on error)."""
    tool = _get_native_pdf_tool()
    if not tool or not img_bytes:
        return 1.0
    try:
        with tempfile.TemporaryDirectory() as d:
            src_p = os.path.join(d, "chk.img")
            Path(src_p).write_bytes(img_bytes)
            r = subprocess.run([tool, "ink", src_p], capture_output=True, text=True, timeout=10)
            if r.returncode == 0 and r.stdout.strip():
                return float(r.stdout.strip())
    except Exception:
        pass
    return 1.0


def _append_review_flag(item: dict[str, Any], reason: str) -> None:
    item["needsManualReview"] = True
    item["verificationStatus"] = "flagged_uncertain"
    prev = str(item.get("reviewReason") or item.get("flagReason") or "").strip()
    if reason and reason not in prev:
        merged = f"{prev} | {reason}".strip(" |")
        item["reviewReason"] = merged
        item["flagReason"] = merged


def _normalize_bbox_coords(bbox: list[Any] | tuple[Any, ...]) -> tuple[float, float, float, float] | None:
    """Normalize `[ymin, xmin, ymax, xmax]` supporting 0..1 floats and flipped coordinates."""
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return None
    try:
        y1, x1, y2, x2 = [float(x) for x in bbox]
    except (TypeError, ValueError):
        return None
    max_abs = max(abs(y1), abs(x1), abs(y2), abs(x2))
    if 0.0 < max_abs <= 1.05:
        y1, x1, y2, x2 = y1 * 1000.0, x1 * 1000.0, y2 * 1000.0, x2 * 1000.0
    ymin, ymax = sorted((max(0.0, min(1000.0, y1)), max(0.0, min(1000.0, y2))))
    xmin, xmax = sorted((max(0.0, min(1000.0, x1)), max(0.0, min(1000.0, x2))))
    if ymax <= ymin + 4.0 or xmax <= xmin + 4.0:
        return None
    return round(ymin, 2), round(xmin, 2), round(ymax, 2), round(xmax, 2)


def crop_png_normalized(img_bytes: bytes, bbox: list[Any] | tuple[Any, ...]) -> bytes | None:
    """Crop normalized [ymin, xmin, ymax, xmax] (0..1000 or 0..1) out of PNG/JPEG bytes cleanly."""
    tool = _get_native_pdf_tool()
    norm = _normalize_bbox_coords(bbox)
    if not tool or not img_bytes or norm is None:
        return None
    try:
        ymin, xmin, ymax, xmax = norm
        with tempfile.TemporaryDirectory() as d:
            src_p = os.path.join(d, "src.img")
            out_p = os.path.join(d, "crop.png")
            Path(src_p).write_bytes(img_bytes)
            r = subprocess.run(
                [tool, "crop", src_p, str(ymin), str(xmin), str(ymax), str(xmax), out_p],
                capture_output=True,
                timeout=15,
            )
            if r.returncode == 0 and os.path.exists(out_p):
                return Path(out_p).read_bytes()
    except Exception:
        return None
    return None


def decode_base64_payload(data_url_or_b64: str) -> tuple[bytes, str]:
    s = str(data_url_or_b64 or "").strip()
    mime = ""
    if s.startswith("data:") and ";base64," in s:
        header, b64_part = s.split(";base64,", 1)
        mime = header[5:]
        s = b64_part
    return base64.b64decode(s), mime
