"""
Modular Examination Pattern, Blueprint & Session Syllabus Configuration Engine for PYQIFY.

Supports:
- CBSE Class 10 & Class 12 (Priority: 12th CBSE Mathematics & 12th CBSE Physics)
- JKBOSE Class 10, Class 11 & Class 12 (Annual/Biannual, Soft/Hard Zone)
- NCERT Class 6 to Class 12 (Chapter-wise exercises & exemplar mastery)
- Competitive Exams: JEE Main, JEE Advanced, NEET UG, CUET UG, GATE, Custom
"""

from __future__ import annotations

import re
from typing import Any


EXAM_CATALOG: list[dict[str, Any]] = [
    {
        "id": "12th-cbse",
        "name": "12th CBSE",
        "category": "Class 12th Board Exams",
        "conductingBody": "Central Board of Secondary Education (CBSE)",
        "defaultMarks": 70,
        "durationMinutes": 180,
        "markingScheme": "No negative marking; MCQs, Assertion-Reason, VSA, SA, Case-Study & Long Answer",
        "subjects": [
            "Mathematics",
            "Physics",
            "Chemistry",
            "Biology",
            "English Core",
            "Computer Science",
            "Accountancy",
            "Economics",
            "Business Studies",
        ],
        "notes": "Official CBSE session blueprint with rationalized NCERT syllabus, unit marks & internal OR rules.",
    },
    {
        "id": "10th-cbse",
        "name": "10th CBSE",
        "category": "Class 10th Board Exams",
        "conductingBody": "Central Board of Secondary Education (CBSE)",
        "defaultMarks": 80,
        "durationMinutes": 180,
        "markingScheme": "50% Competency-focused, MCQs, Assertion-Reason, Short, Long & Case Studies",
        "subjects": [
            "Mathematics (Standard)",
            "Mathematics (Basic)",
            "Science",
            "Social Science",
            "English Language & Literature",
        ],
        "notes": "CBSE Class 10 Standard/Basic official 80-mark 5-section pattern & rationalized NCERT scope.",
    },
    {
        "id": "12th-jkbose",
        "name": "12th JKBOSE",
        "category": "JKBOSE Board Exams",
        "conductingBody": "J&K Board of School Education (JKBOSE)",
        "defaultMarks": 70,
        "durationMinutes": 180,
        "markingScheme": "No negative marking; Objective/MCQs, VSA, SA & Long Answer with internal choices",
        "subjects": [
            "Physics",
            "Chemistry",
            "Mathematics",
            "Biology",
            "English",
            "Computer Science",
            "Economics",
            "Accountancy",
        ],
        "notes": "Covers Soft Zone & Hard Zone annual/biannual papers, JKBOSE 4-section blueprint.",
    },
    {
        "id": "11th-jkbose",
        "name": "11th JKBOSE",
        "category": "JKBOSE Board Exams",
        "conductingBody": "J&K Board of School Education (JKBOSE)",
        "defaultMarks": 70,
        "durationMinutes": 180,
        "markingScheme": "No negative marking; JKBOSE Class 11 Annual/Biannual Objective, VSA, SA & Long Answer",
        "subjects": [
            "Physics",
            "Chemistry",
            "Mathematics",
            "Biology",
            "English",
            "Computer Science",
            "Economics",
            "Accountancy",
        ],
        "notes": "Covers JKBOSE Class 11 annual/biannual Soft & Hard Zone curriculum.",
    },
    {
        "id": "10th-jkbose",
        "name": "10th JKBOSE",
        "category": "JKBOSE Board Exams",
        "conductingBody": "J&K Board of School Education (JKBOSE)",
        "defaultMarks": 80,
        "durationMinutes": 180,
        "markingScheme": "No negative marking; Objective, Short & Long Answer with JKBOSE unit-wise marks",
        "subjects": [
            "Mathematics",
            "Science (Physics, Chemistry, Bio)",
            "Social Science",
            "English",
        ],
        "notes": "Covers JKBOSE Class 10 Soft & Hard Zone annual/biannual previous year sets.",
    },
    {
        "id": "ncert-6-12",
        "name": "NCERT (Class 6–12)",
        "category": "NCERT Textbook & Exemplar",
        "conductingBody": "NCERT",
        "defaultMarks": 50,
        "durationMinutes": 90,
        "markingScheme": "Chapter-wise Concept Check, NCERT Exercise Drills, Exemplar & Competency Problems",
        "subjects": [
            "Class 12 Mathematics",
            "Class 12 Physics",
            "Class 12 Chemistry",
            "Class 12 Biology",
            "Class 11 Mathematics",
            "Class 11 Physics",
            "Class 11 Chemistry",
            "Class 10 Mathematics",
            "Class 10 Science",
            "Class 9 Mathematics",
            "Class 9 Science",
            "Class 8 Mathematics",
            "Class 8 Science",
            "Class 7 Mathematics",
            "Class 7 Science",
            "Class 6 Mathematics",
            "Class 6 Science",
        ],
        "notes": "NCERT textbook exercises, solved examples, Exemplar problems & concept reinforcement (Classes 6–12).",
    },
    {
        "id": "jee-main",
        "name": "JEE Main",
        "category": "National Competitive Exams",
        "conductingBody": "National Testing Agency (NTA)",
        "defaultMarks": 300,
        "durationMinutes": 180,
        "markingScheme": "+4 correct, -1 incorrect (20 Single-Choice MCQs + 5 Compulsory Numericals per subject)",
        "subjects": [
            "All Subjects (PCM Combined)",
            "Physics",
            "Chemistry",
            "Mathematics",
        ],
        "notes": "NTA Paper 1 (B.E./B.Tech) pattern — Section A MCQs + Section B Numericals (zero internal choices).",
    },
    {
        "id": "jee-advanced",
        "name": "JEE Advanced",
        "category": "National Competitive Exams",
        "conductingBody": "IITs (Rotational)",
        "defaultMarks": 180,
        "durationMinutes": 180,
        "markingScheme": "Variable: Single-Correct (+3/-1), Multi-Correct (+4/-2 with partial +1), Numerical (+4/0), Matrix Match",
        "subjects": [
            "All Subjects (PCM Combined)",
            "Physics",
            "Chemistry",
            "Mathematics",
        ],
        "notes": "Paper 1 / Paper 2 IIT pattern with multi-concept derivations, partial marking & zero CBSE formatting.",
    },
    {
        "id": "neet-ug",
        "name": "NEET UG",
        "category": "National Competitive Exams",
        "conductingBody": "National Testing Agency (NTA)",
        "defaultMarks": 720,
        "durationMinutes": 180,
        "markingScheme": "+4 correct, -1 incorrect (180 compulsory NCERT-line MCQs; 45 per section)",
        "subjects": [
            "All Subjects (PCB Combined)",
            "Biology (Botany & Zoology)",
            "Physics",
            "Chemistry",
        ],
        "notes": "NTA NEET UG pattern (2025+ compulsory 180 MCQs across Physics, Chemistry, Botany, Zoology).",
    },
    {
        "id": "12th-isc",
        "name": "12th ISC",
        "category": "Other Board Exams",
        "conductingBody": "CISCE",
        "defaultMarks": 70,
        "durationMinutes": 180,
        "markingScheme": "Section A (Objective/Short) + Section B/C (Analytical & Descriptive)",
        "subjects": [
            "Physics",
            "Chemistry",
            "Mathematics",
            "Biology",
            "English Literature",
            "Computer Science",
            "Commerce",
            "Economics",
        ],
        "notes": "Tracks CISCE specimen and previous year paper distributions.",
    },
    {
        "id": "cuet-ug",
        "name": "CUET UG",
        "category": "National Competitive Exams",
        "conductingBody": "National Testing Agency (NTA)",
        "defaultMarks": 250,
        "durationMinutes": 60,
        "markingScheme": "+5 correct, -1 incorrect (50 compulsory NCERT Class 12 Domain MCQs)",
        "subjects": [
            "Physics",
            "Chemistry",
            "Mathematics",
            "Biology",
            "Accountancy",
            "Economics",
            "General Test",
            "English",
        ],
        "notes": "NTA CUET UG domain MCQ format.",
    },
    {
        "id": "gate",
        "name": "GATE",
        "category": "National Competitive Exams",
        "conductingBody": "IISc / IITs",
        "defaultMarks": 100,
        "durationMinutes": 180,
        "markingScheme": "+1/+2 marks; -1/3 or -2/3 negative for MCQs, 0 negative for MSQ/NAT",
        "subjects": [
            "Computer Science & IT (CS)",
            "Data Science & AI (DA)",
            "Electronics & Comm. (EC)",
            "Mechanical Engineering (ME)",
            "Electrical Engineering (EE)",
        ],
        "notes": "Analyzes 10-year IIT/IISc GATE paper topic distribution & NAT/MSQ ratios.",
    },
    {
        "id": "custom",
        "name": "Custom Exam (Specify Any Exam)",
        "category": "Custom",
        "conductingBody": "User Specified",
        "defaultMarks": 100,
        "durationMinutes": 180,
        "markingScheme": "Detected from official authority blueprint",
        "subjects": ["General / Full Syllabus"],
        "notes": "Enter any board, state, university, or competitive exam name.",
    },
]


