"""Single-message multilingual feedback analysis."""

from __future__ import annotations

import streamlit as st

from backend.database.repository import save
from backend.nlp.language import NAMES
from backend.services.analyzer import analyze_feedback
from app_pages.common import page_header, refresh_feedback

page_header("Analyze feedback", "Estimate language and sentiment, inspect keywords and aspects, and optionally translate to English.")

with st.form("analyze_feedback_form", clear_on_submit=False, border=True):
    text = st.text_area("Customer feedback", height=160, max_chars=10_000,
                        placeholder="Paste a review in English, Malayalam, Hindi, Spanish, or another supported language.")
    col1, col2 = st.columns(2)
    with col1:
        product = st.text_input("Product (optional)", placeholder="e.g. Wireless headphones")
    with col2:
        feedback_id = st.text_input("Feedback ID (optional)", placeholder="e.g. REV-204")
    language_options = ["Auto-detect", *sorted(NAMES.values())]
    language = st.selectbox("Language override", language_options,
                            help="Auto-detection uses writing-system clues and langdetect. Choose a language manually if the text is short, mixed, or ambiguous.")
    translate = st.checkbox("Translate non-English feedback to English", value=False,
                            help="Uses Helsinki-NLP's multilingual OPUS-MT model locally. Weights download on first use; no API key is used.")
    submitted = st.form_submit_button("Analyze feedback", type="primary", icon=":material/auto_awesome:")

if submitted:
    if not text.strip():
        st.error("Enter feedback text before analysis.")
    else:
        lang_code = None if language == "Auto-detect" else next(
            (code for code, name in NAMES.items() if name == language), None)
        try:
            with st.spinner("Analyzing message locally…"):
                result = analyze_feedback(text, language_override=lang_code, product=product.strip() or None,
                                          source_id=feedback_id.strip() or None, enable_translation=translate)
                result["record_id"] = save(result)
                refresh_feedback()
            st.session_state.last_analysis = result
            st.success("Analysis saved to your local project database.")
        except (ValueError, RuntimeError, TypeError) as exc:
            st.error(str(exc), icon=":material/error:")

result = st.session_state.get("last_analysis")
if result:
    st.divider()
    st.subheader("Analysis result")
    st.caption("Sentiment probabilities are research estimates, not guaranteed correctness on customer reviews.")
    s1, s2, s3 = st.columns(3)
    sentiment = result.get("sentiment", {})
    model_labels = {
        "multilingual_minilm_embeddings_logistic_regression": "Multilingual MiniLM embeddings + Logistic Regression",
        "tfidf_logistic_regression": "TF-IDF + Logistic Regression baseline",
    }
    st.caption(f"Sentiment model: {model_labels.get(sentiment.get('model'), sentiment.get('model') or 'Unavailable')}")
    s1.metric("Predicted sentiment", str(sentiment.get("label") or "Unavailable").title(), border=True)
    lang = result.get("language", {})
    s2.metric("Detected language", lang.get("name") or lang.get("code", "Unknown"), border=True)
    if lang.get("note"):
        st.caption(lang["note"])
    confidence = sentiment.get("confidence")
    s3.metric("Sentiment confidence", f"{confidence:.0%}" if confidence is not None else "—", border=True)
    if lang.get("code") == "ml":
        st.info("Malayalam was detected from its Unicode script. Detection does not mean the sentiment model has a measured Malayalam benchmark score.", icon=":material/language:")
    if sentiment.get("status") == "model_unavailable":
        st.warning(sentiment.get("note", "The sentiment model is unavailable."), icon=":material/model_training:")
    if sentiment.get("fallback_note"):
        st.info(sentiment["fallback_note"], icon=":material/info:")

    translation = result.get("translation", {})
    with st.container(border=True):
        st.subheader("English translation")
        if translation.get("text"):
            st.write(translation["text"])
            st.caption(f"{translation.get('model') or 'Original English message'} · local translation")
        elif translation.get("status") == "disabled_by_default":
            st.caption("Translation is off. Enable the checkbox and analyze again to request a translation.")
        elif translation.get("status") == "dependencies_missing":
            st.warning("Install model packages with `pip install -r requirements-models.txt`, then restart the app.")
        elif translation.get("status") == "model_unavailable":
            st.warning("The local translation model could not load or run. Check the internet connection for its first download and available memory.")
        elif translation.get("status") == "unsupported_language":
            st.caption("Translation is not configured for the detected language.")
        else:
            st.caption("No translation was returned.")

    keywords = result.get("keywords", [])
    aspects = result.get("aspects", [])
    col_a, col_b = st.columns(2)
    with col_a, st.container(border=True):
        st.subheader("Extracted keywords")
        st.write(", ".join(item.get("term", "") for item in keywords) or "No keywords extracted.")
    with col_b, st.container(border=True):
        st.subheader("Aspect signals")
        if aspects:
            st.dataframe(aspects, hide_index=True, alt="Heuristic aspect signals found in the customer message")
        else:
            st.caption("No supported aspect terms were found.")
        st.caption("Aspect signals use an exploratory lexical baseline, not validated production aspect sentiment analysis.")
