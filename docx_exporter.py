"""
Pure-Python OOXML (.docx) exporter & comprehensive math-symbol normalizer for Exampoint AI.

Generates an authentic two-part Microsoft Word (.docx) document with zero
third-party dependencies:
  Part 1: Question Paper Booklet (header, instructions,
          sections, numbered questions with [Marks] and OR internal choices)
  Part 2: Suggested Answer Key & Detailed Solutions (starts on a new page)
"""

from __future__ import annotations

import base64
import io
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from xml.sax.saxutils import escape as xml_escape
import zipfile


CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

DOCUMENT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>
"""

STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>
        <w:sz w:val="22"/>
        <w:szCs w:val="22"/>
      </w:rPr>
    </w:rPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:pPr><w:spacing w:after="100" w:line="260" w:lineRule="auto"/></w:pPr>
  </w:style>
</w:styles>
"""

_SUPERSCRIPTS = str.maketrans("0123456789+-−n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻ⁿ")
_SUBSCRIPTS = str.maketrans("0123456789+-−", "₀₁₂₃₄₅₆₇₈₉₊₋₋")

_LATEX_SYMBOL_MAP = [
    (r"\\times(?![A-Za-z])", "×"),
    (r"\\div(?![A-Za-z])", "÷"),
    (r"\\cdot(?![A-Za-z])", "·"),
    (r"\\pm(?![A-Za-z])", "±"),
    (r"\\mp(?![A-Za-z])", "∓"),
    (r"\\(?:leq?|leqslant)(?![A-Za-z])", "≤"),
    (r"\\(?:geq?|geqslant)(?![A-Za-z])", "≥"),
    (r"\\(?:neq?|not\s*=)(?![A-Za-z])", "≠"),
    (r"\\(?:approx|simeq)(?![A-Za-z])", "≈"),
    (r"\\equiv(?![A-Za-z])", "≡"),
    (r"\\doteq(?![A-Za-z])", "≐"),
    (r"\\propto(?![A-Za-z])", "∝"),
    (r"\\infty(?![A-Za-z])", "∞"),
    (r"\\rightarrow(?![A-Za-z])|\\to(?![A-Za-z])", "→"),
    (r"\\leftarrow(?![A-Za-z])", "←"),
    (r"\\leftrightarrow(?![A-Za-z])", "↔"),
    (r"\\Rightarrow(?![A-Za-z])|\\implies(?![A-Za-z])", "⇒"),
    (r"\\Leftrightarrow(?![A-Za-z])|\\iff(?![A-Za-z])", "⇔"),
    (r"\\degree(?![A-Za-z])|\^\s*\{\s*\\circ\s*\}|\^\s*\\circ(?![A-Za-z])|\\circ(?![A-Za-z])", "°"),
    (r"\\therefore(?![A-Za-z])", "∴"),
    (r"\\because(?![A-Za-z])", "∵"),
    (r"\\forall(?![A-Za-z])", "∀"),
    (r"\\exists(?![A-Za-z])", "∃"),
    (r"\\(?:notin|not\s*\\in)(?![A-Za-z])", "∉"),
    (r"\\in(?![A-Za-z])", "∈"),
    (r"\\subseteq(?![A-Za-z])", "⊆"),
    (r"\\subset(?![A-Za-z])", "⊂"),
    (r"\\cup(?![A-Za-z])", "∪"),
    (r"\\cap(?![A-Za-z])", "∩"),
    (r"\\emptyset(?![A-Za-z])|\\varnothing(?![A-Za-z])", "∅"),
    (r"\\triangle(?![A-Za-z])", "△"),
    (r"\\angle(?![A-Za-z])", "∠"),
    (r"\\perp(?![A-Za-z])", "⊥"),
    (r"\\parallel(?![A-Za-z])", "∥"),
    (r"\\cong(?![A-Za-z])", "≅"),
    (r"\\sim(?![A-Za-z])", "∼"),
    (r"\\pi(?![A-Za-z])", "π"),
    (r"\\theta(?![A-Za-z])", "θ"),
    (r"\\alpha(?![A-Za-z])", "α"),
    (r"\\beta(?![A-Za-z])", "β"),
    (r"\\gamma(?![A-Za-z])", "γ"),
    (r"\\delta(?![A-Za-z])", "δ"),
    (r"\\Delta(?![A-Za-z])", "Δ"),
    (r"\\lambda(?![A-Za-z])", "λ"),
    (r"\\mu(?![A-Za-z])", "μ"),
    (r"\\nu(?![A-Za-z])", "ν"),
    (r"\\rho(?![A-Za-z])", "ρ"),
    (r"\\sigma(?![A-Za-z])", "σ"),
    (r"\\(?:phi|varphi)(?![A-Za-z])", "φ"),
    (r"\\omega(?![A-Za-z])", "ω"),
    (r"\\Omega(?![A-Za-z])", "Ω"),
    (r"\\(?:epsilon|varepsilon)(?![A-Za-z])", "ε"),
    (r"\\tau(?![A-Za-z])", "τ"),
    (r"\\nabla(?![A-Za-z])", "∇"),
    (r"\\hbar(?![A-Za-z])", "ℏ"),
    (r"\\(?:AA|mathring\{A\})(?![A-Za-z])", "Å"),
    (r"\\ell(?![A-Za-z])", "ℓ"),
    (r"\\oint(?![A-Za-z])", "∮"),
    (r"\\iint(?![A-Za-z])", "∬"),
    (r"\\int(?![A-Za-z])", "∫"),
    (r"\\sum(?![A-Za-z])", "∑"),
    (r"\\prod(?![A-Za-z])", "∏"),
    (r"\\partial(?![A-Za-z])", "∂"),
    (r"\\langle(?![A-Za-z])", "⟨"),
    (r"\\rangle(?![A-Za-z])", "⟩"),
    (r"\\lfloor(?![A-Za-z])", "⌊"),
    (r"\\rfloor(?![A-Za-z])", "⌋"),
    (r"\\lceil(?![A-Za-z])", "⌈"),
    (r"\\rceil(?![A-Za-z])", "⌉"),
    (r"\\(?:lVert|rVert)(?![A-Za-z])", "‖"),
    (r"\\(?:lvert|rvert)(?![A-Za-z])", "|"),
    (r"\\(?:cdots|ldots|dots)(?![A-Za-z])", "…"),
    (r"\\(sin|cos|tan|cot|sec|csc|log|ln|lim|max|min)(?![A-Za-z])", r"\1"),
    (r"\\(?:left|right)(?:\.|(?![A-Za-z]))", ""),
    (r"\\(?:qquad|quad)(?![A-Za-z])", "  "),
    (r"\\[,;:!]", " "),
    (r"\\%", "%"),
    (r"\\&", "&"),
]


