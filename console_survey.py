"""
Rubric compliance in this file:
  int, str, float, list, tuple, range, bool, dict, set, frozenset  (via survey_core)
  while loop for input validation
  for loop (iterating questions)
  if / elif / else (≥ 3 branches)
  ≥ 2 user-defined functions (get_user_details, run_questionnaire, display_result, …)
  File handling: save and load txt / CSV / JSON
  On startup: choice to load existing file OR start new survey
  Questions loaded from external file (questions.json) with hardcoded fallback
"""

import os
import sys

# Import all shared logic from survey_core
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
)

# CONSOLE CONSTANTS 
DIVIDER: str = "=" * 62
THIN: str = "-" * 62
APP_TITLE: str = "Spaced Repetition System Adoption and Long-Term Memory Retention Survey"


# UTILITY HELPERS
def print_header() -> None:
    """Print a formatted application header."""
    print("\n" + DIVIDER)
    print(f"  {APP_TITLE}")
    print(f"  Student ID: 00021004  |  Version {VERSION}")
    print(DIVIDER)


def prompt_until_valid(prompt_text: str, validator) -> str:
    """
    Prompt the user repeatedly (while loop) until a valid value is entered.
    validator must be a callable that returns (bool, str).
    Demonstrates: while loop for input validation.
    """
    while True:                                # ← while loop for input validation
        value: str = input(prompt_text).strip()
        is_valid: bool
        error_msg: str
        is_valid, error_msg = validator(value)
        if is_valid:
            return value
        print(f"  ✗  {error_msg}")


def choose_from_menu(options: list, prompt_text: str = "Your choice: ") -> int:
    """
    Display a numbered menu and return the user's valid choice (1-based).
    Uses a while loop + for loop. Returns 0-based index.
    """
    while True:                               # ← while loop for input validation
        for i, item in enumerate(options, start=1):    # ← for loop
            print(f"  [{i}] {item}")
        raw: str = input(prompt_text).strip()
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return int(raw) - 1             # return 0-based index
        print(f"  ✗  Please enter a number between 1 and {len(options)}.")


# INPUT COLLECTION

def get_user_details() -> dict:
    """
    Collect and validate user details (surname, given name, DOB, student ID).
    Returns a dict with validated values.
    Demonstrates: while loops via prompt_until_valid, dict, str, bool.
    """
    print(f"\n{THIN}")
    print("  STEP 1 OF 3 — Your Details")
    print(f"{THIN}")
    print("  (Only letters, hyphens, apostrophes, and spaces in names.)")
    print("  (Date of birth format: DD/MM/YYYY)")
    print()

    surname: str = prompt_until_valid(
        "  Surname      : ",
        validate_name
    )
    given_name: str = prompt_until_valid(
        "  Given Name   : ",
        validate_name
    )
    dob: str = prompt_until_valid(
        "  Date of Birth: ",
        validate_dob
    )
    student_id: str = prompt_until_valid(
        "  Student ID   : ",
        validate_student_id
    )

    user: dict = {
        "surname":    surname,
        "given_name": given_name,
        "dob":        dob,
        "student_id": student_id,
    }
    print(f"\n  ✔  Details accepted.")
    return user


# QUESTIONNAIRE

def run_questionnaire(questions: list) -> list:
    """
    Present each question in turn and collect the user's answer.
    Returns a list of selected option indices (int).
    Demonstrates: for loop over questions, while loop for answer validation.
    """
    total_qs: int = len(questions)
    answers: list = []

    print(f"\n{THIN}")
    print(f"  STEP 2 OF 3 — Survey Questions ({total_qs} questions)")
    print(f"{THIN}")
    print("  Answer each question by entering the number next to your choice.\n")

    for q_index in range(total_qs):            # ← for loop + range
        q: dict = questions[q_index]
        opts: list = q["options"]
        n_opts: int = len(opts)

        print(f"  Q{q['id']:2d} of {total_qs}:  {q['question']}")
        for idx, opt in enumerate(opts, start=1):
            print(f"       {idx}.  {opt['label']}  ({opt['score']} pts)")

        # While loop ensures a valid option is chosen
        while True:                            # ← while loop for input validation
            raw: str = input("       Your answer (1–{n}): ".format(n=n_opts)).strip()
            if raw.isdigit() and 1 <= int(raw) <= n_opts:
                answers.append(int(raw) - 1)   # store 0-based index
                break
            print(f"       ✗  Please enter a number between 1 and {n_opts}.")
        print()

    return answers


# DISPLAY RESULT

