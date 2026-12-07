"""Optional Groq answers grounded in retrieved chunks."""

from groq import Groq

from src.config import GROQ_API_KEY, GROQ_MODEL
from src.guardrails import format_cited


class GroqAnswerError(Exception):
    """Groq was requested but could not answer."""


def groq_available():
    return bool(GROQ_API_KEY)


def answer_with_groq(question, hits):
    """Ask Groq using only retrieved text. Citation comes from chunk metadata."""
    if not hits:
        raise GroqAnswerError("No retrieved chunks to ground the answer.")
    if not GROQ_API_KEY:
        raise GroqAnswerError("GROQ_API_KEY is missing. Add it to .env and set USE_LLM=true.")

    context = _format_context(hits)
    client = Groq(api_key=GROQ_API_KEY)
    try:
        completion = client.chat.completions.create(
            model=GROQ_MODEL,
            temperature=0,
            max_tokens=200,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {
                    "role": "user",
                    "content": f"QUESTION:\n{question}\n\nCONTEXT:\n{context}",
                },
            ],
        )
    except Exception as exc:
        raise GroqAnswerError(
            f"Groq API error for model {GROQ_MODEL!r}: {exc}"
        ) from exc
    body = (completion.choices[0].message.content or "").strip()
    if not body:
        raise GroqAnswerError("Empty Groq response.")
    if body.strip().upper() == "NOT_FOUND":
        raise GroqAnswerError("Model said the fact is not in the context.")

    hit = hits[0]
    return format_cited(
        _cap_sentences(body),
        hit["metadata"]["source_url"],
        hit["metadata"].get("fetched_at"),
    )


_SYSTEM = """You answer HDFC mutual fund factual questions for a class demo.
Rules:
- Use ONLY the CONTEXT below. Do not use outside knowledge.
- Maximum 3 short sentences.
- Facts only. No buy/sell advice or recommendations.
- Do not compute or compare investment returns.
- If the CONTEXT does not contain the answer, reply with exactly: NOT_FOUND
- Do not include URLs in your reply (the app adds the citation)."""


def _format_context(hits):
    blocks = []
    for index, hit in enumerate(hits, start=1):
        meta = hit["metadata"]
        blocks.append(
            f"[{index}] scheme={meta.get('scheme_name')} section={meta.get('section')}\n"
            f"{hit['text']}"
        )
    return "\n\n".join(blocks)


def _cap_sentences(text):
    import re

    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text) if p.strip()]
    return " ".join(parts[:3])