def repair_json_latex_escapes(raw_text: str) -> str:
    """Escape raw LaTeX backslashes inside JSON text before json.loads()."""
    raw_text = re.sub(
        r'(?<!\\)\\('
        r'times|theta|tau|tan|to|triangle|triangleleft|textbf|textit|text|textstyle|therefore|top|tilde|tfrac|'
        r'frac|forall|flat|fbox|'
        r'beta|binom|bar|big|Big|bullet|boxed|because|begin|bot|boldsymbol|bmatrix|bowtie|bigotimes|bigoplus|'
        r'pmatrix|vmatrix|substack|'
        r'rho|right|rightarrow|Rightarrow|rangle|rceil|rfloor|rm|'
        r'neq|ne|nu|nabla|notin|ni|natural|newline|nmid|nleq|ngeq'
        r')\b',
        r'\\\\\1',
        raw_text,
    )
    raw_text = re.sub(r'(?<!\\)\\(?!(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))', r'\\\\', raw_text)
    return raw_text


def normalize_math_text(text: str) -> str:
    """Convert raw/corrupted LaTeX or caret notation into clean, readable arithmetic & Unicode math."""
    if text is None:
        return ""
    s = str(text)

    # Recover control characters accidentally produced by unescaped JSON \t, \f, \b, \r, \n in LaTeX
    tab_map = {
        "imes": "×", "heta": "θ", "au": "τ", "an": "tan", "o": "→",
        "riangle": "△", "riangleleft": "◁", "herefore": "∴",
        "ext": "", "extbf": "", "extit": "", "extstyle": "",
        "frac": r"\frac",
    }
    s = re.sub(
        r"\x09(imes|heta|au|an\b|o\b|riangleleft|riangle|herefore|extstyle|extbf|extit|ext|frac)",
        lambda m: tab_map.get(m.group(1), m.group(1)),
        s,
    )
    s = re.sub(r"\x0c(rac)\b", lambda _: r"\frac", s)
    s = re.sub(r"\x0c(orall)\b", "∀", s)
    s = re.sub(r"\x08(eta)\b", "β", s)
    s = re.sub(r"\x08(ecause)\b", "∵", s)
    s = re.sub(r"\x08(inom)\b", lambda _: r"\binom", s)
    s = re.sub(r"\x08(matrix|oldsymbol)\b", lambda m: f"\\b{m.group(1)}", s)
    s = re.sub(
        r"\x0d(ho|ightarrow|ight|angle|ceil|floor)",
        lambda m: {"ho": "ρ", "ightarrow": "→", "ight": "", "angle": "⟩", "ceil": "⌉", "floor": "⌋"}[m.group(1)],
        s,
    )
    s = re.sub(
        r"\x0a(otin|eq|abla|u|leq|geq)\b",
        lambda m: {"otin": "∉", "eq": "≠", "abla": "∇", "u": "ν", "leq": "≰", "geq": "≱"}[m.group(1)],
        s,
    )

    # Clean PDF ligatures and normalize Unicode minus in math tokens cleanly
    s = s.replace("\ufb01", "fi").replace("\ufb02", "fl")

    # Strip $...$ or $$...$$ delimiters
    s = re.sub(r"\$\$([^$]+)\$\$", r"\1", s)
    s = re.sub(r"\$([^$\n]+)\$", r"\1", s)

    # Convert \binom{n}{r} -> C(n, r)
    s = re.sub(r"\\binom\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"C(\1, \2)", s)

    # Convert \mathbb{R/N/Z/Q/C}
    _bb_map = {"R": "ℝ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ", "C": "ℂ"}
    s = re.sub(r"\\mathbb\s*\{([RNZQC])\}", lambda m: _bb_map.get(m.group(1), m.group(1)), s)

    # Convert \frac, \dfrac, \tfrac, \cfrac (supports nested innermost-first passes and negative numerators)
    s = re.sub(r"\\(?:d|t|c)?frac\s+([A-Za-z0-9\-−])\s+([A-Za-z0-9])(?![A-Za-z0-9])", r"\1/\2", s)
    s = re.sub(r"\\(?:d|t|c)?frac\s*(-?[0-9])\s*([0-9])(?![0-9])", r"\1/\2", s)
    s = re.sub(r"\\(?:d|t|c)?frac\s*\{([^{}]+)\}\s*([A-Za-z0-9])(?![A-Za-z0-9])", r"(\1)/\2", s)
    s = re.sub(r"\\(?:d|t|c)?frac\s*([A-Za-z0-9])\s*\{([^{}]+)\}", r"\1/(\2)", s)
    for _ in range(5):
        s_next = re.sub(
            r"\\(?:d|t|c)?frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}",
            lambda m: f"{m.group(1).strip()}/{m.group(2).strip()}"
            if re.fullmatch(r"[-−]?[A-Za-z0-9.π]+", m.group(1).strip()) and re.fullmatch(r"[A-Za-z0-9.π]+", m.group(2).strip())
            else f"({m.group(1).strip()})/({m.group(2).strip()})",
            s,
        )
        if s_next == s:
            break
        s = s_next

    # Convert \sqrt[n]{x}, \sqrt{x}, and braceless \sqrt2
    s = re.sub(r"\\sqrt\s*\[([^\]]+)\]\s*\{([^{}]+)\}", r"(\2)^(1/\1)", s)
    s = re.sub(
        r"\\sqrt\s*\{([^{}]+)\}",
        lambda m: f"√{m.group(1)}" if re.fullmatch(r"[A-Za-z0-9]+", m.group(1).strip()) else f"√({m.group(1)})",
        s,
    )
    s = re.sub(r"\\sqrt\s*([A-Za-z0-9]+)", r"√\1", s)

    # Convert \vec{E}, \overrightarrow{AB}, \hat{i}, \bar{x}, \overline{AB}, \text{...}
    s = re.sub(r"\\(?:text|mathrm|mathbf|mathit|textbf|textit|boldsymbol|operatorname|mathcal|boxed)\s*\{([^{}]+)\}", r"\1", s)
    s = re.sub(r"\\(?:vec|overrightarrow)\s*\{([^{}]+)\}", r"\1⃗", s)
    s = re.sub(r"\\(?:hat|widehat)\s*\{([^{}]+)\}", r"\1̂", s)
    s = re.sub(r"\\(?:bar|overline|widetilde)\s*\{([^{}]+)\}", r"\1̄", s)

    # Replace LaTeX commands with crisp Unicode math operators/symbols
    for pattern, repl in _LATEX_SYMBOL_MAP:
        s = re.sub(pattern, repl, s)

    # Convert ^{exp} and ^-19, ^−19, ^2, ^n into Unicode superscripts cleanly
    s = re.sub(r"\^\{([0-9+\-−n]+)\}", lambda m: m.group(1).translate(_SUPERSCRIPTS), s)
    s = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", s)
    s = re.sub(r"\^([+\-−]?[0-9]+)\b", lambda m: m.group(1).translate(_SUPERSCRIPTS), s)

    # Convert _{sub} and single-digit _0.._9 into clean subscripts
    s = re.sub(r"_\{([0-9+\-−]+)\}", lambda m: m.group(1).translate(_SUBSCRIPTS), s)
    s = re.sub(r"_\{([A-Za-z0-9,+−-]+)\}", r"_\1", s)
    s = re.sub(r"_([0-9])(?![0-9A-Za-z])", lambda m: m.group(1).translate(_SUBSCRIPTS), s)
    s = re.sub(r"([∫∑])([₀-₉])([A-Za-zπ0-9]+)/([0-9]+)", r"\1\2^(\3/\4)", s)

    # Remove any leftover stray LaTeX backslash commands like \displaystyle, \limits
    s = re.sub(r"\\(?:displaystyle|textstyle|limits|nolimits|hspace\*?\{[^{}]*\})\b", "", s)
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)

    # Clean redundant spaces while preserving newlines
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def normalize_paper_math(paper: dict) -> dict:
    """Recursively normalize math symbols across all text fields of a sample paper."""
    if not isinstance(paper, dict):
        return paper
    for key in ("paperTitle", "difficulty", "paperMode"):
        if key in paper and isinstance(paper[key], str):
            paper[key] = normalize_math_text(paper[key])
    if isinstance(paper.get("generalInstructions"), list):
        paper["generalInstructions"] = [normalize_math_text(x) for x in paper["generalInstructions"]]

    for sec in paper.get("sections") or []:
        if not isinstance(sec, dict):
            continue
        if isinstance(sec.get("sectionName"), str):
            sec["sectionName"] = normalize_math_text(sec["sectionName"])
        if isinstance(sec.get("description"), str):
            sec["description"] = normalize_math_text(sec["description"])
        for q in sec.get("questions") or []:
            if not isinstance(q, dict):
                continue
            for field in ("questionText", "correctAnswer", "stepByStepSolution", "pyqReference", "chapter", "unit"):
                if isinstance(q.get(field), str):
                    q[field] = normalize_math_text(q[field])
            if isinstance(q.get("options"), list):
                q["options"] = [normalize_math_text(o) for o in q["options"]]
            if isinstance(q.get("orQuestion"), dict):
                for field in ("questionText", "correctAnswer", "stepByStepSolution"):
                    if isinstance(q["orQuestion"].get(field), str):
                        q["orQuestion"][field] = normalize_math_text(q["orQuestion"][field])
    return paper


