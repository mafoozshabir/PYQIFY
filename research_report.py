"""
Evidence-Based 17-Section Academic Research Report (Deliverable 5) &
Bundle Quality-Assurance Report (Deliverable 6) Generator for PYQIFY.

Every statistic is computed strictly from verified SQLite PYQ Bank records,
official examination configurations, and deterministic QA audit results.
Never fabricates years, frequencies, or verification claims.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import exam_configs
import pyq_engine
import verifiers


FIVE_MODES_META = [
    {
        "setIndex": 0,
        "setLabel": "Paper 1 (Set A)",
        "modeName": "HIGH MOCK",
        "purpose": "Simulate a realistic full-length board/competitive examination strictly adhering to official blueprint, chapter weightage, section marks, duration, internal OR choices, and balanced difficulty.",
        "methodology": "Draws from balanced chapter weightage aligned with the official session blueprint (~20% Easy / ~60% Medium / ~20% Hard), zero duplicate archetypes, and balanced coverage across all prescribed units.",
    },
    {
        "setIndex": 1,
        "setLabel": "Paper 2 (Set B)",
        "modeName": "MOST REPEATED QUESTIONS",
        "purpose": "Target verified historically recurring questions, modified wording variants, recurring archetypes, and repeatedly tested core concepts from the documented PYQ bank.",
        "methodology": "Ranks verified PYQ clusters by real distinct appearance years/sets, automatically filters out deleted session topics, distinguishes authentic PYQ matches from newly synthesized syllabus fillers when bank data is partial, and cites real source years/sets only.",
    },
    {
        "setIndex": 2,
        "setLabel": "Paper 3 (Set C)",
        "modeName": "COMPETENCY-BASED",
        "purpose": "Evaluate deep conceptual understanding, analytical deduction, logical reasoning, Assertion–Reason rigor, graph/data interpretation, and real-world case-study application.",
        "methodology": "Prioritizes application scenarios, Assertion–Reason logic validation, case-study passages, and conceptual edge-cases compliant with the session competency weightage.",
    },
    {
        "setIndex": 3,
        "setLabel": "Paper 4 (Set D)",
        "modeName": "NUMERICAL AND MULTI-STEP",
        "purpose": "Develop multi-step quantitative problem-solving accuracy, formula synthesis, algebraic manipulation, SI unit conversions, and sign-convention discipline.",
        "methodology": "Emphasizes multi-step calculations, clean backward-designed rational/exact answers, explicit SI units and physical constants, and deterministic SymPy/Physics verification.",
    },
    {
        "setIndex": 4,
        "setLabel": "Paper 5 (Set E)",
        "modeName": "RANK BOOSTER CHALLENGE",
        "purpose": "Challenge top-performing students with higher-order multi-concept synthesis, non-trivial boundary cases, and analytical rigor strictly within the prescribed syllabus.",
        "methodology": "Elevates cognitive difficulty (challenging multi-concept derivations/problems and tricky distractors) while preserving strict solvability, unambiguity, and official pattern structure.",
    },
]


def build_bundle_qa_summary(papers: list[dict[str, Any]], pyq_bank: pyq_engine.PyqBank | None = None) -> dict[str, Any]:
    """Build Deliverable 6 (Aggregate + Per-Paper Quality-Assurance Report)."""
    per_paper: list[dict[str, Any]] = []
    all_critical: list[str] = []
    total_verified = 0
    total_manual = 0
    total_failed = 0
    total_pyq_matches = 0
    total_qs = 0

    for idx, paper in enumerate(papers or []):
        qa = paper.get("qualityReport")
        if not isinstance(qa, dict):
            qa = verifiers.audit_and_score_paper_quality(paper, pyq_bank=pyq_bank)
        vstats = qa.get("verificationStats") or {}
        total_qs += int(vstats.get("totalQuestions") or 0)
        total_verified += int(vstats.get("independentlyVerified") or 0)
        total_manual += int(vstats.get("manualReviewNeeded") or 0)
        total_failed += int(vstats.get("failedVerification") or 0)
        total_pyq_matches += int(vstats.get("verifiedPyqBankMatches") or 0)

        label = paper.get("setLabel") or f"Paper {idx + 1}"
        mode = paper.get("focusTitle") or paper.get("paperMode") or ""
        for cerr in qa.get("criticalErrors") or []:
            all_critical.append(f"[{label}] {cerr}")

        per_paper.append(
            {
                "index": idx + 1,
                "setLabel": label,
                "mode": mode,
                "score": qa.get("score", 0),
                "ready": bool(qa.get("ready")),
                "statusLabel": qa.get("statusLabel", ""),
                "breakdown": qa.get("breakdown") or {},
                "verificationStats": vstats,
                "criticalErrors": qa.get("criticalErrors") or [],
                "warnings": qa.get("warnings") or [],
            }
        )

    avg_score = round(sum(float(p["score"] or 0) for p in per_paper) / max(1, len(per_paper)), 1) if per_paper else 0.0
    return {
        "generatedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "paperCount": len(per_paper),
        "averageQualityScore": avg_score,
        "allReady": bool(per_paper) and all(p["ready"] for p in per_paper),
        "totals": {
            "totalQuestions": total_qs,
            "independentlyVerified": total_verified,
            "flaggedForAcademicReview": total_manual,
            "failedVerification": total_failed,
            "verifiedPyqBankMatches": total_pyq_matches,
        },
        "criticalBlockers": all_critical,
        "papers": per_paper,
    }


def generate_academic_research_report(
    *,
    exam_name: str,
    subject: str,
    appearing_year: str,
    years_window: int = 15,
    pyq_bank: pyq_engine.PyqBank,
    papers: list[dict[str, Any]] | None = None,
    analysis_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate the structured 17-section Academic Research Report strictly from real DB & audit data."""
    evidence = pyq_bank.analyze_evidence(exam_name=exam_name, subject=subject)
    all_bank_rows = pyq_bank.list_questions(exam_name=exam_name, subject=subject, source_kind="verified_pyq", limit=1500)
    bp = exam_configs.resolve_exam_blueprint(exam_name, subject, appearing_year)
    del_info = exam_configs.resolve_deleted_topics(exam_name, subject, appearing_year)
    official_w = exam_configs.resolve_official_cbse_weightage(exam_name, subject)
    qa_summary = build_bundle_qa_summary(papers or [], pyq_bank=pyq_bank)

    distinct_years = evidence.get("distinctYears") or []
    period_str = (
        f"{min(distinct_years)}–{max(distinct_years)} ({len(distinct_years)} documented year(s))"
        if distinct_years
        else f"Requested {years_window}-year window (0 historical papers ingested yet in local PYQ Bank)"
    )

    with pyq_engine.PyqBank(pyq_bank.db_path)._connect() as conn:
        jobs = [
            dict(r)
            for r in conn.execute(
                "SELECT source_pdf, exam_year, paper_set_code, total_pages, extracted_count, ocr_used FROM ingest_jobs WHERE LOWER(exam_name) LIKE ? AND LOWER(subject) LIKE ? ORDER BY COALESCE(exam_year, 0) DESC",
                (f"%{exam_name.lower()}%", f"%{subject.lower()}%"),
            ).fetchall()
        ]

    rejected_cnt = sum(1 for r in all_bank_rows if r.get("verificationStatus") == "rejected")
    pending_cnt = sum(1 for r in all_bank_rows if r.get("verificationStatus") == "pending_review")

    sections: list[dict[str, Any]] = [
        {
            "number": 1,
            "title": "Research Objective",
            "content": (
                f"Prepared with PYQIFY Research Studio: conduct an evidence-backed analysis of documented historical {exam_name} {subject} "
                f"question papers (up to a {years_window}-year target archive), extract strictly English-only canonical questions with source traceability, "
                "and synthesize five methodologically distinct, blueprint-compliant sample papers with independent SymPy/Physics verification."
            ),
        },
        {
            "number": 2,
            "title": "Examination and Subject",
            "content": (
                f"Examination: {exam_name} | Subject: {subject} | Target Academic Session: {appearing_year} | "
                f"Official Blueprint: {bp['maxMarks']} Maximum Marks, {bp['durationMinutes']} Minutes, {bp['totalQuestions']} Questions ({bp['sectionsGuide']})."
            ),
        },
        {
            "number": 3,
            "title": "Historical Period Covered",
            "content": period_str,
        },
        {
            "number": 4,
            "title": "Number of Authentic Papers Analysed",
            "content": (
                f"{evidence.get('verifiedPaperCount', 0)} distinct historical paper(s)/set(s) containing {evidence.get('verifiedQuestionCount', 0)} "
                f"active extracted question(s) in the SQLite Verified PYQ Bank (Approved Verified: {evidence.get('approvedVerifiedCount', 0)}, "
                f"Pending Review: {pending_cnt}, Flagged Uncertain: {evidence.get('flaggedReviewCount', 0)}, Rejected: {rejected_cnt})."
            ),
        },
        {
            "number": 5,
            "title": "Source Documents",
            "items": (
                [
                    f"{j['source_pdf']} (Year: {j['exam_year'] or 'Unspecified'}, Set: {j['paper_set_code'] or 'N/A'}, Pages: {j['total_pages']}, Extracted: {j['extracted_count']}, OCR: {'Yes' if j['ocr_used'] else 'No'})"
                    for j in jobs
                ]
                or [f"{doc}" for doc in (evidence.get("sourceDocuments") or [])]
                or ["No historical PDF/text documents ingested yet in local SQLite bank for this exam and subject."]
            ),
        },
        {
            "number": 6,
            "title": "Extraction Methodology (Bilingual English-Only Protocol)",
            "content": (
                "Text-based PDFs are parsed page-by-page via pypdf; image/scanned PDFs trigger Gemini Multimodal OCR. "
                "For bilingual Hindi+English papers, the extractor isolates and preserves verbatim English wording, symbols, MCQ options, equations, and diagram descriptions "
                "while discarding Devanagari Hindi text without ever translating Hindi into English. Any page missing English text, containing residual Devanagari characters inline, "
                "or scoring extractionConfidence < 0.72 is quarantined as 'flagged_uncertain' inside the side-by-side preview/review queue rather than guessed."
            ),
        },
        {
            "number": 7,
            "title": "Verification Methodology",
            "content": (
                "Three-layer academic verification: (1) Bilingual English-only script & confidence audit; (2) Human/reviewer sign-off tracking in SQLite (`verified` / `pending_review` / `flagged_uncertain` / `rejected`); "
                "(3) Pre-export deterministic mathematical (SymPy) and Physics (SI units, dimensional bounds, formula relations) verification plus T=0 adversarial critic checking."
            ),
        },
        {
            "number": 8,
            "title": "Chapter-Wise Question Distribution",
            "items": (
                [
                    f"{c['chapter']}: {c['questionCount']} PYQ(s), {c['totalMarks']}M cumulative ({c['sharePercent']}% of bank), years seen: {c['yearsSeen']}"
                    for c in (evidence.get("chapterDistribution") or [])
                ]
                or (
                    [
                        f"Official Reference Unit — {u['unit']}: {u['marks']} Marks ({u.get('allocation', '')}) [Awaiting local PYQ PDF ingestion]"
                        for u in official_w
                    ]
                    if official_w
                    else ["Insufficient historical data in local PYQ Bank."]
                )
            ),
        },
        {
            "number": 9,
            "title": "Topic-Wise Question Distribution",
            "items": (
                [
                    f"{t['chapter']} -> {t['topic']}: {t['questionCount']} record(s), years: {t['yearsSeen']}"
                    for t in (evidence.get("topicDistribution") or [])[:20]
                ]
                or ["Insufficient historical data — upload past papers to build topic-level historical distribution."]
            ),
        },
        {
            "number": 10,
            "title": "Frequently Recurring Questions (Exact & Variant Clusters)",
            "items": (
                [
                    f"[{cl['appearances']} appearance(s) | Years: {cl['years']} | {cl['chapter']}] {cl['canonicalQuestion']}"
                    for cl in (evidence.get("variationClusters") or [])[:15]
                ]
                or ["Insufficient multi-year overlap records in local PYQ Bank to compute recurring question clusters."]
            ),
        },
        {
            "number": 11,
            "title": "Frequently Recurring Concepts",
            "items": (
                [
                    f"{cf['concept']}: {cf['totalVerifiedAppearances']} verified year(s) ({cf['yearsList']}) — {cf['frequencyPercent']}% ({cf['calculationNote']})"
                    for cf in (evidence.get("conceptFrequencies") or [])[:15]
                ]
                or ["Insufficient historical data to list verified recurring concepts."]
            ),
        },
        {
            "number": 12,
            "title": "Historical Frequency Analysis & Calculation Method",
            "content": (
                f"Status: {evidence.get('status')}. Calculation Method: {evidence.get('calculationMethod')} "
                "Duplicate document uploads carrying identical content fingerprint, year, and set code are automatically deduplicated so they never inflate counts. "
                "No speculative probability guarantees (e.g., '95% guaranteed to appear') are generated."
            ),
        },
        {
            "number": 13,
            "title": "Question-Selection Methodology",
            "content": (
                "Candidate selection filters out deleted/rationalized syllabus topics first, avoids flagged/incomplete OCR rows, ranks records according to each target mode's pedagogical weights, "
                "and runs structural + token Jaccard deduplication (`detect_intra_paper_redundancy`) so concepts (such as relation equivalence proofs vs MCQs) are never trivially repeated inside the same paper."
            ),
        },
        {
            "number": 14,
            "title": "Methodology for Each of the Five Sample-Paper Modes",
            "items": [
                f"{m['setLabel']} — {m['modeName']}: {m['purpose']} Selection logic: {m['methodology']}"
                for m in FIVE_MODES_META
            ]
            + (
                [
                    f"Generated Set Summary — {p['setLabel']} ({p['mode']}): QA Score {p['score']}/100 ({p['statusLabel']}), Verified={p['verificationStats'].get('independentlyVerified', 0)}, ManualReview={p['verificationStats'].get('manualReviewNeeded', 0)}, PYQBankMatches={p['verificationStats'].get('verifiedPyqBankMatches', 0)}."
                    for p in qa_summary["papers"]
                ]
            ),
        },
        {
            "number": 15,
            "title": "Syllabus and Examination-Pattern Verification",
            "content": (
                f"Validated deterministically against `{exam_name} {subject}` rules for `{appearing_year}` via `exam_configs.validate_pattern_compliance`. "
                f"Deleted/Rationalized topic guards active ({len(del_info['labels'])} rule groups): "
                + (", ".join(del_info["labels"]) if del_info["labels"] else "None documented for this exam/subject.")
            ),
        },
        {
            "number": 16,
            "title": "Answer-Verification Process",
            "content": (
                f"Mathematics uses SymPy symbolic checks (`diff`, indefinite & definite `integrate`, `limit`, `Matrix.det`, scalar vector projections, probability [0,1] bounds, numeric step equality, and MCQ option equivalence). "
                f"Physics verifies derivation step presence, SI unit annotations, Ohm's law, Capacitor energy, Transformer ratios, Optical & AC physical bounds, and numeric equation consistency. "
                f"Complex proofs or qualitative explanations that cannot be solved purely symbolically are explicitly marked `manual_review` ('Flagged for Academic Review') rather than rubber-stamped. "
                f"Bundle totals across {qa_summary['paperCount']} paper(s): Average QA Score = {qa_summary['averageQualityScore']}/100 | "
                f"Deterministically Verified = {qa_summary['totals']['independentlyVerified']} | Flagged for Academic Review = {qa_summary['totals']['flaggedForAcademicReview']} | Failed = {qa_summary['totals']['failedVerification']}."
            ),
        },
        {
            "number": 17,
            "title": "Research Limitations",
            "items": [
                f"Local archive dependency: Current verified corpus has {evidence.get('verifiedQuestionCount', 0)} question(s) across {evidence.get('verifiedPaperCount', 0)} paper(s). Where fewer than 2 papers exist, historical frequencies are explicitly suppressed as 'Insufficient historical data'.",
                "AI-synthesized practice items: Any question without a matching record in the local Verified Historical Question Bank is transparently tagged as 'Newly AI-generated question' / 'AI Practice' and MUST NOT be cited as an official historical PYQ.",
                "Symbolic verification scope: Open-ended proofs, 3D geometry verbal constructions, and circuit diagram interpretations not expressible as algebraic/calculus expressions require human academic sign-off (`manual_review`).",
                "Practice Material Disclaimer: Generated papers and 'SUGGESTED ANSWER KEY AND DETAILED SOLUTIONS' represent academic practice research outputs and not official board examination papers or official marking schemes.",
            ],
        },
    ]

    return {
        "reportTitle": f"Academic Research Report — {exam_name} {subject} ({appearing_year})",
        "institution": "PYQIFY Research Studio",
        "generatedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "exam": exam_name,
        "subject": subject,
        "appearingYear": appearing_year,
        "evidenceSummary": evidence,
        "qaSummary": qa_summary,
        "sections": sections,
    }


