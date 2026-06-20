from functools import lru_cache
import torch
from sentence_transformers import SentenceTransformer

from .config import (
    logger,
    EMBEDDING_MODEL
)

@lru_cache(maxsize=1)
def get_embedding_model():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info(
        f"Loading {EMBEDDING_MODEL} on active device: {device.upper()}"
    )

    return SentenceTransformer(
        EMBEDDING_MODEL,
        device=device
    )


def generate_embeddings(chunks):

    model = get_embedding_model()

    texts = [
        chunk.page_content
        for chunk in chunks
    ]

    embeddings = model.encode(
        texts,
        batch_size=128,
        normalize_embeddings=True,
        show_progress_bar=True
    )

    return embeddings