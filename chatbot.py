
from auth import login_ui, require_login, logout_button
import streamlit as st
import json
import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv
import pandas as pd
import time
from datetime import datetime
import re
import uuid
import requests
WEBHOOK_URL = "https://mokano6102.app.n8n.cloud/webhook/658a5ba0-8ade-4b50-a37c-cdd8d2c06c41"

# --- Sent Emails Logging (Existing and Good) ---
SENT_EMAILS_FILE = "sent_emails.json"

def load_sent_emails():
    if not os.path.exists(SENT_EMAILS_FILE):
        return {}
    with open(SENT_EMAILS_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}

def save_sent_emails(data):
    with open(SENT_EMAILS_FILE, "w") as f:
        json.dump(data, f, indent=2)

def log_email_to_file(username, email_data):
    """Logs email data to the shared JSON file, under the specific user's key."""
    all_data = load_sent_emails()
    if username not in all_data:
        all_data[username] = []
    all_data[username].append(email_data)
    save_sent_emails(all_data)

def get_history_from_file(username):
    """Retrieves email history for a specific user from the JSON file."""
    all_data = load_sent_emails()
    return all_data.get(username, [])

def get_analytics_from_file(username):
    """Calculates analytics for a specific user from the JSON file."""
    history = get_history_from_file(username)
    total = len(history)
    sent = sum(1 for h in history if h["status"] == "Sent")
    failed = sum(1 for h in history if h["status"] == "Failed")
    return {
        "total": total,
        "sent": sent,
        "failed": failed
    }

# --- Load environment variables ---
load_dotenv()
EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")

# --- Utility Functions (rest of your functions are fine) ---
def create_email_body(hr_name, job_title, user_name, company_name=""):
    company_line = f" at {company_name}" if company_name else ""
    return f"""Dear {hr_name},

I hope you're doing well.

I'm reaching out to express my interest in the {job_title} position{company_line}. Please find my resume attached.

If you have any questions or need additional details, feel free to reply to this email.

Warm regards,
{user_name}
"""

def extract_info_from_job_post(text):
    email_match = re.search(r"[\w\.-]+@[\w\.-]+", text)
    hr_email = email_match.group(0) if email_match else ""
    hr_name_guess = "Hiring Manager"
    if hr_email:
        username = hr_email.split("@")[0]
        parts = re.split(r"[._]", username)
        if parts:
            hr_name_guess = re.sub(r"[^a-zA-Z]", "", parts[0]).capitalize()
    company_name = ""
    company_patterns = [
        r"(?i)at\s+([A-Z][A-Za-z0-9&\s]+?)(?:\s|\.|,|for)",
        r"(?i)join\s+([A-Z][A-Za-z0-9&\s]+?)(?:\s|\.|,|for)",
        r"(?i)hiring\s+at\s+([A-Z][A-Za-z0-9&\s]+?)(?:\s|\.|,|for)",
        r"(?i)with\s+([A-Z][A-Za-z0-9&\s]+?)(?:\s|\.|,|for)",
    ]
    for pattern in company_patterns:
        match = re.search(pattern, text)
        if match:
            company_name = match.group(1).strip()
            break
    job_titles = []
    title_patterns = [
        r"(?i)(?:looking for|hiring for|opening for|role (?:of|as)|position as|job title|Job Opening:?)\s+([A-Z][A-Za-z0-9\s/&\-]{2,60})",
        r"(?i)as\s+a[n]?\s+([A-Z][A-Za-z0-9\s/&\-]{2,60})"
    ]
    for pattern in title_patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            job_titles.append((match.strip(), 0.8))
    if not job_titles:
        fallback_pattern = re.compile(r"(?i)(?:we are looking for|hiring)\s+([A-Za-z0-9\s/&\-]{2,60})")
        fallback_matches = fallback_pattern.findall(text)
        for match in fallback_matches:
            job_titles.append((match.strip(), 0.6))
    job_titles = list({(title, score) for title, score in job_titles if len(title) > 2})
    job_titles = sorted(job_titles, key=lambda x: -x[1])
    job_titles = job_titles if job_titles else [("the open position", 0.0)]
    return {
        "hr_name": hr_name_guess,
        "hr_email": hr_email,
        "company_name": company_name,
        "job_titles": job_titles
    }

