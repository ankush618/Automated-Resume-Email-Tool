# import streamlit as st
# import json
# import os

# USERS_FILE = "users.json"

# # --- Utility functions ---

# def load_users():
#     if not os.path.exists(USERS_FILE):
#         return {}
#     with open(USERS_FILE, "r") as f:
#         return json.load(f)

# def save_users(users):
#     with open(USERS_FILE, "w") as f:
#         json.dump(users, f)

# def register_user(username, password):
#     users = load_users()
#     if username in users:
#         return False, "Username already exists."
#     users[username] = password  # Store plain password
#     save_users(users)
#     return True, "Registration successful. You can now log in."

# def authenticate_user(username, password):
#     users = load_users()
#     return username in users and users[username] == password

# # --- Login/Register UI ---

# def login_ui():
#     if st.session_state.get("logged_in"):
#         return

#     st.title("Automated Resume Email Tool - Login Portal")
#     tab1, tab2 = st.tabs(["Login", "Register"])

#     with tab1:
#         st.subheader("Login")
#         login_username = st.text_input("Username", key="login_username_input")
#         login_password = st.text_input("Password", type="password", key="login_password_input")

#         if st.button("Login", key="login_button"):
#             if authenticate_user(login_username, login_password):
#                 st.session_state.logged_in = True
#                 st.session_state.username = login_username
#                 st.success(f"Welcome, {login_username}!")
#                 st.rerun()
#             else:
#                 st.error("Invalid username or password.")

#     with tab2:
#         st.subheader("Register")
#         reg_username = st.text_input("New Username", key="register_username_input")
#         reg_password = st.text_input("New Password", type="password", key="register_password_input")
#         reg_confirm = st.text_input("Confirm Password", type="password", key="register_confirm_input")

#         if st.button("Register", key="register_button"):
#             if reg_password != reg_confirm:
#                 st.warning("Passwords do not match.")
#             else:
#                 ok, msg = register_user(reg_username, reg_password)
#                 if ok:
#                     st.success(msg)
#                 else:
#                     st.error(msg)

# # --- Logout Button (Top Right) ---

# def logout_button():
#     col1, col2, col3 = st.columns([8, 1, 1])
#     with col3:
#         if st.button("Logout", key="logout_button"):
#             st.session_state.logged_in = False
#             st.session_state.username = None
#             st.rerun()

# # --- Route Guard ---

# def require_login():
#     if not st.session_state.get("logged_in"):
#         login_ui()
#         st.stop()


# def load_users():
#     if not os.path.exists(USERS_FILE):
#         return {}
#     with open(USERS_FILE, "r") as f:
#         try:
#             return json.load(f)
#         except json.JSONDecodeError:
#             return {}  # Handle empty or invalid file

import streamlit as st
import json
import os

USERS_FILE = "users.json"
RESUME_DIR = "user_resumes"

os.makedirs(RESUME_DIR, exist_ok=True)

def load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    with open(USERS_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}

def save_users(users):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)

def get_resume_path(username):
    return os.path.join(RESUME_DIR, f"{username}.pdf")

def register_user(username, password, full_name, resume_file):
    users = load_users()
    if username in users:
        return False, "Username already exists."
    if not resume_file:
        return False, "Resume PDF must be uploaded during registration."
    resume_path = get_resume_path(username)
    with open(resume_path, "wb") as f:
        f.write(resume_file.read())
    users[username] = {
        "password": password,
        "full_name": full_name,
        "resume_path": resume_path
    }
    save_users(users)
    return True, "Registration successful! You can now log in."

def authenticate_user(username, password):
    users = load_users()
    return username in users and users[username]["password"] == password

def get_user_profile(username):
    users = load_users()
    return users.get(username, {})

def update_user_profile(username, full_name=None, resume_file=None):
    users = load_users()
    user = users.get(username)
    if not user:
        return False, "User not found."
    if full_name:
        user["full_name"] = full_name
    if resume_file:
        resume_path = get_resume_path(username)
        with open(resume_path, "wb") as f:
            f.write(resume_file.read())
        user["resume_path"] = resume_path
    users[username] = user
    save_users(users)
    return True, "Profile updated."

# --- UI ---

def login_ui():
    if st.session_state.get("logged_in"):
        return
    st.title("Automated Resume Email Tool - Login Portal")
    tab1, tab2 = st.tabs(["Login", "Register"])

    with tab1:
        st.subheader("Login")
        login_username = st.text_input("Username", key="login_username_input")
        login_password = st.text_input("Password", type="password", key="login_password_input")

        if st.button("Login", key="login_button"):
            if authenticate_user(login_username, login_password):
                st.session_state.logged_in = True
                st.session_state.username = login_username
                st.success(f"Welcome, {login_username}!")
                st.rerun()
            else:
                st.error("Invalid username or password.")

    with tab2:
        st.subheader("Register")
        reg_username = st.text_input("New Username", key="register_username_input")
        reg_full_name = st.text_input("Full Name", key="register_fullname_input")
        reg_password = st.text_input("New Password", type="password", key="register_password_input")
        reg_confirm = st.text_input("Confirm Password", type="password", key="register_confirm_input")
        reg_resume = st.file_uploader("Upload Resume (PDF)", type=["pdf"], key="register_resume")
        if st.button("Register", key="register_button"):
            if reg_password != reg_confirm:
                st.warning("Passwords do not match.")
            elif not reg_full_name:
                st.warning("Please enter your full name.")
            elif not reg_resume:
                st.warning("Please upload your resume (PDF).")
            else:
                ok, msg = register_user(reg_username, reg_password, reg_full_name, reg_resume)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

def profile_editor():
    if not st.session_state.get("logged_in"):
        st.warning("Please log in.")
        return
    username = st.session_state["username"]
    user = get_user_profile(username)
    st.subheader("👤 Edit Your Profile")
    with st.form("profile_edit_form"):
        new_name = st.text_input("Full Name", value=user.get("full_name", ""))
        new_resume = st.file_uploader("Update Resume (PDF)", type=["pdf"], key="profile_resume")
        submit = st.form_submit_button("Save Changes")
        if submit:
            ok, msg = update_user_profile(username, full_name=new_name, resume_file=new_resume)
            if ok:
                st.success(msg)
            else:
                st.error(msg)
    if os.path.exists(user.get("resume_path", "")):
        with st.expander("Show Current Resume File"):
            with open(user["resume_path"], "rb") as f:
                st.download_button("Download Resume", f.read(), file_name=f"{username}.pdf")

def logout_button():
    col1, col2, col3 = st.columns([8,1,1])
    with col3:
        if st.button("Logout", key="logout_button"):
            st.session_state.logged_in = False
            st.session_state.username = None
            st.rerun()

def require_login():
    if not st.session_state.get("logged_in"):
        login_ui()
        st.stop()
