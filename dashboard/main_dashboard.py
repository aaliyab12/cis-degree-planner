import sys
import json
import subprocess
import os
import threading
from pathlib import Path
from collections import defaultdict
from copy import deepcopy
import re
import tkinter as tk
import customtkinter as ctk
from tkinter import filedialog
from PIL import Image
from profile_page import ProfilePage
from dashboard.progress_page import create_progress_section
from transcript.manual_entry_page import create_manual_entry_section

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ---------------------------
# Paths + current user (argv)
# ---------------------------
BASE_DIR = Path(__file__).resolve().parents[1]
USERS_JSON_PATH = BASE_DIR / "data" / "users.json"
USERS_CR_JSON_PATH = BASE_DIR / "data" / "users_CR.json"
CURRENT_USERNAME = sys.argv[1] if len(sys.argv) > 1 else None
PROFILE_DIR = BASE_DIR / "dashboard" / "profile_pics"

# ---------------------------
# Profile Page Functions
# ---------------------------

def show_profile_page(current_root, username):
    """Switch to profile page."""
    # Clear the content area instead of destroying all widgets
    for widget in content.winfo_children():
        widget.destroy()
    
    # Also clear the top section if it exists
    if hasattr(show_profile_page, 'top_section'):
        pass
    
    try:
        profile_frame = ProfilePage(
            content,  # Use the content frame as parent, not current_root
            username,
            go_back_callback=lambda: show_dashboard_page(),  # Directly call show_dashboard_page
        )
        profile_frame.pack(fill="both", expand=True)
    except Exception as e:
        print(f"Error creating profile page: {e}")
        error_label = ctk.CTkLabel(
            content,
            text=f"Error loading profile page: {str(e)}",
            font=ctk.CTkFont(size=14),
            text_color="red",
        )
        error_label.pack(expand=True)

# ---------------------------
# Data helpers
# ---------------------------
TERM_ORDER = {"Winter": 0, "Spring": 1, "Summer": 2, "Fall": 3}


def term_sort_key(term_str: str):
    try:
        season, year = term_str.split()
        return (int(year), TERM_ORDER.get(season, 99))
    except Exception:
        return (9999, 99)


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_users(path=USERS_JSON_PATH):
    return load_json(path)


def load_course_requirements(path=USERS_CR_JSON_PATH):
    return load_json(path)


def load_user_theme_preference(username: str, users_data: dict):
    """Load and apply user's saved theme preference"""
    user = users_data.get(username, {})
    profile = user.get("profile", {})
    theme_preference = profile.get("theme_preference", "dark")
    ctk.set_appearance_mode(theme_preference)
    return theme_preference


def get_completed_courses_grouped(username: str, users_data: dict):
    user = users_data.get(username, {})
    transcript = user.get("transcript", {})
    courses = transcript.get("courses", []) or []

    grouped = defaultdict(list)
    for course in courses:
        term = course.get("term", "Unknown Term")
        grouped[term].append(course)

    terms_sorted = sorted(grouped.keys(), key=term_sort_key)

    for term in grouped:
        grouped[term].sort(key=lambda x: (x.get("course", ""), x.get("grade", "")))

    return terms_sorted, grouped


def get_current_courses_grouped(username: str, users_data: dict):
    user = users_data.get(username, {})
    transcript = user.get("transcript", {})
    current_courses = transcript.get("current", []) or []

    grouped = defaultdict(list)
    for course in current_courses:
        term = course.get("term", "Unknown Term")
        grouped[term].append(course)

    terms_sorted = sorted(grouped.keys(), key=term_sort_key)

    for term in grouped:
        grouped[term].sort(key=lambda x: x.get("course", ""))

    return terms_sorted, grouped


def get_remaining_courses(username: str, course_requirements_data: dict):
    user = course_requirements_data.get(username, {})
    missing = user.get("missing", {})
    return missing.get("flat_courses", []) or []


def calculate_credit_breakdown(username, users_data):
    user = users_data.get(username, {})
    transcript = user.get("transcript", {})

    completed = transcript.get("courses", []) or []
    current = transcript.get("current", []) or []

    past_units = sum(course.get("attempted_units", 0) for course in completed)
    current_units = sum(course.get("attempted_units", 0) for course in current)

    total_required = 120
    remaining_units = max(0, total_required - (past_units + current_units))

    return past_units, current_units, remaining_units, total_required


def get_recommended_plan(username: str, course_requirements_data: dict):
    user = course_requirements_data.get(username, {})
    return user.get("recommended_plan", []) or []


def normalize_course_id_for_plan(course_id: str) -> str:
    if not course_id:
        return ""
    return str(course_id).strip().upper().replace(" ", "")


def format_course_id_for_plan(course_id: str) -> str:
    cid = normalize_course_id_for_plan(course_id)
    special = {
        "CSELECTIVE": "CS Elective",
        "GEREQUIREMENT": "GE Requirement",
    }
    if cid in special:
        return special[cid]

    match = re.match(r"^([A-Z]+)(\d+[A-Z]?)$", cid)
    if match:
        return f"{match.group(1)} {match.group(2)}"
    return str(course_id).strip()


AVAILABLE_CS_CIS_ELECTIVES = [
    "CS421",
    "CS435",
    "CS446",
    "CS471",
    "CS481",
    "CS485"
]


def split_planned_course(course_entry: str):
    raw = str(course_entry or "").strip()
    normalized = normalize_course_id_for_plan(raw)

    if "|" in normalized:
        base, selected = normalized.split("|", 1)
        return base, selected

    return normalized, None


def is_cs_elective_slot(course_entry: str) -> bool:
    base, _ = split_planned_course(course_entry)
    return base == "CSELECTIVE"


def get_selected_elective_course(course_entry: str):
    base, selected = split_planned_course(course_entry)
    if base == "CSELECTIVE" and selected:
        return selected
    return None


def make_cs_elective_entry(selected_course_id=None):
    if selected_course_id:
        return f"CSELECTIVE|{normalize_course_id_for_plan(selected_course_id)}"
    return "CSELECTIVE"


def get_effective_course_id_for_plan(course_entry: str) -> str:
    base, selected = split_planned_course(course_entry)
    if base == "CSELECTIVE" and selected:
        return selected
    return base


def get_display_course_text(course_entry: str) -> str:
    base, selected = split_planned_course(course_entry)

    if base == "CSELECTIVE":
        if selected:
            return f"CS Elective ({format_course_id_for_plan(selected)})"
        return "CS Elective"

    if base == "GEREQUIREMENT":
        return "GE Requirement"

    return format_course_id_for_plan(course_entry)


def load_requirements_catalog():
    req_path = BASE_DIR / "data" / "Course Requirement.json"
    if not req_path.exists():
        return {}

    data = load_json(req_path)
    catalog = {}

    def visit(node):
        if isinstance(node, dict):
            course_id = node.get("course_id")
            if course_id and course_id not in {"CS Elective", "GE Requirement"}:
                normalized = normalize_course_id_for_plan(course_id)
                entry = {
                    "display": format_course_id_for_plan(course_id),
                    "units": int(node.get("units", 3) or 3),
                    "prerequisites": node.get("prerequisites", {"type": "none"}),
                    "prerequisites_extra": node.get("prerequisites_extra"),
                }
                catalog[normalized] = entry
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    visit(data)
    return catalog


def get_course_units_for_plan(course_id: str) -> int:
    effective = get_effective_course_id_for_plan(course_id)

    if effective == "CSELECTIVE":
        return 3
    if effective == "GEREQUIREMENT":
        return 3

    catalog = load_requirements_catalog()
    return int(catalog.get(effective, {}).get("units", 3) or 3)