def smart_validate_email(email):
    # Basic validation
    if not email or "@" not in email or "." not in email.split("@")[-1]:
        return False
    # Add more checks as needed
    return True

def parse_email_preview(preview_text):
    """
    Parses the editable preview text area into subject, to, and body.
    Expects format:
    Subject: ...
    To: ...
    <blank line>
    Body...
    """
    lines = preview_text.splitlines()
    subject = ""
    to = ""
    body_lines = []
    found_body = False
    for line in lines:
        if not found_body:
            if line.lower().startswith("subject:"):
                subject = line[len("Subject:"):].strip()
            elif line.lower().startswith("to:"):
                to = line[len("To:"):].strip()
            elif line.strip() == "":
                found_body = True
        else:
            body_lines.append(line)
    body = "\n".join(body_lines).strip()
    return subject, to, body

# --- Streamlit Website Layout ---
st.set_page_config(page_title="Automated Resume Email Tool", layout="wide")

# Show login if not logged in
require_login()
current_username = st.session_state.get('username')

# Display welcome message
if current_username:
    st.write(f"Welcome **{current_username}**!")
logout_button()


tabs = st.tabs(["Send Email", "History", "Analytics", "About"])

# --- Tab 1: Send Email ---
with tabs[0]:
    st.title("Automated Resume Email Tool")
    st.markdown("Apply to jobs with confidence and speed. This tool helps you send personalized job application emails to one or multiple HRs, with easy preview and error checking.")
    st.write("")  # Spacer

    option = st.selectbox(
        "Choose an action",
        ["Send to One HR", "Send to Multiple HRs", "Paste LinkedIn Job Post"],
        index=0,
        key="main_option"
    )
    st.write("")  # Spacer

    if option == "Send to One HR":
        st.subheader("Send to One HR")
        st.write("")
        user_name = st.text_input("Your Full Name", key="single_user")
        job_title = st.text_input("Job Title", key="single_job")
        company_name = st.text_input("Company Name (optional)", key="single_company")
        hr_name = st.text_input("HR's Name", key="single_hrname")
        hr_email = st.text_input("HR's Email Address", key="single_hremail")
        resume_file = st.file_uploader("Upload Resume (PDF only)", type=["pdf"], accept_multiple_files=False, key="single_resume")
        st.write("")

        preview_disabled = not (user_name and job_title and hr_name and hr_email and smart_validate_email(hr_email))
        show_preview = st.checkbox(
            "View Email Preview and Edit Before Sending",
            key="preview_one",
            disabled=preview_disabled
        )
        if preview_disabled:
            st.info("Fill all required fields above (except resume) to enable preview.")

        if show_preview:
            preview_template = (
                f"Subject: Application for {job_title} - Resume Attached\n"
                f"To: {hr_email}\n\n"
                f"{create_email_body(hr_name, job_title, user_name, company_name)}"
            )
            editable_preview = st.text_area(
                "Email Preview (as received by HR) - You can edit everything below before sending:",
                value=preview_template,
                height=350,
                key="edit_preview_one"
            )
            editable_subject, editable_hr_email, editable_body = parse_email_preview(editable_preview)
            st.markdown("**Preview:**")
            st.markdown(f"""
                <div style="border:1px solid #ddd; padding:20px; background:#fafbfc; border-radius:6px; margin-bottom:1em;">
                <b>Subject:</b> {editable_subject}<br>
                <b>To:</b> {editable_hr_email}<br><br>
                <pre style="white-space:pre-wrap">{editable_body}</pre>
                </div>
                <i>Attachment: {resume_file.name if resume_file else 'No file uploaded'}</i>
            """, unsafe_allow_html=True)
        else:
            editable_hr_email = hr_email
            editable_subject = f"Application for {job_title} - Resume Attached"
            editable_body = create_email_body(hr_name, job_title, user_name, company_name)

        st.write("")
        send = st.button("Send Email", key="btn_single")
        if send:
            errors = []
            if not user_name: errors.append("Full Name is required.")
            if not job_title: errors.append("Job Title is required.")
            if not hr_name: errors.append("HR's Name is required.")
            if not hr_email: errors.append("HR's Email Address is required.")
            if not smart_validate_email(hr_email): errors.append("HR's Email Address is invalid.")
            if not resume_file: errors.append("Resume file is required.")
            if errors:
                for err in errors:
                    st.error(err)
            else:
                if not current_username:
                    st.error("User not logged in. Cannot log email history.")
                else:
                    with st.spinner("Sending email..."):
                        start_time = datetime.now()
                        msg = EmailMessage()
                        msg["Subject"] = editable_subject
                        msg["From"] = EMAIL_USER
                        msg["To"] = editable_hr_email
                        msg["Reply-To"] = EMAIL_USER
                        msg.set_content(editable_body, subtype="plain")
                        resume_file.seek(0)
                        msg.add_attachment(
                            resume_file.read(),
                            maintype="application",
                            subtype="pdf",
                            filename=resume_file.name
                        )
                        try:
                            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
                                smtp.login(EMAIL_USER, EMAIL_PASS)
                                smtp.send_message(msg)
                            elapsed = (datetime.now() - start_time).total_seconds()
                            st.success(f"Email sent to {editable_hr_email} in {elapsed:.2f} seconds.")
                            log_email_to_file(current_username, {
                                "timestamp": str(datetime.now()),
                                "to": editable_hr_email,
                                "subject": editable_subject,
                                "body": editable_body,
                                "status": "Sent",
                                "company_name": company_name,
                                "job_title": job_title
                            })
                        except Exception as e:
                            st.error(f"Failed to send email: {e}")
                            log_email_to_file(current_username, {
                                "timestamp": str(datetime.now()),
                                "to": editable_hr_email,
                                "subject": editable_subject,
                                "body": editable_body,
                                "status": "Failed",
                                "error": str(e),
                                "company_name": company_name,
                                "job_title": job_title
                            })

    elif option == "Send to Multiple HRs":
        st.subheader("Send to Multiple HRs")
        st.write("")
        user_name = st.text_input("Your Full Name", key="bulk_user")
        company_name = st.text_input("Company Name (optional)", key="bulk_company")
        resume_file = st.file_uploader("Upload Resume (PDF only)", type=["pdf"], accept_multiple_files=False, key="bulk_resume")
        hr_file = st.file_uploader("Upload HR List (.csv/.xlsx)", type=["csv", "xlsx"], key="bulk_hrlist")
        delay = st.slider("Delay Between Emails (seconds)", 0, 10, 2, key="bulk_delay")
        st.write("")

        preview_disabled = not (user_name)
        show_preview = st.checkbox(
            "View Email Preview and Edit Before Sending",
            key="preview_bulk",
            disabled=preview_disabled
        )
        if preview_disabled:
            st.info("Fill your name to enable preview.")

        sample_hr_name = "Hiring Manager"
        sample_job_title = "Software Engineer"
        if show_preview:
            preview_template = (
                f"Subject: Application for {sample_job_title} - Resume Attached\n"
                f"To: [HR Email]\n\n"
                f"{create_email_body(sample_hr_name, sample_job_title, user_name, company_name)}"
            )
            editable_preview = st.text_area(
                "Email Preview (as received by HR) - You can edit everything below before sending:",
                value=preview_template,
                height=350,
                key="edit_preview_bulk"
            )
            editable_subject, editable_hr_email, editable_body = parse_email_preview(editable_preview)
            st.markdown("**Preview:**")
            st.markdown(f"""
                <div style="border:1px solid #ddd; padding:20px; background:#fafbfc; border-radius:6px; margin-bottom:1em;">
                <b>Subject:</b> {editable_subject}<br>
                <b>To:</b> [HR Email]<br><br>
                <pre style="white-space:pre-wrap">{editable_body}</pre>
                </div>
                <i>Attachment: {resume_file.name if resume_file else 'No file uploaded'}</i>
            """, unsafe_allow_html=True)
        else:
            editable_subject = f"Application for {sample_job_title} - Resume Attached"
            editable_body = create_email_body(sample_hr_name, sample_job_title, user_name, company_name)

        st.write("")
        send_bulk = st.button("Send Bulk Emails", key="btn_bulk")
        if send_bulk:
            errors = []
            if not user_name: errors.append("Full Name is required.")
            if not hr_file: errors.append("HR List file is required.")
            if not resume_file: errors.append("Resume file is required.")
            if errors:
                for err in errors:
                    st.error(err)
            else:
                if not current_username:
                    st.error("User not logged in. Cannot log email history.")
                else:
                    try:
                        if hr_file.name.endswith(".csv"):
                            df = pd.read_csv(hr_file)
                        else:
                            df = pd.read_excel(hr_file)
                        required_columns = ["HR Name", "HR Email"]
                        for col in required_columns:
                            if col not in df.columns:
                                st.error(f"Missing column: '{col}'")
                                st.stop()
                        sent_count = 0
                        failed = []
                        start_time = datetime.now()
                        with st.spinner("Sending bulk emails... Please wait..."):
                            for idx, row in df.iterrows():
                                hr_name = row["HR Name"]
                                hr_email = row["HR Email"]
                                job_title = row.get("Job Title", "the open position")
                                company = row.get("Company Name", company_name) or company_name
                                if not smart_validate_email(hr_email):
                                    failed.append((hr_email, "Invalid email address"))
                                    continue
                                subject = editable_subject.replace(sample_job_title, job_title)
                                body = editable_body.replace(sample_hr_name, hr_name)\
                                                    .replace(sample_job_title, job_title)\
                                                    .replace(company_name, company)
                                msg = EmailMessage()
                                msg["Subject"] = subject
                                msg["From"] = EMAIL_USER
                                msg["To"] = hr_email
                                msg["Reply-To"] = EMAIL_USER
                                msg.set_content(body, subtype="plain")
                                resume_file.seek(0)
                                msg.add_attachment(
                                    resume_file.read(),
                                    maintype="application",
                                    subtype="pdf",
                                    filename=resume_file.name
                                )
                                try:
                                    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
                                        smtp.login(EMAIL_USER, EMAIL_PASS)
                                        smtp.send_message(msg)
                                    sent_count += 1
                                    log_email_to_file(current_username, {
                                        "timestamp": str(datetime.now()),
                                        "to": hr_email,
                                        "subject": subject,
                                        "body": body,
                                        "status": "Sent",
                                        "company_name": company,
                                        "job_title": job_title
                                    })
                                    st.success(f"Sent to {hr_email}")
                                except Exception as e:
                                    failed.append((hr_email, str(e)))
                                    log_email_to_file(current_username, {
                                        "timestamp": str(datetime.now()),
                                        "to": hr_email,
                                        "subject": subject,
                                        "body": body,
                                        "status": "Failed",
                                        "error": str(e),
                                        "company_name": company,
                                        "job_title": job_title
                                    })
                                time.sleep(delay)
                        total_time = (datetime.now() - start_time).total_seconds()
                        st.success(f"Successfully sent {sent_count} email(s) in {total_time:.2f} seconds.")
                        if failed:
                            st.warning("Failed emails:")
                            for email, err in failed:
                                st.text(f"{email}: {err}")
                    except Exception as e:
                        st.error(f"Error: {e}")
