"""Answers from retrieved chunks. Extractive first; optional Groq second."""

import re

from src.config import EDUCATION_URL
from src.guardrails import format_cited, latest_fetched_at, scheme_url

# (fact_id, question pattern, chunk must contain)
_FACTS = (
    ("expense-ratio", re.compile(r"expense ratio", re.I), re.compile(r"expense ratio", re.I)),
    ("exit-load", re.compile(r"exit load", re.I), re.compile(r"exit load", re.I)),
    (
        "minimum-sip",
        re.compile(r"minimum sip|min\.?\s*for sip|\bmin(?:imum)?\b.{0,12}\bsip\b|\bsip\b", re.I),
        re.compile(r"minimum sip|min\.?\s*for sip", re.I),
    ),
    ("lock-in", re.compile(r"lock-?\s*in", re.I), re.compile(r"lock-?\s*in", re.I)),
    ("riskometer", re.compile(r"riskometer|\brisk\b", re.I), re.compile(r"riskometer|\brisk\b", re.I)),
    ("benchmark", re.compile(r"benchmark", re.I), re.compile(r"benchmark", re.I)),
    (
        "statement-tax",
        re.compile(r"capital gain|statement|tax", re.I),
        re.compile(r"capital gain|statement|tax", re.I),
    ),
    (
        "fund-size",
        re.compile(r"fund size|\baum\b|assets under", re.I),
        re.compile(r"fund size|\baum\b", re.I),
    ),
    (
        "fund-manager",
        re.compile(r"fund manager|fund management|who manages|who\s+is\s+the\s+.+manager", re.I),
        re.compile(r"fund manager|fund management|current fund manager", re.I),
    ),
)

_CURRENT_MANAGER = re.compile(
    r"([A-Z][\w.]+\s+[A-Z][\w.]+)\s+is\s+the\s+Current\s+Fund\s+Manager[^.]*\.",
    re.I,
)
_NUMERIC_FACTS = frozenset(
    {"expense-ratio", "exit-load", "minimum-sip", "lock-in", "fund-size"}
)


def answer_from_hits(question, hits):
    """Grounded answer: try extractive match first, then optional Groq."""
    hit = _pick_hit(question, hits)
    if hit is not None:
        return format_cited(
            _render_hit(question, hit),
            hit["metadata"]["source_url"],
            hit["metadata"].get("fetched_at"),
        )

    from src.config import USE_LLM
    from src.groq_llm import GroqAnswerError, answer_with_groq, groq_available

    if USE_LLM and groq_available():
        try:
            return answer_with_groq(question, hits)
        except GroqAnswerError as exc:
            import sys

            print(f"[Groq fallback] {exc}", file=sys.stderr)

    fetched = hits[0]["metadata"].get("fetched_at") if hits else None
    fetched = fetched or latest_fetched_at()
    return format_cited(
        "Not found in the indexed sources.",
        scheme_url(question) or (hits[0]["metadata"]["source_url"] if hits else EDUCATION_URL),
        fetched,
    )


def _pick_hit(question, hits):
    match = _match_fact(question)
    if match is None:
        return None
    fact_id, hit_pattern = match
    candidates = []
    for hit in hits:
        if not hit_pattern.search(hit["text"]):
            continue
        candidates.append((_rank_hit(fact_id, hit), hit["distance"], hit))
    if not candidates:
        return None
    candidates.sort(key=lambda row: (row[0], row[1]))
    return candidates[0][2]


def _match_fact(question):
    for fact_id, question_pattern, hit_pattern in _FACTS:
        if question_pattern.search(question or ""):
            return fact_id, hit_pattern
    return None


def _rank_hit(fact_id, hit):
    text = hit["text"].lower()
    if fact_id == "fund-manager":
        if "current fund manager" in text:
            return 0
        if "fund management" in text:
            return 1
        return 2
    if fact_id in _NUMERIC_FACTS and re.search(r"\d|₹", hit["text"]):
        return 0
    if fact_id in _NUMERIC_FACTS:
        return 1
    return 0


def _render_hit(question, hit):
    match = _match_fact(question)
    fact_id = match[0] if match else None
    text = hit["text"]

    if fact_id == "fund-manager":
        sentence = _current_manager_sentence(text)
        if sentence:
            return sentence
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for index, line in enumerate(lines):
            if line.lower() == "fund management" and index + 1 < len(lines):
                name = lines[index + 1]
                if re.match(r"^[A-Z]", name):
                    return f"The fund manager is {name}."
        return _three_sentences(text)

    if fact_id == "fund-size":
        raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
        for index, line in enumerate(raw_lines):
            if "fund size" in line.lower():
                value = raw_lines[index + 1] if index + 1 < len(raw_lines) else ""
                if value and re.search(r"₹|\d", value):
                    scheme = raw_lines[0]
                    return f"{scheme}. {line}. {value}."
        return _three_sentences(text)

    return _three_sentences(text)


def _current_manager_sentence(text):
    found = _CURRENT_MANAGER.search(text)
    if found:
        return found.group(0).strip()
    return None


def _three_sentences(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) <= 3:
        pieces = lines
    else:
        protected = re.sub(
            r"\b(Min|Mr|Mrs|Rs|Dr|No)\.",
            lambda m: m.group(0)[:-1] + "<dot>",
            text,
        )
        pieces = [
            piece.strip()
            for piece in re.split(r"\n+|(?<=[.!?])\s+", protected)
            if piece.strip()
        ][:3]
        pieces = [piece.replace("<dot>", ".") for piece in pieces]
    sentences = []
    for piece in pieces:
        if piece[-1:] not in ".!?":
            piece += "."
        sentences.append(piece)
    return " ".join(sentences)