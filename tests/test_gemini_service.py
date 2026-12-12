# Vocabulary Quest - tests for Gemini response parsing and validation.
"""Tests for Gemini response parsing and validation without making API calls."""

import json
import unittest

from gemini_service import (
    GeminiService,
    GeminiServiceError,
    parse_json_response,
    validate_quiz,
    validate_vocabulary,
)


def sample_vocabulary() -> list[dict]:
    """Build ten valid vocabulary dictionaries for tests."""
    return [
        {
            "word": f"palabra-{number}",
            "translation": f"word-{number}",
            "example_sentence": f"Una frase con palabra-{number}.",
            "sentence_translation": f"A sentence with word-{number}.",
        }
        for number in range(1, 11)
    ]


class FakeResponse:
    """Provide the text property returned by the real Gemini SDK."""

    def __init__(self, text: str) -> None:
        """Store response text for the fake models client."""
        self.text = text


class FakeModels:
    """Record generateContent arguments and return configured JSON."""

    def __init__(self, payload: dict) -> None:
        """Store a payload that will be serialized as the model response."""
        self.payload = payload
        self.last_arguments: dict = {}

    def generate_content(self, **arguments: object) -> FakeResponse:
        """Return a fake response and remember how the service called Gemini."""
        self.last_arguments = arguments
        return FakeResponse(json.dumps(self.payload))


class FakeClient:
    """Match the client.models shape used by GeminiService."""

    def __init__(self, payload: dict) -> None:
        """Create a fake models endpoint."""
        self.models = FakeModels(payload)


class FakeHttpResponse:
    """Represent a successful Gemini compatibility response."""

    status_code = 200
    text = ""

    def __init__(self, payload: dict) -> None:
        """Store a JSON payload returned by the fake endpoint."""
        self.payload = payload

    def json(self) -> dict:
        """Return the configured compatibility response payload."""
        return {
            "choices": [
                {"message": {"content": json.dumps(self.payload)}}
            ]
        }


class FakeHttpClient:
    """Record a compatibility request without accessing the internet."""

    def __init__(self, payload: dict) -> None:
        """Store the Gemini payload that the fake response will contain."""
        self.payload = payload
        self.last_url = ""
        self.last_arguments: dict = {}

    def post(self, url: str, **arguments: object) -> FakeHttpResponse:
        """Record one POST call and return a successful fake response."""
        self.last_url = url
        self.last_arguments = arguments
        return FakeHttpResponse(self.payload)


class GeminiProcessingTests(unittest.TestCase):
    """Verify Gemini text becomes safe lists and dictionaries."""

    def test_parse_json_response_removes_markdown_fence(self) -> None:
        """Accept fenced JSON even though structured output normally omits fences."""
        result = parse_json_response('```json\n{"vocabulary": []}\n```')
        self.assertEqual(result, {"vocabulary": []})

    def test_validate_vocabulary_requires_ten_unique_words(self) -> None:
        """Accept exactly ten complete and unique vocabulary dictionaries."""
        result = validate_vocabulary({"vocabulary": sample_vocabulary()})
        self.assertEqual(len(result), 10)
        self.assertIsInstance(result, list)
        self.assertIsInstance(result[0], dict)

    def test_validate_quiz_rejects_answer_outside_choices(self) -> None:
        """Reject a question when its declared answer cannot be selected."""
        question = {
            "question": "What does hola mean?",
            "choices": ["hello", "goodbye", "please", "thanks"],
            "correct_answer": "welcome",
            "explanation": "Hola means hello.",
        }
        with self.assertRaises(GeminiServiceError):
            validate_quiz({"questions": [question] * 5})

    def test_service_calls_gemini_and_processes_response(self) -> None:
        """Use the Gemini client contract and return processed vocabulary."""
        client = FakeClient({"vocabulary": sample_vocabulary()})
        service = GeminiService(client=client)

        result = service.generate_vocabulary("Spanish", "Travel")

        self.assertEqual(len(result), 10)
        self.assertEqual(client.models.last_arguments["model"], "gemini-3.5-flash-lite")
        config = client.models.last_arguments["config"]
        self.assertEqual(config["response_mime_type"], "application/json")
        self.assertIn("JSON schema", client.models.last_arguments["contents"])

    def test_compatibility_endpoint_processes_json(self) -> None:
        """Use Gemini's alternate HTTP/1.1 gateway with Bearer authentication."""
        service = GeminiService(client=FakeClient({}))
        http_client = FakeHttpClient({"vocabulary": sample_vocabulary()})
        service.api_key = "test-key"
        service.http_client = http_client

        result = service.generate_vocabulary("Spanish", "Travel")

        self.assertEqual(len(result), 10)
        self.assertIn("/openai/chat/completions", http_client.last_url)
        headers = http_client.last_arguments["headers"]
        self.assertEqual(headers["Authorization"], "Bearer test-key")
        request_json = http_client.last_arguments["json"]
        self.assertEqual(request_json["response_format"], {"type": "json_object"})


if __name__ == "__main__":
    unittest.main()