# Option 3 Start
    
    elif option == "Paste LinkedIn Job Post":
        st.subheader("Paste LinkedIn Job Post")
st.write("")
user_name = st.text_input("Your Full Name", key="linkedin_user")
job_post_text = st.text_area("Paste the full LinkedIn job post")
resume_file = st.file_uploader("Upload Resume (PDF only)", type=["pdf"], accept_multiple_files=False, key="linkedin_resume")

extract = st.button("Extract Info", key="btn_linkedin_extract")
st.write("")

if extract:
    if not user_name or not job_post_text:
        st.error("Please paste the job post and enter your name.")
    else:
        with st.spinner("Extracting details from LinkedIn post..."):
            try:
                response = requests.get(
                    WEBHOOK_URL,
                    params={"text": job_post_text},
                    timeout=60
                )
                response.raise_for_status()
                raw_info = response.json()

                info = {}
                # Handle nested n8n LLM output correctly
                if isinstance(raw_info, dict):
                    content = raw_info.get("message", {}).get("content") or raw_info.get("content")
                    info = content if content else raw_info
                elif isinstance(raw_info, list):
                    first = raw_info[0]
                    if isinstance(first, dict):
                        content = first.get("message", {}).get("content") or first.get("content")
                        info = content if content else first

                # Convert HR_Name and Company_Name to Proper Case (first letter capital, rest lowercase)
                def to_proper_case(text):
                    return ' '.join([w.capitalize() for w in text.split()]) if text else ''

                st.session_state.linkedin_info = {
                    "HR_Name": to_proper_case(info.get("HR_Name", "")),
                    "Email_Address": info.get("Email_Address", ""),
                    "Company_Name": to_proper_case(info.get("Company_Name", "")),
                    "Job_Profile_Name": info.get("Job_Profile_Name", [])
                }
                st.session_state.edit = True

            except requests.exceptions.RequestException as e:
                st.error(f"Error calling webhook: {e}")

