import json
import csv
import io
import os
from datetime import datetime

# CONSTANTS & REQUIRED VARIABLE TYPES
VERSION: float = 1.2                                        
QUESTIONS_FILE: str = "questions.json"                       
MAX_SCORE: int = 60                                          
VALID_FORMATS: set = {"txt", "csv", "json"}                  
ALLOWED_NAME_CHARS: frozenset = frozenset(                   
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ -'"
)
STUDENT_ID_LENGTH_RANGE: tuple = (4, 12)                     
ANSWER_SCORES: tuple = (0, 1, 2, 3, 4)                      


# PSYCHOLOGICAL STATES (list of dicts)

STATES: list = [
    {
        "name": "Critical Learning Inefficiency",
        "range": (0, 9),
        "emoji": "🔴",
        "colour": "#ef4444",
        "description": (
            "Your study habits show very limited use of spaced repetition and memory "
            "consolidation strategies. Information retention is likely poor, and forgetting "
            "occurs rapidly after initial learning. This pattern significantly limits "
            "long-term academic performance."
        ),
        "advice": (
            "Start by introducing a simple daily review routine. Use free tools such as "
            "Anki or Quizlet to create flashcard decks. Review material 24 hours, 3 days, "
            "and 1 week after first exposure. Even 10 minutes of daily spaced review can "
            "dramatically improve retention."
        ),
    },
    {
        "name": "Basic Learning Strategy",
        "range": (10, 19),
        "emoji": "🟠",
        "colour": "#f97316",
        "description": (
            "You apply some memory-enhancing techniques occasionally, but your practice "
            "is inconsistent. You may rely on passive re-reading more than active recall. "
            "Memory gains are present but are not yet sustainable over longer periods."
        ),
        "advice": (
            "Build a consistent weekly study schedule. Replace re-reading sessions with "
            "self-testing such as flashcards or practice questions. Try setting phone "
            "reminders for scheduled reviews. Aim to review each topic at least three "
            "times with increasing intervals."
        ),
    },
    {
        "name": "Developing Learner",
        "range": (20, 29),
        "emoji": "🟡",
        "colour": "#eab308",
        "description": (
            "You are beginning to apply spaced repetition principles with some regularity. "
            "Memory retention is improving, though your approach is not yet fully systematic. "
            "You are on the right track and small adjustments can yield notable gains."
        ),
        "advice": (
            "Introduce a structured review calendar. After each study session, plan your "
            "next review date. Try the Leitner box system with physical or digital flashcards "
            "to add structure to what you are already doing."
        ),
    },
    {
        "name": "Consistent Practitioner",
        "range": (30, 39),
        "emoji": "🟢",
        "colour": "#84cc16",
        "description": (
            "You have a solid grasp of spaced repetition and apply it consistently. Your "
            "memory retention is noticeably better than average and your study sessions are "
            "purposeful. You can still refine your approach to reach the next level."
        ),
        "advice": (
            "Focus on identifying your personal forgetting curve for different subject areas. "
            "Prioritise difficult material with shorter review intervals. Explore "
            "algorithm-driven SRS apps such as Anki to automate optimal scheduling."
        ),
    },
    {
        "name": "Advanced Memory User",
        "range": (40, 49),
        "emoji": "🔵",
        "colour": "#3b82f6",
        "description": (
            "You consistently apply spaced repetition at an advanced level. Long-term "
            "retention is strong and you make deliberate, data-informed decisions about "
            "your study schedule. Your habits represent best practice in self-directed "
            "learning."
        ),
        "advice": (
            "Consider layering interleaved practice and elaborative interrogation on top "
            "of your existing SRS habits. Sharing your strategies with classmates or "
            "exploring the method of loci can add further depth to your already excellent "
            "approach."
        ),
    },
    {
        "name": "SRS Master",
        "range": (50, 60),
        "emoji": "🌟",
        "colour": "#22c55e",
        "description": (
            "Exceptional. You have mastered spaced repetition and memory optimisation "
            "techniques. Your recall is reliable, your review schedule is adaptive, and "
            "your long-term retention is outstanding. You exemplify peak self-directed "
            "learning performance."
        ),
        "advice": (
            "Keep up your exemplary habits. At this level, focus on meta-learning: teaching "
            "others, writing about your techniques, or exploring the cognitive science behind "
            "why SRS works. Staying curious and reflective will sustain your high performance."
        ),
    },
]


