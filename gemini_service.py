# Vocabulary Quest - Gemini API integration and response processing.
"""Gemini API integration and response processing for Vocabulary Quest.

This module asks Gemini for structured JSON, converts each response into
Python data, and validates it before the GUI or database can use it.
"""

from __future__ import annotations

import json
import os
from typing import Any


DEFAULT_MODEL = "gemini-3.5-flash-lite"

VOCABULARY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "vocabulary": {
            "type": "array",
            "minItems": 10,
            "maxItems": 10,
            "items": {
                "type": "object",
                "properties": {
                    "word": {"type": "string"},
                    "translation": {"type": "string"},
                    "example_sentence": {"type": "string"},
                    "sentence_translation": {"type": "string"},
                },
                "required": [
                    "word",
                    "translation",
                    "example_sentence",
                    "sentence_translation",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["vocabulary"],
    "additionalProperties": False,
}

QUIZ_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "minItems": 5,
            "maxItems": 5,
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "choices": {
                        "type": "array",
                        "minItems": 4,
                        "maxItems": 4,
                        "items": {"type": "string"},
                    },
                    "correct_answer": {"type": "string"},
                    "explanation": {"type": "string"},
                },
                "required": [
                    "question",
                    "choices",
                    "correct_answer",
                    "explanation",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["questions"],
    "additionalProperties": False,
}


class GeminiServiceError(RuntimeError):
    """Represent a user-facing Gemini connection or response error."""


def parse_json_response(response_text: str) -> dict:
    """Parse a Gemini response, tolerating Markdown JSON code fences."""
    if not response_text or not response_text.strip():
        raise GeminiServiceError("Gemini returned an empty response.")

    cleaned = response_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise GeminiServiceError(
            "Gemini did not return valid JSON. Please try generating again."
        ) from error

    if not isinstance(parsed, dict):
        raise GeminiServiceError("Gemini returned JSON in an unexpected format.")
    return parsed


def _required_text(item: dict, field: str, item_name: str) -> str:
    """Return one required string field or raise a helpful validation error."""
    value = item.get(field)
    if not isinstance(value, str) or not value.strip():
        raise GeminiServiceError(f"Gemini returned an invalid {item_name}: {field} is missing.")
    return value.strip()


def validate_vocabulary(data: dict) -> list[dict]:
    """Validate and normalize the ten vocabulary dictionaries from Gemini."""
    vocabulary = data.get("vocabulary")
    if not isinstance(vocabulary, list) or len(vocabulary) != 10:
        raise GeminiServiceError("Gemini must return exactly 10 vocabulary words.")

    normalized: list[dict] = []
    seen_words: set[str] = set()
    for item in vocabulary:
        if not isinstance(item, dict):
            raise GeminiServiceError("A vocabulary item was not a dictionary.")
        word = _required_text(item, "word", "vocabulary item")
        if word.casefold() in seen_words:
            raise GeminiServiceError("Gemini returned a duplicate vocabulary word.")
        seen_words.add(word.casefold())
        normalized.append(
            {
                "word": word,
                "translation": _required_text(item, "translation", "vocabulary item"),
                "example_sentence": _required_text(
                    item, "example_sentence", "vocabulary item"
                ),
                "sentence_translation": _required_text(
                    item, "sentence_translation", "vocabulary item"
                ),
            }
        )
    return normalized


def validate_quiz(data: dict) -> list[dict]:
    """Validate and normalize five multiple-choice question dictionaries."""
    questions = data.get("questions")
    if not isinstance(questions, list) or len(questions) < 5:
        raise GeminiServiceError("Gemini must return at least 5 quiz questions.")

    normalized: list[dict] = []
    for item in questions:
        if not isinstance(item, dict):
            raise GeminiServiceError("A quiz question was not a dictionary.")

        choices = item.get("choices")
        if (
            not isinstance(choices, list)
            or len(choices) != 4
            or any(not isinstance(choice, str) or not choice.strip() for choice in choices)
        ):
            raise GeminiServiceError("Every quiz question must have 4 answer choices.")
        clean_choices = [choice.strip() for choice in choices]
        if len({choice.casefold() for choice in clean_choices}) != 4:
            raise GeminiServiceError("Every quiz question needs 4 different choices.")

        correct_answer = _required_text(item, "correct_answer", "quiz question")
        if correct_answer not in clean_choices:
            raise GeminiServiceError(
                "A quiz correct answer was not one of its answer choices."
            )

        normalized.append(
            {
                "question": _required_text(item, "question", "quiz question"),
                "choices": clean_choices,
                "correct_answer": correct_answer,
                "explanation": _required_text(item, "explanation", "quiz question"),
            }
        )
    return normalized


class GeminiService:
    """Generate vocabulary and quizzes through the Gemini API."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        client: Any | None = None,
    ) -> None:
        """Create a Gemini service using an injected client or an API key."""
        self.model = model or os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
        self.api_key = ""
        self.http_client: Any | None = None
        if client is not None:
            self.client = client
            return

        key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        if not key:
            raise GeminiServiceError(
                "No Gemini API key was found. Enter one in the app or set "
                "the GEMINI_API_KEY environment variable."
            )

        try:
            import httpx
            from google import genai
            from google.genai import types
        except ImportError as error:
            raise GeminiServiceError(
                "A Gemini dependency is missing. Run: pip install -r requirements.txt"
            ) from error

        # Pin v1beta so model availability does not depend on the SDK 3.x v1
        # default. Use HTTP/1.1 because some networks reset Gemini HTTP/2 streams.
        self.api_key = key
        self.http_client = httpx.Client(
            http2=False,
            trust_env=False,
            timeout=60.0,
        )
        self.client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                api_version="v1beta",
                httpx_client=self.http_client,
            ),
        )

    def _generate_json(self, prompt: str, schema: dict) -> dict:
        """Call Gemini and process the returned JSON text."""
        schema_instructions = json.dumps(schema, ensure_ascii=False)
        complete_prompt = (
            f"{prompt}\n\nReturn only a JSON object that matches this JSON schema exactly: "
            f"{schema_instructions}"
        )

        # Real API calls use Google's supported OpenAI-compatible endpoint. It
        # travels through a different gateway than generateContent, avoiding
        # generic HTML 400 responses seen on some network paths with AQ keys.
        if self.http_client is not None and self.api_key:
            return self._generate_openai_compatible_json(complete_prompt)

        # Injected clients keep the native SDK contract for fast unit tests.
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=complete_prompt,
                config={
                    "response_mime_type": "application/json",
                    "temperature": 0.4,
                },
            )
        except Exception as error:
            raise GeminiServiceError(f"Gemini request failed: {error}") from error

        response_text = getattr(response, "text", None)
        return parse_json_response(response_text)

    def _generate_openai_compatible_json(self, prompt: str) -> dict:
        """Call Gemini's OpenAI-compatible endpoint with Bearer authentication."""
        endpoint = (
            "https://generativelanguage.googleapis.com/"
            "v1beta/openai/chat/completions"
        )
        try:
            response = self.http_client.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.4,
                },
            )
        except Exception as error:
            raise GeminiServiceError(
                f"Could not connect to Gemini over HTTP/1.1: {error}"
            ) from error

        if response.status_code >= 400:
            response_preview = response.text.strip()[:500]
            raise GeminiServiceError(
                f"Gemini returned HTTP {response.status_code}: {response_preview}"
            )

        try:
            response_data = response.json()
            response_text = response_data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise GeminiServiceError(
                "Gemini returned an unexpected compatibility response."
            ) from error

        return parse_json_response(response_text)

    def generate_vocabulary(self, language: str, topic: str) -> list[dict]:
        """Ask Gemini for exactly ten vocabulary items and validate the response."""
        prompt = (
            f"Create exactly 10 useful, non-duplicate {language} vocabulary words "
            f"about {topic}. For each item, give its English translation, a natural "
            f"example sentence in {language}, and the sentence's English translation. "
            "Keep the material accurate and appropriate for a language learner."
        )
        return validate_vocabulary(self._generate_json(prompt, VOCABULARY_SCHEMA))

    def generate_quiz(
        self, language: str, topic: str, vocabulary: list[dict]
    ) -> list[dict]:
        """Ask Gemini for five questions based only on the supplied vocabulary."""
        vocabulary_json = json.dumps(vocabulary, ensure_ascii=False)
        prompt = (
            f"Create exactly 5 multiple-choice questions for a learner of {language} "
            f"studying the topic {topic}. Use only the supplied vocabulary data. Mix "
            "translation, sentence-completion, and meaning questions. Each question "
            "must have exactly 4 distinct choices, and correct_answer must exactly "
            f"match one choice. Vocabulary data: {vocabulary_json}"
        )
        return validate_quiz(self._generate_json(prompt, QUIZ_SCHEMA))

