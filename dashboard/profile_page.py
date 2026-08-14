import customtkinter as ctk
import sys
import os
import subprocess
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auth.user_manager import load_users, save_users


class ProfilePage(ctk.CTkFrame):
    def __init__(self, master, username: str, go_back_callback):
        super().__init__(master)
        self.pack(fill="both", expand=True)
        
        self.username = username
        self.go_back_callback = go_back_callback
        
        # Store current theme mode
        self.current_mode = ctk.get_appearance_mode()
        
        # Create a scrollable frame
        self.scrollable_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            scrollbar_button_color=("gray70", "gray40"),
            scrollbar_button_hover_color=("gray60", "gray50")
        )
        self.scrollable_frame.pack(fill="both", expand=True)
        
        # Configure grid for scrollable frame
        self.scrollable_frame.grid_columnconfigure(0, weight=1)
        
        # Main container inside scrollable frame
        main_container = ctk.CTkFrame(self.scrollable_frame, fg_color="transparent")
        main_container.grid(row=0, column=0, sticky="nsew")
        main_container.grid_columnconfigure(0, weight=1)
        
        # Header
        header_frame = ctk.CTkFrame(main_container, fg_color="transparent")
        header_frame.grid(row=0, column=0, pady=(30, 20), padx=20, sticky="ew")
        header_frame.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(
            header_frame,
            text="Profile Settings",
            font=ctk.CTkFont(size=28, weight="bold")
        ).grid(row=0, column=0, pady=(0, 10))
        
        ctk.CTkLabel(
            header_frame,
            text=f"User: {username}",
            font=ctk.CTkFont(size=14),
            text_color="#888888"
        ).grid(row=1, column=0)
        
        # Back button - now directly calls the callback without destroying parent
        back_btn = ctk.CTkButton(
            header_frame,
            text="← Back to Dashboard",
            command=self.go_back_callback,
            fg_color="transparent",
            text_color="#1f538d",
            hover_color="#2a2a2a",
            width=120
        )
        back_btn.grid(row=0, column=1, sticky="e")
        
        # Settings container
        settings_container = ctk.CTkFrame(
            main_container, 
            fg_color=("gray95", "gray20"), 
            corner_radius=15
        )
        settings_container.grid(row=1, column=0, pady=20, padx=40, sticky="ew")
        settings_container.grid_columnconfigure(0, weight=1)
        
        # Change Password Section
        password_section = ctk.CTkFrame(settings_container, fg_color="transparent")
        password_section.grid(row=0, column=0, pady=20, padx=20, sticky="ew")
        password_section.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(
            password_section,
            text="Change Password",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("black", "white")
        ).grid(row=0, column=0, columnspan=2, pady=(0, 15), sticky="w")
        
        # Current password
        ctk.CTkLabel(
            password_section,
            text="Current Password:",
            font=ctk.CTkFont(size=12),
            text_color=("black", "white")
        ).grid(row=1, column=0, pady=8, sticky="w")
        
        self.current_password = ctk.CTkEntry(
            password_section,
            placeholder_text="Enter current password",
            show="*",
            width=300
        )
        self.current_password.grid(row=1, column=1, pady=8, padx=(20, 0), sticky="w")
        
        # New password
        ctk.CTkLabel(
            password_section,
            text="New Password:",
            font=ctk.CTkFont(size=12),
            text_color=("black", "white")
        ).grid(row=2, column=0, pady=8, sticky="w")
        
        self.new_password = ctk.CTkEntry(
            password_section,
            placeholder_text="Enter new password",
            show="*",
            width=300
        )
        self.new_password.grid(row=2, column=1, pady=8, padx=(20, 0), sticky="w")
        
        # Confirm new password
        ctk.CTkLabel(
            password_section,
            text="Confirm Password:",
            font=ctk.CTkFont(size=12),
            text_color=("black", "white")
        ).grid(row=3, column=0, pady=8, sticky="w")
        
        self.confirm_password = ctk.CTkEntry(
            password_section,
            placeholder_text="Confirm new password",
            show="*",
            width=300
        )
        self.confirm_password.grid(row=3, column=1, pady=8, padx=(20, 0), sticky="w")
        
        # Change password button
        self.change_pwd_btn = ctk.CTkButton(
            password_section,
            text="Change Password",
            command=self.change_password,
            fg_color="#1f538d",
            hover_color="#1e3a6b",
            width=200
        )
        self.change_pwd_btn.grid(row=4, column=0, columnspan=2, pady=20)
        
        # Password status label
        self.password_status = ctk.CTkLabel(
            password_section,
            text="",
            font=ctk.CTkFont(size=12)
        )
        self.password_status.grid(row=5, column=0, columnspan=2, pady=(0, 10))
        
        # Divider 1
        divider1 = ctk.CTkFrame(settings_container, height=2, fg_color=("gray70", "gray30"))
        divider1.grid(row=1, column=0, pady=20, sticky="ew", padx=20)
        
        # Appearance Section
        appearance_section = ctk.CTkFrame(settings_container, fg_color="transparent")
        appearance_section.grid(row=2, column=0, pady=20, padx=20, sticky="ew")
        appearance_section.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(
            appearance_section,
            text="Appearance",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("black", "white")
        ).grid(row=0, column=0, columnspan=2, pady=(0, 15), sticky="w")
        
        ctk.CTkLabel(
            appearance_section,
            text="Theme Mode:",
            font=ctk.CTkFont(size=12),
            text_color=("black", "white")
        ).grid(row=1, column=0, pady=8, sticky="w")
        
        # Theme mode toggle
        self.theme_mode_var = ctk.StringVar(value=self.current_mode)
        
        theme_frame = ctk.CTkFrame(appearance_section, fg_color="transparent")
        theme_frame.grid(row=1, column=1, pady=8, padx=(20, 0), sticky="w")
        
        self.dark_radio = ctk.CTkRadioButton(
            theme_frame,
            text="Dark",
            variable=self.theme_mode_var,
            value="Dark",
            command=self.toggle_theme,
            fg_color="#1f538d",
            hover_color="#1e3a6b"
        )
        self.dark_radio.pack(side="left", padx=(0, 20))
        
        self.light_radio = ctk.CTkRadioButton(
            theme_frame,
            text="Light",
            variable=self.theme_mode_var,
            value="Light",
            command=self.toggle_theme,
            fg_color="#1f538d",
            hover_color="#1e3a6b"
        )
        self.light_radio.pack(side="left")
        
        # Theme info label
        self.theme_status = ctk.CTkLabel(
            appearance_section,
            text="",
            font=ctk.CTkFont(size=11),
            text_color=("gray50", "gray60")
        )
        self.theme_status.grid(row=2, column=0, columnspan=2, pady=(10, 0), sticky="w")
        
        # Divider 2
        divider2 = ctk.CTkFrame(settings_container, height=2, fg_color=("gray70", "gray30"))
        divider2.grid(row=3, column=0, pady=20, sticky="ew", padx=20)
        
        # Logout Section
        logout_section = ctk.CTkFrame(settings_container, fg_color="transparent")
        logout_section.grid(row=4, column=0, pady=20, padx=20, sticky="ew")
        logout_section.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(
            logout_section,
            text="Account",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=("black", "white")
        ).grid(row=0, column=0, pady=(0, 15), sticky="w")
        
        ctk.CTkLabel(
            logout_section,
            text="Sign out of your account. You will need to log in again.",
            font=ctk.CTkFont(size=12),
            text_color=("gray50", "gray60")
        ).grid(row=1, column=0, pady=(0, 15), sticky="w")
        
        # Logout button
        self.logout_btn = ctk.CTkButton(
            logout_section,
            text="Log Out",
            command=self.logout,
            fg_color="#8B0000",  # Dark red
            hover_color="#5C0000",  # Darker red on hover
            text_color="#ffffff",
            width=200,
            height=35,
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.logout_btn.grid(row=2, column=0, pady=(0, 10))
        
        # Add spacer at the bottom for better scrolling experience
        spacer = ctk.CTkFrame(main_container, fg_color="transparent", height=20)
        spacer.grid(row=2, column=0, sticky="ew")
    
    def change_password(self):
        """Handle password change"""
        current = self.current_password.get().strip()
        new_pwd = self.new_password.get().strip()
        confirm = self.confirm_password.get().strip()
        
        # Validate inputs
        if not current or not new_pwd or not confirm:
            self.password_status.configure(text="Please fill in all fields.", text_color="red")
            return
        
        if new_pwd != confirm:
            self.password_status.configure(text="New passwords do not match.", text_color="red")
            return
        
        if len(new_pwd) < 4:
            self.password_status.configure(text="Password must be at least 4 characters.", text_color="red")
            return
        
        # Load users and verify current password
        users = load_users()
        
        if self.username not in users:
            self.password_status.configure(text="User not found.", text_color="red")
            return
        
        if users[self.username].get("password") != current:
            self.password_status.configure(text="Current password is incorrect.", text_color="red")
            return
        
        # Update password
        users[self.username]["password"] = new_pwd
        save_users(users)
        
        # Clear fields
        self.current_password.delete(0, "end")
        self.new_password.delete(0, "end")
        self.confirm_password.delete(0, "end")
        
        # Show success message
        self.password_status.configure(text="Password changed successfully!", text_color="green")
    
    def toggle_theme(self):
        """Toggle between light and dark mode and save preference"""
        new_mode = self.theme_mode_var.get()
        ctk.set_appearance_mode(new_mode)
        self.current_mode = new_mode
        self.theme_status.configure(text=f"Switched to {new_mode} mode")
        
        # Save theme preference to user data
        try:
            users = load_users()
            if self.username in users:
                if "profile" not in users[self.username]:
                    users[self.username]["profile"] = {}
                users[self.username]["profile"]["theme_preference"] = new_mode
                save_users(users)
        except Exception as e:
            print(f"Error saving theme preference: {e}")
        
        # Clear status after 2 seconds
        self.after(2000, lambda: self.theme_status.configure(text=""))
    
    def logout(self):
        """Log out the user and return to login screen - Custom dialog without icon"""
        # Create a custom dialog without icon
        dialog = ctk.CTkToplevel(self)
        dialog.title("Log Out")
        dialog.geometry("300x150")
        dialog.resizable(False, False)
        dialog.grab_set()
        
        # Center the dialog
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - 150
        y = self.winfo_rooty() + (self.winfo_height() // 2) - 75
        dialog.geometry(f"+{x}+{y}")
        
        # Add message
        ctk.CTkLabel(
            dialog,
            text="Are you sure you want to log out?",
            font=ctk.CTkFont(size=14),
            text_color=("black", "white")
        ).pack(pady=30)
        
        # Button frame
        button_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        button_frame.pack(pady=10)
        
        result = [False]  # Use list to modify from inner function
        
        def on_yes():
            result[0] = True
            dialog.destroy()
        
        def on_no():
            result[0] = False
            dialog.destroy()
        
        # No button (left)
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
        
        # Yes button (right)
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
        
        # Wait for dialog to close
        dialog.wait_window()
        
        # Check result
        if result[0]:
            try:
                # Get the root window
                root = self.winfo_toplevel()
                
                # Destroy the current window
                root.destroy()
                
                # Get the path to main.py
                main_script = os.path.join(
                    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 
                    "main.py"
                )
                
                # Launch the login screen
                subprocess.Popen([sys.executable, main_script])
                
                # Exit the current process
                root.quit()
                
            except Exception as e:
                print(f"Error during logout: {e}")
                # Fallback: just close the window
                self.winfo_toplevel().destroy()