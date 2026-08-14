import customtkinter as ctk
from tkinter import filedialog, messagebox
from tkinterdnd2 import DND_FILES
import re
import pdfplumber

from auth.user_manager import load_users, save_users
from transcript.req_checker import update_users_cr_for_user


PASSING_GRADES = {"C", "C+", "B-", "B", "B+", "A-", "A", "A+"}
TERM_HEADER = re.compile(r"\b(Fall|Spring|Summer|Winter)\s+(20\d{2})\b")

# Completed courses with real grade
COURSE_ENTRY_COMPLETED = re.compile(
    r'([A-Z]{2,5})\s+(\d{3}[A-Z]?)\s+'
    r'(.+?)\s+'
    r'(\d+\.\d{3})\s+(\d+\.\d{3})\s+'
    r'((?:A\+?|A-|B\+?|B-|C\+?|D\+?|D|F)|CR)\s+'
    r'(\d+\.\d{3})',
    re.DOTALL
)

# Current / in-progress course line:
CURRENT_LINE = re.compile(
    r'^([A-Z]{2,5})\s+(\d{3}[A-Z]?)\s+.*?\s+(\d+\.\d{3})\s+0\.000\s+0\.000(?:\s+0\.000)?$'
)

CSUSM_CUM_GPA = re.compile(r'CSUSM\s+Cum\s+GPA:\s*([0-9]+\.[0-9]+)')
OVERALL_TOTALS = re.compile(
    r'Overall\s+Totals\s+([0-9]+\.[0-9]+)\s+([0-9]+\.[0-9]+)\s+([0-9]+\.[0-9]+)\s+([0-9]+\.[0-9]+)'
)


def page_to_columns_text(page):
    words = page.extract_words(x_tolerance=2, y_tolerance=2, keep_blank_chars=False)
    if not words:
        return "", ""

    xs = [w["x0"] for w in words]
    split_x = (min(xs) + max(xs)) / 2.0

    left_words = [w for w in words if w["x0"] < split_x]
    right_words = [w for w in words if w["x0"] >= split_x]

    def words_to_lines(ws):
        ws = sorted(ws, key=lambda w: (round(w["top"], 1), w["x0"]))
        lines = []
        current_top = None
        current = []

        for w in ws:
            t = round(w["top"], 1)
            if current_top is None or abs(t - current_top) <= 1.5:
                current_top = t if current_top is None else current_top
                current.append(w)
            else:
                lines.append(current)
                current = [w]
                current_top = t

        if current:
            lines.append(current)

        out_lines = []
        for line_words in lines:
            line_words = sorted(line_words, key=lambda w: w["x0"])
            out_lines.append(" ".join(w["text"] for w in line_words))

        return "\n".join(out_lines)

    return words_to_lines(left_words), words_to_lines(right_words)


def build_term_positions(text):
    positions = []
    for m in TERM_HEADER.finditer(text):
        positions.append((m.start(), f"{m.group(1)} {m.group(2)}"))
    positions.sort(key=lambda x: x[0])
    return positions


def term_for_position(term_positions, pos):
    current = "Unknown Term"
    for start, term in term_positions:
        if start <= pos:
            current = term
        else:
            break
    return current


def extract_transcript_data(pdf_path: str):
    completed_rows = []
    current_rows = []

    seen_completed = set()
    seen_current = set()

    total_attempted_completed = 0.0
    total_attempted_current = 0.0
    full_text_all_pages = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            full_text_all_pages.append(page.extract_text() or "")

            left_text, right_text = page_to_columns_text(page)

            for col_text in (left_text, right_text):
                if not col_text.strip():
                    continue

                term_positions = build_term_positions(col_text)

                # Completed courses
                for m in COURSE_ENTRY_COMPLETED.finditer(col_text):
                    dept, num, _title, attempted, earned, grade, _points = m.groups()

                    # Include CR courses as completed
                    if grade not in PASSING_GRADES and grade != "CR":
                        continue

                    try:
                        earned_val = float(earned)
                    except ValueError:
                        continue

                    if earned_val <= 0:
                        continue

                    term = term_for_position(term_positions, m.start())
                    course_code = f"{dept}{num}"

                    key = (term, course_code, grade)
                    if key in seen_completed:
                        continue
                    seen_completed.add(key)

                    attempted_val = float(attempted)
                    total_attempted_completed += attempted_val
                    completed_rows.append((term, course_code, grade, attempted_val))

                # Current / in-progress courses
                for line in col_text.splitlines():
                    line = line.strip()
                    if not line:
                        continue

                    m = CURRENT_LINE.match(line)
                    if not m:
                        continue

                    dept, num, attempted = m.groups()
                    term = term_for_position(term_positions, col_text.find(line))
                    course_code = f"{dept}{num}"

                    # don't duplicate something already marked completed
                    if any(term == c_term and course_code == c_course for c_term, c_course, _, _ in completed_rows):
                        continue

                    key = (term, course_code)
                    if key in seen_current:
                        continue
                    seen_current.add(key)

                    attempted_val = float(attempted)
                    total_attempted_current += attempted_val
                    current_rows.append((term, course_code, attempted_val))

    full_text = "\n".join(full_text_all_pages)

    csusm_gpa = None
    m_gpa = CSUSM_CUM_GPA.search(full_text)
    if m_gpa:
        csusm_gpa = m_gpa.group(1)

    overall_attempted = None
    overall_earned = None
    totals = OVERALL_TOTALS.findall(full_text)
    if totals:
        overall_attempted, overall_earned, _, _ = totals[-1]

    return (
        completed_rows,
        current_rows,
        total_attempted_completed,
        total_attempted_current,
        csusm_gpa,
        overall_attempted,
        overall_earned
    )


