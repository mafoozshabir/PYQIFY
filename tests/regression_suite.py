#!/usr/bin/env python3
"""
Permanent Automated Regression Testing Suite for PYQIFY.

Covers:
1. Initial CBSE Class 12 Mathematics Regression Paper (all 8 documented defects).
2. Clean compliant CBSE Class 12 Mathematics (38Q/80M) & Physics (33Q/70M) scoring & validation.
3. Independent SymPy Mathematical & Physics Scientific Verification checks.
4. Cross-Exam Blueprint Isolation (10th CBSE, 11th/12th JKBOSE, NCERT 6-12, JEE Main, JEE Adv, NEET).
5. SQLite Verified PYQ Bank ingestion, deduplication, and non-fabrication guards.
6. DOCX answer-key labeling & PDF/print pagination CSS guarantees.
"""

from __future__ import annotations

import io
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import docx_exporter
import exam_configs
import pyq_engine
import research_report
import verifiers


def _make_clean_cbse_12_math_paper() -> dict:
    """Construct a compliant 38Q / 80M CBSE Class 12 Mathematics paper covering all 13 chapters."""
    unit_targets = [
        ("Unit I: Relations and Functions", "Relations and Functions", 1),
        ("Unit I: Relations and Functions", "Inverse Trigonometric Functions", 1),
        ("Unit II: Algebra", "Matrices", 1),
        ("Unit II: Algebra", "Determinants", 1),
        ("Unit III: Calculus", "Continuity and Differentiability", 1),
        ("Unit III: Calculus", "Continuity and Differentiability", 1),
        ("Unit III: Calculus", "Applications of Derivatives", 1),
        ("Unit III: Calculus", "Applications of Derivatives", 1),
        ("Unit III: Calculus", "Integrals", 1),
        ("Unit III: Calculus", "Integrals", 1),
        ("Unit III: Calculus", "Applications of Integrals", 1),
        ("Unit III: Calculus", "Differential Equations", 1),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 1),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Three-Dimensional Geometry", 1),
        ("Unit V: Linear Programming", "Linear Programming", 1),
        ("Unit V: Linear Programming", "Linear Programming", 1),
        ("Unit VI: Probability", "Probability", 1),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 1),
    ]
    # Note: Let's allocate exact CBSE Math unit marks summing cleanly to:
    # Unit I = 8, Unit II = 10, Unit III = 35, Unit IV = 14, Unit V = 5, Unit VI = 8 (Total = 80)
    schedule = [
        # Sec A (Q1..Q20, 1M each): I:3, II:3, III:8, IV:3, V:2, VI:1
        ("Unit I: Relations and Functions", "Relations and Functions", 1, "MCQ"),
        ("Unit I: Relations and Functions", "Inverse Trigonometric Functions", 1, "MCQ"),
        ("Unit I: Relations and Functions", "Inverse Trigonometric Functions", 1, "MCQ"),
        ("Unit II: Algebra", "Matrices", 1, "MCQ"),
        ("Unit II: Algebra", "Matrices", 1, "MCQ"),
        ("Unit II: Algebra", "Determinants", 1, "MCQ"),
        ("Unit III: Calculus", "Continuity and Differentiability", 1, "MCQ"),
        ("Unit III: Calculus", "Continuity and Differentiability", 1, "MCQ"),
        ("Unit III: Calculus", "Applications of Derivatives", 1, "MCQ"),
        ("Unit III: Calculus", "Integrals", 1, "MCQ"),
        ("Unit III: Calculus", "Integrals", 1, "MCQ"),
        ("Unit III: Calculus", "Applications of Integrals", 1, "MCQ"),
        ("Unit III: Calculus", "Differential Equations", 1, "MCQ"),
        ("Unit III: Calculus", "Differential Equations", 1, "MCQ"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 1, "MCQ"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 1, "MCQ"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Three-Dimensional Geometry", 1, "MCQ"),
        ("Unit V: Linear Programming", "Linear Programming", 1, "MCQ"),
        ("Unit V: Linear Programming", "Linear Programming", 1, "Assertion-Reason"),
        ("Unit VI: Probability", "Probability", 1, "Assertion-Reason"),
        # Sec B (Q21..Q25, 2M each, min 2 OR): I:1(2M), II:1(2M), III:2(4M), IV:1(2M)
        ("Unit I: Relations and Functions", "Inverse Trigonometric Functions", 2, "Very Short Answer"),
        ("Unit II: Algebra", "Determinants", 2, "Very Short Answer"),
        ("Unit III: Calculus", "Continuity and Differentiability", 2, "Very Short Answer"),
        ("Unit III: Calculus", "Applications of Derivatives", 2, "Very Short Answer"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Vector Algebra", 2, "Very Short Answer"),
        # Sec C (Q26..Q31, 3M each, min 3 OR): I:1(3M), III:3(9M), V:1(3M), VI:1(3M)
        ("Unit I: Relations and Functions", "Relations and Functions", 3, "Short Answer"),
        ("Unit III: Calculus", "Integrals", 3, "Short Answer"),
        ("Unit III: Calculus", "Applications of Integrals", 3, "Short Answer"),
        ("Unit III: Calculus", "Differential Equations", 3, "Short Answer"),
        ("Unit V: Linear Programming", "Linear Programming", 3, "Short Answer"),
        ("Unit VI: Probability", "Probability", 3, "Short Answer"),
        # Sec D (Q32..Q35, 5M each, min 2 OR): II:1(5M), III:2(10M), IV:1(5M)
        ("Unit II: Algebra", "Determinants", 5, "Long Answer"),
        ("Unit III: Calculus", "Integrals", 5, "Long Answer"),
        ("Unit III: Calculus", "Differential Equations", 5, "Long Answer"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Three-Dimensional Geometry", 5, "Long Answer"),
        # Sec E (Q36..Q38, 4M each, min 2 OR): III:1(4M), IV:1(4M), VI:1(4M)
        ("Unit III: Calculus", "Applications of Derivatives", 4, "Case Study"),
        ("Unit IV: Vectors and Three-Dimensional Geometry", "Three-Dimensional Geometry", 4, "Case Study"),
        ("Unit VI: Probability", "Probability", 4, "Case Study"),
    ]
    assert len(schedule) == 38

    or_slots = {21, 23, 26, 28, 30, 32, 34, 36, 37}
    sec_buckets = {
        "Section A": [],
        "Section B": [],
        "Section C": [],
        "Section D": [],
        "Section E": [],
    }

    for idx, (unit, ch, marks, qtype) in enumerate(schedule, 1):
        sec_name = (
            "Section A" if idx <= 20 else
            "Section B" if idx <= 25 else
            "Section C" if idx <= 31 else
            "Section D" if idx <= 35 else
            "Section E"
        )
        if qtype == "Assertion-Reason":
            q_text = f"Question {idx} ({ch}): Assertion (A): For two independent events E and F with nonzero probability, P(E|F) = P(E). Reason (R): Conditional probability formula is P(E ∩ F)/P(F) and independence implies P(E ∩ F) = P(E)·P(F)." if idx == 20 else f"Question {idx} ({ch}): Assertion (A): In Linear Programming, the optimal value of Z = ax + by occurs at a corner point of a bounded feasible region. Reason (R): The feasible region of a system of linear inequalities is a convex polygon."
            opts = list(exam_configs.STANDARD_AR_OPTIONS)
            ans = opts[0]
            sol = f"Assertion (A) is true and Reason (R) correctly explains Assertion (A) by theorem in {ch}."
        elif marks == 1:
            coeff = idx + 1
            topics_vocab = ["reflexive closure", "cotangent branch", "symmetric matrix", "cofactor trace", "tangent slope", "critical interval", "antiderivative shift", "parabolic bound", "linear integrating factor", "parallelogram area", "skew distance", "feasible corner", "conditional ratio", "skew transpose", "direction cosine", "scalar projection", "corner maxima", "simplex intercept"]
            kw = topics_vocab[(idx - 1) % len(topics_vocab)]
            q_text = f"Question {idx} ({ch} — {kw}): Evaluate d/dx(x² + {coeff}x + {idx}) = 2x + {coeff}; state value at x = 1." if idx % 2 == 0 else f"Question {idx} ({ch} — {kw}): Compute parameter {kw} value k = {coeff} + {idx}."
            ans_val = str(2 + coeff if idx % 2 == 0 else coeff + idx)
            opts = [ans_val, str(int(ans_val) + 1), str(int(ans_val) + 2), str(int(ans_val) - 3)]
            ans = ans_val
            sol = f"Step 1: Apply rule from {ch} ({kw}).\nResult = {ans_val}"
        elif marks == 4:
            cs_scenarios = {
                36: "Case Study Calculus Applications: An open rectangular tank with square base x and height h holds volume 32 cubic units. (i) Express surface area S(x) cleanly; (ii) Minimize metal sheet area using second derivative test.",
                37: "Case Study Three-Dimensional Rockets: Two drone flight trajectories follow lines r₁ = (î + 2ĵ + 3k̂) + λ(2î - ĵ + k̂) and r₂ = (3î - ĵ + k̂) + μ(î + ĵ - 2k̂). (i) Find direction ratios; (ii) Compute shortest skew clearance.",
                38: "Case Study Medical Diagnostics Probability: A screening assay tests samples drawn sequentially without replacement from a batch where 4% carry marker M, with sensitivity 0.95 and false positive 0.02. (i) Formulate prior likelihood; (ii) Apply Bayes theorem for posterior P(M|Positive).",
            }
            q_text = cs_scenarios.get(idx, f"Case Study {idx - 35} ({ch}).")
            opts = []
            ans = f"(i) Expression formulated for Q{idx}; (ii) Verified numeric result {idx * 2}"
            sol = f"(i) Formulate Q{idx} relation [2]\n(ii) Compute verified numerical solution => {idx * 2} [2]"
        else:
            distinct_verbs = {
                21: "inverse trigonometric principal branch tan⁻¹(√3) - sec⁻¹(-2)",
                22: "adjoint and inverse existence determinant condition",
                23: "piecewise continuity jump parameter λ",
                24: "strictly increasing cubic interval",
                25: "scalar projection along vector direction",
                26: "equivalence class partition of integers modulo 3",
                27: "definite integral property ∫₀^π x sin x / (1 + cos²x) dx",
                28: "area bounded between parabola y² = 4x and line y = x",
                29: "homogeneous differential equation dy/dx = (x+y)/x",
                30: "graphical corner-point maximization Z = 5x + 3y",
                31: "Bayes theorem medical diagnostic test conditional likelihood without replacement",
                32: "3×3 linear system matrix inversion AX = B",
                33: "partial fraction decomposition integral ∫ dx / ((x+1)(x²+4))",
                34: "linear differential equation integrating factor dy/dx + y tan x = sec x",
                35: "shortest distance between two skew lines in Cartesian form",
            }
            tag_desc = distinct_verbs.get(idx, f"topic {idx} in {ch}")
            is_prob = "probability" in ch.lower()
            ans_s = "3/8" if is_prob else f"{idx * 3}"
            q_text = (
                "Verify homogeneous differential equation dy/dx = (x² + y²)/(xy) passes through point (1, 1) and obtain particular family curve."
                if idx == 29
                else f"Problem {idx} ({ch}): Analyze {tag_desc} with constants α = {idx} and β = {idx + 5}."
            )
            opts = []
            ans = ans_s
            sol = f"Step 1: Formulate {tag_desc} [{marks - 1}]\nFinal Value = {ans_s} [1]"

        or_q = None
        if idx in or_slots:
            or_q = {
                "questionText": f"Alternative problem ({ch}) for Q{idx}: Compute the distinct complementary quantity γ = {idx + 11} under {ch}.",
                "stepByStepSolution": f"Apply alternate theorem in {ch} [{marks - 1}]\nResult = {idx + 11} [1]",
                "correctAnswer": f"{idx + 11}",
            }

        sec_buckets[sec_name].append(
            {
                "number": idx,
                "type": qtype,
                "marks": marks,
                "chapter": ch,
                "unit": unit,
                "difficulty": "Medium",
                "probabilityTag": "AI Practice",
                "pyqReference": "Synthesized Blueprint Pattern",
                "questionText": q_text,
                "options": opts,
                "correctAnswer": ans,
                "stepByStepSolution": sol,
                "orQuestion": or_q,
            }
        )

    return {
        "paperTitle": "Paper 1 (Set A): 12th CBSE Mathematics (2026-27)",
        "setLabel": "Paper 1 (Set A)",
        "qpCode": "65/1/A",
        "exam": "12th CBSE",
        "subject": "Mathematics",
        "appearingYear": "2026-27 (Appearing 2027)",
        "durationMinutes": 180,
        "maxMarks": 80,
        "answerKeyTitle": "SUGGESTED ANSWER KEY & DETAILED SOLUTIONS (65/1/A)",
        "sections": [{"sectionName": k, "questions": v} for k, v in sec_buckets.items()],
    }


def _make_clean_cbse_12_physics_paper() -> dict:
    """Construct a compliant 33Q / 70M CBSE Class 12 Physics paper."""
    # Exact unit marks: I&II=16, III&IV=17, V&VI=18, VII&VIII=12, IX=7 => Total = 70
    u12 = "Unit I & II: Electrostatics + Current Electricity"
    u34 = "Unit III & IV: Magnetic Effects of Current & Magnetism + EMI & AC"
    u56 = "Unit V & VI: Electromagnetic Waves + Optics"
    u78 = "Unit VII & VIII: Dual Nature of Radiation & Matter + Atoms & Nuclei"
    u9 = "Unit IX: Electronic Devices"

    schedule = [
        # Sec A: 16x1M (Q1..12 MCQ, Q13..16 A-R) -> 3 from I&II, 4 from III&IV, 4 from V&VI, 3 from VII&VIII, 2 from IX
        (u12, "Electric Charges and Fields", 1, "MCQ"),
        (u12, "Electrostatic Potential and Capacitance", 1, "MCQ"),
        (u12, "Current Electricity", 1, "MCQ"),
        (u34, "Moving Charges and Magnetism", 1, "MCQ"),
        (u34, "Magnetism and Matter", 1, "MCQ"),
        (u34, "Electromagnetic Induction", 1, "MCQ"),
        (u34, "Alternating Current", 1, "MCQ"),
        (u56, "Electromagnetic Waves", 1, "MCQ"),
        (u56, "Ray Optics and Optical Instruments", 1, "MCQ"),
        (u56, "Wave Optics", 1, "MCQ"),
        (u56, "Wave Optics", 1, "MCQ"),
        (u78, "Dual Nature of Radiation and Matter", 1, "MCQ"),
        (u78, "Atoms", 1, "Assertion-Reason"),
        (u78, "Nuclei", 1, "Assertion-Reason"),
        (u9, "Semiconductor Electronics: Materials, Devices and Simple Circuits", 1, "Assertion-Reason"),
        (u9, "Semiconductor Electronics: Materials, Devices and Simple Circuits", 1, "Assertion-Reason"),
        # Sec B: 5x2M (Q17..21, >=1 OR) -> 1 each unit
        (u12, "Current Electricity", 2, "Very Short Answer"),
        (u34, "Alternating Current", 2, "Very Short Answer"),
        (u56, "Ray Optics and Optical Instruments", 2, "Very Short Answer"),
        (u78, "Dual Nature of Radiation and Matter", 2, "Very Short Answer"),
        (u9, "Semiconductor Electronics: Materials, Devices and Simple Circuits", 2, "Very Short Answer"),
        # Sec C: 7x3M (Q22..28, >=1 OR) -> 2 I&II, 2 III&IV, 1 V&VI, 1 VII&VIII, 1 IX
        (u12, "Electric Charges and Fields", 3, "Short Answer"),
        (u12, "Electrostatic Potential and Capacitance", 3, "Short Answer"),
        (u34, "Moving Charges and Magnetism", 3, "Short Answer"),
        (u34, "Electromagnetic Induction", 3, "Short Answer"),
        (u56, "Ray Optics and Optical Instruments", 3, "Short Answer"),
        (u78, "Atoms", 3, "Short Answer"),
        (u9, "Semiconductor Electronics: Materials, Devices and Simple Circuits", 3, "Short Answer"),
        # Sec D: 2x4M Case Study (Q29..30, >=1 OR) -> 1 V&VI, 1 VII&VIII
        (u56, "Wave Optics", 4, "Case Study"),
        (u78, "Nuclei", 4, "Case Study"),
        # Sec E: 3x5M LA (Q31..33, all 3 OR) -> 1 I&II, 1 III&IV, 1 V&VI
        (u12, "Current Electricity", 5, "Long Answer"),
        (u34, "Alternating Current", 5, "Long Answer"),
        (u56, "Ray Optics and Optical Instruments", 5, "Long Answer"),
    ]
    assert len(schedule) == 33
    or_slots = {17, 22, 29, 31, 32, 33}
    secs = {"Section A": [], "Section B": [], "Section C": [], "Section D": [], "Section E": []}
    for idx, (unit, ch, marks, qtype) in enumerate(schedule, 1):
        sec_name = (
            "Section A" if idx <= 16 else
            "Section B" if idx <= 21 else
            "Section C" if idx <= 28 else
            "Section D" if idx <= 30 else
            "Section E"
        )
        tag_desc_p = [
            "Gauss flux enclosed sphere", "dielectric parallel plate", "Wheatstone null deflection",
            "Biot-Savart circular loop", "susceptibility paramagnetic rod", "Faraday rotating rod emf",
            "AC phasor impedance", "displacement current condenser", "prism minimum deviation",
            "YDSE fringe shift", "single-slit central maxima", "photoelectric stopping slope",
            "Bohr quantization orbit", "nuclear binding curve", "intrinsic carrier mobility",
            "full-wave ripple rectifier", "Ohmic drift velocity", "transformer core eddy loss",
            "magnifying power telescope", "de Broglie accelerating voltage", "p-n depletion barrier",
            "electric dipole axial torque", "equipotential concentric shells", "galvanometer shunt conversion",
            "mutual inductance coaxial solenoid", "total internal reflection fiber", "Rutherford closest approach",
            "diode forward I-V knee", "Huygens wavefront refraction", "mass defect fusion yield",
            "Kirchhoff multi-loop junction", "LCR series resonance bandwidth", "lensmaker convex focal length",
        ][idx - 1]
        if qtype == "Assertion-Reason":
            ar_stems = {
                13: ("Bohr stationary orbits do not radiate energy continuously.", "Angular momentum of orbiting electron is quantized in integral multiples of h/(2π)."),
                14: ("Nuclear density is nearly independent of mass number A.", "Nuclear volume scales directly proportional to mass number A because radius R = R₀ A^(1/3)."),
                15: ("Silicon doped with pentavalent phosphorus forms an n-type semiconductor.", "Each donor atom contributes an extra conduction electron without creating a hole."),
                16: ("A p-n junction diode conducts strongly only under forward bias.", "Forward bias narrows the depletion layer thickness and lowers potential barrier height."),
            }
            a_st, r_st = ar_stems.get(idx, (f"{tag_desc_p} obeys conservation.", f"Isolated {ch} preserves total energy."))
            q_text = f"Question {idx} ({ch}): Assertion (A): {a_st} Reason (R): {r_st}"
            opts = list(exam_configs.STANDARD_AR_OPTIONS)
            ans = opts[0]
            sol = f"Both Assertion (A) and Reason (R) hold for {tag_desc_p}.\nFinal: {ans}"
        elif marks == 1:
            q_text = (
                f"MCQ Diffraction ({ch}): For single-slit width a = 0.2 mm and λ = 500 nm, determine central maxima angular width λ/a."
                if idx == 11
                else f"Question {idx} ({ch} — {tag_desc_p}): Calculate circuit resistance when V = {idx * 4} V produces steady current I = 2 A."
            )
            ans = "2.5 mrad" if idx == 11 else f"{idx * 2} Ω"
            opts = ["2.5 mrad", "5.0 mrad", "1.2 mrad", "0.5 mrad"] if idx == 11 else [f"{idx * 2} Ω", f"{idx * 2 + 2} Ω", f"{idx * 2 + 4} Ω", f"{idx * 2 + 6} Ω"]
            sol = f"Evaluate single-slit angle θ = λ/a = 500 nm / 0.2 mm = 2.5 mrad\nR = 2.5 mrad" if idx == 11 else f"Using Ohm's law R = V/I = {idx * 4}/2\nR = {idx * 2} Ω"
        elif marks == 4:
            q_text = f"Case Study ({ch} — {tag_desc_p}): An apparatus uses wavelength λ = 600 nm. (i) State the principle of {tag_desc_p}. (ii) Compute scale factor for ratio {idx}."
            opts = []
            ans = f"(i) Governing principle of {tag_desc_p}; (ii) {idx} mm"
            sol = f"(i) State principle [2]\n(ii) Substitute parameters => {idx} mm [2]"
        else:
            q_text = (
                "Explain total internal reflection critical angle condition sin(i_c) = 1/n₂₁ for optical core cladding fiber and find V when R = 26 Ω, I = 3 A."
                if idx == 26
                else "Draw the labeled V-I forward and reverse diode characteristic curve and calculate potential across 28 Ω carrying 3 A."
                if idx == 28
                else f"Question {idx} ({ch} — {tag_desc_p}): Derive the expression for {tag_desc_p} and find V when R = {idx} Ω carries current I = 3 A."
            )
            opts = []
            ans = f"{idx * 3} V"
            sol = f"Derive relation for {tag_desc_p} using V = I × R => V = 3 × {idx}\nFinal potential V = {idx * 3} V"
        or_q = (
            {
                "questionText": f"Alternative Physics problem ({ch}): Calculate current when V = {(idx + 2) * 5} V across R = 5 Ω.",
                "stepByStepSolution": f"Using I = V/R = {(idx + 2) * 5}/5\nI = {idx + 2} A",
                "correctAnswer": f"{idx + 2} A",
            }
            if idx in or_slots
            else None
        )
        secs[sec_name].append(
            {
                "number": idx,
                "type": qtype,
                "marks": marks,
                "chapter": ch,
                "unit": unit,
                "difficulty": "Medium",
                "probabilityTag": "AI Practice",
                "questionText": q_text,
                "options": opts,
                "correctAnswer": ans,
                "stepByStepSolution": sol,
                "orQuestion": or_q,
            }
        )
    return {
        "paperTitle": "Paper 1 (Set A): 12th CBSE Physics (2026-27)",
        "setLabel": "Paper 1 (Set A)",
        "qpCode": "55/1/A",
        "exam": "12th CBSE",
        "subject": "Physics",
        "appearingYear": "2026-27 (Appearing 2027)",
        "durationMinutes": 180,
        "maxMarks": 70,
        "answerKeyTitle": "SUGGESTED ANSWER KEY & DETAILED SOLUTIONS (55/1/A)",
        "sections": [{"sectionName": k, "questions": v} for k, v in secs.items()],
    }


class ExampointRegressionSuite(unittest.TestCase):
    def test_01_section16_cbse_12_math_all_8_regressions_detected(self) -> None:
        """Initial regression test encoding ALL 8 defects from the user's CBSE 12th Maths PDF."""
        paper = _make_clean_cbse_12_math_paper()

        # Defect #1: Q19 and Q20 are ordinary MCQs despite Assertion-Reason heading
        q19 = paper["sections"][0]["questions"][18]
        q20 = paper["sections"][0]["questions"][19]
        q19["questionText"] = "If A = [[1, 2], [3, 4]], find det(A)."
        q19["options"] = ["-2", "2", "10", "0"]
        q19["correctAnswer"] = "-2"
        q20["questionText"] = "If cos⁻¹(x) = y, what is the domain of y?"
        q20["options"] = ["[-1, 1]", "[0, π]", "[-π/2, π/2]", "R"]
        q20["correctAnswer"] = "[-1, 1]"

        # Defect #2: Remove internal choices
        for sec in paper["sections"]:
            for q in sec["questions"]:
                q["orQuestion"] = None

        # Defect #3: Q1 & Q21 use the exact same relation example
        paper["sections"][0]["questions"][0]["questionText"] = (
            "Let R be a relation on set A = {1, 2, 3} given by R = {(1, 1), (2, 2), (1, 2), (2, 3)}. Check if R is reflexive, symmetric and transitive."
        )
        paper["sections"][1]["questions"][0]["questionText"] = (
            "Show that relation R on set A = {1, 2, 3} defined by R = {(1, 1), (2, 2), (1, 2), (2, 3)} is neither symmetric nor transitive."
        )

        # Defect #4: Q25 omits 'scalar' in projection
        paper["sections"][1]["questions"][4]["questionText"] = "Find the projection of vector 2î + 3ĵ + k̂ on î + 2ĵ + k̂."

        # Defect #5: Q38 ambiguous probability wording (missing with/without replacement)
        paper["sections"][4]["questions"][2]["questionText"] = (
            "Case Study 3: From a bag containing 4 red and 6 black balls, two balls are drawn successively. Find the probability both are red."
        )

        # Defect #6: Answer key mislabeled as 'Official Marking Scheme'
        paper["answerKeyTitle"] = "OFFICIAL MARKING SCHEME & SOLUTIONS (65/1/A)"

        # Defect #8: Fake unsupported percentage tag
        paper["sections"][0]["questions"][2]["probabilityTag"] = "93% High-Yield Match"

        qa = verifiers.audit_and_score_paper_quality(paper)
        errs = "\n".join(qa["criticalErrors"])

        self.assertFalse(qa["ready"], "Broken regression paper MUST be blocked from Ready status")
        self.assertIn("Q19", errs)
        self.assertIn("Q20", errs)
        self.assertIn("internal OR", errs)
        self.assertTrue(qa["redundancies"], "Q1 vs Q21 duplicate relation example must be caught")
        self.assertIn("Q25", errs)
        self.assertIn("scalar projection", errs)
        self.assertIn("Q38", errs)
        self.assertIn("Official Marking Scheme", errs)
        self.assertEqual(
            paper["sections"][0]["questions"][2]["probabilityTag"],
            "AI Practice (No Local PYQ Archive)",
            "Unsupported 93% claim must be stripped when local PYQ bank is empty",
        )

    def test_02_defect7_pdf_css_pagination_and_transparent_body(self) -> None:
        css = (ROOT_DIR / "styles.css").read_text(encoding="utf-8")
        # Defect #7: tall question cards must flow so Q38 doesn't leave an almost-empty trailing page
        self.assertIn("break-inside: auto;", css)
        self.assertIn(".q-head-keep, .options-grid, .or-block", css)
        self.assertIn("isolation: isolate;", css)

    def test_03_clean_cbse_12_math_and_physics_score_high_and_pass(self) -> None:
        math_paper = _make_clean_cbse_12_math_paper()
        math_qa = verifiers.audit_and_score_paper_quality(math_paper)
        self.assertTrue(math_qa["ready"], f"Clean 12 Math paper had errors: {math_qa['criticalErrors']}")
        # Without local uploaded PYQ archive, pyqAuthenticity caps at 10/20 => 85+/90 achievable is 9.4/10 normalized
        self.assertGreaterEqual(math_qa["score"], 85.0)

        phy_paper = _make_clean_cbse_12_physics_paper()
        phy_qa = verifiers.audit_and_score_paper_quality(phy_paper)
        self.assertTrue(phy_qa["ready"], f"Clean 12 Physics paper had errors: {phy_qa['criticalErrors']}")
        self.assertGreaterEqual(phy_qa["score"], 85.0)

    def test_04_independent_sympy_and_physics_verifiers_catch_errors(self) -> None:
        # Wrong SymPy derivative
        bad_math = {
            "number": 7,
            "chapter": "Continuity and Differentiability",
            "questionText": "Evaluate d/dx(x**3 + sin(x))",
            "options": [],
            "correctAnswer": "3*x**2 - cos(x)",
            "stepByStepSolution": "d/dx(x**3 + sin(x)) = 3*x**2 - cos(x)\n3*x**2 - cos(x)",
        }
        mres = verifiers.verify_math_question_independently(bad_math)
        self.assertEqual(mres["status"], "failed")

        # Duplicate symbolic MCQ options (0.5 vs 1/2)
        dup_mcq = {
            "number": 3,
            "chapter": "Probability",
            "questionText": "Find the probability of getting a head.",
            "options": ["1/2", "0.5", "1/3", "1/4"],
            "correctAnswer": "1/2",
            "stepByStepSolution": "P = 1/2",
        }
        dres = verifiers.verify_math_question_independently(dup_mcq)
        self.assertEqual(dres["status"], "failed")

        # Physics impossible refractive index + deleted cyclotron
        bad_phy = {
            "number": 9,
            "chapter": "Moving Charges and Magnetism",
            "questionText": "Explain the principle of a Cyclotron and find refractive index: 9.5.",
            "options": [],
            "correctAnswer": "refractive index: 9.5",
            "stepByStepSolution": "Cyclotron accelerates ions.\n2 * 3 = 10",
        }
        pres = verifiers.verify_physics_question_independently(bad_phy)
        self.assertEqual(pres["status"], "failed")
        crit, _ = verifiers.check_question_lints_and_equivalence(
            bad_phy, exam_configs.resolve_deleted_topics("12th CBSE", "Physics")["patterns"]
        )
        self.assertTrue(any("deleted" in c.lower() for c in crit))

    def test_05_multi_exam_blueprint_isolation(self) -> None:
        cbse10 = exam_configs.resolve_exam_blueprint("10th CBSE", "Mathematics (Standard)")
        jkbose11 = exam_configs.resolve_exam_blueprint("11th JKBOSE", "Physics")
        ncert = exam_configs.resolve_exam_blueprint("NCERT (Class 6–12)", "Class 10 Mathematics")
        jee_m = exam_configs.resolve_exam_blueprint("JEE Main", "Physics")
        jee_a = exam_configs.resolve_exam_blueprint("JEE Advanced", "Mathematics")
        neet = exam_configs.resolve_exam_blueprint("NEET UG", "Biology (Botany & Zoology)")

        self.assertEqual((cbse10["totalQuestions"], cbse10["maxMarks"]), (38, 80))
        self.assertEqual((jkbose11["totalQuestions"], jkbose11["maxMarks"]), (31, 70))
        self.assertEqual((ncert["authority"], ncert["totalQuestions"]), ("NCERT", 20))
        self.assertEqual((jee_m["totalQuestions"], jee_m["negativeMarking"]), (25, True))
        self.assertEqual((jee_a["authority"], jee_a["minTotalOrChoices"]), ("IIT JEE Advanced", 0))
        self.assertEqual((neet["totalQuestions"], neet["negativeMarking"]), (90, True))

        # Competitive exam must reject CBSE-style OR choice
        bad_jee = {
            "exam": "JEE Main",
            "subject": "Physics",
            "sections": [
                {
                    "sectionName": "Section A",
                    "questions": [
                        {
                            "number": 1,
                            "type": "MCQ",
                            "marks": 4,
                            "questionText": "Q1",
                            "options": ["1", "2", "3", "4"],
                            "correctAnswer": "1",
                            "stepByStepSolution": "1",
                            "orQuestion": {"questionText": "OR Q1", "correctAnswer": "2", "stepByStepSolution": "2"},
                        }
                    ],
                }
            ],
        }
        jee_val = exam_configs.validate_pattern_compliance(bad_jee, is_board_standard=True)
        self.assertFalse(jee_val["valid"])
        self.assertTrue(any("competitive exam" in e.lower() for e in jee_val["errors"]))

    def test_06_verified_pyq_bank_evidence_and_no_fabrication(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "test_pyq.db")
            empty_ev = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertFalse(empty_ev["sufficientData"])
            self.assertEqual(empty_ev["status"], "Insufficient historical data")

            res = bank.ingest_document(
                filename="CBSE_Math_2018.txt",
                plain_text=(
                    "1. Check if relation R = {(a, b): a <= b^2} on R is reflexive, symmetric or transitive.\n"
                    "2. Evaluate integral of 1 / (x^2 + 4) dx.\n"
                    "3. Solve linear programming maximize Z = 3x + 4y."
                ),
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2018,
                paper_set_code="65/1/1",
            )
            self.assertEqual(res["inserted"], 3)

            res2 = bank.ingest_document(
                filename="CBSE_Math_2023.txt",
                plain_text="1. Show whether relation R = {(a, b): a <= b^2} on real numbers is reflexive, symmetric, and transitive.",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2023,
                paper_set_code="65/2/1",
            )
            self.assertEqual(res2["duplicatesOrVariationsLinked"], 1)

            ev = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertTrue(ev["sufficientData"])
            self.assertEqual(ev["verifiedPaperCount"], 2)
            self.assertGreaterEqual(len(ev["variationClusters"]), 1)

    def test_07_docx_export_uses_suggested_answer_key_title(self) -> None:
        paper = _make_clean_cbse_12_math_paper()
        docx_bytes = docx_exporter.build_papers_docx_bytes([paper], include_solutions=True)
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        self.assertIn("SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS", xml)
        self.assertIn("PRACTICE SAMPLE PAPER", xml)
        self.assertNotIn("OFFICIAL MARKING SCHEME", xml)

    def test_08_sympy_integrals_matrices_physics_transformer_and_recompute(self) -> None:
        bad_int = {
            "number": 27,
            "chapter": "Integrals",
            "questionText": "Evaluate ∫ 3*x**2 dx",
            "options": [],
            "correctAnswer": "x**2 + C",
            "stepByStepSolution": "∫ 3*x**2 dx = x**2 + C",
        }
        self.assertEqual(verifiers.verify_math_question_independently(bad_int)["status"], "failed")

        bad_det = {
            "number": 4,
            "chapter": "Determinants",
            "questionText": "Evaluate det([[2, 3], [1, 4]])",
            "options": [],
            "correctAnswer": "11",
            "stepByStepSolution": "det([[2, 3], [1, 4]]) = 11",
        }
        self.assertEqual(verifiers.verify_math_question_independently(bad_det)["status"], "failed")

        recalc = verifiers.recompute_question_answer({"questionText": "Find d/dx(x**4 + 2*x) at x = 2"}, "Mathematics")
        self.assertTrue(recalc["verified"])
        self.assertEqual(recalc["recomputedAnswer"], "34")

        bad_tr = {
            "number": 18,
            "chapter": "Alternating Current",
            "questionText": "An ideal step-up transformer has primary turns Np = 100, secondary turns Ns = 500 and primary voltage Vp = 220 V. Find secondary voltage.",
            "options": [],
            "correctAnswer": "44 V",
            "stepByStepSolution": "Vs = Vp * Ns / Np\nVs = 44 V",
        }
        self.assertEqual(verifiers.verify_physics_question_independently(bad_tr)["status"], "failed")

    def test_09_separate_report_print_layouts_in_css(self) -> None:
        css = (ROOT_DIR / "styles.css").read_text(encoding="utf-8")
        for cls in ("body.printing-analysis", "body.printing-pyq", "body.printing-research", "body.print-questions-only", "body.print-key-only", "body.print-solutions-only"):
            self.assertIn(cls, css)

    def test_10_bilingual_hindi_english_preview_approval_and_dedup(self) -> None:
        bilingual_excerpt = """
1. यदि आव्यूह A = [[2, 3], [1, 4]] है, तो |A| का मान ज्ञात कीजिए।
1. Find the value of determinant det([[2, 3], [1, 4]]). [1 Mark]
(A) 5
(B) 11
(C) -5
(D) 2

2. सिद्ध कीजिए कि फलन f(x) = x² एकैकी नहीं है।
2. Show that the function f(x) = x² from R to R is neither one-one nor onto. [2 Marks]

3. केवल हिंदी प्रश्न जिसका अंग्रेजी पाठ पृष्ठ से कटा हुआ है। [2 Marks]
"""
        with tempfile.TemporaryDirectory() as tmp:
            bank = pyq_engine.PyqBank(Path(tmp) / "bilingual.db")
            preview = bank.preview_document_extraction(
                filename="CBSE_12_Math_2022_Bilingual.txt",
                plain_text=bilingual_excerpt,
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2022,
                academic_session="2021-22",
                paper_set_code="65/1/1",
            )
            # Side-by-side preview must preserve original excerpt while isolating English-only questions
            self.assertEqual(preview["testedPageCount"], 1)
            self.assertGreaterEqual(preview["hindiSegmentsExcluded"], 2)
            # No questions silently committed before approval
            self.assertEqual(len(bank.list_questions(exam_name="12th CBSE", subject="Mathematics")), 0)

            qs = preview["questions"]
            self.assertEqual(len(qs), 3)
            # Q1 & Q2 are clean English-only with options and no Devanagari
            self.assertEqual(qs[0]["originalQNo"], "Q1")
            self.assertFalse(pyq_engine.contains_hindi_text(qs[0]["questionText"]))
            self.assertEqual(len(qs[0]["options"]), 4)
            self.assertFalse(qs[0]["needsManualReview"])

            self.assertEqual(qs[1]["originalQNo"], "Q2")
            self.assertIn("neither one-one nor onto", qs[1]["questionText"])
            self.assertFalse(qs[1]["needsManualReview"])

            # Q3 has only Hindi -> must be flagged for manual review (never translated!)
            self.assertTrue(qs[2]["needsManualReview"])
            self.assertEqual(qs[2]["verificationStatus"], "flagged_uncertain")

            # Commit previewed questions and confirm same year+set re-upload deduplicates
            c1 = bank.commit_reviewed_questions(
                questions=qs,
                filename="CBSE_12_Math_2022_Bilingual.txt",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2022,
                academic_session="2021-22",
                paper_set_code="65/1/1",
                approve_clean=True,
            )
            self.assertEqual(c1["inserted"], 3)
            self.assertEqual(c1["flaggedForReview"], 1)

            c2 = bank.commit_reviewed_questions(
                questions=qs,
                filename="CBSE_12_Math_2022_Bilingual_COPY.txt",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2022,
                academic_session="2021-22",
                paper_set_code="65/1/1",
            )
            self.assertEqual(c2["inserted"], 0)
            self.assertGreaterEqual(c2["duplicatesOrVariationsLinked"], 3)

    def test_11_five_distinct_modes_and_17_section_research_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bank = pyq_engine.PyqBank(Path(tmp) / "research.db")
            seed = [
                # Repeated question across 2018, 2020, 2023, 2025
                {"examYear": 2018, "paperSetCode": "65/1/1", "originalQNo": "Q12", "chapter": "Vector Algebra", "topic": "Scalar Projection", "questionType": "Numerical", "difficulty": "Medium", "marks": 2, "questionText": "Find the scalar projection of vector a = 2i + 3j + 2k on vector b = i + 2j + k."},
                {"examYear": 2020, "paperSetCode": "65/2/1", "originalQNo": "Q14", "chapter": "Vector Algebra", "topic": "Scalar Projection", "questionType": "Numerical", "difficulty": "Medium", "marks": 2, "questionText": "Find scalar projection of vector a = 2i + 3j + 2k along vector b = i + 2j + k."},
                {"examYear": 2023, "paperSetCode": "65/3/1", "originalQNo": "Q25", "chapter": "Vector Algebra", "topic": "Scalar Projection", "questionType": "Numerical", "difficulty": "Medium", "marks": 2, "questionText": "Find the scalar projection of vector 2i + 3j + 2k on vector i + 2j + k."},
                {"examYear": 2025, "paperSetCode": "65/1/2", "originalQNo": "Q21", "chapter": "Vector Algebra", "topic": "Scalar Projection", "questionType": "Numerical", "difficulty": "Medium", "marks": 2, "questionText": "Compute scalar projection of 2i + 3j + 2k on i + 2j + k."},
                # Deleted old topic (Planes) -> must be excluded by selector
                {"examYear": 2017, "paperSetCode": "65/1/1", "originalQNo": "Q26", "chapter": "Three-Dimensional Geometry", "topic": "Planes", "questionType": "Long Answer", "difficulty": "Medium", "marks": 5, "questionText": "Find the Cartesian equation of a plane passing through three non-collinear points (1,2,3), (2,3,1), (3,1,2)."},
                # Competency Case Study / Assertion-Reason
                {"examYear": 2024, "paperSetCode": "65/1/1", "originalQNo": "Q36", "chapter": "Applications of Derivatives", "topic": "Real-World Optimization", "questionType": "Case Study", "difficulty": "Medium", "marks": 4, "questionText": "Case Study Application: Explain why maximum volume of an open box cut from a square tin sheet occurs at x = a/6 and deduce stationarity justification."},
                # Rank Booster Hard multi-concept
                {"examYear": 2024, "paperSetCode": "65/1/1", "originalQNo": "Q33", "chapter": "Integrals", "topic": "King Property Definite Integrals", "questionType": "Long Answer", "difficulty": "Hard", "marks": 5, "questionText": "Prove and evaluate the hard multi-concept integral I = ∫_[0]^π (x tan x)/(sec x + tan x) dx using boundary symmetry."},
            ]
            res = bank.add_questions(
                seed,
                default_board="CBSE",
                default_exam="12th CBSE",
                default_subject="Mathematics",
                default_source_pdf="CBSE_Archive.pdf",
                auto_verify_clean=True,
            )
            self.assertEqual(res["inserted"], len(seed))

            del_pats = exam_configs.resolve_deleted_topics("12th CBSE", "Mathematics")["patterns"]
            rep_sel = bank.select_research_candidates(mode="MOST REPEATED QUESTIONS", exam_name="12th CBSE", subject="Mathematics", deleted_patterns=del_pats)
            comp_sel = bank.select_research_candidates(mode="COMPETENCY-BASED", exam_name="12th CBSE", subject="Mathematics", deleted_patterns=del_pats)
            rank_sel = bank.select_research_candidates(mode="RANK BOOSTER CHALLENGE", exam_name="12th CBSE", subject="Mathematics", deleted_patterns=del_pats)

            self.assertEqual(rep_sel["omittedDeletedCount"], 1)  # Deleted Plane question excluded
            self.assertEqual(rep_sel["candidates"][0]["topic"], "Scalar Projection")
            self.assertGreaterEqual(rep_sel["candidates"][0]["historicalAppearances"], 4)
            self.assertEqual(comp_sel["candidates"][0]["questionType"], "Case Study")
            self.assertEqual(rank_sel["candidates"][0]["difficulty"], "Hard")

            paper = _make_clean_cbse_12_math_paper()
            report = research_report.generate_academic_research_report(
                exam_name="12th CBSE",
                subject="Mathematics",
                appearing_year="2026-27 (Appearing 2027)",
                pyq_bank=bank,
                papers=[paper],
            )
            self.assertEqual(len(report["sections"]), 17)
            self.assertTrue(report["evidenceSummary"]["sufficientData"])
            self.assertEqual(report["qaSummary"]["paperCount"], 1)

    def test_12_extended_sympy_physics_and_devanagari_blocker(self) -> None:
        # Definite integral check
        good_def = {
            "number": 1,
            "chapter": "Integrals",
            "questionText": "Evaluate ∫_[0]^1 (3*x**2) dx",
            "options": [],
            "correctAnswer": "1",
            "stepByStepSolution": "∫_[0]^1 (3*x**2) dx = 1",
        }
        self.assertEqual(verifiers.verify_math_question_independently(good_def)["status"], "verified")

        bad_lim = {
            "number": 2,
            "chapter": "Continuity and Differentiability",
            "questionText": "Evaluate lim(x->0)(sin(x)/x)",
            "options": [],
            "correctAnswer": "0",
            "stepByStepSolution": "lim(x->0)(sin(x)/x) = 0",
        }
        self.assertEqual(verifiers.verify_math_question_independently(bad_lim)["status"], "failed")

        # Physics capacitor energy unit conversion check (μF + V -> J)
        bad_cap = {
            "number": 3,
            "chapter": "Electrostatic Potential and Capacitance",
            "questionText": "Calculate electrostatic energy stored in a capacitor C = 4 μF charged to potential V = 100 V.",
            "options": [],
            "correctAnswer": "50 mJ",
            "stepByStepSolution": "U = 0.5 * C * V^2\nU = 50 mJ",
        }
        self.assertEqual(verifiers.verify_physics_question_independently(bad_cap)["status"], "failed")

        # Devanagari Hindi leak inside sample paper must block export!
        paper = _make_clean_cbse_12_math_paper()
        paper["sections"][0]["questions"][0]["questionText"] += " (हिंदी परीक्षण)"
        qa = verifiers.audit_and_score_paper_quality(paper)
        self.assertFalse(qa["ready"])
        self.assertTrue(any("Devanagari Hindi" in e for e in qa["criticalErrors"]))

    def test_13_structured_sympy_check_diagram_guard_and_hybrid_routing(self) -> None:
        # Structured SymPy verificationExpr pass & fail cases (Maths & Physics)
        good_struct_math = {
            "number": 5,
            "chapter": "Integrals",
            "questionText": "Evaluate definite integral of sin(x) from 0 to pi.",
            "options": [],
            "correctAnswer": "2",
            "stepByStepSolution": "Result = 2",
            "verificationExpr": {"kind": "definite_integrate", "expr": "sin(x)", "var": "x", "bounds": [0, "pi"], "expected": "2"},
        }
        res_m = verifiers.verify_math_question_independently(good_struct_math)
        self.assertEqual(res_m["status"], "verified")
        self.assertIn("SymPy Structured Definite Integral", res_m["checksRun"])

        bad_struct_phy = {
            "number": 6,
            "chapter": "Current Electricity",
            "questionText": "Find current for V = 12 V and R = 4 Ω.",
            "options": [],
            "correctAnswer": "5 A",
            "stepByStepSolution": "I = 5 A",
            "verificationExpr": {"kind": "physics_formula", "expr": "V / R", "vars": {"V": 12, "R": 4}, "expected": "5"},
        }
        res_p = verifiers.verify_physics_question_independently(bad_struct_phy)
        self.assertEqual(res_p["status"], "failed")

        # Diagram guard: mentioning 'shown in the figure' WITHOUT diagramSpec fails; WITH diagramSpec passes
        crit_no_diag, _ = verifiers.check_question_lints_and_equivalence(
            {"number": 10, "questionText": "Find net resistance shown in the figure.", "correctAnswer": "2 Ω", "stepByStepSolution": "R=2 Ω"}, []
        )
        self.assertTrue(any("diagram" in c.lower() for c in crit_no_diag))

        crit_with_diag, _ = verifiers.check_question_lints_and_equivalence(
            {
                "number": 10,
                "questionText": "Find net resistance of the Wheatstone bridge shown in the figure.",
                "correctAnswer": "2 Ω",
                "stepByStepSolution": "Balanced bridge R=2 Ω",
                "diagramSpec": {"type": "wheatstone_bridge", "labels": {"R1": "2 Ω", "R2": "4 Ω", "R3": "3 Ω", "R4": "6 Ω"}},
            },
            [],
        )
        self.assertEqual(crit_with_diag, [])

        # Smart-hybrid routing verification
        import server as srv
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "ocr"), srv.FAST_LITE_MODEL)
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "draft"), srv.CORE_FLASH_MODEL)
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "audit"), srv.AUDIT_REASONING_MODEL)
        self.assertEqual(srv.resolve_stage_model("gemini-3.1-pro-preview", "draft"), "gemini-3.1-pro-preview")

    def test_14_pdf_high_dpi_diagram_cropping_svg_and_docx_images(self) -> None:
        import base64
        import io
        import struct
        import tempfile
        import zipfile
        import zlib
        import docx_exporter
        import server as srv
        from pypdf import PdfWriter

        # 1. Build a real 1-page blank A4 PDF cleanly via pypdf and verify native 240 DPI PNG rendering
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        pdf_buf = io.BytesIO()
        writer.write(pdf_buf)
        pdf_bytes = pdf_buf.getvalue()
        rendered_png = pyq_engine.render_pdf_page_png(pdf_bytes, 1, dpi=240)
        self.assertIsNotNone(rendered_png)
        assert rendered_png is not None
        self.assertEqual(rendered_png[:8], b"\x89PNG\r\n\x1a\n")
        w_px, h_px = struct.unpack(">II", rendered_png[16:24])
        self.assertGreaterEqual(w_px, 1800)
        self.assertGreaterEqual(h_px, 2400)

        # 2. Verify normalized bounding-box diagram crop produces valid PNG
        cropped_png = pyq_engine.crop_png_normalized(rendered_png, [120, 150, 420, 750])
        self.assertIsNotNone(cropped_png)
        assert cropped_png is not None
        self.assertEqual(cropped_png[:8], b"\x89PNG\r\n\x1a\n")
        cw, ch = struct.unpack(">II", cropped_png[16:24])
        self.assertGreater(cw, 900)
        self.assertGreater(ch, 500)

        # 3. Verify PyqBank preview_document_extraction attaches pageImagePreview + diagramImage & persists in SQLite
        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "test_diag.db")
            preview = bank.preview_document_extraction(
                filename="physics_circuit_2025.pdf",
                raw_bytes=pdf_bytes,
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
                llm_page_fn=lambda txt, img, mtype, pref: [
                    {
                        "originalQNo": "Q14",
                        "questionText": "Find the current through the galvanometer in the given figure.",
                        "chapter": "Current Electricity",
                        "topic": "Wheatstone Bridge",
                        "marks": 3,
                        "questionType": "Short Answer",
                        "hasDiagramOrTable": True,
                        "diagramBBox": [120, 150, 420, 750],
                        "diagramDescription": "Wheatstone bridge circuit with 2Ω, 4Ω, 3Ω, 6Ω",
                        "extractionConfidence": 0.96,
                    }
                ],
            )
            self.assertTrue(preview["previewPages"][0]["pageImagePreview"].startswith("data:image/png;base64,"))
            q_prev = preview["questions"][0]
            self.assertTrue(q_prev["diagramImage"].startswith("data:image/png;base64,"))

            bank.commit_reviewed_questions(
                questions=preview["questions"],
                filename="physics_circuit_2025.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
            )
            saved = bank.list_questions(exam_name="12th CBSE", subject="Physics")[0]
            self.assertTrue(saved["diagramImage"].startswith("data:image/png;base64,"))
            self.assertTrue(saved["hasDiagramOrTable"])

        # 4. Verify SVG primitive validation & find_integrity_issues pass when svgDiagram exists (and fail when empty <svg>)
        good_svg_q = {
            "number": 12,
            "questionText": "Find the area of the shaded region shown in the figure.",
            "correctAnswer": "8/3 sq units",
            "stepByStepSolution": "Area = ∫ 2√x dx from 0 to 1 = 4/3; double = 8/3",
            "svgDiagram": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 140"><path d="M20 120 Q90 30 200 20" stroke="#0f172a" fill="none"/></svg>',
        }
        empty_svg_q = {**good_svg_q, "svgDiagram": "<svg></svg>"}
        self.assertTrue(verifiers._question_has_rendered_diagram(good_svg_q))
        self.assertFalse(verifiers._question_has_rendered_diagram(empty_svg_q))
        paper_diag = {
            "exam": "12th CBSE",
            "subject": "Mathematics",
            "sections": [{"sectionName": "Section B", "questions": [good_svg_q]}],
        }
        self.assertEqual(srv.find_integrity_issues(paper_diag), [])

        # 5. Verify DOCX exporter embeds word/media/image1.png when diagramImage / diagramPng is present
        tiny_png = (
            b"\x89PNG\r\n\x1a\n"
            + b"\x00\x00\x00\x0dIHDR"
            + struct.pack(">IIBBBBB", 40, 20, 8, 6, 0, 0, 0)
            + struct.pack(">I", zlib.crc32(b"IHDR" + struct.pack(">IIBBBBB", 40, 20, 8, 6, 0, 0, 0)) & 0xFFFFFFFF)
            + b"\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        paper_diag["sections"][0]["questions"][0]["diagramPng"] = f"data:image/png;base64,{base64.b64encode(tiny_png).decode('ascii')}"
        docx_bytes = docx_exporter.build_papers_docx_bytes([paper_diag], include_solutions=True)
        with zipfile.ZipFile(io.BytesIO(docx_bytes), "r") as zf:
            names = zf.namelist()
            self.assertIn("word/media/image1.png", names)
            self.assertIn("rIdImg1", zf.read("word/_rels/document.xml.rels").decode("utf-8"))
            self.assertIn("rIdImg1", zf.read("word/document.xml").decode("utf-8"))

    def test_15_pyq_bank_delete_questions_and_traceability(self) -> None:
        import sqlite3
        import tempfile

        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "test_delete.db")
            bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q1", "questionText": "Evaluate determinant of [[2, 3], [1, 4]].", "chapter": "Determinants", "marks": 1, "examYear": 2024, "paperSetCode": "65/1/1"},
                    {"originalQNo": "Q2", "questionText": "Find derivative of sin(x^2) with respect to x.", "chapter": "Continuity and Differentiability", "marks": 2, "examYear": 2024, "paperSetCode": "65/1/1"},
                ],
                filename="cbse_2024_set1.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2024,
                paper_set_code="65/1/1",
            )
            bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q5", "questionText": "Solve differential equation dy/dx = y/x.", "chapter": "Differential Equations", "marks": 3, "examYear": 2025, "paperSetCode": "65/2/1"},
                ],
                filename="cbse_2025_set2.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2025,
                paper_set_code="65/2/1",
            )

            qs = bank.list_questions(exam_name="12th CBSE", subject="Mathematics")
            self.assertEqual(len(qs), 3)
            ev0 = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertEqual(sorted(ev0["sourceDocuments"]), ["cbse_2024_set1.pdf", "cbse_2025_set2.pdf"])

            # Delete the sole question from cbse_2025_set2.pdf -> should prune both question and its ingest_job traceability
            q_2025 = next(q for q in qs if q["sourcePdf"] == "cbse_2025_set2.pdf")
            removed = bank.delete_question(q_2025["id"])
            self.assertIsNotNone(removed)
            ev1 = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertEqual(ev1["verifiedQuestionCount"], 2)
            self.assertEqual(ev1["sourceDocuments"], ["cbse_2024_set1.pdf"])
            with sqlite3.connect(bank.db_path) as conn:
                jobs = [r[0] for r in conn.execute("SELECT source_pdf FROM ingest_jobs").fetchall()]
            self.assertEqual(jobs, ["cbse_2024_set1.pdf"])

            # Delete entire remaining source document + traceability
            del_bulk = bank.delete_by_filter(exam_name="12th CBSE", subject="Mathematics", source_pdf="cbse_2024_set1.pdf")
            self.assertEqual(del_bulk["deletedQuestions"], 2)
            self.assertEqual(del_bulk["deletedJobs"], 1)
            ev2 = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics")
            self.assertEqual(ev2["verifiedQuestionCount"], 0)
            self.assertEqual(ev2["sourceDocuments"], [])

    def test_16_authentic_15yr_pyq_engine_categories_window_and_qa_report(self) -> None:
        import tempfile

        # 1. Verify sample papers, compartment papers & coaching material auto-exclude from main_board
        self.assertEqual(pyq_engine.detect_paper_category("CBSE_Physics_2024_55_1_1.pdf"), "main_board")
        self.assertEqual(pyq_engine.detect_paper_category("CBSE_Physics_SQP_2025.pdf"), "sample_paper")
        self.assertEqual(pyq_engine.detect_paper_category("Physics_Compartment_2023.pdf"), "compartment")
        self.assertEqual(pyq_engine.detect_paper_category("Physics_Supplementary_2022.pdf"), "supplementary")
        self.assertEqual(pyq_engine.detect_paper_category("Allen_Physics_Mock.pdf"), "unofficial_coaching")

        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "test_15yr.db")
            # Commit 2024 & 2022 main-board papers featuring exact Gauss Law + conceptually varied Gauss Law + Numerical
            bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q12", "questionText": "State Gauss's law in electrostatics and use it to derive electric field due to an infinitely long straight uniformly charged wire.", "chapter": "Electric Charges and Fields", "topic": "Gauss Law", "marks": 3, "examYear": 2024, "paperSetCode": "55/1/1"},
                    {"originalQNo": "Q18", "questionText": "Obtain expression for equivalent capacitance of two capacitors connected in series.", "chapter": "Electrostatic Potential and Capacitance", "topic": "Capacitor Grouping", "marks": 2, "examYear": 2024, "paperSetCode": "55/1/1"},
                ],
                filename="CBSE_Physics_2024_Main.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/1",
                raw_bytes=b"%PDF-1.4\n%fake-archive-bytes-2024\n%%EOF",
            )
            bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q9", "questionText": "State Gauss's law in electrostatics and use it to derive electric field due to an infinitely long straight uniformly charged wire.", "chapter": "Electric Charges and Fields", "topic": "Gauss Law", "marks": 3, "examYear": 2022, "paperSetCode": "55/2/1"},
                    {"originalQNo": "Q15", "questionText": "Apply Gauss theorem to calculate outward electric flux through a closed cube enclosing dipole charges.", "chapter": "Electric Charges and Fields", "topic": "Gauss Law", "marks": 3, "examYear": 2020, "paperSetCode": "55/3/1"},
                ],
                filename="CBSE_Physics_2022_Main.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2022,
                paper_set_code="55/2/1",
            )
            # Ingest an official CBSE Sample Paper (SQP) and an older 2005 paper (outside 15-yr window 2012..2026)
            sqp_res = bank.commit_reviewed_questions(
                questions=[
                    {"originalQNo": "Q1", "questionText": "SQP question on dipole torque in uniform electric field.", "chapter": "Electric Charges and Fields", "topic": "Dipole", "marks": 1, "examYear": 2025, "paperSetCode": "SQP"},
                ],
                filename="CBSE_Physics_SQP_2025.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
                paper_set_code="SQP",
            )
            self.assertEqual(sqp_res["paperCategory"], "sample_paper")
            self.assertTrue(sqp_res["excludedFromMainFrequency"])

            ev = bank.analyze_evidence(exam_name="12th CBSE", subject="Physics", window_years=15, end_year=2026)
            self.assertTrue(ev["sufficientData"])
            # SQP excluded from main frequency counts
            self.assertEqual(ev["verifiedQuestionCount"], 4)
            self.assertEqual(ev["windowInfo"]["excludedNonBoardCount"], 1)
            self.assertIn(2025, ev["windowInfo"]["missingYears"])
            self.assertGreater(len(ev["exactDuplicateClusters"]), 0)
            self.assertGreater(len(ev["conceptualClusters"]), 0)

            # Separate exact vs conceptual counts in repetition index (2 exact Gauss Law + 1 conceptual Gauss theorem)
            gauss_rec = next(r for r in ev["questionRepetitionIndex"] if "Gauss's law" in r["questionText"])
            self.assertEqual(gauss_rec["exactRepetitionCount"], 2)
            self.assertEqual(gauss_rec["conceptualRepetitionCount"], 1)
            self.assertEqual(gauss_rec["distinctYearsCount"], 3)

            # Original PDF archive preserved on disk
            saved_rows = bank.list_questions(exam_name="12th CBSE", subject="Physics")
            archived = [r for r in saved_rows if r["archivePdfPath"]]
            self.assertTrue(archived)
            self.assertTrue((Path(tmpd) / archived[0]["archivePdfPath"]).exists())

            # Candidate selection attaches historicalRecord cleanly
            cand_res = bank.select_research_candidates(mode="MOST REPEATED QUESTIONS", exam_name="12th CBSE", subject="Physics", window_years=15)
            top_cand = cand_res["candidates"][0]
            self.assertIn("historicalRecord", top_cand)
            self.assertEqual(top_cand["historicalRecord"]["exactRepetitionCount"], 2)
            self.assertEqual(top_cand["historicalRecord"]["conceptualRepetitionCount"], 1)

            # QA Report on sample paper populates internalVerificationReport and catches fabricated AI year claim
            ai_paper = {
                "exam": "12th CBSE",
                "subject": "Physics",
                "sections": [
                    {
                        "sectionName": "Section A",
                        "questions": [
                            {
                                "number": 1,
                                "type": "MCQ",
                                "marks": 1,
                                "chapter": "Current Electricity",
                                "questionText": "Find current when V = 6 V across R = 12 Ω.",
                                "options": ["0.5 A", "1/2 A", "2 A", "4 A"],
                                "correctAnswer": "0.5 A",
                                "stepByStepSolution": "I = 6 / 12 = 0.5 A",
                                "pyqReference": "Appeared in CBSE 2019",
                            }
                        ],
                    }
                ],
            }
            qa = verifiers.audit_and_score_paper_quality(ai_paper, pyq_bank=bank, is_board_standard=False)
            self.assertFalse(qa["ready"])
            # Physics verifier catches equivalent options '0.5 A' vs '1/2 A'
            self.assertTrue(any("equivalent mcq options" in e.lower() for e in qa["criticalErrors"]))
            self.assertIn("internalVerificationReport", qa)
            self.assertEqual(qa["internalVerificationReport"]["excludedNonBoardRecords"], 1)

    def test_17_dynamic_30_50_100_page_pdf_batch_truncation_resume_and_coverage(self) -> None:
        import io
        import tempfile
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        def _make_pdf_bytes(num_pages: int, *, blank_pages: set[int] | None = None, scanned_pages: set[int] | None = None) -> bytes:
            writer = PdfWriter()
            font_dict = DictionaryObject(
                {NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}
            )
            font_ref = writer._add_object(font_dict)
            for p_idx in range(1, num_pages + 1):
                pg = writer.add_blank_page(width=595, height=842)
                pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
                stream = DecodedStreamObject()
                if blank_pages and p_idx in blank_pages:
                    stream.set_data(b"")
                elif scanned_pages and p_idx in scanned_pages:
                    # Pure vector/scanned graphics (< 80 text chars) -> triggers isScanned=True
                    stream.set_data(b"2 w 80 600 220 100 re S")
                else:
                    line = (
                        f"BT /F1 12 Tf 50 740 Td (Q{p_idx}. State and apply Gauss theorem / Ohm's law for case {p_idx} [3 Marks]. "
                        f"Derive expression for electric field at distance r={p_idx} cm from charged wire.) Tj ET"
                    ).encode("latin1")
                    stream.set_data(line)
                pg[NameObject("/Contents")] = writer._add_object(stream)
            buf = io.BytesIO()
            writer.write(buf)
            return buf.getvalue()

        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "test_dynamic_pages.db")

            # Case A: 30-page PDF with deterministic extraction -> verify ALL 30 pages processed dynamically
            pdf_30 = _make_pdf_bytes(30, blank_pages={1, 30})
            job30 = bank.start_or_resume_extraction_job(
                filename="CBSE_Physics_30p_Compendium.pdf",
                raw_bytes=pdf_30,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/1",
                batch_size=5,
            )
            self.assertEqual(job30["coverage"]["totalPages"], 30)
            self.assertEqual([p for b in job30["batches"] for p in b], list(range(1, 31)))
            for idx_b, b_pages in enumerate(job30["batches"]):
                st30 = bank.process_extraction_batch(job_id=job30["job"]["jobId"], page_numbers=b_pages, batch_id=f"30b_{idx_b}")
            self.assertEqual(st30["coverage"]["completedPages"], 30)
            self.assertEqual(st30["coverage"]["missingPages"], [])
            self.assertTrue(st30["coverage"]["allPagesClean"])
            self.assertEqual(st30["coverage"]["coveragePercent"], 100.0)
            # Final content page (Q29) must be saved with accurate Page 29 reference
            saved30 = bank.list_questions(exam_name="12th CBSE", subject="Physics", limit=200)
            self.assertTrue(any(q["pageRef"] == "Page 29" for q in saved30))

            # Case B: 50-page mixed text+scanned PDF with simulated MAX_TOKENS truncation + Page 17 failure -> split + resume without duplicates!
            pdf_50 = _make_pdf_bytes(50, blank_pages={1}, scanned_pages={10, 11, 17, 49, 50})
            job50 = bank.start_or_resume_extraction_job(
                filename="CBSE_Math_50p_Mixed.pdf",
                raw_bytes=pdf_50,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2023,
                paper_set_code="65/1/1",
                batch_size=4,
            )
            self.assertEqual(job50["coverage"]["totalPages"], 50)
            page17_attempts = {"count": 0}

            def _truncating_batch_llm(page_inputs: list[dict]) -> dict:
                # Simulate output token truncation whenever batch > 2 pages -> forces recursive binary split!
                if len(page_inputs) > 2:
                    return {"truncated": True, "pages": []}
                return {
                    "truncated": False,
                    "pages": [
                        {
                            "pageNumber": pi["pageNumber"],
                            "noQuestionsReason": "Cover page" if pi["pageNumber"] == 1 else "",
                            "questions": [] if pi["pageNumber"] == 1 else [
                                {
                                    "originalQNo": f"Q{pi['pageNumber']}",
                                    "questionText": f"Evaluate integral of x^{pi['pageNumber']} * exp(x) dx on domain R (Page {pi['pageNumber']}).",
                                    "chapter": "Integrals",
                                    "topic": "Integration by Parts",
                                    "marks": 3,
                                    "extractionConfidence": 0.94,
                                }
                            ],
                        }
                        for pi in page_inputs
                    ],
                }

            def _flaky_single_page_ocr(txt: str, img: bytes | None, mtype: str, pref: str, pnum: int) -> dict:
                if pnum == 1:
                    return {"truncated": False, "pages": [{"pageNumber": 1, "noQuestionsReason": "Cover page", "questions": []}]}
                if pnum == 17:
                    page17_attempts["count"] += 1
                    if page17_attempts["count"] <= 2:
                        raise RuntimeError("Simulated temporary Gemini 503 outage on Page 17")
                return {
                    "truncated": False,
                    "pages": [
                        {
                            "pageNumber": pnum,
                            "questions": [
                                {
                                    "originalQNo": f"Q{pnum}",
                                    "questionText": f"OCR extracted scanned problem number {pnum} for matrices determinant det([[1,{pnum}],[0,2]]).",
                                    "chapter": "Determinants",
                                    "topic": "Properties of Determinants",
                                    "marks": 2,
                                    "extractionConfidence": 0.9,
                                }
                            ],
                        }
                    ],
                }

            for idx_b, b_pages in enumerate(job50["batches"]):
                st50 = bank.process_extraction_batch(
                    job_id=job50["job"]["jobId"],
                    page_numbers=b_pages,
                    batch_id=f"50b_{idx_b}",
                    llm_batch_fn=_truncating_batch_llm,
                    llm_page_fn=_flaky_single_page_ocr,
                )

            # Page 17 failed twice on first run -> must NOT report 100% coverage!
            self.assertEqual(st50["coverage"]["totalPages"], 50)
            self.assertEqual(st50["failedPageNumbers"], [17])
            self.assertEqual(st50["coverage"]["failedPages"], 1)
            self.assertEqual(st50["coverage"]["completedPages"], 49)
            self.assertLess(st50["coverage"]["coveragePercent"], 100.0)
            self.assertFalse(st50["coverage"]["allPagesClean"])

            # Resume interrupted job -> should queue ONLY failed Page 17 and duplicate ZERO existing questions!
            resumed50 = bank.start_or_resume_extraction_job(
                filename="CBSE_Math_50p_Mixed.pdf",
                raw_bytes=pdf_50,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2023,
                paper_set_code="65/1/1",
                batch_size=4,
                resume=True,
            )
            self.assertTrue(resumed50["resumed"])
            self.assertEqual([p for b in resumed50["batches"] for p in b], [17])
            res_retry = bank.process_extraction_batch(
                job_id=resumed50["job"]["jobId"],
                page_numbers=[17],
                batch_id="50_retry_17",
                llm_batch_fn=_truncating_batch_llm,
                llm_page_fn=_flaky_single_page_ocr,
            )
            self.assertEqual(res_retry["coverage"]["completedPages"], 50)
            self.assertEqual(res_retry["coverage"]["failedPages"], 0)
            self.assertTrue(res_retry["coverage"]["allPagesClean"])
            self.assertEqual(res_retry["coverage"]["coveragePercent"], 100.0)
            saved50 = bank.list_questions(exam_name="12th CBSE", subject="Mathematics", limit=200)
            self.assertEqual(len(saved50), 49)  # Page 1 cover had 0 Qs + Pages 2..50 had 49 unique Qs (zero duplicates!)

            # Case C: 100-page PDF -> dynamically processes all 100 pages including final Page 100!
            pdf_100 = _make_pdf_bytes(100)
            job100 = bank.start_or_resume_extraction_job(
                filename="CBSE_100p_Mega_Archive.pdf",
                raw_bytes=pdf_100,
                board="CBSE",
                exam_name="10th CBSE",
                subject="Science",
                exam_year=2022,
                paper_set_code="31/1/1",
                batch_size=5,
            )
            self.assertEqual(job100["coverage"]["totalPages"], 100)
            self.assertEqual(len(job100["batches"]), 20)
            for idx_b, b_pages in enumerate(job100["batches"]):
                st100 = bank.process_extraction_batch(job_id=job100["job"]["jobId"], page_numbers=b_pages, batch_id=f"100b_{idx_b}")
            self.assertEqual(st100["coverage"]["completedPages"], 100)
            self.assertEqual(st100["coverage"]["missingPages"], [])
            self.assertTrue(st100["coverage"]["allPagesClean"])
            saved100 = bank.list_questions(exam_name="10th CBSE", subject="Science", limit=250)
            self.assertEqual(len(saved100), 100)
            self.assertTrue(any(q["pageRef"] == "Page 100" for q in saved100))

    def test_18_single_button_ui_no_sameCluster_and_binary_pdf_upload(self):
        import json
        import urllib.parse
        from email.message import Message
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        import server as srv

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="pyqBatchExtractBtn"', html)
        self.assertIn('id="pyqDropzone"', html)
        self.assertIn('id="pyqFileInput" type="file" multiple', html)
        self.assertIn('id="pyqSkipDuplicatesToggle"', html)
        self.assertIn('id="pyqVerifyAllBtn"', html)
        self.assertIn('id="pyqFileSelectionList"', html)
        self.assertIn("Extract &amp; Create PDF Database(s)", html)
        self.assertNotIn('id="pyqIngestBtn"', html)
        self.assertIn('class="advanced-drawer"', html)

        gc_js = (ROOT_DIR / "gemini_client.js").read_text(encoding="utf-8")
        self.assertNotIn("sameCluster", gc_js)
        self.assertIn("!plainText && !b64Data && !renderedPages.length", gc_js)
        self.assertIn('src="./gemini_client.js', html)
        self.assertEqual(srv.CORE_FLASH_MODEL, "nemotron-3-flash-preview")
        self.assertEqual(srv.FAST_LITE_MODEL, "nemotron-3.1-flash-lite")
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "audit"), "nemotron-3-flash-preview")
        self.assertEqual(srv.resolve_stage_model("smart-hybrid", "ocr"), "nemotron-3.1-flash-lite")
        self.assertEqual(srv.resolve_stage_model("nemotron-2.5-flash", "draft"), "nemotron-3-flash-preview")
        self.assertEqual(srv.resolve_stage_model("nemotron-2.5-flash-lite", "ocr"), "nemotron-3.1-flash-lite")

        writer = PdfWriter()
        font_dict = DictionaryObject(
            {NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}
        )
        font_ref = writer._add_object(font_dict)
        for pno in range(1, 10):
            pg = writer.add_blank_page(width=595, height=842)
            pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
            stream = DecodedStreamObject()
            line = (
                f"BT /F1 12 Tf 50 740 Td (Q{pno}. State Gauss theorem in electrostatics and compute electric flux case {pno} [3 Marks].) Tj ET"
            ).encode("latin1")
            stream.set_data(line)
            pg[NameObject("/Contents")] = writer._add_object(stream)
        buf = io.BytesIO()
        writer.write(buf)
        pdf_bytes = buf.getvalue()

        def _invoke_post(req_path: str, body_bytes: bytes, hdrs: dict[str, str]) -> dict:
            h = srv.ExampointHandler.__new__(srv.ExampointHandler)
            h.path = req_path
            h.rfile = io.BytesIO(body_bytes)
            h.wfile = io.BytesIO()
            msg = Message()
            for k, v in hdrs.items():
                msg[k] = v
            msg["Content-Length"] = str(len(body_bytes))
            h.headers = msg
            captured = {}

            def _cap_json(status_code: int, payload_obj: dict) -> None:
                captured["status"] = status_code
                captured["body"] = payload_obj

            h._send_json = _cap_json
            h.do_POST()
            self.assertEqual(captured.get("status"), 200, f"Unexpected status on {req_path}: {captured}")
            return captured["body"]

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_bank = pyq_engine.PyqBank(Path(tmpdir) / "binary_upload_test.db")
            orig_bank = srv.PYQ_BANK
            srv.PYQ_BANK = temp_bank
            try:
                meta = urllib.parse.quote(json.dumps({
                    "filename": "CBSE_Physics_9p_Binary.pdf",
                    "board": "CBSE",
                    "examName": "12th CBSE",
                    "subject": "Physics",
                    "examYear": 2024,
                    "paperSetCode": "55/1/1",
                    "paperCategory": "main_board",
                    "batchSize": 4,
                    "resume": True,
                }))
                start_res = _invoke_post(
                    "/api/pyq/job/start",
                    pdf_bytes,
                    {"Content-Type": "application/pdf", "X-Exampoint-Meta": meta},
                )
                self.assertEqual(start_res["coverage"]["totalPages"], 9)
                job_id = start_res["job"]["jobId"]
                last_res = start_res
                for idx, batch_pages in enumerate(start_res["batches"]):
                    last_res = _invoke_post(
                        "/api/pyq/job/process-batch",
                        json.dumps({
                            "jobId": job_id,
                            "pageNumbers": batch_pages,
                            "batchId": f"bin_b_{idx}",
                            "deterministicOnly": True,
                        }).encode("utf-8"),
                        {"Content-Type": "application/json"},
                    )
                self.assertEqual(last_res["coverage"]["completedPages"], 9)
                self.assertEqual(last_res["coverage"]["coveragePercent"], 100.0)
                self.assertTrue(last_res["coverage"]["allPagesClean"])

                # Duplicate upload with skipDuplicates=True skips immediately with alreadyCompleted=True
                dup_meta = urllib.parse.quote(json.dumps({
                    "filename": "CBSE_Physics_9p_Binary.pdf",
                    "board": "CBSE",
                    "examName": "12th CBSE",
                    "subject": "Physics",
                    "skipDuplicates": True,
                }))
                dup_res = _invoke_post(
                    "/api/pyq/job/start",
                    pdf_bytes,
                    {"Content-Type": "application/pdf", "X-Exampoint-Meta": dup_meta},
                )
                self.assertTrue(dup_res.get("alreadyCompleted"))
                self.assertEqual(dup_res.get("batches"), [])

                # Batch promote all clean pending PYQs to verified
                ver_res = _invoke_post(
                    "/api/pyq/verify-all",
                    json.dumps({"examName": "12th CBSE", "subject": "Physics"}).encode("utf-8"),
                    {"Content-Type": "application/json"},
                )
                self.assertGreaterEqual(ver_res.get("verifiedCount", 0), 9)
            finally:
                srv.PYQ_BANK = orig_bank

    def test_19_anti_redundancy_28_questions_not_78_and_side_by_side_api(self):
        import urllib.parse
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        import server as srv

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="pyqSideBySideModal"', html)
        self.assertIn('id="sbsPdfPageContainer"', html)
        self.assertIn('id="sbsQuestionsContainer"', html)

        # Construct 78 noisy extracted items originating from a 28-question paper:
        # 28 real questions + 15 split sub-parts + 10 split OR alternatives + 15 bilingual/batch duplicates + 10 instruction lines = 78 items
        noisy_78 = []
        for qn in range(1, 29):
            noisy_78.append({
                "originalQNo": f"Q{qn}",
                "questionText": f"State and solve physics board problem number {qn} with constant k={qn * 3}.",
                "chapter": "Electrostatics",
                "marks": 2 if qn <= 18 else 3,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": f"Page {min(12, (qn + 2) // 3)}",
            })
        for qn in range(1, 16):
            noisy_78.append({
                "originalQNo": f"Q{qn}(b)",
                "questionText": f"Hence calculate potential difference for subpart (b) of problem {qn}.",
                "chapter": "Electrostatics",
                "marks": 1,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": f"Page {min(12, (qn + 2) // 3)}",
            })
        for qn in range(16, 26):
            noisy_78.append({
                "originalQNo": f"Q{qn} OR",
                "questionText": f"Derive alternate expression for field intensity in choice {qn}.",
                "chapter": "Electrostatics",
                "marks": 3,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": f"Page {min(12, (qn + 2) // 3)}",
            })
        for qn in range(1, 16):
            noisy_78.append({
                "originalQNo": f"Q.{qn}",
                "questionText": f"State and solve physics board problem number {qn} with constant k={qn * 3}.",
                "chapter": "Electrostatics",
                "marks": 2,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": f"Page {min(12, (qn + 2) // 3 + 1)}",
            })
        for b_idx in range(10):
            noisy_78.append({
                "originalQNo": "",
                "questionText": f"General Instructions: Section {'ABCDE'[b_idx % 5]} - All questions are compulsory.",
                "marks": 1,
                "sourcePdf": "CBSE_28Q_Board.pdf",
                "pageRef": "Page 1",
            })
        self.assertEqual(len(noisy_78), 78)

        deduped = pyq_engine._deduplicate_paper_items(noisy_78)
        self.assertEqual(len(deduped), 28)
        q20 = next(q for q in deduped if q["originalQNo"] == "Q20")
        self.assertIn("[OR]", q20["questionText"])

        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "dedup28.db")
            add_res = bank.add_questions(
                noisy_78,
                default_board="CBSE",
                default_exam="12th CBSE",
                default_subject="Physics",
                default_source_pdf="CBSE_28Q_Board.pdf",
            )
            self.assertEqual(add_res["inserted"], 28)
            stored = bank.list_questions(exam_name="12th CBSE", subject="Physics", limit=100)
            self.assertEqual(len(stored), 28)

            # Verify archived PDF page image rendering helper returns PNG bytes
            w = PdfWriter()
            pg = w.add_blank_page(width=595, height=842)
            font_ref = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}))
            pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
            st = DecodedStreamObject()
            st.set_data(b"BT /F1 12 Tf 50 740 Td (Q1. Test archived PDF render) Tj ET")
            pg[NameObject("/Contents")] = w._add_object(st)
            pdf_buf = io.BytesIO()
            w.write(pdf_buf)
            job = bank.start_or_resume_extraction_job(
                filename="CBSE_28Q_Board.pdf",
                raw_bytes=pdf_buf.getvalue(),
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
            )
            self.assertTrue(job["job"]["archivePdfPath"])
            png_bytes = bank.get_archived_pdf_page_image(source_pdf="CBSE_28Q_Board.pdf", page_num=1)
            self.assertIsNotNone(png_bytes)
            self.assertTrue(png_bytes.startswith(b"\x89PNG"))

    def test_20_flagged_diagram_repair_and_one_stop_verify_all(self):
        import json
        from email.message import Message
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        import server as srv

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="pyqFixFlaggedBtn"', html)
        self.assertIn('id="sbsFixFlaggedBtn"', html)
        self.assertIn('id="pyqPdfVaultsContainer"', html)
        self.assertIn('id="pyqAdvancedAnalyticsDrawer"', html)
        self.assertIn("One-Stop Verify All PDF Qs", html)

        w = PdfWriter()
        pg = w.add_blank_page(width=595, height=842)
        font_ref = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")}))
        pg[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})
        st = DecodedStreamObject()
        st.set_data(b"2 w 80 500 220 140 re S BT /F1 12 Tf 50 720 Td (Q14. Find equivalent resistance across A and B. [3 Marks]) Tj ET")
        pg[NameObject("/Contents")] = w._add_object(st)
        pdf_buf = io.BytesIO()
        w.write(pdf_buf)

        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "repair_test.db")
            bank.start_or_resume_extraction_job(
                filename="CBSE_Circuit_Test.pdf",
                raw_bytes=pdf_buf.getvalue(),
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/1",
            )
            add = bank.add_questions(
                [
                    {"originalQNo": "Q1", "questionText": "State Gauss law in electrostatics cleanly.", "marks": 2, "pageRef": "Page 1", "examYear": 2024, "paperSetCode": "55/1/1"},
                    {"originalQNo": "Q14", "questionText": "Find equivalent resistance across A and B.", "marks": 3, "pageRef": "Page 1", "examYear": 2024, "paperSetCode": "55/1/1"},
                    {"originalQNo": "Q19", "questionText": "Draw labelled Wheatstone bridge balanced circuit diagram.", "marks": 3, "pageRef": "Page 1", "examYear": 2024, "paperSetCode": "55/1/1"},
                ],
                default_board="CBSE",
                default_exam="12th CBSE",
                default_subject="Physics",
                default_source_pdf="CBSE_Circuit_Test.pdf",
            )
            q_ids = add["insertedIds"]
            self.assertEqual(len(q_ids), 3)
            # User flags Q14 and Q19 because their diagrams were missing/wrong
            bank.update_question_review(q_ids[1], verification_status="flagged_uncertain", review_reason="Diagram missing")
            bank.update_question_review(q_ids[2], verification_status="flagged_uncertain", review_reason="Diagram incorrect")

            def _mock_repair_llm(rec, page_png, note):
                self.assertIsNotNone(page_png)
                return {
                    "questionText": rec["questionText"] + " (diagram verified)",
                    "diagramBBox": [200, 120, 480, 560],
                    "diagramDescription": f"Repaired circuit diagram for {rec['originalQNo']}",
                    "svgDiagram": "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 120'><rect x='20' y='20' width='200' height='80' fill='none' stroke='#222'/></svg>",
                    "hasDiagramOrTable": True,
                }

            rep = bank.repair_flagged_questions(
                exam_name="12th CBSE",
                subject="Physics",
                source_pdf="CBSE_Circuit_Test.pdf",
                auto_verify=True,
                llm_repair_fn=_mock_repair_llm,
            )
            self.assertEqual(rep["repairedCount"], 2)
            for r in rep["repaired"]:
                self.assertEqual(r["verificationStatus"], "verified")
                self.assertTrue(r["hasDiagramOrTable"])
                self.assertIn("<svg", r["svgDiagram"])

            # Verify remaining clean pending Q1 promotes in one stop
            ver = bank.verify_all_pending(exam_name="12th CBSE", subject="Physics", source_pdf="CBSE_Circuit_Test.pdf")
            self.assertEqual(ver["verifiedCount"], 1)
            all_qs = bank.list_questions(exam_name="12th CBSE", subject="Physics")
            self.assertTrue(all(q["verificationStatus"] == "verified" for q in all_qs))

            # Also verify POST /api/pyq/repair-flagged endpoint handler works cleanly
            orig_bank = srv.PYQ_BANK
            srv.PYQ_BANK = bank
            try:
                bank.update_question_review(q_ids[1], verification_status="flagged_uncertain")
                h = srv.ExampointHandler.__new__(srv.ExampointHandler)
                h.path = "/api/pyq/repair-flagged"
                body_b = json.dumps({"questionIds": [q_ids[1]], "deterministicOnly": True, "autoVerify": True}).encode("utf-8")
                h.rfile = io.BytesIO(body_b)
                h.wfile = io.BytesIO()
                msg = Message()
                msg["Content-Type"] = "application/json"
                msg["Content-Length"] = str(len(body_b))
                h.headers = msg
                cap = {}
                h._send_json = lambda sc, po: cap.update({"status": sc, "body": po})
                h.do_POST()
                self.assertEqual(cap["status"], 200)
                self.assertEqual(cap["body"]["repairedCount"], 1)
                self.assertEqual(cap["body"]["repaired"][0]["verificationStatus"], "verified")
            finally:
                srv.PYQ_BANK = orig_bank

    def test_21_math_fingerprints_latex_escapes_crop_norm_and_pdf_rotation(self) -> None:
        import json
        import struct
        import docx_exporter
        from pypdf import PdfWriter
        from pypdf.generic import ArrayObject, DecodedStreamObject, NameObject, NumberObject

        # 1. Operator-preserving fingerprints never collide on opposite signs/relations
        fp_plus = pyq_engine.compute_fingerprint("Find the line x + y = 5 passing through (1, 4).")
        fp_minus = pyq_engine.compute_fingerprint("Find the line x - y = 5 passing through (1, 4).")
        fp_lt = pyq_engine.compute_fingerprint("Solve the inequality x < 5 for real x.")
        fp_gt = pyq_engine.compute_fingerprint("Solve the inequality x > 5 for real x.")
        self.assertNotEqual(fp_plus, fp_minus)
        self.assertNotEqual(fp_lt, fp_gt)

        # 2. Extended LaTeX JSON escape repair recovers \boldsymbol, \bmatrix, \tfrac, \rangle safely
        raw_json = '{"q": "Find \\boldsymbol{a} \\cdot \\boldsymbol{b} for \\bmatrix{1 & 2} and \\tfrac{1}{2} \\rangle"}'
        fixed_json = docx_exporter.repair_json_latex_escapes(raw_json)
        parsed = json.loads(fixed_json)
        self.assertIn("\\boldsymbol", parsed["q"])
        self.assertIn("\\bmatrix", parsed["q"])
        self.assertIn("\\tfrac", parsed["q"])

        # 3. PDFKit render handles 90-deg rotation and non-zero CropBox + 0..1 / flipped / tiny crops cleanly
        writer = PdfWriter()
        pg = writer.add_blank_page(width=400, height=600)
        st = DecodedStreamObject()
        st.set_data(b"q 0.1 0.2 0.8 rg 70 430 80 60 re f Q")
        pg[NameObject("/Contents")] = writer._add_object(st)
        pg[NameObject("/CropBox")] = ArrayObject([NumberObject(50), NumberObject(50), NumberObject(350), NumberObject(550)])
        pg.rotate(90)
        buf = io.BytesIO()
        writer.write(buf)
        png = pyq_engine.render_pdf_page_png(buf.getvalue(), 1, dpi=144)
        self.assertIsNotNone(png)
        pw, ph = struct.unpack(">II", png[16:24])
        self.assertEqual((pw, ph), (1000, 600))

        # Flipped 0..1 float bbox + small 0.6% height crop must succeed instead of silently dropping
        crop_flipped = pyq_engine.crop_png_normalized(png, [0.42, 0.52, 0.12, 0.18])
        crop_small = pyq_engine.crop_png_normalized(png, [100, 100, 106, 180])
        self.assertIsNotNone(crop_flipped)
        self.assertIsNotNone(crop_small)
        self.assertEqual(crop_flipped[:8], b"\x89PNG\r\n\x1a\n")

    def test_22_real_multipage_pdf_tables_diagrams_sections_and_continuation(self) -> None:
        import json
        from email.message import Message
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
        import server as srv

        # Build a realistic 4-page examination PDF:
        # Page 1: Section A Q1 (diagram + inline MCQ) + Q1(Section B) section restart test
        # Page 2: Section C Q14 with tabular data + secondary OR diagram
        # Page 3: Assertion-Reason + start of Case Study Q36
        # Page 4: Continuation of Case Study Q36 across batch boundary + scanned graphic page (no embedded text)
        w = PdfWriter()
        font_ref = w._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
        )
        res_dict = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})})

        def _add_page(lines_txt: list[str], draw_cmd: bytes = b"") -> None:
            pg = w.add_blank_page(width=595, height=842)
            pg[NameObject("/Resources")] = res_dict
            stream = DecodedStreamObject()
            parts = []
            if draw_cmd:
                parts.append(draw_cmd)
            parts.append(b"BT /F1 11 Tf")
            y = 780
            for ln in lines_txt:
                safe_ln = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
                parts.append(f"1 0 0 1 48 {y} Tm ({safe_ln}) Tj".encode("latin-1", "replace"))
                y -= 18
            parts.append(b"ET")
            stream.set_data(b"\n".join(parts))
            pg[NameObject("/Contents")] = w._add_object(stream)

        _add_page(
            [
                "SECTION A",
                "1. Find equivalent resistance across AB in the circuit shown. [1 Mark]",
                "(A) 2 ohm (B) 4 ohm (C) 6 ohm (D) 8 ohm",
                "SECTION B",
                "1. Show that f(x) = x^2 - 1 is not injective on R. [2 Marks]",
            ],
            draw_cmd=b"q 0 0 0 rg 100 500 180 90 re S Q",
        )
        _add_page(
            [
                "SECTION C",
                "14. Compare dielectric constants k1=2, k2=4 in the table and find net capacitance.",
            ],
            draw_cmd=b"q 0.1 0.1 0.7 rg 90 420 220 110 re f Q",
        )
        _add_page(
            [
                "36. Case Study: A circular coil carries steady current I = 5 A.",
                "(i) State Biot-Savart law in vector form.",
            ]
        )
        # Page 4 intentionally has zero embedded text (scanned image simulation + continuation!)
        _add_page([], draw_cmd=b"q 0.8 0.1 0.1 rg 120 520 150 90 re f Q")

        pdf_buf = io.BytesIO()
        w.write(pdf_buf)
        pdf_bytes = pdf_buf.getvalue()

        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "multipage_upgrade.db")
            insp = bank.inspect_pdf_pages(pdf_bytes)
            self.assertEqual(insp["totalPages"], 4)
            self.assertFalse(insp["pages"][0]["isScanned"])
            self.assertTrue(insp["pages"][3]["isScanned"])

            # Verify deterministic section + horizontal MCQ option parsing on Page 1 text
            det_p1 = pyq_engine.fallback_extract_bilingual_page_text(insp["pages"][0]["text"], "Page 1")
            self.assertEqual(len(det_p1), 2)
            self.assertEqual(det_p1[0]["sectionLabel"], "Section A")
            self.assertEqual(len(det_p1[0]["options"]), 4)
            self.assertEqual(det_p1[1]["sectionLabel"], "Section B")

            job_info = bank.start_or_resume_extraction_job(
                filename="CBSE_Physics_Hybrid_Test.pdf",
                raw_bytes=pdf_bytes,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
                paper_set_code="55/1/1",
                batch_size=3,
            )
            job_id = job_info["job"]["jobId"]

            # Simulate Hybrid Vision extraction across two batches: Pages [1,2,3] then Page [4] (cross-batch continuation + scanned)
            def _mock_llm_batch(page_inputs: list[dict]) -> dict:
                # Digital pages must ALSO carry rendered imageBytes!
                for pi in page_inputs:
                    self.assertIsNotNone(pi.get("imageBytes"), f"Missing imageBytes on Page {pi['pageNumber']}")
                pages_out = []
                for pi in page_inputs:
                    pn = pi["pageNumber"]
                    if pn == 1:
                        pages_out.append({
                            "pageNumber": 1,
                            "questions": [
                                {
                                    "originalQNo": "Q1",
                                    "sectionLabel": "Section A",
                                    "questionText": "Find equivalent resistance across AB in the circuit shown.",
                                    "chapter": "Current Electricity",
                                    "marks": 1,
                                    "questionType": "MCQ",
                                    "options": ["(A) 2 Ω", "(B) 4 Ω", "(C) 6 Ω", "(D) 8 Ω"],
                                    "hasDiagramOrTable": True,
                                    "diagramBBox": [220, 140, 420, 520],
                                    "optionDiagrams": [{"label": "(A)", "bbox": [430, 120, 490, 220]}],
                                    "diagramDescription": "Resistor network AB",
                                    "extractionConfidence": 0.96,
                                },
                                {
                                    "originalQNo": "Q1",
                                    "sectionLabel": "Section B",
                                    "questionText": "Show that f(x) = x^2 - 1 is not injective on R.",
                                    "chapter": "Relations and Functions",
                                    "marks": 2,
                                    "questionType": "Very Short Answer",
                                    "extractionConfidence": 0.95,
                                },
                            ],
                        })
                    elif pn == 2:
                        pages_out.append({
                            "pageNumber": 2,
                            "questions": [{
                                "originalQNo": "Q14",
                                "sectionLabel": "Section C",
                                "questionText": "Compare dielectric slabs using table data and find net capacitance.",
                                "chapter": "Electrostatics",
                                "marks": 3,
                                "questionType": "Short Answer",
                                "tableMarkdown": "| Slab | Dielectric k |\n| --- | --- |\n| S1 | 2 |\n| S2 | 4 |",
                                "hasDiagramOrTable": True,
                                "diagramBBox": [250, 140, 450, 560],
                                "secondaryDiagrams": [{"label": "OR Fig", "bbox": [480, 140, 620, 520], "description": "Series capacitors"}],
                                "extractionConfidence": 0.95,
                            }],
                        })
                    elif pn == 3:
                        pages_out.append({
                            "pageNumber": 3,
                            "questions": [{
                                "originalQNo": "Q36",
                                "sectionLabel": "Section E",
                                "questionText": "Case Study: A circular coil carries steady current I = 5 A.\n(i) State Biot-Savart law.",
                                "chapter": "Moving Charges and Magnetism",
                                "marks": 4,
                                "questionType": "Case Study",
                                "continuesToNextPage": True,
                                "extractionConfidence": 0.94,
                            }],
                        })
                return {"pages": pages_out, "truncated": False}

            def _mock_llm_single(txt, img_bytes, mtype, pref, pnum):
                self.assertIsNotNone(img_bytes)
                self.assertEqual(pnum, 4)
                return {
                    "pages": [{
                        "pageNumber": 4,
                        "questions": [{
                            "originalQNo": "Q36",
                            "sectionLabel": "Section E",
                            "questionText": "(ii) Find magnetic field at the center for R = 10 cm.",
                            "chapter": "Moving Charges and Magnetism",
                            "marks": 4,
                            "questionType": "Case Study",
                            "hasDiagramOrTable": True,
                            "diagramBBox": [220, 180, 410, 520],
                            "continuesFromPreviousPage": True,
                            "extractionConfidence": 0.94,
                        }],
                    }],
                    "truncated": False,
                }

            bank.process_extraction_batch(
                job_id=job_id,
                page_numbers=[1, 2, 3],
                approve_clean=True,
                llm_batch_fn=_mock_llm_batch,
                llm_page_fn=_mock_llm_single,
            )
            b2 = bank.process_extraction_batch(
                job_id=job_id,
                page_numbers=[4],
                approve_clean=True,
                llm_batch_fn=_mock_llm_batch,
                llm_page_fn=_mock_llm_single,
            )

            self.assertEqual(b2["job"]["status"], "completed")
            self.assertEqual(b2["coverage"]["coveragePercent"], 100.0)

            rows = bank.list_questions(exam_name="12th CBSE", subject="Physics", limit=50)
            # Section A Q1 + Section B Q1 + Q14 + merged cross-batch Q36 => exactly 4 unique items!
            self.assertEqual(len(rows), 4)

            q1_a = next(r for r in rows if r["originalQNo"] == "Q1" and r["sectionLabel"] == "Section A")
            self.assertTrue(q1_a["diagramAssetPath"].startswith("source_archives/crops/"))
            self.assertTrue(len(q1_a["optionDiagrams"]) == 1 and q1_a["optionDiagrams"][0].get("assetPath"))

            q14 = next(r for r in rows if r["originalQNo"] == "Q14")
            self.assertIn("| Slab | Dielectric k |", q14["tableMarkdown"])
            self.assertEqual(len(q14["secondaryDiagrams"]), 1)

            q36 = next(r for r in rows if r["originalQNo"] == "Q36")
            self.assertIn("(i) State Biot-Savart law", q36["questionText"])
            self.assertIn("(ii) Find magnetic field", q36["questionText"])
            self.assertIn("Page 3", q36["pageRef"])
            self.assertIn("Page 4", q36["pageRef"])
            self.assertTrue(q36["diagramImage"].startswith("data:image/png;base64,"))

            # Verify GET /api/pyq/asset serves saved crop bytes cleanly and blocks traversal
            self.assertIsNotNone(bank.get_crop_asset_bytes(q1_a["diagramAssetPath"]))
            self.assertIsNone(bank.get_crop_asset_bytes("../server.py"))

            orig_bank = srv.PYQ_BANK
            srv.PYQ_BANK = bank
            try:
                # Confirm preview_document_extraction renders & attaches crops on digital+scanned pages too
                h = srv.ExampointHandler.__new__(srv.ExampointHandler)
                h.path = f"/api/pyq/asset?path={q1_a['diagramAssetPath']}"
                out_headers = []
                out_body = io.BytesIO()
                h.send_response = lambda code: out_headers.append(code)
                h.send_header = lambda k, v: None
                h.end_headers = lambda: None
                h.wfile = out_body
                h.do_GET()
                self.assertEqual(out_headers[0], 200)
                self.assertEqual(out_body.getvalue()[:8], b"\x89PNG\r\n\x1a\n")
            finally:
                srv.PYQ_BANK = orig_bank

    def test_23_cbse_physics_maths_diagram_preservation_fallback_and_math(self) -> None:
        import base64
        import re
        import struct
        import zipfile
        import docx_exporter
        import verifiers
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        # 1. Math notation preservation: negative signs, Unicode minus \u2212, \tfrac/\dfrac, nested fractions, degrees
        s1 = docx_exporter.normalize_math_text(
            r"Charge e = -1.6 \times 10^{-19} C, decay I = I_0 e^{-\lambda t}, C = \tfrac{1}{2}CV^2, angle \theta = 30^{\circ}."
        )
        self.assertIn("-1.6 × 10⁻¹⁹", s1)
        self.assertIn("1/2", s1)
        self.assertIn("30°", s1)
        self.assertNotIn("\\circ", s1)
        s_neg = docx_exporter.normalize_math_text("Evaluate 10^\u22126 and \\dfrac{\\frac{1}{2}x}{x^2 + 1} and \\int_{-1}^{1} x^{-2} dx")
        self.assertIn("10⁻⁶", s_neg)
        self.assertIn("(1/2x)/(x² + 1)", s_neg)
        self.assertIn("x⁻²", s_neg)

        # 2. Build realistic 2-page CBSE Class 12 Physics PDF with vector Wheatstone circuit & colliding/missing diagram tests
        w_phy = PdfWriter()
        fref = w_phy._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
        )
        rdict = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): fref})})

        def _mk_page(writer_obj, lines_list, vec_bytes):
            p = writer_obj.add_blank_page(width=595, height=842)
            p[NameObject("/Resources")] = rdict
            st = DecodedStreamObject()
            cmds = [vec_bytes, b"BT /F1 11 Tf"]
            yy = 780
            for ln in lines_list:
                esc = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
                cmds.append(f"1 0 0 1 50 {yy} Tm ({esc}) Tj".encode("latin-1", "replace"))
                yy -= 18
            cmds.append(b"ET")
            st.set_data(b"\n".join(cmds))
            p[NameObject("/Contents")] = writer_obj._add_object(st)

        # Page 1: wide horizontal circuit box (y bottom=480..580 -> top y_norm ~ 311..430, x=80..480)
        _mk_page(
            w_phy,
            [
                "SECTION A",
                "1. Find the current through the galvanometer G in the Wheatstone circuit shown. [1 Mark]",
                "(A) 0 A  (B) 1 A  (C) 2 A  (D) 4 A",
            ],
            b"q 0 0 0 RG 2 w 90 500 380 80 re S 90 500 m 470 580 l S 280 500 m 280 580 l S Q",
        )
        # Page 2: Q8 (diagram mentioned, missing bbox) + Q9/Q10 (colliding bboxes)
        _mk_page(
            w_phy,
            [
                "8. Trace the path of rays through the prism shown in the figure. [2 Marks]",
                "9. Find equivalent capacitance across XY in the given circuit. [2 Marks]",
                "10. Sketch the V-I characteristic graph shown for a p-n junction diode. [2 Marks]",
            ],
            b"q 0 0 0 RG 2 w 110 610 120 70 re S 110 380 180 90 re S Q",
        )
        p_buf = io.BytesIO()
        w_phy.write(p_buf)
        phy_pdf = p_buf.getvalue()

        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "cbse_phy_math.db")
            job = bank.start_or_resume_extraction_job(
                filename="CBSE_Class12_Physics_2025.pdf",
                raw_bytes=phy_pdf,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
                paper_set_code="55/1/1",
                batch_size=2,
            )

            def _mock_phy_batch(page_inputs: list[dict]) -> dict:
                # Visual pages should render cleanly at high resolution (>= 2000 px wide at 300 DPI or >= 1800)
                return {
                    "truncated": False,
                    "pages": [
                        {
                            "pageNumber": 1,
                            "questions": [
                                {
                                    "originalQNo": "Q1",
                                    "sectionLabel": "Section A",
                                    "questionText": "Find the current through galvanometer G with e = -1.6 \\times 10^{-19} C.",
                                    "chapter": "Current Electricity",
                                    "topic": "Wheatstone Bridge",
                                    "marks": 1,
                                    "questionType": "MCQ",
                                    "options": ["(A) 0 A", "(B) 1 A", "(C) 2 A", "(D) 4 A"],
                                    "hasDiagramOrTable": True,
                                    "diagramBBox": [290, 130, 440, 820],
                                    "svgDiagram": "<svg><rect width='10' height='10'/></svg>",  # must be suppressed when real crop exists!
                                    "diagramDescription": "Wheatstone bridge circuit with terminals",
                                    "extractionConfidence": 0.96,
                                }
                            ],
                        },
                        {
                            "pageNumber": 2,
                            "questions": [
                                {
                                    "originalQNo": "Q8",
                                    "sectionLabel": "Section B",
                                    "questionText": "Trace the path of rays through the prism shown in the figure.",
                                    "chapter": "Ray Optics",
                                    "marks": 2,
                                    "hasDiagramOrTable": True,
                                    "diagramBBox": None,  # Unreliable/missing bbox -> must retain fallback crop & flag!
                                    "extractionConfidence": 0.93,
                                },
                                {
                                    "originalQNo": "Q9",
                                    "sectionLabel": "Section B",
                                    "questionText": "Find equivalent capacitance across XY in the given circuit.",
                                    "chapter": "Electrostatic Potential and Capacitance",
                                    "marks": 2,
                                    "hasDiagramOrTable": True,
                                    "diagramBBox": [420, 160, 580, 520],  # Collides with Q10!
                                    "extractionConfidence": 0.93,
                                },
                                {
                                    "originalQNo": "Q10",
                                    "sectionLabel": "Section B",
                                    "questionText": "Sketch the V-I characteristic graph shown for a p-n junction diode.",
                                    "chapter": "Semiconductor Electronics",
                                    "marks": 2,
                                    "hasDiagramOrTable": True,
                                    "diagramBBox": [425, 165, 585, 525],  # Collides with Q9!
                                    "extractionConfidence": 0.93,
                                },
                            ],
                        },
                    ],
                }

            bank.process_extraction_batch(
                job_id=job["job"]["jobId"],
                page_numbers=[1, 2],
                approve_clean=True,
                llm_batch_fn=_mock_phy_batch,
            )

            rows = bank.list_questions(exam_name="12th CBSE", subject="Physics", limit=20)
            self.assertEqual(len(rows), 4)
            q1 = next(r for r in rows if r["originalQNo"] == "Q1")
            q8 = next(r for r in rows if r["originalQNo"] == "Q8")
            q9 = next(r for r in rows if r["originalQNo"] == "Q9")
            q10 = next(r for r in rows if r["originalQNo"] == "Q10")

            # Q1: original diagram crop preserved, AI svgDiagram suppressed, negative exponent preserved
            self.assertTrue(q1["diagramImage"].startswith("data:image/png;base64,"))
            self.assertEqual(q1["svgDiagram"], "")
            self.assertIn("-1.6 × 10⁻¹⁹", q1["questionText"])

            # Q8: missing bbox retained original page crop AND flagged
            self.assertTrue(q8["diagramImage"].startswith("data:image/png;base64,"))
            self.assertEqual(q8["verificationStatus"], "flagged_uncertain")
            self.assertIn("retained original page crop", q8["reviewReason"].lower())

            # Q9 & Q10: colliding same-page bboxes detected and flagged
            self.assertEqual(q9["verificationStatus"], "flagged_uncertain")
            self.assertEqual(q10["verificationStatus"], "flagged_uncertain")
            self.assertIn("colliding diagram", q9["reviewReason"].lower())

            # 3. Verified PYQ original diagram crop links automatically onto generated sample paper & exports proportionally in DOCX
            sample_paper = {
                "paperTitle": "CBSE Class 12 Physics Sample Paper",
                "exam": "12th CBSE",
                "subject": "Physics",
                "qpCode": "55/1/A",
                "durationMinutes": 180,
                "maxMarks": 70,
                "sections": [
                    {
                        "sectionName": "Section A",
                        "questions": [
                            {
                                "number": 1,
                                "type": "MCQ",
                                "marks": 1,
                                "chapter": "Current Electricity",
                                "topic": "Wheatstone Bridge",
                                "questionText": "Find the current through galvanometer G with e = -1.6 × 10⁻¹⁹ C.",
                                "options": ["(A) 0 A", "(B) 1 A", "(C) 2 A", "(D) 4 A"],
                                "correctAnswer": "(A) 0 A",
                                "stepByStepSolution": "Balanced Wheatstone bridge gives I_G = 0 A.",
                                "svgDiagram": "<svg><line x1='0' y1='0' x2='10' y2='10'/></svg>",
                            }
                        ],
                    }
                ],
            }
            audit_res = verifiers.audit_and_score_paper_quality(sample_paper, pyq_bank=bank, is_board_standard=False)
            q_sample = sample_paper["sections"][0]["questions"][0]
            self.assertEqual(audit_res["verificationStats"]["verifiedPyqBankMatches"], 1)
            # Original diagram crop attached cleanly & AI SVG cleared
            self.assertTrue(q_sample["diagramImage"].startswith("data:image/png;base64,"))
            self.assertEqual(q_sample["svgDiagram"], "")

            docx_bytes = docx_exporter.build_papers_docx_bytes([sample_paper], include_solutions=True)
            with zipfile.ZipFile(io.BytesIO(docx_bytes), "r") as zf:
                names = zf.namelist()
                self.assertIn("word/media/image1.png", names)
                img_b = zf.read("word/media/image1.png")
                px_w, px_h = struct.unpack(">II", img_b[16:24])
                doc_xml = zf.read("word/document.xml").decode("utf-8")
                m_ext = re.search(r'<wp:extent cx="(\d+)" cy="(\d+)"/>', doc_xml)
                self.assertIsNotNone(m_ext)
                cx, cy = int(m_ext.group(1)), int(m_ext.group(2))
                # Word EMU aspect ratio must match PNG pixel aspect ratio closely (no squashing!)
                self.assertAlmostEqual(cx / cy, px_w / px_h, delta=0.05)

        # 4. Verify frontend math HTML formatter & proportional CSS aspect-ratio locks exist
        app_js_src = (ROOT_DIR / "app.js").read_text(encoding="utf-8")
        css_src = (ROOT_DIR / "styles.css").read_text(encoding="utf-8")
        self.assertIn("function formatMathHtml(", app_js_src)
        self.assertIn("width: auto !important;", css_src)
        self.assertIn("height: auto !important;", css_src)

        # 5. CBSE Class 12 Mathematics PDF test: bounded-area graph + LPP table + negative integral limits & vector notation
        w_math = PdfWriter()
        mfref = w_math._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
        )
        mrdict = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): mfref})})
        _mk_page(
            w_math,
            [
                "SECTION D",
                "33. Find the area bounded by y^2 = 4x and x = 3 shown in the graph. [5 Marks]",
                "34. Solve the LPP graphically using the feasible corner-point table. [5 Marks]",
            ],
            b"q 0 0 0 RG 1.8 w 100 450 m 340 450 l S 120 420 m 120 620 l S 120 450 220 120 re S Q",
        )
        m_buf = io.BytesIO()
        w_math.write(m_buf)
        with tempfile.TemporaryDirectory() as tmpmath:
            mbank = pyq_engine.PyqBank(Path(tmpmath) / "cbse_math.db")
            mjob = mbank.start_or_resume_extraction_job(
                filename="CBSE_Class12_Maths_2025.pdf",
                raw_bytes=m_buf.getvalue(),
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2025,
                paper_set_code="65/1/1",
                batch_size=2,
            )

            def _mock_math_batch(page_inputs: list[dict]) -> dict:
                return {
                    "truncated": False,
                    "pages": [
                        {
                            "pageNumber": 1,
                            "questions": [
                                {
                                    "originalQNo": "Q33",
                                    "sectionLabel": "Section D",
                                    "questionText": "Evaluate \\int_{-1}^{3} f^{-1}(x) dx and \\overrightarrow{AB} bounded as shown in the graph.",
                                    "chapter": "Applications of Integrals",
                                    "marks": 5,
                                    "hasDiagramOrTable": True,
                                    "diagramBBox": [220, 150, 480, 620],
                                    "diagramDescription": "Parabola y^2 = 4x shaded region from x=0 to x=3",
                                    "extractionConfidence": 0.96,
                                },
                                {
                                    "originalQNo": "Q34",
                                    "sectionLabel": "Section D",
                                    "questionText": "Solve the LPP Z = 3x - 4y using the feasible corner-point table.",
                                    "chapter": "Linear Programming",
                                    "marks": 5,
                                    "tableMarkdown": "| Corner Point | Z = 3x - 4y |\n| --- | --- |\n| (0, 0) | 0 |\n| (5, 0) | 15 |",
                                    "hasDiagramOrTable": True,
                                    "extractionConfidence": 0.95,
                                },
                            ],
                        }
                    ],
                }

            mbank.process_extraction_batch(
                job_id=mjob["job"]["jobId"],
                page_numbers=[1],
                approve_clean=True,
                llm_batch_fn=_mock_math_batch,
            )
            mrows = mbank.list_questions(exam_name="12th CBSE", subject="Mathematics", limit=20)
            self.assertEqual(len(mrows), 2)
            mq33 = next(r for r in mrows if r["originalQNo"] == "Q33")
            mq34 = next(r for r in mrows if r["originalQNo"] == "Q34")
            self.assertIn("f⁻¹(x)", mq33["questionText"])
            self.assertIn("AB⃗", mq33["questionText"])
            self.assertTrue(mq33["diagramImage"].startswith("data:image/png;base64,"))
            self.assertEqual(mq33["verificationStatus"], "verified")
            self.assertIn("| Corner Point | Z = 3x - 4y |", mq34["tableMarkdown"])
            self.assertEqual(mq34["verificationStatus"], "verified")

            # Verify DOCX export handles BOTH JPEG data URLs and Markdown tables cleanly
            math_paper = {
                "paperTitle": "CBSE Class 12 Maths Practice Paper",
                "exam": "12th CBSE",
                "subject": "Mathematics",
                "qpCode": "65/1/A",
                "durationMinutes": 180,
                "maxMarks": 80,
                "sections": [
                    {
                        "sectionName": "Section D",
                        "questions": [
                            {
                                "number": 33,
                                "type": "Long Answer",
                                "marks": 5,
                                "chapter": "Applications of Integrals",
                                "questionText": mq33["questionText"],
                                "diagramImage": mq33["diagramImage"],
                                "correctAnswer": "8 sq. units",
                                "stepByStepSolution": "Area = 2 ∫ 2√x dx.",
                            },
                            {
                                "number": 34,
                                "type": "Long Answer",
                                "marks": 5,
                                "chapter": "Linear Programming",
                                "questionText": mq34["questionText"],
                                "tableMarkdown": mq34["tableMarkdown"],
                                "correctAnswer": "Max Z = 15 at (5, 0)",
                                "stepByStepSolution": "Evaluate Z at corner points.",
                            },
                        ],
                    }
                ],
            }
            mdocx = docx_exporter.build_papers_docx_bytes([math_paper], include_solutions=True)
            with zipfile.ZipFile(io.BytesIO(mdocx), "r") as zf:
                mxml = zf.read("word/document.xml").decode("utf-8")
                self.assertIn("word/media/image1.png", zf.namelist())
                self.assertIn("Corner Point", mxml)

    def test_24_independent_pdf_verifier_all_11_checks_retries_and_history(self) -> None:
        import json
        from email.message import Message
        import pdf_verifier
        import server as srv
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        # Build a realistic 4-page CBSE examination PDF containing Physics & Maths content + figures
        w = PdfWriter()
        fref = w._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
        )
        rdict = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): fref})})

        def _add_p(lines_in: list[str], vec: bytes = b"") -> None:
            pg = w.add_blank_page(width=595, height=842)
            pg[NameObject("/Resources")] = rdict
            st = DecodedStreamObject()
            parts = [vec] if vec else []
            parts.append(b"BT /F1 11 Tf")
            yy = 780
            for ln in lines_in:
                esc = ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
                parts.append(f"1 0 0 1 48 {yy} Tm ({esc}) Tj".encode("latin-1", "replace"))
                yy -= 18
            parts.append(b"ET")
            st.set_data(b"\n".join(parts))
            pg[NameObject("/Contents")] = w._add_object(st)

        # Page 1: Q1 (clean MCQ + unit + symbol + equation) + Q2 (printed on PDF, will be omitted to test missing question)
        _add_p([
            "SECTION A",
            "1. A capacitor of 4 uF is charged to 200 V. Find stored energy for x + 2 = 6. [1 Mark]",
            "(A) 0.08 J  (B) 0.16 J  (C) 0.04 J  (D) 0.32 J",
            "2. State Gauss law in electrostatics for closed surface integral. [1 Mark]",
        ])
        # Page 2: Q3 (circuit figure + subpart (i) & (ii) + table) + Q4 (another figure to collide with)
        _add_p(
            [
                "SECTION B",
                "3. In the given circuit find equivalent resistance. [3 Marks]",
                "(i) Find current in 5 ohm resistor. (ii) Find potential difference across battery.",
                "Refer to the following table of resistor tolerances.",
                "4. Draw the V-I graph shown for a solar cell. [2 Marks]",
            ],
            vec=b"q 0 0 0 RG 2 w 80 560 220 80 re S 80 340 180 70 re S Q",
        )
        # Page 3: Scanned image-only page (no embedded text) -> tests Uncertain status
        _add_p([], vec=b"q 0 0 0 RG 2 w 100 500 200 90 re S Q")
        # Page 4: Clean Math problem for page ordering
        _add_p([
            "5. Evaluate integral of sin(x) from 0 to pi/2. [2 Marks]",
        ])
        pbuf = io.BytesIO()
        w.write(pbuf)
        pdf_bytes = pbuf.getvalue()

        with tempfile.TemporaryDirectory() as tmpdir:
            bank = pyq_engine.PyqBank(Path(tmpdir) / "verif_engine.db")
            # Archive PDF via job start
            bank.start_or_resume_extraction_job(
                filename="CBSE_Verify_Audit_2025.pdf",
                raw_bytes=pdf_bytes,
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2025,
                paper_set_code="55/2/1",
            )

            # Seed deliberately flawed extracted records alongside clean Q1 and scanned Q99
            bad_items = [
                # Q1: deliberately broken numerical value (400 instead of 200), wrong unit (F instead of uF), wrong equation (x-2=6), missing option (D) -> recoverable on retry!
                {
                    "originalQNo": "Q1",
                    "sectionLabel": "Section A",
                    "questionText": "A capacitor of 4 F is charged to 400 V. Find stored energy for x - 2 = 6",
                    "questionType": "MCQ",
                    "options": ["(A) 0.08 J", "(B) 0.16 J", "(C) 0.04 J"],
                    "marks": 1,
                    "pageNumber": 1,
                    "pageRef": "Page 1",
                    "extractionConfidence": 0.99,  # extractor falsely confident!
                },
                # Q3: missing subpart (ii), truncated tail, missing diagram, missing table, colliding bbox with Q4!
                {
                    "originalQNo": "Q3",
                    "sectionLabel": "Section B",
                    "questionText": "In the given circuit find equivalent resistance.\n(i) Find current in 5 ohm resistor and",
                    "marks": 3,
                    "pageNumber": 2,
                    "pageRef": "Page 2",
                    "hasDiagramOrTable": True,
                    "diagramBBox": [500, 120, 620, 440],
                },
                # Q4: colliding bbox with Q3 + unresolved bad crop
                {
                    "originalQNo": "Q4",
                    "sectionLabel": "Section B",
                    "questionText": "Draw the V-I graph shown for a solar cell.",
                    "marks": 2,
                    "pageNumber": 2,
                    "pageRef": "Page 2",
                    "hasDiagramOrTable": True,
                    "diagramBBox": [505, 125, 625, 445],
                },
                # Q6 (scanned page 3): clean text claim with zero embedded text & no independent OCR -> Uncertain
                {
                    "originalQNo": "Q6",
                    "sectionLabel": "Section C",
                    "questionText": "Explain principle of a moving coil galvanometer.",
                    "marks": 3,
                    "pageNumber": 3,
                    "pageRef": "Page 3",
                },
                # Q5 (page 4): out-of-order after Q6!
                {
                    "originalQNo": "Q5",
                    "sectionLabel": "Section C",
                    "questionText": "Evaluate integral of sin(x) from 0 to pi/2.",
                    "marks": 2,
                    "pageNumber": 4,
                    "pageRef": "Page 4",
                },
            ]
            bank.add_questions(
                [{**it, "examYear": 2025} for it in bad_items],
                default_board="CBSE",
                default_exam="12th CBSE",
                default_subject="Physics",
                default_source_pdf="CBSE_Verify_Audit_2025.pdf",
                auto_verify_clean=True,  # Even though extraction auto-approved, separate verifier must catch everything!
            )

            verifier = pdf_verifier.PdfVerificationEngine(bank)

            # A. First verify max_retries=0 exposes "Needs reprocessing" accurately + catches missing Q2 & out-of-order Q5
            dry_run = verifier.verify_pdf_extraction(
                source_pdf="CBSE_Verify_Audit_2025.pdf",
                exam_name="12th CBSE",
                subject="Physics",
                max_retries=0,
            )
            self.assertGreaterEqual(dry_run["statusCounts"][pdf_verifier.VERIFY_STATUS_NEEDS_REPROCESS], 2)
            self.assertEqual(dry_run["statusCounts"][pdf_verifier.VERIFY_STATUS_UNCERTAIN], 1)
            self.assertGreaterEqual(dry_run["statusCounts"][pdf_verifier.VERIFY_STATUS_FAILED], 1)
            self.assertTrue(any(m["originalQNo"] == "Q2" for m in dry_run["missingQuestionsInPdf"]))
            self.assertTrue(any("Out-of-order numbering" in n["message"] for n in dry_run["numberingAndPageOrderIssues"]))

            # B. Run reprocessing with retries=2:
            #    - Attempt 1 on Q1 returns unsupported bogus mutation (wrong value 999) -> MUST BE REJECTED & logged
            #    - Attempt 2 on Q1 returns exact source-backed text + 4 options -> MUST BE APPLIED & become "Verified"
            #    - Q3 remains unfixed -> must end in "Failed verification" (never silently accepted!)
            q1_attempts = {"n": 0}

            def _targeted_reprocess(rec, page_png, reg_png, reg_text, issues, attempt):
                self.assertIsNotNone(page_png)
                if rec["originalQNo"] == "Q1":
                    q1_attempts["n"] += 1
                    if attempt == 1:
                        # Unsupported hallucinated mutation: 999 instead of 200 -> must be rejected!
                        return {
                            "questionText": "A capacitor of 4 μF is charged to 999 V. Find stored energy for x + 2 = 6.",
                            "options": ["(A) 0.08 J", "(B) 0.16 J", "(C) 0.04 J", "(D) 0.32 J"],
                            "evidenceSupported": True,
                        }
                    return {
                        "questionText": "A capacitor of 4 μF is charged to 200 V. Find stored energy for x + 2 = 6.",
                        "options": ["(A) 0.08 J", "(B) 0.16 J", "(C) 0.04 J", "(D) 0.32 J"],
                        "evidenceSupported": True,
                    }
                return {}

            full_run = verifier.verify_pdf_extraction(
                source_pdf="CBSE_Verify_Audit_2025.pdf",
                exam_name="12th CBSE",
                subject="Physics",
                max_retries=2,
                reprocess_region_fn=_targeted_reprocess,
            )

            self.assertEqual(full_run["statusCounts"][pdf_verifier.VERIFY_STATUS_VERIFIED], 1)
            self.assertEqual(full_run["statusCounts"][pdf_verifier.VERIFY_STATUS_UNCERTAIN], 1)
            self.assertGreaterEqual(full_run["statusCounts"][pdf_verifier.VERIFY_STATUS_FAILED], 2)
            self.assertGreaterEqual(full_run["correctionsApplied"], 1)
            self.assertGreaterEqual(full_run["correctionsRejected"], 1)
            self.assertFalse(full_run["allQuestionsVerified"])

            # Verify persisted SQLite state + correction history on Q1 and Q3
            stored = bank.list_questions(exam_name="12th CBSE", subject="Physics", limit=20)
            q1_s = next(x for x in stored if x["originalQNo"] == "Q1")
            q3_s = next(x for x in stored if x["originalQNo"] == "Q3")
            q6_s = next(x for x in stored if x["originalQNo"] == "Q6")

            self.assertEqual(q1_s["autoVerifyStatus"], "Verified")
            self.assertEqual(q1_s["verificationStatus"], "verified")
            self.assertEqual(len(q1_s["options"]), 4)
            self.assertIn("200", q1_s["questionText"])
            self.assertEqual(q1_s["verifyAttempts"], 2)
            self.assertEqual(q1_s["correctionHistory"][0]["actionTaken"], "rejected_unsupported_or_insufficient_correction")
            self.assertEqual(q1_s["correctionHistory"][1]["actionTaken"], "applied_evidence_backed_correction")

            self.assertEqual(q3_s["autoVerifyStatus"], "Failed verification")
            self.assertEqual(q3_s["verificationStatus"], "flagged_uncertain")
            self.assertTrue(q3_s["needsManualReview"])

            self.assertEqual(q6_s["autoVerifyStatus"], "Uncertain")
            self.assertEqual(q6_s["verificationStatus"], "flagged_uncertain")

            # Verify POST /api/pyq/verify-pdf HTTP handler end-to-end
            orig_bank = srv.PYQ_BANK
            srv.PYQ_BANK = bank
            try:
                h = srv.ExampointHandler.__new__(srv.ExampointHandler)
                h.path = "/api/pyq/verify-pdf"
                req_b = json.dumps({
                    "sourcePdf": "CBSE_Verify_Audit_2025.pdf",
                    "examName": "12th CBSE",
                    "subject": "Physics",
                    "maxRetries": 1,
                    "deterministicOnly": True,
                }).encode("utf-8")
                h.rfile = io.BytesIO(req_b)
                h.wfile = io.BytesIO()
                msg = Message()
                msg["Content-Type"] = "application/json"
                msg["Content-Length"] = str(len(req_b))
                h.headers = msg
                cap = {}
                h._send_json = lambda sc, po: cap.update({"status": sc, "body": po})
                h.do_POST()
                self.assertEqual(cap["status"], 200)
                self.assertEqual(cap["body"]["report"]["sourcePdf"], "CBSE_Verify_Audit_2025.pdf")
                self.assertEqual(cap["body"]["report"]["statusCounts"]["Verified"], 1)
            finally:
                srv.PYQ_BANK = orig_bank

    def test_25_continuous_side_by_side_review_ui_features(self) -> None:
        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        css = (ROOT_DIR / "styles.css").read_text(encoding="utf-8")
        js = (ROOT_DIR / "app.js").read_text(encoding="utf-8")

        for eid in (
            'id="sbsZoomOutBtn"',
            'id="sbsZoomInBtn"',
            'id="sbsZoomResetBtn"',
            'id="sbsSyncScrollToggle"',
            'id="sbsNextErrorBtn"',
            'id="sbsAutoVerifyPdfBtn"',
            'id="diagramLightboxCaption"',
            '<option value="all">',
        ):
            self.assertIn(eid, html)

        for cls in (
            ".sbs-page-sheet",
            ".sbs-bbox-overlay",
            ".sbs-right-page-anchor",
            ".sbs-q-content-grid.has-side-diagram",
            ".sbs-q-card.is-error",
            ".sbs-q-card.is-active",
        ):
            self.assertIn(cls, css)

        for fn in (
            "function updateSbsZoom(",
            "function highlightSbsPair(",
            "function scrollSbsToPage(",
            "async function jumpToNextSbsError(",
            "function buildAutoVerifyBadgeHtml(",
            "function buildCorrectionHistoryHtml(",
        ):
            self.assertIn(fn, js)

    def test_26_source_traceability_and_document_authenticity(self) -> None:
        import io
        import json
        import tempfile
        from email.message import Message
        from pypdf import PdfWriter
        import pyq_engine
        import server

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        js = (ROOT_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="pyqOfficialUrlInput"', html)
        self.assertIn("function buildDocAuthenticityBadgeHtml(", js)
        self.assertIn("async function updateDocumentAuthenticity(", js)
        self.assertIn("Original Raw Extraction", js)

        buf = io.BytesIO()
        w = PdfWriter()
        w.add_blank_page(width=595, height=842)
        w.write(buf)
        pdf_bytes = buf.getvalue()

        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "trace_test.db")

            # 1. Text/unarchived main-board upload -> "Unverified" (never claims Officially verified)
            unarch = bank.commit_reviewed_questions(
                questions=[
                    {
                        "originalQNo": "Q1",
                        "questionText": "Verify whether R = {(a, b) : a <= b} on R is transitive.",
                        "chapter": "Relations and Functions",
                        "topic": "Equivalence Relations",
                        "marks": 2,
                        "examYear": 2022,
                        "paperSetCode": "65/2/1",
                        "pageNumber": 1,
                    }
                ],
                filename="text_only_2022.txt",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2022,
                paper_set_code="65/2/1",
                explicit_authenticity_status="Officially verified",  # must be refused without archive + proof
            )
            self.assertEqual(unarch["authenticityStatus"], pyq_engine.AUTH_UNVERIFIED)

            # 2. Archived main-board PDF inside 15-yr window with no official URL -> "Source verified, official status unconfirmed"
            crop_rel = bank.save_diagram_crop_asset(b"\x89PNG\r\n\x1a\nfake", "CBSE_Math_2024_65_1_2.pdf", 1, "Q3")
            main_res = bank.commit_reviewed_questions(
                questions=[
                    {
                        "originalQNo": "Q3",
                        "questionText": "Find the area bounded by the curve y = x^2 and line y = 4.",
                        "chapter": "Applications of Integrals",
                        "topic": "Area Under Simple Curves",
                        "marks": 5,
                        "examYear": 2024,
                        "paperSetCode": "65/1/2",
                        "pageNumber": 1,
                        "sourceBBox": [110, 60, 420, 940],
                        "diagramBBox": [200, 120, 390, 540],
                        "diagramAssetPath": crop_rel,
                        "diagramDescription": "Parabola y = x^2 intersected by horizontal line y = 4",
                        "hasDiagramOrTable": True,
                    }
                ],
                filename="CBSE_Math_2024_65_1_2.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2024,
                paper_set_code="65/1/2",
                raw_bytes=pdf_bytes,
            )
            self.assertEqual(main_res["authenticityStatus"], pyq_engine.AUTH_SOURCE_VERIFIED_UNCONFIRMED)
            self.assertEqual(main_res["paperCode"], "65/1")
            self.assertEqual(main_res["setNumber"], "2")

            # Verify all 12+ traceability fields & immutable rawExtractedText vs corrected questionText
            q_id = main_res["insertedIds"][0]
            bank.update_question_review(
                q_id,
                verification_status="verified",
                question_text="Find the area bounded by the parabola y = x^2 and the line y = 4.",
            )
            trace = bank.get_question_traceability(q_id)
            self.assertIsNotNone(trace)
            assert trace is not None
            self.assertEqual(trace["sourcePdf"], "CBSE_Math_2024_65_1_2.pdf")
            self.assertEqual(trace["examYear"], 2024)
            self.assertEqual(trace["subject"], "Mathematics")
            self.assertEqual(trace["paperCode"], "65/1")
            self.assertEqual(trace["setNumber"], "2")
            self.assertEqual(trace["pageNumber"], 1)
            self.assertEqual(trace["originalQNo"], "Q3")
            self.assertEqual(trace["marks"], 5.0)
            self.assertEqual(trace["chapter"], "Applications of Integrals")
            self.assertEqual(trace["topic"], "Area Under Simple Curves")
            self.assertEqual(trace["sourceBBox"], [110, 60, 420, 940])
            self.assertEqual(trace["diagramReference"]["diagramAssetPath"], crop_rel)
            self.assertEqual(trace["verificationStatus"], "verified")
            self.assertEqual(trace["docAuthenticityStatus"], pyq_engine.AUTH_SOURCE_VERIFIED_UNCONFIRMED)
            self.assertTrue(trace["wasTextCorrected"])
            self.assertEqual(trace["rawExtractedText"], "Find the area bounded by the curve y = x² and line y = 4.")
            self.assertNotEqual(trace["rawExtractedText"], trace["questionText"])
            self.assertTrue(trace["sourceDocument"]["archiveIntact"])

            # 3. Attempting official verification with non-official URL MUST be denied; cbseacademic.nic.in MUST succeed
            deny = bank.update_document_authenticity(
                source_pdf="CBSE_Math_2024_65_1_2.pdf",
                exam_name="12th CBSE",
                subject="Mathematics",
                official_source_url="https://random-coaching-blog.example/2024.pdf",
                requested_status=pyq_engine.AUTH_OFFICIALLY_VERIFIED,
            )
            self.assertTrue(deny["deniedOfficialPromotion"])
            self.assertEqual(deny["authenticityStatus"], pyq_engine.AUTH_SOURCE_VERIFIED_UNCONFIRMED)

            allow = bank.update_document_authenticity(
                source_pdf="CBSE_Math_2024_65_1_2.pdf",
                exam_name="12th CBSE",
                subject="Mathematics",
                official_source_url="https://cbseacademic.nic.in/web_material/QP/2024/Math_65_1_2.pdf",
                requested_status=pyq_engine.AUTH_OFFICIALLY_VERIFIED,
            )
            self.assertFalse(allow["deniedOfficialPromotion"])
            self.assertEqual(allow["authenticityStatus"], pyq_engine.AUTH_OFFICIALLY_VERIFIED)

            # 4. Excluded categories (Sample, Compartment, Supplementary, Coaching) & out-of-window papers excluded
            for bad_name in (
                "CBSE_SQP_2025.pdf",
                "CBSE_Compartment_2023.pdf",
                "CBSE_Supplementary_2023.pdf",
                "Allen_Coaching_Model_2024.pdf",
            ):
                bad_res = bank.commit_reviewed_questions(
                    questions=[{"originalQNo": "Q9", "questionText": f"Excluded check from {bad_name}", "chapter": "Matrices", "marks": 3, "examYear": 2024, "paperSetCode": "65/3/1"}],
                    filename=bad_name,
                    board="CBSE",
                    exam_name="12th CBSE",
                    subject="Mathematics",
                    exam_year=2024,
                    raw_bytes=pdf_bytes,
                )
                self.assertEqual(bad_res["authenticityStatus"], pyq_engine.AUTH_REJECTED)
                self.assertTrue(bad_res["excludedFromMainFrequency"])

            old_res = bank.commit_reviewed_questions(
                questions=[{"originalQNo": "Q2", "questionText": "Evaluate integral x^3 dx.", "chapter": "Integrals", "marks": 2, "examYear": 2005, "paperSetCode": "65/1/1"}],
                filename="CBSE_Math_2005_Main.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Mathematics",
                exam_year=2005,
                paper_set_code="65/1/1",
                raw_bytes=pdf_bytes,
            )
            self.assertEqual(old_res["authenticityStatus"], pyq_engine.AUTH_UNVERIFIED)

            ev = bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics", window_years=15, end_year=2026)
            self.assertEqual(ev["windowInfo"]["excludedNonBoardCount"], 4)
            self.assertEqual(ev["windowInfo"]["outOfWindowCount"], 1)
            self.assertIn("CBSE_SQP_2025.pdf", ev["windowInfo"]["excludedNonBoardDocuments"])
            self.assertEqual(ev["authenticityBreakdown"][pyq_engine.AUTH_REJECTED], 4)
            self.assertEqual(ev["authenticityBreakdown"][pyq_engine.AUTH_OFFICIALLY_VERIFIED], 1)

            # 5. Server HTTP handler checks (/api/pyq/source-documents, /api/pyq/question-traceability, /api/pyq/document-authenticity)
            prev_bank = server.PYQ_BANK
            server.PYQ_BANK = bank
            try:
                h = server.ExampointHandler.__new__(server.ExampointHandler)
                cap = {}
                h._send_json = lambda sc, po: cap.update({"status": sc, "body": po})

                h.path = "/api/pyq/source-documents?exam=12th%20CBSE&subject=Mathematics"
                h.do_GET()
                self.assertEqual(cap["status"], 200)
                self.assertEqual(len(cap["body"]["sourceDocuments"]), 7)
                self.assertEqual(cap["body"]["authenticityStatuses"], list(pyq_engine.VALID_DOC_AUTH_STATUSES))

                h.path = f"/api/pyq/question-traceability?id={q_id}"
                h.do_GET()
                self.assertEqual(cap["status"], 200)
                self.assertEqual(cap["body"]["traceability"]["paperCode"], "65/1")
                self.assertEqual(cap["body"]["traceability"]["docAuthenticityStatus"], pyq_engine.AUTH_OFFICIALLY_VERIFIED)

                h.path = "/api/pyq/document-authenticity"
                body_b = json.dumps({"sourcePdf": "CBSE_Math_2024_65_1_2.pdf", "examName": "12th CBSE", "subject": "Mathematics", "requestedStatus": "Rejected"}).encode("utf-8")
                h.rfile = io.BytesIO(body_b)
                h.wfile = io.BytesIO()
                msg = Message()
                msg["Content-Type"] = "application/json"
                msg["Content-Length"] = str(len(body_b))
                h.headers = msg
                h.do_POST()
                self.assertEqual(cap["status"], 200)
                self.assertEqual(cap["body"]["authenticityStatus"], pyq_engine.AUTH_REJECTED)
                self.assertEqual(cap["body"]["evidence"]["verifiedQuestionCount"], 1)
            finally:
                server.PYQ_BANK = prev_bank

    def test_27_three_category_repetition_embeddings_multiset_and_no_false_merges(self) -> None:
        import tempfile
        import pyq_engine

        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "rep_engine_test.db")

            # Case 1: Exact repetition across 2 sets in SAME year (2024 Sets 1 & 2) + 1 set in DIFFERENT year (2021)
            bank.commit_reviewed_questions(
                questions=[
                    {
                        "originalQNo": "Q12",
                        "questionText": "State Gauss's law in electrostatics and use it to derive electric field due to an infinitely long straight uniformly charged wire.",
                        "chapter": "Electric Charges and Fields",
                        "topic": "Gauss Law",
                        "marks": 3,
                        "questionType": "Long Answer",
                        "examYear": 2024,
                        "paperSetCode": "55/1/1",
                        "pageNumber": 3,
                        "pageRef": "Page 3",
                    },
                    {
                        "originalQNo": "Q14",
                        "questionText": "State Gauss's law in electrostatics and use it to derive electric field due to an infinitely long straight uniformly charged wire.",
                        "chapter": "Electric Charges and Fields",
                        "topic": "Gauss Law",
                        "marks": 3,
                        "questionType": "Long Answer",
                        "examYear": 2024,
                        "paperSetCode": "55/1/2",
                        "pageNumber": 4,
                        "pageRef": "Page 4",
                    },
                ],
                filename="CBSE_Physics_2024_AllSets.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/1",
            )
            bank.commit_reviewed_questions(
                questions=[
                    {
                        "originalQNo": "Q19",
                        "questionText": "State Gauss's law in electrostatics and apply it to derive the electric field due to an infinitely long straight uniformly charged wire.",
                        "chapter": "Electric Charges and Fields",
                        "topic": "Gauss Law",
                        "marks": 3,
                        "questionType": "Long Answer",
                        "examYear": 2021,
                        "paperSetCode": "55/2/1",
                        "pageNumber": 5,
                        "pageRef": "Page 5",
                    },
                    # Case 2: Conceptual repetition (same Gauss flux concept, different cube geometry & scenario)
                    {
                        "originalQNo": "Q22",
                        "questionText": "Apply Gauss theorem to calculate outward electric flux through a closed cube enclosing dipole charges.",
                        "chapter": "Electric Charges and Fields",
                        "topic": "Gauss Law",
                        "marks": 3,
                        "questionType": "Short Answer",
                        "examYear": 2023,
                        "paperSetCode": "55/3/3",
                        "pageNumber": 6,
                        "pageRef": "Page 6",
                    },
                ],
                filename="CBSE_Physics_2021_2023.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2021,
                paper_set_code="55/2/1",
            )

            # Case 3: Anti-merge / conflict guards
            # 3a: Series (4 uF, 6 uF) vs Parallel (3 uF, 9 uF) -> Conceptual ONLY, NEVER Exact
            cap_res = bank.commit_reviewed_questions(
                questions=[
                    {
                        "originalQNo": "Q7",
                        "questionText": "Obtain the expression for equivalent capacitance of two capacitors of 4 uF and 6 uF connected in series.",
                        "chapter": "Electrostatic Potential and Capacitance",
                        "topic": "Capacitor Grouping",
                        "marks": 2,
                        "questionType": "Short Answer",
                        "examYear": 2024,
                        "paperSetCode": "55/1/3",
                        "pageNumber": 2,
                    },
                    {
                        "originalQNo": "Q8",
                        "questionText": "Obtain the expression for equivalent capacitance of two capacitors of 3 uF and 9 uF connected in parallel.",
                        "chapter": "Electrostatic Potential and Capacitance",
                        "topic": "Capacitor Grouping",
                        "marks": 2,
                        "questionType": "Short Answer",
                        "examYear": 2022,
                        "paperSetCode": "55/4/1",
                        "pageNumber": 3,
                    },
                    # 3b: Same chapter & topic ("Current Electricity"), completely unrelated concepts -> MUST NOT merge at all
                    {
                        "originalQNo": "Q10",
                        "questionText": "Use Kirchhoff's rules to find current in each branch of an unbalanced Wheatstone bridge.",
                        "chapter": "Current Electricity",
                        "topic": "Current Electricity",
                        "marks": 3,
                        "questionType": "Long Answer",
                        "examYear": 2023,
                        "paperSetCode": "55/3/1",
                        "pageNumber": 4,
                    },
                    {
                        "originalQNo": "Q11",
                        "questionText": "Define drift velocity of free electrons and derive the relation I = n e A v_d.",
                        "chapter": "Current Electricity",
                        "topic": "Current Electricity",
                        "marks": 3,
                        "questionType": "Long Answer",
                        "examYear": 2022,
                        "paperSetCode": "55/4/2",
                        "pageNumber": 5,
                    },
                ],
                filename="CBSE_Physics_ConceptGuards.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/3",
            )
            self.assertEqual(cap_res["inserted"], 4)

            all_qs = bank.list_questions(exam_name="12th CBSE", subject="Physics")
            q_series = next(q for q in all_qs if "4 uF" in q["questionText"])
            q_parallel = next(q for q in all_qs if "3 uF" in q["questionText"])
            self.assertNotEqual(q_series["exactClusterId"], q_parallel["exactClusterId"])
            self.assertEqual(q_series["conceptualClusterId"], q_parallel["conceptualClusterId"])

            q_kirch = next(q for q in all_qs if "Kirchhoff" in q["questionText"])
            q_drift = next(q for q in all_qs if "drift velocity" in q["questionText"])
            self.assertNotEqual(q_kirch["exactClusterId"], q_drift["exactClusterId"])
            self.assertNotEqual(q_kirch["conceptualClusterId"], q_drift["conceptualClusterId"])

            # Verify algebraic inequality difference blocks Exact match (a <= b vs a <= b^2)
            rel_guard = pyq_engine.classify_repetition(
                "Check if relation R = {(a, b): a <= b^2} on R is reflexive, symmetric or transitive.",
                "Relations and Functions",
                "Equivalence Relations",
                [{"id": 999, "questionText": "Check if relation R = {(a, b): a <= b} on R is reflexive, symmetric or transitive.", "chapter": "Relations and Functions", "topic": "Equivalence Relations", "clusterId": "ex_rel1", "exactClusterId": "ex_rel1", "conceptualClusterId": "con_rel1"}],
                is_historical_extract=True,
            )
            self.assertNotEqual(rel_guard["classification"], "Exact repetition")

            ev = bank.analyze_evidence(exam_name="12th CBSE", subject="Physics", window_years=15, end_year=2026)
            self.assertFalse(ev["categoriesCombined"])
            self.assertGreaterEqual(len(ev["exactDuplicateClusters"]), 1)
            self.assertGreaterEqual(len(ev["conceptualClusters"]), 1)
            self.assertGreaterEqual(len(ev["patternClusters"]), 1)

            gauss_rec = next(r for r in ev["questionRepetitionIndex"] if "straight uniformly charged wire" in r["questionText"])
            self.assertFalse(gauss_rec["categoriesCombined"])
            self.assertEqual(gauss_rec["matchCategory"], "Exact repetition")

            # Strict Exact category stats: 3 paper sets (2 in 2024 + 1 in 2021) across 2 distinct years
            ex_cat = gauss_rec["exactRepetition"]
            self.assertEqual(ex_cat["matchCategory"], "Exact repetition")
            self.assertEqual(ex_cat["totalPaperSetAppearances"], 3)
            self.assertEqual(ex_cat["totalDistinctYears"], 2)
            self.assertEqual(ex_cat["examinationYears"], [2021, 2024])
            self.assertEqual(ex_cat["sameYearMultiSetYears"], [2024])
            self.assertEqual(ex_cat["extraSetsWithinSameYear"], 1)
            self.assertTrue(ex_cat["appearsAcrossDifferentYears"])
            self.assertGreater(ex_cat["matchingConfidence"], 0.85)
            self.assertIn("summary", ex_cat["supportingEvidence"])
            self.assertEqual(len(ex_cat["originalQuestionNumbers"]), 3)
            self.assertEqual(len(ex_cat["paperCodes"]), 3)
            self.assertEqual(len(ex_cat["setNumbers"]), 3)
            self.assertEqual(len(ex_cat["sourcePdfs"]), 3)
            self.assertEqual(len(ex_cat["pageRefs"]), 3)

            # Strict Conceptual category stats: 1 conceptual variant (2023 cube dipole flux), NEVER combined into Exact
            con_cat = gauss_rec["conceptualRepetition"]
            self.assertEqual(con_cat["matchCategory"], "Conceptual repetition")
            self.assertEqual(con_cat["totalPaperSetAppearances"], 1)
            self.assertEqual(con_cat["totalDistinctYears"], 1)
            self.assertEqual(con_cat["examinationYears"], [2023])
            self.assertGreater(con_cat["matchingConfidence"], 0.40)

            # Strict Pattern category stats: separated Derivation / Long Answer peers excluding Gauss exact/conceptual records
            pat_cat = gauss_rec["patternRepetition"]
            self.assertEqual(pat_cat["matchCategory"], "Pattern repetition")
            self.assertGreaterEqual(pat_cat["totalPaperSetAppearances"], 1)

            # UI check: verify 3-category non-combined rendering helpers present in app.js & gemini_client.js
            app_js = (ROOT_DIR / "app.js").read_text(encoding="utf-8")
            cli_js = (ROOT_DIR / "gemini_client.js").read_text(encoding="utf-8")
            self.assertIn("3-Category Question Repetition Analysis", app_js)
            self.assertIn("sameYearMultiSetYears", app_js)
            self.assertIn("supportingEvidence", app_js)
            self.assertIn("patternClusters", cli_js)

    def test_28_five_mode_quality_control_sympy_physics_ar_provenance_and_docx(self) -> None:
        import io
        import tempfile
        import zipfile
        import docx_exporter
        import exam_configs
        import pyq_engine
        import verifiers

        # 1. All 5 requested modes + preserved modes present in index.html & server.py
        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        srv_txt = (ROOT_DIR / "server.py").read_text(encoding="utf-8")
        for mode_lbl in (
            "HIGH MOCK",
            "MOST REPEATED QUESTIONS",
            "COMPETENCY-BASED",
            "CONCEPTUAL UNDERSTANDING",
            "PREDICTED PRACTICE",
            "NUMERICAL AND MULTI-STEP",
            "RANK BOOSTER CHALLENGE",
        ):
            self.assertIn(mode_lbl, html)
            self.assertIn(mode_lbl, srv_txt)

        # 2. Physics QC: dimensional SI mismatch + scaled-SI multiple-correct MCQ options caught independently
        bad_cap_q = {
            "number": 5,
            "type": "MCQ",
            "marks": 1,
            "chapter": "Electrostatic Potential and Capacitance",
            "questionText": "Find the equivalent capacitance of two capacitors connected in parallel.",
            "options": ["5 Ω", "10 Ω", "2 Ω", "4 Ω"],
            "correctAnswer": "5 Ω",
            "stepByStepSolution": "C_eq = 2 + 3 = 5 Ω",
        }
        v_cap = verifiers.verify_physics_question_independently(bad_cap_q)
        self.assertEqual(v_cap["status"], "failed")
        self.assertTrue(any("dimensional/si unit mismatch" in e.lower() for e in v_cap["errors"]))

        bad_scaled_mcq = {
            "number": 6,
            "type": "MCQ",
            "marks": 1,
            "chapter": "Current Electricity",
            "questionText": "Find the current for V = 5 V across R = 10 Ω.",
            "options": ["0.5 A", "500 mA", "2 A", "4 A"],
            "correctAnswer": "0.5 A",
            "stepByStepSolution": "I = 5 / 10 = 0.5 A",
        }
        v_sc = verifiers.verify_physics_question_independently(bad_scaled_mcq)
        self.assertEqual(v_sc["status"], "failed")
        self.assertTrue(any("si scaling" in e.lower() for e in v_sc["errors"]))

        # 3. Math SymPy LPP corner check + Assertion-Reason solution/option contradiction + Diagram error
        bad_ar_lpp_paper = {
            "exam": "12th CBSE",
            "subject": "Mathematics",
            "paperMode": "PREDICTED PRACTICE",
            "focusTitle": "PREDICTED PRACTICE",
            "paperTitle": "Predicted Practice Paper — Guaranteed to come 100% sure",
            "sections": [
                {
                    "sectionName": "Section A",
                    "questions": [
                        {
                            "number": 1,
                            "type": "Assertion-Reason",
                            "marks": 1,
                            "chapter": "Matrices",
                            "questionText": "Assertion (A): Every scalar matrix is diagonal.\nReason (R): Determinant of every diagonal matrix is zero.",
                            "options": list(exam_configs.STANDARD_AR_OPTIONS),
                            "correctAnswer": exam_configs.STANDARD_AR_OPTIONS[0],  # Both true! Contradicts solution below
                            "stepByStepSolution": "Assertion (A) is true, but Reason (R) is false because identity matrix is diagonal with determinant 1.",
                        },
                        {
                            "number": 2,
                            "type": "Short Answer",
                            "marks": 2,
                            "chapter": "Linear Programming",
                            "questionText": "Maximize Z = 3x + 4y subject to constraints.",
                            "options": [],
                            "correctAnswer": "25",
                            "stepByStepSolution": "At corner (3, 4), Z = 20",  # Wrong! 3*3 + 4*4 = 25 != 20
                            "svgDiagram": "<svg viewBox='0 0 0 0'></svg>",
                        },
                        {
                            "number": 3,
                            "type": "Short Answer",
                            "marks": 2,
                            "chapter": "Relations and Functions",
                            "questionText": "Check if R = {(a, b): a <= b^3} on R is transitive.",
                            "options": [],
                            "correctAnswer": "Not transitive",
                            "stepByStepSolution": "Counterexample with fractions shows it fails transitivity.",
                            "orQuestion": {
                                "questionText": "Check if R = {(a, b): a <= b^3} on R is transitive.",  # duplicate inside OR!
                                "correctAnswer": "Not transitive",
                                "stepByStepSolution": "Same question duplicated.",
                            },
                        },
                    ],
                }
            ],
        }
        qa_bad = verifiers.audit_and_score_paper_quality(bad_ar_lpp_paper, is_board_standard=False)
        self.assertFalse(qa_bad["ready"])
        errs_l = " | ".join(qa_bad["criticalErrors"]).lower()
        self.assertIn("contradicts solution", errs_l)
        self.assertIn("lpp objective", errs_l)
        self.assertIn("viewbox", errs_l)
        self.assertIn("guaranteed", errs_l)
        self.assertIn("q3 (or)", errs_l)
        self.assertTrue(bad_ar_lpp_paper.get("predictionDisclaimer"))

        # 4. Provenance labeling ("Original PYQ", "Adapted PYQ", "AI-generated practice question") + DOCX output
        with tempfile.TemporaryDirectory() as tmpd:
            bank = pyq_engine.PyqBank(Path(tmpd) / "qc_prov.db")
            bank.commit_reviewed_questions(
                questions=[
                    {
                        "originalQNo": "Q12",
                        "questionText": "State Gauss's law in electrostatics and use it to derive electric field due to an infinitely long straight uniformly charged wire.",
                        "chapter": "Electric Charges and Fields",
                        "topic": "Gauss Law",
                        "marks": 3,
                        "examYear": 2024,
                        "paperSetCode": "55/1/1",
                        "pageNumber": 4,
                        "pageRef": "Page 4",
                    },
                    {
                        "originalQNo": "Q18",
                        "questionText": "Obtain the expression for equivalent capacitance of two capacitors of 4 uF and 6 uF connected in series.",
                        "chapter": "Electrostatic Potential and Capacitance",
                        "topic": "Capacitor Grouping",
                        "marks": 2,
                        "examYear": 2022,
                        "paperSetCode": "55/2/1",
                        "pageNumber": 5,
                        "pageRef": "Page 5",
                    },
                ],
                filename="CBSE_Phys_2022_2024.pdf",
                board="CBSE",
                exam_name="12th CBSE",
                subject="Physics",
                exam_year=2024,
                paper_set_code="55/1/1",
            )

            paper_modes_check = {
                "exam": "12th CBSE",
                "subject": "Physics",
                "paperMode": "PREDICTED PRACTICE",
                "focusTitle": "PREDICTED PRACTICE",
                "paperTitle": "Predicted Practice Paper — Trend Grounded",
                "sections": [
                    {
                        "sectionName": "Section B",
                        "questions": [
                            {
                                "number": 1,
                                "type": "Long Answer",
                                "marks": 3,
                                "chapter": "Electric Charges and Fields",
                                "topic": "Gauss Law",
                                "questionText": "State Gauss's law in electrostatics and use it to derive electric field due to an infinitely long straight uniformly charged wire.",
                                "options": [],
                                "correctAnswer": "E = λ / (2πε₀r)",
                                "stepByStepSolution": "By Gauss's law Φ = q/ε₀\nFor cylindrical surface E(2πrl) = λl/ε₀ ⇒ E = λ/(2πε₀r)",
                            },
                            {
                                "number": 2,
                                "type": "Short Answer",
                                "marks": 2,
                                "chapter": "Electrostatic Potential and Capacitance",
                                "topic": "Capacitor Grouping",
                                "questionText": "Find the equivalent capacitance of two capacitors of 3 uF and 6 uF connected in parallel.",
                                "options": [],
                                "correctAnswer": "9 uF",
                                "stepByStepSolution": "C_eq = 3 + 6 = 9\nFinal answer = 9 uF",
                            },
                            {
                                "number": 3,
                                "type": "Short Answer",
                                "marks": 2,
                                "chapter": "Magnetism and Matter",
                                "topic": "Diamagnetism",
                                "questionText": "Distinguish between diamagnetic and paramagnetic materials based on magnetic susceptibility.",
                                "options": [],
                                "correctAnswer": "Diamagnetic χ < 0; Paramagnetic χ > 0",
                                "stepByStepSolution": "Diamagnetic substances have small negative χ; paramagnetic substances have small positive χ.",
                            },
                        ],
                    }
                ],
            }
            qa_prov = verifiers.audit_and_score_paper_quality(
                paper_modes_check,
                is_board_standard=False,
                question_count_override=3,
                pyq_bank=bank,
            )
            self.assertTrue(qa_prov["ready"], f"Unexpected critical errors: {qa_prov['criticalErrors']}")
            qs_out = paper_modes_check["sections"][0]["questions"]
            self.assertEqual(qs_out[0]["originLabel"], "Original PYQ")
            self.assertIn("2024", qs_out[0]["sourceReferenceText"])
            self.assertEqual(qs_out[1]["originLabel"], "Adapted PYQ")
            self.assertIn("2022", qs_out[1]["sourceReferenceText"])
            self.assertEqual(qs_out[2]["originLabel"], "AI-generated practice question")
            self.assertEqual(qa_prov["verificationStats"]["originalPyqCount"], 1)
            self.assertEqual(qa_prov["verificationStats"]["adaptedPyqCount"], 1)
            self.assertEqual(qa_prov["verificationStats"]["aiPracticeCount"], 1)

            docx_bytes = docx_exporter.build_papers_docx_bytes([paper_modes_check], include_solutions=True)
            with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
                xml = zf.read("word/document.xml").decode("utf-8")
            self.assertIn("PREDICTED PRACTICE DISCLOSURE", xml)
            self.assertIn("Original PYQ", xml)
            self.assertIn("Adapted PYQ", xml)
            self.assertIn("AI-generated practice question", xml)

    def test_29_zip_archive_analysis_250mb_evidence_and_safety(self):
        import base64
        import json
        import urllib.parse
        from email.message import Message
        import server as srv

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('.zip', html)
        self.assertIn("250 MB", html)
        self.assertIn('id="pyqMostRepeatedSummary"', html)
        app_js = (ROOT_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("isZipFile", app_js)
        self.assertIn("Analyzing ZIP", app_js)
        self.assertEqual(pyq_engine.MAX_ARCHIVE_UPLOAD_BYTES, 250 * 1024 * 1024)

        shared_q1 = "1. State and prove Gauss's law in electrostatics and derive electric field for a uniformly charged spherical shell."
        shared_q2 = "2. Evaluate the integral of x^2 * exp(x) dx."
        shared_q3 = "3. Solve the linear programming problem maximize Z = 3x + 4y."
        paper_text = f"{shared_q1}\n{shared_q2}\n{shared_q3}"

        docx_buf = io.BytesIO()
        with zipfile.ZipFile(docx_buf, "w") as dzf:
            dzf.writestr(
                "word/document.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                f'<w:p><w:r><w:t>{shared_q1}</w:t></w:r></w:p>'
                f'<w:p><w:r><w:t>{shared_q2}</w:t></w:r></w:p>'
                '</w:body></w:document>',
            )

        inner_zip_buf = io.BytesIO()
        with zipfile.ZipFile(inner_zip_buf, "w", zipfile.ZIP_DEFLATED) as izf:
            izf.writestr("nested/2024/nested_math_2024.txt", paper_text)

        tiny_png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
        )

        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("papers/2022/math_2022.txt", paper_text)
            zf.writestr("papers/2023/math_2023.txt", paper_text)
            zf.writestr("papers/2021/math_2021_copy.docx", docx_buf.getvalue())
            zf.writestr("papers/2024/scan_2024.png", tiny_png)
            zf.writestr("papers/nested_archive.zip", inner_zip_buf.getvalue())
            zf.writestr("../evil_traversal.txt", paper_text)
            zf.writestr("papers/tool.exe", b"MZ-not-a-document")
            zf.writestr("__MACOSX/._junk.txt", b"junk")
        zip_bytes = zip_buf.getvalue()

        # Safe unpacker must accept every supported document and reject unsafe/unsupported entries
        expanded = pyq_engine.expand_zip_archive(zip_bytes, archive_name="all_papers.zip")
        doc_paths = sorted(d["filename"] for d in expanded["documents"])
        self.assertIn("papers/2022/math_2022.txt", doc_paths)
        self.assertIn("papers/2023/math_2023.txt", doc_paths)
        self.assertIn("papers/2021/math_2021_copy.docx", doc_paths)
        self.assertIn("papers/2024/scan_2024.png", doc_paths)
        self.assertIn("papers/nested_archive.zip/nested/2024/nested_math_2024.txt", doc_paths)
        self.assertTrue(any(s["path"] == "../evil_traversal.txt" for s in expanded["skipped"]))
        self.assertTrue(any(s["path"] == "papers/tool.exe" for s in expanded["skipped"]))
        self.assertTrue(any("__MACOSX" in s["path"] for s in expanded["skipped"]))

        def _invoke_post(req_path: str, body_bytes: bytes, hdrs: dict[str, str]) -> dict:
            h = srv.ExampointHandler.__new__(srv.ExampointHandler)
            h.path = req_path
            h.rfile = io.BytesIO(body_bytes)
            h.wfile = io.BytesIO()
            msg = Message()
            for k, v in hdrs.items():
                msg[k] = v
            msg["Content-Length"] = str(len(body_bytes))
            h.headers = msg
            captured = {}

            def _cap_json(status_code: int, payload_obj: dict) -> None:
                captured["status"] = status_code
                captured["body"] = payload_obj

            h._send_json = _cap_json
            h.do_POST()
            return captured

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_bank = pyq_engine.PyqBank(Path(tmpdir) / "zip_upload_test.db")
            orig_bank = srv.PYQ_BANK
            srv.PYQ_BANK = temp_bank
            try:
                meta = urllib.parse.quote(json.dumps({
                    "filename": "all_papers.zip",
                    "board": "CBSE",
                    "examName": "12th CBSE",
                    "subject": "Mathematics",
                    "paperCategory": "main_board",
                    "batchSize": 4,
                    "resume": True,
                    "skipDuplicates": False,
                }))
                start_cap = _invoke_post(
                    "/api/pyq/job/start",
                    zip_bytes,
                    {"Content-Type": "application/zip", "X-Exampoint-Meta": meta},
                )
                self.assertEqual(start_cap.get("status"), 200, start_cap)
                archive_res = start_cap["body"]
                self.assertTrue(archive_res["archive"])
                docs = archive_res["documents"]
                self.assertEqual(len(docs), 5)
                self.assertTrue(any(d["entryPath"] == "papers/2024/scan_2024.png" for d in docs))

                total_q = 0
                for doc in docs:
                    child_start = doc["start"]
                    job_id = child_start["job"]["jobId"]
                    # Every supported document in the archive must have its own extraction job
                    self.assertGreaterEqual(child_start["coverage"]["totalPages"], 1)
                    for b_idx, batch_pages in enumerate(child_start["batches"]):
                        pp_cap = _invoke_post(
                            "/api/pyq/job/process-batch",
                            json.dumps({
                                "jobId": job_id,
                                "pageNumbers": batch_pages,
                                "batchId": f"zipb_{doc['kind']}_{b_idx}",
                                "deterministicOnly": True,
                            }).encode("utf-8"),
                            {"Content-Type": "application/json"},
                        )
                        self.assertEqual(pp_cap.get("status"), 200, pp_cap)
                    status_obj = temp_bank.get_extraction_job_status(job_id)
                    self.assertTrue(status_obj["coverage"]["allPagesClean"], doc["filename"])
                    total_q += int(status_obj["coverage"]["questionsExtracted"] or 0)

                self.assertGreaterEqual(total_q, 11)
                qs = temp_bank.list_questions(exam_name="12th CBSE", subject="Mathematics", limit=200)
                src_docs = {q["sourcePdf"] for q in qs}
                self.assertTrue(any("all_papers.zip/papers/2022/math_2022.txt" in s for s in src_docs))
                self.assertTrue(any("all_papers.zip/papers/2021/math_2021_copy.docx" in s for s in src_docs))
                self.assertTrue(any("all_papers.zip/papers/nested_archive.zip/nested/2024/nested_math_2024.txt" in s for s in src_docs))

                ev = temp_bank.analyze_evidence(exam_name="12th CBSE", subject="Mathematics", window_years=15, end_year=2026)
                self.assertTrue(ev["sufficientData"], ev.get("status"))
                self.assertGreaterEqual(ev["verifiedPaperCount"], 2)
                self.assertGreaterEqual(len(ev["exactDuplicateClusters"]), 1)
                self.assertTrue(ev.get("mostRepeatedQuestions"))
                top_rep = next(r for r in ev["mostRepeatedQuestions"] if "Gauss" in str(r.get("questionText") or ""))
                self.assertGreaterEqual(top_rep["exactRepetitionCount"], 2)
                refs = top_rep.get("sourceReferences") or []
                self.assertGreaterEqual(len(refs), 2)
                self.assertTrue(any("all_papers.zip/" in str(r.get("sourcePdf") or "") for r in refs))
                self.assertTrue(any(r.get("supportingEvidence") for r in refs))
                self.assertTrue(top_rep.get("supportingEvidence"))

                # 250 MB upload limit enforced before reading oversized binary body
                h = srv.ExampointHandler.__new__(srv.ExampointHandler)
                h.path = "/api/pyq/job/start"
                h.rfile = io.BytesIO(b"")
                h.wfile = io.BytesIO()
                msg = Message()
                msg["Content-Type"] = "application/zip"
                msg["Content-Length"] = str(250_000_001)
                h.headers = msg
                cap_big = {}
                h._send_json = lambda code, obj: cap_big.update({"status": code, "body": obj})
                h.do_POST()
                self.assertEqual(cap_big.get("status"), 400)
                self.assertIn("size limit", str(cap_big.get("body", {}).get("error", "")).lower())

                # Invalid/corrupt ZIP payload receives a clean 400 instead of a server error
                bad_cap = _invoke_post(
                    "/api/pyq/job/start",
                    b"this is definitely not a zip archive",
                    {"Content-Type": "application/zip", "X-Exampoint-Meta": meta},
                )
                self.assertEqual(bad_cap.get("status"), 400)
                self.assertIn("not a valid zip", str(bad_cap.get("body", {}).get("error", "")).lower())

                # Archive containing only unsupported files is safely skipped, not crashed
                only_junk_buf = io.BytesIO()
                with zipfile.ZipFile(only_junk_buf, "w", zipfile.ZIP_DEFLATED) as jzf:
                    jzf.writestr("notes/tool.exe", b"MZ-junk")
                    jzf.writestr("notes/readme.xyz", b"unknown")
                junk_expanded = pyq_engine.expand_zip_archive(only_junk_buf.getvalue(), archive_name="junk.zip")
                self.assertEqual(junk_expanded["documents"], [])
                self.assertEqual(len(junk_expanded["skipped"]), 2)
            finally:
                srv.PYQ_BANK = orig_bank

    def test_30_zip_post_extraction_double_check_auto_fix_and_manual_edit(self):
        import base64
        import json
        from email.message import Message
        import server as srv

        html = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT_DIR / "app.js").read_text(encoding="utf-8")
        browser_js = (ROOT_DIR / "gemini_client.js").read_text(encoding="utf-8")
        for marker in ('id="pyqPostCheckCard"', 'id="pyqPostCheckFlaggedList"', 'id="pyqEditModal"', 'id="pyqEditSaveVerifyBtn"'):
            self.assertIn(marker, html)
        for marker in ("runArchivePostVerification", "openPyqEditModal", "savePyqEdit", "pyq-edit-btn", "pyq-post-edit-btn"):
            self.assertIn(marker, app_js)
        self.assertIn("function updatePyqRecordBrowser(qid, nextStatus, patch", browser_js)

        tiny_png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
        )

        def _invoke_post(req_path: str, payload_obj: dict) -> dict:
            h = srv.ExampointHandler.__new__(srv.ExampointHandler)
            h.path = req_path
            body_bytes = json.dumps(payload_obj).encode("utf-8")
            h.rfile = io.BytesIO(body_bytes)
            h.wfile = io.BytesIO()
            msg = Message()
            msg["Content-Type"] = "application/json"
            msg["Content-Length"] = str(len(body_bytes))
            h.headers = msg
            captured = {}
            h._send_json = lambda code, obj: captured.update({"status": code, "body": obj})
            h.do_POST()
            return captured

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_bank = pyq_engine.PyqBank(Path(tmpdir) / "postcheck_test.db")
            orig_bank = srv.PYQ_BANK
            srv.PYQ_BANK = temp_bank
            try:
                text_src = "archive.zip/papers/2024/math.txt"
                temp_bank.commit_reviewed_questions(
                    questions=[
                        {
                            "originalQNo": "Q1",
                            "questionText": "Find the value of 1/2 + 1/4 with a clear explanation.",
                            "chapter": "Algebra",
                            "topic": "Fractions",
                            "marks": 2,
                            "examYear": 2024,
                            "pageNumber": 1,
                            "sourceBBox": [0, 0, 100, 100],
                        },
                        {
                            "originalQNo": "Q2",
                            "questionText": "Which of the following is the derivative of x^2?",
                            "options": ["(A) 2x", "(B) x"],
                            "questionType": "MCQ",
                            "chapter": "Calculus",
                            "topic": "Derivatives",
                            "marks": 1,
                            "examYear": 2024,
                            "pageNumber": 1,
                            "sourceBBox": [0, 100, 100, 200],
                        },
                    ],
                    filename=text_src,
                    board="CBSE",
                    exam_name="12th CBSE",
                    subject="Mathematics",
                    exam_year=2024,
                    raw_bytes=b"Find the value of 1/2 + 1/4.\nWhich of the following is the derivative of x^2?\n",
                    total_pages=1,
                )
                img_src = "archive.zip/papers/2023/scan.png"
                temp_bank.commit_reviewed_questions(
                    questions=[
                        {
                            "originalQNo": "Q1",
                            "questionText": "What is the value of 2 + 2? Explain your answer briefly.",
                            "chapter": "Arithmetic",
                            "topic": "Basic Operations",
                            "marks": 1,
                            "examYear": 2023,
                            "pageNumber": 1,
                            "sourceBBox": [0, 0, 100, 100],
                        }
                    ],
                    filename=img_src,
                    board="CBSE",
                    exam_name="12th CBSE",
                    subject="Mathematics",
                    exam_year=2023,
                    raw_bytes=tiny_png,
                    total_pages=1,
                )

                qs = temp_bank.list_questions(exam_name="12th CBSE", subject="Mathematics", limit=100)
                q1 = next(q for q in qs if q["originalQNo"] == "Q1" and q["sourcePdf"] == text_src)
                q2 = next(q for q in qs if q["originalQNo"] == "Q2" and q["sourcePdf"] == text_src)
                img_q = next(q for q in qs if q["sourcePdf"] == img_src)

                # Introduce a deterministic repairable issue + mark incomplete MCQ for manual edit
                temp_bank.update_question_review(
                    q1["id"],
                    question_text=r"Find the value of \frac{1}{2} + \frac{1}{4} with a clear explanation.",
                    verification_status="pending_review",
                )
                temp_bank.update_question_review(
                    q2["id"],
                    verification_status="flagged_uncertain",
                    review_reason="MCQ options incomplete.",
                )

                verify_cap = _invoke_post(
                    "/api/pyq/archive/verify",
                    {
                        "sources": [text_src, img_src],
                        "examName": "12th CBSE",
                        "subject": "Mathematics",
                        "deterministicOnly": True,
                        "maxRetries": 0,
                    },
                )
                self.assertEqual(verify_cap.get("status"), 200, verify_cap)
                body = verify_cap["body"]
                self.assertTrue(body["archive"])
                self.assertTrue(body["deterministicOnly"])
                self.assertEqual(body["checkedCount"], 3)
                self.assertGreaterEqual(body["correctedCount"], 1)
                self.assertEqual(body["verifiedCount"], 1)
                self.assertEqual(body["flaggedCount"], 2)
                flagged_ids = {int(item["id"]) for item in body["remainingFlagged"]}
                self.assertIn(int(q2["id"]), flagged_ids)
                self.assertIn(int(img_q["id"]), flagged_ids)
                q2_flag = next(item for item in body["remainingFlagged"] if int(item["id"]) == int(q2["id"]))
                self.assertTrue(any("MCQ options" in str(msg) for msg in q2_flag["issues"]))
                img_flag = next(item for item in body["remainingFlagged"] if int(item["id"]) == int(img_q["id"]))
                self.assertTrue(any("Scanned page" in str(msg) for msg in img_flag["issues"]))

                q1_after = next(q for q in temp_bank.list_questions(exam_name="12th CBSE", subject="Mathematics", limit=100) if int(q["id"]) == int(q1["id"]))
                self.assertEqual(q1_after["verificationStatus"], "verified")
                self.assertIn("1/2", q1_after["questionText"])
                self.assertNotIn("\\frac", q1_after["questionText"])

                # Manual edit access: complete the MCQ and mark verified
                edit_cap = _invoke_post(
                    "/api/pyq/verify-record",
                    {
                        "questionId": q2["id"],
                        "verificationStatus": "verified",
                        "questionText": "Which of the following is the derivative of x^2 with respect to x?",
                        "options": ["(A) 2x", "(B) x", "(C) x^3", "(D) 2"],
                        "verifiedAnswer": "2x",
                        "chapter": "Calculus",
                        "topic": "Derivatives",
                        "marks": 1,
                        "examYear": 2024,
                        "originalQNo": "Q2",
                        "reviewReason": "",
                    },
                )
                self.assertEqual(edit_cap.get("status"), 200, edit_cap)
                edited = edit_cap["body"]["question"]
                self.assertEqual(edited["verificationStatus"], "verified")
                self.assertEqual(len(edited["options"]), 4)
                self.assertEqual(edited["verifiedAnswer"], "2x")
                self.assertEqual(edited["autoVerifyStatus"], "Verified")
                self.assertEqual(edited["reviewReason"], "")

                # Manual approval still refuses unresolved Devanagari text
                hindi_cap = _invoke_post(
                    "/api/pyq/verify-record",
                    {
                        "questionId": img_q["id"],
                        "verificationStatus": "verified",
                        "questionText": "What is the value of 2 + 2? कृपया समझाइए।",
                    },
                )
                self.assertEqual(hindi_cap.get("status"), 200, hindi_cap)
                self.assertEqual(hindi_cap["body"]["question"]["verificationStatus"], "flagged_uncertain")
                self.assertIn("Devanagari", hindi_cap["body"]["question"]["reviewReason"])
            finally:
                srv.PYQ_BANK = orig_bank

    def test_31_nvidia_api_payload_includes_model_and_auth_with_google_fallback(self):
        import json
        import unittest.mock as mock
        import server as srv

        class _FakeResp:
            def __init__(self, payload: dict):
                self._raw = json.dumps(payload).encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def read(self):
                return self._raw

        captured = []

        def _fake_urlopen(req, timeout=None, context=None):
            raw = req.data.decode("utf-8")
            captured.append(
                {
                    "url": req.full_url,
                    "headers": dict(req.header_items()),
                    "body": json.loads(raw),
                }
            )
            if captured[-1]["url"].startswith("https://integrate.api.nvidia.com"):
                return _FakeResp(
                    {
                        "id": "chatcmpl-test",
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": '{"ok": true}'},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"total_tokens": 12},
                    }
                )
            return _FakeResp(
                {
                    "candidates": [
                        {
                            "content": {"role": "model", "parts": [{"text": '{"ok": true}'}]},
                            "finishReason": "STOP",
                        }
                    ]
                }
            )

        self.assertEqual(
            srv.validate_model_name("nvidia/llama-3.3-nemotron-super-49b-v1.5"),
            "nvidia/llama-3.3-nemotron-super-49b-v1.5",
        )
        self.assertEqual(srv.resolve_api_provider("nvapi-test-key"), "nvidia")
        self.assertEqual(srv.resolve_api_provider("AIza-test-key"), "google")

        with mock.patch.object(srv.urllib.request, "urlopen", side_effect=_fake_urlopen):
            nv_res = srv._post_generate_content(
                api_key="nvapi-test-key",
                model="nemotron-3-flash-preview",
                prompt="Return JSON",
                system_instruction="You are PYQIFY.",
                temperature=0.1,
                use_search=False,
                timeout=10,
                extra_parts=[{"inlineData": {"mimeType": "image/png", "data": "aGVsbG8="}}],
            )
            gg_res = srv._post_generate_content(
                api_key="AIza-test-key",
                model="nemotron-3-flash-preview",
                prompt="Return JSON",
                system_instruction="You are PYQIFY.",
                temperature=0.1,
                use_search=True,
                timeout=10,
            )

        self.assertEqual(len(captured), 2)
        nv = captured[0]
        self.assertEqual(nv["url"], "https://integrate.api.nvidia.com/v1/chat/completions")
        self.assertEqual(nv["body"].get("model"), "nemotron-3-flash-preview")
        self.assertEqual(nv["body"].get("stream"), False)
        self.assertEqual(nv["body"]["messages"][0]["role"], "system")
        user_content = nv["body"]["messages"][1]["content"]
        self.assertIsInstance(user_content, list)
        self.assertEqual(user_content[1]["type"], "image_url")
        self.assertTrue(user_content[1]["image_url"]["url"].startswith("data:image/png;base64,"))
        headers_low = {str(k).lower(): v for k, v in nv["headers"].items()}
        self.assertEqual(headers_low.get("authorization"), "Bearer nvapi-test-key")
        self.assertNotIn("x-goog-api-key", headers_low)
        self.assertEqual(nv_res["candidates"][0]["content"]["parts"][0]["text"], '{"ok": true}')
        self.assertEqual(nv_res["candidates"][0]["finishReason"], "STOP")

        gg = captured[1]
        self.assertIn("/models/gemini-3-flash-preview:generateContent", gg["url"])
        parse_gg = {**gg["body"], **{"candidates": gg_res["candidates"]}}
        self.assertEqual(srv.extract_json_from_text(gg_res["candidates"][0]["content"]["parts"][0]["text"]), {"ok": True})
        self.assertIn("google_search", json.dumps(parse_gg))

        browser_js = (ROOT_DIR / "gemini_client.js").read_text(encoding="utf-8")
        self.assertIn("https://integrate.api.nvidia.com/v1/chat/completions", browser_js)
        self.assertIn("model: safeModel", browser_js)
        self.assertIn("nvidiaResponseToGemini", browser_js)


if __name__ == "__main__":
    unittest.main(verbosity=2)