CBSE_12_MATH_CHAPTERS: list[dict[str, Any]] = [
    {"number": 1, "chapter": "Relations and Functions", "unit": "Unit I: Relations and Functions", "topics": ["Types of relations (reflexive, symmetric, transitive, equivalence)", "One-one and onto functions"]},
    {"number": 2, "chapter": "Inverse Trigonometric Functions", "unit": "Unit I: Relations and Functions", "topics": ["Principal value branches", "Elementary properties and graphs of sin⁻¹, cos⁻¹, tan⁻¹"]},
    {"number": 3, "chapter": "Matrices", "unit": "Unit II: Algebra", "topics": ["Matrix operations & transpose", "Symmetric & skew-symmetric matrices", "Invertible matrices"]},
    {"number": 4, "chapter": "Determinants", "unit": "Unit II: Algebra", "topics": ["Determinants up to order 3×3", "Area of triangle, minors & cofactors", "Adjoint, inverse & solving linear equations AX = B"]},
    {"number": 5, "chapter": "Continuity and Differentiability", "unit": "Unit III: Calculus", "topics": ["Continuity & differentiability", "Chain rule, implicit, parametric, logarithmic differentiation", "Second order derivatives"]},
    {"number": 6, "chapter": "Applications of Derivatives", "unit": "Unit III: Calculus", "topics": ["Rate of change", "Increasing/decreasing functions", "Local maxima/minima & absolute extrema"]},
    {"number": 7, "chapter": "Integrals", "unit": "Unit III: Calculus", "topics": ["Integration by substitution, partial fractions, by parts", "Special integrals", "Definite integrals & properties"]},
    {"number": 8, "chapter": "Applications of Integrals", "unit": "Unit III: Calculus", "topics": ["Area under simple curves (lines, circles, parabolas, ellipses)"]},
    {"number": 9, "chapter": "Differential Equations", "unit": "Unit III: Calculus", "topics": ["Order and degree", "Variable separable, homogeneous differential equations", "Linear differential equations dy/dx + Py = Q"]},
    {"number": 10, "chapter": "Vector Algebra", "unit": "Unit IV: Vectors and Three-Dimensional Geometry", "topics": ["Magnitude, direction cosines/ratios", "Dot product & scalar/vector projection", "Cross product & area of triangle/parallelogram"]},
    {"number": 11, "chapter": "Three-Dimensional Geometry", "unit": "Unit IV: Vectors and Three-Dimensional Geometry", "topics": ["Direction cosines/ratios of a line", "Cartesian & vector equations of a line", "Shortest distance between skew/parallel lines, angle between lines"]},
    {"number": 12, "chapter": "Linear Programming", "unit": "Unit V: Linear Programming", "topics": ["Mathematical formulation of LPP", "Graphical method of feasible region & corner-point optimization"]},
    {"number": 13, "chapter": "Probability", "unit": "Unit VI: Probability", "topics": ["Conditional probability & multiplication theorem", "Independent events", "Bayes' theorem & random variable mean"]},
]


CBSE_12_PHYSICS_CHAPTERS: list[dict[str, Any]] = [
    {"number": 1, "chapter": "Electric Charges and Fields", "unit": "Unit I & II: Electrostatics + Current Electricity", "topics": ["Coulomb's law", "Electric dipole field & torque", "Gauss's theorem & applications"]},
    {"number": 2, "chapter": "Electrostatic Potential and Capacitance", "unit": "Unit I & II: Electrostatics + Current Electricity", "topics": ["Equipotential surfaces", "Potential energy of dipole/system", "Parallel plate capacitor, series/parallel, dielectric & energy"]},
    {"number": 3, "chapter": "Current Electricity", "unit": "Unit I & II: Electrostatics + Current Electricity", "topics": ["Drift velocity & mobility", "Internal resistance & cells", "Kirchhoff's rules & Wheatstone bridge"]},
    {"number": 4, "chapter": "Moving Charges and Magnetism", "unit": "Unit III & IV: Magnetic Effects of Current & Magnetism + EMI & AC", "topics": ["Biot-Savart law", "Ampere's circuital law & solenoid", "Force between parallel conductors & moving coil galvanometer"]},
    {"number": 5, "chapter": "Magnetism and Matter", "unit": "Unit III & IV: Magnetic Effects of Current & Magnetism + EMI & AC", "topics": ["Bar magnet dipole torque", "Dia-, para- & ferromagnetic materials"]},
    {"number": 6, "chapter": "Electromagnetic Induction", "unit": "Unit III & IV: Magnetic Effects of Current & Magnetism + EMI & AC", "topics": ["Faraday's & Lenz's law", "Motional EMF", "Self & mutual inductance"]},
    {"number": 7, "chapter": "Alternating Current", "unit": "Unit III & IV: Magnetic Effects of Current & Magnetism + EMI & AC", "topics": ["RMS current/voltage", "Series LCR impedance & resonance", "Power factor & transformer"]},
    {"number": 8, "chapter": "Electromagnetic Waves", "unit": "Unit V & VI: Electromagnetic Waves + Optics", "topics": ["Displacement current", "Transverse EM wave & E/B ratio", "EM spectrum applications"]},
    {"number": 9, "chapter": "Ray Optics and Optical Instruments", "unit": "Unit V & VI: Electromagnetic Waves + Optics", "topics": ["Mirror/lensmaker formula", "Total internal reflection & prism deviation", "Compound microscope & astronomical telescope"]},
    {"number": 10, "chapter": "Wave Optics", "unit": "Unit V & VI: Electromagnetic Waves + Optics", "topics": ["Huygens' principle reflection/refraction", "YDSE fringe width & interference", "Single-slit diffraction"]},
    {"number": 11, "chapter": "Dual Nature of Radiation and Matter", "unit": "Unit VII & VIII: Dual Nature of Radiation & Matter + Atoms & Nuclei", "topics": ["Einstein's photoelectric equation & stopping potential", "de Broglie wavelength"]},
    {"number": 12, "chapter": "Atoms", "unit": "Unit VII & VIII: Dual Nature of Radiation & Matter + Atoms & Nuclei", "topics": ["Rutherford alpha scattering & distance of closest approach", "Bohr's model radii, energy levels & hydrogen spectrum"]},
    {"number": 13, "chapter": "Nuclei", "unit": "Unit VII & VIII: Dual Nature of Radiation & Matter + Atoms & Nuclei", "topics": ["Nuclear density", "Mass defect, binding energy per nucleon", "Fission and fusion"]},
    {"number": 14, "chapter": "Semiconductor Electronics: Materials, Devices and Simple Circuits", "unit": "Unit IX: Electronic Devices", "topics": ["Intrinsic/extrinsic n-type & p-type semiconductors", "p-n junction I-V characteristics", "Half-wave & full-wave rectifier"]},
]


