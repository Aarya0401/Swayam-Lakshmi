"""Speech-to-text for the voice transaction pipeline.

Converts an uploaded audio file into text. Deliberately kept as a
small, swappable layer: transcribe_audio() is the only function the
rest of the app depends on, so the underlying engine can be swapped
later (e.g. for an offline Whisper model, needed if the ESP32-S3 mic
path has to work without internet) without touching routes or
transaction_service.

Current implementation uses the `SpeechRecognition` package, which by
default calls Google's free Web Speech API over the internet — the
same service the browser's Web Speech API already uses on the
frontend (static/js/app.js), so recognition behaviour stays consistent
between the two entry paths. This means the SERVER also needs
internet access at request time, exactly like the browser does today.
"""
import os

from utils.file_utils import ALLOWED_AUDIO_EXTENSIONS, save_upload_temp


class SpeechServiceError(Exception):
    """Raised for any failure in the speech-to-text pipeline. `.message`
    is safe to return directly to the client. `.status_code` tells the
    route which HTTP status fits the failure (bad input vs. server
    misconfiguration vs. upstream STT service unavailable)."""

    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _convert_to_wav(input_path):
    """Convert whatever format the upload arrived in (webm/ogg/m4a/mp3...)
    into a 16-bit mono WAV file that SpeechRecognition can read.
    Requires the `pydub` package + the `ffmpeg` binary on the host."""
    try:
        from pydub import AudioSegment
    except ImportError as exc:
        raise SpeechServiceError(
            "Audio conversion requires the 'pydub' package and the ffmpeg "
            "binary. Install with: pip install pydub — and make sure "
            "ffmpeg is on PATH (e.g. apt-get install ffmpeg).",
            status_code=500,  # server misconfiguration, not the caller's fault
        ) from exc

    wav_path = input_path.rsplit(".", 1)[0] + "_converted.wav"
    try:
        audio = AudioSegment.from_file(input_path)
        audio = audio.set_channels(1).set_frame_rate(16000)
        audio.export(wav_path, format="wav")
    except Exception as exc:
        raise SpeechServiceError(
            f"Could not read/convert the uploaded audio file: {exc}",
            status_code=400,  # malformed/unreadable input file
        ) from exc
    return wav_path


def transcribe_audio_file(path, language="mr-IN"):
    """Core STT step for an audio file that's already saved on disk, in
    whatever format pydub/ffmpeg can read. Does NOT save or delete
    anything — the caller owns that file's lifecycle. This is what
    routes/hardware_routes.py calls directly for ESP32-S3 uploads,
    since those are already staged under uploads/audio/ before this
    runs; transcribe_audio() below (used by POST /api/speech) is a
    thin wrapper around this same function for browser/manual-test
    uploads. Either way, the actual STT logic exists in exactly one
    place.

    Raises SpeechServiceError with a client-safe message + status_code
    on any failure (missing dependency, unreadable/unconvertible
    audio, no internet, no intelligible speech in the clip, etc.).
    """
    try:
        import speech_recognition as sr
    except ImportError as exc:
        raise SpeechServiceError(
            "Speech recognition requires the 'SpeechRecognition' package. "
            "Install with: pip install SpeechRecognition",
            status_code=500,  # server misconfiguration, not the caller's fault
        ) from exc

    converted_path = None
    try:
        # WAV files can be read directly; anything else needs conversion.
        if path.lower().endswith(".wav"):
            wav_path = path
        else:
            converted_path = _convert_to_wav(path)
            wav_path = converted_path

        recognizer = sr.Recognizer()
        try:
            with sr.AudioFile(wav_path) as source:
                audio_data = recognizer.record(source)
        except Exception as exc:
            raise SpeechServiceError(
                f"Could not read the audio file: {exc}",
                status_code=400,  # malformed/unreadable input file
            ) from exc

        try:
            text = recognizer.recognize_google(audio_data, language=language)
        except sr.UnknownValueError as exc:
            raise SpeechServiceError(
                "Could not understand the audio — please speak clearly and "
                "try again, or fall back to manual entry.",
                status_code=422,  # audio was fine, no intelligible speech in it
            ) from exc
        except sr.RequestError as exc:
            raise SpeechServiceError(
                f"Speech recognition service unavailable (this needs "
                f"internet access on the SERVER, not just the browser): {exc}",
                status_code=502,  # upstream STT service unreachable/failed
            ) from exc

        return text
    finally:
        # Only clean up the intermediate WAV WE created for conversion —
        # never the caller's original file, which they own.
        if converted_path and os.path.exists(converted_path):
            try:
                os.remove(converted_path)
            except OSError:
                pass


def transcribe_audio(file_storage, language="mr-IN"):
    """Entry point used by POST /api/speech: stage an uploaded
    FileStorage into the tmp upload dir, transcribe it via
    transcribe_audio_file(), and always clean the tmp copy up
    afterward. Returns the transcript text.

    Raises SpeechServiceError with a client-safe message on any
    failure — callers should catch this and turn it into a 4xx/5xx
    JSON response rather than letting it 500 raw.
    """
    try:
        raw_path = save_upload_temp(file_storage, ALLOWED_AUDIO_EXTENSIONS)
    except ValueError as exc:
        raise SpeechServiceError(str(exc), status_code=400) from exc  # bad upload

    try:
        return transcribe_audio_file(raw_path, language=language)
    finally:
        if raw_path and os.path.exists(raw_path):
            try:
                os.remove(raw_path)
            except OSError:
                pass