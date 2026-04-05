import json
import io
import streamlit as st

from survey_core import (
    load_questions,
    calculate_score,
    get_state,
    build_result,
    load_result_file,
    validate_name,
    validate_dob,
    validate_student_id,
    save_as_json,
    save_as_csv,
    save_as_txt,
    VERSION,
    MAX_SCORE,
    STATES,
)

# PAGE CONFIG

st.set_page_config(
    page_title="Spaced Repetition Survey",
    page_icon="🧠",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# HELPERS


def result_to_bytes(result: dict, fmt: str) -> bytes:
    """Serialise result dict to bytes in the chosen format (txt/csv/json)."""
    import tempfile, os
    with tempfile.NamedTemporaryFile(suffix=f".{fmt}", delete=False) as tmp:
        path: str = tmp.name

    # if / elif / else — 3 conditional branches
    if fmt == "json":
        save_as_json(result, path)
    elif fmt == "csv":
        save_as_csv(result, path)
    else:
        save_as_txt(result, path)

    with open(path, "rb") as f:
        data: bytes = f.read()
    os.unlink(path)
    return data


def colour_bar(state: dict) -> None:
    """Render a colour-coded state badge using st.markdown."""
    colour: str = state["colour"]
    name: str   = state["name"]
    emoji: str  = state["emoji"]
    st.markdown(
        f"""
        <div style="background:{colour};padding:16px 20px;border-radius:8px;
                    color:white;font-size:1.3em;font-weight:700;margin-bottom:12px;">
            {emoji} &nbsp; {name}
        </div>
        """,
        unsafe_allow_html=True,
    )


# SESSION STATE INITIALISATION

# Use Streamlit session_state to hold survey progress across reruns
if "screen" not in st.session_state:
    st.session_state.screen:   str  = "menu"   # menu | details | questions | result
    st.session_state.user:     dict = {}
    st.session_state.answers:  list = []
    st.session_state.q_index:  int  = 0
    st.session_state.result:   dict = {}
    st.session_state.questions: list = []


def goto(screen: str) -> None:
    st.session_state.screen = screen
    st.rerun()


# MAIN MENU

def screen_menu() -> None:
    st.title("🧠 Spaced Repetition Survey")
    st.caption(f"Student ID: 00021004  |  Version {VERSION}")
    st.divider()

    tab_new, tab_load = st.tabs(["▶  Start New Survey", "📂  Load Existing Result"])

    with tab_new:
        st.write(
            "This assessment helps you understand your current spaced repetition practices "
            "and learning strategies across 20 original questions."
        )
        if st.button("Start Survey", type="primary", use_container_width=True):
            st.session_state.questions = load_questions()
            st.session_state.answers   = []
            st.session_state.q_index   = 0
            goto("details")

    with tab_load:
        st.write("Upload a previously saved result file (.json, .csv, or .txt).")
        uploaded = st.file_uploader("Choose file", type=["json", "csv", "txt"])
        if uploaded is not None:
            # Write to temp file for load_result_file()
            import tempfile, os
            suffix: str = os.path.splitext(uploaded.name)[1]
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(uploaded.read())
                tmp_path: str = tmp.name
            result, err = load_result_file(tmp_path)
            os.unlink(tmp_path)
            if result is None:
                st.error(err)
            else:
                st.session_state.result = result
                goto("result")


# DETAILS FORM

def screen_details() -> None:
    st.title("Step 1 of 2 — Your Details")
    st.caption("All fields are required. Names: letters, hyphens, apostrophes, and spaces only.")
    st.divider()

    with st.form("details_form"):
        surname:    str = st.text_input("Surname")
        given_name: str = st.text_input("Given Name")
        dob:        str = st.text_input("Date of Birth (DD/MM/YYYY)", placeholder="e.g. 15/03/2001")
        student_id: str = st.text_input("Student ID (digits only)")

        col1, col2 = st.columns(2)
        back_btn   = col1.form_submit_button("← Back")
        next_btn   = col2.form_submit_button("Continue to Survey →", type="primary")

    if back_btn:
        goto("menu")

    if next_btn:
        errors: list = []
        validations: list = [
            (surname,    validate_name,       "Surname"),
            (given_name, validate_name,       "Given Name"),
            (dob,        validate_dob,        "Date of Birth"),
            (student_id, validate_student_id, "Student ID"),
        ]
        for value, validator, label in validations:    # ← for loop
            ok: bool
            msg: str
            ok, msg = validator(value)
            if not ok:
                errors.append(f"**{label}**: {msg}")

        if errors:
            for e in errors:
                st.error(e)
        else:
            st.session_state.user = {
                "surname":    surname.strip(),
                "given_name": given_name.strip(),
                "dob":        dob.strip(),
                "student_id": student_id.strip(),
            }
            goto("questions")


# QUESTIONS

def screen_questions() -> None:
    questions: list = st.session_state.questions
    idx: int        = st.session_state.q_index
    total: int      = len(questions)
    q: dict         = questions[idx]

    st.title(f"Step 2 of 2 — Question {idx + 1} of {total}")
    st.progress((idx) / total)
    st.divider()

    st.subheader(f"Q{q['id']}.  {q['question']}")
    options: list      = q["options"]
    option_labels: list = [f"{o['label']}  ({o['score']} pts)" for o in options]

    # Pre-select previous answer if navigating back
    default_idx: int = 0
    if idx < len(st.session_state.answers):
        default_idx = st.session_state.answers[idx]

    selected_label: str = st.radio(
        "Select your answer:",
        option_labels,
        index=default_idx,
        label_visibility="collapsed",
    )
    selected_index: int = option_labels.index(selected_label)

    col1, col2 = st.columns(2)
    with col1:
        if idx > 0 and st.button("← Back", use_container_width=True):
            st.session_state.q_index -= 1
            st.rerun()

    with col2:
        btn_label: str = "Finish →" if idx == total - 1 else "Next →"
        if st.button(btn_label, type="primary", use_container_width=True):
            # Save or update answer
            if idx < len(st.session_state.answers):
                st.session_state.answers[idx] = selected_index
            else:
                st.session_state.answers.append(selected_index)

            if idx == total - 1:
                # All questions answered - compute result
                total_score: int
                pct: float
                total_score, pct = calculate_score(questions, st.session_state.answers)
                st.session_state.result = build_result(
                    st.session_state.user,
                    questions,
                    st.session_state.answers,
                    total_score,
                    pct,
                )
                goto("result")
            else:
                st.session_state.q_index += 1
                st.rerun()


# RESULT

def screen_result() -> None:
    r: dict     = st.session_state.result
    state: dict = get_state(r["total_score"])

    st.title("Your Results")
    colour_bar(state)

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Score", f"{r['total_score']} / {MAX_SCORE}")
    col2.metric("Percentage",  f"{r['percentage']}%")
    col3.metric("State",       state["emoji"] + " " + r["state"])

    st.divider()

    with st.expander("👤 Personal Details", expanded=True):
        st.write(f"**Name:** {r['given_name']} {r['surname']}")
        st.write(f"**Date of Birth:** {r['dob']}")
        st.write(f"**Student ID:** {r['student_id']}")
        st.write(f"**Completed:** {r.get('timestamp', 'N/A')}")

    with st.expander("📝 Description", expanded=True):
        st.write(r["description"])

    with st.expander("💡 Personalised Advice", expanded=True):
        st.write(r["advice"])

    with st.expander("📊 All Psychological States"):
        for s in STATES:                              # for loop over states
            lo, hi = s["range"]
            is_current: bool = (s["name"] == r["state"])
            marker: str = "  ◀ YOUR RESULT" if is_current else ""
            st.markdown(
                f"<span style='color:{s['colour']};font-weight:{'700' if is_current else '400'};'>"
                f"{s['emoji']} **{s['name']}** (score {lo}–{hi}){marker}</span>",
                unsafe_allow_html=True,
            )

    with st.expander("📋 Answer Breakdown"):
        if r.get("answers"):
            for a in r["answers"]:                    # for loop
                st.write(f"**Q{a['question_id']}**  {a['question_text']}")
                st.caption(f"→ {a['selected_label']}  ({a['score']} pts)")
                st.divider()

    st.divider()
    st.subheader("💾 Save Your Results")
    dl_col1, dl_col2, dl_col3 = st.columns(3)

    for col, fmt in [(dl_col1, "json"), (dl_col2, "csv"), (dl_col3, "txt")]:
        mime_map: dict = {
            "json": "application/json",
            "csv":  "text/csv",
            "txt":  "text/plain",
        }
        data: bytes = result_to_bytes(r, fmt)
        col.download_button(
            label=f"Download .{fmt.upper()}",
            data=data,
            file_name=f"results_{r['student_id']}.{fmt}",
            mime=mime_map[fmt],
            use_container_width=True,
        )

    st.divider()
    if st.button("← Back to Main Menu", use_container_width=True):
        st.session_state.screen = "menu"
        goto("menu")


# ROUTER

screen: str = st.session_state.screen

if screen == "menu":
    screen_menu()
elif screen == "details":
    screen_details()
elif screen == "questions":
    screen_questions()
elif screen == "result":
    screen_result()
else:
    st.session_state.screen = "menu"
    st.rerun()