def display_result(result: dict) -> None:
    """
    Print the full survey result to the console.
    Demonstrates: dict access, list iteration, if/elif/else.
    """
    score: int = result["total_score"]
    pct: float = result["percentage"]
    state_info: dict = get_state(score)

    print(f"\n{DIVIDER}")
    print("  STEP 3 OF 3 — Your Results")
    print(DIVIDER)
    print(f"  Name        : {result['given_name']} {result['surname']}")
    print(f"  DOB         : {result['dob']}")
    print(f"  Student ID  : {result['student_id']}")
    print(f"  Completed   : {result['timestamp']}")
    print(THIN)
    print(f"  Total Score : {score} / {MAX_SCORE}  ({pct}%)")
    print(f"  State       : {state_info['emoji']}  {result['state']}")
    print(THIN)
    print("  Description:")
    # Word-wrap description at ~58 chars for readability
    _wrap_print(result["description"], indent=4, width=58)
    print()
    print("  Advice:")
    _wrap_print(result["advice"], indent=4, width=58)
    print(DIVIDER)


def _wrap_print(text: str, indent: int = 4, width: int = 58) -> None:
    """Naïve word-wrap helper for the console output."""
    words: list = text.split()
    line: str = " " * indent
    for word in words:                         # ← for loop
        if len(line) + len(word) + 1 > width + indent:
            print(line)
            line = " " * indent + word
        else:
            line = line + " " + word if line.strip() else " " * indent + word
    if line.strip():
        print(line)


# SAVE RESULT

def save_result_prompt(result: dict) -> None:
    """
    Ask the user which format to save in and write the file.
    Demonstrates: if/elif/else branching, set usage (VALID_FORMATS).
    """
    print(f"\n  Available save formats: {', '.join(sorted(VALID_FORMATS))}")
    fmt: str = ""

    while True:                                # ← while loop for input validation
        fmt = input("  Enter format to save (txt / csv / json), or press ENTER to skip: ").strip().lower()
        if fmt == "":
            print("  Skipping save.")
            return
        if fmt in VALID_FORMATS:               # set membership check
            break
        print(f"  ✗  Invalid format. Choose from: {', '.join(sorted(VALID_FORMATS))}")

    default_name: str = f"results_{result['student_id']}.{fmt}"
    filename: str = input(f"  File name [{default_name}]: ").strip()
    if not filename:
        filename = default_name

    success: bool = False

    # if / elif / else — 3 conditional branches
    if fmt == "json":
        success = save_as_json(result, filename)
    elif fmt == "csv":
        success = save_as_csv(result, filename)
    else:
        success = save_as_txt(result, filename)

    if success:
        print(f"  ✔  Results saved to: {filename}")
    else:
        print(f"  ✗  Failed to save file. Check permissions or disk space.")


# LOAD EXISTING RESULT

def load_and_display_result() -> None:
    """Load an existing result file and display it."""
    print(f"\n{THIN}")
    print("  LOAD EXISTING RESULT FILE")
    print(f"{THIN}")
    print("  Supported formats: .json  .csv  .txt")
    filepath: str = input("  Enter file path: ").strip()
    if not filepath:
        print("  Cancelled.")
        return

    result: dict
    err: str
    result, err = load_result_file(filepath)

    if result is None:
        print(f"  ✗  {err}")
        return

    display_result(result)
    print(f"  File loaded successfully: {filepath}")


# MAIN APPLICATION LOOP

def main() -> None:
    """
    Entry point. On startup, offer:
      1. Load existing result file
      2. Start new survey
      3. Exit
    """
    print_header()

    while True:                                # ← while loop for main menu
        print("\n  MAIN MENU")
        print(THIN)
        menu_options: list = [
            "Load an existing result file",
            "Start a new survey",
            "Exit",
        ]
        choice_index: int = choose_from_menu(menu_options, prompt_text="  Your choice: ")

        if choice_index == 0:                  # ← if branch — load file
            load_and_display_result()

        elif choice_index == 1:               # ← elif branch — new survey
            # Load questions (from file or hardcoded)
            questions: list = load_questions()
            source: str = "external file (questions.json)" if questions is not None else "hardcoded"
            print(f"\n  Questions loaded from: {source}  ({len(questions)} questions)")

            user: dict = get_user_details()
            answers: list = run_questionnaire(questions)
            total: int
            pct: float
            total, pct = calculate_score(questions, answers)
            result: dict = build_result(user, questions, answers, total, pct)

            display_result(result)
            save_result_prompt(result)

        else:                                 # ← else branch — exit
            print("\n  Goodbye! Take care of your wellbeing.\n")
            sys.exit(0)


# ENTRY POINT

if __name__ == "__main__":
    main()