class PDFInputPage(ctk.CTkFrame):
    def __init__(self, master, username: str, go_back_callback):
        super().__init__(master)
        self.pack(fill="both", expand=True)

        self.username = username
        self.go_back_callback = go_back_callback

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        title = ctk.CTkLabel(
            self,
            text="PDF Transcript Input",
            font=ctk.CTkFont(size=26, weight="bold")
        )
        title.grid(row=0, column=0, pady=(20, 10))

        subtitle = ctk.CTkLabel(
            self,
            text="Drag & drop your transcript PDF below, or click Browse.\n"
                 "This will extract completed and current courses and save them into users.json.",
            justify="center"
        )
        subtitle.grid(row=1, column=0, pady=(0, 15), padx=20)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.grid(row=2, column=0, pady=(0, 10))

        browse_btn = ctk.CTkButton(
            btn_row,
            text="Browse PDF",
            command=self.browse_pdf,
            width=140
        )
        browse_btn.pack(side="left", padx=8)

        back_btn = ctk.CTkButton(
            btn_row,
            text="Go Back",
            command=self.go_back_callback,
            width=170
        )
        back_btn.pack(side="left", padx=8)

        next_btn = ctk.CTkButton(
            btn_row,
            text="Next",
            command=self.master.show_main_dashboard,
            width=120
        )
        next_btn.pack(side="left", padx=8)

        self.drop_zone = ctk.CTkLabel(
            self,
            text="⬇ Drop PDF Here ⬇",
            height=90,
            corner_radius=14
        )
        self.drop_zone.grid(row=3, column=0, padx=30, pady=10, sticky="ew")

        try:
            self.drop_zone.drop_target_register(DND_FILES)
            self.drop_zone.dnd_bind("<<Drop>>", self.on_drop)
        except Exception:
            self.drop_zone.configure(text="(Drag & Drop not available)\nUse Browse PDF")

        self.output = ctk.CTkTextbox(self, height=320)
        self.output.grid(row=4, column=0, padx=30, pady=(10, 20), sticky="nsew")

    def log(self, msg: str):
        self.output.insert("end", msg + "\n")
        self.output.see("end")

    def browse_pdf(self):
        path = filedialog.askopenfilename(filetypes=[("PDF Files", "*.pdf")])
        if path:
            self.process_pdf(path)

    def on_drop(self, event):
        files = self.master.tk.splitlist(event.data)
        if files:
            self.process_pdf(files[0])

    def process_pdf(self, pdf_path: str):
        self.output.delete("1.0", "end")
        self.log(f"Reading: {pdf_path}\n")

        try:
            (
                completed_rows,
                current_rows,
                total_attempted_completed,
                total_attempted_current,
                csusm_gpa,
                overall_attempted,
                overall_earned
            ) = extract_transcript_data(pdf_path)
        except Exception as e:
            messagebox.showerror("Error reading PDF", str(e))
            return

        if not completed_rows and not current_rows:
            self.log("No transcript courses found.")
            return

        def term_key(term_str: str):
            season_order = {"Spring": 1, "Summer": 2, "Fall": 3, "Winter": 4}
            parts = term_str.split()
            if len(parts) == 2 and parts[0] in season_order:
                return (int(parts[1]), season_order[parts[0]])
            return (9999, 9)

        completed_rows.sort(key=lambda r: (term_key(r[0]), r[1]))
        current_rows.sort(key=lambda r: (term_key(r[0]), r[1]))

        if completed_rows:
            self.log(f"Completed courses found: {len(completed_rows)}\n")
            for term, course_code, grade, _attempted in completed_rows:
                self.log(f"{term}  {course_code}  {grade}")

        if current_rows:
            self.log(f"\nCurrent courses found: {len(current_rows)}\n")
            for term, course_code, attempted in current_rows:
                self.log(f"{term}  {course_code}  CURRENT  units={attempted:.3f}")

        self.log("\n--- Totals ---")
        self.log(f"Completed attempted units: {total_attempted_completed:.3f}")
        self.log(f"Current attempted units: {total_attempted_current:.3f}")

        if overall_attempted and overall_earned:
            self.log(f"Overall Totals: Attempted {overall_attempted}, Earned {overall_earned}")

        if csusm_gpa:
            self.log(f"CSUSM Cumulative GPA: {csusm_gpa}")

        users = load_users()

        if self.username not in users:
            users[self.username] = {"password": ""}

        users[self.username]["filled_out_form"] = True
        users[self.username]["transcript"] = {
            "courses": [
                {
                    "term": term,
                    "course": course,
                    "grade": grade,
                    "attempted_units": float(attempted),
                }
                for (term, course, grade, attempted) in completed_rows
            ],
            "current": [
                {
                    "term": term,
                    "course": course,
                    "grade": None,
                    "attempted_units": float(attempted),
                    "status": "CURRENT"
                }
                for (term, course, attempted) in current_rows
            ],
            "sum_attempted_units_completed_c_or_better": float(total_attempted_completed),
            "csusm_cum_gpa": csusm_gpa,
            "overall_totals_attempted": overall_attempted,
            "overall_totals_earned": overall_earned
        }
        users[self.username]["filled_out_form"] = True

        save_users(users)
        
        try:
            cr_record = update_users_cr_for_user(self.username)
            missing = cr_record.get("missing", {}).get("flat_courses", [])
            self.log("\n✅ Saved transcript data into users.json for this account.")
            self.log(f"✅ Updated users_CR.json")
            self.log(f"Missing required courses: {', '.join(missing) if missing else 'None'}")
        except Exception as e:
            self.log("\n✅ Saved transcript data into users.json for this account.")
            self.log(f"⚠ Failed to update users_CR.json: {e}")

        self.log("\n✅ Saved transcript data into users.json for this account.")