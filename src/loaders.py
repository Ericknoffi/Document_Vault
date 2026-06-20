from pathlib import Path
from uuid import uuid4
import re

from langchain_community.document_loaders import (
    PyMuPDFLoader,
    TextLoader,
    CSVLoader,
    Docx2txtLoader
)
from langchain_core.documents import Document
from html.parser import HTMLParser
from .config import logger

class SimpleHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reset()
        self.fed = []
    def handle_data(self, d):
        self.fed.append(d)
    def get_data(self):
        return ''.join(self.fed)

class SimpleHTMLLoader:
    def __init__(self, file_path: str):
        self.file_path = file_path
    def load(self):
        with open(self.file_path, "r", encoding="utf-8", errors="ignore") as f:
            html_content = f.read()
        parser = SimpleHTMLParser()
        parser.feed(html_content)
        text = parser.get_data()
        return [Document(page_content=text, metadata={"source": self.file_path})]

LOADER_REGISTRY = {
    ".pdf": PyMuPDFLoader,
    ".txt": TextLoader,
    ".csv": CSVLoader,
    ".md": TextLoader,
    ".html": SimpleHTMLLoader,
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
    # Remove carriage returns and tabs
    text = text.replace("\r", "").replace("\t", " ")
    # Replace multiple spaces with a single space
    text = re.sub(r"[ \t]+", " ", text)
    # Collapse multiple consecutive newlines into double newlines for paragraph boundaries
    text = re.sub(r"\n{3,}", "\n\n", text)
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