"""Load a trained classical baseline; never return made-up sentiment labels."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


class ModelUnavailableError(RuntimeError):
    pass


@lru_cache(maxsize=2)
def _load_bundle(path: str):
    import joblib
    return joblib.load(path)


@lru_cache(maxsize=1)
def _load_embedding_encoder(model_id: str, revision: str):
    """Load the pinned multilingual encoder, reusing local weights when possible."""
    from huggingface_hub import snapshot_download
    from transformers import AutoModel, AutoTokenizer

    try:
        model_dir = snapshot_download(repo_id=model_id, revision=revision, local_files_only=True)
    except OSError:
        model_dir = snapshot_download(repo_id=model_id, revision=revision)
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    encoder = AutoModel.from_pretrained(model_dir, local_files_only=True)
    encoder.eval()
    return tokenizer, encoder


def _predict_embeddings(text: str, bundle_path: Path) -> dict:
    import torch

    bundle = _load_bundle(str(bundle_path.resolve()))
    tokenizer, encoder = _load_embedding_encoder(bundle["model_id"], bundle["model_revision"])
    encoded = tokenizer(text, return_tensors="pt", truncation=True,
                        max_length=int(bundle.get("max_length", 128)))
    with torch.inference_mode():
        hidden = encoder(**encoded).last_hidden_state
        mask = encoded["attention_mask"].unsqueeze(-1).to(hidden.dtype)
        pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
        vector = torch.nn.functional.normalize(pooled, p=2, dim=1).cpu().numpy()
    classifier = bundle["classifier"]
    probabilities = classifier.predict_proba(vector)[0]
    labels = list(classifier.classes_)
    order = sorted(range(len(probabilities)), key=lambda i: float(probabilities[i]), reverse=True)
    return {
        "label": str(labels[order[0]]),
        "confidence": round(float(probabilities[order[0]]), 4),
        "probabilities": {str(labels[i]): round(float(probabilities[i]), 4) for i in range(len(labels))},
        "model": bundle.get("model_name", "multilingual_minilm_embeddings_logistic_regression"),
    }


def _predict_review_tfidf(text: str, bundle_path: Path) -> dict:
    bundle = _load_bundle(str(bundle_path.resolve()))
    probabilities = bundle["classifier"].predict_proba(
        bundle["vectorizer"].transform([text]))[0]
    labels = list(bundle["classifier"].classes_)
    order = sorted(range(len(probabilities)), key=lambda i: float(probabilities[i]), reverse=True)
    return {
        "label": str(labels[order[0]]),
        "confidence": round(float(probabilities[order[0]]), 4),
        "probabilities": {str(labels[i]): round(float(probabilities[i]), 4) for i in range(len(labels))},
        "model": bundle.get("model_name", "multilingual_character_tfidf_logistic_regression"),
    }


def predict_sentiment(text: str, model_path: str = "artifacts/sentiment_baseline.joblib",
                      *, model_domain: str = "auto") -> dict:
    if model_domain not in {"auto", "review", "tweet"}:
        raise ValueError("model_domain must be 'auto', 'review', or 'tweet'.")
    path = Path(model_path)
    review_embedding_path = path.with_name("sentiment_review_embeddings.joblib")
    review_baseline_path = path.with_name("sentiment_review_baseline.joblib")
    embedding_path = path.with_name("sentiment_embeddings.joblib")
    fallback_note = None
    use_embeddings = os.getenv("SENTIMENT_USE_EMBEDDINGS", "true").lower() not in {"0", "false", "no"}
    if use_embeddings and model_domain in {"auto", "review"} and review_embedding_path.is_file():
        try:
            return _predict_embeddings(text, review_embedding_path)
        except Exception as exc:
            fallback_note = f"Review-domain MiniLM unavailable; used its character TF-IDF model instead ({type(exc).__name__})."
    if model_domain in {"auto", "review"} and review_baseline_path.is_file():
        result = _predict_review_tfidf(text, review_baseline_path)
        if fallback_note:
            result["fallback_note"] = fallback_note
        return result
    if model_domain == "review":
        raise ModelUnavailableError("The customer-review sentiment model is not available.")
    if use_embeddings and embedding_path.is_file():
        try:
            return _predict_embeddings(text, embedding_path)
        except Exception as exc:
            fallback_note = f"MiniLM unavailable; used the TF-IDF baseline instead ({type(exc).__name__})."
    if not path.is_file():
        raise ModelUnavailableError(
            "No trained sentiment model is available. Train it with scripts/train_evaluate.py and a licensed labeled CSV."
        )
    try:
        bundle = _load_bundle(str(path.resolve()))
    except ImportError as exc:
        raise ModelUnavailableError("Install project requirements to load the trained model") from exc
    model = bundle["model"]
    scores = model.predict_proba([text])[0]
    labels = list(model.classes_)
    order = sorted(range(len(scores)), key=lambda i: float(scores[i]), reverse=True)
    result = {
        "label": str(labels[order[0]]),
        "confidence": round(float(scores[order[0]]), 4),
        "probabilities": {str(labels[i]): round(float(scores[i]), 4) for i in range(len(labels))},
        "model": bundle.get("model_name", "tfidf_logistic_regression"),
    }
    if fallback_note:
        result["fallback_note"] = fallback_note
    return result
