# RAG Knowledge Base & Semantic Search Console

A premium, modular Retrieval-Augmented Generation (RAG) system and Web Console built with **Python 3.11**, **FastAPI**, **LangChain**, **SentenceTransformers (BGE-large)**, and **Qdrant**.

This system handles complete document processing pipelines—including multi-format file parsing, custom text cleaning, text chunking, semantic embedding generation (with hardware-accelerated **GPU/CUDA** support), and high-performance vector retrieval. It exposes a fully-featured REST API and serves a sleek, glassmorphic Web Console.

![RAG Console Interface](ui/screen.png)

---

## 🚀 Key Features

*   🖥️ **Interactive Web Console**: A sleek, dark-mode dashboard (built with HTML, JS, and custom CSS) to visualize indexed chunks, configure parameters dynamically, and search your documents in real-time.
*   ⚡ **GPU-Accelerated Embeddings**: Automatic hardware detection utilizing **PyTorch CUDA** to generate embeddings locally on your GPU (e.g., RTX 2050) using the state-of-the-art `BAAI/bge-large-en-v1.5` model.
*   📄 **Multi-Format Ingestion**: Supports `.pdf` (via PyMuPDF), `.txt` (UTF-8), `.csv`, `.md` (Markdown), `.html` (with a custom tags-stripper), and `.docx` (via Docx2txt) document loading out of the box.
*   🗄️ **Dual-Mode Qdrant Integration**: Integrates directly with a Qdrant Docker instance (`localhost:6333`) and automatically falls back to local disk-based persistence (`./local_qdrant`) if Docker is not active.
*   🎛️ **Dynamic Search Tuning**: Adjust semantic similarity thresholds and chunk limit ($k$) in real-time via web sliders to find the perfect recall/precision balance for structured metadata and natural prose.

---

## 📂 Architecture & Project Structure

```text
rag_db/
├── data/                   # Input document folder (upload files here or drop them in the UI)
├── local_qdrant/           # Local disk database persistence (fallback if Docker isn't running)
├── src/
│   ├── config.py           # Core variables (chunk sizes, overlap, model IDs, vector dimensions)
│   ├── loaders.py          # Multi-format loaders registry and custom text-cleaning algorithms
│   ├── chunking.py         # RecursiveCharacterTextSplitter chunking implementation
│   ├── embeddings.py       # Embedding factory with device auto-routing (CPU / GPU CUDA)
│   ├── vectorstore.py      # Qdrant Client connection manager,upsert, and search pipelines
│   └── retriever.py        # Query prefix injector, semantic search, and context formatting
├── ui/                     # Web Dashboard Console source assets
│   ├── index.html          # Web dashboard layout structure
│   ├── index.css           # Custom dark glassmorphic styling system
│   ├── index.js            # Reactive frontend state and API connection logic
│   └── DESIGN.md           # UI Design token system and typography references
├── docker-compose.yml      # Service configuration for running Qdrant in Docker
├── main.py                 # Pipeline test CLI script
├── server.py               # FastAPI application backend and static web router
├── requirements.txt        # Backend dependencies manifest
└── README.md               # Extensive project documentation
```

---

## 🛠️ Installation & Environment Setup

This project requires **Python 3.11** to ensure full compatibility with GPU-enabled PyTorch wheels on Windows/macOS/Linux.

### 1. Create a Python 3.11 Virtual Environment
Ensure Python 3.11 is used. If you have the Python Launcher (`py`) installed:
```powershell
# Create the virtual environment in the project directory
py -3.11 -m venv .venv

# Activate the virtual environment
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Windows (CMD):
.\.venv\Scripts\activate.bat
# Linux/macOS:
source .venv/bin/activate
```

### 2. Install PyTorch with GPU (CUDA) Support
To support high-performance local embedding generation, install the CUDA-enabled version of PyTorch:
```bash
pip install torch --index-url https://download.pytorch.org/whl/cu121
```

### 3. Install Project Dependencies
Install the rest of the required RAG engine dependencies:
```bash
pip install -r requirements.txt
```
*(Includes `fastapi`, `uvicorn`, `python-multipart`, `langchain-community`, `sentence-transformers`, `qdrant-client`, `pymupdf`, `docx2txt`, `unstructured`, and `markdown`.)*