# HARDCODED QUESTIONS (fallback if questions.json is absent)

# Standard and reversed option sets (scores pre-applied)
_OPT_NORMAL: list = [
    {"label": "Never",     "score": 0},
    {"label": "Rarely",    "score": 1},
    {"label": "Sometimes", "score": 2},
    {"label": "Often",     "score": 3},
    {"label": "Always",    "score": 4},
]
_OPT_REVERSE: list = [
    {"label": "Never",     "score": 4},
    {"label": "Rarely",    "score": 3},
    {"label": "Sometimes", "score": 2},
    {"label": "Often",     "score": 1},
    {"label": "Always",    "score": 0},
]

# Helper: build question dict with pre-scored options
def _q(qid: int, text: str, reverse: bool = False) -> dict:
    return {
        "id":       qid,
        "question": text,
        "reverse":  reverse,
        "options":  _OPT_REVERSE if reverse else _OPT_NORMAL,
    }


HARDCODED_QUESTIONS: list = [
    _q(1,  "How often do you review study material after your first learning session?"),
    _q(2,  "How often do you revisit the same material after increasing time intervals "
           "(e.g., 1 day, 3 days, 1 week)?"),
    _q(3,  "How often do you use spaced repetition techniques (planned review schedule)?"),
    _q(4,  "How often do you forget information shortly after studying it?",         reverse=True),
    _q(5,  "How often do you use flashcards for reviewing information?"),
    _q(6,  "How often do you test yourself instead of just rereading notes?"),
    _q(7,  "How often do you schedule your study sessions in advance?"),
    _q(8,  "How often do you feel that repeated reviews improve your memory?"),
    _q(9,  "How often do you rely on cramming instead of spaced learning?",          reverse=True),
    _q(10, "How often do you remember information weeks after learning it?"),
    _q(11, "How often do you use apps for spaced repetition?"),
    _q(12, "How often do you review difficult topics more frequently than easy ones?"),
    _q(13, "How often do you track your learning progress over time?"),
    _q(14, "How often do you feel confident recalling information without notes?"),
    _q(15, "How often do you adjust your review schedule based on your memory performance?"),
]


# CORE FUNCTIONS

def load_questions() -> list:
    """
    Load questions from QUESTIONS_FILE if it exists and is valid.
    Falls back to HARDCODED_QUESTIONS otherwise.
    Returns a list of question dicts.
    """
    if os.path.exists(QUESTIONS_FILE):
        try:
            with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
                data: list = json.load(f)
            if isinstance(data, list) and len(data) >= 15:
                return data
        except (json.JSONDecodeError, IOError):
            pass  # fall through to hardcoded
    return HARDCODED_QUESTIONS


def get_state(score: int) -> dict:
    """
    Return the psychological state dict corresponding to the given score.
    Uses a for loop over the STATES list and range-based comparison.
    """
    for state in STATES:                          # for loop
        low: int
        high: int
        low, high = state["range"]
        if low <= score <= high:                  # conditional
            return state
    return STATES[-1]                             # default to last state


def calculate_score(questions: list, answers: list) -> tuple:
    """
    Given a list of question dicts and a list of selected option indices,
    return (total_score: int, percentage: float).
    Demonstrates for loop, range, int and float types.
    """
    total: int = 0
    for i in range(len(questions)):              # for loop + range
        q: dict = questions[i]
        option_index: int = answers[i]
        option_score: int = q["options"][option_index]["score"]
        total += option_score

    percentage: float = round((total / MAX_SCORE) * 100, 1)
    return total, percentage


def validate_name(name: str) -> tuple:
    """
    Validate a name field (surname or given name).
    Allowed: letters a-z A-Z, hyphens, apostrophes, spaces.
    Returns (is_valid: bool, error_message: str).
    Demonstrates frozenset membership check.
    """
    name = name.strip()
    is_valid: bool = True
    error_msg: str = ""

    if not name:
        return False, "Name cannot be empty."
    if len(name) < 2:
        return False, "Name must be at least 2 characters long."

    # Check every character against the frozenset of allowed characters
    invalid_chars: set = {c for c in name if c not in ALLOWED_NAME_CHARS}
    if invalid_chars:
        is_valid = False
        error_msg = f"Invalid characters found: {invalid_chars}. Only letters, hyphens, apostrophes, and spaces are allowed."

    return is_valid, error_msg


