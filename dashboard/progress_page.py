import sys
import json
import subprocess
import os
from pathlib import Path
from collections import defaultdict
import customtkinter as ctk
from tkinter import filedialog
from PIL import Image
from profile_page import ProfilePage
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BASE_DIR = Path(__file__).resolve().parents[1]
USERS_JSON_PATH = BASE_DIR / "data" / "users.json"
USERS_CR_JSON_PATH = BASE_DIR / "data" / "users_CR.json"
#CURRENT_USERNAME = sys.argv[1] if len(sys.argv) > 1 else None
PROFILE_DIR = BASE_DIR / "dashboard" / "profile_pics"

TERM_ORDER = {"Winter": 0, "Spring": 1, "Summer": 2, "Fall": 3}


def show_profile_page(current_root, username):
    for widget in current_root.winfo_children():
        widget.destroy()

    try:
        profile_frame = ProfilePage(
            current_root,
            username,
            go_back_callback=lambda: rebuild_dashboard(current_root, username),
        )
        profile_frame.pack(fill="both", expand=True)
    except Exception as e:
        error_label = ctk.CTkLabel(
            current_root,
            text=f"Error loading profile page: {str(e)}",
            font=ctk.CTkFont(size=14),
            text_color="red",
        )
        error_label.pack(expand=True)


def rebuild_dashboard(current_root, username):
    from dashboard.main_dashboard import show_dashboard_page
    show_dashboard_page()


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
    user = users_data.get(username, {})
    profile = user.get("profile", {})
    theme_preference = profile.get("theme_preference", "dark")
    ctk.set_appearance_mode(theme_preference)
    return theme_preference


def get_display_name(username: str, users_data: dict):
    user = users_data.get(username, {})
    profile = user.get("profile", {})
    for name in [profile.get("name"), profile.get("full_name"), user.get("name"), user.get("full_name"), username]:
        if name:
            return str(name)
    return "Student"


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


def clear_frame(frame):
    for widget in frame.winfo_children():
        widget.destroy()


def open_manual_entry(username):
    if not username:
        return
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script_path = os.path.join(project_root, "transcript", "manual_entry_page.py")
    subprocess.Popen([sys.executable, script_path, username])
    root.destroy()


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
        font=ctk.CTkFont(size=18, weight="bold"),
        text_color=("#e8eef7" if accent else ("black", "white")),
    ).pack(anchor="w", padx=18, pady=(18, 6))

    ctk.CTkLabel(
        frame,
        text=value,
        font=ctk.CTkFont(size=31, weight="bold"),
        text_color=("white" if accent else ("black", "white")),
    ).pack(anchor="w", padx=18)

    ctk.CTkLabel(
        frame,
        text=subtitle,
        font=ctk.CTkFont(size=14),
        text_color=("#d7e4f7" if accent else ("gray40", "gray70")),
    ).pack(anchor="w", padx=18, pady=(4, 18))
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
        font=ctk.CTkFont(size=18, weight="bold"),
        text_color=("black", "white"),
    ).pack(anchor="w", padx=18, pady=(16, 12))
    return section


def list_row(master, left_text, right_text="", muted=False):
    row = ctk.CTkFrame(master, fg_color="transparent")
    row.pack(fill="x", padx=14, pady=4)
    ctk.CTkLabel(
        row,
        text=left_text,
        font=ctk.CTkFont(size=16),
        text_color=(("gray45", "gray65") if muted else ("gray20", "gray85")),
        anchor="w",
    ).pack(side="left", fill="x", expand=True)
    if right_text:
        ctk.CTkLabel(
            row,
            text=right_text,
            font=ctk.CTkFont(size=16),
            text_color=("gray45", "gray65"),
        ).pack(side="right")


