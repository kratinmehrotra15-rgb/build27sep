"""One-page facts-only demo. Does not fetch pages or store the chat."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from src.query import answer

HEADING = "HDFC Fund Assistant"
SUBTITLE = (
    "Clear, cited answers across five HDFC Direct Growth schemes. "
    "No opinions—only what appears in our indexed sources."
)
DISCLAIMER = "Facts-only. No investment advice."

SCHEMES = (
    "Large Cap",
    "Flexi Cap",
    "ELSS",
    "Small Cap",
    "Balanced Advantage",
)

SUGGESTED_QUESTIONS = (
    "What is the expense ratio of HDFC Large Cap Fund Direct Growth?",
    "What is the lock-in period of HDFC ELSS Tax Saver Fund?",
    "What is the minimum SIP for HDFC Small Cap Fund Direct Growth?",
    "What is the exit load of HDFC Equity Fund Direct Growth?",
    "Who is the fund manager of HDFC Flexi Cap direct?",
    "What is the fund size of HDFC Large Cap fund direct growth?",
    "What is the expense ratio of HDFC Balanced Advantage Fund Direct Growth?",
    "What is the benchmark of HDFC ELSS Tax Saver Fund?",
    "What is the minimum SIP for HDFC ELSS Tax Saver Fund?",
    "What is the expense ratio of HDFC Small Cap Fund Direct Growth?",
    "What is the risk level of HDFC Balanced Advantage Fund?",
    "What is the exit load of HDFC Large Cap Fund Direct Growth?",
)

_UI_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', system-ui, -apple-system, sans-serif;
    -webkit-font-smoothing: antialiased;
}

.stApp {
    background: #ffffff;
    color: #1f1635;
}

.block-container {
    padding-top: 2.75rem;
    padding-bottom: 4rem;
    max-width: 720px;
}

.hero-accent {
    height: 3px;
    width: 3.5rem;
    margin: 0 0 1.35rem;
    border-radius: 2px;
    background: linear-gradient(90deg, #d4a5b8, #b8a4d4);
}

.hero-title {
    margin: 0;
    font-size: clamp(1.85rem, 4.5vw, 2.35rem);
    font-weight: 700;
    letter-spacing: -0.03em;
    line-height: 1.15;
    background: linear-gradient(118deg, #9d4b6b 8%, #6b4d8a 92%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}

.hero-sub {
    margin: 0.85rem 0 0;
    font-size: 1rem;
    font-weight: 400;
    line-height: 1.65;
    color: #5c5470;
    max-width: 36rem;
}

.hero-meta {
    margin: 1.1rem 0 0;
    font-size: 0.8125rem;
    font-weight: 500;
    letter-spacing: 0.02em;
    color: #8a8299;
}

.scheme-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin: 1.75rem 0 2.25rem;
    padding-bottom: 2rem;
    border-bottom: 1px solid #f0ecf4;
}

.scheme-chip {
    padding: 0.32rem 0.72rem;
    border-radius: 6px;
    font-size: 0.75rem;
    font-weight: 500;
    color: #6a5f7a;
    background: #faf9fc;
    border: 1px solid #ebe6f2;
}

.section-head {
    margin: 0 0 1rem;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #8a8299;
}

.section-head strong {
    color: #4a405c;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: none;
    font-size: 0.95rem;
}

div[data-testid="stTextInput"] label { display: none; }

/* Suggested questions: tertiary = light label; still styled as quiet chips */
div[data-testid="column"] .stButton > button,
div[data-testid="column"] .stButton > button[kind="tertiary"] {
    width: 100%;
    font-weight: 500 !important;
    font-size: 0.8125rem !important;
    line-height: 1.45 !important;
    text-align: left !important;
    white-space: normal !important;
    height: auto !important;
    min-height: 2.65rem !important;
    padding: 0.62rem 0.8rem !important;
    border-radius: 8px !important;
    color: #3d3450 !important;
    background-color: #ffffff !important;
    border: 1px solid #e8e2ef !important;
    box-shadow: none !important;
    transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

div[data-testid="column"] .stButton > button p,
div[data-testid="column"] .stButton > button span,
div[data-testid="column"] .stButton > button div {
    color: #3d3450 !important;
}

div[data-testid="column"] .stButton > button:hover,
div[data-testid="column"] .stButton > button:focus-visible {
    background-color: #fbf9fd !important;
    border-color: #cfc4e0 !important;
    color: #2a2238 !important;
}

div[data-testid="column"] .stButton > button:hover p,
div[data-testid="column"] .stButton > button:hover span,
div[data-testid="column"] .stButton > button:focus-visible p {
    color: #2a2238 !important;
}

div[data-testid="stHorizontalBlock"]:has(.stButton) {
    gap: 0.5rem;
}

.search-label {
    margin: 2rem 0 0.75rem;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #8a8299;
}

div[data-testid="stForm"] {
    border: none;
    padding: 0;
    background: transparent;
    box-shadow: none;
}

div[data-testid="stForm"] input {
    border-radius: 8px !important;
    border: 1px solid #e0dae8 !important;
    font-weight: 400 !important;
    font-size: 0.9375rem !important;
    background: #ffffff !important;
    padding: 0.65rem 0.85rem !important;
}

div[data-testid="stForm"] input:focus {
    border-color: #b8a4d4 !important;
    box-shadow: 0 0 0 3px rgba(184, 164, 212, 0.2) !important;
}

div[data-testid="stForm"] button {
    margin-top: 0.5rem;
    font-weight: 600 !important;
    font-size: 0.875rem !important;
    letter-spacing: 0.01em !important;
    text-transform: none !important;
    border-radius: 8px !important;
    background: linear-gradient(135deg, #8f5f72, #7560a0) !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0.55rem 1rem !important;
    color: #ffffff !important;
}

div[data-testid="stForm"] button p,
div[data-testid="stForm"] button span {
    color: #ffffff !important;
}

div[data-testid="stForm"] button:hover {
    filter: brightness(1.04);
}

.answer-label {
    margin: 2rem 0 0.65rem;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #8a8299;
}

.answer-card {
    padding: 1.15rem 1.2rem 1.15rem 1.35rem;
    border-radius: 10px;
    background: #faf9fc;
    border: 1px solid #ede9f3;
    border-left: 3px solid;
    border-left-color: #c4a8bc;
    font-weight: 400;
    font-size: 0.9375rem;
    color: #352d45;
    line-height: 1.7;
}

.answer-card a {
    font-weight: 500;
    color: #6b5088;
    text-decoration: none;
    border-bottom: 1px solid rgba(107, 80, 136, 0.25);
}

.answer-card a:hover {
    color: #524068;
}

.footer-note {
    margin-top: 3rem;
    padding-top: 1.25rem;
    border-top: 1px solid #f0ecf4;
    text-align: center;
    font-weight: 400;
    font-size: 0.75rem;
    color: #a39aad;
    letter-spacing: 0.02em;
}
</style>
"""


