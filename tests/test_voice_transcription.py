import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

from app.api.voice import transcribe_voice
from app.llm_service import transcribe_audio


class VoiceTranscriptionTests(unittest.IsolatedAsyncioTestCase):
    async def test_transcribe_endpoint_passes_recording_and_language(self):
        audio = UploadFile(
            filename="voice.webm",
            file=BytesIO(b"audio bytes"),
            headers=Headers({"content-type": "audio/webm;codecs=opus"}),
        )

        with patch("app.api.voice.transcribe_audio", return_value="નમસ્તે") as transcribe:
            response = await transcribe_voice(audio, "gu")

        self.assertEqual(response, {"transcript": "નમસ્તે"})
        transcribe.assert_called_once_with(
            audio_data=b"audio bytes",
            mime_type="audio/webm",
            response_language="gu",
        )

    async def test_transcribe_endpoint_rejects_unsupported_audio_types(self):
        audio = UploadFile(
            filename="voice.txt",
            file=BytesIO(b"not audio"),
            headers=Headers({"content-type": "text/plain"}),
        )

        with self.assertRaises(HTTPException) as error:
            await transcribe_voice(audio, "en")

        self.assertEqual(error.exception.status_code, 415)

    async def test_transcribe_endpoint_rejects_oversized_recordings(self):
        audio = UploadFile(
            filename="voice.webm",
            file=BytesIO(b"12345"),
            headers=Headers({"content-type": "audio/webm"}),
        )

        with patch("app.api.voice.MAX_AUDIO_BYTES", 4):
            with self.assertRaises(HTTPException) as error:
                await transcribe_voice(audio, "en")

        self.assertEqual(error.exception.status_code, 413)

    def test_audio_transcription_uses_gemini_and_returns_text(self):
        client = SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: SimpleNamespace(
                    text="spoken question"
                )
            )
        )

        with (
            patch("app.llm_service.is_configured", return_value=True),
            patch("app.llm_service._get_client", return_value=client),
            patch("app.llm_service._model_candidates", return_value=["test-model"]),
        ):
            result = transcribe_audio(b"audio", "audio/webm", "en")

        self.assertEqual(result, "spoken question")


if __name__ == "__main__":
    unittest.main()
