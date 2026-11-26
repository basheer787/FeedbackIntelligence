"""CSV upload, local batch analysis, and result download."""

from __future__ import annotations

from io import BytesIO

import pandas as pd
import streamlit as st

from backend.database.repository import save
from backend.services.analyzer import analyze_feedback
from app_pages.common import model_label, page_header, refresh_feedback

page_header("Bulk CSV analysis", "Upload a feedback CSV, choose its text column, and download row-level analysis results.")
st.caption("Files are processed on this computer. Maximum 5 MB and 1,000 rows per upload.")
upload = st.file_uploader("Choose a CSV file", type=["csv"])

if upload:
    if upload.size > 5 * 1024 * 1024:
        st.error("Choose a CSV smaller than 5 MB.")
    else:
        try:
            frame = pd.read_csv(BytesIO(upload.getvalue()), dtype=str).fillna("")
        except (UnicodeDecodeError, pd.errors.ParserError, ValueError) as exc:
            frame = pd.DataFrame()
            st.error(f"Could not read this CSV: {exc}")
        if not frame.empty:
            if len(frame) > 1_000:
                st.error("This file exceeds the 1,000-row limit.")
            else:
                columns = list(frame.columns)
                text_col = st.selectbox("Feedback text column", columns,
                                        index=columns.index("feedback_text") if "feedback_text" in columns else 0)
                id_col = st.selectbox("Feedback ID column (optional)", ["None", *columns],
                                      index=columns.index("feedback_id") + 1 if "feedback_id" in columns else 0)
                product_col = st.selectbox("Product column (optional)", ["None", *columns],
                                           index=columns.index("product") + 1 if "product" in columns else 0)
                with st.expander("Preview uploaded rows"):
                    st.dataframe(frame.head(20), hide_index=True, alt="Preview of uploaded customer feedback CSV")
                if st.button("Analyze CSV", type="primary", icon=":material/auto_awesome:"):
                    outcomes = []
                    progress = st.progress(0, text="Starting local analysis…")
                    for index, row in frame.iterrows():
                        message = str(row.get(text_col, "")).strip()
                        result_row = {"row": int(index) + 1, "feedback_text": message[:800]}
                        if not message:
                            result_row.update(status="error", error="Feedback text is empty.")
                        else:
                            product = str(row.get(product_col, "")).strip() if product_col != "None" else ""
                            source_id = str(row.get(id_col, "")).strip() if id_col != "None" else ""
                            try:
                                result = analyze_feedback(message, product=product or None, source_id=source_id or None)
                                result["record_id"] = save(result)
                                result_row.update(status="analyzed", language=result["language"]["code"],
                                                  sentiment=result["sentiment"].get("label"),
                                                  confidence=result["sentiment"].get("confidence"),
                                                  sentiment_model=model_label(result["sentiment"].get("model")),
                                                  product=product or "", feedback_id=source_id or "")
                            except (ValueError, RuntimeError, TypeError) as exc:
                                result_row.update(status="error", error=str(exc))
                        outcomes.append(result_row)
                        progress.progress((int(index) + 1) / len(frame), text=f"Analyzed {int(index) + 1} of {len(frame)} rows")
                    refresh_feedback()
                    st.session_state.batch_results = outcomes

if st.session_state.get("batch_results"):
    outcomes = pd.DataFrame(st.session_state.batch_results)
    done = int((outcomes["status"] == "analyzed").sum())
    st.success(f"{done} rows analyzed · {len(outcomes) - done} need review")
    st.dataframe(outcomes, hide_index=True, alt="Per-row results from the latest CSV analysis")
    st.download_button("Download results CSV", outcomes.to_csv(index=False).encode("utf-8-sig"),
                       file_name="feedback_analysis.csv", mime="text/csv", icon=":material/download:")
