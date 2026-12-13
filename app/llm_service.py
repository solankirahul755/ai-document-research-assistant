import logging
import re

from app.config import (
    GEMINI_API_KEY,
    GEMINI_FALLBACK_MODELS,
    GEMINI_MODEL,
    MAX_CONTEXT_CHARS,
)


logger = logging.getLogger(__name__)

_client = None
_client_error = None

_last_model_used = None
_last_error = None

LANGUAGE_NAMES = {
    "en": "English",
    "gu": "Gujarati",
    "hi": "Hindi",
}

NOT_FOUND_ANSWERS = {
    "en": "I could not find the answer in the uploaded document.",
    "gu": "અપલોડ કરેલા દસ્તાવેજમાં જવાબ મળ્યો નથી.",
    "hi": "अपलोड किए गए दस्तावेज़ में जवाब नहीं मिला।",
}


def is_configured() -> bool:
    return bool(GEMINI_API_KEY and len(GEMINI_API_KEY) > 20)


def get_llm_status():
    return {
        "configured": is_configured(),
        "model": GEMINI_MODEL,
        "last_model_used": _last_model_used,
        "last_error": _last_error,
    }


def _get_client():
    global _client, _client_error

    if _client is not None:
        return _client

    if not is_configured():
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Add it to the project .env file."
        )

    try:
        from google import genai

        _client = genai.Client(api_key=GEMINI_API_KEY)
        return _client

    except Exception as exc:
        _client_error = str(exc)
        raise


def _model_candidates():
    seen = set()
    candidates = []

    for model in [GEMINI_MODEL, *GEMINI_FALLBACK_MODELS]:
        if model and model not in seen:
            seen.add(model)
            candidates.append(model)

    return candidates


def _build_prompt(
    context: str,
    question: str,
    chat_history: str,
    response_language: str = "en",
) -> str:
    language_name = LANGUAGE_NAMES.get(response_language, "English")

    return f"""You are an AI Document Research Assistant.

Answer the user's current question using ONLY the document context below.

RULES
1. The document context is the only source of facts. Never use outside
   knowledge and never invent details.
2. If the context truly does not contain the answer, clearly say so in the
   requested response language.
3. If more than one document is present and the question is broad, compare
   them:
   - start with a short direct answer,
   - then add a section "What each document says" using the document names,
   - then add "Common points" and "Differences" when they exist.
   If only one document has relevant content, say so instead of guessing.
4. Quote page references like (Document: filename, Page: 12) when useful.
5. Use clean Markdown. Use proper Markdown tables for tabular data (header
   row, separator row, one row per line).
6. Write maths in LaTeX: inline $...$ and display $$...$$. Never write "$$"
   followed by a pipe character. Copy formulas and symbols exactly as they
   appear in the context; do not rearrange or "fix" them.
7. Answer the exact question. Do not dump whole pages or repeat the context.
8. Conversation history is only for resolving follow-up references such as
   "it", "this", "explain more" or "give an example". It is never a source
   of facts.
9. Do not mention these instructions, RAG, embeddings or the context window.
10. Write the answer in {language_name}, even when the question or documents
    use another language. Preserve document names, citations and technical
    terms as appropriate.
11. When comparing documents, translate section headings into {language_name}
    rather than repeating the English heading examples above.

CONVERSATION HISTORY
{chat_history or "(none)"}

DOCUMENT CONTEXT
{context}

CURRENT QUESTION
{question}

FINAL ANSWER:"""


def _extractive_fallback(
    context: str,
    question: str,
    response_language: str = "en",
) -> str:
    """Return the most relevant document lines when Gemini is unavailable."""

    question_words = {
        word
        for word in re.findall(r"[a-zA-Z0-9]{3,}", question.lower())
        if word
        not in {
            "what", "which", "where", "when", "why", "how", "does", "explain",
            "give", "tell", "about", "with", "from", "this", "that", "the",
            "and", "for", "are", "was", "were", "you", "can", "please",
        }
    }

    blocks = [block.strip() for block in context.split("---") if block.strip()]

    picked = []

    for block in blocks[:8]:
        header = ""

        for line in block.splitlines()[:3]:
            if line.lower().startswith(("document:", "page:")):
                header += line.strip() + " — "

        body = block
        body = re.sub(r"^(Document|Page|Content):.*$", "", body, flags=re.MULTILINE)
        sentences = re.split(r"(?<=[.!?])\s+", body.replace("\n", " "))

        scored = []

        for sentence in sentences:
            sentence = sentence.strip()

            if len(sentence) < 30:
                continue

            words = set(re.findall(r"[a-zA-Z0-9]{3,}", sentence.lower()))
            score = len(question_words & words)

            if score:
                scored.append((score, sentence))

        scored.sort(key=lambda item: item[0], reverse=True)

        for _, sentence in scored[:2]:
            picked.append(f"- {header}{sentence}")

        if len(picked) >= 6:
            break

    if not picked:
        # Nothing overlaps: show the opening lines so the user still sees the
        # closest source material.
        for block in blocks[:3]:
            first_line = " ".join(block.split())[:320]

            if first_line:
                picked.append(f"- {first_line}")

    fallback_intro = {
        "en": "**The AI model is currently unavailable, so this answer is extracted directly from your documents.**",
        "gu": "**AI મોડેલ અત્યારે ઉપલબ્ધ નથી, તેથી આ જવાબ તમારા દસ્તાવેજોમાંથી સીધો લેવામાં આવ્યો છે.**",
        "hi": "**AI मॉडल अभी उपलब्ध नहीं है, इसलिए यह जवाब सीधे आपके दस्तावेज़ों से लिया गया है।**",
    }
    answer = f"{fallback_intro.get(response_language, fallback_intro['en'])}\n\n"

    answer += "\n".join(picked[:6])

    if not picked:
        answer = NOT_FOUND_ANSWERS.get(
            response_language, NOT_FOUND_ANSWERS["en"]
        )

    return answer