OFFICIAL_CBSE_WEIGHTAGES: dict[tuple[str, str], list[dict[str, Any]]] = {
    ("12th cbse", "physics"): [
        {"unit": "Unit I & II: Electrostatics + Current Electricity", "chapters": ["Electric Charges and Fields", "Electrostatic Potential and Capacitance", "Current Electricity"], "marks": 16, "allocation": "3×1M + 1×2M + 2×3M + 1×5M"},
        {"unit": "Unit III & IV: Magnetic Effects of Current & Magnetism + EMI & AC", "chapters": ["Moving Charges and Magnetism", "Magnetism and Matter", "Electromagnetic Induction", "Alternating Current"], "marks": 17, "allocation": "4×1M + 1×2M + 2×3M + 1×5M"},
        {"unit": "Unit V & VI: Electromagnetic Waves + Optics", "chapters": ["Electromagnetic Waves", "Ray Optics and Optical Instruments", "Wave Optics"], "marks": 18, "allocation": "4×1M + 1×2M + 1×3M + 1×4M + 1×5M"},
        {"unit": "Unit VII & VIII: Dual Nature of Radiation & Matter + Atoms & Nuclei", "chapters": ["Dual Nature of Radiation and Matter", "Atoms", "Nuclei"], "marks": 12, "allocation": "3×1M + 1×2M + 1×3M + 1×4M"},
        {"unit": "Unit IX: Electronic Devices", "chapters": ["Semiconductor Electronics: Materials, Devices and Simple Circuits"], "marks": 7, "allocation": "2×1M + 1×2M + 1×3M"},
    ],
    ("12th cbse", "chemistry"): [
        {"unit": "Solutions", "chapters": ["Solutions"], "marks": 7, "allocation": "2×1M + 1×2M + 1×3M"},
        {"unit": "Electrochemistry", "chapters": ["Electrochemistry"], "marks": 9, "allocation": "1×1M + 1×3M + 1×5M"},
        {"unit": "Chemical Kinetics", "chapters": ["Chemical Kinetics"], "marks": 7, "allocation": "2×1M + 1×5M"},
        {"unit": "d- and f-Block Elements", "chapters": ["d- and f-Block Elements"], "marks": 7, "allocation": "2×1M + 1×2M + 1×3M"},
        {"unit": "Coordination Compounds", "chapters": ["Coordination Compounds"], "marks": 7, "allocation": "1×1M + 1×2M + 1×4M"},
        {"unit": "Haloalkanes and Haloarenes", "chapters": ["Haloalkanes and Haloarenes"], "marks": 6, "allocation": "1×1M + 1×2M + 1×3M"},
        {"unit": "Alcohols, Phenols and Ethers", "chapters": ["Alcohols, Phenols and Ethers"], "marks": 6, "allocation": "3×1M + 1×3M"},
        {"unit": "Aldehydes, Ketones and Carboxylic Acids", "chapters": ["Aldehydes, Ketones and Carboxylic Acids"], "marks": 8, "allocation": "1×3M + 1×5M"},
        {"unit": "Amines", "chapters": ["Amines"], "marks": 6, "allocation": "1×1M + 1×2M + 1×3M"},
        {"unit": "Biomolecules", "chapters": ["Biomolecules"], "marks": 7, "allocation": "3×1M + 1×4M"},
    ],
    ("12th cbse", "mathematics"): [
        {"unit": "Unit I: Relations and Functions", "chapters": ["Relations and Functions", "Inverse Trigonometric Functions"], "marks": 8, "allocation": "3×1M + 1×2M + 1×3M"},
        {"unit": "Unit II: Algebra", "chapters": ["Matrices", "Determinants"], "marks": 10, "allocation": "3×1M + 1×2M + 1×5M"},
        {"unit": "Unit III: Calculus", "chapters": ["Continuity and Differentiability", "Applications of Derivatives", "Integrals", "Applications of Integrals", "Differential Equations"], "marks": 35, "allocation": "8×1M + 2×2M + 3×3M + 2×5M + 1×4M"},
        {"unit": "Unit IV: Vectors and Three-Dimensional Geometry", "chapters": ["Vector Algebra", "Three-Dimensional Geometry"], "marks": 14, "allocation": "3×1M + 1×2M + 1×5M + 1×4M"},
        {"unit": "Unit V: Linear Programming", "chapters": ["Linear Programming"], "marks": 5, "allocation": "2×1M + 1×3M"},
        {"unit": "Unit VI: Probability", "chapters": ["Probability"], "marks": 8, "allocation": "1×1M + 1×3M + 1×4M"},
    ],
    ("12th cbse", "biology"): [
        {"unit": "Unit VI: Reproduction", "chapters": ["Sexual Reproduction in Flowering Plants", "Human Reproduction", "Reproductive Health"], "marks": 16, "allocation": "4×1M + 1×2M + 2×3M + 1×4M"},
        {"unit": "Unit VII: Genetics and Evolution", "chapters": ["Principles of Inheritance and Variation", "Molecular Basis of Inheritance", "Evolution"], "marks": 20, "allocation": "3×1M + 1×2M + 2×3M + 1×4M + 1×5M"},
        {"unit": "Unit VIII: Biology and Human Welfare", "chapters": ["Human Health and Diseases", "Microbes in Human Welfare"], "marks": 12, "allocation": "3×1M + 2×2M + 1×5M"},
        {"unit": "Unit IX: Biotechnology and its Applications", "chapters": ["Biotechnology - Principles and Processes", "Biotechnology and its Applications"], "marks": 12, "allocation": "2×1M + 1×2M + 1×3M + 1×5M"},
        {"unit": "Unit X: Ecology and Environment", "chapters": ["Organisms and Populations", "Ecosystem", "Biodiversity and Conservation"], "marks": 10, "allocation": "4×1M + 2×3M"},
    ],
    ("12th cbse", "computer science"): [
        {"unit": "Unit 1: Computational Thinking and Programming - 2 (Python)", "chapters": ["Functions, File Handling, Stack (Data Structures)"], "marks": 40},
        {"unit": "Unit 2: Computer Networks", "chapters": ["Computer Networks"], "marks": 10},
        {"unit": "Unit 3: Database Management", "chapters": ["SQL & Python-MySQL Connectivity"], "marks": 20},
    ],
    ("12th cbse", "accountancy"): [
        {"unit": "Part A Unit 1: Accounting for Partnership Firms", "chapters": ["Partnership Fundamentals, Goodwill, Admission, Retirement, Death, Dissolution"], "marks": 36},
        {"unit": "Part A Unit 2: Accounting for Companies", "chapters": ["Share Capital, Debentures"], "marks": 24},
        {"unit": "Part B Unit 3: Analysis of Financial Statements", "chapters": ["Financial Statements & Ratio Analysis"], "marks": 12},
        {"unit": "Part B Unit 4: Cash Flow Statement", "chapters": ["Cash Flow Statement"], "marks": 8},
    ],
    ("12th cbse", "economics"): [
        {"unit": "Part A: National Income and Related Aggregates", "chapters": ["National Income"], "marks": 10},
        {"unit": "Part A: Money and Banking", "chapters": ["Money and Banking"], "marks": 6},
        {"unit": "Part A: Determination of Income and Employment", "chapters": ["Aggregate Demand & Multiplier"], "marks": 12},
        {"unit": "Part A: Government Budget and the Economy", "chapters": ["Government Budget"], "marks": 6},
        {"unit": "Part A: Balance of Payments", "chapters": ["Balance of Payments & Foreign Exchange"], "marks": 6},
        {"unit": "Part B: Development Experience (1947-90) & Reforms since 1991", "chapters": ["Indian Economy 1947-1991 & LPG Reforms"], "marks": 12},
        {"unit": "Part B: Current Challenges Facing Indian Economy", "chapters": ["Human Capital, Rural Dev, Employment, Sustainable Dev"], "marks": 20},
        {"unit": "Part B: Development Experience - Comparison with Neighbours", "chapters": ["India, China, Pakistan Comparison"], "marks": 8},
    ],
    ("12th cbse", "business studies"): [
        {"unit": "Part A: Nature, Principles & Business Environment", "chapters": ["Management, Principles, Business Environment"], "marks": 16},
        {"unit": "Part A: Planning & Organising", "chapters": ["Planning", "Organising"], "marks": 14},
        {"unit": "Part A: Staffing, Directing & Controlling", "chapters": ["Staffing", "Directing", "Controlling"], "marks": 20},
        {"unit": "Part B: Financial Management & Financial Markets", "chapters": ["Financial Management", "Financial Markets"], "marks": 15},
        {"unit": "Part B: Marketing Management & Consumer Protection", "chapters": ["Marketing Management", "Consumer Protection"], "marks": 15},
    ],
    ("10th cbse", "science"): [
        {"unit": "Unit I: Chemical Substances - Nature and Behaviour", "chapters": ["Chemical Reactions, Acids/Bases, Metals/Non-metals, Carbon Compounds"], "marks": 25},
        {"unit": "Unit II: World of Living", "chapters": ["Life Processes, Control & Coordination, Reproduction, Heredity"], "marks": 25},
        {"unit": "Unit III: Effects of Current", "chapters": ["Electricity", "Magnetic Effects of Electric Current"], "marks": 13},
        {"unit": "Unit IV: Natural Phenomena", "chapters": ["Light - Reflection and Refraction", "Human Eye and Colourful World"], "marks": 12},
        {"unit": "Unit V: Natural Resources", "chapters": ["Our Environment"], "marks": 5},
    ],
    ("10th cbse", "mathematics"): [
        {"unit": "Unit I: Number Systems", "chapters": ["Real Numbers"], "marks": 6},
        {"unit": "Unit II: Algebra", "chapters": ["Polynomials, Linear Equations, Quadratic Equations, Arithmetic Progressions"], "marks": 20},
        {"unit": "Unit III: Coordinate Geometry", "chapters": ["Coordinate Geometry"], "marks": 6},
        {"unit": "Unit IV: Geometry", "chapters": ["Triangles", "Circles"], "marks": 15},
        {"unit": "Unit V: Trigonometry", "chapters": ["Intro to Trigonometry, Identities, Heights & Distances"], "marks": 12},
        {"unit": "Unit VI: Mensuration", "chapters": ["Areas Related to Circles, Surface Areas and Volumes"], "marks": 10},
        {"unit": "Unit VII: Statistics and Probability", "chapters": ["Statistics", "Probability"], "marks": 11},
    ],
}