---

## 🏎️ Running the Application

### Step 1: Run the Qdrant Vector Database
You have two choices for running the vector database:

#### Option A: Docker (Recommended)
Make sure **Docker Desktop** is running, then run the database container:
```bash
docker compose up -d
```
The Qdrant dashboard will be accessible locally at `http://localhost:6333/dashboard`.

#### Option B: Local Disk Fallback (Automatic)
If Docker is not installed or running, **no action is required**. The application will automatically detect that Qdrant is unavailable on port 6333 and fall back to saving vectors locally on disk inside the `./local_qdrant` directory.

---

### Step 2: Start the Web Server
Launch the FastAPI backend:
```bash
python server.py
```
This runs the web server at `http://localhost:8000`.

---

### Step 3: Access the Console
Open your web browser and navigate to:
```text
http://localhost:8000
```
From here you can:
*   View your server specifications and active hardware device (**CUDA** or **CPU**).
*   Drag and drop files to immediately ingest and index them.
*   Enable/disable specific documents for target queries.
*   Tune the **Similarity Threshold** and **Retrieve Chunks (K)** parameters.
*   Inspect retrieved document passages and copy the prompt-ready compiled context.

---

## 📡 API Reference Endpoints

The backend server exposes the following REST API endpoints:

| Method | Endpoint | Description | Payload Schema |
| :--- | :--- | :--- | :--- |
| **GET** | `/api/status` | Returns Qdrant connection status, chunk count, index files, and active hardware specs. | *None* |
| **GET** | `/api/documents` | Returns a list of files inside the `data/` directory, including file size, type, and database indexing status. | *None* |
| **POST** | `/api/upload` | Ingests a new document file, saves it to the `data/` directory, and indexes it in the background. | `multipart/form-data` |
| **POST** | `/api/index-local` | Scans the local `data/` folder and indexes any files that are not already present in the Qdrant database. | *None* |
| **POST** | `/api/delete` | Permanently deletes a file from the server's disk and removes all its associated vectors from Qdrant. | `{"filename": "doc.pdf"}` |
| **POST** | `/api/query` | Queries the retriever and constructs the prompt context. | `{"query": "string", "k": 5, "score_threshold": 0.40, "selected_files": ["doc.pdf"]}` |

---

## 🎚️ RAG Tuning: Similarity & Chunk Mechanics

To get the most out of this engine, it is helpful to understand how embeddings and parameters work behind the scenes:

### 1. BGE-Large Instruction Prefix
The search model (`BAAI/bge-large-en-v1.5`) is a bi-encoder that uses different embeddings depending on whether a text is a document chunk or a search query. 
To ensure optimal similarity scoring, a query instruction prefix is automatically prepended to every search query in the backend retriever:
`"Represent this sentence for searching relevant passages: "`

### 2. The Similarity Threshold Slider
The cosine similarity score represents the angle between the query vector and the document vectors:
*   **0.50+**: Denotes a strong, direct semantic match (often when query words map directly to descriptive text sentences).
*   **0.40 - 0.49**: Denotes a moderate semantic match. This range is common for highly concise information, numbers, or structured listings (such as a name, phone number, and email address in a resume).
*   **Default Set to 0.40**: The threshold defaults to `0.40` to ensure structured metadata is not hidden, while still filtering out completely irrelevant noise.

### 3. Vector Dilution (Chunking Strategy)
If you search for something like `"contact details"` and get irrelevant passages, it is usually due to **vector dilution**:
*   If a chunk is too long (e.g., `1000` characters containing contact details + professional summaries + education), the resulting vector represents all of these topics together. The specific meaning of "contact details" is diluted.
*   **Tuning Tip**: In `src/config.py`, you can lower `CHUNK_SIZE` (e.g., to `300` or `500`) and clear/re-index your files. Smaller chunks ensure that single-topic blocks (like contact lists) remain isolated, resulting in significantly higher matching scores.

---

## 📜 License

This project is licensed under the **"Works on My Machine" (WOMM) License**.

If this code fails to run, runs out of memory, or starts speaking in binary, please remember: *it worked on my machine*. Use at your own risk of caffeine consumption. ☕
