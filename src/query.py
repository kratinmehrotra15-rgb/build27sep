"""Question in, cited answer out. PII and advice never reach retrieval."""

import importlib
import sys

from src.guardrails import classify, format_cited, latest_fetched_at, scheme_url
from src.config import EDUCATION_URL

_PIPELINE = "extractive-first, Groq optional backup"

_PERFORMANCE = (
    "This assistant does not calculate or compare returns. "
    "Published figures are on the scheme page."
)


def answer(question):
    """Run guardrails, then retrieval, then a grounded answer."""
    decision = classify(question)
    if decision["kind"] in {"pii", "advice"}:
        return decision["answer"]

    retriever = importlib.reload(importlib.import_module("src.retriever"))
    try:
        hits = retriever.retrieve(question)
    except retriever.RetrieverError:
        return "Index not found. Run python -m src.ingest"

    if decision["kind"] == "performance":
        return _performance_answer(question, hits)

    answerer = importlib.reload(importlib.import_module("src.answerer"))
    return answerer.answer_from_hits(question, hits)


def _performance_answer(question, hits):
    if hits:
        url = hits[0]["metadata"]["source_url"]
        fetched = hits[0]["metadata"].get("fetched_at")
    else:
        url = scheme_url(question) or EDUCATION_URL
        fetched = latest_fetched_at()
    return format_cited(_PERFORMANCE, url, fetched)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        return _chat_loop()
    if args == ["--chat"] or args == ["-i"]:
        return _chat_loop()
    print(answer(" ".join(args)))
    return 0


def _chat_loop():
    from src.config import GROQ_API_KEY, USE_LLM

    groq = "on (backup only)" if USE_LLM and GROQ_API_KEY else "off"
    print(f"HDFC facts-only chat — {_PIPELINE}; Groq {groq}")
    print('Type a question, or "quit" to exit.\n')
    while True:
        try:
            question = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not question:
            continue
        if question.lower() in {"quit", "exit", "q"}:
            return 0
        print()
        print(answer(question))
        print()


if __name__ == "__main__":
    raise SystemExit(main())