DELETED_CBSE_TOPICS: dict[tuple[str, str], dict[str, list[str]]] = {
    ("12th cbse", "physics"): {
        "labels": [
            "Cyclotron", "Van de Graaff generator", "Potentiometer", "Metre bridge",
            "Carbon resistor colour code", "Earth's magnetism (angle of dip/declination)",
            "Davisson-Germer experiment", "Radioactivity / α-β-γ decay law / half-life / mean life",
            "Transistors (amplifier/oscillator/switch)", "Zener diode as voltage regulator", "Logic gates",
        ],
        "patterns": [
            r"\bcyclotron\b", r"\bvan de graaff\b", r"\bpotentiometer\b",
            r"\bmet(?:re|er)\s+bridge\b", r"\bdavisson[\s\-]+germer\b",
            r"\b(?:alpha|beta|gamma)\s+decay\b|\bhalf[\s\-]+life\b|\bdecay\s+constant\b|\bradioactive\s+decay\s+law\b",
            r"\b(?:angle\s+of\s+dip|magnetic\s+declination|earth(?:'s)?\s+magnetism)\b",
            r"\bzener\s+diode\b|\bvoltage\s+regulator\b|\btransistor\b|\blogic\s+gates?\b|\b(?:and|or|nand|nor|not)\s+gate\b",
        ],
    },
    ("12th cbse", "mathematics"): {
        "labels": [
            "Equations of Planes / angle between planes / distance of point from plane",
            "Rolle's Theorem & Lagrange's Mean Value Theorem",
            "Tangents and Normals", "Approximations using differentials",
            "Binary Operations", "Elementary row/column transformations for matrix inverse",
            "Scalar Triple Product", "Bernoulli Trials & Binomial Distribution",
        ],
        "patterns": [
            r"\b(?:equation\s+of\s+(?:a|the|two)\s+planes?|normal\s+vector\s+of\s+plane|angle\s+between\s+(?:two\s+)?planes?|coplanarity\s+of\s+(?:two\s+)?lines|distance\s+of\s+a\s+point\s+from\s+a\s+plane)\b",
            r"\brolle(?:'s)?\s+theorem\b|\blagrange(?:'s)?\s+mean\s+value\b|\bmean\s+value\s+theorem\b",
            r"\bequation\s+of\s+(?:the\s+)?tangent\b|\bequation\s+of\s+(?:the\s+)?normal\b|\btangents?\s+and\s+normals?\b",
            r"\bbinary\s+operation\b",
            r"\belementary\s+(?:row|column)\s+(?:transformation|operation)s?\b",
            r"\bbernoulli\s+trials\b|\bbinomial\s+distribution\b",
            r"\bscalar\s+triple\s+product\b",
        ],
    },
    ("12th cbse", "chemistry"): {
        "labels": [
            "Solid State", "Surface Chemistry", "Metallurgy / Extraction of Metals",
            "p-Block Elements (Groups 15-18)", "Polymers", "Chemistry in Everyday Life",
        ],
        "patterns": [
            r"\bbragg(?:'s)?\s+equation\b|\bschottky\s+defect\b|\bfrenkel\s+defect\b|\bsolid\s+state\b",
            r"\bellingham\s+diagram\b|\bzone\s+refining\b|\bfroth\s+floatation\b",
            r"\bfreundlich\b|\bsurface\s+chemistry\b|\btyndall\s+effect\b",
            r"\b(?:bakelite|nylon[\s\-]?6|buna[\s\-]?s|teflon|polymeri[sz]ation)\b",
            r"\b(?:haber(?:'s)?\s+process|contact\s+process|ostwald\s+process|interhalogen|xenon\s+fluoride)\b",
        ],
    },
    ("10th cbse", "science"): {
        "labels": [
            "Periodic Classification of Elements", "Sources of Energy",
            "Management of Natural Resources", "Electric Motor & Electric Generator (EMI)",
        ],
        "patterns": [
            r"\bdobereiner\b|\bnewland(?:'s)?\s+octaves\b|\bmendeleev\b",
            r"\belectric\s+motor\b|\belectric\s+generator\b|\bfleming(?:'s)?\s+right[\s\-]+hand\b",
        ],
    },
    ("10th cbse", "mathematics"): {
        "labels": [
            "Euclid's Division Lemma", "Cross-Multiplication Method",
            "Frustum of a Cone", "Ogive / Cumulative Frequency Graph", "Geometrical Constructions",
        ],
        "patterns": [
            r"\beuclid(?:'s)?\s+division\s+lemma\b|\bfrustum\s+of\s+a\s+cone\b|\bcross[\s\-]+multiplication\s+method\b|\bogive\b",
        ],
    },
}