def get_completed_and_current_course_ids(username: str):
    try:
        users = load_users()
    except Exception:
        users = {}

    user = users.get(username, {})
    transcript = user.get("transcript", {}) or {}
    completed_rows = transcript.get("courses", []) or []
    current_rows = transcript.get("current", []) or []

    completed = {normalize_course_id_for_plan(row.get("course", "")) for row in completed_rows if row.get("course")}
    current = {normalize_course_id_for_plan(row.get("course", "")) for row in current_rows if row.get("course")}
    return completed, current


def prerequisite_requirement_met(requirement, completed_before_term):
    if not requirement:
        return True

    req_type = (requirement.get("type") or "none").lower()
    courses = [normalize_course_id_for_plan(course) for course in (requirement.get("courses") or [])]
    courses = [course for course in courses if course]

    if req_type == "none" or not courses:
        return True
    if req_type == "all":
        return all(course in completed_before_term for course in courses)
    if req_type == "any":
        return any(course in completed_before_term for course in courses)
    return True


def validate_recommended_plan(plan, username):
    catalog = load_requirements_catalog()
    completed, current = get_completed_and_current_course_ids(username)
    completed_before_term = set(completed) | set(current)

    for term_index, semester in enumerate(plan):
        courses = semester.get("courses", []) or []
        for course_index, course in enumerate(courses):
            base_course, selected_course = split_planned_course(course)
            normalized = selected_course if base_course == "CSELECTIVE" and selected_course else base_course

            if normalized in {"", "CSELECTIVE", "GEREQUIREMENT"}:
                continue

            entry = catalog.get(normalized)
            if not entry:
                completed_before_term.add(normalized)
                continue

            prereq = entry.get("prerequisites")
            prereq_extra = entry.get("prerequisites_extra")

            if not prerequisite_requirement_met(prereq, completed_before_term) or not prerequisite_requirement_met(prereq_extra, completed_before_term):
                return {
                    "valid": False,
                    "term_index": term_index,
                    "course_index": course_index,
                    "course": get_display_course_text(course),
                    "message": f"It could not be submitted because {get_display_course_text(course)} is scheduled before its prerequisites.",
                }

        for course in courses:
            normalized = get_effective_course_id_for_plan(course)
            if normalized and normalized not in {"CSELECTIVE", "GEREQUIREMENT"}:
                completed_before_term.add(normalized)

    return {"valid": True}


