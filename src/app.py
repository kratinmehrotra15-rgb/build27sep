"""One-page facts-only demo. Does not fetch pages or store the chat."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from src.query import answer

WELCOME = (
    "Facts-only assistant for five HDFC Mutual Fund schemes: "
    "HDFC Large Cap, HDFC Flexi Cap (Equity Fund), HDFC ELSS Tax Saver, "
    "HDFC Small Cap, and HDFC Balanced Advantage."
)
DISCLAIMER = "Facts-only. No investment advice."
EXAMPLES = (
    "What is the expense ratio of HDFC Large Cap Fund Direct Growth?",
    "What is the lock-in period of HDFC ELSS Tax Saver Fund?",
    "What is the minimum SIP for HDFC Small Cap Fund?",
)


def _ask(question):
    st.session_state.draft = question
    st.session_state.result = answer(question)


def _render(text):
    lines = []
    for line in text.splitlines():
        if line.startswith("http://") or line.startswith("https://"):
            lines.append(f"[Source]({line})")
        else:
            lines.append(line)
    st.markdown("\n\n".join(lines))


st.set_page_config(page_title="HDFC scheme facts", page_icon=":mag:")
st.write(WELCOME)
st.info(DISCLAIMER)

if "draft" not in st.session_state:
    st.session_state.draft = ""
if "result" not in st.session_state:
    st.session_state.result = ""

for example in EXAMPLES:
    st.button(example, on_click=_ask, args=(example,))

with st.form("question_form"):
    st.text_input("Question", key="draft")
    submitted = st.form_submit_button("Ask")

if submitted:
    st.session_state.result = answer(st.session_state.draft)

if st.session_state.result:
    _render(st.session_state.result)
