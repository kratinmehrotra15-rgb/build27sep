"""Persistent Chroma collection for scheme chunks.

A rebuild writes a staging directory in a child process (so Windows releases
the database lock) and swaps it in only after that write succeeds. A failed
ingest leaves the previous index in place.
"""

import os
import pickle
import subprocess
import sys
import shutil
import time

import chromadb

from src.config import CHROMA_DIR, COLLECTION_NAME

_PAYLOAD = CHROMA_DIR.parent / "_ingest_payload.pkl"


class StoreError(Exception):
    """The index is missing or a rebuild could not be swapped in."""


def replace_collection(chunks, embeddings):
    """Replace hdfc_mf_faq with these chunks. Old URLs do not remain."""
    if len(chunks) != len(embeddings):
        raise StoreError(
            f"Refusing to store {len(chunks)} chunks with {len(embeddings)} embeddings"
        )
    if not chunks:
        raise StoreError("Refusing to replace the index with zero chunks")

    staging_dir = CHROMA_DIR.parent / f"chroma_staging_{os.getpid()}"
    _PAYLOAD.write_bytes(
        pickle.dumps({"chunks": chunks, "embeddings": embeddings}, protocol=4)
    )
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "src.store", str(staging_dir), str(_PAYLOAD)],
            check=False,
        )
        if completed.returncode != 0:
            raise StoreError(
                "Staging index was not written. The live index was not changed."
            )
        backup_dir = CHROMA_DIR.parent / f"chroma_backup_{os.getpid()}"
        if CHROMA_DIR.exists():
            _rename_with_retry(CHROMA_DIR, backup_dir)
        try:
            _rename_with_retry(staging_dir, CHROMA_DIR)
        except OSError:
            if backup_dir.exists() and not CHROMA_DIR.exists():
                backup_dir.rename(CHROMA_DIR)
            raise
        try:
            if backup_dir.exists():
                _remove_tree(backup_dir)
        except OSError:
            pass
    finally:
        if _PAYLOAD.exists():
            _PAYLOAD.unlink()


def write_staging(staging_dir, payload_path):
    """Write a complete collection into staging_dir, then exit."""
    payload = pickle.loads(payload_path.read_bytes())
    chunks = payload["chunks"]
    embeddings = payload["embeddings"]
    if staging_dir.exists():
        _remove_tree(staging_dir)
    client = chromadb.PersistentClient(path=str(staging_dir))
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    _add_batches(collection, chunks, embeddings)
    stored = collection.count()
    if stored != len(chunks):
        raise StoreError(f"Staging index has {stored} chunks; expected {len(chunks)}")


def get_collection():
    """Open the existing collection. Do not create an empty one."""
    if not CHROMA_DIR.exists():
        raise StoreError("Index not found. Run python -m src.ingest")
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    names = _collection_names(client)
    if COLLECTION_NAME not in names:
        raise StoreError("Index not found. Run python -m src.ingest")
    return client.get_collection(COLLECTION_NAME)


def count():
    return get_collection().count()


def _add_batches(collection, chunks, embeddings):
    batch_size = 200
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        vectors = embeddings[start : start + batch_size]
        collection.add(
            ids=[chunk["id"] for chunk in batch],
            documents=[chunk["text"] for chunk in batch],
            metadatas=[chunk["metadata"] for chunk in batch],
            embeddings=vectors,
        )


def _rename_with_retry(source, target):
    last_error = None
    for _ in range(8):
        try:
            source.rename(target)
            return
        except OSError as exc:
            last_error = exc
            time.sleep(0.4)
    raise last_error


def _remove_tree(path):
    last_error = None
    for _ in range(8):
        try:
            if path.exists():
                shutil.rmtree(path)
            return
        except OSError as exc:
            last_error = exc
            time.sleep(0.4)
    if last_error:
        raise last_error


def _collection_names(client):
    names = []
    for entry in client.list_collections():
        names.append(entry if isinstance(entry, str) else entry.name)
    return names


if __name__ == "__main__":
    from pathlib import Path

    write_staging(Path(sys.argv[1]), Path(sys.argv[2]))
