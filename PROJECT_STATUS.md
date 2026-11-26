# Project status

Updated: 2026-11-25

## Current phase

**Phase 8 — customer-review validation and deployment preparation.** The React/Vite frontend and FastAPI service are implemented; the React production build succeeds. The Streamlit companion remains available for the course's specified demo format. Local sentiment evaluation and error analysis are complete for English/Hindi/Spanish tweets, but the customer-review comparison script has not yet generated results and Hindi/Telugu review-domain scores are missing. Vercel/hosted API deployment is not complete; durable deployment also needs PostgreSQL support because the current SQLite file is local/ephemeral-host storage.

## Phase checklist

| Phase | Status | Evidence |
|---|---|---|
| 1. Problem and architecture | Complete | `docs/architecture.md`, data/model selection documented |
| 2. Data and NLP experiments | Complete for available benchmark | Preprocessing, language detection, TF-IDF baseline, MiniLM embedding comparison, optional translation |
| 3. Persistence | Complete | Local SQLite repository and saved analysis records |
| 4. Application | Complete locally | React + TypeScript dashboard, FastAPI service, and Streamlit course companion |
| 5. End-to-end integration | Partly verified | 12 Python tests pass and React production bundle builds; cloud deployment not verified |
| 6. Evaluation and error analysis | Complete for tweet benchmark | Metrics, confusion matrices, per-language results, and held-out errors for two models |
| 7. Submission deliverables | Complete | README, requirements, sample CSV, evaluation docs, and 2–3 page report |

## Model comparison snapshot

- TF-IDF word/bigram + Logistic Regression: test accuracy 48.20%, macro F1 48.07%.
- Frozen multilingual MiniLM embeddings + Logistic Regression: test accuracy 58.62%, macro F1 58.33%; used for current app inference when its optional runtime is available.
- Same official 2,610-row held-out test split; improvement is measured on multilingual tweets, not customer reviews.
- The prepared customer-review experiment uses MARC's English, German, Spanish, French, Japanese, and Chinese splits; it has not yet been run and does not cover Hindi/Telugu.

## Known limits and student action

- The benchmark includes English, Hindi, and Spanish tweets; customer-review domain performance is not established.
- Malayalam is detected via script, but the benchmark contains no Malayalam sentiment test data.
- Translation uses optional Helsinki-NLP OPUS-MT weights locally; no BLEU/chrF score is available because human references are unavailable.
- For Vercel + FastAPI, configure `VITE_API_BASE_URL` and `CORS_ORIGINS`; before cloud use with saved records, add PostgreSQL support and a hosted `DATABASE_URL`.
- Topic clusters and aspect signals remain exploratory; emotion output is not validated.
- Start the demo with `.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py` or `.\start_dashboard.ps1`.
- Enter student name/roll number only after instructor confirmation.

## Run locally

- React/FastAPI: `npm --prefix frontend run build`, then `.\.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000` and open <http://localhost:8000>.
- Streamlit course demo: `.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py`.
