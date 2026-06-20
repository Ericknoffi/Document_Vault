from langchain_core.documents import Document

from qdrant_client.models import (
    Filter,
    FieldCondition,
    MatchValue,
    MatchAny
)

from .embeddings import get_embedding_model
from .config import logger
from .vectorstore import QdrantManager


class Retriever:

   
    
    def __init__(self,vector_store: QdrantManager):
        
        self.vector_store=vector_store
        self.embedding_model = (
            get_embedding_model()
        )
    def retrieve(self, query: str, k: int = 5, source_file: str = None, document_id: str = None, score_threshold: float = 0.5, selected_files: list = None):

        try:
            logger.info(
                f"Retrieving documents for query {query}"
            )

            query_embedding = (
                self.embedding_model.encode(
                    f"Represent this sentence for searching relevant passages: {query}",
                    normalize_embeddings=True
                )
                .tolist()
            )
            conditions = []

            if source_file:

                conditions.append(
                    FieldCondition(
                        key="source_file",
                        match=MatchValue(
                            value=source_file
                        )
                    )
                )
            
            if selected_files:
                conditions.append(
                    FieldCondition(
                        key="source_file",
                        match=MatchAny(
                            any=selected_files
                        )
                    )
                )
            
            if document_id:
                
                conditions.append(
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(
                            value=document_id
                        )
                    )
                )
            query_filter = None

            if conditions:
                query_filter = Filter(
                    must=conditions
                )

            results = self.vector_store.search(
                query_vector=query_embedding,
                query_filter=query_filter,
                limit=k
            )
            documents = []

            for result in results:

                if result.score < score_threshold:
                    continue

                payload = result.payload

                doc = Document(
                    page_content=payload["text"],
                    metadata={
                        key: value

                        for key, value in payload.items()
                        if key != "text"
                    }
                )

                doc.metadata["score"] = result.score

                documents.append(doc)

            logger.info(
                f"Retrieved {len(documents)} chunks"
            )

            return documents

        except Exception as e:

            logger.error(
                f"Retrieval failed: {e}"
            )

            return []

def build_context(
    documents,
    max_chunks=5
):

    context_parts = []

    for doc in documents[:max_chunks]:

        source = doc.metadata.get(
            "source_file",
            "Unknown"
        )

        context_parts.append(
            f"[Source: {source}]\n{doc.page_content}"
        )

    return "\n\n".join(
        context_parts
    )