STANDARD_AR_OPTIONS: list[str] = [
    "Both Assertion (A) and Reason (R) are true and Reason (R) is the correct explanation of Assertion (A).",
    "Both Assertion (A) and Reason (R) are true, but Reason (R) is NOT the correct explanation of Assertion (A).",
    "Assertion (A) is true, but Reason (R) is false.",
    "Assertion (A) is false, but Reason (R) is true.",
]


def resolve_official_cbse_weightage(exam: str, subject: str) -> list[dict[str, Any]]:
    ex = str(exam or "").lower()
    sub = str(subject or "").lower()
    if "cbse" not in ex:
        return []
    board_key = "12th cbse" if "12th" in ex else "10th cbse" if "10th" in ex else ""
    if not board_key:
        return []
    for (b_key, s_key), table in OFFICIAL_CBSE_WEIGHTAGES.items():
        if b_key == board_key and (s_key in sub or (s_key == "mathematics" and "math" in sub)):
            return table
    return []


def resolve_deleted_topics(exam: str, subject: str, appearing_year: str = "") -> dict[str, list[str]]:
    ex = str(exam or "").lower()
    sub = str(subject or "").lower()
    board_key = ""
    if "cbse" in ex or "ncert" in ex:
        if "12" in ex or "12" in sub:
            board_key = "12th cbse"
        elif "10" in ex or "10" in sub:
            board_key = "10th cbse"
    if not board_key:
        return {"labels": [], "patterns": []}
    for (b_key, s_key), data in DELETED_CBSE_TOPICS.items():
        if b_key == board_key and (s_key in sub or (s_key == "mathematics" and "math" in sub)):
            return data
    return {"labels": [], "patterns": []}


def resolve_prescribed_chapters(exam: str, subject: str) -> list[dict[str, Any]]:
    ex = str(exam or "").lower()
    sub = str(subject or "").lower()
    if "12th cbse" in ex:
        if "math" in sub:
            return CBSE_12_MATH_CHAPTERS
        if "phys" in sub:
            return CBSE_12_PHYSICS_CHAPTERS
    return []


