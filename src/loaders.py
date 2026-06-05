from pathlib import Path
from uuid import uuid4
import re

from langchain_community.document_loaders import (
    PyMuPDFLoader,
    TextLoader,
    CSVLoader,
    UnstructuredMarkdownLoader,
    UnstructuredHTMLLoader,
    Docx2txtLoader
)

from .config import logger


LOADER_REGISTRY = {
    ".pdf": PyMuPDFLoader,
    ".txt": TextLoader,
    ".csv": CSVLoader,
    ".md": UnstructuredMarkdownLoader,
    ".html": UnstructuredHTMLLoader,
    ".docx": Docx2txtLoader,
}


def load_document(file_path: Path):

    extension = file_path.suffix.lower()

    if extension not in LOADER_REGISTRY:
        raise ValueError(
            f"Unsupported file type: {extension}"
        )

    loader_class = LOADER_REGISTRY[extension]

    loader = loader_class(str(file_path))

    return loader.load()



def clean_text(text: str) -> str:

    text = re.sub(r"\s+", " ", text)

    text = re.sub(r"\n{2,}", "\n", text)

    return text.strip()



def process_documents(directory: str):

    root = Path(directory)

    all_documents = []

    supported_files = []

    for extension in LOADER_REGISTRY:
        supported_files.extend(
            root.rglob(f"*{extension}")
        )

    logger.info(
        f"Found {len(supported_files)} files"
    )

    for file_path in supported_files:

        try:

            documents = load_document(
                file_path
            )

            document_id = str(uuid4())

            for page_num, doc in enumerate(documents):

                doc.page_content = clean_text(
                    doc.page_content
                )

                doc.metadata.update(
                    {
                        "document_id": document_id,
                        "source_file": file_path.name,
                        "file_path": str(file_path),
                        "file_type": file_path.suffix,
                        "page_number": page_num + 1
                    }
                )

            all_documents.extend(documents)

            logger.info(
                f"Loaded {file_path.name}"
            )

        except Exception as e:

            logger.error(
                f"Failed: {file_path.name} : {e}"
            )

    return all_documents