if st.session_state.get("edit") and "linkedin_info" in st.session_state:
    info = st.session_state.linkedin_info

    hr_name = st.text_input("HR First Name", value=info.get("HR_Name", ""), key="linkedin_hrname")
    hr_email = st.text_input("HR Email", value=info.get("Email_Address", ""), key="linkedin_hremail")
    company_name = st.text_input("Company Name (optional)", value=info.get("Company_Name", ""), key="linkedin_company")

    job_profiles = info.get("Job_Profile_Name", [])
    if isinstance(job_profiles, str):
        job_profiles = [job_profiles]

    selected_job = st.selectbox(
        "Select Job Title",
        options=job_profiles + ["Other"],
        key="linkedin_jobtitle"
    )

    manual_job = ""
    if selected_job == "Other":
        manual_job = st.text_input("Enter Custom Job Title", key="linkedin_custom_jobtitle")

    job_title = manual_job if manual_job else selected_job

    preview_disabled_linkedin = not (user_name and hr_name and hr_email and job_title and smart_validate_email(hr_email))
    show_preview = st.checkbox(
        "View Email Preview and Edit Before Sending",
        key="preview_linkedin",
        disabled=preview_disabled_linkedin
    )
    if preview_disabled_linkedin:
        st.info("Fill all required fields above (except resume) to enable preview.")

    if show_preview:
        preview_template = (
            f"Subject: Application for {job_title} - Resume Attached\n"
            f"To: {hr_email}\n\n"
            f"{create_email_body(hr_name, job_title, user_name, company_name)}"
        )

        editable_preview = st.text_area(
            "Email Preview (as received by HR) - You can edit everything below before sending:",
            value=preview_template,
            height=350,
            key="edit_preview_linkedin"
        )

        editable_subject, editable_hr_email, editable_body = parse_email_preview(editable_preview)

        st.markdown("**Preview:**")
        st.markdown(f"""
            <div style="border:1px solid #ddd; padding:20px; background:#fafbfc; border-radius:6px; margin-bottom:1em;">
                <b>Subject:</b> {editable_subject}<br>
                <b>To:</b> {editable_hr_email}<br><br>
                <pre style="white-space:pre-wrap">{editable_body}</pre>
            </div>
            <i>Attachment: {resume_file.name if resume_file else 'No file uploaded'}</i>
        """, unsafe_allow_html=True)
    else:
        editable_hr_email = hr_email
        editable_subject = f"Application for {job_title} - Resume Attached"
        editable_body = create_email_body(hr_name, job_title, user_name, company_name)

    st.write("")

    if resume_file:
        if st.button("Send Email", key="btn_send_linkedin"):
            errors = []
            if not user_name: errors.append("Full Name is required.")
            if not hr_email: errors.append("HR Email is required.")
            if not smart_validate_email(hr_email): errors.append("HR Email is invalid.")
            if not resume_file: errors.append("Resume file is required.")

            if errors:
                for err in errors:
                    st.error(err)
            else:
                if not current_username:
                    st.error("User not logged in. Cannot log email history.")
                else:
                    with st.spinner("Sending email..."):
                        start_time = datetime.now()
                        msg = EmailMessage()
                        msg["Subject"] = editable_subject
                        msg["From"] = EMAIL_USER
                        msg["To"] = editable_hr_email
                        msg["Reply-To"] = EMAIL_USER
                        msg.set_content(editable_body, subtype="plain")

                        resume_file.seek(0)
                        msg.add_attachment(
                            resume_file.read(),
                            maintype="application",
                            subtype="pdf",
                            filename=resume_file.name
                        )

                        try:
                            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
                                smtp.login(EMAIL_USER, EMAIL_PASS)
                                smtp.send_message(msg)
                                elapsed = (datetime.now() - start_time).total_seconds()
                                st.success(f"Email sent to {editable_hr_email} in {elapsed:.2f} seconds.")
                                log_email_to_file(current_username, {
                                    "timestamp": str(datetime.now()),
                                    "to": editable_hr_email,
                                    "subject": editable_subject,
                                    "body": editable_body,
                                    "status": "Sent",
                                    "company_name": company_name,
                                    "job_title": job_title
                                })
                                st.session_state.edit = False
                        except Exception as e:
                            st.error(f"Failed to send email: {e}")
                            log_email_to_file(current_username, {
                                "timestamp": str(datetime.now()),
                                "to": editable_hr_email,
                                "subject": editable_subject,
                                "body": editable_body,
                                "status": "Failed",
                                "error": str(e),
                                "company_name": company_name,
                                "job_title": job_title
                            })
    else:
        st.info("Please upload your resume to send the email.")


