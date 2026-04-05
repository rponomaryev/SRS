import json
import os
import tkinter as tk
from tkinter import messagebox, filedialog, ttk

from survey_core import (
    load_questions,
    calculate_score,
    get_state,
    build_result,
    save_as_json,
    save_as_csv,
    save_as_txt,
    load_result_file,
    validate_name,
    validate_dob,
    validate_student_id,
    VALID_FORMATS,
    VERSION,
    MAX_SCORE,
    STATES,
    HARDCODED_QUESTIONS,
)

# PALETTE & FONTS

BG        = "#f8fafc"
CARD      = "#ffffff"
PRIMARY   = "#6366f1"
PRIMARY_D = "#4f46e5"
SUCCESS   = "#22c55e"
DANGER    = "#ef4444"
WARNING   = "#f97316"
YELLOW    = "#eab308"
TEXT      = "#1e293b"
SUBTEXT   = "#64748b"
BORDER    = "#e2e8f0"
RADIO_SEL = "#ede9fe"

FONT_TITLE = ("Segoe UI", 18, "bold")
FONT_HEAD  = ("Segoe UI", 13, "bold")
FONT_BODY  = ("Segoe UI", 11)
FONT_SMALL = ("Segoe UI", 9)
FONT_BTN   = ("Segoe UI", 11, "bold")
FONT_LABEL = ("Segoe UI", 10)

# GUI UTILITIES


def make_scrollable_frame(parent) -> tuple:
    """Return (outer_frame, scrollable_inner_frame)."""
    outer = tk.Frame(parent, bg=BG)
    outer.pack(fill="both", expand=True)

    canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
    scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
    inner = tk.Frame(canvas, bg=BG)

    inner.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )
    canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def _on_wheel(event):
        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    canvas.bind_all("<MouseWheel>", _on_wheel)
    return outer, inner


def styled_button(parent, text: str, command,
                  color: str = PRIMARY, fg: str = "white",
                  width: int = 26) -> tk.Button:
    """Create and return a styled flat button."""
    btn = tk.Button(
        parent, text=text, command=command,
        bg=color, fg=fg, font=FONT_BTN,
        relief="flat", bd=0, cursor="hand2",
        activebackground=PRIMARY_D, activeforeground="white",
        padx=14, pady=8, width=width,
    )
    btn.bind("<Enter>", lambda e: btn.config(bg=PRIMARY_D if color == PRIMARY else color))
    btn.bind("<Leave>", lambda e: btn.config(bg=color))
    return btn


def labeled_entry(parent, label_text: str, var: tk.StringVar) -> tk.Entry:
    """Create a labelled entry widget."""
    tk.Label(parent, text=label_text, bg=BG, fg=SUBTEXT,
             font=FONT_LABEL, anchor="w").pack(fill="x", padx=40, pady=(8, 0))
    entry = tk.Entry(parent, textvariable=var, font=FONT_BODY,
                     relief="solid", bd=1, bg=CARD, fg=TEXT,
                     insertbackground=TEXT)
    entry.pack(fill="x", padx=40, ipady=6)
    return entry


# MAIN APPLICATION CLASS