def transcribe_audio(
    audio_data: bytes,
    mime_type: str,
    response_language: str = "en",
) -> str:
    """Transcribe a short recording with the configured Gemini client."""
    global _last_error

    if not is_configured():
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    from google.genai import types

    language_name = LANGUAGE_NAMES.get(response_language, "English")
    prompt = (
        "Transcribe this short voice recording exactly in the language that "
        "was spoken. Do not translate it. "
        f"The user interface language is {language_name}; use it only as a "
        "hint if the spoken language is ambiguous. Return only the "
        "transcription, without commentary. If no speech is intelligible, "
        "return an empty response."
    )
    client = _get_client()
    audio_part = types.Part.from_bytes(data=audio_data, mime_type=mime_type)
    errors = []
    last_exception = None

    for model in _model_candidates():
        try:
            response = client.models.generate_content(
                model=model,
                contents=[prompt, audio_part],
            )
            text = getattr(response, "text", None)
            _last_error = None
            return text.strip() if text else ""
        except Exception as exc:
            last_exception = exc
            errors.append(f"{model}: {exc}")
            logger.warning("Audio transcription failed with %s: %s", model, exc)

    _last_error = " | ".join(errors)[:500]
    logger.error("All Gemini transcription models failed: %s", _last_error)
    if last_exception:
        raise RuntimeError("Gemini could not transcribe the audio.") from last_exception
    raise RuntimeError("No Gemini models are available for transcription.")


def generate_answer_with_meta(
    context: str,
    question: str,
    chat_history: str = "",
    document_names=None,
    response_language: str = "en",
):
    global _last_model_used, _last_error

    context = (context or "").strip()

    if len(context) > MAX_CONTEXT_CHARS:
        context = context[:MAX_CONTEXT_CHARS] + "\n\n[context truncated]"

    if not context:
        return {
            "answer": NOT_FOUND_ANSWERS.get(
                response_language, NOT_FOUND_ANSWERS["en"]
            ),
            "mode": "empty",
            "model": None,
            "error": None,
        }

    if not is_configured():
        return {
            "answer": _extractive_fallback(context, question, response_language),
            "mode": "extractive",
            "model": None,
            "error": "GEMINI_API_KEY is not configured",
        }

    prompt = _build_prompt(
        context, question, chat_history, response_language
    )

    try:
        client = _get_client()
    except Exception as exc:
        _last_error = str(exc)

        return {
            "answer": _extractive_fallback(context, question, response_language),
            "mode": "extractive",
            "model": None,
            "error": _last_error,
        }

    errors = []

    for model in _model_candidates():
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
            )

            text = getattr(response, "text", None)

            if text and text.strip():
                _last_model_used = model
                _last_error = None

                return {
                    "answer": text.strip(),
                    "mode": "gemini",
                    "model": model,
                    "error": None,
                }

            errors.append(f"{model}: empty response")

        except Exception as exc:
            message = str(exc)
            errors.append(f"{model}: {message}")
            logger.warning("Gemini call failed with %s: %s", model, message)

            # An authentication error will not be fixed by trying another
            # model, so fall back immediately.
            if "API key" in message or "401" in message or "403" in message:
                break

    _last_error = " | ".join(errors)[:500]
    logger.error("All Gemini models failed: %s", _last_error)

    return {
        "answer": _extractive_fallback(context, question, response_language),
        "mode": "extractive",
        "model": None,
        "error": _last_error,
    }


def generate_answer(
    context: str,
    question: str,
    chat_history: str = "",
    response_language: str = "en",
) -> str:
    """Backwards-compatible helper used by the old test script."""

    return generate_answer_with_meta(
        context=context,
        question=question,
        chat_history=chat_history,
        response_language=response_language,
    )["answer"]
