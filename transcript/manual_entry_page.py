import subprocess
import sys
import os
import json
import datetime
import re
import customtkinter as ctk
from tkinter import messagebox

script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(script_dir)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from auth.user_manager import load_users, save_users
from transcript.req_checker import update_users_cr_for_user


COURSE_CODE_SPLIT = re.compile(r"^([A-Z]{2,6})(\d{3}[A-Z]?)$")


class ManualTranscriptEntry(ctk.CTkFrame):
    def __init__(self, master, username: str, on_back=None, on_submit=None, embedded_mode=False):
        super().__init__(master, fg_color="transparent")
        self.pack(fill="both", expand=True)

        self.username = username
        self.on_back = on_back
        self.on_submit = on_submit
        self.embedded_mode = embedded_mode

        self.term_seasons = ["Spring", "Summer", "Fall", "Winter"]
        current_year = datetime.datetime.now().year
        self.term_years = [str(y) for y in range(current_year, 2015, -1)]

        self.columns = [
            {"key": "subject",     "title": "Course",      "width": 140, "weight": 0},
            {"key": "number",      "title": "No.",         "width": 95,  "weight": 0},
            {"key": "description", "title": "Description", "width": 360, "weight": 1},
            {"key": "attempted",   "title": "Attempted",   "width": 110, "weight": 0},
            {"key": "grade",       "title": "Grade",       "width": 95,  "weight": 0},
            {"key": "actions",     "title": "Action",      "width": 90,  "weight": 0},
        ]

        self.course_index = {}
        self.subject_to_numbers = {}
        self.subjects = []
        self._load_catalog()

        self.term_sections = []
        self.summary_wrap = None
        self.summary_frame = None
        self._summary_entries = {}

        self._build_layout()
        self.load_existing_transcript()

    def _build_layout(self):
        page_wrap = ctk.CTkFrame(self, fg_color="transparent")
        page_wrap.pack(fill="both", expand=True)
        page_wrap.grid_rowconfigure(1, weight=1)
        page_wrap.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(page_wrap, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        top.grid_columnconfigure(0, weight=1)

        if self.embedded_mode:
            button_group = ctk.CTkFrame(top, fg_color="transparent")
            button_group.grid(row=0, column=1, sticky="e")
            ctk.CTkButton(
                button_group,
                text="Submit",
                width=120,
                height=40,
                command=self.submit_transcript
            ).pack(side="left")
        else:
            ctk.CTkLabel(
                top,
                text="Manual Transcript Entry",
                font=ctk.CTkFont(size=24, weight="bold")
            ).grid(row=0, column=0, sticky="w")

            button_group = ctk.CTkFrame(top, fg_color="transparent")
            button_group.grid(row=0, column=1, sticky="e")

            if self.on_back:
                ctk.CTkButton(
                    button_group,
                    text="Back",
                    width=120,
                    height=40,
                    command=self.on_back
                ).pack(side="left", padx=(0, 10))

            ctk.CTkButton(
                button_group,
                text="Submit",
                width=120,
                height=40,
                command=self.submit_transcript
            ).pack(side="left")

        main_card = ctk.CTkFrame(page_wrap, corner_radius=18)
        main_card.grid(row=1, column=0, sticky="nsew")
        main_card.grid_rowconfigure(1, weight=1)
        main_card.grid_columnconfigure(0, weight=1)

        add_term_bar = ctk.CTkFrame(main_card, fg_color="transparent")
        add_term_bar.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))

        ctk.CTkButton(
            add_term_bar,
            text="+ Add Another Term",
            command=self.add_term_section
        ).pack(side="left")

        ctk.CTkLabel(
            add_term_bar,
            text="(Choose Season + Year for each term)",
            text_color="#bbbbbb"
        ).pack(side="left", padx=(10, 0))

        self.terms_scroll = ctk.CTkScrollableFrame(main_card, fg_color="transparent")
        self.terms_scroll.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))

    def load_existing_transcript(self):
        users = load_users()
        transcript = users.get(self.username, {}).get("transcript", {}) or {}
        existing_courses = transcript.get("courses", []) or []
        manual_summary = transcript.get("manual_summary", {}) or {}

        for s in self.term_sections:
            try:
                s["card"].destroy()
            except Exception:
                pass
        self.term_sections = []

        if self.summary_wrap is not None:
            try:
                self.summary_wrap.destroy()
            except Exception:
                pass
            self.summary_wrap = None

        by_term = {}
        for c in existing_courses:
            term = (c.get("term") or "Unknown Term").strip() or "Unknown Term"
            by_term.setdefault(term, []).append(c)

        self._build_summary_section(transcript, manual_summary)

        if not by_term:
            self.add_term_section()
        else:
            terms_sorted = sorted(by_term.keys(), key=self._term_sort_key)

            for term in terms_sorted:
                season, year = self._split_term_to_dropdowns(term)
                section = self.add_term_section(
                    return_section=True,
                    default_season=season,
                    default_year=year
                )

                needed = max(5, len(by_term[term]))
                while len(section["rows"]) < needed:
                    self.add_row(section)

                for idx, course_obj in enumerate(by_term[term]):
                    if idx >= len(section["rows"]):
                        break
                    self._fill_row_from_course(section["rows"][idx], course_obj)

                self._refresh_scroll_region(section)

        self._update_term_remove_buttons()

    def _build_summary_section(self, transcript, manual_summary):
        self.summary_wrap = ctk.CTkFrame(self.terms_scroll, corner_radius=16)
        self.summary_wrap.pack(fill="x", padx=4, pady=(10, 16))

        ctk.CTkLabel(
            self.summary_wrap,
            text="Transcript Summary",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", padx=16, pady=(14, 8))

        self.summary_frame = ctk.CTkFrame(self.summary_wrap, fg_color="transparent")
        self.summary_frame.pack(fill="x", padx=16, pady=(0, 14))

        summary_values = {
            "sum_attempted_units_completed_c_or_better":
                manual_summary.get(
                    "sum_attempted_units_completed_c_or_better",
                    transcript.get("sum_attempted_units_completed_c_or_better", "")
                ),
            "csusm_cum_gpa":
                manual_summary.get(
                    "csusm_cum_gpa",
                    manual_summary.get("csusm_gpa", transcript.get("csusm_cum_gpa", ""))
                ),
            "overall_totals_attempted":
                manual_summary.get(
                    "overall_totals_attempted",
                    transcript.get("overall_totals_attempted", "")
                ),
            "overall_totals_earned":
                manual_summary.get(
                    "overall_totals_earned",
                    transcript.get("overall_totals_earned", "")
                ),
        }

        self._summary_entries = {}
        summary_fields = [
            ("Units Completed (C or Better)", "sum_attempted_units_completed_c_or_better"),
            ("CSUSM Cumulative GPA", "csusm_cum_gpa"),
            ("Overall Totals Attempted", "overall_totals_attempted"),
            ("Overall Totals Earned", "overall_totals_earned"),
        ]

        for i in range(4):
            self.summary_frame.grid_columnconfigure(i, weight=1)

        for idx, (label_text, key) in enumerate(summary_fields):
            row = idx // 2
            col = (idx % 2) * 2

            label = ctk.CTkLabel(self.summary_frame, text=label_text)
            entry = ctk.CTkEntry(self.summary_frame, placeholder_text="")
            self._summary_entries[key] = entry

            label.grid(row=row, column=col, padx=(0, 8), pady=8, sticky="w")
            entry.grid(row=row, column=col + 1, padx=(0, 18), pady=8, sticky="ew")

            value = summary_values.get(key, "")
            if value is not None and str(value).strip() != "":
                entry.insert(0, str(value))

    def _term_sort_key(self, term_str: str):
        season_order = {"Winter": 0, "Spring": 1, "Summer": 2, "Fall": 3}
        season, year = self._split_term_to_dropdowns(term_str)
        try:
            y = int(year)
        except Exception:
            y = 0
        return (y, season_order.get(season, 99), term_str)

    def _split_term_to_dropdowns(self, term_str: str):
        parts = term_str.strip().split()
        if len(parts) >= 2:
            season = parts[0].capitalize()
            year = parts[1]
            if season in self.term_seasons and year.isdigit() and year in self.term_years:
                return season, year
        return "Spring", self.term_years[0]

    def _fill_row_from_course(self, row_widgets: dict, course_obj: dict):
        course_code = (course_obj.get("course") or "").strip().upper().replace(" ", "")
        grade = (course_obj.get("grade") or "").strip().upper()
        attempted_units = course_obj.get("attempted_units", "")
        description = (course_obj.get("description") or "").strip()

        subject = None
        number = None
        m = COURSE_CODE_SPLIT.match(course_code)
        if m:
            subject, number = m.group(1), m.group(2)

        if subject and subject in self.subject_to_numbers:
            current_subject_values = ["Select"] + (self.subjects[:] if self.subjects else []) + ["Other"]
            if subject not in current_subject_values:
                current_subject_values.insert(-1, subject)
                row_widgets["subject"].configure(values=current_subject_values)

            if row_widgets.get("subject_mode") != "menu":
                self._set_subject_menu_mode(row_widgets, selected=subject)
            else:
                row_widgets["subject"].set(subject)

            self._subject_changed(row_widgets, subject)

            if number and number in self.subject_to_numbers.get(subject, []):
                if row_widgets.get("number_mode") != "menu":
                    current_numbers = ["Select"] + self.subject_to_numbers.get(subject, []) + ["Other"]
                    self._set_number_menu_mode(row_widgets, values=current_numbers, selected=number)
                else:
                    row_widgets["number"].set(number)
                self._number_changed(row_widgets, number)
            else:
                self._set_number_entry_mode(row_widgets, text=number or "")
                row_widgets["description"].delete(0, "end")
                if description:
                    row_widgets["description"].insert(0, description)

        elif subject:
            self._set_subject_entry_mode(row_widgets, text=subject)

            if number:
                row_widgets["number"].delete(0, "end")
                row_widgets["number"].insert(0, number)

            row_widgets["description"].delete(0, "end")
            if description:
                row_widgets["description"].insert(0, description)

        else:
            if row_widgets.get("subject_mode") != "menu":
                self._set_subject_menu_mode(row_widgets, selected="Select")
            else:
                row_widgets["subject"].set("Select")
            self._set_number_menu_mode(row_widgets, values=["Select"], selected="Select")
            row_widgets["description"].delete(0, "end")
            if description:
                row_widgets["description"].insert(0, description)

        if attempted_units is not None and attempted_units != "":
            try:
                attempted_val = float(attempted_units)
            except Exception:
                attempted_val = attempted_units
            row_widgets["attempted"].delete(0, "end")
            row_widgets["attempted"].insert(0, str(attempted_val))

        if grade:
            row_widgets["grade"].delete(0, "end")
            row_widgets["grade"].insert(0, grade)

    def add_term_section(self, return_section: bool = False, default_season: str = "Spring", default_year: str = None):
        if default_year is None:
            default_year = self.term_years[0]

        section = {"rows": []}

        card = ctk.CTkFrame(self.terms_scroll, corner_radius=16)
        if self.summary_wrap is not None and self.summary_wrap.winfo_exists():
            card.pack(fill="x", expand=False, pady=10, padx=4, before=self.summary_wrap)
        else:
            card.pack(fill="x", expand=False, pady=10, padx=4)

        section["card"] = card

        header_bar = ctk.CTkFrame(card, fg_color="transparent")
        header_bar.pack(fill="x", padx=16, pady=(14, 10))

        left = ctk.CTkFrame(header_bar, fg_color="transparent")
        left.pack(side="left")

        ctk.CTkLabel(
            left,
            text="Term",
            font=ctk.CTkFont(size=15, weight="bold")
        ).pack(side="left", padx=(0, 10))

        season_menu = ctk.CTkOptionMenu(left, values=self.term_seasons, width=120)
        season_menu.set(default_season if default_season in self.term_seasons else "Spring")
        season_menu.pack(side="left", padx=(0, 8))
        section["season_menu"] = season_menu

        year_menu = ctk.CTkOptionMenu(left, values=self.term_years, width=95)
        year_menu.set(default_year if default_year in self.term_years else self.term_years[0])
        year_menu.pack(side="left")
        section["year_menu"] = year_menu

        remove_btn = ctk.CTkButton(
            header_bar,
            text="Remove Term",
            width=130,
            command=lambda s=section: self.remove_term_section(s)
        )
        remove_btn.pack(side="right")
        section["remove_btn"] = remove_btn

        controls = ctk.CTkFrame(card, fg_color="transparent")
        controls.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkButton(
            controls,
            text="+ Add Course Row",
            command=lambda s=section: self.add_row(s),
            width=150
        ).pack(side="left")

        table_wrap = ctk.CTkFrame(card, fg_color="transparent")
        table_wrap.pack(fill="x", padx=16, pady=(0, 14))

        body = ctk.CTkScrollableFrame(table_wrap, height=230)
        body.grid(row=0, column=0, sticky="ew")
        section["body"] = body

        table_wrap.grid_columnconfigure(0, weight=1)

        for i, col in enumerate(self.columns):
            body.grid_columnconfigure(i, minsize=col["width"], weight=col["weight"])

        for i, col in enumerate(self.columns):
            cell = ctk.CTkFrame(body, fg_color="transparent")
            cell.grid(row=0, column=i, padx=6, pady=(0, 8), sticky="ew")
            ctk.CTkLabel(
                cell,
                text=col["title"],
                font=ctk.CTkFont(size=14, weight="bold")
            ).pack(anchor="w", padx=4)

        for _ in range(5):
            self.add_row(section)

        self.after(80, lambda s=section: self._refresh_scroll_region(s))

        self.term_sections.append(section)
        self._update_term_remove_buttons()

        if return_section:
            return section
        return None

    def remove_term_section(self, section):
        if section not in self.term_sections:
            return
        if len(self.term_sections) <= 1:
            messagebox.showwarning("Cannot Remove", "You must have at least one term.")
            return
        section["card"].destroy()
        self.term_sections.remove(section)
        self._update_term_remove_buttons()

    def _update_term_remove_buttons(self):
        if len(self.term_sections) == 1:
            self.term_sections[0]["remove_btn"].configure(state="disabled")
        elif len(self.term_sections) > 1:
            for s in self.term_sections:
                s["remove_btn"].configure(state="normal")

    def _refresh_scroll_region(self, section):
        try:
            section["body"].update_idletasks()
            canvas = section["body"]._parent_canvas
            canvas.configure(scrollregion=canvas.bbox("all"))
        except Exception:
            pass

    def _load_catalog(self):
        try:
            data_dir = os.path.join(project_root, "data")
            candidates = [
                "Course Requirement.json",
                "CourseRequirement.json",
                "Course_Requirement.json",
            ]

            json_path = None
            for name in candidates:
                p = os.path.join(data_dir, name)
                if os.path.exists(p):
                    json_path = p
                    break

            if not json_path:
                print("Could not find course JSON in:", data_dir)
                return

            with open(json_path, "r", encoding="utf-8") as f:
                catalog = json.load(f)

            self._build_index(catalog)

        except Exception as e:
            print("ERROR loading course JSON:", e)
            self.course_index = {}
            self.subject_to_numbers = {}
            self.subjects = []

    def _build_index(self, catalog):
        courses = []

        def visit(node):
            if isinstance(node, dict):
                if "course_id" in node and "course_name" in node:
                    courses.append(node)
                if "options" in node and isinstance(node.get("options"), list):
                    for opt in node["options"]:
                        visit(opt)
                for v in node.values():
                    visit(v)
            elif isinstance(node, list):
                for item in node:
                    visit(item)

        visit(catalog)

        self.course_index = {}
        self.subject_to_numbers = {}

        for c in courses:
            cid = (c.get("course_id") or "").strip()
            if " " not in cid:
                continue

            subject, number = cid.split(None, 1)
            self.course_index[(subject.strip(), number.strip())] = c
            self.subject_to_numbers.setdefault(subject.strip(), set()).add(number.strip())

        self.subjects = sorted(self.subject_to_numbers.keys())
        for s in self.subject_to_numbers:
            self.subject_to_numbers[s] = sorted(list(self.subject_to_numbers[s]), key=lambda x: (len(x), x))

    def _format_units(self, units):
        try:
            return f"{float(units):.3f}"
        except Exception:
            return ""

    def _clear_auto_fields(self, row_widgets):
        row_widgets["description"].delete(0, "end")
        row_widgets["attempted"].delete(0, "end")

    def _get_widget_width(self, key):
        for col in self.columns:
            if col["key"] == key:
                return col["width"]
        return 120

    def _grid_row_widget(self, row, key):
        row[key].grid(
            row=row["row_index"] + 1,
            column=row["column_map"][key],
            padx=6,
            pady=6,
            sticky="ew",
        )

    def _replace_widget(self, row, key, widget):
        old_widget = row.get(key)
        if old_widget is not None:
            try:
                old_widget.destroy()
            except Exception:
                pass
        row[key] = widget
        self._grid_row_widget(row, key)

    def _make_subject_menu(self, row, selected="Select"):
        subjects = ["Select"] + (self.subjects[:] if self.subjects else []) + ["Other"]
        widget = ctk.CTkOptionMenu(
            row["parent"],
            values=subjects,
            width=self._get_widget_width("subject"),
            command=lambda v, r=row: self._subject_changed(r, v),
        )
        widget.set(selected if selected in subjects else "Select")
        return widget

    def _make_number_menu(self, row, values=None, selected="Select"):
        menu_values = values or ["Select"]
        widget = ctk.CTkOptionMenu(
            row["parent"],
            values=menu_values,
            width=self._get_widget_width("number"),
            command=lambda v, r=row: self._number_changed(r, v),
        )
        widget.set(selected if selected in menu_values else "Select")
        return widget

    def _make_entry_widget(self, row, key, text="", placeholder=""):
        widget = ctk.CTkEntry(
            row["parent"],
            width=self._get_widget_width(key),
            placeholder_text=placeholder,
        )
        if text:
            widget.insert(0, text)
        return widget

    def _set_subject_entry_mode(self, row, text=""):
        row["subject_mode"] = "entry"
        self._replace_widget(row, "subject", self._make_entry_widget(row, "subject", text=text, placeholder="Type subject"))
        row["number_mode"] = "entry"
        self._replace_widget(row, "number", self._make_entry_widget(row, "number", placeholder="Type no."))

    def _set_number_entry_mode(self, row, text=""):
        row["number_mode"] = "entry"
        self._replace_widget(row, "number", self._make_entry_widget(row, "number", text=text, placeholder="Type no."))

    def _set_subject_menu_mode(self, row, selected="Select"):
        row["subject_mode"] = "menu"
        self._replace_widget(row, "subject", self._make_subject_menu(row, selected=selected))

    def _set_number_menu_mode(self, row, values=None, selected="Select"):
        row["number_mode"] = "menu"
        self._replace_widget(row, "number", self._make_number_menu(row, values=values, selected=selected))

    def _get_subject_value(self, row):
        try:
            return row["subject"].get().strip().upper()
        except Exception:
            return ""

    def _get_number_value(self, row):
        try:
            return row["number"].get().strip().upper()
        except Exception:
            return ""

    def _subject_changed(self, row, subject):
        self._clear_auto_fields(row)

        if subject == "Other":
            self._set_subject_entry_mode(row)
            return
        if subject == "Select":
            self._set_number_menu_mode(row, values=["Select"], selected="Select")
            return

        numbers = self.subject_to_numbers.get(subject, [])
        if numbers:
            self._set_number_menu_mode(row, values=["Select"] + numbers + ["Other"], selected="Select")
        else:
            self._set_number_menu_mode(row, values=["Select", "Other"], selected="Select")

    def _number_changed(self, row, number):
        subject = self._get_subject_value(row)

        if number == "Other":
            self._clear_auto_fields(row)
            self._set_number_entry_mode(row)
            return

        if subject == "SELECT" or number == "Select":
            self._clear_auto_fields(row)
            return

        course = self.course_index.get((subject, number))
        if not course:
            self._clear_auto_fields(row)
            return

        row["description"].delete(0, "end")
        row["description"].insert(0, course.get("course_name", "") or "")
        row["attempted"].delete(0, "end")
        row["attempted"].insert(0, self._format_units(course.get("units", "")))

    def add_row(self, section):
        row_index = len(section["rows"])
        row = {
            "row_index": row_index,
            "parent": section["body"],
            "column_map": {col["key"]: i for i, col in enumerate(self.columns)},
            "subject_mode": "menu",
            "number_mode": "menu",
        }

        placeholders = {
            "description": "e.g., COMPUTER SCIENCE II",
            "attempted": "e.g., 4.000",
            "grade": "e.g., B",
        }

        row["subject"] = self._make_subject_menu(row, selected="Select")
        self._grid_row_widget(row, "subject")

        row["number"] = self._make_number_menu(row, values=["Select"], selected="Select")
        self._grid_row_widget(row, "number")

        for key in ("description", "attempted", "grade"):
            row[key] = ctk.CTkEntry(
                section["body"],
                placeholder_text=placeholders.get(key, ""),
                width=self._get_widget_width(key),
            )
            self._grid_row_widget(row, key)

        row["actions"] = ctk.CTkButton(
            section["body"],
            text="Delete",
            width=self._get_widget_width("actions"),
            fg_color="#2889D8",
            hover_color="#E54E3D",
            command=lambda s=section, r=row: self.delete_specific_row(s, r)
        )
        self._grid_row_widget(row, "actions")

        section["rows"].append(row)
        self._refresh_scroll_region(section)

    def delete_specific_row(self, section, row_to_delete):
        if row_to_delete not in section["rows"]:
            return

        for key in ["subject", "number", "description", "attempted", "grade", "actions"]:
            widget = row_to_delete.get(key)
            if widget is not None:
                try:
                    widget.destroy()
                except Exception:
                    pass

        section["rows"].remove(row_to_delete)
        self._regrid_rows(section)
        self._refresh_scroll_region(section)

    def _regrid_rows(self, section):
        for row_index, row in enumerate(section["rows"]):
            row["row_index"] = row_index
            for col_i, col in enumerate(self.columns):
                row[col["key"]].grid_configure(row=row_index, column=col_i, padx=6, pady=6, sticky="ew")

    def submit_transcript(self):
        new_courses = []

        for section in self.term_sections:
            season = section["season_menu"].get().strip() or "Unknown"
            year = section["year_menu"].get().strip() or ""
            term = f"{season} {year}".strip()

            for row in section["rows"]:
                subject = self._get_subject_value(row)
                number = self._get_number_value(row)

                if not subject or not number or subject == "SELECT" or number == "SELECT":
                    continue

                grade = row["grade"].get().strip().upper()
                attempted = row["attempted"].get().strip()
                description = row["description"].get().strip()

                try:
                    attempted_val = float(attempted) if attempted else 0.0
                except ValueError:
                    attempted_val = 0.0

                course_code = f"{subject}{number}".strip().upper()

                if course_code and grade:
                    course_data = {
                        "term": term if term else "Unknown Term",
                        "course": course_code,
                        "grade": grade,
                        "attempted_units": float(attempted_val),
                    }
                    if description:
                        course_data["description"] = description
                    new_courses.append(course_data)

        summary = {}
        for key, entry in self._summary_entries.items():
            val = entry.get().strip()
            if val:
                summary[key] = val

        if not new_courses and not summary:
            messagebox.showwarning(
                "Nothing to Save",
                "Please enter at least one course or fill summary fields before submitting."
            )
            return

        users = load_users()
        if self.username not in users:
            users[self.username] = {"password": ""}

        transcript = users[self.username].get("transcript", {}) or {}
        existing = transcript.get("courses", []) or []

        merged = {}
        for c in existing:
            t = (c.get("term") or "Unknown Term").strip()
            cc = (c.get("course") or "").strip().upper()
            if cc:
                merged[(t, cc)] = c

        for c in new_courses:
            t = (c.get("term") or "Unknown Term").strip()
            cc = (c.get("course") or "").strip().upper()
            if cc:
                merged[(t, cc)] = c

        transcript["courses"] = list(merged.values())
        transcript["manual_summary"] = summary
        transcript["sum_attempted_units_completed_c_or_better"] = summary.get(
            "sum_attempted_units_completed_c_or_better",
            transcript.get("sum_attempted_units_completed_c_or_better", "")
        )
        transcript["csusm_cum_gpa"] = summary.get(
            "csusm_cum_gpa",
            transcript.get("csusm_cum_gpa", "")
        )
        transcript["overall_totals_attempted"] = summary.get(
            "overall_totals_attempted",
            transcript.get("overall_totals_attempted", "")
        )
        transcript["overall_totals_earned"] = summary.get(
            "overall_totals_earned",
            transcript.get("overall_totals_earned", "")
        )

        users[self.username]["transcript"] = transcript
        users[self.username]["filled_out_form"] = True

        save_users(users)

        try:
            update_users_cr_for_user(self.username)
        except Exception as e:
            print("WARN: Could not update users_CR.json:", e)

        messagebox.showinfo("Saved", "Transcript saved successfully!")

        if self.on_submit:
            self.on_submit()




def create_manual_entry_section(parent, username, on_back=None, on_submit=None):
    return ManualTranscriptEntry(parent, username=username, on_back=on_back, on_submit=on_submit, embedded_mode=True)


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    username = sys.argv[1] if len(sys.argv) > 1 else "tester"

    root = ctk.CTk()
    root.title("CIS Degree Plan")
    root.geometry("1500x950")
    root.minsize(1280, 820)

    ManualTranscriptEntry(root, username=username)

    root.mainloop()