def render_completed_courses(scrollable, username, users_data):
    clear_frame(scrollable)
    terms_sorted, grouped = get_completed_courses_grouped(username, users_data)
    if not terms_sorted:
        list_row(scrollable, "No completed courses yet.", muted=True)
        return
    for term in terms_sorted:
        ctk.CTkLabel(
            scrollable,
            text=term,
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=("black", "white"),
        ).pack(anchor="w", padx=14, pady=(10, 4))
        for course in grouped[term]:
            code = course.get("course", "UNKNOWN")
            grade = course.get("grade", "")
            units = course.get("attempted_units", "")
            right = f"{grade} • {units}" if grade and units != "" else (grade or str(units) if units != "" else "")
            list_row(scrollable, f"•  {code}", right)


def render_remaining_courses(scrollable, username, users_cr_data):
    clear_frame(scrollable)
    remaining = get_remaining_courses(username, users_cr_data)
    if not remaining:
        list_row(scrollable, "No remaining courses.", muted=True)
        return
    for course in sorted(remaining):
        list_row(scrollable, f"•  {course}")


def render_current_units(scrollable, username, users_data):
    clear_frame(scrollable)
    terms_sorted, grouped = get_current_courses_grouped(username, users_data)
    if not terms_sorted:
        list_row(scrollable, "No in progress courses.", muted=True)
        return
    total_current_units = 0
    for term in terms_sorted:
        courses = grouped[term]
        term_units = sum(c.get("attempted_units", 0) for c in courses)
        total_current_units += term_units
        ctk.CTkLabel(
            scrollable,
            text=f"{term} • {term_units} units",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=("black", "white"),
        ).pack(anchor="w", padx=14, pady=(10, 4))
        for course in courses:
            code = course.get("course", "UNKNOWN")
            units = course.get("attempted_units", 0)
            list_row(scrollable, f"•  {code}", f"{units} units")
    ctk.CTkFrame(scrollable, height=1, fg_color=("gray80", "gray30")).pack(fill="x", padx=14, pady=10)
    list_row(scrollable, "Current Units Total", f"{total_current_units}")


def render_pie_chart(frame, completed_units, current_units, remaining_units):
    clear_frame(frame)
    sizes = [completed_units, current_units, remaining_units]
    labels = ["Completed", "In Progress", "Remaining"]
    colors = ["#244d7c", "#4c7f76", "#c28a3d"]

    filtered = [(l, s, c) for l, s, c in zip(labels, sizes, colors) if s > 0]
    if not filtered:
        ctk.CTkLabel(
            frame,
            text="No progress data available yet.",
            font=ctk.CTkFont(size=13),
            text_color=("gray45", "gray65"),
        ).pack(expand=True)
        return

    labels, sizes, colors = zip(*filtered)

    fig, ax = plt.subplots(figsize=(4.8, 3.8), dpi=100)
    fig.patch.set_facecolor("#2b2b2b")
    ax.set_facecolor("#2b2b2b")

    wedges, texts, autotexts = ax.pie(
        sizes,
        autopct="%1.0f%%",
        startangle=90,
        colors=colors,
        wedgeprops={"linewidth": 0.8, "edgecolor": "#2b2b2b"},
        textprops={"color": "white", "fontsize": 12, "weight": "bold"},
    )
    ax.axis("equal")

    canvas = FigureCanvasTkAgg(fig, master=frame)
    canvas.draw()
    canvas.get_tk_widget().pack(side="left", fill="both", expand=True, padx=(10, 0), pady=(0, 10))

    legend = ctk.CTkFrame(frame, fg_color="transparent")
    legend.pack(side="right", fill="y", padx=(0, 18), pady=(10, 10))

    for label, size, color in zip(labels, sizes, colors):
        item = ctk.CTkFrame(legend, fg_color="transparent")
        item.pack(anchor="w", pady=10)
        dot = ctk.CTkLabel(item, text="●", text_color=color, font=ctk.CTkFont(size=14))
        dot.pack(side="left", padx=(0, 8))
        txt = ctk.CTkFrame(item, fg_color="transparent")
        txt.pack(side="left")
        ctk.CTkLabel(txt, text=label, font=ctk.CTkFont(size=14, weight="bold"), text_color=("black", "white")).pack(anchor="w")
        ctk.CTkLabel(txt, text=f"{size} units", font=ctk.CTkFont(size=12), text_color=("gray45", "gray65")).pack(anchor="w")

    plt.close(fig)


