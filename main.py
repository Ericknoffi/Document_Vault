from src.loaders import process_documents
from src.chunking import split_documents
from src.embeddings import generate_embeddings
from src.vectorstore import QdrantManager
from src.retriever import (
    Retriever,
    build_context
)

def main():

    from pathlib import Path
    base_dir = Path(__file__).resolve().parent
    documents = process_documents(
        base_dir / "data"
    )

    chunks = split_documents(
        documents
    )

    embeddings = generate_embeddings(
        chunks
    )

    qdrant = QdrantManager()

    qdrant.ingest(
        chunks,
        embeddings
    )

    retriever = Retriever(
        qdrant
    )

    docs = retriever.retrieve(
        "Put your query here!"
    )

    context = build_context(
        docs
    )

    print(context)


if __name__ == "__main__":
    main()