def resolve_exam_blueprint(exam: str, subject: str, appearing_year: str = "", syllabus_ctx: dict = None) -> dict[str, Any]:
    """Return authoritative exam structure, section rules, AR count, internal choice rules & negative marking."""
    ex = str(exam or "").lower()
    sub = str(subject or "").lower()
    yr = str(appearing_year or "2026-27 (Appearing 2027)")

    if "12th cbse" in ex:
        if "math" in sub:
            return {
                "blueprintId": "cbse-12-math-2026-27",
                "authority": "CBSE",
                "totalQuestions": 38,
                "maxMarks": 80,
                "durationMinutes": 180,
                "officialMcqs": 20,
                "negativeMarking": False,
                "strictExactCount": True,
                "assertionReasonNumbers": [19, 20],
                "minAssertionReasonCount": 2,
                "sectionRules": [
                    {"name": "Section A", "questions": 20, "marksEach": 1, "minOr": 0, "arCount": 2, "numbers": list(range(1, 21))},
                    {"name": "Section B", "questions": 5, "marksEach": 2, "minOr": 2, "numbers": list(range(21, 26))},
                    {"name": "Section C", "questions": 6, "marksEach": 3, "minOr": 3, "numbers": list(range(26, 32))},
                    {"name": "Section D", "questions": 4, "marksEach": 5, "minOr": 2, "numbers": list(range(32, 36))},
                    {"name": "Section E", "questions": 3, "marksEach": 4, "minOr": 2, "caseStudy": True, "numbers": list(range(36, 39))},
                ],
                "minTotalOrChoices": 9,
                "sectionsGuide": (
                    f"Exact CBSE Class 12 Mathematics ({yr}) 80-Mark 5-Section Pattern (38 Questions total — STRICT): "
                    "Section A = Q1–Q18 Single-Choice MCQs (1M each) + Q19–Q20 MUST BE Assertion-Reason questions (1M each, each explicitly stating Assertion (A) and Reason (R) with the 4 standard A-R options); "
                    "Section B = Q21–Q25 VSA (2M each) with AT LEAST 2 questions having an internal OR choice (`orQuestion`); "
                    "Section C = Q26–Q31 SA (3M each) with AT LEAST 3 questions having an internal OR choice (`orQuestion`); "
                    "Section D = Q32–Q35 Long Answer (5M each) with AT LEAST 2 questions having an internal OR choice (`orQuestion`); "
                    "Section E = Q36–Q38 Case Study / Source-Based (4M each with connected sub-parts) where AT LEAST 2 case studies include a 2-mark internal OR choice via `orQuestion`."
                ),
            }
        if "phys" in sub:
            return {
                "blueprintId": "cbse-12-physics-2026-27",
                "authority": "CBSE",
                "totalQuestions": 33,
                "maxMarks": 70,
                "durationMinutes": 180,
                "officialMcqs": 16,
                "negativeMarking": False,
                "strictExactCount": True,
                "assertionReasonNumbers": [13, 14, 15, 16],
                "minAssertionReasonCount": 4,
                "sectionRules": [
                    {"name": "Section A", "questions": 16, "marksEach": 1, "minOr": 0, "arCount": 4, "numbers": list(range(1, 17))},
                    {"name": "Section B", "questions": 5, "marksEach": 2, "minOr": 1, "numbers": list(range(17, 22))},
                    {"name": "Section C", "questions": 7, "marksEach": 3, "minOr": 1, "numbers": list(range(22, 29))},
                    {"name": "Section D", "questions": 2, "marksEach": 4, "minOr": 1, "caseStudy": True, "numbers": list(range(29, 31))},
                    {"name": "Section E", "questions": 3, "marksEach": 5, "minOr": 3, "numbers": list(range(31, 34))},
                ],
                "minTotalOrChoices": 6,
                "sectionsGuide": (
                    f"Exact CBSE Class 12 Physics ({yr}) 70-Mark 5-Section Pattern (33 Questions total — STRICT): "
                    "Section A = Q1–Q12 Single-Choice MCQs (1M each) + Q13–Q16 MUST BE Assertion-Reason questions (1M each, stating Assertion (A) and Reason (R) with standard 4 A-R options); "
                    "Section B = Q17–Q21 VSA (2M each, at least 1 with `orQuestion`); "
                    "Section C = Q22–Q28 SA (3M each, at least 1 with `orQuestion`); "
                    "Section D = Q29–Q30 Case Study (4M each, at least 1 with an internal choice `orQuestion` in sub-part); "
                    "Section E = Q31–Q33 Long Answer derivations + numericals (5M each, ALL 3 with `orQuestion` from same unit)."
                ),
            }
        if any(k in sub for k in ("account", "econom", "business", "english")):
            return {
                "blueprintId": "cbse-12-80m-commerce-lang",
                "authority": "CBSE",
                "totalQuestions": 34,
                "maxMarks": 80,
                "durationMinutes": 180,
                "officialMcqs": 20,
                "negativeMarking": False,
                "strictExactCount": True,
                "assertionReasonNumbers": [],
                "minAssertionReasonCount": 0,
                "sectionRules": [],
                "minTotalOrChoices": 4,
                "sectionsGuide": "Exact CBSE 80-Mark Commerce/Humanities/English Pattern (34 questions across 80 marks) with internal OR choices in 3/4/6-mark questions.",
            }
        return {
            "blueprintId": "cbse-12-70m-science",
            "authority": "CBSE",
            "totalQuestions": 33,
            "maxMarks": 70,
            "durationMinutes": 180,
            "officialMcqs": 16,
            "negativeMarking": False,
            "strictExactCount": True,
            "assertionReasonNumbers": [13, 14, 15, 16],
            "minAssertionReasonCount": 4,
            "sectionRules": [],
            "minTotalOrChoices": 5,
            "sectionsGuide": (
                "Exact CBSE 70-Mark 5-Section Science Pattern (33 questions): "
                "Section A = Q1–Q12 MCQs + Q13–Q16 Assertion-Reason (1M); Section B = 5×2M (1 OR); "
                "Section C = 7×3M (1 OR); Section D = 2×4M Case Study (1 OR); Section E = 3×5M (all 3 OR)."
            ),
        }

    if "10th cbse" in ex:
        is_sci = "science" in sub
        is_math = "math" in sub
        total = 39 if is_sci else 38 if is_math else 37
        ar_nums = [17, 18, 19, 20] if is_sci else [19, 20]
        return {
            "blueprintId": f"cbse-10-{sub[:8]}",
            "authority": "CBSE",
            "totalQuestions": total,
            "maxMarks": 80,
            "durationMinutes": 180,
            "officialMcqs": 20,
            "negativeMarking": False,
            "strictExactCount": True,
            "assertionReasonNumbers": ar_nums,
            "minAssertionReasonCount": len(ar_nums),
            "sectionRules": [
                {"name": "Section A", "questions": 20, "marksEach": 1, "minOr": 0, "arCount": len(ar_nums), "numbers": list(range(1, 21))},
                {"name": "Section B", "questions": 6 if is_sci else 5, "marksEach": 2, "minOr": 2},
                {"name": "Section C", "questions": 7 if is_sci else 6, "marksEach": 3, "minOr": 2},
                {"name": "Section D", "questions": 3 if is_sci else 4, "marksEach": 5, "minOr": 2},
                {"name": "Section E", "questions": 3, "marksEach": 4, "minOr": 2, "caseStudy": True},
            ],
            "minTotalOrChoices": 8,
            "sectionsGuide": (
                f"Exact CBSE Class 10 80-Mark 5-Section Pattern ({total} questions): "
                f"Section A = 20 Objective questions of 1M each (including Q{ar_nums[0]}–Q{ar_nums[-1]} Assertion-Reason); "
                "Section B VSA (2M with 2 OR), Section C SA (3M with 2 OR), Section D LA (5M with OR), Section E 3 Case Studies (4M each)."
            ),
        }

    if "jkbose" in ex:
        is_10 = "10" in ex
        if is_10:
            return {
                "blueprintId": "jkbose-10-80m",
                "authority": "JKBOSE",
                "totalQuestions": 28,
                "maxMarks": 80,
                "durationMinutes": 180,
                "officialMcqs": 10,
                "negativeMarking": False,
                "strictExactCount": False,
                "assertionReasonNumbers": [],
                "minAssertionReasonCount": 0,
                "sectionRules": [],
                "minTotalOrChoices": 3,
                "sectionsGuide": "Official JKBOSE Class 10 80-Mark 4-Section Annual/Biannual Pattern (Section A Objective/MCQ 1M, Section B VSA 2M, Section C SA 3M/4M, Section D Long Answer 5M with internal OR choices).",
            }
        is_sci_70 = any(k in sub for k in ("phys", "chem", "bio"))
        if is_sci_70:
            return {
                "blueprintId": f"jkbose-{'11' if '11' in ex else '12'}-science-70m",
                "authority": "JKBOSE",
                "totalQuestions": 31,
                "maxMarks": 70,
                "durationMinutes": 180,
                "officialMcqs": 10,
                "negativeMarking": False,
                "strictExactCount": True,
                "assertionReasonNumbers": [],
                "minAssertionReasonCount": 0,
                "sectionRules": [
                    {"name": "Section A", "questions": 10, "marksEach": 1, "minOr": 0},
                    {"name": "Section B", "questions": 9, "marksEach": 2, "minOr": 0},
                    {"name": "Section C", "questions": 9, "marksEach": 3, "minOr": 0},
                    {"name": "Section D", "questions": 3, "marksEach": 5, "minOr": 3},
                ],
                "minTotalOrChoices": 3,
                "sectionsGuide": (
                    "Exact JKBOSE Class 11/12 70-Mark 4-Section Pattern (31 questions): "
                    "Section A = 10 MCQs (1M); Section B = 9 VSA (2M); Section C = 9 SA (3M); Section D = 3 LA (5M), ALL 3 with `orQuestion`."
                ),
            }
        return {
            "blueprintId": f"jkbose-{'11' if '11' in ex else '12'}-80m",
            "authority": "JKBOSE",
            "totalQuestions": 28,
            "maxMarks": 80,
            "durationMinutes": 180,
            "officialMcqs": 10,
            "negativeMarking": False,
            "strictExactCount": False,
            "assertionReasonNumbers": [],
            "minAssertionReasonCount": 0,
            "sectionRules": [],
            "minTotalOrChoices": 3,
            "sectionsGuide": "Official JKBOSE Class 11/12 80-Mark 4-Section Pattern (Objective 1M, VSA 2M, SA 3M/4M, LA 5M/6M with internal OR choices).",
        }

    if "ncert" in ex:
        return {
            "blueprintId": "ncert-chapter-practice",
            "authority": "NCERT",
            "totalQuestions": 20,
            "maxMarks": 50,
            "durationMinutes": 90,
            "officialMcqs": 6,
            "negativeMarking": False,
            "strictExactCount": False,
            "assertionReasonNumbers": [5, 6],
            "minAssertionReasonCount": 0,
            "sectionRules": [],
            "minTotalOrChoices": 2,
            "sectionsGuide": (
                "NCERT Textbook & Exemplar Mastery Format (Classes 6–12): "
                "Section A = NCERT Concept Check (MCQs + Assertion-Reason, 1M each), "
                "Section B = NCERT In-Text & Exercise Short Drills (2M–3M), "
                "Section C = NCERT Exemplar Application / Analytical Problems (4M–5M with OR choices)."
            ),
        }

    if "jee main" in ex:
        is_all = "all" in sub or "pcm" in sub
        total = 75 if is_all else 25
        return {
            "blueprintId": "nta-jee-main",
            "authority": "NTA",
            "totalQuestions": total,
            "maxMarks": total * 4,
            "durationMinutes": 180 if is_all else 60,
            "officialMcqs": 60 if is_all else 20,
            "negativeMarking": True,
            "strictExactCount": True,
            "assertionReasonNumbers": [],
            "minAssertionReasonCount": 0,
            "sectionRules": [],
            "minTotalOrChoices": 0,
            "sectionsGuide": (
                f"Official NTA JEE Main Pattern ({total} COMPULSORY questions, +4/-1 negative marking, ZERO internal OR choices): "
                f"{60 if is_all else 20} Single-Choice MCQs + {15 if is_all else 5} Numerical Value questions (integer/decimal)."
            ),
        }

    if "jee advanced" in ex:
        is_all = "all" in sub or "pcm" in sub
        total = 54 if is_all else 18
        return {
            "blueprintId": "iit-jee-advanced",
            "authority": "IIT JEE Advanced",
            "totalQuestions": total,
            "maxMarks": 180 if is_all else 60,
            "durationMinutes": 180 if is_all else 60,
            "officialMcqs": 36 if is_all else 12,
            "negativeMarking": True,
            "strictExactCount": False,
            "assertionReasonNumbers": [],
            "minAssertionReasonCount": 0,
            "sectionRules": [],
            "minTotalOrChoices": 0,
            "sectionsGuide": (
                f"Official IIT JEE Advanced Multi-Format Pattern ({total} questions, ZERO internal OR choices): "
                "Single-Correct MCQs (+3/-1), One-or-More-Than-One Correct (+4/-2 partial), Non-Negative Integer / Numerical (+4/0), and Paragraph/Matching Lists."
            ),
        }

    if "neet" in ex:
        is_all = "all" in sub or "pcb" in sub
        total = 90 if "bio" in sub else (45 if not is_all else 180)
        return {
            "blueprintId": "nta-neet-ug",
            "authority": "NTA NEET UG",
            "totalQuestions": total,
            "maxMarks": total * 4,
            "durationMinutes": 180 if is_all else (90 if total == 90 else 45),
            "officialMcqs": total,
            "negativeMarking": True,
            "strictExactCount": True,
            "assertionReasonNumbers": [],
            "minAssertionReasonCount": 0,
            "sectionRules": [],
            "minTotalOrChoices": 0,
            "sectionsGuide": f"Official NTA NEET UG NCERT-Line MCQ Pattern ({total} compulsory Single-Choice MCQs, +4/-1 negative marking, ZERO internal OR choices).",
        }

    if "cuet" in ex:
        return {
            "blueprintId": "nta-cuet-ug",
            "authority": "NTA CUET UG",
            "totalQuestions": 50,
            "maxMarks": 250,
            "durationMinutes": 60,
            "officialMcqs": 50,
            "negativeMarking": True,
            "strictExactCount": True,
            "assertionReasonNumbers": [],
            "minAssertionReasonCount": 0,
            "sectionRules": [],
            "minTotalOrChoices": 0,
            "sectionsGuide": "Official NTA CUET UG NCERT Class 12 Domain Pattern (50 compulsory MCQs, +5/-1 marking).",
        }

    syl_format = (syllabus_ctx or {}).get("paperFormatSummary") or ""
    return {
        "blueprintId": "generic-exam",
        "authority": "Official Authority",
        "totalQuestions": 25,
        "maxMarks": 100,
        "durationMinutes": 180,
        "officialMcqs": 10,
        "negativeMarking": False,
        "strictExactCount": False,
        "assertionReasonNumbers": [],
        "minAssertionReasonCount": 0,
        "sectionRules": [],
        "minTotalOrChoices": 0,
        "sectionsGuide": syl_format or "Follow the official latest exam blueprint, marks distribution, and internal choice rules.",
    }


