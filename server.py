import os
import shutil
import platform
import torch
from pathlib import Path
from uuid import uuid4
from typing import List, Optional
from pydantic import BaseModel

from fastapi import FastAPI, UploadFile, File, HTTPException, Query, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from src.config import COLLECTION_NAME, logger
from src.loaders import load_document, clean_text
from src.chunking import split_documents
from src.embeddings import generate_embeddings
from src.vectorstore import QdrantManager
from src.retriever import Retriever, build_context

from contextlib import asynccontextmanager

def get_hardware_specs():
    device = "CPU"
    gpu_name = "NONE"
    vram_gb = 0.0
    
    if torch.cuda.is_available():
        device = "CUDA (GPU)"
        gpu_name = torch.cuda.get_device_name(0)
        try:
            total_mem = torch.cuda.get_device_properties(0).total_memory
            vram_gb = round(total_mem / (1024 ** 3), 1)
        except Exception:
            pass
            
    cpu_name = platform.processor() or "Unknown CPU"
    # Simplify processor string if it's too long
    if "Intel64" in cpu_name or "Intel" in cpu_name:
        # e.g. "Intel64 Family 6 Model 158 Stepping 10, GenuineIntel" -> "Intel Core Processor"
        cpu_name = cpu_name.split(",")[0]
        
    cpu_cores = os.cpu_count() or 0
    
    return {
        "device": device,
        "cpu_name": cpu_name,
        "cpu_cores": cpu_cores,
        "gpu_name": gpu_name,
        "gpu_vram_gb": vram_gb,
        "torch_version": torch.__version__
    }

# Global references initialized on startup
qdrant: Optional[QdrantManager] = None
retriever: Optional[Retriever] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global qdrant, retriever
    logger.info("Initializing Qdrant and Retriever inside FastAPI lifespan...")
    qdrant = QdrantManager()
    retriever = Retriever(qdrant)
    yield
    logger.info("FastAPI lifespan shutdown.")

app = FastAPI(title="RAG Knowledge Base API", lifespan=lifespan)

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Pydantic models
class QueryRequest(BaseModel):
    query: str
    k: int = 5
    score_threshold: float = 0.40
    selected_files: Optional[List[str]] = None

class DeleteRequest(BaseModel):
    filename: str

# Serve UI Static files
ui_dir = BASE_DIR / "ui"
ui_dir.mkdir(exist_ok=True)

# Serves index.html at root
@app.get("/")
def read_index():
    index_path = ui_dir / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="index.html not found in ui directory")
    return FileResponse(str(index_path))

# Global tracking dictionary for background indexing
indexing_status = {}  # filename -> "indexing" | "completed" | "failed"

# Endpoint to get server and database status
@app.get("/api/status")
def get_status():
    try:
        indexed_files = qdrant.get_all_source_files()
        total_chunks = qdrant.count_chunks()
        return {
            "status": "online",
            "collection_name": COLLECTION_NAME,
            "total_chunks": total_chunks,
            "indexed_files": indexed_files,
            "storage_mode": "Docker (localhost:6333)" if qdrant.client._client is not None and not hasattr(qdrant.client, "location") else "Local persistent disk",
            "hardware_specs": get_hardware_specs()
        }
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        return {
            "status": "error",
            "message": str(e)
        }

