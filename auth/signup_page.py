import customtkinter as ctk
from auth.user_manager import load_users, save_users


class SignupPage(ctk.CTkFrame):
    def __init__(self, master, show_login):
        super().__init__(master)
        self.pack(fill="both", expand=True)

        self.show_login = show_login

        ctk.CTkLabel(self, text="Create Account", font=ctk.CTkFont(size=26, weight="bold")).pack(pady=20)

        self.username = ctk.CTkEntry(self, placeholder_text="Username")
        self.username.pack(pady=10, padx=40, fill="x")

        self.password = ctk.CTkEntry(self, placeholder_text="Password", show="*")
        self.password.pack(pady=10, padx=40, fill="x")

        self.confirm = ctk.CTkEntry(self, placeholder_text="Confirm Password", show="*")
        self.confirm.pack(pady=10, padx=40, fill="x")

        ctk.CTkButton(self, text="Create Account", command=self.signup).pack(pady=15)

        self.status = ctk.CTkLabel(self, text="")
        self.status.pack()

        ctk.CTkButton(
            self,
            text="Already have an account? Login",
            fg_color="transparent",
            text_color="lightblue",
            command=show_login
        ).pack(pady=10)

    def signup(self):
        username = self.username.get().strip()
        password = self.password.get().strip()
        confirm = self.confirm.get().strip()

        if password != confirm:
            self.status.configure(text="Passwords do not match.", text_color="red")
            return

        users = load_users()

        if username in users:
            self.status.configure(text="Username already exists.", text_color="red")
            return

        users[username] = {"password": password, "filled_out_form": False}
        save_users(users)

        self.status.configure(text="Account created!", text_color="green")
