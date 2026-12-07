"""Shared MiniLM embedder for ingest and retrieval (Hugging Face, PRD)."""

from src.config import EMBEDDING_MODEL  # loads .env and HF_TOKEN if set

_model = None


def embed_texts(texts):
    """Embed chunk or question text. Returns one 384-d vector per string."""
    if not texts:
        return []
    vectors = _get_model().encode(
        list(texts),
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vectors.tolist()


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model
