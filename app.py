# Vocabulary Quest - python.
# Author: Marcelo Cruz

"""Tkinter graphical application for the Vocabulary Quest project.

Users generate vocabulary with Gemini, study examples, take a quiz, and review
sessions saved in SQLite. API work runs in background threads to keep the GUI
responsive.
"""

from __future__ import annotations

import threading
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk
from typing import Any

from database import VocabularyDatabase
from gemini_service import GeminiService, GeminiServiceError
from quiz_logic import calculate_score


class VocabularyQuestApp:
    """Build and coordinate the Vocabulary Quest Tkinter interface."""

    def __init__(self, root: tk.Tk) -> None:
        """Initialize state, database access, styles, and all GUI tabs."""
        self.root = root
        self.root.title("Vocabulary Quest")
        self.root.geometry("1100x760")
        self.root.minsize(900, 650)
        self.database = VocabularyDatabase()

        self.vocabulary: list[dict] = []
        self.quiz_questions: list[dict] = []
        self.answer_variables: list[tk.StringVar] = []
        self.session_id: int | None = None
        self.current_language = ""
        self.current_topic = ""
        self.busy = False

        self._configure_styles()
        self._build_interface()
        self.refresh_saved_sessions()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _configure_styles(self) -> None:
        """Apply a simple, readable style to the Tkinter widgets."""
        style = ttk.Style(self.root)
        style.configure("Title.TLabel", font=("TkDefaultFont", 24, "bold"))
        style.configure("Heading.TLabel", font=("TkDefaultFont", 14, "bold"))
        style.configure("Question.TLabel", font=("TkDefaultFont", 11, "bold"))
        style.configure("Accent.TButton", font=("TkDefaultFont", 10, "bold"))
        style.configure("Treeview", rowheight=28)

    def _build_interface(self) -> None:
        """Create the application title, tab notebook, and status bar."""
        outer = ttk.Frame(self.root, padding=16)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Vocabulary Quest", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            outer,
            text="Learn ten new words, practice with a Gemini-generated quiz, and track your results.",
        ).pack(anchor="w", pady=(2, 12))

        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill="both", expand=True)

        self.learn_tab = ttk.Frame(self.notebook, padding=14)
        self.quiz_tab = ttk.Frame(self.notebook, padding=14)
        self.saved_tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(self.learn_tab, text="1. Learn New Words")
        self.notebook.add(self.quiz_tab, text="2. Take a Quiz")
        self.notebook.add(self.saved_tab, text="3. Saved Results")

        self._build_learn_tab()
        self._build_quiz_tab()
        self._build_saved_tab()

        self.status_variable = tk.StringVar(value="Ready")
        ttk.Label(outer, textvariable=self.status_variable, relief="sunken", padding=5).pack(
            fill="x", pady=(10, 0)
        )

    def _build_learn_tab(self) -> None:
        """Create language/topic controls and the vocabulary table."""
        controls = ttk.LabelFrame(self.learn_tab, text="Choose what to study", padding=12)
        controls.pack(fill="x")

        ttk.Label(controls, text="Language:").grid(row=0, column=0, sticky="w")
        self.language_variable = tk.StringVar(value="Spanish")
        self.language_box = ttk.Combobox(
            controls,
            textvariable=self.language_variable,
            values=("Spanish", "French", "Portuguese", "German", "Italian", "Japanese"),
            width=20,
        )
        self.language_box.grid(row=1, column=0, padx=(0, 12), sticky="ew")

        ttk.Label(controls, text="Topic:").grid(row=0, column=1, sticky="w")
        self.topic_variable = tk.StringVar(value="Travel")
        self.topic_box = ttk.Combobox(
            controls,
            textvariable=self.topic_variable,
            values=("Food", "Travel", "School", "Everyday conversations", "Work", "Hobbies"),
            width=26,
        )
        self.topic_box.grid(row=1, column=1, padx=(0, 12), sticky="ew")

        ttk.Label(controls, text="Gemini API key (not saved):").grid(
            row=0, column=2, sticky="w"
        )
        self.api_key_entry = ttk.Entry(controls, show="•", width=32)
        self.api_key_entry.grid(row=1, column=2, padx=(0, 12), sticky="ew")

        self.generate_button = ttk.Button(
            controls,
            text="Generate 10 Words",
            style="Accent.TButton",
            command=self.generate_vocabulary,
        )
        self.generate_button.grid(row=1, column=3, sticky="ew")
        controls.columnconfigure(2, weight=1)

        ttk.Label(
            controls,
            text="Leave the API key blank to use the GEMINI_API_KEY environment variable.",
        ).grid(row=2, column=0, columnspan=4, sticky="w", pady=(8, 0))

        table_frame = ttk.Frame(self.learn_tab)
        table_frame.pack(fill="both", expand=True, pady=(14, 10))
        columns = ("word", "translation", "sentence", "sentence_translation")
        self.vocabulary_tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "word": "Word",
            "translation": "English Translation",
            "sentence": "Example Sentence",
            "sentence_translation": "Sentence in English",
        }
        widths = {"word": 140, "translation": 170, "sentence": 330, "sentence_translation": 330}
        for column in columns:
            self.vocabulary_tree.heading(column, text=headings[column])
            self.vocabulary_tree.column(column, width=widths[column], minwidth=100)

        vertical_scroll = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.vocabulary_tree.yview
        )
        horizontal_scroll = ttk.Scrollbar(
            table_frame, orient="horizontal", command=self.vocabulary_tree.xview
        )
        self.vocabulary_tree.configure(
            yscrollcommand=vertical_scroll.set, xscrollcommand=horizontal_scroll.set
        )
        self.vocabulary_tree.grid(row=0, column=0, sticky="nsew")
        vertical_scroll.grid(row=0, column=1, sticky="ns")
        horizontal_scroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        self.quiz_button = ttk.Button(
            self.learn_tab,
            text="Create Quiz from These Words",
            command=self.generate_quiz,
            state="disabled",
        )
        self.quiz_button.pack(anchor="e")

    def _build_quiz_tab(self) -> None:
        """Create a scrollable area for quiz questions and feedback."""
        ttk.Label(self.quiz_tab, text="Vocabulary Quiz", style="Heading.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            self.quiz_tab,
            text="Generate vocabulary first, then create a five-question quiz.",
        ).pack(anchor="w", pady=(0, 8))

        quiz_container = ttk.Frame(self.quiz_tab)
        quiz_container.pack(fill="both", expand=True)
        self.quiz_canvas = tk.Canvas(quiz_container, highlightthickness=0)
        quiz_scroll = ttk.Scrollbar(
            quiz_container, orient="vertical", command=self.quiz_canvas.yview
        )
        self.quiz_content = ttk.Frame(self.quiz_canvas, padding=(2, 2, 14, 2))
        self.quiz_window = self.quiz_canvas.create_window(
            (0, 0), window=self.quiz_content, anchor="nw"
        )
        self.quiz_canvas.configure(yscrollcommand=quiz_scroll.set)
        self.quiz_content.bind("<Configure>", self._update_quiz_scroll_region)
        self.quiz_canvas.bind("<Configure>", self._resize_quiz_content)
        self.quiz_canvas.pack(side="left", fill="both", expand=True)
        quiz_scroll.pack(side="right", fill="y")

        actions = ttk.Frame(self.quiz_tab)
        actions.pack(fill="x", pady=(10, 0))
        self.quiz_score_variable = tk.StringVar(value="")
        ttk.Label(actions, textvariable=self.quiz_score_variable, style="Heading.TLabel").pack(
            side="left"
        )
        self.submit_quiz_button = ttk.Button(
            actions, text="Submit Answers", command=self.submit_quiz, state="disabled"
        )
        self.submit_quiz_button.pack(side="right")

    def _build_saved_tab(self) -> None:
        """Create saved-session browsing controls and a detail display."""
        toolbar = ttk.Frame(self.saved_tab)
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Label(toolbar, text="Saved Learning Sessions", style="Heading.TLabel").pack(
            side="left"
        )
        ttk.Button(toolbar, text="Refresh", command=self.refresh_saved_sessions).pack(
            side="right"
        )

        panes = ttk.Panedwindow(self.saved_tab, orient="horizontal")
        panes.pack(fill="both", expand=True)
        list_frame = ttk.Frame(panes)
        details_frame = ttk.Frame(panes)
        panes.add(list_frame, weight=2)
        panes.add(details_frame, weight=3)

        columns = ("language", "topic", "score", "date")
        self.sessions_tree = ttk.Treeview(
            list_frame, columns=columns, show="headings", selectmode="browse"
        )
        for column, title, width in (
            ("language", "Language", 110),
            ("topic", "Topic", 130),
            ("score", "Score", 75),
            ("date", "Created", 145),
        ):
            self.sessions_tree.heading(column, text=title)
            self.sessions_tree.column(column, width=width, minwidth=65)
        sessions_scroll = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.sessions_tree.yview
        )
        self.sessions_tree.configure(yscrollcommand=sessions_scroll.set)
        self.sessions_tree.pack(side="left", fill="both", expand=True)
        sessions_scroll.pack(side="right", fill="y")
        self.sessions_tree.bind("<<TreeviewSelect>>", self.show_saved_session)

        self.saved_details = tk.Text(details_frame, wrap="word", state="disabled", padx=12, pady=8)
        details_scroll = ttk.Scrollbar(
            details_frame, orient="vertical", command=self.saved_details.yview
        )
        self.saved_details.configure(yscrollcommand=details_scroll.set)
        self.saved_details.pack(side="left", fill="both", expand=True)
        details_scroll.pack(side="right", fill="y")

    def _update_quiz_scroll_region(self, _event: tk.Event) -> None:
        """Update the quiz canvas scrollable area after its contents change."""
        self.quiz_canvas.configure(scrollregion=self.quiz_canvas.bbox("all"))

    def _resize_quiz_content(self, event: tk.Event) -> None:
        """Keep the quiz content frame the same width as its canvas."""
        self.quiz_canvas.itemconfigure(self.quiz_window, width=event.width)

    def _set_busy(self, busy: bool, message: str) -> None:
        """Update status and controls while a background API task is active."""
        self.busy = busy
        self.status_variable.set(message)
        self.generate_button.configure(state="disabled" if busy else "normal")
        quiz_state = "disabled" if busy or not self.vocabulary else "normal"
        self.quiz_button.configure(state=quiz_state)

    def _run_background(
        self,
        task: Callable[[], Any],
        on_success: Callable[[Any], None],
        status_message: str,
    ) -> None:
        """Run blocking API work in a thread and return results on Tk's main thread."""
        if self.busy:
            return
        self._set_busy(True, status_message)

        def runner() -> None:
            """Execute one task and schedule success or error handling in Tkinter."""
            try:
                result = task()
            except Exception as error:
                self.root.after(0, lambda captured=error: self._background_error(captured))
            else:
                self.root.after(0, lambda captured=result: self._background_success(on_success, captured))

        threading.Thread(target=runner, daemon=True).start()

    def _background_success(
        self, callback: Callable[[Any], None], result: Any
    ) -> None:
        """Restore controls and deliver a successful background result."""
        self._set_busy(False, "Ready")
        callback(result)

    def _background_error(self, error: Exception) -> None:
        """Restore controls and display a background task error."""
        self._set_busy(False, "Request failed")
        message = str(error) if isinstance(error, GeminiServiceError) else f"Unexpected error: {error}"
        messagebox.showerror("Vocabulary Quest", message)

    def generate_vocabulary(self) -> None:
        """Validate selections and request ten vocabulary words from Gemini."""
        language = self.language_variable.get().strip()
        topic = self.topic_variable.get().strip()
        api_key = self.api_key_entry.get().strip()
        if not language or not topic:
            messagebox.showwarning("Missing selection", "Enter both a language and a topic.")
            return

        def task() -> list[dict]:
            """Perform the vocabulary request outside Tkinter's main thread."""
            return GeminiService(api_key=api_key or None).generate_vocabulary(language, topic)

        self._run_background(
            task,
            lambda words: self._display_vocabulary(language, topic, words),
            "Gemini is generating 10 vocabulary words…",
        )

    def _display_vocabulary(
        self, language: str, topic: str, vocabulary: list[dict]
    ) -> None:
        """Display generated vocabulary and save its new SQLite session."""
        self.vocabulary = vocabulary
        self.quiz_questions = []
        self.current_language = language
        self.current_topic = topic
        self.quiz_score_variable.set("")
        self._clear_quiz_widgets()
        self.session_id = self.database.create_session(language, topic, vocabulary)

        self.vocabulary_tree.delete(*self.vocabulary_tree.get_children())
        for item in vocabulary:
            self.vocabulary_tree.insert(
                "",
                "end",
                values=(
                    item["word"],
                    item["translation"],
                    item["example_sentence"],
                    item["sentence_translation"],
                ),
            )
        self.quiz_button.configure(state="normal")
        self.status_variable.set("10 words generated and saved. Review them, then create a quiz.")
        self.refresh_saved_sessions()

    def generate_quiz(self) -> None:
        """Request a five-question Gemini quiz for the current vocabulary."""
        if not self.vocabulary:
            messagebox.showinfo("No vocabulary", "Generate vocabulary before creating a quiz.")
            return
        language = self.current_language
        topic = self.current_topic
        api_key = self.api_key_entry.get().strip()
        vocabulary = [dict(item) for item in self.vocabulary]

        def task() -> list[dict]:
            """Perform the quiz request outside Tkinter's main thread."""
            return GeminiService(api_key=api_key or None).generate_quiz(
                language, topic, vocabulary
            )

        self._run_background(
            task,
            self._display_quiz,
            "Gemini is creating your quiz…",
        )

    def _clear_quiz_widgets(self) -> None:
        """Remove old questions and reset answer variables."""
        for widget in self.quiz_content.winfo_children():
            widget.destroy()
        self.answer_variables = []
        self.submit_quiz_button.configure(state="disabled")

    def _display_quiz(self, questions: list[dict]) -> None:
        """Render Gemini quiz dictionaries as labeled radio-button groups."""
        self.quiz_questions = questions
        self._clear_quiz_widgets()
        for number, question in enumerate(questions, start=1):
            frame = ttk.LabelFrame(self.quiz_content, text=f"Question {number}", padding=10)
            frame.pack(fill="x", pady=(0, 10))
            ttk.Label(
                frame,
                text=question["question"],
                style="Question.TLabel",
                wraplength=900,
            ).pack(anchor="w", pady=(0, 5))
            answer_variable = tk.StringVar(value="")
            self.answer_variables.append(answer_variable)
            for choice in question["choices"]:
                ttk.Radiobutton(
                    frame, text=choice, variable=answer_variable, value=choice
                ).pack(anchor="w", pady=2)
        self.submit_quiz_button.configure(state="normal")
        self.quiz_score_variable.set("")
        self.notebook.select(self.quiz_tab)
        self.quiz_canvas.yview_moveto(0)
        self.status_variable.set("Quiz ready. Choose one answer for each question.")

    def submit_quiz(self) -> None:
        """Score answers in Python, show corrections, and save results to SQLite."""
        answers = [variable.get() for variable in self.answer_variables]
        if not answers or any(not answer for answer in answers):
            messagebox.showwarning("Incomplete quiz", "Answer every question before submitting.")
            return
        if self.session_id is None:
            messagebox.showerror("Missing session", "Generate vocabulary again before taking a quiz.")
            return

        score_data = calculate_score(self.quiz_questions, answers)
        self.database.save_quiz_result(self.session_id, score_data)
        self.quiz_score_variable.set(
            f"Final score: {score_data['score']}/{score_data['total']} "
            f"({score_data['percentage']}%)"
        )

        for frame, result in zip(self.quiz_content.winfo_children(), score_data["results"]):
            feedback = "Correct!" if result["is_correct"] else (
                f"Incorrect. Correct answer: {result['correct_answer']}"
            )
            ttk.Label(
                frame,
                text=f"{feedback}\n{result['explanation']}",
                foreground="#176b2c" if result["is_correct"] else "#a12622",
                wraplength=900,
            ).pack(anchor="w", pady=(6, 0))

        self.submit_quiz_button.configure(state="disabled")
        self.status_variable.set("Quiz scored and saved to SQLite.")
        self.refresh_saved_sessions()

    def refresh_saved_sessions(self) -> None:
        """Reload the saved-session table from SQLite."""
        self.sessions_tree.delete(*self.sessions_tree.get_children())
        for session in self.database.list_sessions():
            score = "Not taken"
            if session["score"] is not None:
                score = f"{session['score']}/{session['total_questions']}"
            self.sessions_tree.insert(
                "",
                "end",
                iid=str(session["id"]),
                values=(
                    session["language"],
                    session["topic"],
                    score,
                    session["created_at"],
                ),
            )

    def show_saved_session(self, _event: tk.Event | None = None) -> None:
        """Display vocabulary and answer details for the selected saved session."""
        selection = self.sessions_tree.selection()
        if not selection:
            return
        details = self.database.get_session(int(selection[0]))
        if details is None:
            return

        session = details["session"]
        lines = [
            f"{session['language']} — {session['topic']}",
            f"Created: {session['created_at']}",
        ]
        if session["score"] is None:
            lines.append("Quiz: Not taken")
        else:
            lines.append(f"Final score: {session['score']}/{session['total_questions']}")
        lines.append("\nVOCABULARY")
        for number, item in enumerate(details["vocabulary"], start=1):
            lines.extend(
                [
                    f"\n{number}. {item['word']} — {item['translation']}",
                    f"   {item['example_sentence']}",
                    f"   {item['sentence_translation']}",
                ]
            )

        if details["answers"]:
            lines.append("\nQUIZ RESULTS")
            for number, answer in enumerate(details["answers"], start=1):
                mark = "✓" if answer["is_correct"] else "✗"
                lines.extend(
                    [
                        f"\n{mark} {number}. {answer['question']}",
                        f"   Your answer: {answer['user_answer']}",
                        f"   Correct answer: {answer['correct_answer']}",
                        f"   {answer['explanation']}",
                    ]
                )

        self.saved_details.configure(state="normal")
        self.saved_details.delete("1.0", "end")
        self.saved_details.insert("1.0", "\n".join(lines))
        self.saved_details.configure(state="disabled")

    def close(self) -> None:
        """Close the database cleanly and destroy the Tkinter window."""
        self.database.close()
        self.root.destroy()


def main() -> None:
    """Start the Vocabulary Quest desktop application."""
    root = tk.Tk()
    VocabularyQuestApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