def save_recommended_plan(username, updated_plan):
    users_cr = load_course_requirements()
    user_record = users_cr.get(username, {"username": username, "missing": {"flat_courses": []}})
    user_record["username"] = username
    user_record["recommended_plan"] = updated_plan
    users_cr[username] = user_record

    with open(USERS_CR_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(users_cr, f, indent=4)

    return users_cr


def show_simple_popup(parent, title, message, button_text="OK", button_color=None):
    dialog = ctk.CTkToplevel(parent)
    dialog.title(title)
    dialog.geometry("430x190")
    dialog.resizable(False, False)
    dialog.grab_set()
    dialog.transient(parent)

    dialog.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() // 2) - 215
    y = parent.winfo_rooty() + (parent.winfo_height() // 2) - 95
    dialog.geometry(f"+{x}+{y}")

    ctk.CTkLabel(
        dialog,
        text=title,
        font=ctk.CTkFont(size=18, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", padx=20, pady=(20, 10))

    ctk.CTkLabel(
        dialog,
        text=message,
        font=ctk.CTkFont(size=14),
        wraplength=380,
        justify="left",
        text_color=("black", "white"),
    ).pack(anchor="w", padx=20, pady=(0, 18))

    ctk.CTkButton(
        dialog,
        text=button_text,
        width=110,
        fg_color=button_color or "#244d7c",
        hover_color="#1f3f66",
        command=dialog.destroy,
    ).pack(pady=(0, 18))

    dialog.wait_window()


def ask_discard_changes(parent):
    dialog = ctk.CTkToplevel(parent)
    dialog.title("Unsaved Changes")
    dialog.geometry("470x220")
    dialog.resizable(False, False)
    dialog.grab_set()
    dialog.transient(parent)

    dialog.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() // 2) - 235
    y = parent.winfo_rooty() + (parent.winfo_height() // 2) - 110
    dialog.geometry(f"+{x}+{y}")

    result = {"discard": False}

    ctk.CTkLabel(
        dialog,
        text="Changes were made",
        font=ctk.CTkFont(size=18, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", padx=20, pady=(20, 10))

    ctk.CTkLabel(
        dialog,
        text="Unsubmitted changes will be removed if you leave.",
        font=ctk.CTkFont(size=14),
        wraplength=400,
        justify="left",
        text_color=("black", "white"),
    ).pack(anchor="w", padx=20, pady=(0, 18))

    button_row = ctk.CTkFrame(dialog, fg_color="transparent")
    button_row.pack(pady=(0, 18))

    def stay():
        result["discard"] = False
        dialog.destroy()

    def discard():
        result["discard"] = True
        dialog.destroy()

    ctk.CTkButton(
        button_row,
        text="Stay",
        width=120,
        fg_color=("gray70", "gray30"),
        hover_color=("gray60", "gray40"),
        text_color=("black", "white"),
        command=stay,
    ).pack(side="left", padx=8)

    ctk.CTkButton(
        button_row,
        text="Leave",
        width=120,
        fg_color="#8B0000",
        hover_color="#5C0000",
        command=discard,
    ).pack(side="left", padx=8)

    dialog.wait_window()
    return result["discard"]


def get_display_name(username: str, users_data: dict):
    user = users_data.get(username, {})
    profile = user.get("profile", {})

    possible_names = [
        profile.get("name"),
        profile.get("full_name"),
        user.get("name"),
        user.get("full_name"),
        username,
    ]

    for name in possible_names:
        if name:
            return str(name)

    return "Student"


def open_manual_entry(username):
    if not username:
        return
    show_edit_courses_page()


# ---------------------------
# AI ADVISOR CHATBOT
# ---------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

COURSE_DESCRIPTIONS = {
    "CIS100": "CIS 100 - Intro to Computer Information Systems (no prereqs, great starting point)",
    "CS111": "CS 111 - Computer Science I (intro programming, no prereqs)",
    "CS211": "CS 211 - Computer Science II (requires CS 111, more advanced programming)",
    "CIS200": "CIS 200 - Foundations of Information Systems (requires CIS 100)",
    "MATH160": "MATH 160 - Calculus with Applications I",
    "MATH270": "MATH 270 - Basic Discrete Mathematics (prereq: MATH 160)",
    "ACCT203": "ACCT 203 - Intro to Accounting for Managers (no prereqs, business-focused)",
    "ECON201": "ECON 201 - Principles of Microeconomics (no prereqs)",
    "ECON202": "ECON 202 - Principles of Macroeconomics (no prereqs)",
    "MATH242": "MATH 242 - Introduction to Statistics",
    "MKTG302": "MKTG 302 - Foundations of Marketing (upper division business)",
    "OM302": "OM 302 - Foundations of Operations Management",
    "CS310": "CS 310 - Social Issues and Professional Practices in Computing (writing-heavy)",
    "CS311": "CS 311 - Data Structures and Algorithms (core CS theory, prereq: CS 211)",
    "CS370": "CS 370 - Intro to Software Engineering (team projects, real dev workflows)",
    "CS436": "CS 436 - Introduction to Networking",
    "CS443": "CS 443 - Database Management Systems (SQL and database design)",
    "CS452": "CS 452 - Intro to Computer Security (cybersecurity)",
    "CIS341": "CIS 341 - Computer System Analysis and Design",
    "CIS444": "CIS 444 - Web Programming (hands-on, requires CS 443)",
    "CIS470": "CIS 470 - Intro to Intelligent Information Systems (AI/ML concepts)",
    "CIS490": "CIS 490 - Project Management and Practice (capstone-level, spring only)",
    "CS100": "CS 100 - Introduction to the Computing Fields (broad survey course)",
    "CSELECTIVE": "CS Elective - An upper division CS elective of your choice",
    "CS471": "CS 471 - Introduction to Artificial Intelligence (AI, machine learning, intelligent systems)",
    "CS446": "CS 446 - Cloud Computing (backend, distributed systems, DevOps)",
    "CS481": "CS 481 - Introduction to Mobile Programming (app development, iOS/Android)",
    "CS485": "CS 485 - Game Programming (graphics, game dev, interactive design)",
    "CS435": "CS 435 - Real-Time Concepts for Embedded Systems (embedded systems, hardware-near programming)",
    "CS421": "CS 421 - Theory of Computing (theoretical CS, algorithms, computation models)",
}

AI_QUESTIONS = [
    "Do you enjoy hands-on coding and building things, or do you prefer theory and concepts?",
    "What topics interest you most?\n(e.g. AI, web dev, cybersecurity, databases, business, math...)",
    "How much time can you commit to studying each week?\n(light ~3 hrs  /  moderate ~6 hrs  /  heavy 10+ hrs)",
    "What's your career goal after graduating?\n(e.g. software engineer, data analyst, cybersecurity, entrepreneur...)",
]

AI_KEYS = ["style", "interests", "workload", "career"]


def open_ai_advisor(parent, username, users_cr_path):
    try:
        with open(users_cr_path, "r", encoding="utf-8") as f:
            cr_data = json.load(f)
        missing_courses = cr_data.get(username, {}).get("missing", {}).get("flat_courses", [])
    except Exception:
        missing_courses = []

    win = ctk.CTkToplevel(parent)
    win.title("AI Course Advisor")
    win.geometry("500x640")
    win.resizable(False, False)
    win.grab_set()

    win.update_idletasks()
    px, py = parent.winfo_rootx(), parent.winfo_rooty()
    pw, ph = parent.winfo_width(), parent.winfo_height()
    win.geometry(f"+{px + (pw - 500)//2}+{py + (ph - 640)//2}")

    state = {"step": 0, "answers": {}, "busy": False}

    header = ctk.CTkFrame(win, fg_color=("gray90", "gray20"), corner_radius=0)
    header.pack(fill="x")

    ctk.CTkLabel(
        header,
        text="🎓  AI Course Advisor",
        font=ctk.CTkFont(size=16, weight="bold"),
        text_color=("black", "white"),
    ).pack(pady=(14, 2))

    ctk.CTkLabel(
        header,
        text="Answer 4 quick questions to get your personalized course recommendation",
        font=ctk.CTkFont(size=11),
        text_color=("gray40", "gray70"),
    ).pack(pady=(0, 8))

    progress_bar = ctk.CTkProgressBar(
        header, width=360, height=6, fg_color=("#ffffff", "gray30"), progress_color="#1f538d"
    )
    progress_bar.set(0)
    progress_bar.pack(pady=(0, 14))

    chat_area = ctk.CTkScrollableFrame(win, fg_color=("white", "gray15"), corner_radius=0)
    chat_area.pack(fill="both", expand=True)

    def add_bubble(text: str, is_bot: bool):
        outer = ctk.CTkFrame(chat_area, fg_color="transparent")
        outer.pack(fill="x", padx=14, pady=5)

        bubble = ctk.CTkLabel(
            outer,
            text=("🤖  " if is_bot else "") + text,
            font=ctk.CTkFont(size=12),
            fg_color=("gray80", "gray30") if is_bot else ("#1f538d", "#1f538d"),
            text_color=("black", "white") if is_bot else "white",
            corner_radius=10,
            wraplength=390,
            justify="left",
            anchor="w",
            padx=12,
            pady=10,
        )
        bubble.pack(anchor="w" if is_bot else "e")
        win.after(60, lambda: chat_area._parent_canvas.yview_moveto(1.0))

    def add_divider(label: str):
        ctk.CTkLabel(
            chat_area,
            text=f"── {label} ──",
            font=ctk.CTkFont(size=10),
            text_color=("gray50", "gray60"),
        ).pack(pady=(10, 2))

    input_row = ctk.CTkFrame(win, fg_color=("gray90", "gray20"), corner_radius=0)
    input_row.pack(fill="x", side="bottom")

    input_var = ctk.StringVar()
    input_box = ctk.CTkEntry(
        input_row,
        textvariable=input_var,
        placeholder_text="Type your answer...",
        font=ctk.CTkFont(size=12),
        fg_color=("white", "gray25"),
        border_color=("gray70", "gray40"),
        text_color=("black", "white"),
        height=40,
    )
    input_box.pack(side="left", fill="x", expand=True, padx=(12, 8), pady=12)

    send_btn = ctk.CTkButton(
        input_row,
        text="Send",
        font=ctk.CTkFont(size=12, weight="bold"),
        fg_color="#1f538d",
        hover_color="#1e3a6b",
        width=80,
        height=40,
        corner_radius=8,
    )
    send_btn.pack(side="right", padx=(0, 12), pady=12)

    def fetch_recommendation(answers, missing):
        try:
            from groq import Groq
            client = Groq(api_key=GROQ_API_KEY)

            course_list = "\n".join(
                f"- {COURSE_DESCRIPTIONS.get(course, course)}" for course in missing
            ) or "No remaining courses found."

            prompt = f"""You are a friendly academic advisor at California State University San Marcos
for the Computer Information Systems (CIS) major.

A student still needs to complete these courses:
{course_list}

Available CS/CIS Electives (Specific):
- CS 421 Theory of Computing
- CS 435 Real-Time Concepts for Embedded Systems
- CS 446 Cloud Computing
- CS 471 Introduction to Artificial Intelligence
- CS 481 Introduction to Mobile Programming
- CS 485 Game Programming

The student told you:
- Learning style (hands-on vs theory): {answers['style']}
- Academic interests: {answers['interests']}
- Weekly study time: {answers['workload']}
- Career goal: {answers['career']}

Based ONLY on the courses listed above and the Available CS/CIS Electives (Specific), recommend exactly ONE course for them to take next.
If the remaining courses include a placeholder like "CS Elective", you MUST prioritize that and choose a specific course from the "CS/CIS Electives (Specific)" list above. Only if no CS electives remain can you suggest from the other remaining courses.
- Do NOT recommend the generic "CS Elective" course.
Format your response exactly like this:
📚 Recommended: [Course ID and Name]
Why: [2-3 sentences explaining why this fits their preferences and career goal]
Tip: [One sentence of practical advice about taking this course]"""

            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
                temperature=0.7,
            )
            return response.choices[0].message.content

        except ImportError:
            return "❌ Groq not installed.\nOpen your terminal and run:  pip install groq"
        except Exception as e:
            return f"❌ Could not connect to AI.\nError: {e}"

    def show_result(text):
        state["busy"] = False
        add_divider("Your Recommendation")
        add_bubble(text, is_bot=True)

        input_box.configure(state="disabled", placeholder_text="")
        send_btn.configure(state="disabled", text="✓")

        ctk.CTkButton(
            input_row,
            text="Close",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#2a5c2a",
            hover_color="#1e4a1e",
            width=80,
            height=40,
            corner_radius=8,
            command=win.destroy,
        ).pack(side="right", padx=(0, 8), pady=12)

    def handle_send(event=None):
        if state["busy"]:
            return
        text = input_var.get().strip()
        if not text:
            return

        input_var.set("")
        add_bubble(text, is_bot=False)

        step = state["step"]
        state["answers"][AI_KEYS[step]] = text
        state["step"] += 1

        progress_bar.set(state["step"] / 4)

        if state["step"] < 4:
            next_q = AI_QUESTIONS[state["step"]]
            win.after(300, lambda: add_bubble(next_q, is_bot=True))
        else:
            state["busy"] = True
            send_btn.configure(state="disabled")
            add_bubble("Got it! Finding your best course match... ⏳", is_bot=True)

            def run_in_thread():
                result = fetch_recommendation(dict(state["answers"]), list(missing_courses))
                win.after(0, lambda: show_result(result))

            threading.Thread(target=run_in_thread, daemon=True).start()

    send_btn.configure(command=handle_send)
    input_box.bind("<Return>", handle_send)

    add_bubble(
        f"Hi! I'm your AI course advisor for the CIS program. "
        f"I can see you have {len(missing_courses)} course(s) left to complete. "
        f"I'll ask you 4 quick questions and recommend what CS/CIS Elective to take next! 🚀",
        is_bot=True,
    )
    win.after(600, lambda: add_bubble(AI_QUESTIONS[0], is_bot=True))
    input_box.focus()


# ---------------------------
# Small UI helpers
# ---------------------------

def card(master, title, value, subtitle="", accent=False):
    bg = "#244d7c" if accent else ("gray95", "gray20")
    frame = ctk.CTkFrame(
        master,
        fg_color=bg,
        corner_radius=14,
        border_width=1,
        border_color=("gray80", "gray30"),
    )

    ctk.CTkLabel(
        frame,
        text=title,
        font=ctk.CTkFont(size=15, weight="bold"),
        text_color=("#e8eef7" if accent else ("black", "white")),
    ).pack(anchor="w", padx=18, pady=(18, 6))

    ctk.CTkLabel(
        frame,
        text=value,
        font=ctk.CTkFont(size=28, weight="bold"),
        text_color=("white" if accent else ("black", "white")),
    ).pack(anchor="w", padx=18)

    if subtitle:
        ctk.CTkLabel(
            frame,
            text=subtitle,
            font=ctk.CTkFont(size=13),
            text_color=("#d7e4f7" if accent else ("gray40", "gray70")),
        ).pack(anchor="w", padx=18, pady=(4, 18))
    else:
        ctk.CTkLabel(frame, text="", height=12).pack()

    return frame


def make_section(master, title):
    section = ctk.CTkFrame(
        master,
        fg_color=("gray95", "gray20"),
        corner_radius=16,
        border_width=1,
        border_color=("gray80", "gray30"),
    )
    ctk.CTkLabel(
        section,
        text=title,
        font=ctk.CTkFont(size=16, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", padx=18, pady=(16, 12))
    return section


def info_row(master, left_text, right_text=""):
    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=18, pady=4)

    ctk.CTkLabel(
        row,
        text=left_text,
        font=ctk.CTkFont(size=13),
        text_color=("gray20", "gray80"),
        anchor="w",
        justify="left",
    ).pack(side="left", fill="x", expand=True)

    if right_text:
        ctk.CTkLabel(
            row,
            text=right_text,
            font=ctk.CTkFont(size=12),
            text_color=("gray45", "gray65"),
        ).pack(side="right")


def info_row_large(master, left_text, right_text=""):
    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=18, pady=4)

    ctk.CTkLabel(
        row,
        text=left_text,
        font=ctk.CTkFont(size=18),
        text_color=("gray20", "gray80"),
        anchor="w",
        justify="left",
    ).pack(side="left", fill="x", expand=True)

    if right_text:
        ctk.CTkLabel(
            row,
            text=right_text,
            font=ctk.CTkFont(size=17),
            text_color=("gray45", "gray65"),
        ).pack(side="right")


def create_progress_bar(master, progress_value):
    wrapper = ctk.CTkFrame(master, fg_color="transparent")
    wrapper.pack(fill="x", padx=18, pady=(0, 12))

    bar = ctk.CTkProgressBar(wrapper, height=16)
    bar.pack(fill="x")
    bar.set(progress_value)
    return bar


def create_recommended_plan_section(master, recommended_plan):
    section = ctk.CTkFrame(
        master,
        fg_color=("gray95", "gray20"),
        corner_radius=16,
        border_width=1,
        border_color=("gray80", "gray30"),
    )

    ctk.CTkLabel(
        section,
        text="Recommended Plan",
        font=ctk.CTkFont(size=21, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", padx=18, pady=(16, 12))

    if not recommended_plan:
        info_row_large(section, "No recommended plan available yet.")
        ctk.CTkLabel(section, text="", height=12).pack()
        return section

    for semester in recommended_plan:
        semester_card = ctk.CTkFrame(
            section,
            fg_color=("white", "gray18"),
            corner_radius=14,
            border_width=1,
            border_color=("gray82", "gray28"),
        )
        semester_card.pack(fill="x", padx=18, pady=(0, 12))

        header_row = ctk.CTkFrame(semester_card, fg_color="transparent")
        header_row.pack(fill="x", padx=14, pady=(14, 8))

        ctk.CTkLabel(
            header_row,
            text=semester.get("term", "Upcoming Term"),
            font=ctk.CTkFont(size=23, weight="bold"),
            text_color=("black", "white"),
        ).pack(side="left")

        ctk.CTkLabel(
            header_row,
            text=f"{semester.get('units', 0)} units",
            font=ctk.CTkFont(size=18),
            text_color=("gray45", "gray65"),
        ).pack(side="right")

        ctk.CTkFrame(semester_card, height=1, fg_color=("gray80", "gray30")).pack(
            fill="x", padx=14, pady=(0, 8)
        )

        courses = semester.get("courses", []) or []

        if courses:
            for course in courses:
                info_row_large(semester_card, f"•  {get_display_course_text(course)}")
            ctk.CTkLabel(semester_card, text="", height=8).pack()
        else:
            info_row_large(semester_card, "No courses listed for this term.")

    return section


# ---------------------------
# Logout Function
# ---------------------------

def logout(root_window):
    """Log out the user and return to login screen"""
    dialog = ctk.CTkToplevel(root_window)
    dialog.title("Log Out")
    dialog.geometry("300x150")
    dialog.resizable(False, False)
    dialog.grab_set()

    dialog.update_idletasks()
    x = root_window.winfo_rootx() + (root_window.winfo_width() // 2) - 150
    y = root_window.winfo_rooty() + (root_window.winfo_height() // 2) - 75
    dialog.geometry(f"+{x}+{y}")

    ctk.CTkLabel(
        dialog,
        text="Are you sure you want to log out?",
        font=ctk.CTkFont(size=14),
        text_color=("black", "white")
    ).pack(pady=30)

    button_frame = ctk.CTkFrame(dialog, fg_color="transparent")
    button_frame.pack(pady=10)

    result = [False]

    def on_yes():
        result[0] = True
        dialog.destroy()

    def on_no():
        result[0] = False
        dialog.destroy()

    no_btn = ctk.CTkButton(
        button_frame,
        text="No",
        width=80,
        command=on_no,
        fg_color=("gray70", "gray30"),
        hover_color=("gray60", "gray40"),
        text_color=("black", "white")
    )
    no_btn.pack(side="left", padx=10)

    yes_btn = ctk.CTkButton(
        button_frame,
        text="Yes",
        width=80,
        command=on_yes,
        fg_color="#8B0000",
        hover_color="#5C0000",
        text_color="#ffffff"
    )
    yes_btn.pack(side="left", padx=10)

    dialog.wait_window()

    if result[0]:
        try:
            root_window.destroy()

            main_script = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "main.py"
            )

            subprocess.Popen([sys.executable, main_script])
            root_window.quit()

        except Exception as e:
            print(f"Error during logout: {e}")
            root_window.destroy()


# ---------------------------
# Main UI
# ---------------------------
root = ctk.CTk()
root.title("CIS Degree Plan")
root.geometry("1320x760")
root.minsize(1180, 700)

def on_close():
    root.quit()
    root.destroy()

root.protocol("WM_DELETE_WINDOW", on_close)

root.grid_columnconfigure(0, weight=0)
root.grid_columnconfigure(1, weight=1)
root.grid_rowconfigure(0, weight=1)

try:
    users_data = load_users()
except Exception:
    users_data = {}

if CURRENT_USERNAME and CURRENT_USERNAME in users_data:
    load_user_theme_preference(CURRENT_USERNAME, users_data)

try:
    users_cr_data = load_course_requirements()
except Exception:
    users_cr_data = {}

past_units, current_units, remaining_units, total_required = calculate_credit_breakdown(
    CURRENT_USERNAME, users_data
) if CURRENT_USERNAME else (0, 0, 120, 120)

completed_terms, completed_grouped = get_completed_courses_grouped(CURRENT_USERNAME, users_data) if CURRENT_USERNAME else ([], {})
current_terms, current_grouped = get_current_courses_grouped(CURRENT_USERNAME, users_data) if CURRENT_USERNAME else ([], {})
remaining_courses = get_remaining_courses(CURRENT_USERNAME, users_cr_data) if CURRENT_USERNAME else []
saved_plan = get_recommended_plan(CURRENT_USERNAME, users_cr_data) if CURRENT_USERNAME else []

display_name = get_display_name(CURRENT_USERNAME, users_data) if CURRENT_USERNAME else "Student"
completed_course_count = sum(len(completed_grouped[term]) for term in completed_terms)
remaining_course_count = len(remaining_courses)
progress_value = 0 if total_required == 0 else min(1, (past_units + current_units) / total_required)
progress_percent = int(progress_value * 100)

# Sidebar
sidebar = ctk.CTkFrame(
    root,
    width=250,
    fg_color=("gray97", "#16191f"),
    corner_radius=0,
    border_width=0,
)
sidebar.grid(row=0, column=0, sticky="nsew")
sidebar.grid_propagate(False)
sidebar.grid_rowconfigure(7, weight=1)

ctk.CTkLabel(
    sidebar,
    text="CIS Degree Plan",
    font=ctk.CTkFont(size=22, weight="bold"),
    text_color=("black", "white"),
).grid(row=0, column=0, padx=24, pady=(28, 24), sticky="w")

# Main content
content = ctk.CTkFrame(root, fg_color="transparent")
content.grid(row=0, column=1, sticky="nsew", padx=28, pady=(8, 12))
content.grid_columnconfigure(0, weight=1)
content.grid_rowconfigure(1, weight=1)

profile_circle = None
nav_buttons = {}
current_page = "Dashboard"


def save_profile_pic(file_path):
    PROFILE_DIR.mkdir(exist_ok=True)

    img = Image.open(file_path).resize((56, 56))
    save_path = PROFILE_DIR / f"{CURRENT_USERNAME}.png"
    img.save(save_path)

    users = load_users()

    if CURRENT_USERNAME in users:
        relative_path = Path("profile_pics") / f"{CURRENT_USERNAME}.png"
        users[CURRENT_USERNAME]["profile_pic"] = str(relative_path)

    with open(USERS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=4)

    return save_path


def upload_profile_pic(event=None):
    global profile_circle

    file_path = filedialog.askopenfilename(
        filetypes=[("Image Files", "*.png *.jpg *.jpeg")]
    )
    if file_path and profile_circle is not None:
        save_path = save_profile_pic(file_path)
        img = Image.open(save_path).resize((56, 56))
        photo = ctk.CTkImage(light_image=img, dark_image=img, size=(56, 56))
        profile_circle.configure(image=photo)
        profile_circle.image = photo


def clear_content_area():
    for widget in content.winfo_children():
        widget.destroy()


def set_active_nav(active_label):
    global current_page
    current_page = active_label

    for label, btn in nav_buttons.items():
        is_active = label == active_label
        btn.configure(
            fg_color="#244d7c" if is_active else "transparent",
            hover_color="#1f3f66" if is_active else ("gray90", "gray25"),
            text_color="white" if is_active else ("gray20", "gray85"),
            font=ctk.CTkFont(size=15, weight="bold" if is_active else "normal"),
        )


def show_dashboard_page():
    global profile_circle
    set_active_nav("Dashboard")
    clear_content_area()

    top_section = ctk.CTkFrame(
        content,
        fg_color="transparent",
        corner_radius=0,
        border_width=0,
    )
    top_section.grid(row=0, column=0, sticky="ew", pady=(0, 20))
    top_section.grid_columnconfigure(0, weight=1)
    top_section.grid_columnconfigure(1, weight=0)

    title_block = ctk.CTkFrame(top_section, fg_color="transparent")
    title_block.grid(row=0, column=0, sticky="w", padx=26, pady=24)

    ctk.CTkLabel(
        title_block,
        text="Dashboard",
        font=ctk.CTkFont(size=32, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w")

    ctk.CTkLabel(
        title_block,
        text=f"Welcome back, {display_name}",
        font=ctk.CTkFont(size=18, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", pady=(10, 0))

    ctk.CTkLabel(
        title_block,
        text="An overview of your degree progress.",
        font=ctk.CTkFont(size=13),
        text_color=("gray45", "gray65"),
    ).pack(anchor="w", pady=(4, 0))

    profile_container = ctk.CTkFrame(top_section, fg_color="transparent")
    profile_container.grid(row=0, column=1, sticky="e", padx=26, pady=18)

    profile_circle = ctk.CTkLabel(
        profile_container,
        text="",
        width=56,
        height=56,
        corner_radius=28,
        fg_color=("gray80", "gray30"),
    )
    profile_circle.pack(anchor="center", pady=(0, 8))
    profile_circle.bind("<Button-1>", upload_profile_pic)

    if CURRENT_USERNAME in users_data:
        user_data = users_data[CURRENT_USERNAME]
        if "profile_pic" in user_data:
            profile_pic_path = BASE_DIR / "dashboard" / user_data["profile_pic"]
            if profile_pic_path.exists():
                img = Image.open(profile_pic_path).resize((56, 56))
                photo = ctk.CTkImage(light_image=img, dark_image=img, size=(56, 56))
                profile_circle.configure(image=photo)
                profile_circle.image = photo

    profile_btn = ctk.CTkButton(
        profile_container,
        text="Profile",
        width=110,
        height=36,
        corner_radius=12,
        font=ctk.CTkFont(size=14, weight="bold"),
        fg_color="#244d7c",
        hover_color="#1f3f66",
        command=lambda: show_profile_page(root, CURRENT_USERNAME),
    )
    profile_btn.pack(anchor="center")

    left_col = ctk.CTkFrame(content, fg_color="transparent")
    left_col.grid(row=1, column=0, sticky="nsew")
    left_col.grid_columnconfigure(0, weight=1)
    left_col.grid_rowconfigure(1, weight=1)

    stats_row = ctk.CTkFrame(left_col, fg_color="transparent")
    stats_row.grid(row=0, column=0, sticky="ew", pady=(0, 18))
    for col in range(3):
        stats_row.grid_columnconfigure(col, weight=1)

    completed_card = card(
        stats_row,
        "Completed Units",
        str(past_units),
        f"{completed_course_count} course(s)",
    )
    completed_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

    remaining_card = card(
        stats_row,
        "Remaining Units",
        str(remaining_units),
        f"{remaining_course_count} course(s)",
    )
    remaining_card.grid(row=0, column=1, sticky="nsew", padx=10)

    gpa_card = card(
        stats_row,
        "Overall Progress",
        f"{progress_percent}%",
        f"{past_units + current_units} of {total_required} units",
        accent=True,
    )
    gpa_card.grid(row=0, column=2, sticky="nsew", padx=(10, 0))

    main_lower = ctk.CTkFrame(left_col, fg_color="transparent")
    main_lower.grid(row=1, column=0, sticky="nsew")
    main_lower.grid_columnconfigure(0, weight=1)
    main_lower.grid_columnconfigure(1, weight=1)
    main_lower.grid_rowconfigure(0, weight=1)

    preview_section = make_section(main_lower, "Next Semester Preview")
    preview_section.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

    if saved_plan:
        next_semester = saved_plan[0]
        semester_name = next_semester.get("term", "Upcoming Term")
        units = next_semester.get("units", 0)
        planned_courses = next_semester.get("courses", []) or []

        title_row = ctk.CTkFrame(preview_section, fg_color="transparent")
        title_row.pack(fill="x", padx=18)

        ctk.CTkLabel(
            title_row,
            text=semester_name,
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color=("black", "white"),
        ).pack(side="left")

        ctk.CTkLabel(
            title_row,
            text=f"units {units}",
            font=ctk.CTkFont(size=16),
            text_color=("gray45", "gray65"),
        ).pack(side="right")

        ctk.CTkFrame(preview_section, height=1, fg_color=("gray80", "gray30")).pack(
            fill="x", padx=18, pady=14
        )

        if planned_courses:
            for course in planned_courses[:6]:
                info_row(preview_section, f"•  {get_display_course_text(course)}")
        else:
            info_row(preview_section, "No courses planned yet.")

        if len(planned_courses) > 6:
            ctk.CTkLabel(
                preview_section,
                text=f"+ {len(planned_courses) - 6} more course(s)",
                font=ctk.CTkFont(size=12),
                text_color=("gray45", "gray65"),
            ).pack(anchor="w", padx=18, pady=(8, 16))
        else:
            ctk.CTkLabel(preview_section, text="", height=10).pack()
    else:
        info_row(preview_section, "No recommended plan available yet.")
        ctk.CTkLabel(preview_section, text="", height=16).pack()

    summary_section = make_section(main_lower, "Course Snapshot")
    summary_section.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

    create_progress_bar(summary_section, progress_value)
    info_row(summary_section, "Completed Courses", str(completed_course_count))
    info_row(summary_section, "In Progress Courses", str(sum(len(current_grouped[t]) for t in current_terms)))
    info_row(summary_section, "Remaining Courses", str(remaining_course_count))

    ctk.CTkFrame(summary_section, height=1, fg_color=("gray80", "gray30")).pack(
        fill="x", padx=18, pady=12
    )

    if completed_terms:
        latest_term = completed_terms[-1]
        latest_courses = completed_grouped.get(latest_term, [])
        ctk.CTkLabel(
            summary_section,
            text=f"Most Recent Term: {latest_term}",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("black", "white"),
        ).pack(anchor="w", padx=18, pady=(0, 8))

        for course in latest_courses[:4]:
            label = course.get("course", "UNKNOWN")
            grade = course.get("grade", "")
            suffix = f"({grade})" if grade else ""
            info_row(summary_section, f"•  {label} {suffix}".strip())
    else:
        info_row(summary_section, "No completed courses yet.")


def show_degree_plan_page():
    global saved_plan, users_cr_data

    def open_edit_degree_plan_modal():
        if not saved_plan:
            show_simple_popup(root, "No Plan Available", "There is no recommended plan available to edit yet.")
            return

        edit_window = ctk.CTkToplevel(root)
        edit_window.title("Edit Degree Planner")
        edit_window.geometry("1080x700")
        edit_window.minsize(980, 620)
        edit_window.grab_set()
        edit_window.transient(root)

        working_plan = deepcopy(saved_plan)
        original_plan = deepcopy(saved_plan)
        state = {
            "cards": {},
            "changed": False,
            "last_error": None,
            "term_dropzones": {},
            "dragging": None,
            "highlighted_term": None,
            "drag_after_id": None,
            "pending_drag_pos": None,
        }

        elective_display_map = {
            format_course_id_for_plan(course_id): course_id
            for course_id in AVAILABLE_CS_CIS_ELECTIVES
        }
        elective_option_values = ["Select elective"] + list(elective_display_map.keys())

        def mark_changed():
            state["changed"] = working_plan != original_plan

        def recompute_term_units(term_index):
            working_plan[term_index]["units"] = sum(
                get_course_units_for_plan(item)
                for item in (working_plan[term_index].get("courses", []) or [])
            )

        def clear_error_highlight():
            for card in state["cards"].values():
                if card.winfo_exists():
                    card.configure(border_color=("gray82", "gray28"), border_width=1)
            state["last_error"] = None

        def set_highlighted_term(term_index):
            previous = state.get("highlighted_term")
            if previous == term_index:
                return

            if previous is not None:
                old_card = state["term_dropzones"].get(previous)
                if old_card and old_card.winfo_exists():
                    old_card.configure(border_color=("gray80", "gray30"), border_width=1)

            state["highlighted_term"] = term_index

            if term_index is not None:
                new_card = state["term_dropzones"].get(term_index)
                if new_card and new_card.winfo_exists():
                    new_card.configure(border_color="#4a90e2", border_width=2)

        def highlight_error(term_index, course_index):
            clear_error_highlight()
            bad_card = state["cards"].get((term_index, course_index))
            if bad_card and bad_card.winfo_exists():
                bad_card.configure(border_color="#d9534f", border_width=2)
                state["last_error"] = (term_index, course_index)

        def move_course_to_term(source_term_index, course_index, target_term_index):
            if source_term_index == target_term_index:
                return

            source_courses = working_plan[source_term_index].get("courses", [])
            if course_index < 0 or course_index >= len(source_courses):
                return

            course = source_courses.pop(course_index)
            working_plan[target_term_index].setdefault("courses", []).append(course)

            recompute_term_units(source_term_index)
            recompute_term_units(target_term_index)
            mark_changed()
            clear_error_highlight()
            render_plan_editor()

        def get_target_term_index(root_x, root_y):
            for term_index, term_card in state["term_dropzones"].items():
                if not term_card.winfo_exists():
                    continue

                left = term_card.winfo_rootx()
                top = term_card.winfo_rooty()
                right = left + term_card.winfo_width()
                bottom = top + term_card.winfo_height()

                if left <= root_x <= right and top <= root_y <= bottom:
                    return term_index

            return None

        def start_drag(event, term_index, course_index, course_name):
            clear_error_highlight()

            if state["dragging"] is not None:
                return

            ghost = ctk.CTkLabel(
                edit_window,
                text=course_name,
                font=ctk.CTkFont(size=15, weight="bold"),
                fg_color=("gray20", "gray25"),
                text_color="white",
                corner_radius=8,
                padx=10,
                pady=6,
            )
            ghost.place(
                x=event.x_root - edit_window.winfo_rootx() + 10,
                y=event.y_root - edit_window.winfo_rooty() + 10,
            )
            ghost.lift()

            state["dragging"] = {
                "source_term_index": term_index,
                "course_index": course_index,
                "course_name": course_name,
                "ghost": ghost,
                "target_term_index": term_index,
            }

            source_card = state["cards"].get((term_index, course_index))
            if source_card and source_card.winfo_exists():
                source_card.configure(border_color="#4a90e2", border_width=2)

        def process_drag_frame():
            state["drag_after_id"] = None
            drag = state["dragging"]
            if drag is None or state["pending_drag_pos"] is None:
                return

            x_root, y_root = state["pending_drag_pos"]

            local_x = x_root - edit_window.winfo_rootx() + 10
            local_y = y_root - edit_window.winfo_rooty() + 10

            if drag["ghost"].winfo_exists():
                drag["ghost"].place(x=local_x, y=local_y)

            target_term_index = get_target_term_index(x_root, y_root)
            drag["target_term_index"] = target_term_index
            set_highlighted_term(target_term_index)

        def while_dragging(event):
            drag = state["dragging"]
            if drag is None:
                return

            state["pending_drag_pos"] = (event.x_root, event.y_root)

            if state["drag_after_id"] is None:
                state["drag_after_id"] = edit_window.after(16, process_drag_frame)

        def end_drag(event):
            drag = state["dragging"]
            if drag is None:
                return

            if state["drag_after_id"] is not None:
                edit_window.after_cancel(state["drag_after_id"])
                state["drag_after_id"] = None

            source_term_index = drag["source_term_index"]
            course_index = drag["course_index"]
            target_term_index = drag.get("target_term_index")

            if drag["ghost"].winfo_exists():
                drag["ghost"].destroy()

            set_highlighted_term(None)

            source_card = state["cards"].get((source_term_index, course_index))
            if source_card and source_card.winfo_exists():
                if state["last_error"] == (source_term_index, course_index):
                    source_card.configure(border_color="#d9534f", border_width=2)
                else:
                    source_card.configure(border_color=("gray82", "gray28"), border_width=1)

            state["dragging"] = None
            state["pending_drag_pos"] = None

            if target_term_index is None:
                return

            move_course_to_term(source_term_index, course_index, target_term_index)

        def bind_drag_events(widget, term_index, course_index, course_name):
            widget.bind(
                "<ButtonPress-1>",
                lambda e, ti=term_index, ci=course_index, cn=course_name: start_drag(e, ti, ci, cn),
            )
            widget.bind("<B1-Motion>", while_dragging)
            widget.bind("<ButtonRelease-1>", end_drag)

        def update_elective_selection(term_index, course_index, selected_display):
            selected_course_id = elective_display_map.get(selected_display)

            if selected_course_id:
                working_plan[term_index]["courses"][course_index] = make_cs_elective_entry(selected_course_id)
            else:
                working_plan[term_index]["courses"][course_index] = make_cs_elective_entry()

            recompute_term_units(term_index)
            mark_changed()
            clear_error_highlight()

        def attempt_close():
            mark_changed()
            if state["changed"] and not ask_discard_changes(edit_window):
                return
            edit_window.destroy()

        edit_window.protocol("WM_DELETE_WINDOW", attempt_close)

        header = ctk.CTkFrame(edit_window, fg_color="transparent")
        header.pack(fill="x", padx=22, pady=(18, 10))

        ctk.CTkLabel(
            header,
            text="Edit Degree Planner",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color=("black", "white"),
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text="Drag courses between terms. For CS Elective slots, choose a specific elective from the dropdown. You can change it again later.",
            font=ctk.CTkFont(size=15),
            text_color=("gray45", "gray65"),
        ).pack(anchor="w", pady=(4, 0))

        editor_wrapper = ctk.CTkScrollableFrame(edit_window, fg_color="transparent")
        editor_wrapper.pack(fill="both", expand=True, padx=18, pady=(0, 10))

        footer = ctk.CTkFrame(edit_window, fg_color="transparent")
        footer.pack(fill="x", padx=22, pady=(0, 18))

        def submit_changes():
            global users_cr_data, saved_plan
            validation = validate_recommended_plan(working_plan, CURRENT_USERNAME)
            if not validation.get("valid"):
                highlight_error(validation["term_index"], validation["course_index"])
                show_simple_popup(
                    edit_window,
                    "Unable to Submit",
                    validation["message"],
                    button_text="Close",
                    button_color="#8B0000",
                )
                return

            users_cr_data = save_recommended_plan(CURRENT_USERNAME, working_plan)
            saved_plan[:] = deepcopy(working_plan)
            mark_changed()
            show_simple_popup(
                edit_window,
                "Changes Submitted",
                "Your degree plan has been updated successfully.",
            )
            edit_window.destroy()
            show_degree_plan_page()

        def render_plan_editor():
            for widget in editor_wrapper.winfo_children():
                widget.destroy()

            state["cards"] = {}
            state["term_dropzones"] = {}
            state["highlighted_term"] = None

            for term_index, semester in enumerate(working_plan):
                semester_card = ctk.CTkFrame(
                    editor_wrapper,
                    fg_color=("gray95", "gray20"),
                    corner_radius=16,
                    border_width=1,
                    border_color=("gray80", "gray30"),
                )
                semester_card.pack(fill="x", padx=8, pady=8)
                state["term_dropzones"][term_index] = semester_card

                header_row = ctk.CTkFrame(semester_card, fg_color="transparent")
                header_row.pack(fill="x", padx=16, pady=(14, 8))

                ctk.CTkLabel(
                    header_row,
                    text=semester.get("term", "Upcoming Term"),
                    font=ctk.CTkFont(size=22, weight="bold"),
                    text_color=("black", "white"),
                ).pack(side="left")

                unit_count = sum(
                    get_course_units_for_plan(item)
                    for item in (semester.get("courses", []) or [])
                )
                semester["units"] = unit_count

                ctk.CTkLabel(
                    header_row,
                    text=f"{unit_count} units",
                    font=ctk.CTkFont(size=17),
                    text_color=("gray45", "gray65"),
                ).pack(side="right")

                ctk.CTkFrame(
                    semester_card,
                    height=1,
                    fg_color=("gray80", "gray30"),
                ).pack(fill="x", padx=14, pady=(0, 10))

                courses = semester.get("courses", []) or []
                if not courses:
                    empty_drop = ctk.CTkLabel(
                        semester_card,
                        text="Drop a course here",
                        font=ctk.CTkFont(size=16, weight="bold"),
                        text_color=("gray45", "gray65"),
                        fg_color=("gray92", "gray23"),
                        corner_radius=10,
                        padx=12,
                        pady=12,
                    )
                    empty_drop.pack(fill="x", padx=18, pady=(0, 12))
                    continue

                for course_index, course in enumerate(courses):
                    course_card = ctk.CTkFrame(
                        semester_card,
                        fg_color=("white", "gray18"),
                        corner_radius=12,
                        border_width=2 if state["last_error"] == (term_index, course_index) else 1,
                        border_color="#d9534f" if state["last_error"] == (term_index, course_index) else ("gray82", "gray28"),
                    )
                    course_card.pack(fill="x", padx=16, pady=(0, 10))
                    state["cards"][(term_index, course_index)] = course_card

                    grip = ctk.CTkLabel(
                        course_card,
                        text="≡",
                        width=24,
                        font=ctk.CTkFont(size=20, weight="bold"),
                        text_color=("gray40", "gray70"),
                    )
                    grip.pack(side="left", padx=(12, 6), pady=12)

                    course_body = ctk.CTkFrame(course_card, fg_color="transparent")
                    course_body.pack(side="left", fill="x", expand=True, padx=(0, 12), pady=10)

                    title_label = ctk.CTkLabel(
                        course_body,
                        text=get_display_course_text(course),
                        font=ctk.CTkFont(size=18, weight="bold"),
                        text_color=("black", "white"),
                    )
                    title_label.pack(anchor="w")

                    base_course, selected_course = split_planned_course(course)

                    if base_course == "CSELECTIVE":
                        ctk.CTkLabel(
                            course_body,
                            text="Choose a specific elective. You can change it again later.",
                            font=ctk.CTkFont(size=12),
                            text_color=("gray45", "gray65"),
                        ).pack(anchor="w", pady=(2, 6))

                        initial_display = "Select elective"
                        if selected_course:
                            initial_display = format_course_id_for_plan(selected_course)

                        elective_menu = ctk.CTkOptionMenu(
                            course_body,
                            values=elective_option_values,
                            width=260,
                            command=lambda selected, ti=term_index, ci=course_index: update_elective_selection(ti, ci, selected),
                        )
                        elective_menu.pack(anchor="w")
                        elective_menu.set(initial_display)
                    else:
                        instruction_label = ctk.CTkLabel(
                            course_body,
                            text="Click, hold, and drag to another term",
                            font=ctk.CTkFont(size=12),
                            text_color=("gray45", "gray65"),
                        )
                        instruction_label.pack(anchor="w", pady=(2, 0))

                        bind_drag_events(grip, term_index, course_index, get_display_course_text(course))
                        bind_drag_events(title_label, term_index, course_index, get_display_course_text(course))
                        bind_drag_events(instruction_label, term_index, course_index, get_display_course_text(course))

                    if base_course == "CSELECTIVE":
                        bind_drag_events(grip, term_index, course_index, get_display_course_text(course))
                        bind_drag_events(title_label, term_index, course_index, get_display_course_text(course))

        ctk.CTkButton(
            footer,
            text="Back",
            width=120,
            fg_color=("gray70", "gray30"),
            hover_color=("gray60", "gray40"),
            text_color=("black", "white"),
            command=attempt_close,
        ).pack(side="left")

        ctk.CTkButton(
            footer,
            text="Submit",
            width=120,
            fg_color="#244d7c",
            hover_color="#1f3f66",
            command=submit_changes,
        ).pack(side="right")

        render_plan_editor()

    set_active_nav("Degree Plan")
    clear_content_area()

    header = ctk.CTkFrame(content, fg_color="transparent")
    header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
    header.grid_columnconfigure(0, weight=1)

    title_block = ctk.CTkFrame(header, fg_color="transparent")
    title_block.grid(row=0, column=0, sticky="w")

    ctk.CTkLabel(
        title_block,
        text="Degree Plan",
        font=ctk.CTkFont(size=37, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", padx=26, pady=(24, 6))

    ctk.CTkLabel(
        title_block,
        text=f"{display_name}'s recommended semester-by-semester plan",
        font=ctk.CTkFont(size=15),
        text_color=("gray40", "gray70"),
    ).pack(anchor="w", padx=26, pady=(0, 16))

    ctk.CTkButton(
        header,
        text="Edit Degree Planner",
        width=170,
        height=40,
        fg_color="#244d7c",
        hover_color="#1f3f66",
        font=ctk.CTkFont(size=14, weight="bold"),
        command=open_edit_degree_plan_modal,
    ).grid(row=0, column=1, sticky="e", padx=(12, 26), pady=(28, 0))

    plan_container = ctk.CTkScrollableFrame(content, fg_color="transparent")
    plan_container.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 18))
    plan_container.grid_columnconfigure(0, weight=1)

    if not saved_plan:
        empty = make_section(plan_container, "Recommended Plan")
        empty.pack(fill="x", padx=8, pady=8)
        info_row(empty, "No recommended plan has been generated yet.")
        return

    for semester in saved_plan:
        semester_card = ctk.CTkFrame(
            plan_container,
            fg_color=("gray95", "gray20"),
            corner_radius=16,
            border_width=1,
            border_color=("gray80", "gray30"),
        )
        semester_card.pack(fill="x", padx=8, pady=8)

        header_row = ctk.CTkFrame(semester_card, fg_color="transparent")
        header_row.pack(fill="x", padx=16, pady=(14, 8))

        ctk.CTkLabel(
            header_row,
            text=semester.get("term", "Upcoming Term"),
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=("black", "white"),
        ).pack(side="left")

        ctk.CTkLabel(
            header_row,
            text=f"{semester.get('units', 0)} units",
            font=ctk.CTkFont(size=17),
            text_color=("gray45", "gray65"),
        ).pack(side="right")

        ctk.CTkFrame(
            semester_card,
            height=1,
            fg_color=("gray80", "gray30"),
        ).pack(fill="x", padx=14, pady=(0, 10))

        courses = semester.get("courses", []) or []
        if not courses:
            ctk.CTkLabel(
                semester_card,
                text="No courses listed for this term.",
                font=ctk.CTkFont(size=16),
                text_color=("gray45", "gray65"),
            ).pack(anchor="w", padx=18, pady=(0, 14))
            continue

        for course in courses:
            chip = ctk.CTkLabel(
                semester_card,
                text=get_display_course_text(course),
                font=ctk.CTkFont(size=17, weight="bold"),
                fg_color=("white", "gray18"),
                text_color=("black", "white"),
                corner_radius=12,
                anchor="w",
                padx=14,
                pady=12,
            )
            chip.pack(fill="x", padx=16, pady=(0, 10))


def show_progress_page():
    if not root.winfo_exists():
        return

    set_active_nav("Progress")
    clear_content_area()

    if not content.winfo_exists():
        return

    header = ctk.CTkFrame(content, fg_color="transparent")
    header.grid(row=0, column=0, sticky="ew", pady=(0, 20))

    ctk.CTkLabel(
        header,
        text="Progress",
        font=ctk.CTkFont(size=37, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", padx=26, pady=(24, 6))

    ctk.CTkLabel(
        header,
        text=f"{display_name}'s academic progress overview",
        font=ctk.CTkFont(size=19),
        text_color=("gray45", "gray65"),
    ).pack(anchor="w", padx=26)

    progress_wrapper = ctk.CTkScrollableFrame(content, fg_color="transparent")
    progress_wrapper.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))

    progress_section = create_progress_section(progress_wrapper, CURRENT_USERNAME)
    progress_section.pack(fill="both", expand=True, padx=16, pady=10)


def show_edit_courses_page():
    set_active_nav("Edit Courses")
    clear_content_area()

    header = ctk.CTkFrame(content, fg_color="transparent")
    header.grid(row=0, column=0, sticky="ew", pady=(0, 20))

    ctk.CTkLabel(
        header,
        text="Edit Courses",
        font=ctk.CTkFont(size=37, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", padx=26, pady=(8, 2))

    ctk.CTkLabel(
        header,
        text=f"{display_name}'s Manual Transcript Entry",
        font=ctk.CTkFont(size=19),
        text_color=("gray45", "gray65"),
    ).pack(anchor="w", padx=26)

    manual_wrapper = ctk.CTkFrame(content, fg_color="transparent")
    manual_wrapper.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 10))
    manual_wrapper.grid_rowconfigure(0, weight=1)
    manual_wrapper.grid_columnconfigure(0, weight=1)

    create_manual_entry_section(
        manual_wrapper,
        CURRENT_USERNAME,
        on_back=None,
        on_submit=show_dashboard_page,
    )


nav_items = [
    ("Dashboard", show_dashboard_page),
    ("Degree Plan", show_degree_plan_page),
    ("Progress", show_progress_page),
    ("Edit Courses", show_edit_courses_page),
    ("AI Tool", lambda: open_ai_advisor(root, CURRENT_USERNAME, USERS_CR_JSON_PATH)),
]

for index, (label, command) in enumerate(nav_items, start=1):
    btn = ctk.CTkButton(
        sidebar,
        text=label,
        command=command,
        anchor="w",
        width=200,
        height=48,
        corner_radius=12,
        font=ctk.CTkFont(size=15, weight="normal"),
        fg_color="transparent",
        hover_color=("gray90", "gray25"),
        text_color=("gray20", "gray85"),
        border_width=0,
    )
    btn.grid(row=index, column=0, padx=18, pady=6, sticky="ew")
    nav_buttons[label] = btn

logout_btn = ctk.CTkButton(
    sidebar,
    text="Logout",
    command=lambda: logout(root),
    anchor="w",
    width=200,
    height=44,
    corner_radius=12,
    fg_color="transparent",
    hover_color=("gray90", "gray25"),
    text_color=("gray25", "gray85"),
)
logout_btn.grid(row=8, column=0, padx=18, pady=20, sticky="ew")

requested_page = sys.argv[2] if len(sys.argv) > 2 else "dashboard"

if requested_page == "degree_plan":
    show_degree_plan_page()
elif requested_page == "progress":
    show_progress_page()
elif requested_page == "edit_courses":
    show_edit_courses_page()
elif requested_page == "ai_tool":
    show_dashboard_page()
    root.after(150, lambda: open_ai_advisor(root, CURRENT_USERNAME, USERS_CR_JSON_PATH))
else:
    show_dashboard_page()

root.mainloop()