def render_research_report_markdown(report: dict[str, Any]) -> str:
    """Render the 17-section Research Report + Deliverable 6 QA summary cleanly as Markdown."""
    lines = [
        f"# {report.get('reportTitle', 'Academic Research Report')}",
        f"**Research Context:** {report.get('institution', '')}  ",
        f"**Generated:** {report.get('generatedAtUtc', '')}",
        "",
    ]
    for sec in report.get("sections") or []:
        lines.append(f"## {sec['number']}. {sec['title']}")
        if sec.get("content"):
            lines.append(sec["content"])
        for it in sec.get("items") or []:
            lines.append(f"- {it}")
        lines.append("")

    qa = report.get("qaSummary") or {}
    if qa.get("papers"):
        lines.extend(["---", "## Deliverable 6: Quality-Assurance Summary", f"- **Bundle Average Score:** {qa.get('averageQualityScore', 0)} / 100 | **All Ready:** {qa.get('allReady', False)}", ""])
        for p in qa["papers"]:
            lines.append(f"### {p['setLabel']} ({p['mode']}) — {p['score']}/100 ({p['statusLabel']})")
            if p.get("criticalErrors"):
                for ce in p["criticalErrors"]:
                    lines.append(f"  - CRITICAL: {ce}")
            else:
                lines.append("  - Zero critical blockers detected.")
            for w in (p.get("warnings") or [])[:8]:
                lines.append(f"  - Warning: {w}")
            lines.append("")
    return "\n".join(lines)
