# Multilingual Customer Feedback Translator & Analyzer

An academic prototype for multilingual customer feedback. It includes a React dashboard, a Python FastAPI service, and a Streamlit companion demo that meets the course's specified application format. Both interfaces call the same NLP modules. Sentiment has been evaluated on six-language customer reviews and English/Hindi/Spanish tweets; scores are dataset-specific research results, not production guarantees.

## Run locally

Use Python 3.11 or 3.12. From this project folder in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

The Streamlit companion opens at <http://localhost:8501>. Keep the terminal open while it is running. `start_dashboard.ps1` is a shortcut for this course-demo path.

The local SQLite database is created automatically at `data/feedback.sqlite3`. Local inference does not require API keys. The included `data/sample_feedback.csv` contains synthetic demo records; use **Bulk CSV** to analyze it.

## Run the React dashboard and API

From the project root, install the API dependencies and build the React frontend:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-api.txt
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Open <http://localhost:8000>. For frontend development with hot reload, keep the API running and use a second terminal:

```powershell
npm --prefix frontend run dev
```

The Vite development server proxies `/api` to the local FastAPI service. `frontend/.env.example` documents `VITE_API_BASE_URL` for a separately hosted frontend. The backend reads comma-separated allowed origins from `CORS_ORIGINS`.

### Free deployment

The React app is configured for Vercel static hosting; FastAPI can run on Render; database persistence supports PostgreSQL via `DATABASE_URL` (Neon is a free-tier option). Render free services sleep when idle and their local disk is temporary, so SQLite is only for local development. See [docs/deployment.md](docs/deployment.md) for setup steps, environment variables, memory limits, and free-tier caveats. No NLP provider API key is required; cloud hosting does require a private database connection string and the public frontend/backend URLs.

## Optional local translation and transformer comparison

Translation uses the Helsinki-NLP multilingual OPUS-MT checkpoint. Install optional packages only if you need translation or the modern-model experiment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-models.txt
```

The MiniLM encoder and OPUS-MT translation weights download from Hugging Face the first time they are needed if not already cached. Their model cards list Apache-2.0; recheck the upstream terms before redistribution. No API key is needed. Pretrained weights are not included in this repository.

## Project map

- `frontend/` — React 18 + TypeScript + Vite dashboard (Recharts charts, PapaParse CSV handling, Lucide icons).
- `backend/api.py` — FastAPI REST endpoints, local React static-file serving, and service integration.
- `streamlit_app.py`, `app_pages/` — Streamlit companion demo for the course requirement.
- `backend/nlp/` — preprocessing, language hints, MiniLM sentiment inference with TF-IDF fallback, keywords/aspects, topics, and optional translation.
- `backend/database/` — local SQLite persistence.
- `scripts/audit_dataset.py` — input data quality audit.
- `scripts/train_evaluate.py` — TF-IDF + Logistic Regression benchmark.
- `scripts/compare_models.py` — same-split comparison with multilingual transformer embeddings.
- `scripts/download_tweet_sentiment.py` — reproducible source dataset downloader.
- `data/sample_feedback.csv` — synthetic, non-evaluation UI data.
- `docs/evaluation.md`, `reports/` — measured metrics, held-out error analysis, and short report.
- `scripts/download_amazon_reviews.py`, `scripts/compare_review_models.py` — reproducible customer-review sampling and model-comparison workflow.

## Reproduce the evaluation

The downloaded benchmark CSV is kept local and is not committed. Fetch the English, Hindi, and Spanish official splits, audit, and train the classical baseline:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
.\.venv\Scripts\python.exe scripts\download_tweet_sentiment.py --languages english hindi spanish
.\.venv\Scripts\python.exe scripts\audit_dataset.py datasets\processed\tweet_sentiment_multilingual.csv --text-column text --label-column label
.\.venv\Scripts\python.exe scripts\train_evaluate.py datasets\processed\tweet_sentiment_multilingual.csv --text-column text --label-column label --split-column split --language-column language
```

For the modern multilingual embedding comparison (weights download from Hugging Face on first run):

```powershell
.\.venv\Scripts\python.exe scripts\compare_models.py datasets\processed\tweet_sentiment_multilingual.csv
```

This fits Logistic Regression on frozen MiniLM sentence embeddings using only the official training partition and evaluates on the same validation and untouched test partitions as the TF-IDF baseline. It is a transformer-embedding comparison, not a fine-tuned transformer sentiment model. Results are written to `reports/model_comparison.json`, and the small trained classifier bundle is saved as `artifacts/sentiment_embeddings.joblib`. The app uses this model when its optional runtime is installed, otherwise it falls back to TF-IDF. Cached embeddings under `artifacts/` remain generated files.

For the customer-review-domain comparison, download the six-language MARC sample and evaluate both models:

```powershell
.\.venv\Scripts\python.exe scripts\download_amazon_reviews.py --languages en de es fr ja zh
.\.venv\Scripts\python.exe scripts\compare_review_models.py
```

The downloader preserves official train/validation/test splits and derives sentiment from star ratings (1–2 negative, 3 neutral, 4–5 positive). The comparison report is `reports/review_model_comparison.json`; trained review-domain classifier bundles are `artifacts/sentiment_review_baseline.joblib` and `artifacts/sentiment_review_embeddings.joblib`. MARC provides English, German, Spanish, French, Japanese, and Chinese reviews, but does not cover Hindi or Telugu. Dataset access and use are subject to the corpus terms; the sampled review text is not committed.

## Data and model limitations

- The Cardiff NLP benchmark includes English, Hindi, and Spanish social-media text. The result is not customer-review accuracy.
- Language identification recognizes multiple scripts (including Hindi-family Devanagari, Bengali, Gujarati, Punjabi, Odia, Tamil, Telugu, Kannada, Malayalam, Sinhala, Arabic/Urdu script, Chinese, Japanese, Korean, Thai, and others) and uses `langdetect` for many Latin-script languages. Shared writing systems and short/code-mixed messages can be ambiguous; the app offers a manual override.
- Sentiment is measured on English, Hindi, and Spanish tweets and English, German, Spanish, French, Japanese, and Chinese reviews. Broader language detection does not mean sentiment quality has been evaluated for other detected languages. Review labels map Amazon star ratings to three sentiment classes and should be read as research estimates.
- Inference uses the review classifier directly for the six evaluated MARC languages. Hindi can use the tweet-trained classifier when translation is off. Other languages require English translation for a sentiment estimate; without a usable translation, the app withholds the label. Translation-based sentiment for those languages has not been measured end-to-end.
- Translation cannot be scored with BLEU/chrF without human reference translations.
- Aspect and topic signals are exploratory heuristics/clusters that need human review; emotion is not a validated prediction.
- The multilingual embedding model is Apache-2.0 according to its [upstream model card](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2); verify upstream terms before redistribution. Translation uses the multilingual [Helsinki-NLP OPUS-MT model](https://huggingface.co/Helsinki-NLP/opus-mt-mul-en), whose model card lists Apache-2.0.
- Do not enter real personal or sensitive customer data into this research prototype without appropriate consent, governance, and security review.

See [the development phases](docs/roadmap.md), [evaluation and error analysis](docs/evaluation.md), [model/data notes](docs/model_documentation.md), and [the short project report](reports/project_report.md).
