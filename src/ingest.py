"""Rebuild the local Chroma index from data/sources.csv.

Usage: python -m src.ingest
"""

import sys

from src.chunker import chunk_corpus
from src.embedder import embed_texts
from src.loader import LoaderError, load_corpus
from src.store import count, replace_collection


def main():
    try:
        documents = load_corpus()
    except LoaderError as exc:
        print(exc, file=sys.stderr)
        return 1

    chunks = chunk_corpus(documents)
    embeddings = embed_texts([chunk["text"] for chunk in chunks])
    replace_collection(chunks, embeddings)
    print(f"urls={len(documents)} chunks={len(chunks)} collection={count()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