def _p(
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    align: str = "left",
    size_half_pts: int = 22,
    space_before: int = 0,
    space_after: int = 100,
    border_bottom: bool = False,
    page_break_before: bool = False,
) -> str:
    """Build a single OOXML paragraph (<w:p>) safely handling multi-line text."""
    ppr_parts = [f'<w:spacing w:before="{space_before}" w:after="{space_after}" w:line="260" w:lineRule="auto"/>']
    if align in ("center", "right", "both"):
        ppr_parts.append(f'<w:jc w:val="{align}"/>')
    if border_bottom:
        ppr_parts.append('<w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="334155"/></w:pBdr>')
    if page_break_before:
        ppr_parts.append("<w:pageBreakBefore/>")

    rpr_parts = [f'<w:sz w:val="{size_half_pts}"/><w:szCs w:val="{size_half_pts}"/>']
    if bold:
        rpr_parts.append("<w:b/>")
    if italic:
        rpr_parts.append("<w:i/>")

    rpr_xml = f"<w:rPr>{''.join(rpr_parts)}</w:rPr>"
    lines = str(text or "").splitlines() or [""]
    runs = []
    for idx, line in enumerate(lines):
        if idx > 0:
            runs.append("<w:r><w:br/></w:r>")
        runs.append(f'<w:r>{rpr_xml}<w:t xml:space="preserve">{xml_escape(line)}</w:t></w:r>')

    return f"<w:p><w:pPr>{''.join(ppr_parts)}</w:pPr>{''.join(runs)}</w:p>"


