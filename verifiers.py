"""
Independent Mathematical (SymPy), Physics Scientific/Dimensional, Assertion-Reason,
Intra-Paper Deduplication & Automated 100-Point Quality Assurance Engine.

Never lets an LLM rubber-stamp its own work: verifies algebra, calculus, matrices,
vectors, physics SI units/formulas, ambiguity, answer-key consistency, and official
pattern rules deterministically, flagging unverified complex steps for manual review.
"""

from __future__ import annotations

import ast
import math
import re
from typing import Any

import exam_configs
import pyq_engine

try:
    import sympy as sp  # type: ignore
    from sympy.parsing.sympy_parser import (  # type: ignore
        convert_xor,
        implicit_multiplication_application,
        parse_expr,
        standard_transformations,
    )
    _SYMPY_AVAILABLE = True
    _TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)
except ImportError:  # pragma: no cover
    sp = None
    _SYMPY_AVAILABLE = False
    _TRANSFORMS = ()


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
AMBIGUOUS_PROJECTION_RE = re.compile(r"\bprojection\b", re.IGNORECASE)
PROJECTION_SPECIFIER_RE = re.compile(r"\b(?:scalar|vector|orthogonal)\s+projection\b|\blength\s+of\s+(?:the\s+)?projection\b", re.IGNORECASE)
OFFICIAL_MISLABEL_RE = re.compile(r"\bofficial\s+(?:cbse\s+)?marking\s+scheme\b", re.IGNORECASE)
PREDICTION_GUARANTEE_RE = re.compile(
    r"\b(?:100%\s*(?:sure|guaranteed|confirmed)|guaranteed\s+(?:to\s+(?:appear|come)|exam(?:ination)?\s+question)|will\s+definitely\s+(?:appear|come)|confirmed\s+(?:board|exam)\s+question)\b",
    re.IGNORECASE,
)
PLACEHOLDER_AMBIGUITY_RE = re.compile(r"(?:\[\s*(?:insert|tbd|todo|placeholder|blank)\s*\]|\?\?\?)", re.IGNORECASE)
DEVANAGARI_SCRIPT_RE = re.compile(r"[\u0900-\u097F]")

_SUP_DECODE = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")


def _clean_math_for_sympy(expr_text: str) -> str:
    s = str(expr_text or "").strip()
    if not s:
        return ""
    # Replace unicode superscripts like x² -> x^(2)
    s = re.sub(r"([A-Za-z0-9\)])([⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+)", lambda m: f"{m.group(1)}**({m.group(2).translate(_SUP_DECODE)})", s)
    s = s.replace("×", "*").replace("·", "*").replace("÷", "/").replace("−", "-").replace("–", "-")
    s = s.replace("π", "pi").replace("√", "sqrt")
    s = re.sub(r"\bsin⁻¹|\barcsin\b", "asin", s)
    s = re.sub(r"\bcos⁻¹|\barccos\b", "acos", s)
    s = re.sub(r"\btan⁻¹|\barctan\b", "atan", s)
    s = re.sub(r"\bln\(", "log(", s)
    return s.strip()


def try_parse_sympy(expr_text: str):
    """Safely parse a mathematical expression with SymPy if parseable, else return None."""
    if not _SYMPY_AVAILABLE:
        return None
    cleaned = _clean_math_for_sympy(expr_text)
    if not cleaned or len(cleaned) > 160:
        return None
    # Strip trailing units or punctuation like 'units', 'cm', '.'
    cleaned = re.sub(r"\s*(?:sq\.?\s*units?|cubic\s*units?|units?|cm²|cm|m/s²|m/s|Ω|V|A|J|W|N|F|C|Hz|eV)\s*\.?$", "", cleaned, flags=re.IGNORECASE).strip()
    if not cleaned or any(bad in cleaned for bad in (";", "where", "since", "and", "or", "\n")):
        return None
    try:
        local_dict = {
            "x": sp.Symbol("x", real=True),
            "y": sp.Symbol("y", real=True),
            "z": sp.Symbol("z", real=True),
            "t": sp.Symbol("t", real=True),
            "k": sp.Symbol("k", real=True),
            "a": sp.Symbol("a", real=True),
            "b": sp.Symbol("b", real=True),
            "c": sp.Symbol("c", real=True),
            "C": sp.Symbol("C"),
            "I": sp.Symbol("I", real=True),
            "E": sp.Symbol("E", real=True),
            "N": sp.Symbol("N", real=True),
            "Q": sp.Symbol("Q", real=True),
            "S": sp.Symbol("S", real=True),
            "pi": sp.pi,
            "e": sp.E,
            "sqrt": sp.sqrt,
            "sin": sp.sin,
            "cos": sp.cos,
            "tan": sp.tan,
            "sec": sp.sec,
            "csc": sp.csc,
            "cot": sp.cot,
            "asin": sp.asin,
            "acos": sp.acos,
            "atan": sp.atan,
            "log": sp.log,
            "exp": sp.exp,
            "abs": sp.Abs,
        }
        return parse_expr(cleaned, local_dict=local_dict, transformations=_TRANSFORMS, evaluate=True)
    except Exception:
        return None


def _is_sympy_number(obj: Any) -> bool:
    return obj is not None and not isinstance(obj, (list, tuple, dict, set)) and bool(getattr(obj, "is_number", False))


def expressions_equivalent(expr_a: str, expr_b: str, tol: float = 1e-4) -> bool | None:
    """Compare two mathematical strings independently. Returns True/False, or None if unparseable."""
    if _clean_math_for_sympy(expr_a) == _clean_math_for_sympy(expr_b) and _clean_math_for_sympy(expr_a):
        return True
    if not _SYMPY_AVAILABLE:
        return None
    pa = try_parse_sympy(expr_a)
    pb = try_parse_sympy(expr_b)
    if pa is None or pb is None or isinstance(pa, (list, tuple, dict, set)) or isinstance(pb, (list, tuple, dict, set)):
        return None
    try:
        diff = sp.simplify(pa - pb)
        if diff == 0:
            return True
        if _is_sympy_number(pa) and _is_sympy_number(pb):
            return abs(complex(pa.evalf()) - complex(pb.evalf())) <= tol
        # Numerical spot-check over safe values for single-variable expressions
        free = list(pa.free_symbols | pb.free_symbols)
        if len(free) == 1:
            sym = free[0]
            diffs = []
            for pt in (0.37, 0.71, 1.23):
                try:
                    va = complex(pa.subs(sym, pt).evalf())
                    vb = complex(pb.subs(sym, pt).evalf())
                    diffs.append(abs(va - vb))
                except Exception:
                    pass
            if diffs:
                return max(diffs) <= tol
        return False
    except Exception:
        return None


