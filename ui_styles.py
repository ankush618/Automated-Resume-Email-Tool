# import streamlit as st

# def apply_custom_styles():
#     st.set_page_config(page_title="AI Resume Sender", page_icon="📤", layout="centered")

#     st.markdown("""
#         <style>
#         html, body {
#             background-color: #f8f4ee;
#             font-family: 'Segoe UI', sans-serif;
#         }
#         .block-container {
#             padding-top: 2rem;
#             padding-bottom: 2rem;
#         }
#         h1, h2, h3, h4 {
#             color: #d35400;
#         }
#         .stTextInput input,
#         .stTextArea textarea,
#         .stFileUploader,
#         .stSelectbox,
#         .stSlider,
#         .stRadio {
#             background-color: #ffffff !important;
#             border: 1px solid #e0d8ce !important;
#             border-radius: 10px !important;
#             padding: 0.5rem;
#         }
#         .stButton>button {
#             background-color: #e67e22;
#             color: white;
#             border-radius: 10px;
#             padding: 0.6rem 1.2rem;
#             font-weight: 600;
#             border: none;
#             transition: background-color 0.3s ease;
#         }
#         .stButton>button:hover {
#             background-color: #d35400;
#         }
#         .stMarkdown p {
#             color: #5a524c;
#             font-size: 1.05rem;
#         }
#         .stRadio>div>label {
#             font-weight: 500;
#             color: #4d4036;
#         }
#         .stSpinner {
#             font-weight: 500;
#             font-size: 1.1rem;
#         }
#         .stSuccess, .stError, .stWarning, .stInfo {
#             border-radius: 8px;
#             padding: 1rem;
#         }
#         .css-1r6slb0 {
#             background-color: #fff8f0 !important;
#         }
#         </style>
#     """, unsafe_allow_html=True)

#     st.markdown(
#         """
#         <div style="text-align: center; margin-bottom: 1rem;">
#             <h1 style="margin-bottom: 0.2rem;">📤 AI-Powered Resume Mailer</h1>
#             <p style="font-size: 1.1rem; color: #7f8c8d;">✨ Automate and personalize your job applications with elegance</p>
#         </div>
#         """,
#         unsafe_allow_html=True
#     )


import streamlit as st
import re
from difflib import get_close_matches

# Apply light warm custom styles
def apply_custom_styles():
    st.markdown("""
    <style>
        body, .stApp {
            background-color: #fefbf6;
            font-family: 'Segoe UI', sans-serif;
            color: #333;
        }
        h1, h2, h3, h4 {
            color: #4b4b4b;
        }
        div.stButton > button {
            background-color: #ffd580;
            color: #000;
            font-weight: 600;
            border-radius: 8px;
            padding: 0.5rem 1rem;
            transition: background-color 0.3s ease;
        }
        div.stButton > button:hover {
            background-color: #ffc04d;
        }
        .stTextInput > div > input,
        .stTextArea > div > textarea,
        .stSelectbox > div {
            background-color: #fffdf7;
            border-radius: 8px;
            border: 1px solid #e0e0e0;
        }
        .confidence-scores {
            font-size: 0.9rem;
            color: #888;
            padding-left: 8px;
        }
        .stFileUploader {
            background-color: #fff8e1;
            border: 1px dashed #e0c080;
            padding: 1rem;
            border-radius: 12px;
        }
    </style>
    """, unsafe_allow_html=True)

# Common job titles list
COMMON_TITLES = [
    "Product Manager", "Assistant Product Manager", "Business Analyst",
    "Consultant", "Associate Consultant", "Functional Consultant", "Data Analyst",
    "Software Engineer", "Project Manager", "Marketing Manager", "Operations Manager",
    "Sales Executive", "UI/UX Designer", "HR Executive", "Recruiter"
]

# AI-inspired matching logic with confidence scoring
def match_job_titles(text):
    from difflib import get_close_matches

    cleaned_text = text.lower()
    title_candidates = set()

    # Pattern: look for phrases after 'hiring', 'looking for', etc.
    patterns = [
        r"(?:we\s(?:are|'re)?\s?(?:hiring|looking for)[^.:!]*?)\b(?:as|for|to be)?\s+(?P<title>[A-Za-z\s/&\-]+)",
        r"(?:openings|role(?:s)?\s(?:like|such as)[^.:]*)",
        r"(?:join\sour\s(?:team|organization)[^.:]*)"
    ]

    for pattern in patterns:
        for match in re.finditer(pattern, cleaned_text):
            chunk = match.group()
            candidates = re.split(r",|/|\\n|\\||and|&|–|-", chunk)
            for c in candidates:
                t = c.strip().title()
                if 3 <= len(t) <= 60:
                    title_candidates.add(t)

    # Now match against common known titles
    scored = {}
    for candidate in title_candidates:
        best = get_close_matches(candidate, COMMON_TITLES, n=1, cutoff=0.6)
        if best:
            scored[best[0]] = max(scored.get(best[0], 0), 80)
        else:
            scored[candidate] = max(scored.get(candidate, 0), 60)

    # Bonus: keyword overlap scoring
    words = set(re.findall(r'\b\w+\b', cleaned_text))
    for title in COMMON_TITLES:
        if set(title.lower().split()) & words:
            scored[title] = max(scored.get(title, 0), 50)

    return sorted(scored.items(), key=lambda x: -x[1])
