# Vocabulary Quest - tests for pure Python quiz scoring.
"""Tests for the pure Python Vocabulary Quest scoring logic."""

import unittest

from quiz_logic import calculate_score


class QuizLogicTests(unittest.TestCase):
    """Verify that quiz answers are scored and explained correctly."""

    def test_calculate_score_returns_details(self) -> None:
        """Count correct choices and retain details needed by SQLite and the GUI."""
        questions = [
            {
                "question": "Translate hola.",
                "choices": ["hello", "bye", "please", "thanks"],
                "correct_answer": "hello",
                "explanation": "Hola means hello.",
            },
            {
                "question": "Translate gracias.",
                "choices": ["hello", "bye", "please", "thanks"],
                "correct_answer": "thanks",
                "explanation": "Gracias means thanks.",
            },
        ]

        score = calculate_score(questions, ["hello", "please"])

        self.assertEqual(score["score"], 1)
        self.assertEqual(score["total"], 2)
        self.assertEqual(score["percentage"], 50)
        self.assertTrue(score["results"][0]["is_correct"])
        self.assertFalse(score["results"][1]["is_correct"])


if __name__ == "__main__":
    unittest.main()