# --- Tab 2: History ---
with tabs[1]:
    st.header("Email History")
    st.write("View all emails sent using this tool. You can expand to see full details for each email.")
    st.write("")
    if current_username:
        history = get_history_from_file(current_username)
        if not history:
            st.info("No emails sent yet for this user.")
        else:
            df = pd.DataFrame(history)
            
            # --- MODIFIED CODE HERE ---
            all_columns = ["timestamp", "to", "subject", "company_name", "job_title", "status"]
            # Get only the columns that actually exist in the DataFrame
            existing_columns = [col for col in all_columns if col in df.columns]

            st.dataframe(df[existing_columns].sort_values("timestamp", ascending=False), use_container_width=True)
            # --- END MODIFIED CODE ---

            with st.expander("Show Full Details"):
                st.dataframe(df, use_container_width=True)
    else:
        st.info("Please log in to view email history.")


# --- Tab 3: Analytics ---
with tabs[2]:
    st.header("Analytics")
    st.write("Get a quick overview of your email activity.")
    st.write("")
    if current_username:
        analytics = get_analytics_from_file(current_username)
        st.metric("Total Emails", analytics["total"])
        st.metric("Sent", analytics["sent"])
        st.metric("Failed", analytics["failed"])
    else:
        st.info("Please log in to view analytics.")

# --- Tab 4: About ---
with tabs[3]:
    st.header("About")
    st.write("")
    st.markdown("""
    **Automated Resume Email Tool**
    Created by Ankush Agarwal.
    All rights reserved.
    """)
    st.markdown("""
    **Features:**
    - Send personalized job application emails (single or bulk)
    - Email preview and editing
    - History and analytics
    - Smart error handling

    **About Me:**
    Hi, I'm Ankush Agarwal, a passionate Product Manager focused on building productivity tools that make your job search and workflow easier.
    This tool was created to help job seekers save time and apply to jobs more efficiently, with less manual effort and more confidence.
    If you have feedback or suggestions, feel free to reach out!
    """)

# --- Footer ---
st.markdown("""
    <hr>
    <div style='text-align:center; color: #888; font-size: 1em; margin-top: 2em;'>
        Created by <b>Ankush Agarwal</b> &nbsp;|&nbsp; All rights reserved
    </div>
""", unsafe_allow_html=True)