def _has_ar_structure(q: dict[str, Any]) -> bool:
    text = str(q.get("questionText") or "")
    has_a = bool(re.search(r"\bAssertion\s*(?:\(\s*A\s*\))?\s*:", text, re.IGNORECASE))
    has_r = bool(re.search(r"\bReason\s*(?:\(\s*R\s*\))?\s*:", text, re.IGNORECASE))
    opts = [str(o).lower() for o in (q.get("options") or [])]
    has_ar_opts = len(opts) == 4 and any("explanation" in o for o in opts) and any("assertion" in o for o in opts)
    return has_a and has_r and has_ar_opts


def _question_has_or_choice(q: dict[str, Any]) -> bool:
    or_q = q.get("orQuestion")
    if isinstance(or_q, dict) and str(or_q.get("questionText") or "").strip():
        return True
    text = str(q.get("questionText") or "")
    if re.search(r"\bOR\b", text) and re.search(r"\(\s*i+\s*\)", text):
        return True
    return False


def validate_pattern_compliance(
    paper: dict[str, Any],
    *,
    is_board_standard: bool = True,
    max_mcqs_override: int | None = None,
    question_count_override: int | None = None,
) -> dict[str, Any]:
    """Deterministically validate examination pattern, section rules, Assertion-Reason slots & OR choices."""
    exam = str(paper.get("exam") or "")
    subject = str(paper.get("subject") or "")
    appearing_year = str(paper.get("appearingYear") or "")
    bp = resolve_exam_blueprint(exam, subject, appearing_year)
    cbse_weightage = resolve_official_cbse_weightage(exam, subject) if is_board_standard else []

    errors: list[str] = []
    warnings: list[str] = []

    sections = paper.get("sections") or []
    all_qs: list[dict[str, Any]] = []
    q_by_num: dict[int, dict[str, Any]] = {}
    for sec in sections:
        for q in (sec.get("questions") or []):
            all_qs.append(q)
            try:
                q_by_num[int(q.get("number"))] = q
            except (TypeError, ValueError):
                pass

    expected_total = question_count_override if question_count_override is not None else bp["totalQuestions"]
    actual_total = len(all_qs)
    if bp["strictExactCount"] or question_count_override is not None:
        if actual_total != expected_total:
            errors.append(f"Question count mismatch: got {actual_total}, required exact {expected_total}.")
    elif abs(actual_total - expected_total) > 4:
        warnings.append(f"Question count {actual_total} differs from typical {expected_total}.")

    # Sequential numbering check
    nums = [q.get("number") for q in all_qs]
    if nums != list(range(1, actual_total + 1)):
        errors.append("Question numbering must be strictly sequential from 1 to N.")

    # Marks check
    total_marks = sum(int(q.get("marks") or 0) for q in all_qs if str(q.get("marks") or "").lstrip("-").isdigit())
    if is_board_standard and question_count_override is None:
        if total_marks != int(bp["maxMarks"]):
            errors.append(f"Total marks mismatch: got {total_marks}, required {bp['maxMarks']} for {exam} {subject}.")

    # MCQ cap & negative marking rule cross-check
    mcq_count = sum(1 for q in all_qs if isinstance(q.get("options"), list) and len(q["options"]) > 0)
    allowed_mcqs = max_mcqs_override if max_mcqs_override is not None else bp["officialMcqs"]
    if mcq_count > allowed_mcqs:
        errors.append(f"MCQ count {mcq_count} exceeds maximum allowed {allowed_mcqs}.")
    if bp["negativeMarking"] and bp["minTotalOrChoices"] == 0:
        if any(_question_has_or_choice(q) for q in all_qs):
            errors.append(f"{exam} is a competitive exam and must not include board-style internal OR choices.")

    # Assertion-Reason mandatory checks (especially CBSE 12 Math Q19-Q20 & Physics Q13-Q16)
    if is_board_standard and question_count_override is None and bp["assertionReasonNumbers"]:
        for ar_num in bp["assertionReasonNumbers"]:
            q = q_by_num.get(ar_num)
            if not q:
                errors.append(f"Missing Assertion-Reason question Q{ar_num}.")
                continue
            if not _has_ar_structure(q):
                errors.append(
                    f"Q{ar_num} must be an Assertion-Reason question with 'Assertion (A):', 'Reason (R):', and the 4 standard A-R options (not an ordinary MCQ)."
                )
        for q in all_qs:
            qtype = str(q.get("type") or "").lower()
            if "assertion" in qtype and not _has_ar_structure(q):
                errors.append(f"Q{q.get('number')} is labeled '{q.get('type')}' but is actually an ordinary MCQ without Assertion (A) / Reason (R).")

    # Section-by-section counts, marks, and internal OR counts
    if is_board_standard and question_count_override is None and bp["sectionRules"]:
        if len(sections) != len(bp["sectionRules"]):
            errors.append(f"Expected {len(bp['sectionRules'])} sections, got {len(sections)}.")
        for s_idx, rule in enumerate(bp["sectionRules"]):
            if s_idx >= len(sections):
                break
            sec_qs = sections[s_idx].get("questions") or []
            if len(sec_qs) != rule["questions"]:
                errors.append(f"{rule['name']}: expected {rule['questions']} questions, got {len(sec_qs)}.")
            bad_marks = [q.get("number") for q in sec_qs if int(q.get("marks") or 0) != rule["marksEach"]]
            if bad_marks:
                errors.append(f"{rule['name']}: questions {bad_marks} should carry {rule['marksEach']} mark(s) each.")
            or_cnt = sum(1 for q in sec_qs if _question_has_or_choice(q))
            if or_cnt < rule.get("minOr", 0):
                errors.append(f"{rule['name']}: missing mandatory internal OR choices (found {or_cnt}, required at least {rule['minOr']}).")

    # Unit-wise weightage compliance
    unit_marks: dict[str, int] = {}
    for q in all_qs:
        m = int(q.get("marks") or 0)
        u_key = str(q.get("unit") or q.get("chapter") or "General").strip()
        unit_marks[u_key] = unit_marks.get(u_key, 0) + m

    if is_board_standard and question_count_override is None and cbse_weightage:
        for u in cbse_weightage:
            target_unit = u["unit"]
            target_prefix = target_unit.split(":")[0].strip().lower()
            actual = unit_marks.get(target_unit)
            if actual is None:
                actual = sum(
                    val
                    for k, val in unit_marks.items()
                    if target_unit.lower() in k.lower()
                    or k.lower() in target_unit.lower()
                    or k.lower().startswith(target_prefix)
                )
            if actual != int(u["marks"]):
                errors.append(f"Unit weightage mismatch for '{target_unit}': got {actual}M, official requires {u['marks']}M.")

    # Coverage check for CBSE 12th Maths / Physics chapters
    prescribed = resolve_prescribed_chapters(exam, subject)
    missing_chapters: list[str] = []
    if is_board_standard and question_count_override is None and prescribed:
        seen_chapters = " | ".join(str(q.get("chapter") or "").lower() for q in all_qs)
        for ch_obj in prescribed:
            ch_name = ch_obj["chapter"].lower()
            short_tok = ch_name.split(":")[0].split("&")[0].strip()
            if short_tok not in seen_chapters and ch_name not in seen_chapters:
                missing_chapters.append(ch_obj["chapter"])
        if len(missing_chapters) >= 4:
            warnings.append(f"{len(missing_chapters)} prescribed chapters uncovered: {', '.join(missing_chapters[:5])}.")

    return {
        "valid": len(errors) == 0,
        "blueprintId": bp["blueprintId"],
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "totalQuestions": actual_total,
            "expectedQuestions": expected_total,
            "mcqCount": mcq_count,
            "subjectiveCount": max(0, actual_total - mcq_count),
            "totalMarks": total_marks,
            "expectedMarks": bp["maxMarks"],
            "orChoiceCount": sum(1 for q in all_qs if _question_has_or_choice(q)),
            "missingChapters": missing_chapters,
        },
        "unitMarks": unit_marks,
    }
