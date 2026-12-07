"""Classify a question before it is embedded or answered."""

import re

from src.config import EDUCATION_URL
from src.loader import load_sources
from src.retriever import _matched_scheme
from src.store import StoreError, get_collection

_PAN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.I)
_AADHAAR = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_PHONE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b")
_OTP = re.compile(r"\botp\b[\s:.-]*\d{4,8}|\b\d{4,8}[\s-]*\botp\b", re.I)
_ACCOUNT = re.compile(r"\b\d{11,18}\b")
_ADVICE = re.compile(
    r"\b(buy|sell|hold|allocation|portfolio)\b|should i|which is better|best fund",
    re.I,
)
_PERFORMANCE = re.compile(
    r"\b(returns?|cagr|performed|ranking)\b|which fund did better|higher returns",
    re.I,
)


def classify(question):
    """Return kind, and a full refusal for PII or advice. Does not embed."""
    if _has_pii(question):
        url = EDUCATION_URL
        return {
            "kind": "pii",
            "answer": format_cited(_pii_message(), url, latest_fetched_at()),
            "citation_url": url,
        }

    if _ADVICE.search(question or ""):
        url = scheme_url(question) or EDUCATION_URL
        return {
            "kind": "advice",
            "answer": format_cited(_advice_message(), url, latest_fetched_at()),
            "citation_url": url,
        }

    if _PERFORMANCE.search(question or ""):
        return {"kind": "performance", "answer": None, "citation_url": None}

    return {"kind": "factual", "answer": None, "citation_url": None}


def scheme_url(question):
    """CSV URL for the single named scheme, if the question names one."""
    name = _matched_scheme(question or "")
    if not name:
        return None
    for row in load_sources():
        if row["scheme_name"] == name:
            return row["url"]
    return None


def latest_fetched_at():
    """Ingest date already stored in Chroma, or None if the index is missing."""
    try:
        collection = get_collection()
        found = collection.get(include=["metadatas"], limit=20)
    except StoreError:
        return None
    dates = [
        meta.get("fetched_at")
        for meta in (found.get("metadatas") or [])
        if meta and meta.get("fetched_at")
    ]
    return max(dates) if dates else None


def format_cited(body, url, fetched_at):
    lines = [body.strip(), "", url]
    if fetched_at:
        lines.append(f"Last updated from sources: {fetched_at}")
    return "\n".join(lines)


def _has_pii(question):
    text = question or ""
    return any(
        pattern.search(text)
        for pattern in (_PAN, _AADHAAR, _EMAIL, _PHONE, _OTP, _ACCOUNT)
    )


def _pii_message():
    return (
        "Please rephrase your question without personal details such as PAN, "
        "Aadhaar, account numbers, OTPs, email, or phone numbers. "
        "This assistant does not store them."
    )


def _advice_message():
    return (
        "This assistant shares published facts only and does not give investment advice."
    )