def _ask(question):
    st.session_state.draft = question
    with st.spinner("Looking that up…"):
        st.session_state.result = answer(question)


def _render_html(text):
    import html

    blocks = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("http://") or stripped.startswith("https://"):
            safe = html.escape(stripped)
            blocks.append(
                f'<a href="{safe}" target="_blank" rel="noopener noreferrer">{safe}</a>'
            )
        elif stripped:
            blocks.append(html.escape(stripped))
    inner = "<br><br>".join(blocks)
    st.markdown(f'<div class="answer-card">{inner}</div>', unsafe_allow_html=True)


def _hero_html():
    chips = "".join(f'<span class="scheme-chip">{name}</span>' for name in SCHEMES)
    return f"""
    <div class="hero-accent"></div>
    <h1 class="hero-title">{HEADING}</h1>
    <p class="hero-sub">{SUBTITLE}</p>
    <p class="hero-meta">{DISCLAIMER}</p>
    <div class="scheme-row">{chips}</div>
    """


st.set_page_config(
    page_title="HDFC Fund Assistant",
    page_icon="◆",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(_UI_CSS, unsafe_allow_html=True)
st.markdown(_hero_html(), unsafe_allow_html=True)

if "draft" not in st.session_state:
    st.session_state.draft = ""
if "result" not in st.session_state:
    st.session_state.result = ""

count = len(SUGGESTED_QUESTIONS)
st.markdown(
    f'<p class="section-head">Suggested questions · <strong>{count} examples</strong></p>',
    unsafe_allow_html=True,
)

cols_per_row = 2
for row_start in range(0, len(SUGGESTED_QUESTIONS), cols_per_row):
    row = SUGGESTED_QUESTIONS[row_start : row_start + cols_per_row]
    columns = st.columns(cols_per_row, gap="small")
    for column, example in zip(columns, row):
        with column:
            st.button(
                example,
                key=f"suggest_{row_start}_{hash(example) % 10_000}",
                type="tertiary",
                use_container_width=True,
                on_click=_ask,
                args=(example,),
            )

st.markdown('<p class="search-label">Your question</p>', unsafe_allow_html=True)

with st.form("question_form", clear_on_submit=False):
    st.text_input(
        "Question",
        key="draft",
        placeholder="Ask about expense ratio, SIP, lock-in, fund manager…",
        label_visibility="collapsed",
    )
    submitted = st.form_submit_button("Ask", type="primary", use_container_width=True)

if submitted and st.session_state.draft.strip():
    with st.spinner("Looking that up…"):
        st.session_state.result = answer(st.session_state.draft.strip())

if st.session_state.result:
    st.markdown('<p class="answer-label">Answer</p>', unsafe_allow_html=True)
    _render_html(st.session_state.result)

st.markdown(
    "<p class='footer-note'>Indexed Groww pages · Direct Growth plans only</p>",
    unsafe_allow_html=True,
)