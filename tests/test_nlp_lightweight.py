import unittest
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from backend.nlp.emotion import predict_emotions
from backend.nlp.keywords import extract_aspects, extract_keywords
from backend.nlp.language import detect_language
from backend.nlp.preprocessing import normalize_text, validate_text
from backend.services.analyzer import analyze_feedback
from backend.database.repository import count_feedback, list_feedback, save


class PreprocessingTests(unittest.TestCase):
    def test_normalization_preserves_negation(self):
        self.assertEqual(normalize_text("  NOT   good https://example.com "), "NOT good <URL>")

    def test_empty_text_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_text("  ")

    def test_length_limit(self):
        with self.assertRaises(ValueError):
            validate_text("long text", max_chars=4)


class LanguageTests(unittest.TestCase):
    def test_devanagari_script_hint(self):
        result = detect_language("यह उत्पाद बहुत अच्छा है")
        self.assertEqual(result.code, "hi")
        self.assertEqual(result.method, "unicode_script")

    def test_empty_is_uncertain(self):
        self.assertTrue(detect_language("").uncertain)


class ExtractionTests(unittest.TestCase):
    def test_keywords_are_returned(self):
        result = extract_keywords("delivery delivery excellent product quality")
        self.assertIn("delivery", {item["term"] for item in result})

    def test_aspect_baseline_marks_method(self):
        result = extract_aspects("The delivery was late")
        self.assertEqual(result[0]["sentiment"], "negative")
        self.assertEqual(result[0]["method"], "clause_lexicon_baseline")

    def test_mixed_aspects_get_clause_local_polarity(self):
        result = {row["aspect"]: row["sentiment"] for row in
                  extract_aspects("Delivery was very late, but the camera is excellent")}
        self.assertEqual(result["delivery"], "negative")
        self.assertEqual(result["product_quality"], "positive")

    def test_negation_flips_simple_lexicon_polarity(self):
        result = extract_aspects("The camera is not good")
        self.assertEqual(result[0]["sentiment"], "negative")

    def test_emotion_is_not_fabricated(self):
        result = predict_emotions("I am very happy")
        self.assertEqual(result["status"], "not_configured")
        self.assertEqual(result["predictions"], [])


class PipelineTests(unittest.TestCase):
    def test_pipeline_returns_explicit_untrained_status(self):
        missing_model = str(Path(tempfile.gettempdir()) / "nlp-ca3-no-sentiment-model.joblib")
        result = analyze_feedback("Delivery was late", sentiment_model_path=missing_model)
        self.assertEqual(result["sentiment"]["status"], "model_unavailable")
        self.assertIsNone(result["sentiment"]["label"])
        self.assertEqual(result["feedback_text"], "Delivery was late")
        self.assertEqual(result["aspects"][0]["sentiment"], "negative")

    def test_sqlite_record_round_trip(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.dict(os.environ, {"FEEDBACK_DB_PATH": str(Path(temp_dir) / "test.sqlite3")}):
                save({"feedback_text": "Sample feedback", "language": {"code": "en", "confidence": 0.9},
                      "translation": {}, "sentiment": {"status": "model_unavailable"},
                      "keywords": [{"term": "sample"}], "aspects": [], "emotions": {"status": "not_configured"}})
                result = list_feedback()
                self.assertEqual(count_feedback(), 1)
                self.assertEqual(result[0]["feedback_text"], "Sample feedback")
                self.assertEqual(result[0]["keywords"][0]["term"], "sample")


if __name__ == "__main__":
    unittest.main()
