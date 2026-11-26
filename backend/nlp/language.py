"""Script-based language hints with optional fastText/langdetect backends."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
import re


@dataclass(frozen=True)
class LanguageResult:
    code: str
    name: str
    confidence: float | None
    method: str
    uncertain: bool
    note: str | None = None


NAMES = {
    "af": "Afrikaans", "ar": "Arabic", "as": "Assamese", "az": "Azerbaijani", "be": "Belarusian",
    "bg": "Bulgarian", "bn": "Bengali", "ca": "Catalan", "cs": "Czech",
    "cy": "Welsh", "da": "Danish", "de": "German", "el": "Greek", "en": "English",
    "es": "Spanish", "et": "Estonian", "fa": "Persian", "fi": "Finnish", "fr": "French",
    "gu": "Gujarati", "he": "Hebrew", "hi": "Hindi", "hr": "Croatian", "hu": "Hungarian",
    "id": "Indonesian", "it": "Italian", "ja": "Japanese", "jv": "Javanese", "ka": "Georgian",
    "kn": "Kannada", "km": "Khmer", "ko": "Korean", "lo": "Lao", "lt": "Lithuanian",
    "lv": "Latvian", "mk": "Macedonian", "ml": "Malayalam", "mr": "Marathi", "ms": "Malay",
    "my": "Burmese", "ne": "Nepali", "nl": "Dutch", "no": "Norwegian", "or": "Odia",
    "pa": "Punjabi", "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian",
    "si": "Sinhala", "sk": "Slovak", "sl": "Slovenian", "sq": "Albanian", "sr": "Serbian",
    "sv": "Swedish", "sw": "Swahili", "ta": "Tamil", "te": "Telugu", "th": "Thai",
    "tl": "Filipino", "tr": "Turkish", "uk": "Ukrainian", "ur": "Urdu", "vi": "Vietnamese",
    "zh": "Chinese", "other": "Other",
}

# Unicode ranges provide useful script-level identification without a service.
# Languages sharing a script (for example Hindi/Marathi/Nepali) remain hints;
# Latin text is handled by langdetect or fastText below.
SCRIPT_HINTS = (
    ("ja", re.compile(r"[\u3040-\u30FF]")),  # Hiragana / Katakana
    ("ko", re.compile(r"[\uAC00-\uD7AF\u1100-\u11FF]")),
    ("zh", re.compile(r"[\u3400-\u4DBF\u4E00-\u9FFF]")),
    ("bn", re.compile(r"[\u0980-\u09FF]")),  # Bengali / Assamese
    ("pa", re.compile(r"[\u0A00-\u0A7F]")),
    ("gu", re.compile(r"[\u0A80-\u0AFF]")),
    ("or", re.compile(r"[\u0B00-\u0B7F]")),
    ("ta", re.compile(r"[\u0B80-\u0BFF]")),
    ("te", re.compile(r"[\u0C00-\u0C7F]")),
    ("kn", re.compile(r"[\u0C80-\u0CFF]")),
    ("ml", re.compile(r"[\u0D00-\u0D7F]")),
    ("si", re.compile(r"[\u0D80-\u0DFF]")),
    ("th", re.compile(r"[\u0E00-\u0E7F]")),
    ("lo", re.compile(r"[\u0E80-\u0EFF]")),
    ("my", re.compile(r"[\u1000-\u109F]")),
    ("km", re.compile(r"[\u1780-\u17FF]")),
    ("hi", re.compile(r"[\u0900-\u097F]")),  # Devanagari: Hindi-family script hint
    ("el", re.compile(r"[\u0370-\u03FF]")),
    ("ru", re.compile(r"[\u0400-\u052F]")),  # Cyrillic-family script hint
    ("ka", re.compile(r"[\u10A0-\u10FF]")),
    ("he", re.compile(r"[\u0590-\u05FF]")),
    ("ar", re.compile(r"[\u0600-\u06FF\u0750-\u077F]")),  # Arabic / Urdu script
)


@lru_cache(maxsize=2)
def _load_fasttext(model_file: str):
    import fasttext
    return fasttext.load_model(model_file)


def detect_language(text: str, model_path: str | None = None) -> LanguageResult:
    """Detect common scripts directly; use optional language model for Latin text.

    Script detection is a language hint, not robust detection of code-mixed text.
    """
    if not isinstance(text, str) or not text.strip():
        return LanguageResult("other", "Other", None, "empty", True, "No text to detect")

    letters = [char for char in text if char.isalpha()]
    if not letters:
        return LanguageResult("other", "Other", None, "script", True, "No letters found")

    script_matches = [(sum(bool(pattern.match(char)) for char in letters), code)
                      for code, pattern in SCRIPT_HINTS]
    count, code = max(script_matches, default=(0, "other"))
    if count:
        ratio = count / len(letters)
        mixed = ratio < 0.8
        shared_script_note = {
            "hi": "Devanagari script detected; Hindi, Marathi, and Nepali share this script.",
            "bn": "Bengali script detected; Bengali and Assamese share this script.",
            "pa": "Gurmukhi script detected; Punjabi is a likely language.",
            "zh": "Han characters detected; Chinese/Japanese text may need context to distinguish.",
            "ru": "Cyrillic script detected; Russian is a likely language, but other Cyrillic languages are possible.",
            "ar": "Arabic-family script detected; Arabic, Urdu, and Persian use related scripts.",
        }.get(code)
        note = "Text may be code-mixed" if mixed else shared_script_note
        return LanguageResult(code, NAMES[code], round(ratio, 3), "unicode_script", mixed, note)

    if model_path and Path(model_path).is_file():
        try:
            model = _load_fasttext(str(Path(model_path).resolve()))
            labels, scores = model.predict(text.replace("\n", " "), k=1)
            code = labels[0].replace("__label__", "")
            conf = float(scores[0])
            return LanguageResult(code, NAMES.get(code, code), conf, "fasttext", conf < 0.65,
                                  "Low confidence" if conf < 0.65 else None)
        except (ImportError, RuntimeError, ValueError, OSError):
            pass

    try:
        from langdetect import detect_langs  # optional small fallback
        predictions = detect_langs(text)
        code, conf = predictions[0].lang, float(predictions[0].prob)
        return LanguageResult(code, NAMES.get(code, code), round(conf, 3), "langdetect", conf < 0.65,
                              "Short text may be unreliable" if len(letters) < 20 else None)
    except Exception:
        # Keep a cautious English/other heuristic if optional detector is unavailable.
        ascii_ratio = sum(ord(c) < 128 for c in letters) / len(letters)
        if ascii_ratio > 0.95:
            return LanguageResult("en", "English", None, "ascii_fallback", True,
                                  "Latin-script language is uncertain; install langdetect")
        return LanguageResult("other", "Other", None, "fallback", True,
                              "No installed detector could identify this text")


def as_dict(result: LanguageResult) -> dict:
    return asdict(result)
