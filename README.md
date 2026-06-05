# RAG Knowledge Base

A modular Retrieval-Augmented Generation (RAG) system built with Python, LangChain, SentenceTransformers, and Qdrant. This system processes document files (like PDFs, TXT, Markdown, CSV, Word docs), chunks them, generates embeddings, stores them in a Qdrant vector database, and retrieves relevant context for user queries.

## Project Structure

```text
rag_db/
├── data/                   # Input documents directory (place your PDFs, TXT, etc. here)
├── src/
│   ├── config.py           # Configuration variables (chunk size, model name, collection name, etc.)
│   ├── loaders.py          # Document loading & cleaning utilities (supports multiple extensions)
│   ├── chunking.py         # Text chunking logic using RecursiveCharacterTextSplitter
│   ├── embeddings.py       # Embedding generation (CPU-based using SentenceTransformers)
│   ├── vectorstore.py      # Qdrant vector store management (indexing & querying)
│   └── retriever.py        # Semantic search, query prefix formatting, and context building
├── docker-compose.yml      # Service configuration for running Qdrant database locally via Docker
├── main.py                 # Application entry point
├── requirements.txt        # Python package dependencies
└── README.md               # Project documentation
```

## Features

- **Multi-Format Loader**: Supports loading and cleaning `.pdf`, `.txt`, `.csv`, `.md`, `.html`, and `.docx` files.
- **Hierarchical Text Splitting**: Uses LangChain's `RecursiveCharacterTextSplitter` to optimize chunk sizes and overlaps.
- **Local CPU-Based Embeddings**: Generates state-of-the-art embeddings using the `BAAI/bge-large-en-v1.5` model configured to run on CPU.
- **Vector Storage**: Integrates with Qdrant for fast semantic searching.
- **Optimized Retrieval**: Uses BGE-recommended query instructions (`Represent this sentence for searching relevant passages: `) and a similarity score thresholding filter (`MIN_SCORE = 0.5`) to fetch high-quality context.

---

## Setup Instructions

### 1. Install Dependencies
Make sure you have a Python virtual environment set up and activated:
```bash
pip install -r requirements.txt
```

### 2. Run Qdrant Vector Database
You can run Qdrant using the provided `docker-compose.yml` file. 

1. Ensure **Docker Desktop** is running.
2. Start the container in detached mode:
   ```bash
   docker compose up -d
   ```

> [!TIP]
> **In-Memory Fallback Option:** If you do not have Docker installed, you can run Qdrant entirely in-memory without starting a server. To do this, change the client initialization inside `src/vectorstore.py` to:
> ```python
> self.client = QdrantClient(":memory:")
> ```

### 3. Place Your Documents
Put your documents (e.g., PDFs, text files, Markdown files) directly into the `data/` directory.

### 4. Run the Pipeline
Execute the main entry point to run document processing, indexing, and context retrieval:
```bash
python main.py
```

---

## How to Change the Query
To search for different topics in your documents, open **`main.py`** and modify the query string passed to `retriever.retrieve()`:
```python
# Open main.py and edit line 37:
docs = retriever.retrieve(
    "your search query goes here"  # <-- Change this text to whatever you want to search
)
```

---

## Customizing Configuration
You can customize the settings of the RAG pipeline inside `src/config.py`:
- `COLLECTION_NAME`: The name of the Qdrant collection.
- `CHUNK_SIZE`: Number of characters per text chunk.
- `CHUNK_OVERLAP`: Overlap between adjacent chunks.
- `EMBEDDING_MODEL`: Hugging Face model ID for embeddings (defaults to `BAAI/bge-large-en-v1.5`).
- `VECTOR_SIZE`: Dimensionality of the model's embedding vectors (default is `1024` for `bge-large`).

---

## License

This project is licensed under the **"Works on My Machine" (WOMM) License**. 

If this code fails to run, runs out of memory, or starts speaking in binary, please remember: *it worked on my machine*. Use at your own risk of caffeine consumption.