def _coerce_png_bytes(img_bytes: bytes) -> bytes | None:
    """Return valid PNG bytes cleanly (converting JPEG/TIFF inputs to PNG via macOS sips when available)."""
    if not img_bytes:
        return None
    if len(img_bytes) >= 24 and img_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return img_bytes
    try:
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "src.img")
            dst = os.path.join(td, "out.png")
            Path(src).write_bytes(img_bytes)
            subprocess.run(
                ["sips", "-s", "format", "png", src, "--out", dst],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                check=False,
            )
            if os.path.exists(dst):
                out_b = Path(dst).read_bytes()
                if len(out_b) >= 24 and out_b[:8] == b"\x89PNG\r\n\x1a\n":
                    return out_b
    except Exception:
        pass
    return None


def _extract_png_bytes_and_emus(q_obj: dict) -> tuple[bytes, int, int] | None:
    """Decode question/OR image (data URL PNG/JPEG or disk crop asset) and compute proportional Word EMU dimensions."""
    if not isinstance(q_obj, dict):
        return None
    raw = str(q_obj.get("diagramPng") or q_obj.get("diagramImage") or q_obj.get("image") or "").strip()
    png_bytes: bytes | None = None
    if raw.startswith("data:image/") and ";base64," in raw:
        try:
            decoded = base64.b64decode(raw.split(",", 1)[1])
            png_bytes = _coerce_png_bytes(decoded)
        except Exception:
            png_bytes = None
    if png_bytes is None:
        rel_asset = str(q_obj.get("diagramAssetPath") or q_obj.get("assetPath") or "").strip().lstrip("/")
        if rel_asset and ".." not in rel_asset and rel_asset.startswith("source_archives/crops/"):
            cand = (Path(__file__).resolve().parent / rel_asset).resolve()
            if cand.is_file():
                try:
                    png_bytes = _coerce_png_bytes(cand.read_bytes())
                except OSError:
                    png_bytes = None
    if not png_bytes:
        return None
    try:
        w_px, h_px = struct.unpack(">II", png_bytes[16:24])
        if w_px <= 0 or h_px <= 0:
            return None
        max_w_emu = 4200000
        cx = min(max_w_emu, w_px * 9525)
        cy = max(72000, int(round(cx * (h_px / float(w_px)))))
        max_h_emu = 3200000
        if cy > max_h_emu:
            cx = int(round(cx * (max_h_emu / float(cy))))
            cy = max_h_emu
        return png_bytes, cx, cy
    except Exception:
        return None


