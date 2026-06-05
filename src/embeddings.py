from functools import lru_cache
from sentence_transformers import SentenceTransformer

from .config import (
    logger,
    EMBEDDING_MODEL
)

@lru_cache(maxsize=1)
def get_embedding_model():

    logger.info(
        f"Loading {EMBEDDING_MODEL}"
    )

    return SentenceTransformer(
        EMBEDDING_MODEL,
        device="cpu"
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