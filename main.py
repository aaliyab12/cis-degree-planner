# main.py
import os
import sys
import subprocess
import customtkinter as ctk
from tkinterdnd2 import TkinterDnD

from auth.login_page import LoginPage
from auth.signup_page import SignupPage
from dashboard.dashboard import Dashboard
from pages.pdf_input_page import PDFInputPage
from transcript.manual_entry_page import ManualTranscriptEntry
from auth.user_manager import load_users

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class App(TkinterDnD.DnDWrapper, ctk.CTk):
    def __init__(self):
        TkinterDnD.DnDWrapper.__init__(self)
        super().__init__()

        self.title("CIS Degree Planner")
        self.geometry("700x600")
        self.minsize(500, 500)

        self.current_username = None
        self.show_login()

    def clear_window(self):
        for widget in self.winfo_children():
            widget.destroy()

    def show_login(self):
        self.current_username = None
        self.clear_window()
        LoginPage(self, self.show_signup, self.show_dashboard)

    def show_signup(self):
        self.clear_window()
        SignupPage(self, self.show_login)

    def show_main_dashboard(self):
        self.open_main_dashboard_script()

    def show_dashboard(self, username):
        self.current_username = username

        users = load_users()
        filled = bool(users.get(username, {}).get("filled_out_form", False))

        if filled:
            self.show_main_dashboard()
            return

        self.clear_window()
        Dashboard(
            self,
            username,
            show_pdf_input=self.show_pdf_input,
            show_manual_input=self.show_manual_input,
            go_main_dashboard=self.open_main_dashboard_script,
        )

    def show_pdf_input(self):
        self.clear_window()
        PDFInputPage(
            self,
            username=self.current_username,
            go_back_callback=lambda: self.show_dashboard(self.current_username),
        )

    def show_manual_input(self):
        self.clear_window()
        ManualTranscriptEntry(
            self,
            username=self.current_username,
            on_back=lambda: self.show_dashboard(self.current_username),
            on_submit=self.open_main_dashboard_script,
        )

    def open_main_dashboard_script(self):
        project_root = os.path.dirname(os.path.abspath(__file__))
        script_path = os.path.join(project_root, "dashboard", "main_dashboard.py")

        # Pass the logged-in username to main_dashboard.py (argv[1])
        subprocess.Popen(
            [sys.executable, script_path, self.current_username],
            cwd=project_root
        )

        self.destroy()


if __name__ == "__main__":
    app = App()
    app.mainloop()