def _drawing_paragraph(rel_id: str, pic_id: int, cx: int, cy: int) -> str:
    """Build an OOXML centered DrawingML inline PNG paragraph."""
    return (
        '<w:p><w:pPr><w:spacing w:before="40" w:after="80"/><w:jc w:val="center"/></w:pPr>'
        "<w:r><w:drawing>"
        '<wp:inline distT="0" distB="0" distL="0" distR="0" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
        f'<wp:extent cx="{cx}" cy="{cy}"/>'
        f'<wp:docPr id="{pic_id}" name="Diagram {pic_id}"/>'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:nvPicPr><pic:cNvPr id="{pic_id}" name="diagram_{pic_id}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rel_id}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/>'
        "<a:stretch><a:fillRect/></a:stretch></pic:blipFill>"
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        "</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
    )


def _render_paper_paragraphs(
    paper: dict,
    include_solutions: bool = True,
    media_entries: list[tuple[str, bytes]] | None = None,
) -> list[str]:
    """Convert one sample paper dictionary into OOXML paragraphs (and collect diagram PNGs if provided)."""
    paper = normalize_paper_math(dict(paper))
    paras: list[str] = []

    def _maybe_append_diagram(q_obj: dict) -> None:
        tbl_md = str(q_obj.get("tableMarkdown") or "").strip()
        if tbl_md:
            for tline in tbl_md.splitlines():
                if tline.strip():
                    paras.append(_p(tline.strip(), size_half_pts=19, space_after=30))
        emitted_primary = False
        if media_entries is not None:
            decoded = _extract_png_bytes_and_emus(q_obj)
            if decoded is not None:
                png_bytes, cx, cy = decoded
                idx = len(media_entries) + 1
                rel_id = f"rIdImg{idx}"
                media_entries.append((f"media/image{idx}.png", png_bytes))
                paras.append(_drawing_paragraph(rel_id, idx, cx, cy))
                emitted_primary = True
            for sd in (q_obj.get("secondaryDiagrams") or []):
                if isinstance(sd, dict):
                    sdec = _extract_png_bytes_and_emus(sd)
                    if sdec is not None:
                        spng, scx, scy = sdec
                        sidx = len(media_entries) + 1
                        media_entries.append((f"media/image{sidx}.png", spng))
                        paras.append(_drawing_paragraph(f"rIdImg{sidx}", sidx, scx, scy))
            for od in (q_obj.get("optionDiagrams") or []):
                if isinstance(od, dict):
                    odec = _extract_png_bytes_and_emus(od)
                    if odec is not None:
                        opng, ocx, ocy = odec
                        oidx = len(media_entries) + 1
                        lbl = str(od.get("label") or "").strip()
                        if lbl:
                            paras.append(_p(f"Figure Option {lbl}:", bold=True, align="center", size_half_pts=18, space_after=20))
                        media_entries.append((f"media/image{oidx}.png", opng))
                        paras.append(_drawing_paragraph(f"rIdImg{oidx}", oidx, ocx, ocy))
        if emitted_primary:
            return
        desc = str(q_obj.get("diagramDescription") or "").strip()
        spec = q_obj.get("diagramSpec")
        if desc:
            paras.append(_p(f"[Diagram: {desc}]", italic=True, align="center", size_half_pts=18, space_after=60))
        elif isinstance(spec, dict) and spec.get("type"):
            paras.append(_p(f"[Diagram: {spec.get('type')}]", italic=True, align="center", size_half_pts=18, space_after=60))

    exam = paper.get("exam") or "Board Examination"
    subject = paper.get("subject") or ""
    appearing = paper.get("appearingYear") or ""
    set_code = paper.get("qpCode") or paper.get("setLabel") or "SET-A"
    duration = paper.get("durationMinutes") or 180
    max_marks = paper.get("maxMarks") or 70
    title = paper.get("paperTitle") or f"{exam} Sample Question Paper — {subject}"

    # Official Exam Header + Explicit Practice Disclaimer
    paras.append(
        _p(
            paper.get("practiceDisclaimer") or "PRACTICE SAMPLE PAPER (AI-GENERATED RESEARCH MATERIAL — NOT AN OFFICIAL EXAMINATION PAPER)",
            bold=True,
            italic=True,
            align="center",
            size_half_pts=18,
            space_after=40,
        )
    )
    if paper.get("predictionDisclaimer"):
        paras.append(
            _p(
                str(paper["predictionDisclaimer"]),
                bold=True,
                italic=True,
                align="center",
                size_half_pts=17,
                space_after=40,
            )
        )
    paras.append(_p(f"SAMPLE QUESTION PAPER ({appearing})".strip(), bold=True, align="center", size_half_pts=26, space_after=40))
    paras.append(_p(f"{exam.upper()} — {subject.upper()}", bold=True, align="center", size_half_pts=28, space_after=40))
    paras.append(_p(title, italic=True, align="center", size_half_pts=20, space_after=80))
    paras.append(
        _p(
            f"Roll No.: _____________________          QP / Set Code: {set_code}",
            bold=True,
            align="center",
            size_half_pts=20,
            space_after=60,
        )
    )
    paras.append(
        _p(
            f"Time Allowed: {duration} Minutes ({round(float(duration) / 60, 1):g} Hours)          Maximum Marks: {max_marks}",
            bold=True,
            align="center",
            size_half_pts=22,
            space_after=140,
            border_bottom=True,
        )
    )

    # General Instructions
    instructions = paper.get("generalInstructions") or []
    if instructions:
        paras.append(_p("General Instructions:", bold=True, size_half_pts=22, space_before=80, space_after=60))
        for idx, inst in enumerate(instructions, 1):
            paras.append(_p(f"{idx}. {inst}", size_half_pts=20, space_after=60))

    # Question Sections (Question Paper Only — clean board format)
    for sec in paper.get("sections") or []:
        sec_name = sec.get("sectionName") or "Section"
        sec_desc = sec.get("description") or ""
        paras.append(_p(sec_name.upper(), bold=True, align="center", size_half_pts=24, space_before=180, space_after=40, border_bottom=True))
        if sec_desc:
            paras.append(_p(sec_desc, italic=True, align="center", size_half_pts=20, space_after=100))

        for q in sec.get("questions") or []:
            q_num = q.get("number")
            q_marks = q.get("marks")
            q_text = q.get("questionText") or ""
            marks_tag = f"  [{q_marks} Mark{'s' if str(q_marks) != '1' else ''}]" if q_marks is not None else ""
            paras.append(_p(f"Q{q_num}. {q_text}{marks_tag}", bold=False, size_half_pts=22, space_before=80, space_after=60))
            _maybe_append_diagram(q)

            options = q.get("options") or []
            for opt_idx, opt in enumerate(options):
                letter = chr(65 + opt_idx)
                clean_opt = re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", str(opt)).strip() or str(opt)
                paras.append(_p(f"    ({letter}) {clean_opt}", size_half_pts=21, space_after=40))

            or_q = q.get("orQuestion")
            if isinstance(or_q, dict) and or_q.get("questionText"):
                paras.append(_p("OR", bold=True, align="center", size_half_pts=20, space_before=40, space_after=40))
                paras.append(_p(f"    {or_q['questionText']}{marks_tag}", size_half_pts=22, space_after=80))
                _maybe_append_diagram(or_q)

    # Separate Suggested Answer Key & Detailed Solutions on a new page
    if include_solutions:
        ak_title = (
            f"OFFICIAL MARKING SCHEME & SOLUTIONS — {set_code}"
            if paper.get("sourceOrigin") == "official_board_sqp"
            else f"SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS — {set_code}"
        )
        paras.append(
            _p(
                ak_title,
                bold=True,
                align="center",
                size_half_pts=26,
                space_after=80,
                border_bottom=True,
                page_break_before=True,
            )
        )
        for sec in paper.get("sections") or []:
            paras.append(_p(sec.get("sectionName") or "Section", bold=True, size_half_pts=22, space_before=120, space_after=60))
            for q in sec.get("questions") or []:
                q_num = q.get("number")
                ans = q.get("correctAnswer") or ""
                sol = q.get("stepByStepSolution") or ""
                origin_lbl = q.get("originLabel") or (q.get("pyqTrace") or {}).get("originLabel") or (
                    "Original PYQ" if (q.get("pyqTrace") or {}).get("origin") == "verified_pyq_match" else "AI-generated practice question"
                )
                src_refs_q = (q.get("historicalRecord") or (q.get("pyqTrace") or {}).get("historicalRecord") or {}).get("sourceReferences") or []
                src_note = (
                    f"[Classification: {origin_lbl} | Source: {'; '.join(str(x) for x in src_refs_q[:2])}]"
                    if origin_lbl in ("Original PYQ", "Adapted PYQ") and src_refs_q
                    else (str(q.get("sourceReferenceText") or "") or f"[Classification: {origin_lbl}]")
                )
                paras.append(_p(f"Q{q_num}. Answer: {ans}", bold=True, size_half_pts=21, space_before=60, space_after=20))
                paras.append(_p(src_note, italic=True, size_half_pts=17, space_after=25))
                if sol:
                    paras.append(_p(f"Marking Scheme / Steps: {sol}", size_half_pts=20, space_after=70))
                or_q = q.get("orQuestion")
                if isinstance(or_q, dict) and (or_q.get("correctAnswer") or or_q.get("stepByStepSolution")):
                    paras.append(_p(f"Q{q_num} (OR) Answer: {or_q.get('correctAnswer', '')}", bold=True, size_half_pts=21, space_after=30))
                    if or_q.get("stepByStepSolution"):
                        paras.append(_p(f"Marking Scheme / Steps: {or_q['stepByStepSolution']}", size_half_pts=20, space_after=70))

    return paras


def build_papers_docx_bytes(papers: list[dict], include_solutions: bool = True) -> bytes:
    """Build a valid .docx binary containing 1 or more board-formatted sample papers (with embedded diagrams)."""
    all_paragraphs: list[str] = []
    media_entries: list[tuple[str, bytes]] = []
    for idx, paper in enumerate(papers):
        if idx > 0:
            all_paragraphs.append(_p("", page_break_before=True, space_after=0))
        all_paragraphs.extend(_render_paper_paragraphs(paper, include_solutions=include_solutions, media_entries=media_entries))

    rels_extra = "".join(
        f'<Relationship Id="rIdImg{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="{target}"/>'
        for i, (target, _) in enumerate(media_entries, 1)
    )
    doc_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        + rels_extra
        + "</Relationships>"
    )

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        "<w:body>"
        + "".join(all_paragraphs)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>'
        "</w:body></w:document>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML.strip())
        zf.writestr("_rels/.rels", RELS_XML.strip())
        zf.writestr("word/_rels/document.xml.rels", doc_rels_xml)
        zf.writestr("word/styles.xml", STYLES_XML.strip())
        for target, png_bytes in media_entries:
            zf.writestr(f"word/{target}", png_bytes)
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()
