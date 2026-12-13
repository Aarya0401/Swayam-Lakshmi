"""Voice note -> text. Runs locally with faster-whisper (supports Marathi and Hindi)."""
from .config import WHISPER_MODEL

_model = None
_HINT = {"mr": "आज पन्नास नग विकले, खर्च दोनशे रुपये", "hi": "आज पचास नग बिके, खर्च दो सौ रुपये"}


def transcribe(path: str, lang: str) -> str:
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    segments, _ = _model.transcribe(path, language=lang, beam_size=5, initial_prompt=_HINT.get(lang))
    return " ".join(s.text.strip() for s in segments).strip()
