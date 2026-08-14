import customtkinter as ctk
from auth.user_manager import load_users
import session

class LoginPage(ctk.CTkFrame):
    def __init__(self, master, show_signup, show_dashboard):
        super().__init__(master)
        self.pack(fill="both", expand=True)

        self.show_dashboard = show_dashboard

        ctk.CTkLabel(self, text="Login", font=ctk.CTkFont(size=26, weight="bold")).pack(pady=20)

        self.username = ctk.CTkEntry(self, placeholder_text="Username")
        self.username.pack(pady=10, padx=40, fill="x")

        self.password = ctk.CTkEntry(self, placeholder_text="Password", show="*")
        self.password.pack(pady=10, padx=40, fill="x")

        ctk.CTkButton(self, text="Login", command=self.login).pack(pady=15)

        self.status = ctk.CTkLabel(self, text="")
        self.status.pack()

        ctk.CTkButton(
            self,
            text="Don't have an account? Sign Up",
            fg_color="transparent",
            text_color="lightblue",
            command=show_signup
        ).pack(pady=10)

    def login(self):
        username = self.username.get().strip()
        password = self.password.get().strip()

        users = load_users()

        if username in users and users[username]["password"] == password:
            self.show_dashboard(username)
            session.set_user(username)
        else:
            self.status.configure(text="Invalid credentials.", text_color="red")
