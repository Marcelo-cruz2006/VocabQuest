# Vocabulary Quest

Vocabulary Quest is a Python desktop application that uses the Gemini API to
teach vocabulary in a language and topic selected by the user. It generates ten
words with examples, creates a five-question quiz, calculates the score in
Python, and saves learning history in SQLite.

## Project requirements covered

- **Gemini API:** `gemini_service.py` connects through Google's supported
  OpenAI-compatible Gemini endpoint over HTTP/1.1 and validates its JSON output
  against the application's required fields.
- **Response processing:** Gemini's JSON text is parsed, validated, and changed
  into Python lists of dictionaries before the application uses it.
- **GUI:** `app.py` provides Learn, Quiz, and Saved Results tabs with Tkinter.
- **SQLite:** `database.py` stores language, topic, vocabulary, final scores,
  questions, and individual answers in three related tables.
- **Python organization:** API, database, scoring, and GUI responsibilities are
  separated into documented functions and classes.

## Setup

Python 3.11 or newer is required. Tkinter is included with the standard
Python installers from [python.org](https://www.python.org/downloads/).

1. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install the Gemini SDK:

   ```bash
   pip install -r requirements.txt
   ```

3. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).
   Either paste it into the app's masked API-key field or set it before running:

   ```bash
   export GEMINI_API_KEY="your-api-key-here"
   ```

   You can optionally choose another compatible model with `GEMINI_MODEL`. The
   default is `gemini-3.5-flash-lite`.

4. Start the application:

   ```bash
   python3 app.py
   ```

The key entered in the GUI is used only for the current run and is never saved.
The local database is created as `vocab_quest.db` the first time the app starts.

## How to use it

1. Select or type any language and topic, then click **Generate 10 Words**.
2. Review each word, translation, example sentence, and sentence translation.
3. Click **Create Quiz from These Words**, answer all five questions, and submit.
4. Open **Saved Results** to review previous vocabulary and quiz corrections.

## Files

- `app.py` — Tkinter GUI and application workflow
- `gemini_service.py` — Gemini calls, JSON parsing, and validation
- `database.py` — SQLite schema and save/retrieve functions
- `quiz_logic.py` — Python quiz scoring
