"""Split a loaded scheme page into section-sized chunks."""

import re

TARGET_CHARS = 500
HARD_CAP = 800
OVERLAP_MIN = 50
OVERLAP_MAX = 80

# Short lines that start a labeled fact.
_HEADINGS = (
    ("expense-ratio", re.compile(r"^expense ratio\b", re.I)),
    ("exit-load", re.compile(r"^exit load\b", re.I)),
    ("minimum-sip", re.compile(r"^(min\.?\s*for sip|minimum sip)\b", re.I)),
    ("lock-in", re.compile(r"lock-?in", re.I)),
    ("riskometer", re.compile(
        r"^(riskometer|(very |moderately )?high risk|moderate risk|low to moderate risk|low risk)\b",
        re.I,
    )),
    ("benchmark", re.compile(r"^(fund benchmark|benchmark)\b", re.I)),
    ("fund-size", re.compile(r"^fund size\s*\(?aum\)?", re.I)),
    ("statement-tax", re.compile(r"^(tax implication|tax|stamp duty|capital gains?)\b", re.I)),
)

# Longer lines that already contain a fact, so they stay intact.
_FACT_LINES = (
    ("exit-load", re.compile(r"exit load", re.I)),
    ("minimum-sip", re.compile(r"minimum sip|min\.?\s*for sip", re.I)),
    ("lock-in", re.compile(r"lock-?in", re.I)),
    ("expense-ratio", re.compile(r"expense ratio", re.I)),
    ("benchmark", re.compile(r"benchmark", re.I)),
    ("statement-tax", re.compile(r"capital gains?|tax implication|statement", re.I)),
    ("riskometer", re.compile(r"riskometer|very high risk|high risk", re.I)),
    ("fund-size", re.compile(r"fund size|\baum\b", re.I)),
)


def chunk_document(doc):
    """Turn one loaded document into chunks. The URL stays in metadata."""
    scheme_name = doc["scheme_name"]
    prefix = scheme_name + "\n"
    scheme_slug = _slug(scheme_name)
    counters = {}
    chunks = []

    for section, body in _blocks(doc["text"]):
        for part in _split_body(body, len(prefix)):
            text = prefix + part
            index = counters.get(section, 0)
            counters[section] = index + 1
            chunks.append(
                {
                    "id": f"{scheme_slug}-{section}-{index}",
                    "text": text,
                    "metadata": {
                        "source_url": doc["source_url"],
                        "scheme_name": scheme_name,
                        "category": doc["category"],
                        "section": section,
                        "fetched_at": doc["fetched_at"],
                    },
                }
            )
    return chunks


def chunk_corpus(docs):
    """Chunk each document. A chunk never mixes two schemes."""
    chunks = []
    for doc in docs:
        chunks.extend(chunk_document(doc))
    return chunks


def _blocks(text):
    """Labeled fact blocks, then overview windows for the remaining lines."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines or not any(_heading_name(line) or _fact_name(line) for line in lines):
        return [("overview", "\n".join(lines))] if lines else []

    blocks = []
    body = []

    def flush_body():
        if body:
            blocks.append(("overview", "\n".join(body)))
            body.clear()

    index = 0
    while index < len(lines):
        line = lines[index]
        section = _heading_name(line)
        if section:
            flush_body()
            nxt = lines[index + 1] if index + 1 < len(lines) else ""
            if nxt and _is_plain_value(nxt) and not _line_has_value(line):
                blocks.append((section, f"{line}\n{nxt}"))
                index += 2
            else:
                blocks.append((section, line))
                index += 1
            continue

        fact = _fact_name(line)
        if fact:
            flush_body()
            blocks.append((fact, line))
            index += 1
            continue

        body.append(line)
        index += 1

    flush_body()
    return blocks


def _split_body(body, prefix_len):
    """Keep chunks near 400–600 characters. Overlap only after the hard cap."""
    if not body:
        return []
    limit = HARD_CAP - prefix_len
    target = min(TARGET_CHARS, limit)
    if len(body) <= limit:
        return [body]

    rows = [row.strip() for row in body.split("\n") if row.strip()]
    if not rows:
        return []

    use_overlap = len(body) > limit
    parts = []
    buffer = []

    def emit(current):
        text = "\n".join(current).strip()
        if text:
            parts.append(text)

    for row in rows:
        if len(row) > limit and not _is_atomic_row(row):
            if buffer:
                emit(buffer)
                buffer = []
            parts.extend(_split_prose(row, limit, use_overlap))
            continue

        candidate = "\n".join(buffer + [row])
        if buffer and len(candidate) > target:
            emit(buffer)
            buffer = _overlap_rows(buffer) if use_overlap else []
            candidate = "\n".join(buffer + [row]) if buffer else row
            if len(candidate) > limit and buffer:
                buffer = []
                candidate = row
        buffer.append(row)

    if buffer:
        emit(buffer)
    return parts


def _overlap_rows(rows):
    """Carry 50–80 characters into the next window without cutting a fact row."""
    chosen = []
    total = 0
    for row in reversed(rows):
        if _is_atomic_row(row) and len(row) > OVERLAP_MAX:
            break
        extra = len(row) + (1 if chosen else 0)
        if total + extra > OVERLAP_MAX:
            break
        chosen.append(row)
        total += extra
        if total >= OVERLAP_MIN:
            break
    if total < OVERLAP_MIN:
        return []
    chosen.reverse()
    return chosen


def _split_prose(text, limit, use_overlap):
    sentences = [part.strip() for part in re.split(r"(?<=[.])\s+", text) if part.strip()]
    if not sentences:
        return [text[:limit]]
    parts = []
    buffer = ""
    for sentence in sentences:
        if len(sentence) > limit:
            if buffer:
                parts.append(buffer)
                buffer = ""
            for start in range(0, len(sentence), limit):
                parts.append(sentence[start : start + limit])
            continue
        candidate = f"{buffer} {sentence}".strip() if buffer else sentence
        if buffer and len(candidate) > TARGET_CHARS:
            parts.append(buffer)
            if use_overlap and OVERLAP_MIN <= len(buffer) :
                tail = buffer[-OVERLAP_MAX:]
                buffer = f"{tail} {sentence}".strip()
            else:
                buffer = sentence
        else:
            buffer = candidate
    if buffer:
        parts.append(buffer)
    return parts


def _heading_name(line):
    if len(line) > 80:
        return None
    for name, pattern in _HEADINGS:
        if pattern.search(line):
            return name
    return None


def _fact_name(line):
    if len(line) <= 80 or len(line) > 700:
        return None
    matched = [name for name, pattern in _FACT_LINES if pattern.search(line)]
    if not matched:
        return None
    if len(matched) == 1:
        return matched[0]
    return "scheme-facts"


def _is_plain_value(line):
    if not line or len(line) > 120 or _heading_name(line):
        return False
    return bool(re.match(r"^[₹\d]", line)) or line.endswith("%") or "index" in line.lower()


def _line_has_value(line):
    return bool(re.search(r"[%₹]|\d", line))


def _is_atomic_row(line):
    if ":" in line and len(line) <= 240:
        return True
    return _heading_name(line) is not None or _fact_name(line) is not None


def _slug(value):
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "scheme"


if __name__ == "__main__":
    from src.loader import load_corpus

    corpus = load_corpus()
    all_chunks = chunk_corpus(corpus)
    print(f"documents={len(corpus)} chunks={len(all_chunks)}")
    for chunk in all_chunks[:8]:
        first_line = chunk["text"].splitlines()[0]
        print(
            f"{chunk['id']} | {chunk['metadata']['section']} | "
            f"{len(chunk['text'])} | {first_line}"
        )
