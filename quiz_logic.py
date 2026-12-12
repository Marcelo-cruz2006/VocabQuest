# Vocabulary Quest - pure Python quiz-scoring helpers.
"""Pure Python helpers for scoring Vocabulary Quest quizzes.

The functions in this module intentionally use lists and dictionaries so the
quiz data is easy to inspect, display in Tkinter, and save to SQLite.
"""


def calculate_score(questions: list[dict], answers: list[str]) -> dict:
    """Calculate a quiz score and return detailed results for every question."""
    if len(questions) != len(answers):
        raise ValueError("There must be one answer for every quiz question.")

    correct_count = 0
    results: list[dict] = []

    for question, user_answer in zip(questions, answers):
        correct_answer = question["correct_answer"]
        is_correct = user_answer == correct_answer
        if is_correct:
            correct_count += 1

        results.append(
            {
                "question": question["question"],
                "choices": list(question["choices"]),
                "correct_answer": correct_answer,
                "user_answer": user_answer,
                "is_correct": is_correct,
                "explanation": question.get("explanation", ""),
            }
        )

    total = len(questions)
    percentage = round((correct_count / total) * 100) if total else 0
    return {
        "score": correct_count,
        "total": total,
        "percentage": percentage,
        "results": results,
    }

