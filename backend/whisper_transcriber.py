"""
backend/whisper_transcriber.py — Whisper-based Speech-to-Text

Loads OpenAI Whisper model and transcribes audio bytes from the frontend.
Uses CUDA if available, falls back to CPU.
Per PRD §7.3 F12 / N6.

Frontend sends audio as base64-encoded WAV/WebM bytes over the WebSocket.
"""

import base64
import io
import logging
import tempfile
import os
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

# Module-level model cache — loaded once on first use
_whisper_model = None
_model_name: str = "base"


def init_whisper(model_name: str = "base") -> None:
    """Pre-load the Whisper model. Call at startup for zero-latency first request."""
    global _whisper_model, _model_name
    _model_name = model_name
    _whisper_model = _load_model(model_name)


def _load_model(model_name: str):
    try:
        import whisper
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"[Whisper] Loading '{model_name}' model on {device}...")
        model = whisper.load_model(model_name, device=device)
        logger.info(f"[Whisper] Model loaded successfully on {device}")
        return model
    except ImportError:
        logger.warning("[Whisper] openai-whisper not installed — voice transcription disabled")
        return None
    except Exception as e:
        logger.error(f"[Whisper] Failed to load model: {e}")
        return None


def transcribe_audio_bytes(audio_bytes: bytes) -> Optional[str]:
    """
    Transcribe raw audio bytes (WAV, WebM, or MP3).
    Returns the transcript string, or None if transcription failed.
    """
    global _whisper_model, _model_name

    # Lazy load
    if _whisper_model is None:
        _whisper_model = _load_model(_model_name)

    if _whisper_model is None:
        logger.warning("[Whisper] Model not available — cannot transcribe")
        return None

    try:
        import whisper

        # Write to temp file (whisper needs a file path or numpy array)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            result = _whisper_model.transcribe(tmp_path, language="en", fp16=False)
            transcript = result.get("text", "").strip()
            logger.info(f"[Whisper] Transcribed: '{transcript}'")
            return transcript
        finally:
            os.unlink(tmp_path)

    except Exception as e:
        logger.error(f"[Whisper] Transcription error: {e}")
        return None


def transcribe_base64(audio_b64: str) -> Optional[str]:
    """
    Transcribe audio sent as a base64-encoded string from the frontend.
    Frontend should encode as base64(audio_bytes) where audio_bytes is WAV/WebM.
    """
    try:
        audio_bytes = base64.b64decode(audio_b64)
        return transcribe_audio_bytes(audio_bytes)
    except Exception as e:
        logger.error(f"[Whisper] Base64 decode error: {e}")
        return None
