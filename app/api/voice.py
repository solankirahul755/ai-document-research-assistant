import logging
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.llm_service import transcribe_audio


router = APIRouter()
logger = logging.getLogger(__name__)

MAX_AUDIO_BYTES = 10 * 1024 * 1024
ALLOWED_AUDIO_TYPES = {
    "audio/aac",
    "audio/mp4",
    "audio/mpeg",
    "audio/ogg",
    "audio/webm",
    "audio/wav",
    "audio/x-wav",
}


@router.post("/transcribe")
async def transcribe_voice(
    audio: UploadFile = File(...),
    response_language: Literal["en", "gu", "hi"] = Form(default="en"),
):
    mime_type = (audio.content_type or "").split(";", maxsplit=1)[0].lower()

    if mime_type not in ALLOWED_AUDIO_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported audio format. Record the question again.",
        )

    try:
        audio_data = await audio.read(MAX_AUDIO_BYTES + 1)
    finally:
        await audio.close()

    if not audio_data:
        raise HTTPException(status_code=400, detail="The audio recording is empty.")

    if len(audio_data) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=413,
            detail="The recording is too large. Keep voice questions short.",
        )

    try:
        transcript = transcribe_audio(
            audio_data=audio_data,
            mime_type=mime_type,
            response_language=response_language,
        )
    except RuntimeError as exc:
        logger.warning("Voice transcription is unavailable: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Voice transcription is unavailable. Check the Gemini API key and try again.",
        ) from exc
    except Exception as exc:
        logger.exception("Voice transcription request failed")
        raise HTTPException(
            status_code=502,
            detail="Voice transcription failed. Check your internet connection and try again.",
        ) from exc

    if not transcript:
        raise HTTPException(
            status_code=422,
            detail="No speech was detected. Check your microphone and try again.",
        )

    return {"transcript": transcript}
