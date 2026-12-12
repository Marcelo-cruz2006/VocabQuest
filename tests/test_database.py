# Vocabulary Quest - tests for SQLite persistence.
"""Tests for saving and retrieving Vocabulary Quest SQLite data."""

import tempfile
import unittest
from pathlib import Path

from database import VocabularyDatabase


def database_vocabulary() -> list[dict]:
    """Return vocabulary rows suitable for a database round trip."""
    return [
        {
            "word": f"mot-{number}",
            "translation": f"word-{number}",
            "example_sentence": f"Phrase {number}",
            "sentence_translation": f"Sentence {number}",
        }
        for number in range(1, 11)
    ]


class DatabaseTests(unittest.TestCase):
    """Verify SQLite sessions, vocabulary, and quiz answers round trip."""

    def setUp(self) -> None:
        """Create an isolated temporary SQLite database for each test."""
        self.temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(self.temporary_directory.name) / "test.db"
        self.database = VocabularyDatabase(database_path)

    def tearDown(self) -> None:
        """Close and remove the test database."""
        self.database.close()
        self.temporary_directory.cleanup()

    def test_save_and_retrieve_complete_session(self) -> None:
        """Persist language, topic, ten words, score, and an answer record."""
        session_id = self.database.create_session(
            "French", "Food", database_vocabulary()
        )
        score_data = {
            "score": 1,
            "total": 1,
            "results": [
                {
                    "question": "Translate mot-1.",
                    "choices": ["word-1", "word-2", "word-3", "word-4"],
                    "correct_answer": "word-1",
                    "user_answer": "word-1",
                    "is_correct": True,
                    "explanation": "mot-1 means word-1.",
                }
            ],
        }

        self.database.save_quiz_result(session_id, score_data)
        saved = self.database.get_session(session_id)

        self.assertIsNotNone(saved)
        self.assertEqual(saved["session"]["language"], "French")
        self.assertEqual(saved["session"]["score"], 1)
        self.assertEqual(len(saved["vocabulary"]), 10)
        self.assertEqual(saved["answers"][0]["choices"][0], "word-1")
        self.assertTrue(saved["answers"][0]["is_correct"])


if __name__ == "__main__":
    unittest.main()
