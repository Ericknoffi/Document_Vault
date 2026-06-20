from uuid import uuid4

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct
)

from .config import (
    logger,
    VECTOR_SIZE,
    COLLECTION_NAME
)


class QdrantManager:
    
    VECTOR_SIZE = VECTOR_SIZE
    
    def __init__(self,host="localhost",port=6333,collection_name="Knowledge_Base"):
        
        self.collection_name = collection_name

        try:
            self.client = QdrantClient(
                host=host,
                port=port,
                timeout=2.0
            )
            # Check connection
            self.client.get_collections()
            logger.info("Connected to Qdrant Docker service.")
        except Exception as e:
            logger.warning(
                f"Could not connect to Qdrant server at {host}:{port} ({e}). "
                "Falling back to local disk persistence: path='./local_qdrant'"
            )
            self.client = QdrantClient(path="./local_qdrant")

        self._create_collection()

    def _create_collection(self):
        
        collections = [ c.name for c in self.client.get_collections().collections]

        if self.collection_name in collections:

            logger.info(
                "Collection already exist"
            )
            return
        
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(
                size=self.VECTOR_SIZE,
                distance=Distance.COSINE
            )
        )

        logger.info(
            f"Created collection : {self.collection_name}"
        )

    
    def ingest(self,chunks,embeddings):

        points = []

        for chunk, vector in zip(chunks,embeddings):

            points.append(
                PointStruct(
                    id=chunk.metadata.get("chunk_id") or chunk.metadata.get("document_id") or str(uuid4()),
                    vector = vector.tolist(),
                    payload={
                        "text": chunk.page_content,
                        **chunk.metadata
                     }
                )
            )

        self.client.upsert(
            collection_name=self.collection_name,
            wait=True,
            points=points
        )

        logger.info(
            f"Inserted {len(points)} chunks"
        )

    def search(
        self,
        query_vector,
        limit=5,
        query_filter=None
    ):

        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=query_filter,
            limit=limit
        )

        return results.points

    def get_all_source_files(self):
        try:
            results, _ = self.client.scroll(
                collection_name=self.collection_name,
                limit=10000,
                with_payload=True,
                with_vectors=False
            )
            source_files = set()
            for point in results:
                if point.payload and "source_file" in point.payload:
                    source_files.add(point.payload["source_file"])
            return list(source_files)
        except Exception as e:
            logger.error(f"Failed to fetch source files: {e}")
            return []

    def delete_document(self, source_file: str):
        from qdrant_client.models import Filter, FieldCondition, MatchValue
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="source_file",
                            match=MatchValue(value=source_file)
                        )
                    ]
                )
            )
            logger.info(f"Deleted vectors for: {source_file}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete document vectors: {e}")
            return False

    def count_chunks(self):
        try:
            return self.client.count(collection_name=self.collection_name).count
        except Exception as e:
            logger.error(f"Failed to count chunks: {e}")
            return 0