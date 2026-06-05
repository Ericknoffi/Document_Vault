from uuid import uuid4

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter
)

from .config import (
    logger,
    CHUNK_SIZE,
    CHUNK_OVERLAP
)

def split_documents(
    documents,
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP
):

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            ""
        ]
    )

    chunks = splitter.split_documents(documents)

    for idx, chunk in enumerate(chunks):

        chunk.metadata.update(
            {
                "chunk_id": str(uuid4()),
                "chunk_index": idx
            }
        )

    logger.info(
        f"Created {len(chunks)} chunks"
    )

    return chunks