def validate_dob(dob: str) -> tuple:
    """
    Validate a date of birth string in DD/MM/YYYY format.
    Returns (is_valid: bool, error_message: str).
    """
    dob = dob.strip()
    is_valid: bool = True
    error_msg: str = ""

    try:
        d = datetime.strptime(dob, "%d/%m/%Y")
        if d > datetime.today():
            is_valid = False
            error_msg = "Date of birth cannot be in the future."
        elif d.year < 1900:
            is_valid = False
            error_msg = "Date of birth cannot be before 1900."
    except ValueError:
        is_valid = False
        error_msg = "Invalid date. Please use DD/MM/YYYY (e.g. 15/03/2001)."

    return is_valid, error_msg


def validate_student_id(sid: str) -> tuple:
    """
    Validate a student ID: digits only, 4-12 characters.
    Returns (is_valid: bool, error_message: str).
    """
    sid = sid.strip()
    min_len: int
    max_len: int
    min_len, max_len = STUDENT_ID_LENGTH_RANGE     # unpack tuple

    if not sid:
        return False, "Student ID cannot be empty."
    if not sid.isdigit():
        return False, "Student ID must contain digits only - no letters or symbols."
    if not (min_len <= len(sid) <= max_len):
        return False, f"Student ID must be between {min_len} and {max_len} digits."
    return True, ""


def build_result(user: dict, questions: list,
                 answers: list, total: int, percentage: float) -> dict:
    """
    Assemble and return a complete result dict.
    Demonstrates dict, list, str, int, float, bool usage.
    """
    state: dict = get_state(total)
    answers_detail: list = []

    for i, q in enumerate(questions):
        opt_index: int = answers[i]
        opt: dict = q["options"][opt_index]
        answers_detail.append({
            "question_id":    q["id"],
            "question_text":  q["question"],
            "selected_label": opt["label"],
            "score":          opt["score"],
        })

    result: dict = {
        "surname":        user["surname"],
        "given_name":     user["given_name"],
        "dob":            user["dob"],
        "student_id":     user["student_id"],
        "timestamp":      datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "total_score":    total,
        "max_score":      MAX_SCORE,
        "percentage":     percentage,
        "state":          state["name"],
        "description":    state["description"],
        "advice":         state["advice"],
        "answers":        answers_detail,
        "version":        VERSION,
    }
    return result


# SAVE / LOAD HELPERS

def save_as_json(result: dict, filepath: str) -> bool:
    """Save result dict as a formatted JSON file. Returns True on success."""
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=4)
        return True
    except IOError:
        return False


def save_as_csv(result: dict, filepath: str) -> bool:
    """Save result as a CSV file. Returns True on success."""
    try:
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            # Header block
            writer.writerow(["Spaced Repetition System Adoption and Long-Term Memory Retention Survey - Results"])
            writer.writerow(["Field", "Value"])
            for key in ("surname", "given_name", "dob", "student_id", "timestamp"):
                writer.writerow([key.replace("_", " ").title(), result[key]])
            writer.writerow(["Total Score", f"{result['total_score']}/{result['max_score']}"])
            writer.writerow(["Percentage", f"{result['percentage']}%"])
            writer.writerow(["Psychological State", result["state"]])
            writer.writerow(["Description", result["description"]])
            writer.writerow(["Advice", result["advice"]])
            writer.writerow([])
            # Answer detail
            writer.writerow(["Q#", "Question", "Selected Option", "Score"])
            for a in result["answers"]:
                writer.writerow([
                    a["question_id"], a["question_text"],
                    a["selected_label"], a["score"],
                ])
        return True
    except IOError:
        return False