class SurveyApp:
    """
    Main Tkinter application.  Each screen is built by a dedicated method that
    first calls self.clear() to remove all existing widgets.
    """

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Spaced Repetition System Adoption and Long-Term Memory Retention Survey")
        self.root.geometry("720x600")
        self.root.minsize(640, 520)
        self.root.configure(bg=BG)
        self.root.resizable(True, True)

        # Application state
        self.questions:    list     = []
        self.answers:      list     = []
        self.q_index:      int      = 0
        self.user:         dict     = {}
        self.result:       dict     = {}
        self.option_var:   tk.IntVar = tk.IntVar(value=-1)
        self.radio_rows:   list     = []

        self.show_main_menu()

    # UTILITY

    def clear(self) -> None:
        """Destroy all widgets and start fresh."""
        for w in self.root.winfo_children():
            w.destroy()

    def _banner(self, text: str, colour: str = PRIMARY, height: int = 70) -> None:
        bar = tk.Frame(self.root, bg=colour, height=height)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text=text, bg=colour, fg="white", font=FONT_TITLE).pack(expand=True)

    # SCREEN 1 - MAIN MENU

    def show_main_menu(self) -> None:
        self.clear()
        self._banner("Spaced Repetition System Adoption and Long-Term Memory Retention Survey")

        tk.Label(self.root,
                 text="Student ID: 00021004  |  Psychological State Assessment",
                 bg=BG, fg=SUBTEXT, font=FONT_SMALL).pack(pady=(6, 2))

        frame = tk.Frame(self.root, bg=BG)
        frame.pack(expand=True)

        menu_items: list = [
            ("Load Existing Result File",          self.load_result_file_dialog),
            ("Start New Survey (Default Questions)", lambda: self.begin_survey(from_file=False)),
            ("Start New Survey (Load Questions JSON)", lambda: self.begin_survey(from_file=True)),
            ("Export Questions to JSON",           self.export_questions),
        ]
        for label, cmd in menu_items:
            styled_button(frame, label, cmd).pack(pady=5)

        tk.Label(self.root, text=f"v{VERSION}",
                 bg=BG, fg=BORDER, font=FONT_SMALL).pack(side="bottom", pady=4)

    # LOAD EXISTING RESULT

    def load_result_file_dialog(self) -> None:
        path: str = filedialog.askopenfilename(
            title="Open Result File",
            filetypes=[("All supported", "*.json *.csv *.txt"),
                       ("JSON", "*.json"), ("CSV", "*.csv"), ("Text", "*.txt")]
        )
        if not path:
            return

        result, err = load_result_file(path)
        if result is None:
            messagebox.showerror("Error", err)
            return
        self.result = result
        self.show_result(loaded=True)

    # BEGIN SURVEY

    def begin_survey(self, from_file: bool) -> None:
        if from_file:
            path: str = filedialog.askopenfilename(
                title="Load Questions JSON",
                filetypes=[("JSON files", "*.json")]
            )
            if not path:
                return
            try:
                with open(path, "r", encoding="utf-8") as f:
                    qs: list = json.load(f)
                if not isinstance(qs, list) or len(qs) < 15:
                    raise ValueError("File must contain at least 15 question objects.")
                self.questions = qs
            except Exception as e:
                messagebox.showerror("Error Loading Questions", str(e))
                return
        else:
            self.questions = load_questions()

        self.answers  = []
        self.q_index  = 0
        self.show_details_form()

    # SCREEN 2 — USER DETAILS FORM

    def show_details_form(self) -> None:
        self.clear()
        self._banner("Step 1 of 2 — Your Details", height=60)

        tk.Label(self.root,
                 text="All fields are required. Data is stored locally only.",
                 bg=BG, fg=SUBTEXT, font=FONT_SMALL).pack(pady=(6, 0))

        self.surname_var    = tk.StringVar()
        self.given_name_var = tk.StringVar()
        self.dob_var        = tk.StringVar()
        self.sid_var        = tk.StringVar()

        labeled_entry(self.root, "Surname  (letters, hyphens, apostrophes, spaces only)",
                      self.surname_var)
        labeled_entry(self.root, "Given Name  (same rules as surname)",
                      self.given_name_var)
        labeled_entry(self.root, "Date of Birth  (DD/MM/YYYY  e.g. 15/03/2001)",
                      self.dob_var)
        labeled_entry(self.root, "Student ID  (digits only, 4–12 characters)",
                      self.sid_var)

        self.detail_err = tk.StringVar()
        tk.Label(self.root, textvariable=self.detail_err,
                 bg=BG, fg=DANGER, font=FONT_SMALL,
                 wraplength=580, justify="left").pack(padx=40, pady=(6, 0))

        row = tk.Frame(self.root, bg=BG)
        row.pack(pady=18)
        styled_button(row, "Back", self.show_main_menu,
                      color="#64748b", width=10).pack(side="left", padx=6)
        styled_button(row, "Continue to Survey →",
                      self._validate_details, width=24).pack(side="left", padx=6)

    def _validate_details(self) -> None:
        errors: list = []
        fields: list = [
            (self.surname_var.get(),    validate_name,       "Surname"),
            (self.given_name_var.get(), validate_name,       "Given Name"),
            (self.dob_var.get(),        validate_dob,        "Date of Birth"),
            (self.sid_var.get(),        validate_student_id, "Student ID"),
        ]
        # for loop over validation pairs
        for value, validator, label in fields:     # ← for loop
            ok: bool
            msg: str
            ok, msg = validator(value)
            if not ok:
                errors.append(f"{label}: {msg}")

        if errors:
            self.detail_err.set("  • " + "\n  • ".join(errors))
            return

        self.user = {
            "surname":    self.surname_var.get().strip(),
            "given_name": self.given_name_var.get().strip(),
            "dob":        self.dob_var.get().strip(),
            "student_id": self.sid_var.get().strip(),
        }
        self.show_question()

    # SCREEN 3 - QUESTION

    def show_question(self) -> None:
        self.clear()
        q: dict     = self.questions[self.q_index]
        total: int  = len(self.questions)
        idx: int    = self.q_index

        self._banner(f"Step 2 of 2 — Question {idx + 1} of {total}", height=55)

        # Progress bar
        pct: float = idx / total
        track = tk.Frame(self.root, bg=BORDER, height=5)
        track.pack(fill="x")
        tk.Frame(track, bg=SUCCESS, height=5).place(relx=0, rely=0,
                                                     relwidth=pct, relheight=1)

        tk.Label(self.root, text=q["question"],
                 bg=BG, fg=TEXT, font=FONT_HEAD,
                 wraplength=600, justify="left").pack(padx=30, pady=(16, 10))

        self.option_var.set(-1)
        self.radio_rows = []
        opts_frame = tk.Frame(self.root, bg=BG)
        opts_frame.pack(fill="x", padx=30)

        for opt_index, opt in enumerate(q["options"]):
            row = tk.Frame(opts_frame, bg=CARD, relief="solid", bd=1, cursor="hand2")
            row.pack(fill="x", pady=3, ipady=2)
            rb = tk.Radiobutton(
                row,
                text=f"  {opt['label']}  ({opt['score']} pts)",
                variable=self.option_var, value=opt_index,
                bg=CARD, fg=TEXT, selectcolor=RADIO_SEL,
                font=FONT_BODY, anchor="w", activebackground=RADIO_SEL,
                command=lambda r=row: self._highlight(r),
            )
            rb.pack(fill="x", padx=8)
            self.radio_rows.append((rb, row))

        # Pre-select if navigating back
        if idx < len(self.answers):
            prev: int = self.answers[idx]
            self.option_var.set(prev)
            _, r = self.radio_rows[prev]
            self._highlight(r)

        self.err_var = tk.StringVar()
        tk.Label(self.root, textvariable=self.err_var,
                 bg=BG, fg=DANGER, font=FONT_SMALL).pack(pady=(3, 0))

        nav_row = tk.Frame(self.root, bg=BG)
        nav_row.pack(pady=10)
        if idx > 0:
            styled_button(nav_row, "← Back", self._go_back,
                          color="#64748b", width=10).pack(side="left", padx=6)
        label: str = "Next →" if idx < total - 1 else "Finish ✓"
        styled_button(nav_row, label, self._submit_answer, width=14).pack(side="left", padx=6)

    def _highlight(self, selected_row: tk.Frame) -> None:
        for _, r in self.radio_rows:
            r.config(bg=CARD)
            for child in r.winfo_children():
                child.config(bg=CARD)
        selected_row.config(bg=RADIO_SEL)
        for child in selected_row.winfo_children():
            child.config(bg=RADIO_SEL)

    def _submit_answer(self) -> None:
        choice: int = self.option_var.get()
        if choice == -1:
            self.err_var.set("Please select an answer before continuing.")
            return
        if self.q_index < len(self.answers):
            self.answers[self.q_index] = choice
        else:
            self.answers.append(choice)
        self.q_index += 1
        if self.q_index >= len(self.questions):
            self._finish_survey()
        else:
            self.show_question()

    def _go_back(self) -> None:
        self.q_index -= 1
        self.show_question()

    def _finish_survey(self) -> None:
        total: int
        pct: float
        total, pct = calculate_score(self.questions, self.answers)
        self.result = build_result(self.user, self.questions, self.answers, total, pct)
        self.show_result(loaded=False)

    # SCREEN 4 - RESULTS

    def show_result(self, loaded: bool = False) -> None:
        self.clear()
        r: dict = self.result
        state: dict = get_state(r["total_score"])

        banner = tk.Frame(self.root, bg=state["colour"], height=85)
        banner.pack(fill="x")
        banner.pack_propagate(False)
        tk.Label(banner,
                 text=f"{state['emoji']}  {r['state']}",
                 bg=state["colour"], fg="white", font=FONT_TITLE).pack(pady=(10, 0))
        tk.Label(banner,
                 text=f"Score: {r['total_score']} / {MAX_SCORE}  ({r['percentage']}%)",
                 bg=state["colour"], fg="white", font=FONT_BODY).pack()

        _, inner = make_scrollable_frame(self.root)

        # Meta row
        meta = tk.Frame(inner, bg=BG)
        meta.pack(fill="x", padx=20, pady=8)
        for chip in [
            f"Name: {r['given_name']} {r['surname']}",
            f"DOB: {r['dob']}",
            f"ID: {r['student_id']}",
            f"Date: {r.get('timestamp', 'N/A')}",
        ]:
            tk.Label(meta, text=chip, bg=BORDER, fg=TEXT,
                     font=FONT_SMALL, padx=8, pady=4).pack(side="left", padx=3)

        # Description & Advice
        self._info_section(inner, "Description", r["description"])
        self._info_section(inner, "Personalised Advice", r["advice"], fg=PRIMARY)

        # All 6 states overview strip
        tk.Label(inner, text="All Psychological States", bg=BG,
                 fg=TEXT, font=FONT_HEAD).pack(padx=20, pady=(14, 4), anchor="w")
        for s in STATES:                           # ← for loop over states list
            lo, hi = s["range"]
            is_current: bool = (s["name"] == r["state"])
            bg_col: str = s["colour"] if is_current else BORDER
            fg_col: str = "white" if is_current else SUBTEXT
            row = tk.Frame(inner, bg=bg_col)
            row.pack(fill="x", padx=20, pady=1, ipadx=6, ipady=4)
            tk.Label(row,
                     text=f"{s['emoji']}  {s['name']}  (score {lo}–{hi})",
                     bg=bg_col, fg=fg_col,
                     font=("Segoe UI", 10, "bold") if is_current else FONT_SMALL
                     ).pack(anchor="w")

        # Save buttons
        tk.Label(inner, text="Save Your Results", bg=BG,
                 fg=TEXT, font=FONT_HEAD).pack(padx=20, pady=(14, 4), anchor="w")
        save_row = tk.Frame(inner, bg=BG)
        save_row.pack(pady=4)
        for fmt, colour in [("JSON", PRIMARY), ("CSV", SUCCESS), ("TXT", "#64748b")]:
            styled_button(save_row, f"Save as {fmt}",
                          lambda f=fmt.lower(): self._save_result(f),
                          color=colour, width=12).pack(side="left", padx=5)

        # Navigation
        nav = tk.Frame(inner, bg=BG)
        nav.pack(pady=16)
        if loaded:
            styled_button(nav, "Main Menu", self.show_main_menu, width=14).pack()
        else:
            styled_button(nav, "Retake Survey",
                          lambda: self.begin_survey(from_file=False),
                          color="#64748b", width=16).pack(side="left", padx=6)
            styled_button(nav, "Main Menu",
                          self.show_main_menu, width=14).pack(side="left", padx=6)

    def _info_section(self, parent: tk.Widget, title: str, body: str,
                      fg: str = TEXT) -> None:
        tk.Label(parent, text=title, bg=BG, fg=TEXT,
                 font=FONT_HEAD).pack(padx=20, pady=(12, 2), anchor="w")
        tk.Label(parent, text=body, bg=CARD, fg=fg, font=FONT_BODY,
                 wraplength=580, justify="left").pack(
                     fill="x", padx=20, pady=2, ipadx=10, ipady=8)

    # SAVE RESULT

    def _save_result(self, fmt: str) -> None:
        ext_map: dict = {"json": ".json", "csv": ".csv", "txt": ".txt"}
        path: str = filedialog.asksaveasfilename(
            defaultextension=ext_map.get(fmt, ".json"),
            filetypes=[(fmt.upper(), f"*{ext_map[fmt]}"), ("All files", "*.*")],
            initialfile=f"results_{self.result.get('student_id', '0000')}",
        )
        if not path:
            return

        # if / elif / else — 3 branches
        if fmt == "json":
            ok: bool = save_as_json(self.result, path)
        elif fmt == "csv":
            ok = save_as_csv(self.result, path)
        else:
            ok = save_as_txt(self.result, path)

        if ok:
            messagebox.showinfo("Saved", f"Results saved to:\n{path}")
        else:
            messagebox.showerror("Save Error", "Could not write the file.")

    # EXPORT QUESTIONS

    def export_questions(self) -> None:
        path: str = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
            initialfile="survey_questions",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(HARDCODED_QUESTIONS, f, ensure_ascii=False, indent=2)
            messagebox.showinfo("Exported", f"Questions exported to:\n{path}")
        except Exception as e:
            messagebox.showerror("Export Error", str(e))


# ENTRY POINT

if __name__ == "__main__":
    root = tk.Tk()
    app  = SurveyApp(root)
    root.mainloop()
