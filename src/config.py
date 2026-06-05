import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)

COLLECTION_NAME = "Knowledge_Base"

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

EMBEDDING_MODEL = "BAAI/bge-large-en-v1.5"

VECTOR_SIZE = 1024