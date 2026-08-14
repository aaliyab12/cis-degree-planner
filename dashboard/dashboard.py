import customtkinter as ctk
from auth.user_manager import load_users, save_users
from transcript.req_checker import update_users_cr_for_user


class Dashboard(ctk.CTkFrame):
    def __init__(self, master, username, show_pdf_input, show_manual_input, go_main_dashboard):
        super().__init__(master)
        self.pack(fill="both", expand=True)

        self.username = username
        self.show_pdf_input = show_pdf_input
        self.show_manual_input = show_manual_input
        self.go_main_dashboard = go_main_dashboard

        # Configure grid to center vertically
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # ===== Welcome Label =====
        welcome_label = ctk.CTkLabel(
            self,
            text=f"Welcome, {username}",
            font=ctk.CTkFont(size=26, weight="bold"),
            anchor="center"
        )
        welcome_label.grid(row=0, column=0, pady=(40, 10), sticky="n")

        # ===== Centered Box =====
        input_box = ctk.CTkFrame(
            self,
            corner_radius=20,
            border_width=2,
            width=550,
            height=280
        )
        input_box.grid(row=1, column=0, padx=40, pady=20)
        input_box.grid_propagate(False)

        input_box.grid_columnconfigure(0, weight=1)
        input_box.grid_rowconfigure(0, weight=1)
        input_box.grid_rowconfigure(1, weight=1)

        question_label = ctk.CTkLabel(
            input_box,
            text="How would you like to input your courses?",
            font=ctk.CTkFont(size=18, weight="bold"),
            justify="center",
            anchor="center"
        )
        question_label.grid(row=0, column=0, pady=(40, 10), padx=40, sticky="nsew")

        button_frame = ctk.CTkFrame(input_box, fg_color="transparent")
        button_frame.grid(row=1, column=0)

        manual_button = ctk.CTkButton(
            button_frame,
            text="Manual Input",
            width=180,
            height=45,
            corner_radius=12,
            hover_color="#1f6aa5",
            command=self.show_manual_input
        )
        manual_button.pack(side="left", padx=15)

        pdf_button = ctk.CTkButton(
            button_frame,
            text="PDF Input",
            width=180,
            height=45,
            corner_radius=12,
            hover_color="#1f6aa5",
            command=self.show_pdf_input
        )
        pdf_button.pack(side="left", padx=15)

        # ===== Freshman Checkbox =====
        self.freshman_var = ctk.BooleanVar()

        freshman_checkbox = ctk.CTkCheckBox(
            self,
            text="I'm an incoming freshman",
            variable=self.freshman_var,
            command=self.on_freshman_toggled
        )
        freshman_checkbox.grid(row=2, column=0, pady=(10, 40))

    def on_freshman_toggled(self):
        if not self.freshman_var.get():
            return

        users = load_users()

        if self.username in users:
            users[self.username]["filled_out_form"] = True

            # Make sure transcript structure exists for incoming freshmen
            if "transcript" not in users[self.username]:
                users[self.username]["transcript"] = {
                    "courses": [],
                    "current": []
                }
            else:
                users[self.username]["transcript"].setdefault("courses", [])
                users[self.username]["transcript"].setdefault("current", [])

            save_users(users)

        # Build missing requirements + recommended planner and store in users_CR.json
        try:
            update_users_cr_for_user(self.username)
        except Exception as e:
            print(f"Error updating users_CR for {self.username}: {e}")

        self.go_main_dashboard()