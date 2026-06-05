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

        self.client = QdrantClient(
            host=host,
            port=port
        )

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