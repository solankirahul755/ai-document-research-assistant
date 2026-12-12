import unittest

from pydantic import ValidationError

from app.api.search import AskRequest
from app.llm_service import (
    _build_prompt,
    _extractive_fallback,
    generate_answer_with_meta,
)


class LanguageSupportTests(unittest.TestCase):
    def test_ask_request_accepts_supported_response_languages(self):
        for language in ("en", "gu", "hi"):
            with self.subTest(language=language):
                request = AskRequest(
                    question="Summarize this document",
                    response_language=language,
                )
                self.assertEqual(request.response_language, language)

    def test_ask_request_rejects_unsupported_response_language(self):
        with self.assertRaises(ValidationError):
            AskRequest(question="Summarize this document", response_language="fr")

    def test_prompt_requests_the_selected_response_language(self):
        prompt = _build_prompt(
            context="A document excerpt.",
            question="Summarize it.",
            chat_history="",
            response_language="gu",
        )

        self.assertIn("Write the answer in Gujarati", prompt)

    def test_empty_answer_uses_the_selected_response_language(self):
        result = generate_answer_with_meta(
            context="",
            question="",
            response_language="gu",
        )

        self.assertEqual(result["answer"], "અપલોડ કરેલા દસ્તાવેજમાં જવાબ મળ્યો નથી.")

    def test_extractive_fallback_intro_uses_the_selected_response_language(self):
        answer = _extractive_fallback(
            context="Document: notes.pdf\nPage: 1\nContent: No matching detail here.",
            question="unrelated question",
            response_language="hi",
        )

        self.assertTrue(answer.startswith("**AI मॉडल अभी उपलब्ध नहीं है"))


if __name__ == "__main__":
    unittest.main()