def save_as_txt(result: dict, filepath: str) -> bool:
    """Save result as a plain text file. Returns True on success."""
    try:
        sep: str = "=" * 60
        thin: str = "-" * 60
        lines: list = [
            "Spaced Repetition System Adoption and Long-Term Memory Retention Survey",
            "RESULTS REPORT",
            sep,
            f"Surname        : {result['surname']}",
            f"Given Name     : {result['given_name']}",
            f"Date of Birth  : {result['dob']}",
            f"Student ID     : {result['student_id']}",
            f"Completed      : {result['timestamp']}",
            thin,
            f"Total Score    : {result['total_score']} / {result['max_score']}",
            f"Percentage     : {result['percentage']}%",
            f"State          : {result['state']}",
            thin,
            "Description:",
            result["description"],
            "",
            "Advice:",
            result["advice"],
            thin,
            "ANSWER BREAKDOWN:",
        ]
        for a in result["answers"]:
            lines.append(
                f"  Q{a['question_id']:2d}  [{a['score']}/4]  {a['selected_label']}"
            )
        lines.append(sep)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        return True
    except IOError:
        return False


def load_result_file(filepath: str) -> tuple:
    """
    Load a saved result from a .json, .csv, or .txt file.
    Returns (result_dict or None, error_message_str).
    Demonstrates if/elif/else branching.
    """
    if not os.path.exists(filepath):
        return None, f"File not found: {filepath}"

    ext: str = os.path.splitext(filepath)[1].lower()

    try:
        if ext == ".json":                                    # if branch
            with open(filepath, "r", encoding="utf-8") as f:
                data: dict = json.load(f)
            # Validate minimum required fields
            required_fields: set = {
                "surname", "given_name", "dob", "student_id",
                "total_score", "state"
            }
            if not required_fields.issubset(set(data.keys())):
                return None, "JSON file is missing required fields."
            return data, ""

        elif ext == ".csv":                                   # elif branch
            parsed: dict = {}
            answers_list: list = []
            in_answers: bool = False
            with open(filepath, "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                for row in reader:
                    if not row:
                        continue
                    if row[0] == "Q#":
                        in_answers = True
                        continue
                    if in_answers and len(row) >= 4:
                        answers_list.append({
                            "question_id": row[0],
                            "question_text": row[1],
                            "selected_label": row[2],
                            "score": row[3],
                        })
                    elif len(row) == 2:
                        parsed[row[0].strip().lower().replace(" ", "_")] = row[1].strip()

            score_raw: str = parsed.get("total_score", "0/80").split("/")[0]
            result: dict = {
                "surname":       parsed.get("surname", "N/A"),
                "given_name":    parsed.get("given_name", "N/A"),
                "dob":           parsed.get("dob", "N/A"),
                "student_id":    parsed.get("student_id", "N/A"),
                "timestamp":     parsed.get("timestamp", "N/A"),
                "total_score":   int(score_raw),
                "max_score":     MAX_SCORE,
                "percentage":    float(parsed.get("percentage", "0").replace("%", "")),
                "state":         parsed.get("psychological_state", "N/A"),
                "description":   parsed.get("description", ""),
                "advice":        parsed.get("advice", ""),
                "answers":       answers_list,
                "version":       VERSION,
            }
            return result, ""

        elif ext == ".txt":                                   # elif branch
            result = {"answers": [], "max_score": MAX_SCORE}
            field_map: dict = {
                "Surname        :": "surname",
                "Given Name     :": "given_name",
                "Date of Birth  :": "dob",
                "Student ID     :": "student_id",
                "Completed      :": "timestamp",
                "State          :": "state",
            }
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.rstrip("\n")
                    for prefix, field in field_map.items():
                        if line.startswith(prefix):
                            result[field] = line[len(prefix):].strip()
                    if line.startswith("Total Score    :"):
                        parts: list = line.split(":")[1].strip().split("/")
                        result["total_score"] = int(parts[0].strip())
                    if line.startswith("Percentage     :"):
                        pct_str: str = line.split(":")[1].strip().replace("%", "")
                        result["percentage"] = float(pct_str)

            result.setdefault("total_score", 0)
            result.setdefault("percentage", 0.0)
            state_dict: dict = get_state(result["total_score"])
            result.setdefault("description", state_dict["description"])
            result.setdefault("advice", state_dict["advice"])
            return result, ""

        else:                                                 # else branch
            return None, f"Unsupported file format: '{ext}'. Use .json, .csv, or .txt."

    except Exception as exc:
        return None, f"Error reading file: {exc}"