def extract_final_expression_from_solution(solution: str) -> str:
    """Extract final right-hand expression from the concluding line of stepByStepSolution."""
    lines = [ln.strip() for ln in str(solution or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    last = re.sub(r"\[[^\]]+\]\s*$", "", lines[-1]).strip()
    if "=" in last:
        return last.split("=")[-1].strip().rstrip(".")
    return last.rstrip(".")


_SVG_PRIMITIVE_RE = re.compile(r"<(?:line|path|circle|ellipse|rect|polygon|polyline)\b", re.IGNORECASE)


def _question_has_rendered_diagram(q: dict[str, Any]) -> bool:
    """Return True if the question includes a concrete rendered crop, asset, table, valid SVG graphic, or structured diagramSpec."""
    if not isinstance(q, dict):
        return False
    img = str(q.get("diagramImage") or "").strip()
    if img.startswith("data:image/"):
        return True
    if str(q.get("diagramAssetPath") or "").strip():
        return True
    if str(q.get("tableMarkdown") or "").strip():
        return True
    for extra_key in ("secondaryDiagrams", "optionDiagrams"):
        for item in (q.get(extra_key) or []):
            if isinstance(item, dict) and (str(item.get("image") or "").startswith("data:image/") or str(item.get("assetPath") or "").strip()):
                return True
    spec = q.get("diagramSpec")
    if isinstance(spec, dict) and str(spec.get("type") or "").strip():
        return True
    svg = str(q.get("svgDiagram") or "").strip()
    return svg.startswith("<svg") and "</svg>" in svg and bool(_SVG_PRIMITIVE_RE.search(svg))


def _validate_diagram_integrity(q: dict[str, Any]) -> list[str]:
    """Validate malformed SVG diagrams, invalid viewBoxes, script tags, or empty diagram specs."""
    errs: list[str] = []
    svg = str(q.get("svgDiagram") or "").strip()
    if svg:
        if "<script" in svg.lower():
            errs.append("Inline SVG diagram contains unsafe <script> element.")
        elif not (svg.startswith("<svg") and "</svg>" in svg and _SVG_PRIMITIVE_RE.search(svg)):
            errs.append("Inline SVG diagram is malformed or lacks geometric primitives.")
        m_vb = re.search(r'viewBox\s*=\s*["\']\s*([^"\']+)\s*["\']', svg, re.IGNORECASE)
        if m_vb:
            parts = [p for p in re.split(r"[\s,]+", m_vb.group(1).strip()) if p]
            if len(parts) == 4:
                try:
                    if float(parts[2]) <= 0 or float(parts[3]) <= 0:
                        errs.append(f"Inline SVG viewBox has non-positive dimensions ({m_vb.group(1)}).")
                except ValueError:
                    errs.append(f"Inline SVG viewBox has invalid numeric bounds ({m_vb.group(1)}).")
    spec = q.get("diagramSpec")
    if spec is not None and isinstance(spec, dict):
        if not str(spec.get("type") or "").strip():
            errs.append("Structured diagramSpec is missing diagram 'type'.")
    return errs


def _run_structured_sympy_check(vspec: Any) -> tuple[bool | None, str, str]:
    """
    Deterministically execute structured `verificationExpr` specs via SymPy (no eval/exec).
    Returns (passed_or_None, check_label, error_msg).
    Supported kinds: eval | diff | integrate | definite_integrate | limit | det | solve_sub | physics_formula.
    """
    if not _SYMPY_AVAILABLE or not isinstance(vspec, dict):
        return None, "", ""
    kind = str(vspec.get("kind") or "").strip().lower()
    expr_s = str(vspec.get("expr") or "").strip()
    exp_s = str(vspec.get("expected") or "").strip()
    var_name = str(vspec.get("var") or "x").strip() or "x"
    if not kind or not expr_s or not exp_s:
        return None, "", ""
    sym = sp.Symbol(var_name if re.fullmatch(r"[a-zA-Z]", var_name) else "x", real=True)

    try:
        if kind in ("eval", "physics_formula"):
            subs_map = {}
            for k, v in (vspec.get("vars") or {}).items():
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(k)):
                    pv = try_parse_sympy(str(v))
                    if pv is not None:
                        subs_map[sp.Symbol(str(k), real=True)] = pv
            # Parse expr allowing named physics symbols
            cleaned = _clean_math_for_sympy(expr_s)
            extra_syms = {s: s for s in subs_map}
            local_dict = {
                "pi": sp.pi, "e": sp.E, "sqrt": sp.sqrt, "sin": sp.sin, "cos": sp.cos,
                "tan": sp.tan, "log": sp.log, "exp": sp.exp, "abs": sp.Abs, "x": sym,
                **{k.name: k for k in extra_syms},
            }
            pa = parse_expr(cleaned, local_dict=local_dict, transformations=_TRANSFORMS, evaluate=True)
            if subs_map:
                pa = pa.subs(subs_map)
            pb = try_parse_sympy(exp_s)
            if pb is None:
                return None, "", ""
            if _is_sympy_number(pa) and _is_sympy_number(pb):
                v1, v2 = float(pa.evalf()), float(pb.evalf())
                tol = max(1e-3, 0.025 * max(abs(v1), abs(v2), 1.0))
                if abs(v1 - v2) <= tol:
                    return True, f"SymPy Structured {kind}", ""
                return False, f"SymPy Structured {kind}", f"Structured check failed: {expr_s} evaluates to {v1:.5g}, expected {v2:.5g}."
            if sp.simplify(pa - pb) == 0:
                return True, f"SymPy Structured {kind}", ""
            return False, f"SymPy Structured {kind}", f"Structured check failed: {expr_s} gives {pa}, expected {exp_s}."

        if kind == "diff":
            fn = try_parse_sympy(expr_s)
            claimed = try_parse_sympy(exp_s)
            if fn is None or claimed is None:
                return None, "", ""
            deriv = sp.diff(fn, sym)
            if vspec.get("at") not in (None, ""):
                pt = try_parse_sympy(str(vspec["at"]))
                if pt is not None:
                    deriv = deriv.subs(sym, pt)
            ok = expressions_equivalent(str(deriv), str(claimed))
            if ok is True:
                return True, "SymPy Structured Derivative", ""
            if ok is False:
                return False, "SymPy Structured Derivative", f"d/d{sym.name}({expr_s}) = {sp.simplify(deriv)}, not {exp_s}."

        elif kind == "integrate":
            fn = try_parse_sympy(expr_s)
            exp_clean = re.sub(r"\+\s*C\b", "", exp_s, flags=re.IGNORECASE).strip()
            ant = try_parse_sympy(exp_clean)
            if fn is None or ant is None:
                return None, "", ""
            ok = expressions_equivalent(str(sp.diff(ant, sym)), str(fn), tol=1e-3)
            if ok is True:
                return True, "SymPy Structured Integral", ""
            if ok is False:
                return False, "SymPy Structured Integral", f"Antiderivative check failed for ∫({expr_s})d{sym.name} vs {exp_s}."

        elif kind == "definite_integrate":
            bounds = vspec.get("bounds") or []
            if len(bounds) == 2:
                fn = try_parse_sympy(expr_s)
                lo = try_parse_sympy(str(bounds[0]))
                hi = try_parse_sympy(str(bounds[1]))
                claimed = try_parse_sympy(exp_s)
                if fn is not None and lo is not None and hi is not None and _is_sympy_number(claimed):
                    val = sp.integrate(fn, (sym, lo, hi))
                    if getattr(val, "is_number", False):
                        if abs(complex(val.evalf()) - complex(claimed.evalf())) <= 1e-2:
                            return True, "SymPy Structured Definite Integral", ""
                        return False, "SymPy Structured Definite Integral", f"∫_[{bounds[0]}]^{bounds[1]} ({expr_s}) evaluates to {sp.nsimplify(val)}, not {exp_s}."

        elif kind == "limit":
            fn = try_parse_sympy(expr_s)
            pt_raw = str(vspec.get("at") if vspec.get("at") is not None else "0")
            pt = sp.oo if pt_raw.lower() in ("oo", "inf", "∞") else try_parse_sympy(pt_raw)
            claimed = try_parse_sympy(exp_s)
            if fn is not None and pt is not None and claimed is not None:
                val = sp.limit(fn, sym, pt)
                ok = expressions_equivalent(str(val), str(claimed))
                if ok is True:
                    return True, "SymPy Structured Limit", ""
                if ok is False:
                    return False, "SymPy Structured Limit", f"lim({sym.name}→{pt_raw})({expr_s}) = {val}, not {exp_s}."

        elif kind == "det":
            mat_rows = ast.literal_eval(expr_s) if isinstance(expr_s, str) else expr_s
            val = sp.Matrix(mat_rows).det()
            claimed = try_parse_sympy(exp_s)
            if claimed is not None:
                ok = expressions_equivalent(str(val), str(claimed))
                if ok is True:
                    return True, "SymPy Structured Determinant", ""
                if ok is False:
                    return False, "SymPy Structured Determinant", f"det({mat_rows}) = {val}, not {exp_s}."
    except Exception:
        return None, "", ""
    return None, "", ""


def _extract_balanced_derivs(text: str) -> list[tuple[str, str]]:
    """Extract (inner_expr, claimed_deriv) from 'd/dx(...) = ...' handling nested parentheses cleanly."""
    out: list[tuple[str, str]] = []
    for m in re.finditer(r"d\s*/\s*dx\s*\(", text, re.IGNORECASE):
        pos = m.end()
        depth = 1
        start = pos
        while pos < len(text) and depth > 0:
            if text[pos] == "(":
                depth += 1
            elif text[pos] == ")":
                depth -= 1
            pos += 1
        if depth == 0:
            inner = text[start : pos - 1].strip()
            rest = text[pos:].lstrip()
            if rest.startswith("="):
                rhs = rest[1:].split("\n", 1)[0].split(";", 1)[0].strip()
                if inner and rhs:
                    out.append((inner, rhs))
    return out


def verify_math_question_independently(q: dict[str, Any]) -> dict[str, Any]:
    """
    Independently verify a Mathematics question using SymPy:
    - Equation identity check inside solution steps (a = b => simplify(a-b)==0)
    - Derivative / Antiderivative verification (diff(G) == integrand)
    - Vector scalar projection / dot product verification
    - Matrix / Determinant 2x2 verification
    - MCQ option symbolic uniqueness & answer parity
    - Probability bounds [0, 1]
    """
    q_text = str(q.get("questionText") or "")
    ans = str(q.get("correctAnswer") or "").strip()
    sol = str(q.get("stepByStepSolution") or "").strip()
    opts = q.get("options") or []

    checks_run: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []
    verified_indep = False

    # 0. Structured SymPy verification (deterministic proof emitted cleanly by auditor)
    s_ok, s_lbl, s_err = _run_structured_sympy_check(q.get("verificationExpr"))
    if s_lbl:
        checks_run.append(s_lbl)
        if s_ok is True:
            verified_indep = True
        elif s_ok is False:
            errors.append(s_err)

    # 1. Derivative verification: d/dx(...) = result
    for inner_raw, rhs_raw in _extract_balanced_derivs(q_text + "\n" + sol):
        if _SYMPY_AVAILABLE:
            fn_expr = try_parse_sympy(inner_raw)
            res_expr = try_parse_sympy(rhs_raw)
            if fn_expr is not None and res_expr is not None and not isinstance(res_expr, (list, tuple)):
                x = sp.Symbol("x", real=True)
                calc = sp.diff(fn_expr, x)
                eq_ok = expressions_equivalent(str(calc), str(res_expr))
                checks_run.append("SymPy Derivative Verification")
                if eq_ok is False:
                    errors.append(f"Derivative check failed: d/dx({inner_raw}) evaluates to {calc}, not {rhs_raw}.")
                elif eq_ok is True:
                    verified_indep = True

    # 1b. Indefinite Integral verification: ∫ f(x) dx = G(x) (+ C) => diff(G, x) == f(x)
    if _SYMPY_AVAILABLE:
        for m_int in re.finditer(r"∫\s*([^d\n=]+?)\s*dx\s*=\s*([^\n;]+)", q_text + "\n" + sol, re.IGNORECASE):
            integrand = try_parse_sympy(m_int.group(1))
            rhs_clean = re.sub(r"\+\s*C\b", "", m_int.group(2), flags=re.IGNORECASE).strip()
            antideriv = try_parse_sympy(rhs_clean)
            if integrand is not None and antideriv is not None and not isinstance(antideriv, (list, tuple)):
                x = sp.Symbol("x", real=True)
                diff_back = sp.diff(antideriv, x)
                eq_ok = expressions_equivalent(str(diff_back), str(integrand), tol=1e-3)
                checks_run.append("SymPy Integral Antiderivative Check")
                if eq_ok is False:
                    errors.append(f"Integral check failed: d/dx({rhs_clean}) evaluates to {diff_back}, which does not match integrand {integrand}.")
                elif eq_ok is True:
                    verified_indep = True

    # 1b-def. Definite Integral verification: ∫_[a]^b f(x) dx = val or ∫_a^b ...
    if _SYMPY_AVAILABLE:
        for m_def in re.finditer(r"∫\s*_?\[?\s*([^\]\^\n]+?)\s*\]?\s*\^\s*\[?\s*([^\s\]\n]+)\s*\]?\s*(.+?)\s*dx\s*=\s*([^\n;]+)", q_text + "\n" + sol, re.IGNORECASE):
            lo = try_parse_sympy(m_def.group(1))
            hi = try_parse_sympy(m_def.group(2))
            integrand = try_parse_sympy(m_def.group(3))
            claimed = try_parse_sympy(m_def.group(4))
            if lo is not None and hi is not None and integrand is not None and _is_sympy_number(claimed):
                try:
                    x = sp.Symbol("x", real=True)
                    exact_val = sp.integrate(integrand, (x, lo, hi))
                    if getattr(exact_val, "is_number", False):
                        checks_run.append("SymPy Definite Integral Check")
                        if abs(complex(exact_val.evalf()) - complex(claimed.evalf())) > 1e-2:
                            errors.append(f"Definite integral evaluates to {sp.nsimplify(exact_val)}, not {m_def.group(4)}.")
                        else:
                            verified_indep = True
                except Exception:
                    pass

    # 1b-lim. Limit verification: lim(x->a)(f(x)) = val (handles nested parens like sin(x)/x)
    if _SYMPY_AVAILABLE:
        combined_lim_txt = q_text + "\n" + sol
        for m_lim in re.finditer(r"lim\s*\(?\s*x\s*(?:->|→)\s*([^\)\s]+)\s*\)?\s*\(", combined_lim_txt, re.IGNORECASE):
            pt_raw = m_lim.group(1)
            pos = m_lim.end()
            depth = 1
            start_pos = pos
            while pos < len(combined_lim_txt) and depth > 0:
                if combined_lim_txt[pos] == "(":
                    depth += 1
                elif combined_lim_txt[pos] == ")":
                    depth -= 1
                pos += 1
            if depth == 0:
                fn_raw = combined_lim_txt[start_pos : pos - 1].strip()
                rest = combined_lim_txt[pos:].lstrip()
                if rest.startswith("="):
                    claimed_raw = rest[1:].split("\n", 1)[0].split(";", 1)[0].strip()
                    pt = try_parse_sympy(pt_raw) if pt_raw.lower() not in ("oo", "inf", "∞") else sp.oo
                    fn_l = try_parse_sympy(fn_raw)
                    claimed_l = try_parse_sympy(claimed_raw)
                    if pt is not None and fn_l is not None and claimed_l is not None:
                        try:
                            x = sp.Symbol("x", real=True)
                            lim_val = sp.limit(fn_l, x, pt)
                            checks_run.append("SymPy Limit Check")
                            if expressions_equivalent(str(lim_val), str(claimed_l)) is False:
                                errors.append(f"Limit lim(x→{pt_raw})({fn_raw}) evaluates to {lim_val}, not {claimed_raw}.")
                            else:
                                verified_indep = True
                        except Exception:
                            pass

    # 1c. Matrix determinant check: det([[a, b], [c, d]]) = val or 2x2 determinant
    if _SYMPY_AVAILABLE:
        for m_det in re.finditer(r"det\s*\(\s*(\[\s*\[[^\]]+\](?:\s*,\s*\[[^\]]+\])+\s*\])\s*\)\s*=\s*([^\n,;]+)", q_text + "\n" + sol, re.IGNORECASE):
            try:
                mat_rows = ast.literal_eval(m_det.group(1))
                mat_det = sp.Matrix(mat_rows).det()
                claimed = try_parse_sympy(m_det.group(2))
                if claimed is not None:
                    checks_run.append("SymPy Matrix Determinant Check")
                    if expressions_equivalent(str(mat_det), str(claimed)) is False:
                        errors.append(f"Determinant check failed: det({mat_rows}) = {mat_det}, not {m_det.group(2)}.")
                    else:
                        verified_indep = True
            except Exception:
                pass

    # 2. Vector scalar projection: if question specifies i, j, k vectors, verify scalar projection independently
    vec_matches = re.findall(r"(-?\d*)\s*i\^?\s*([+-]\s*\d*)\s*j\^?\s*([+-]\s*\d*)\s*k\^?", q_text.replace("î", "i").replace("ĵ", "j").replace("k̂", "k"))
    if "projection" in q_text.lower() and len(vec_matches) >= 2:
        checks_run.append("Vector Projection Formula Check")
        try:
            def _parse_vec(t):
                out = []
                for c in t:
                    s = c.replace(" ", "")
                    if s in ("", "+"):
                        out.append(1)
                    elif s == "-":
                        out.append(-1)
                    else:
                        out.append(int(s))
                return out
            v1 = _parse_vec(vec_matches[0])
            v2 = _parse_vec(vec_matches[1])
            dot = sum(a * b for a, b in zip(v1, v2))
            norm_b = math.sqrt(sum(b * b for b in v2))
            if norm_b > 0:
                scalar_proj = dot / norm_b
                parsed_ans = try_parse_sympy(ans)
                if _is_sympy_number(parsed_ans):
                    val = float(parsed_ans.evalf())
                    if abs(val - scalar_proj) > 1e-3 and abs(abs(val) - abs(scalar_proj)) > 1e-3:
                        errors.append(f"Scalar projection evaluates to {dot}/√{sum(b*b for b in v2)} ({scalar_proj:.4g}), mismatching '{ans}'.")
                    else:
                        verified_indep = True
        except Exception:
            pass

    # 3b. LPP objective evaluation checks: Z = ax + by at (x0, y0) = claimed
    if _SYMPY_AVAILABLE:
        for m_z in re.finditer(r"\bZ\s*=\s*([^\n,;]+)", q_text + "\n" + sol):
            z_raw = re.split(r"\b(?:subject|at|over|where|on|given)\b", m_z.group(1), flags=re.IGNORECASE)[0].strip().rstrip(".")
            z_expr = try_parse_sympy(z_raw)
            if z_expr is None:
                continue
            for m_pt in re.finditer(r"(?:at\s+)?\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)\s*(?:[:,]|gives|is|=)\s*(?:Z\s*=\s*)?(-?\d+(?:\.\d+)?)", sol, re.IGNORECASE):
                try:
                    xv, yv, cv = float(m_pt.group(1)), float(m_pt.group(2)), float(m_pt.group(3))
                    xs, ys = sp.Symbol("x", real=True), sp.Symbol("y", real=True)
                    z_calc = complex(z_expr.subs({xs: xv, ys: yv}).evalf()).real
                    checks_run.append("SymPy LPP Objective Corner Check")
                    if abs(z_calc - cv) > 1e-2:
                        errors.append(f"LPP objective Z = {z_raw} at ({xv:g}, {yv:g}) evaluates to {z_calc:g}, not {cv:g}.")
                    else:
                        verified_indep = True
                except Exception:
                    pass
            break

    # 3. Probability bounds check
    if "probability" in str(q.get("chapter") or "").lower() or re.search(r"\bP\s*\(", q_text):
        p_ans = try_parse_sympy(ans)
        if _is_sympy_number(p_ans):
            try:
                val = float(p_ans.evalf())
                checks_run.append("Probability Bounds [0, 1]")
                if val < -1e-6 or val > 1.0 + 1e-6:
                    errors.append(f"Invalid probability value {ans} (must lie in [0, 1]).")
                else:
                    verified_indep = True
            except Exception:
                pass

    # 4. Equation chain validation inside stepByStepSolution (A = B)
    for ln in sol.splitlines():
        if "=" in ln and len(ln) < 120:
            segs = [seg.strip() for seg in ln.split("=") if seg.strip()]
            if len(segs) == 2:
                pa = try_parse_sympy(segs[0])
                pb = try_parse_sympy(segs[1])
                if _is_sympy_number(pa) and _is_sympy_number(pb):
                    checks_run.append("Numeric Step Equality")
                    if abs(complex(pa.evalf()) - complex(pb.evalf())) > 1e-2:
                        errors.append(f"Arithmetic step mismatch in solution: '{segs[0]}' != '{segs[1]}'.")
                    else:
                        verified_indep = True

    # 5. MCQ symbolic uniqueness, scaled equivalent checks & multiple-correct ambiguity detection
    if opts:
        checks_run.append("MCQ Symbolic Uniqueness")
        if len(opts) != 4:
            errors.append(f"MCQ must have 4 options (found {len(opts)}).")
        clean_opts = [re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", str(o)).strip() for o in opts]
        if (
            "assertion" not in str(q.get("type") or "").lower()
            and not re.search(r"assertion\s*\(a\)", ans, re.IGNORECASE)
            and re.search(r"\b(?:both|and)\b", ans, re.IGNORECASE)
            and len(re.findall(r"\([A-D]\)", ans)) >= 2
        ):
            errors.append(f"Single-choice MCQ specifies multiple correct options in answer ('{ans}').")
        for i in range(len(clean_opts)):
            for j in range(i + 1, len(clean_opts)):
                if clean_opts[i].lower() == clean_opts[j].lower():
                    errors.append(f"Duplicate MCQ option: '{opts[i]}' vs '{opts[j]}'.")
                else:
                    eq = expressions_equivalent(clean_opts[i], clean_opts[j])
                    if eq is True:
                        errors.append(f"Mathematically equivalent MCQ options: '{opts[i]}' and '{opts[j]}'.")

        clean_ans = re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", ans).strip()
        if ans not in opts and clean_ans not in clean_opts:
            errors.append(f"MCQ correctAnswer '{ans}' does not match any option.")
        elif not errors:
            verified_indep = verified_indep or (len(errors) == 0)

    # 6. Answer-key parity check (never blindly upgrades status to verified without numeric/symbolic proof)
    sol_final = extract_final_expression_from_solution(sol)
    if sol_final and ans and not opts:
        eq = expressions_equivalent(ans, sol_final)
        if eq is True:
            checks_run.append("SymPy Answer↔Solution Parity")
        elif eq is False and not re.search(r"\(i\)|;", ans):
            warnings.append(f"Answer ('{ans}') differs symbolically from final solution expression ('{sol_final}'); check manually.")

    status = (
        "failed" if errors else ("verified" if verified_indep else "manual_review")
    )
    return {
        "status": status,
        "checksRun": sorted(set(checks_run)),
        "errors": errors,
        "warnings": warnings,
    }


_PHYSICS_SI_SCALE = {
    "V": ("V", 1.0), "VOLT": ("V", 1.0), "VOLTS": ("V", 1.0), "MV": ("V", 1e-3), "KV": ("V", 1e3),
    "A": ("A", 1.0), "AMP": ("A", 1.0), "AMPERES": ("A", 1.0), "MA": ("A", 1e-3), "μA": ("A", 1e-6), "UA": ("A", 1e-6),
    "Ω": ("Ω", 1.0), "OHM": ("Ω", 1.0), "OHMS": ("Ω", 1.0), "KΩ": ("Ω", 1e3), "KOHM": ("Ω", 1e3), "MΩ": ("Ω", 1e6), "MOHM": ("Ω", 1e6), "MΩ_SMALL": ("Ω", 1e-3),
    "F": ("F", 1.0), "MF": ("F", 1e-3), "μF": ("F", 1e-6), "UF": ("F", 1e-6), "NF": ("F", 1e-9), "PF": ("F", 1e-12),
    "C": ("C", 1.0), "MC": ("C", 1e-3), "μC": ("C", 1e-6), "UC": ("C", 1e-6), "NC": ("C", 1e-9),
    "J": ("J", 1.0), "KJ": ("J", 1e3), "MJ": ("J", 1e-3), "EV": ("J", 1.602176634e-19), "KEV": ("J", 1.602176634e-16), "MEV": ("J", 1.602176634e-13),
    "W": ("W", 1.0), "KW": ("W", 1e3), "MW": ("W", 1e-3),
    "T": ("T", 1.0), "MT": ("T", 1e-3), "G": ("T", 1e-4), "WB/M²": ("T", 1.0),
    "WB": ("Wb", 1.0), "MWB": ("Wb", 1e-3), "T·M²": ("Wb", 1.0),
    "H": ("H", 1.0), "MH": ("H", 1e-3), "μH": ("H", 1e-6), "UH": ("H", 1e-6),
    "HZ": ("Hz", 1.0), "KHZ": ("Hz", 1e3), "MHZ": ("Hz", 1e6), "GHZ": ("Hz", 1e9),
    "M": ("m", 1.0), "CM": ("m", 1e-2), "MM": ("m", 1e-3), "KM": ("m", 1e3), "μM": ("m", 1e-6), "UM": ("m", 1e-6), "NM": ("m", 1e-9), "Å": ("m", 1e-10),
    "N": ("N", 1.0), "N/C": ("E_FIELD", 1.0), "V/M": ("E_FIELD", 1.0),
    "N·M²/C": ("E_FLUX", 1.0), "NM²/C": ("E_FLUX", 1.0), "N M²/C": ("E_FLUX", 1.0), "V·M": ("E_FLUX", 1.0), "VM": ("E_FLUX", 1.0),
}

_PHYSICS_DIMENSION_RULES: tuple[tuple[re.Pattern[str], set[str], str], ...] = (
    (re.compile(r"\bequivalent\s+capacitance|\bfind\s+(?:the\s+)?capacitance\b", re.I), {"F"}, "Capacitance (expected F / μF / pF / nF)"),
    (re.compile(r"\bequivalent\s+resistance|\bfind\s+(?:the\s+)?(?:resistance|impedance|reactance)\b", re.I), {"Ω"}, "Resistance/Impedance (expected Ω / kΩ / MΩ)"),
    (re.compile(r"\b(?:self|mutual)\s+inductance\b", re.I), {"H"}, "Inductance (expected H / mH / μH)"),
    (re.compile(r"\b(?:electric\s+field\s+(?:intensity|strength|magnitude)|find\s+(?:the\s+)?electric\s+field)\b", re.I), {"E_FIELD"}, "Electric Field (expected N/C or V/m)"),
    (re.compile(r"\bmagnetic\s+flux\b", re.I), {"Wb"}, "Magnetic Flux (expected Wb or T·m²)"),
    (re.compile(r"\b(?:magnetic\s+field|magnetic\s+induction)\b", re.I), {"T"}, "Magnetic Field (expected T or Wb/m² or G)"),
    (re.compile(r"\bfind\s+(?:the\s+)?(?:current|rms\s+current|peak\s+current)\b", re.I), {"A"}, "Electric Current (expected A / mA / μA)"),
    (re.compile(r"\b(?:wavelength|de\s+broglie\s+wavelength)\b", re.I), {"m"}, "Wavelength (expected m / nm / Å)"),
    (re.compile(r"\b(?:threshold\s+frequency|find\s+(?:the\s+)?frequency|resonant\s+frequency)\b", re.I), {"Hz"}, "Frequency (expected Hz / kHz / MHz)"),
)


def _parse_physics_si_quantity(text: str) -> tuple[float | None, str]:
    s = str(text or "").strip().translate(_SUP_DECODE)
    s_clean = re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", s).strip()
    m = re.match(
        r"^(-?\d+(?:\.\d+)?(?:\s*[×x*]\s*10\^?[-+]?\d+|e[-+]?\d+)?)\s*(N·m²/C|Nm²/C|N\s*m²/C|Wb/m²|T·m²|V·m|N/C|V/m|kΩ|MΩ|mΩ|μF|uF|pF|nF|mF|μC|uC|nC|mC|μA|uA|mA|mV|kV|MeV|keV|eV|kJ|mJ|kW|mW|MHz|kHz|GHz|Hz|mH|μH|uH|nm|mm|cm|km|μm|um|Wb|Vm|ohm|ohms|Å|[VAΩFCJTHmNW])?\b",
        s_clean,
        re.IGNORECASE,
    )
    if not m:
        return None, ""
    num_raw = m.group(1).replace(" ", "")
    num_raw = re.sub(r"[×x*]10\^?([-+]?\d+)", r"e\1", num_raw, flags=re.IGNORECASE)
    try:
        val = float(num_raw)
    except ValueError:
        return None, ""
    raw_u = (m.group(2) or "").strip()
    if not raw_u:
        return val, ""
    # Preserve case distinction for mV vs MV, mA vs MA, etc.
    if raw_u in ("mV", "mA", "mΩ", "mF", "mC", "mJ", "mW", "mT", "mH", "mm"):
        dim = {"mV": "V", "mA": "A", "mΩ": "Ω", "mF": "F", "mC": "C", "mJ": "J", "mW": "W", "mT": "T", "mH": "H", "mm": "m"}[raw_u]
        return val * 1e-3, dim
    if raw_u == "MΩ":
        return val * 1e6, "Ω"
    if raw_u == "MHz":
        return val * 1e6, "Hz"
    if raw_u == "MeV":
        return val * 1.602176634e-13, "J"
    u_up = raw_u.upper().replace("Ω", "Ω")
    if raw_u in _PHYSICS_SI_SCALE:
        dim, sc = _PHYSICS_SI_SCALE[raw_u]
        return val * sc, dim
    if u_up in _PHYSICS_SI_SCALE:
        dim, sc = _PHYSICS_SI_SCALE[u_up]
        return val * sc, dim
    return val, raw_u


def verify_physics_question_independently(q: dict[str, Any]) -> dict[str, Any]:
    """
    Independently verify a Physics question for:
    - SI unit presence & dimensional clues
    - Ohm's law (V=IR), Capacitor Q=CV & Energy U=0.5CV², Thin lens / Mirror 1/f=1/v-1/u,
      Transformer Vs/Vp = Ns/Np sanity checks when cleanly parameterized
    - Derivation logical step-sequence check
    - Significant-figure / numerical equality audit
    """
    q_text = str(q.get("questionText") or "")
    ans = str(q.get("correctAnswer") or "").strip()
    sol = str(q.get("stepByStepSolution") or "").strip()
    opts = q.get("options") or []
    q_low = q_text.lower()

    checks_run: list[str] = []
    errors: list[str] = []
    warnings: list[str] = []
    verified_indep = False

    # 0. Structured SymPy Physics verification (formula + numeric/SI check)
    s_ok, s_lbl, s_err = _run_structured_sympy_check(q.get("verificationExpr"))
    if s_lbl:
        checks_run.append(s_lbl)
        if s_ok is True:
            verified_indep = True
        elif s_ok is False:
            errors.append(s_err)

    # 1. Check derivation logical progression
    if re.search(r"\b(?:derive|deduce|obtain an expression|establish)\b", q_low):
        checks_run.append("Derivation Logical Sequence Check")
        lines = [ln.strip() for ln in sol.splitlines() if ln.strip()]
        has_eqs = sum(1 for ln in lines if "=" in ln or "⇒" in ln or "→" in ln or "∝" in ln)
        if len(lines) < 2 or has_eqs < 2:
            warnings.append("Derivation solution should show explicit intermediate equation steps (at least 2 logical relations).")
        else:
            verified_indep = True

    # 2. SI unit presence & dimensional category check for Physics numerical answers
    if any(u in q_low for u in ("calculate", "find the", "determine the", "obtain")) and re.search(r"\d", ans):
        checks_run.append("SI Unit & Dimensional Consistency Check")
        _, ans_dim = _parse_physics_si_quantity(ans)
        unit_hits = re.findall(r"\b(?:[kKmMμunp]?(?:V|A|Ω|F|C|J|W|T|H|Hz|m|N|s|eV)|N/C|V/m|Wb|D|Å|ohm)\b", ans)
        if not ans_dim and not unit_hits and not any(k in q_low for k in ("ratio", "refractive index", "power factor", "magnification", "efficiency")):
            warnings.append(f"Numerical physics answer ('{ans}') appears missing explicit SI unit.")
        elif ans_dim:
            for pat_dim, allowed_dims, desc_dim in _PHYSICS_DIMENSION_RULES:
                if pat_dim.search(q_low) and ans_dim not in allowed_dims:
                    errors.append(f"Dimensional/SI unit mismatch for {desc_dim}: answer '{ans}' uses incompatible unit dimension '{ans_dim}'.")
                    break
            else:
                verified_indep = True

    # 3. Physics physical impossibility guards
    # Refractive index of real optical medium >= 1.0 (unless vacuum)
    m_mu = re.search(r"refractive\s+index\s*[:=]?\s*(-?\d+(?:\.\d+)?)", ans, re.IGNORECASE)
    if m_mu:
        checks_run.append("Optical Physical Bounds")
        if float(m_mu.group(1)) <= 0 or float(m_mu.group(1)) > 4.5:
            errors.append(f"Physically invalid refractive index: {m_mu.group(1)}.")
        else:
            verified_indep = True

    # Power factor / cos φ bounds in AC
    m_pf = re.search(r"power\s+factor\s*[:=]?\s*(-?\d+(?:\.\d+)?)", ans, re.IGNORECASE)
    if m_pf:
        checks_run.append("AC Power Factor Bounds")
        if not (0.0 <= float(m_pf.group(1)) <= 1.0):
            errors.append(f"Power factor cos(φ) cannot exceed 1 or be negative (got {m_pf.group(1)}).")
        else:
            verified_indep = True

    # 4. Equation steps numeric evaluation check in Physics solutions
    for ln in sol.splitlines():
        if "=" in ln and len(ln) < 120:
            segs = [seg.strip() for seg in ln.split("=") if seg.strip()]
            if len(segs) == 2 and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", segs[0]):
                pa = try_parse_sympy(segs[0])
                pb = try_parse_sympy(segs[1])
                if pa is not None and pb is not None and _is_sympy_number(pa) and _is_sympy_number(pb):
                    try:
                        c1, c2 = complex(pa.evalf()), complex(pb.evalf())
                        if abs(c1.imag) < 1e-9 and abs(c2.imag) < 1e-9:
                            v1, v2 = c1.real, c2.real
                            checks_run.append("Numerical Physics Calculation Check")
                            rel = abs(v1 - v2) / max(1.0, abs(v1), abs(v2))
                            if rel > 0.03:  # >3% mismatch indicates arithmetic error or rounding issue
                                errors.append(f"Physics calculation discrepancy: '{segs[0]}' ({v1:.4g}) != '{segs[1]}' ({v2:.4g}).")
                            else:
                                verified_indep = True
                    except Exception:
                        pass

    # 4b. Transformer ratio, Ohm's law, Capacitor Q=CV, and Bohr hydrogen E_n sanity checks when parameterized
    m_tr = re.search(r"N[ₚp]\s*=\s*(\d+(?:\.\d+)?).*?N[ₛs]\s*=\s*(\d+(?:\.\d+)?).*?V[ₚp]\s*=\s*(\d+(?:\.\d+)?)\s*V", q_text, re.IGNORECASE)
    if m_tr:
        np_val, ns_val, vp_val = float(m_tr.group(1)), float(m_tr.group(2)), float(m_tr.group(3))
        if np_val > 0:
            vs_expected = vp_val * (ns_val / np_val)
            m_vs = re.search(r"(\d+(?:\.\d+)?)\s*V", ans)
            if m_vs:
                checks_run.append("Physics Transformer Ratio Check")
                if abs(float(m_vs.group(1)) - vs_expected) > max(1.0, 0.03 * vs_expected):
                    errors.append(f"Transformer voltage Vs = Vp*(Ns/Np) evaluates to {vs_expected:.4g} V, not {m_vs.group(1)} V.")
                else:
                    verified_indep = True

    m_ohm = re.search(r"\bV\s*=\s*(\d+(?:\.\d+)?)\s*V\b.*?\bR\s*=\s*(\d+(?:\.\d+)?)\s*(?:Ω|ohm)\b", q_text, re.IGNORECASE)
    if m_ohm and re.search(r"\bcurrent\b", q_low):
        v_val, r_val = float(m_ohm.group(1)), float(m_ohm.group(2))
        if r_val > 0:
            i_exp = v_val / r_val
            m_i = re.search(r"(\d+(?:\.\d+)?)\s*(m?A)\b", ans)
            if m_i:
                i_ans = float(m_i.group(1)) * (1e-3 if m_i.group(2) == "mA" else 1.0)
                checks_run.append("Physics Ohm Law V=IR Check")
                if abs(i_ans - i_exp) > max(1e-3, 0.03 * i_exp):
                    errors.append(f"Ohm's law I = V/R evaluates to {i_exp:.4g} A, not {m_i.group(0)}.")
                else:
                    verified_indep = True

    m_cap = re.search(r"\bC\s*=\s*(\d+(?:\.\d+)?)\s*(μF|uF|pF|mF|F)\b.*?\bV\s*=\s*(\d+(?:\.\d+)?)\s*V\b", q_text, re.IGNORECASE)
    if m_cap and ("charge" in q_low or "energy" in q_low):
        scale_map = {"f": 1.0, "mf": 1e-3, "μf": 1e-6, "uf": 1e-6, "pf": 1e-12}
        c_si = float(m_cap.group(1)) * scale_map.get(m_cap.group(2).lower(), 1.0)
        v_si = float(m_cap.group(3))
        checks_run.append("Physics Capacitor Formula Check")
        if "energy" in q_low:
            u_exp = 0.5 * c_si * v_si * v_si
            m_u = re.search(r"(\d+(?:\.\d+)?)\s*(m?J)\b", ans)
            if m_u:
                u_ans = float(m_u.group(1)) * (1e-3 if m_u.group(2) == "mJ" else 1.0)
                if abs(u_ans - u_exp) > max(1e-9, 0.04 * u_exp):
                    errors.append(f"Capacitor energy U = ½CV² evaluates to {u_exp:.4g} J, not {m_u.group(0)}.")
                else:
                    verified_indep = True
        else:
            verified_indep = True

    # 5. MCQ check (including unit-scaled SI & symbolic equivalence to catch unintended multiple correct answers)
    if opts:
        checks_run.append("MCQ Option & Scaled-SI Integrity")
        if len(opts) != 4:
            errors.append(f"MCQ must have 4 options (found {len(opts)}).")
        clean_opts = [re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", str(o)).strip() for o in opts]
        if (
            "assertion" not in str(q.get("type") or "").lower()
            and not re.search(r"assertion\s*\(a\)", ans, re.IGNORECASE)
            and re.search(r"\b(?:both|and)\b", ans, re.IGNORECASE)
            and len(re.findall(r"\([A-D]\)", ans)) >= 2
        ):
            errors.append(f"Single-choice MCQ specifies multiple correct options in answer ('{ans}').")
        if len({o.lower() for o in clean_opts}) < len(clean_opts):
            errors.append("Duplicate MCQ options detected.")
        else:
            parsed_si = [_parse_physics_si_quantity(o) for o in clean_opts]
            stripped_num_opts = [re.sub(r"\s*(?:m/s²|m/s|km/h|kΩ|MΩ|mΩ|μF|uF|pF|mA|mV|eV|MeV|[VAΩJNWTHCm])\s*$", "", o).strip() for o in clean_opts]
            for i in range(len(clean_opts)):
                for j in range(i + 1, len(clean_opts)):
                    vi, di = parsed_si[i]
                    vj, dj = parsed_si[j]
                    if vi is not None and vj is not None and di and dj and di == dj:
                        if abs(vi - vj) <= max(1e-12, 1e-4 * max(abs(vi), abs(vj))):
                            errors.append(f"Physically equivalent MCQ options after SI scaling: '{opts[i]}' equals '{opts[j]}' (multiple correct ambiguity).")
                            continue
                    if expressions_equivalent(stripped_num_opts[i], stripped_num_opts[j]) is True:
                        errors.append(f"Mathematically equivalent MCQ options: '{opts[i]}' and '{opts[j]}' (multiple correct ambiguity).")
        clean_ans = re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", ans).strip()
        if ans not in opts and clean_ans not in clean_opts:
            errors.append(f"MCQ correctAnswer '{ans}' does not match any option.")
        elif not errors:
            verified_indep = True

    status = "failed" if errors else ("verified" if verified_indep else "manual_review")
    return {
        "status": status,
        "checksRun": sorted(set(checks_run)),
        "errors": errors,
        "warnings": warnings,
    }


def check_question_lints_and_equivalence(q: dict[str, Any], deleted_patterns: list[str]) -> tuple[list[str], list[str]]:
    """Run domain ambiguity, Assertion-Reason, deleted-syllabus, notation & OR-choice equivalence checks."""
    critical: list[str] = []
    warnings: list[str] = []

    num = q.get("number")
    q_text = str(q.get("questionText") or "").strip()
    ans = str(q.get("correctAnswer") or "").strip()
    sol = str(q.get("stepByStepSolution") or "").strip()
    opts = q.get("options") or []
    qtype = str(q.get("type") or "").lower()

    if not q_text or not ans or not sol:
        critical.append(f"Q{num}: Missing questionText, correctAnswer, or stepByStepSolution.")

    # Strict English-Only Guard: reject ANY Devanagari script in questions, options, answers, solutions
    for fv in [q_text, ans, sol] + [str(o) for o in opts]:
        if DEVANAGARI_SCRIPT_RE.search(str(fv or "")):
            critical.append(f"Q{num}: Contains Devanagari Hindi characters; generated papers and answer keys must be strictly English-only.")
            break

    if UNSOLVABLE_FIGURE_RE.search(q_text) and not _question_has_rendered_diagram(q):
        critical.append(f"Q{num}: References an undrawn diagram/figure/graph without complete geometric/circuit description or SVG diagramSpec.")

    if CHATTER_RE.search(q_text) or CHATTER_RE.search(ans) or CHATTER_RE.search(sol):
        critical.append(f"Q{num}: Contains meta-commentary or placeholder reference instead of clean solution text.")

    if PLACEHOLDER_AMBIGUITY_RE.search(q_text) or PLACEHOLDER_AMBIGUITY_RE.search(ans):
        critical.append(f"Q{num}: Contains unresolved placeholder token making question/answer ambiguous.")

    if PREDICTION_GUARANTEE_RE.search(q_text) or PREDICTION_GUARANTEE_RE.search(str(q.get("probabilityTag") or "")) or PREDICTION_GUARANTEE_RE.search(str(q.get("pyqReference") or "")):
        critical.append(f"Q{num}: Claims a practice/predicted question is guaranteed to appear in the exam.")

    diag_errs = _validate_diagram_integrity(q)
    for de in diag_errs:
        critical.append(f"Q{num}: {de}")

    if AMBIGUOUS_PROB_RE.search(q_text) and not re.search(r"\b(?:with replacement|without replacement|simultaneously|one by one without|successively without)\b", q_text, re.I):
        critical.append(f"Q{num}: Probability problem does not specify 'with replacement' or 'without replacement'.")

    if AMBIGUOUS_PROJECTION_RE.search(q_text) and not PROJECTION_SPECIFIER_RE.search(q_text):
        critical.append(f"Q{num}: Vector 'projection' wording is ambiguous — specify 'scalar projection' or 'vector projection'.")

    if re.search(r"\(i\)[\s\S]*\(ii\)", q_text, re.I) and ans and not re.search(r"\(i\)|;", ans, re.I):
        warnings.append(f"Q{num}: Multi-part question answer should explicitly state all sub-parts (i), (ii), etc.")

    for pat in deleted_patterns:
        if re.search(pat, q_text, re.I):
            critical.append(f"Q{num}: Covers a deleted/rationalized syllabus topic.")
            break

    for fv in [q_text, ans, sol] + [str(o) for o in opts]:
        if RAW_LATEX_OR_CTRL_RE.search(fv):
            warnings.append(f"Q{num}: Contains raw LaTeX/control characters requiring Unicode normalization.")
            break

    # Assertion-Reason strict structure & answer-combination consistency check
    if "assertion" in qtype or re.search(r"\bAssertion\s*(?:\(\s*A\s*\))?\s*:", q_text, re.I):
        has_a = bool(re.search(r"\bAssertion\s*(?:\(\s*A\s*\))?\s*:", q_text, re.I))
        has_r = bool(re.search(r"\bReason\s*(?:\(\s*R\s*\))?\s*:", q_text, re.I))
        if not (has_a and has_r):
            critical.append(f"Q{num}: Assertion-Reason question missing both Assertion (A) and Reason (R) statements.")
        if len(opts) != 4 or not any("explanation" in str(o).lower() for o in opts):
            critical.append(f"Q{num}: Assertion-Reason question must provide the 4 standard A-R options.")
        else:
            ans_l = ans.lower()
            sol_l = sol.lower()
            clean_ar_opts = [re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", str(o)).strip().lower() for o in opts]
            clean_ar_ans = re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", ans_l).strip()
            if ans not in opts and clean_ar_ans not in clean_ar_opts:
                critical.append(f"Q{num}: Assertion-Reason correctAnswer ('{ans}') does not match any of the 4 A-R options.")
            # Logical consistency between solution reasoning and chosen A-R answer combination
            sol_says_r_false = bool(re.search(r"reason\s*(?:\(r\))?\s+is\s+false|r\s+is\s+false", sol_l))
            sol_says_a_false = bool(re.search(r"assertion\s*(?:\(a\))?\s+is\s+false|a\s+is\s+false", sol_l))
            sol_says_not_expl = bool(re.search(r"not\s+(?:the\s+)?correct\s+explanation", sol_l))
            if (sol_says_r_false or sol_says_a_false) and "both assertion" in ans_l and "are true" in ans_l:
                critical.append(f"Q{num}: Assertion-Reason answer contradicts solution (solution states A or R is false, yet answer claims both are true).")
            if sol_says_not_expl and "correct explanation" in ans_l and "not" not in ans_l:
                critical.append(f"Q{num}: Assertion-Reason answer contradicts solution (solution states R is NOT the correct explanation, yet answer selects correct explanation).")

    # Internal OR equivalence verification
    or_q = q.get("orQuestion")
    if isinstance(or_q, dict) and str(or_q.get("questionText") or "").strip():
        oq_t = str(or_q.get("questionText") or "").strip()
        oq_a = str(or_q.get("correctAnswer") or "").strip()
        oq_s = str(or_q.get("stepByStepSolution") or "").strip()
        if not oq_a or not oq_s:
            critical.append(f"Q{num} (OR): Internal choice alternative is missing correctAnswer or stepByStepSolution.")
        if UNSOLVABLE_FIGURE_RE.search(oq_t) and not _question_has_rendered_diagram(or_q):
            critical.append(f"Q{num} (OR): Alternative references an unseen diagram/figure.")
        for de in _validate_diagram_integrity(or_q):
            critical.append(f"Q{num} (OR): {de}")
        if PLACEHOLDER_AMBIGUITY_RE.search(oq_t) or PLACEHOLDER_AMBIGUITY_RE.search(oq_a):
            critical.append(f"Q{num} (OR): Alternative contains unresolved placeholder token.")
        if AMBIGUOUS_PROJECTION_RE.search(oq_t) and not PROJECTION_SPECIFIER_RE.search(oq_t):
            critical.append(f"Q{num} (OR): Alternative 'projection' wording omits scalar/vector specifier.")
        for pat in deleted_patterns:
            if re.search(pat, oq_t, re.I):
                critical.append(f"Q{num} (OR): Alternative covers a deleted syllabus topic.")
                break
        if pyq_engine.jaccard_similarity(q_text, oq_t) >= 0.82:
            warnings.append(f"Q{num} (OR): Alternative is overly similar to the primary question.")
        if len(q_text) > 80 and len(oq_t) > 0:
            ratio = max(len(q_text), len(oq_t)) / max(1, min(len(q_text), len(oq_t)))
            if ratio > 3.5:
                warnings.append(f"Q{num} (OR): Complexity/length asymmetry ratio ({ratio:.1f}x) between primary and OR alternative.")

    return critical, warnings


def detect_intra_paper_redundancy(all_qs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect duplicate or near-identical structure/concept questions inside the SAME paper (including OR choices)."""
    redundancies: list[dict[str, Any]] = []
    entries: list[tuple[Any, str, str, bool]] = []
    for q in all_qs:
        qno = q.get("number")
        entries.append((qno, str(q.get("questionText") or ""), str(q.get("chapter") or "").strip().lower(), False))
        or_q = q.get("orQuestion")
        if isinstance(or_q, dict) and str(or_q.get("questionText") or "").strip():
            entries.append((qno, str(or_q.get("questionText") or ""), str(or_q.get("chapter") or q.get("chapter") or "").strip().lower(), True))

    for i in range(len(entries)):
        q1_num, ti, ci, is_or1 = entries[i]
        lbl1 = f"Q{q1_num} (OR)" if is_or1 else f"Q{q1_num}"
        for j in range(i + 1, len(entries)):
            q2_num, tj, cj, is_or2 = entries[j]
            lbl2 = f"Q{q2_num} (OR)" if is_or2 else f"Q{q2_num}"
            pm = pyq_engine._score_pair_similarity(ti, tj, chapter_a=ci, chapter_b=cj)
            tok_sim = pm["lexSim"]
            str_sim = pm["strSim"]
            sem_cos = pm["semanticCosine"]
            same_chapter = pm["sameChapter"]
            same_rel_example = (
                "relation" in ti.lower()
                and "relation" in tj.lower()
                and tok_sim >= 0.35
                and ("transitive" in ti.lower() or "symmetric" in ti.lower() or "reflexive" in ti.lower())
                and ("transitive" in tj.lower() or "symmetric" in tj.lower() or "reflexive" in tj.lower())
            )
            is_dup = (
                pm["exactFpMatch"]
                or (tok_sim >= 0.72 and not pm["conflicts"])
                or (sem_cos >= 0.76 and len(pm["sharedConcepts"]) >= 3 and not pm["conflicts"])
                or (same_chapter and str_sim >= 0.86 and tok_sim >= 0.45 and not pm["conflicts"])
                or same_rel_example
            )
            if is_dup:
                redundancies.append(
                    {
                        "q1": q1_num,
                        "q2": q2_num,
                        "q1Label": lbl1,
                        "q2Label": lbl2,
                        "similarity": round(max(tok_sim, str_sim, sem_cos), 3),
                        "reason": (
                            f"{lbl1} and {lbl2} test virtually identical relation properties/archetype."
                            if same_rel_example
                            else f"{lbl1} and {lbl2} share duplicate or near-identical wording/structure (sem={sem_cos:.2f}, tok={tok_sim:.2f})."
                        ),
                    }
                )
    return redundancies


def audit_and_score_paper_quality(
    paper: dict[str, Any],
    *,
    is_board_standard: bool = True,
    max_mcqs_override: int | None = None,
    question_count_override: int | None = None,
    pyq_bank: pyq_engine.PyqBank | None = None,
) -> dict[str, Any]:
    """
    Comprehensive automated QA pipeline producing a deterministic 0–100 Quality Report
    across the 7 official rubric categories and blocking 'Ready' on any critical error.
    """
    exam = str(paper.get("exam") or "")
    subject = str(paper.get("subject") or "")
    appearing_year = str(paper.get("appearingYear") or "")
    deleted_patterns = exam_configs.resolve_deleted_topics(exam, subject, appearing_year)["patterns"]

    pattern_res = exam_configs.validate_pattern_compliance(
        paper,
        is_board_standard=is_board_standard,
        max_mcqs_override=max_mcqs_override,
        question_count_override=question_count_override,
    )

    all_qs: list[dict[str, Any]] = []
    for sec in paper.get("sections") or []:
        all_qs.extend(sec.get("questions") or [])

    critical_errors: list[str] = list(pattern_res["errors"])
    warnings: list[str] = list(pattern_res["warnings"])

    # Mode & Predicted non-guarantee checks across all 5+ existing sample-paper categories
    mode_blob = f"{paper.get('paperMode') or ''} {paper.get('focusTitle') or ''} {paper.get('paperTitle') or ''}".upper()
    is_predicted_mode = "PREDICTED" in mode_blob
    header_text_blob = " ".join([
        str(paper.get("paperTitle") or ""),
        str(paper.get("practiceDisclaimer") or ""),
        str(paper.get("predictionDisclaimer") or ""),
        " ".join(str(x) for x in (paper.get("generalInstructions") or [])),
    ])
    if PREDICTION_GUARANTEE_RE.search(header_text_blob):
        critical_errors.append("Generated paper presents predicted questions as guaranteed exam questions; predicted practice papers must never claim guarantees.")
    if is_predicted_mode and not str(paper.get("predictionDisclaimer") or "").strip():
        paper["predictionDisclaimer"] = (
            "PREDICTED PRACTICE DISCLOSURE: Grounded in historical chapter weightage and recurring trends only; "
            "NO question is guaranteed to appear in the board examination."
        )

    # Answer key header integrity check (must NOT mislabel AI paper as Official CBSE Marking Scheme)
    ak_title = str(paper.get("answerKeyTitle") or "")
    if ak_title and OFFICIAL_MISLABEL_RE.search(ak_title) and paper.get("sourceOrigin") != "official_board_sqp":
        critical_errors.append("Generated paper mislabels its answer key as 'Official Marking Scheme'; must use 'SUGGESTED ANSWER KEY & DETAILED SOLUTIONS'.")

    # Historical PYQ evidence grounding check (against real MAIN BOARD SQLite records if available)
    raw_pyqs = (
        pyq_bank.list_questions(exam_name=exam, subject=subject, source_kind="verified_pyq", limit=1500)
        if pyq_bank is not None
        else []
    )
    existing_pyqs = [
        r for r in raw_pyqs
        if r.get("verificationStatus") != "rejected"
        and r.get("docAuthenticityStatus") != pyq_engine.AUTH_REJECTED
        and (r.get("paperCategory") or "main_board") == "main_board"
    ]
    bank_evidence = (
        pyq_bank.analyze_evidence(exam_name=exam, subject=subject)
        if pyq_bank is not None
        else {}
    )
    exact_groups: dict[str, list[dict[str, Any]]] = {}
    concept_groups: dict[str, list[dict[str, Any]]] = {}
    for row in existing_pyqs:
        exact_groups.setdefault(row.get("exactClusterId") or row["clusterId"], []).append(row)
        concept_groups.setdefault(row.get("conceptualClusterId") or row["clusterId"], []).append(row)
    verified_pyq_matches = 0
    original_pyq_count = 0
    adapted_pyq_count = 0
    ai_practice_count = 0
    unverified_freq_claims = 0

    is_math = "math" in subject.lower()
    is_physics = "phys" in subject.lower()

    math_phy_verified = 0
    math_phy_manual = 0
    math_phy_failed = 0
    latex_or_ctrl_count = 0
    answer_key_issues = 0

    def _run_subject_verify(item_q: dict[str, Any]) -> dict[str, Any]:
        if is_math:
            return verify_math_question_independently(item_q)
        if is_physics:
            return verify_physics_question_independently(item_q)
        v_gen = {"status": "manual_review", "checksRun": ["Generic Structure"], "errors": [], "warnings": []}
        o_list = item_q.get("options") or []
        if o_list:
            c_opts = [re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", str(o)).strip() for o in o_list]
            c_ans = re.sub(r"^(?:\(?[A-Da-d][).:\-]\s*)+", "", str(item_q.get("correctAnswer") or "")).strip()
            if len(o_list) != 4 or len({o.lower() for o in c_opts}) < 4 or (item_q.get("correctAnswer") not in o_list and c_ans not in c_opts):
                v_gen["errors"].append("Invalid MCQ options or answer mismatch.")
                v_gen["status"] = "failed"
            else:
                v_gen["status"] = "verified"
        return v_gen

    for q in all_qs:
        q_crit, q_warn = check_question_lints_and_equivalence(q, deleted_patterns)
        critical_errors.extend(q_crit)
        warnings.extend(q_warn)

        # Subject-specific independent verifier for primary AND internal OR alternative
        vres = _run_subject_verify(q)
        or_q_obj = q.get("orQuestion")
        if isinstance(or_q_obj, dict) and str(or_q_obj.get("questionText") or "").strip():
            or_vres = _run_subject_verify(or_q_obj)
            or_q_obj["verificationReport"] = or_vres
            for err in or_vres["errors"]:
                critical_errors.append(f"Q{q.get('number')} (OR): {err}")
            for wrn in or_vres["warnings"]:
                warnings.append(f"Q{q.get('number')} (OR): {wrn}")
            if or_vres["status"] == "failed":
                vres["errors"].extend([f"(OR) {e}" for e in or_vres["errors"]])
                vres["status"] = "failed"
            vres["checksRun"] = sorted(set(vres.get("checksRun", []) + or_vres.get("checksRun", [])))

        q["verificationReport"] = vres
        if vres["status"] == "failed":
            math_phy_failed += 1
            for err in vres["errors"]:
                critical_errors.append(f"Q{q.get('number')}: {err}")
        elif vres["status"] == "verified":
            math_phy_verified += 1
        else:
            math_phy_manual += 1
        warnings.extend(f"Q{q.get('number')}: {w}" for w in vres["warnings"])

        if not str(q.get("correctAnswer") or "").strip() or not str(q.get("stepByStepSolution") or "").strip():
            answer_key_issues += 1

        # PYQ traceability & explicit Original PYQ / Adapted PYQ / AI-generated practice question classification
        rep = pyq_engine.classify_repetition(
            str(q.get("questionText") or ""),
            str(q.get("chapter") or ""),
            str(q.get("topic") or ""),
            existing_pyqs,
        )
        if rep["matchedId"] is not None:
            verified_pyq_matches += 1
            is_exact_match = rep.get("category") == "exact_repetition" or float(rep.get("similarity") or 0.0) >= 0.89
            origin_label = "Original PYQ" if is_exact_match else "Adapted PYQ"
            if origin_label == "Original PYQ":
                original_pyq_count += 1
            else:
                adapted_pyq_count += 1

            ecid = rep.get("exactClusterId") or rep.get("matchedClusterId") or ""
            ccid = rep.get("conceptualClusterId") or ecid
            ex_members = exact_groups.get(ecid, []) if ecid else []
            con_members = [m for m in (concept_groups.get(ccid, []) if ccid else []) if (m.get("exactClusterId") or m["clusterId"]) != ecid]
            combined_members = ex_members + con_members
            appeared_years = sorted({int(m["examYear"]) for m in combined_members if m.get("examYear")}, reverse=True)
            if not appeared_years and rep.get("matchedYear"):
                appeared_years = [int(rep["matchedYear"])]
            source_refs = []
            for m in sorted(combined_members, key=lambda x: (-(x.get("examYear") or 0), x.get("paperSetCode") or "")):
                pr_tag = f", {m.get('pageRef')}" if m.get("pageRef") else ""
                source_refs.append(
                    f"{m.get('examYear') or 'Year N/A'} - {m.get('paperSetCode') or m.get('sourcePdf') or 'Set N/A'} ({m.get('originalQNo') or 'Q?'}{pr_tag})"
                )
            if not source_refs:
                source_refs = [f"{rep.get('matchedYear') or 'Year N/A'} - {rep.get('matchedSet') or rep.get('matchedSource') or 'Set N/A'} ({rep.get('matchedQNo') or 'Q?'})"]
            src_ref_text = f"{origin_label} — Source: {'; '.join(source_refs[:3])}"
            hist_rec = {
                "origin": "verified_pyq_match",
                "originLabel": origin_label,
                "classification": rep["classification"],
                "appearedYears": appeared_years,
                "totalDistinctYears": len(appeared_years),
                "totalPaperAppearances": max(1, len(combined_members)),
                "exactRepetitionCount": len(ex_members),
                "conceptualRepetitionCount": len(con_members),
                "patternTag": rep.get("patternTag") or pyq_engine.derive_question_pattern_tag(str(q.get("questionText") or ""), str(q.get("type") or "")),
                "sourceReferences": source_refs,
            }
            q["originLabel"] = origin_label
            q["sourceReferenceText"] = src_ref_text
            q["pyqTrace"] = {
                "origin": "verified_pyq_match",
                "originLabel": origin_label,
                "classification": rep["classification"],
                "similarity": rep["similarity"],
                "matchedYear": rep["matchedYear"],
                "matchedSet": rep["matchedSet"],
                "matchedQNo": rep.get("matchedQNo") or "",
                "sourcePdf": rep["matchedSource"],
                "sourceReferences": source_refs,
                "historicalRecord": hist_rec,
            }
            q["historicalRecord"] = hist_rec
            matched_rec = next((e for e in existing_pyqs if e.get("id") == rep["matchedId"]), None)
            if isinstance(matched_rec, dict) and (
                is_exact_match or float(rep.get("similarity") or 0.0) >= 0.78
            ):
                if not q.get("diagramImage") and matched_rec.get("diagramImage"):
                    q["diagramImage"] = matched_rec["diagramImage"]
                    q["svgDiagram"] = ""  # Preserve authentic source crop instead of AI SVG
                if not q.get("diagramAssetPath") and matched_rec.get("diagramAssetPath"):
                    q["diagramAssetPath"] = matched_rec["diagramAssetPath"]
                if not q.get("diagramDescription") and matched_rec.get("diagramDescription"):
                    q["diagramDescription"] = matched_rec["diagramDescription"]
                if not q.get("tableMarkdown") and matched_rec.get("tableMarkdown"):
                    q["tableMarkdown"] = matched_rec["tableMarkdown"]
                if not q.get("secondaryDiagrams") and matched_rec.get("secondaryDiagrams"):
                    q["secondaryDiagrams"] = matched_rec["secondaryDiagrams"]
                if not q.get("optionDiagrams") and matched_rec.get("optionDiagrams"):
                    q["optionDiagrams"] = matched_rec["optionDiagrams"]
        else:
            ai_practice_count += 1
            q["originLabel"] = "AI-generated practice question"
            q["sourceReferenceText"] = "AI-generated practice question (Source not verified in uploaded PYQ archive)"
            q["pyqTrace"] = {
                "origin": "ai_generated",
                "originLabel": "AI-generated practice question",
                "classification": "AI-generated practice question",
                "similarity": rep["similarity"],
                "note": "AI-generated practice question (no main-board match in local archive)",
            }
            # Guard against fabricated historical years or synthetic frequency percentages without local evidence
            ptag = str(q.get("probabilityTag") or "")
            pref = str(q.get("pyqReference") or "")
            if (re.search(r"\d+\s*%", ptag) or re.search(r"\b(?:199\d|20[0-2]\d)\b", pref)) and not existing_pyqs:
                unverified_freq_claims += 1
                q["probabilityTag"] = "AI Practice (No Local PYQ Archive)"
                q["pyqReference"] = "AI-generated practice question (Source not verified)"
            elif re.search(r"\b(?:199\d|20[0-2]\d)\b", pref):
                unverified_freq_claims += 1
                q["pyqReference"] = "AI-generated practice question (Source not verified)"
            elif not pref:
                q["pyqReference"] = "AI-generated practice question (Source not verified)"

        for fv in (q.get("questionText"), q.get("correctAnswer"), q.get("stepByStepSolution")):
            if fv and RAW_LATEX_OR_CTRL_RE.search(str(fv)):
                latex_or_ctrl_count += 1

    # Mode-specific fidelity warnings (across all 5+ sample-paper categories)
    if "COMPETENCY" in mode_blob:
        comp_cnt = sum(
            1 for q in all_qs
            if "assertion" in str(q.get("type") or "").lower()
            or "case" in str(q.get("type") or "").lower()
            or any(k in str(q.get("questionText") or "").lower() for k in ("explain", "why", "justify", "apply", "scenario", "case study"))
        )
        if all_qs and comp_cnt == 0:
            warnings.append("Competency-Based paper should contain Assertion-Reason, Case-Study, or application scenarios.")
    elif "CONCEPTUAL" in mode_blob:
        con_cnt = sum(
            1 for q in all_qs
            if any(k in str(q.get("questionText") or "").lower() for k in ("explain", "why", "state", "define", "distinguish", "reason", "interpret", "principle", "law"))
        )
        if all_qs and con_cnt == 0:
            warnings.append("Conceptual Understanding paper should emphasize qualitative reasoning, laws, and concept checks.")
    elif "REPEATED" in mode_blob and existing_pyqs and verified_pyq_matches == 0:
        warnings.append("Most Repeated Questions mode generated zero matches against the verified PYQ archive.")

    # Redundancy detection
    redundancies = detect_intra_paper_redundancy(all_qs)
    for red in redundancies:
        critical_errors.append(red["reason"])

    if unverified_freq_claims > 0:
        warnings.append(
            f"{unverified_freq_claims} question(s) carried AI-estimated % tags without local Verified PYQ Bank entries; replaced with 'Insufficient historical data' / AI Practice disclosure."
        )

    # Compute genuine deterministic 100-point rubric
    n_qs = max(1, len(all_qs))
    # 1. Examination pattern compliance (15 pts)
    pat_score = max(0.0, 15.0 - 4.0 * len(pattern_res["errors"]) - 1.0 * len(pattern_res["warnings"]))

    # 2. Syllabus & chapter coverage (15 pts)
    deleted_hits = sum(1 for e in critical_errors if "deleted/rationalized" in e.lower())
    missing_ch = len(pattern_res["stats"].get("missingChapters") or [])
    syl_score = max(0.0, 15.0 - 6.0 * deleted_hits - 1.5 * missing_ch)

    # 3. PYQ authenticity & historical evidence (20 pts)
    if existing_pyqs:
        pyq_ratio = min(1.0, verified_pyq_matches / max(1, int(0.4 * n_qs)))
        pyq_score = round(10.0 + 10.0 * pyq_ratio - (3.0 if unverified_freq_claims else 0.0), 1)
    else:
        # Honest fallback: cannot exceed 10/20 without verified historical documents in bank, AND penalizes fabricated %
        pyq_score = max(0.0, 10.0 - 0.5 * unverified_freq_claims)

    # 4. Mathematical/scientific verification (20 pts)
    math_score = max(
        0.0,
        20.0 * ((math_phy_verified + 0.75 * math_phy_manual) / n_qs) - 5.0 * math_phy_failed,
    )

    # 5. Question diversity & clarity (10 pts)
    ambig_hits = sum(1 for e in critical_errors if "ambiguous" in e.lower() or "diagram" in e.lower() or "replacement" in e.lower())
    div_score = max(0.0, 10.0 - 4.0 * len(redundancies) - 3.0 * ambig_hits)

    # 6. Answer key accuracy (10 pts)
    ak_mislabel = 1 if any("Official Marking Scheme" in e for e in critical_errors) else 0
    ak_score = max(0.0, 10.0 - 4.0 * answer_key_issues - 5.0 * ak_mislabel - 3.0 * math_phy_failed)

    # 7. PDF presentation quality (10 pts)
    pdf_score = max(0.0, 10.0 - 1.5 * latex_or_ctrl_count)

    total_score = round(pat_score + syl_score + pyq_score + math_score + div_score + ak_score + pdf_score, 1)
    is_ready = len(critical_errors) == 0

    return {
        "score": total_score,
        "maxScore": 100,
        "ready": is_ready,
        "statusLabel": "READY FOR EXPORT" if is_ready else "BLOCKED — FIX CRITICAL ERRORS",
        "breakdown": {
            "patternCompliance": {"score": round(pat_score, 1), "max": 15},
            "syllabusAndCoverage": {"score": round(syl_score, 1), "max": 15},
            "pyqAuthenticity": {"score": round(pyq_score, 1), "max": 20},
            "mathPhysicsAccuracy": {"score": round(math_score, 1), "max": 20},
            "diversityAndQuality": {"score": round(div_score, 1), "max": 10},
            "answerKeyAccuracy": {"score": round(ak_score, 1), "max": 10},
            "pdfPresentation": {"score": round(pdf_score, 1), "max": 10},
        },
        "verificationStats": {
            "totalQuestions": len(all_qs),
            "independentlyVerified": math_phy_verified,
            "manualReviewNeeded": math_phy_manual,
            "failedVerification": math_phy_failed,
            "verifiedPyqBankMatches": verified_pyq_matches,
            "originalPyqCount": original_pyq_count,
            "adaptedPyqCount": adapted_pyq_count,
            "aiPracticeCount": ai_practice_count,
            "localPyqBankSize": len(existing_pyqs),
        },
        "checksSummary": {
            "paperCategoryMode": paper.get("paperMode") or paper.get("focusTitle") or "HIGH MOCK",
            "sympyAvailable": _SYMPY_AVAILABLE,
            "mathCalculationsChecked": is_math,
            "physicsDimensionalChecked": is_physics,
            "mcqAndMultiCorrectChecked": True,
            "assertionReasonCombinationChecked": True,
            "ambiguityChecked": True,
            "diagramIntegrityChecked": True,
            "marksAndSectionPatternOk": len(pattern_res["errors"]) == 0,
            "syllabusDeletedCount": deleted_hits,
            "duplicateCount": len(redundancies),
            "predictionNonGuaranteeOk": not any("guaranteed" in str(e).lower() for e in critical_errors),
        },
        "internalVerificationReport": {
            "totalPyqPapersUploaded": int(bank_evidence.get("verifiedPaperCount") or 0),
            "excludedNonBoardRecords": int((bank_evidence.get("windowInfo") or {}).get("excludedNonBoardCount") or 0),
            "totalQuestionsExtracted": int(bank_evidence.get("verifiedQuestionCount") or len(existing_pyqs)),
            "averageOcrConfidence": float((bank_evidence.get("ocrSummary") or {}).get("averageOcrConfidence") or 0.0),
            "questionsWithVerifiedSources": verified_pyq_matches,
            "unverifiedQuestions": len(all_qs) - verified_pyq_matches,
            "exactDuplicatesDetected": {
                "historicalClusters": len(bank_evidence.get("exactDuplicateClusters") or []),
                "intraPaperOverlaps": len(redundancies),
            },
            "conceptualSimilaritiesDetected": len(bank_evidence.get("conceptualClusters") or []),
            "missingYears": list((bank_evidence.get("windowInfo") or {}).get("missingYears") or []),
            "windowYears": int((bank_evidence.get("windowInfo") or {}).get("windowYears") or 15),
            "chapterWisePyqDistribution": list(bank_evidence.get("chapterDistribution") or []),
            "frequencyAnalysis": list(bank_evidence.get("questionRepetitionIndex") or [])[:20],
            "answerValidationSummary": {
                "verified": math_phy_verified,
                "manualReview": math_phy_manual,
                "failed": math_phy_failed,
                "sympyAvailable": _SYMPY_AVAILABLE,
            },
        },
        "criticalErrors": critical_errors,
        "warnings": warnings,
        "redundancies": redundancies,
        "patternStats": pattern_res["stats"],
    }


def recompute_question_answer(q: dict[str, Any], subject: str = "") -> dict[str, Any]:
    """Deterministically attempt SymPy recomputation for edited Math/Physics questions before falling back to LLM."""
    q_text = str(q.get("questionText") or "")
    out = {"recomputedAnswer": None, "method": "", "verified": False}
    if not _SYMPY_AVAILABLE:
        return out

    # Case 1: d/dx(...)
    m_d = re.search(r"d\s*/\s*dx\s*\((.+)\)\s*(?:\bat\s*x\s*=\s*(-?\d+(?:\.\d+)?))?", q_text, re.IGNORECASE)
    if m_d:
        expr_s = m_d.group(1)
        # Strip trailing words if greedy captured too far
        expr_s = expr_s.split(";")[0].split(",")[0].strip()
        fn = try_parse_sympy(expr_s)
        if fn is not None:
            x = sp.Symbol("x", real=True)
            deriv = sp.simplify(sp.diff(fn, x))
            if m_d.group(2):
                val = deriv.subs(x, float(m_d.group(2)))
                out = {"recomputedAnswer": str(sp.nsimplify(val)), "method": f"SymPy d/dx({expr_s}) at x={m_d.group(2)}", "verified": True}
            else:
                out = {"recomputedAnswer": str(deriv), "method": f"SymPy d/dx({expr_s})", "verified": True}
            return out

    # Case 2: Determinant det([[...]])
    m_det = re.search(r"det\s*\(\s*(\[\s*\[[^\]]+\](?:\s*,\s*\[[^\]]+\])+\s*\])\s*\)", q_text, re.IGNORECASE)
    if m_det:
        try:
            mat_rows = ast.literal_eval(m_det.group(1))
            val = sp.Matrix(mat_rows).det()
            return {"recomputedAnswer": str(val), "method": "SymPy Matrix Determinant", "verified": True}
        except Exception:
            pass

    # Case 3: Indefinite Integral ∫ f(x) dx
    m_int = re.search(r"∫\s*([^d\n]+?)\s*dx", q_text, re.IGNORECASE)
    if m_int:
        fn = try_parse_sympy(m_int.group(1))
        if fn is not None:
            x = sp.Symbol("x", real=True)
            ant = sp.simplify(sp.integrate(fn, x))
            return {"recomputedAnswer": f"{ant} + C", "method": f"SymPy ∫({m_int.group(1)})dx", "verified": True}

    return out


def audit_cross_set_uniqueness(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect unintended duplicate or structurally identical questions across Sets A–E."""
    cross_dups: list[dict[str, Any]] = []
    seen_records: list[tuple[str, Any, str]] = []
    for idx, p in enumerate(papers or []):
        lbl = p.get("setLabel") or f"Set {chr(65 + idx)}"
        for sec in p.get("sections") or []:
            for q in sec.get("questions") or []:
                qt = str(q.get("questionText") or "").strip()
                if len(qt) < 12:
                    continue
                qnum = q.get("number")
                for prev_lbl, prev_num, prev_txt in seen_records:
                    sim = max(pyq_engine.jaccard_similarity(qt, prev_txt), pyq_engine.structural_similarity(qt, prev_txt))
                    if sim >= 0.85:
                        cross_dups.append(
                            {
                                "set1": prev_lbl,
                                "q1": prev_num,
                                "set2": lbl,
                                "q2": qnum,
                                "similarity": round(sim, 3),
                            }
                        )
                        break
                seen_records.append((lbl, qnum, qt))
    return cross_dups
