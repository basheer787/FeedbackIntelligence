"""Orchestrate independent NLP modules into one traceable analysis result."""

from __future__ import annotations

from backend.nlp.emotion import predict_emotions
from backend.nlp.keywords import extract_aspects, extract_keywords
from backend.nlp.language import NAMES, detect_language
from backend.nlp.preprocessing import validate_text
from backend.nlp.sentiment import ModelUnavailableError, predict_sentiment
from backend.nlp.translation import translate_to_english

REVIEW_MODEL_LANGUAGES = {"en", "de", "es", "fr", "ja", "zh"}

def analyze_feedback(text: str, *, language_override: str | None = None,
                     product: str | None = None, source_id: str | None = None,
                     enable_translation: bool = False, sentiment_model_path: str | None = None) -> dict:
    original = validate_text(text)
    detected = detect_language(original)
    if language_override:
        code = language_override.strip().lower()
        detected_dict = {**detected.__dict__, "code": code, "name": NAMES.get(code, code),
                         "method": "user_override", "uncertain": False, "note": None}
    else:
        detected_dict = detected.__dict__
    language_code = detected_dict["code"]
    translation = translate_to_english(original, language_code, enabled=enable_translation)
    model_path = sentiment_model_path or "artifacts/sentiment_baseline.joblib"
    translated_text = translation.get("text") if translation.get("translated") else None
    sentiment_text = original
    sentiment_domain = "review"
    sentiment_note = None
    used_translation = False

    if language_code in REVIEW_MODEL_LANGUAGES:
        # The review classifier is used directly only for languages covered by
        # the MARC training and held-out evaluation.
        pass
    elif translated_text:
        # Other languages must go through the MT model before using the
        # English/Spanish review classifier. This remains an MT-based estimate,
        # not direct sentiment validation for the source language.
        sentiment_text = translated_text
        used_translation = True
        sentiment_note = (
            "Sentiment was estimated from the English machine translation. "
            "This language and the translation-to-sentiment pipeline were not evaluated."
        )
    elif language_code == "hi":
        # Hindi is present in the tweet benchmark, but not the customer-review
        # benchmark. Use the Hindi-trained tweet model only when no translation
        # was requested, and disclose the domain mismatch.
        sentiment_domain = "tweet"
        sentiment_note = (
            "Hindi sentiment uses the tweet-trained model; Hindi customer reviews "
            "were not evaluated. Enable translation to use the English review model."
        )
    else:
        if enable_translation and translation.get("status") in {"model_unavailable", "dependencies_missing"}:
            unsupported_note = (
                "Translation could not run, so sentiment was withheld for this language. "
                "Check the optional model dependencies and local model setup, then retry."
            )
        else:
            unsupported_note = (
                f"No direct customer-review sentiment model is available for {detected_dict['name']}. "
                "Enable translation to estimate sentiment from English text."
            )
        sentiment = {
            "status": "unsupported_language", "label": None, "confidence": None,
            "probabilities": {}, "note": unsupported_note,
        }

    if language_code in REVIEW_MODEL_LANGUAGES | {"hi"} or translated_text:
        try:
            sentiment = predict_sentiment(sentiment_text, model_path, model_domain=sentiment_domain)
            sentiment["status"] = "ok"
            sentiment["input"] = "english_translation" if used_translation else "original_text"
            if sentiment_note:
                sentiment["note"] = sentiment_note
        except ModelUnavailableError as exc:
            sentiment = {"status": "model_unavailable", "label": None, "confidence": None,
                         "probabilities": {}, "note": str(exc)}
    translated_sentiment = None
    comparison = None
    if translated_text and not used_translation:
        try:
            translated_sentiment = predict_sentiment(
                translated_text, model_path, model_domain="review")
            comparison = {"agreement": translated_sentiment["label"] == sentiment.get("label"),
                          "interpretation": "Predictions differ across text/model inputs; this alone cannot isolate translation effects."}
        except ModelUnavailableError:
            pass
    return {
        "source_id": source_id,
        "feedback_text": original,
        "product": product,
        "language": detected_dict,
        "translation": translation,
        "sentiment": sentiment,
        "translated_sentiment": translated_sentiment,
        "sentiment_comparison": comparison,
        "emotions": predict_emotions(original),
        "keywords": extract_keywords(original),
        "aspects": extract_aspects(original),
    }
