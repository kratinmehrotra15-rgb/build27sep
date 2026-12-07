"""Read-only search over the hdfc_mf_faq collection."""

import re

from src.config import TOP_K

# Pull extra vector hits, then re-rank so label-style questions (e.g. fund size) match.
_FETCH_K = 16
_KEYWORD_HINTS = (
    (re.compile(r"fund size|\baum\b|assets under management", re.I), ("fund size", "aum")),
    (re.compile(r"\bnav\b", re.I), ("nav:", "nav ")),
    (
        re.compile(r"fund manager|fund management|who manages", re.I),
        ("fund manager", "fund management", "current fund manager"),
    ),
)
from src.embedder import embed_texts
from src.loader import load_sources
from src.store import StoreError, get_collection


class RetrieverError(Exception):
    """Search could not run. The message tells the user to ingest."""


def retrieve(question):
    """Return the top 4 chunks for a question. Does not write to Chroma."""
    try:
        collection = get_collection()
    except StoreError as exc:
        raise RetrieverError("Index not found. Run python -m src.ingest") from exc

    scheme_name = _matched_scheme(question)
    vector = embed_texts([question])[0]
    if scheme_name:
        hits = _query(collection, vector, where={"scheme_name": scheme_name})
        if not hits:
            hits = _query(collection, vector, where=None)
            hits.sort(
                key=lambda hit: (
                    hit["metadata"].get("scheme_name") != scheme_name,
                    hit["distance"],
                )
            )
        return _finalize_hits(question, hits)
    return _finalize_hits(question, _query(collection, vector, where=None))


def _finalize_hits(question, hits):
    return _rerank(question, hits)[:TOP_K]


def _rerank(question, hits):
    phrases = []
    for pattern, keys in _KEYWORD_HINTS:
        if pattern.search(question or ""):
            phrases.extend(keys)
    if not phrases:
        return hits

    def sort_key(hit):
        text = hit["text"].lower()
        label_hits = sum(1 for phrase in phrases if phrase in text)
        has_amount = bool(re.search(r"₹|\d", hit["text"])) if label_hits else False
        return (-label_hits, not has_amount, hit["distance"])

    return sorted(hits, key=sort_key)


def _query(collection, vector, where):
    kwargs = {
        "query_embeddings": [vector],
        "n_results": _FETCH_K,
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        kwargs["where"] = where
    result = collection.query(**kwargs)
    return _hits(result)


def _hits(result):
    ids = result.get("ids") or [[]]
    documents = result.get("documents") or [[]]
    metadatas = result.get("metadatas") or [[]]
    distances = result.get("distances") or [[]]
    if not ids or not ids[0]:
        return []
    hits = []
    for index, text in enumerate(documents[0]):
        hits.append(
            {
                "id": ids[0][index],
                "text": text,
                "metadata": metadatas[0][index],
                "distance": distances[0][index],
            }
        )
    return hits


def _matched_scheme(question):
    """The one in-scope scheme named in the question, if exactly one matches."""
    folded = " ".join(question.lower().split())
    matches = []
    for row in load_sources():
        name = row["scheme_name"].lower()
        stems = [name]
        for suffix in (" direct plan growth", " direct growth"):
            if name.endswith(suffix):
                stems.append(name[: -len(suffix)].strip())
        category = row["category"].lower()
        named = any(stem and stem in folded for stem in stems)
        if named or (category and category in folded):
            matches.append(row["scheme_name"])
    unique = list(dict.fromkeys(matches))
    if len(unique) == 1:
        return unique[0]
    return None


def main(argv=None):
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print('Usage: python -m src.retriever "your question"', file=sys.stderr)
        return 2
    question = " ".join(args)
    try:
        hits = retrieve(question)
    except RetrieverError as exc:
        print(exc, file=sys.stderr)
        return 1
    scheme = _matched_scheme(question)
    print(f'question: {question}')
    print(f'scheme_filter: {scheme or "(none)"}')
    print(f'hits: {len(hits)}')
    for rank, hit in enumerate(hits, start=1):
        meta = hit["metadata"]
        print(f"\n--- #{rank} distance={hit['distance']:.4f} ---")
        print(f"id: {hit['id']}")
        print(f"scheme: {meta.get('scheme_name')}")
        print(f"section: {meta.get('section')}")
        print(f"url: {meta.get('source_url')}")
        print(hit["text"])
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main())