def save_profile_pic(file_path):
    PROFILE_DIR.mkdir(exist_ok=True)
    img = Image.open(file_path).resize((72, 72))
    save_path = PROFILE_DIR / f"{username}.png"
    img.save(save_path)

    users = load_users()
    if username in users:
        relative_path = Path("profile_pics") / f"{username}.png"
        users[username]["profile_pic"] = str(relative_path)

    with open(USERS_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=4)
    return save_path


def upload_profile_pic(event=None):
    file_path = filedialog.askopenfilename(filetypes=[("Image Files", "*.png *.jpg *.jpeg")])
    if file_path:
        save_path = save_profile_pic(file_path)
        img = Image.open(save_path)
        photo = ctk.CTkImage(light_image=img, dark_image=img, size=(72, 72))
        profile_circle.configure(image=photo)
        profile_circle.image = photo


def logout(root_window):
    dialog = ctk.CTkToplevel(root_window)
    dialog.title("Log Out")
    dialog.geometry("300x150")
    dialog.resizable(False, False)
    dialog.grab_set()

    dialog.update_idletasks()
    x = root_window.winfo_rootx() + (root_window.winfo_width() // 2) - 150
    y = root_window.winfo_rooty() + (root_window.winfo_height() // 2) - 75
    dialog.geometry(f"+{x}+{y}")

    ctk.CTkLabel(dialog, text="Are you sure you want to log out?", font=ctk.CTkFont(size=14), text_color=("black", "white")).pack(pady=30)
    button_frame = ctk.CTkFrame(dialog, fg_color="transparent")
    button_frame.pack(pady=10)
    result = [False]

    def on_yes():
        result[0] = True
        dialog.destroy()

    def on_no():
        dialog.destroy()

    ctk.CTkButton(button_frame, text="No", width=80, command=on_no, fg_color=("gray70", "gray30"), hover_color=("gray60", "gray40"), text_color=("black", "white")).pack(side="left", padx=10)
    ctk.CTkButton(button_frame, text="Yes", width=80, command=on_yes, fg_color="#8B0000", hover_color="#5C0000", text_color="#ffffff").pack(side="left", padx=10)
    dialog.wait_window()

    if result[0]:
        try:
            root_window.destroy()
            main_script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
            subprocess.Popen([sys.executable, main_script])
            root_window.quit()
        except Exception:
            root_window.destroy()

def create_progress_section(parent, username):

    root = parent
    
    #root.title("CIS Degree Plan")
    #root.geometry("1400x840")
    #root.minsize(1260, 780)
    #root.grid_columnconfigure(0, weight=0)
    #root.grid_columnconfigure(1, weight=1)
    #root.grid_rowconfigure(0, weight=1)
    

    try:
        users_data = load_users()
    except Exception:
        users_data = {}

    if username and username in users_data:
        load_user_theme_preference(username, users_data)

    try:
        users_cr_data = load_course_requirements()
    except Exception:
        users_cr_data = {}

    past_units, current_units, remaining_units, total_required = calculate_credit_breakdown(username, users_data) if username else (0, 0, 120, 120)
    completed_terms, completed_grouped = get_completed_courses_grouped(username, users_data) if username else ([], {})
    current_terms, current_grouped = get_current_courses_grouped(username, users_data) if username else ([], {})
    remaining_courses = get_remaining_courses(username, users_cr_data) if username else []
    display_name = get_display_name(username, users_data) if username else "Student"
    completed_course_count = sum(len(completed_grouped[t]) for t in completed_terms)
    current_course_count = sum(len(current_grouped[t]) for t in current_terms)
    remaining_course_count = len(remaining_courses)
    progress_value = 0 if total_required == 0 else min(1, (past_units + current_units) / total_required)
    progress_percent = int(progress_value * 100)

   

    content = ctk.CTkFrame(root, fg_color="transparent")
    content.grid(row=0, column=1, sticky="nsew", padx=28, pady=24)
    content.grid_columnconfigure(0, weight=1)
    content.grid_rowconfigure(1, weight=1)

    cards_row = ctk.CTkFrame(content, fg_color="transparent")
    cards_row.grid(row=0, column=0, sticky="ew", pady=(0, 22))
    for i in range(3):
        cards_row.grid_columnconfigure(i, weight=1)

    card(cards_row, "Completed Units", str(float(past_units) if isinstance(past_units, int) else past_units), f"{completed_course_count} course(s)").grid(row=0, column=0, sticky="nsew", padx=(0, 10))
    card(cards_row, "Remaining Units", str(float(remaining_units) if isinstance(remaining_units, int) else remaining_units), f"{remaining_course_count} course(s)").grid(row=0, column=1, sticky="nsew", padx=10)
    card(cards_row, "Overall Progress", f"{progress_percent}%", f"{past_units + current_units} of {total_required} units", accent=True).grid(row=0, column=2, sticky="nsew", padx=(10, 0))

    main_area = ctk.CTkFrame(content, fg_color="transparent")
    main_area.grid(row=1, column=0, sticky="nsew")
    main_area.grid_columnconfigure(0, weight=1)
    main_area.grid_columnconfigure(1, weight=0)
    main_area.grid_rowconfigure(0, weight=1)

    left_side = ctk.CTkFrame(main_area, fg_color="transparent")
    left_side.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
    left_side.grid_columnconfigure(0, weight=1)
    left_side.grid_rowconfigure(0, weight=3)
    left_side.grid_rowconfigure(1, weight=2)

    right_side = ctk.CTkFrame(main_area, fg_color="transparent", width=390)
    right_side.grid(row=0, column=1, sticky="nsew")
    right_side.grid_propagate(False)
    right_side.grid_columnconfigure(0, weight=1)
    right_side.grid_rowconfigure(0, weight=1)
    right_side.grid_rowconfigure(1, weight=1)

    chart_section = make_section(left_side, "Course Distribution")
    chart_section.grid(row=0, column=0, sticky="nsew", pady=(0, 18))
    chart_body = ctk.CTkFrame(chart_section, fg_color="transparent")
    chart_body.pack(fill="both", expand=True, padx=6, pady=(0, 10))
    render_pie_chart(chart_body, past_units, current_units, remaining_units)

    current_section = make_section(left_side, "Current (In Progress) Units")
    current_section.grid(row=1, column=0, sticky="nsew")
    current_scroll = ctk.CTkScrollableFrame(current_section, fg_color=("gray98", "gray25"), corner_radius=12, border_width=1, border_color=("gray80", "gray30"), scrollbar_button_color=("gray60", "gray60"), scrollbar_button_hover_color=("gray50", "gray50"))
    current_scroll.pack(fill="both", expand=True, padx=18, pady=(0, 18))
    render_current_units(current_scroll, username, users_data)

    completed_section = make_section(right_side, "Completed Courses")
    completed_section.grid(row=0, column=0, sticky="nsew", pady=(0, 12))
    completed_scroll = ctk.CTkScrollableFrame(completed_section, fg_color=("gray98", "gray25"), corner_radius=12, border_width=1, border_color=("gray80", "gray30"), scrollbar_button_color=("gray60", "gray60"), scrollbar_button_hover_color=("gray50", "gray50"))
    completed_scroll.pack(fill="both", expand=True, padx=18, pady=(0, 18))
    render_completed_courses(completed_scroll, username, users_data)

    remaining_section = make_section(right_side, "Remaining Courses")
    remaining_section.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
    remaining_scroll = ctk.CTkScrollableFrame(remaining_section, fg_color=("gray98", "gray25"), corner_radius=12, border_width=1, border_color=("gray80", "gray30"), scrollbar_button_color=("gray60", "gray60"), scrollbar_button_hover_color=("gray50", "gray50"))
    remaining_scroll.pack(fill="both", expand=True, padx=18, pady=(0, 18))
    render_remaining_courses(remaining_scroll, username, users_cr_data)

    #root.mainloop()

    return content
