"""Emotion inference placeholder until a candidate is validated on target labels."""


def predict_emotions(text: str) -> dict:
    return {"status": "not_configured", "predictions": [],
            "note": "No emotion checkpoint has been selected and validated; no labels are inferred."}
