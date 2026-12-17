# PYQIFY

An AI-powered **15-year authentic Previous Year Question (PYQ)** analyzer and **official board-standard sample paper studio** powered by **Google Gemini API + Google Search Grounding**.

## Repository

Open **[https://github.com/mafoozshabir/PYQIFY](https://github.com/mafoozshabir/PYQIFY)** for the latest source code.

## Features

- **Categorized Exam Dropdown**: Presets for **JEE Main**, **JEE Advanced**, **NEET UG**, **12th CBSE**, **12th JKBOSE**, **12th ISC**, **10th CBSE**, **10th JKBOSE**, **CUET UG**, **GATE**, plus **Custom Exam**.
- **Appearing Academic Year & Official Syllabus Lock**: Select your appearing year (e.g., `2026–27`) to fetch prescribed chapters and exclude deleted/rationalized topics from generated sample papers.
- **15-Year Authentic PYQ Analysis (`2012–2026`)**: Analyzes past 15 years of PYQ weightage, yearly difficulty trajectories, repeated concepts, and next-exam predictions.
- **5 Official Board-Standard Sample Papers (`Sets A–E`)**: Generates 5 distinct papers matching official question counts, sections, marks, and internal `OR` choices (e.g., 33 Qs / 70M for 12th CBSE Science, 38 Qs / 80M for 12th CBSE Maths, 31 Qs / 70M for 12th JKBOSE Science).
- **Board-Format Exports**: Download as **Microsoft Word (`.docx`)** (Question Paper Booklet + separate Official Marking Scheme), **Print / Save Board PDF**, **Markdown (`.md`)**, and **JSON (`.json`)**.

## Running Locally (Optional Python Server)

```bash
python3 server.py
```

Then open [http://127.0.0.1:8765](http://127.0.0.1:8765).