# Endpoint to get list of files on disk and in database
@app.get("/api/documents")
def get_documents():
    try:
        indexed_files = qdrant.get_all_source_files()
        
        # Scan data directory for files
        supported_extensions = {".pdf", ".txt", ".csv", ".md", ".html", ".docx"}
        local_files = []
        
        for file_path in DATA_DIR.glob("*"):
            if file_path.suffix.lower() in supported_extensions:
                file_size = file_path.stat().st_size
                is_indexed = file_path.name in indexed_files
                
                # Determine current status
                status = "idle"
                if is_indexed:
                    status = "indexed"
                elif file_path.name in indexing_status:
                    status = indexing_status[file_path.name]
                
                local_files.append({
                    "name": file_path.name,
                    "size_bytes": file_size,
                    "type": file_path.suffix.lower(),
                    "indexed": is_indexed,
                    "status": status
                })
        
        # Also include indexed files that might not be on disk anymore
        local_file_names = {f["name"] for f in local_files}
        for idx_file in indexed_files:
            if idx_file not in local_file_names:
                local_files.append({
                    "name": idx_file,
                    "size_bytes": 0,
                    "type": Path(idx_file).suffix.lower(),
                    "indexed": True,
                    "status": "indexed",
                    "missing_on_disk": True
                })
                
        return local_files
    except Exception as e:
        logger.error(f"Failed to fetch documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Helper function to process and index a file
def index_file(file_path: Path):
    # Load
    documents = load_document(file_path)
    if not documents:
        raise ValueError("No text content could be extracted from document.")
        
    document_id = str(uuid4())
    
    # Process metadata and clean text
    for page_num, doc in enumerate(documents):
        doc.page_content = clean_text(doc.page_content)
        doc.metadata.update({
            "document_id": document_id,
            "source_file": file_path.name,
            "file_path": str(file_path),
            "file_type": file_path.suffix,
            "page_number": page_num + 1
        })
        
    # Split
    chunks = split_documents(documents)
    
    # Embed
    embeddings = generate_embeddings(chunks)
    
    # Ingest
    qdrant.ingest(chunks, embeddings)
    return len(chunks)

# Background tasks functions
def bg_index_single_file(file_path: Path, filename: str):
    try:
        index_file(file_path)
        indexing_status[filename] = "completed"
    except Exception as e:
        logger.error(f"Background single file index failed for {filename}: {e}")
        indexing_status[filename] = "failed"

def bg_index_local_task(files_to_index: list):
    for file_path in files_to_index:
        try:
            indexing_status[file_path.name] = "indexing"
            index_file(file_path)
            indexing_status[file_path.name] = "completed"
        except Exception as e:
            logger.error(f"Background indexing failed for {file_path.name}: {e}")
            indexing_status[file_path.name] = "failed"

# Endpoint to upload and index a document in background
@app.post("/api/upload")
def upload_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    supported_extensions = {".pdf", ".txt", ".csv", ".md", ".html", ".docx"}
    file_ext = Path(file.filename).suffix.lower()
    
    if file_ext not in supported_extensions:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file type. Supported types: {', '.join(supported_extensions)}"
        )
        
    file_path = DATA_DIR / file.filename
    try:
        # Save file to local data folder
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Add to background task
        indexing_status[file.filename] = "indexing"
        background_tasks.add_task(bg_index_single_file, file_path, file.filename)
        
        return {
            "status": "success",
            "filename": file.filename,
            "message": f"Upload complete. Indexing '{file.filename}' in the background."
        }
    except Exception as e:
        # Clean up file on disk if save failed
        if file_path.exists():
            file_path.unlink()
        logger.error(f"Failed to upload document: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to process file: {str(e)}")

# Endpoint to trigger indexing of local files in background
@app.post("/api/index-local")
def index_local_files(background_tasks: BackgroundTasks):
    try:
        indexed_files = qdrant.get_all_source_files()
        supported_extensions = {".pdf", ".txt", ".csv", ".md", ".html", ".docx"}
        files_to_index = []
        
        for file_path in DATA_DIR.glob("*"):
            if file_path.suffix.lower() in supported_extensions and file_path.name not in indexed_files:
                files_to_index.append(file_path)
                indexing_status[file_path.name] = "indexing"
                
        if not files_to_index:
            return {
                "status": "success",
                "message": "All local files are already indexed."
            }
            
        background_tasks.add_task(bg_index_local_task, files_to_index)
        return {
            "status": "success",
            "message": f"Started indexing {len(files_to_index)} file(s) in the background."
        }
    except Exception as e:
        logger.error(f"Failed to trigger local indexing: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Endpoint to delete a file from disk and database vectors
@app.post("/api/delete")
def delete_document(payload: DeleteRequest):
    filename = payload.filename
    try:
        # Remove from tracking status
        if filename in indexing_status:
            del indexing_status[filename]
            
        # 1. Delete vectors from Qdrant
        db_success = qdrant.delete_document(filename)
        
        # 2. Delete file from local storage
        file_path = DATA_DIR / filename
        file_deleted = False
        if file_path.exists():
            file_path.unlink()
            file_deleted = True
            
        return {
            "status": "success",
            "db_deleted": db_success,
            "file_deleted": file_deleted,
            "message": f"Document '{filename}' successfully removed from DB and disk."
        }
    except Exception as e:
        logger.error(f"Deletion failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Endpoint to query retriever and build context
@app.post("/api/query")
def query_knowledge_base(payload: QueryRequest):
    if not payload.query.strip():
        raise HTTPException(status_code=400, detail="Query string cannot be empty")
        
    try:
        docs = retriever.retrieve(
            query=payload.query,
            k=payload.k,
            score_threshold=payload.score_threshold,
            selected_files=payload.selected_files
        )
        
        results = []
        for doc in docs:
            results.append({
                "text": doc.page_content,
                "score": float(doc.metadata.get("score", 0.0)),
                "source_file": doc.metadata.get("source_file", "Unknown"),
                "page_number": doc.metadata.get("page_number", 1),
                "file_type": doc.metadata.get("file_type", "")
            })
            
        context = build_context(docs, max_chunks=payload.k)
        
        return {
            "query": payload.query,
            "context": context,
            "results": results,
            "total_matches": len(results)
        }
    except Exception as e:
        logger.error(f"Query retrieval failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Mount static files folder
app.mount("/ui", StaticFiles(directory="ui"), name="ui")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=False)
