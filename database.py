# Vocabulary Quest - SQLite persistence for sessions and quiz results.
"""SQLite persistence for Vocabulary Quest sessions and quiz results."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path


DEFAULT_DATABASE = Path(__file__).with_name("vocab_quest.db")


class VocabularyDatabase:
    """Save and retrieve learning sessions using SQLite."""

    def __init__(self, database_path: str | Path = DEFAULT_DATABASE) -> None:
        """Open the database and create all required tables."""
        self.connection = sqlite3.connect(database_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.create_tables()

    def create_tables(self) -> None:
        """Create session, vocabulary, and answer tables when they do not exist."""
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS learning_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                language TEXT NOT NULL,
                topic TEXT NOT NULL,
                score INTEGER,
                total_questions INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS vocabulary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                position INTEGER NOT NULL,
                word TEXT NOT NULL,
                translation TEXT NOT NULL,
                example_sentence TEXT NOT NULL,
                sentence_translation TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES learning_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS quiz_answers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                position INTEGER NOT NULL,
                question TEXT NOT NULL,
                choices_json TEXT NOT NULL,
                correct_answer TEXT NOT NULL,
                user_answer TEXT NOT NULL,
                is_correct INTEGER NOT NULL,
                explanation TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES learning_sessions(id) ON DELETE CASCADE
            );
            """
        )
        self.connection.commit()

    def create_session(
        self, language: str, topic: str, vocabulary: list[dict]
    ) -> int:
        """Save a new language/topic session and its vocabulary, returning its ID."""
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO learning_sessions (language, topic) VALUES (?, ?)",
                (language, topic),
            )
            session_id = int(cursor.lastrowid)
            rows = [
                (
                    session_id,
                    position,
                    item["word"],
                    item["translation"],
                    item["example_sentence"],
                    item["sentence_translation"],
                )
                for position, item in enumerate(vocabulary, start=1)
            ]
            self.connection.executemany(
                """
                INSERT INTO vocabulary (
                    session_id, position, word, translation,
                    example_sentence, sentence_translation
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return session_id

    def save_quiz_result(
        self, session_id: int, score_data: dict
    ) -> None:
        """Save the final score and each answer for an existing session."""
        with self.connection:
            self.connection.execute(
                """
                UPDATE learning_sessions
                SET score = ?, total_questions = ?
                WHERE id = ?
                """,
                (score_data["score"], score_data["total"], session_id),
            )
            self.connection.execute(
                "DELETE FROM quiz_answers WHERE session_id = ?", (session_id,)
            )
            rows = [
                (
                    session_id,
                    position,
                    result["question"],
                    json.dumps(result["choices"], ensure_ascii=False),
                    result["correct_answer"],
                    result["user_answer"],
                    int(result["is_correct"]),
                    result["explanation"],
                )
                for position, result in enumerate(score_data["results"], start=1)
            ]
            self.connection.executemany(
                """
                INSERT INTO quiz_answers (
                    session_id, position, question, choices_json,
                    correct_answer, user_answer, is_correct, explanation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

    def list_sessions(self) -> list[dict]:
        """Return saved sessions with newest sessions first."""
        rows = self.connection.execute(
            """
            SELECT id, language, topic, score, total_questions, created_at
            FROM learning_sessions
            ORDER BY id DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]

    def get_session(self, session_id: int) -> dict | None:
        """Return one session with its vocabulary and saved quiz answers."""
        session_row = self.connection.execute(
            "SELECT * FROM learning_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if session_row is None:
            return None

        vocabulary_rows = self.connection.execute(
            """
            SELECT word, translation, example_sentence, sentence_translation
            FROM vocabulary
            WHERE session_id = ?
            ORDER BY position
            """,
            (session_id,),
        ).fetchall()
        answer_rows = self.connection.execute(
            """
            SELECT question, choices_json, correct_answer, user_answer,
                   is_correct, explanation
            FROM quiz_answers
            WHERE session_id = ?
            ORDER BY position
            """,
            (session_id,),
        ).fetchall()

        answers: list[dict] = []
        for row in answer_rows:
            answer = dict(row)
            answer["choices"] = json.loads(answer.pop("choices_json"))
            answer["is_correct"] = bool(answer["is_correct"])
            answers.append(answer)

        return {
            "session": dict(session_row),
            "vocabulary": [dict(row) for row in vocabulary_rows],
            "answers": answers,
        }

    def close(self) -> None:
        """Close the SQLite connection."""
        self.connection.close()

