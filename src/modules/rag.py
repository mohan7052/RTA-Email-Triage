"""
Vector database and RAG (Retrieval Augmented Generation) module
Handles compliance document storage and retrieval
"""

import os
import json
import hashlib
import re
from typing import List, Dict, Any, Tuple, Optional
import numpy as np
import faiss
from pathlib import Path
from src.config import settings
from src.logger import get_logger
from src.modules.llm import llm_service
from openai import OpenAI

logger = get_logger("rag")


class VectorDB:
    """Vector database for compliance documents using FAISS"""
    
    def __init__(self, db_path: str = settings.VECTOR_DB_PATH, dim: int = settings.EMBEDDING_DIM):
        """
        Initialize vector database
        
        Args:
            db_path: Path to store vector database
            dim: Embedding dimension (1536 for text-embedding-3-small)
        """
        self.db_path = Path(db_path)
        self.db_path.mkdir(exist_ok=True, parents=True)
        
        self.index_path = self.db_path / "index.faiss"
        self.metadata_path = self.db_path / "metadata.json"
        self.embeddings_path = self.db_path / "embeddings.npy"
        
        self.dim = dim
        self.index = None
        self.metadata = {}
        self.embeddings = None
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        
        self._load_index()
    
    def _load_index(self):
        """Load existing FAISS index and metadata"""
        if self.index_path.exists():
            try:
                self.index = faiss.read_index(str(self.index_path))
                logger.info(f"Loaded FAISS index with {self.index.ntotal} vectors")
                
                if self.metadata_path.exists():
                    with open(self.metadata_path, 'r') as f:
                        self.metadata = json.load(f)
                    logger.info(f"Loaded metadata for {len(self.metadata)} documents")
            except Exception as e:
                logger.warning(f"Failed to load index: {str(e)}. Creating new index.")
                self.index = faiss.IndexFlatL2(self.dim)
        else:
            # Create new index
            self.index = faiss.IndexFlatL2(self.dim)
            logger.info("Created new FAISS index")
    
    def _save_index(self):
        """Save FAISS index and metadata"""
        faiss.write_index(self.index, str(self.index_path))
        with open(self.metadata_path, 'w') as f:
            json.dump(self.metadata, f, indent=2)
        logger.debug("Saved FAISS index and metadata")
    
    def get_embedding(self, text: str) -> np.ndarray:
        """Get embedding for text using OpenAI API"""
        try:
            response = self.client.embeddings.create(
                model=settings.EMBEDDING_MODEL,
                input=text[:8191]  # API limit
            )
            return np.array(response.data[0].embedding, dtype=np.float32)
        except Exception as e:
            logger.error(f"Error getting embedding: {str(e)}")
            raise
    
    def add_document(self, doc_id: str, content: str, metadata: Dict[str, Any]):
        """
        Add document to vector database
        
        Args:
            doc_id: Unique document identifier
            content: Document text content
            metadata: Additional metadata (doc_type, version, etc.)
        """
        try:
            # Get embedding
            embedding = self.get_embedding(content)
            
            # Add to FAISS
            self.index.add(np.array([embedding], dtype=np.float32))
            
            # Store metadata
            self.metadata[str(self.index.ntotal - 1)] = {
                "doc_id": doc_id,
                "content": content[:1000],  # Store preview
                "metadata": metadata,
                "full_length": len(content)
            }
            
            self._save_index()
            logger.info(f"Added document {doc_id} to vector DB (total: {self.index.ntotal})")
            
        except Exception as e:
            logger.error(f"Error adding document: {str(e)}")
            raise
    
    def search(self, query: str, k: int = settings.TOP_K_DOCUMENTS) -> List[Tuple[str, float]]:
        """
        Search for similar documents
        
        Args:
            query: Query text
            k: Number of results to return
            
        Returns:
            List of (document_content, similarity_score) tuples
        """
        try:
            if self.index.ntotal == 0:
                logger.warning("Vector DB is empty")
                return []
            
            # Get query embedding
            query_embedding = self.get_embedding(query)
            
            # Search FAISS
            distances, indices = self.index.search(
                np.array([query_embedding], dtype=np.float32),
                min(k, self.index.ntotal)
            )
            
            results = []
            for idx, distance in zip(indices[0], distances[0]):
                if idx >= 0:  # Valid index
                    meta = self.metadata.get(str(idx), {})
                    similarity = 1 / (1 + distance)  # Convert distance to similarity
                    results.append((meta.get("content", ""), float(similarity)))
            
            logger.debug(f"Found {len(results)} similar documents")
            return results
            
        except Exception as e:
            logger.error(f"Error searching vector DB: {str(e)}")
            return []


class ComplianceRAG:
    """RAG system for compliance documents"""
    
    def __init__(self):
        """Initialize RAG system"""
        self.vector_db = VectorDB()
        self.raw_documents: List[Dict[str, Any]] = []
    
    def ingest_documents(self, docs: List[Dict[str, str]]):
        """
        Ingest compliance documents
        
        Args:
            docs: List of dicts with keys: id, content, type (SEBI/AMFI/SOP), version
        """
        try:
            ingested_chunks = 0
            fallback_only_chunks = 0

            for doc in docs:
                doc_id = doc.get("id", f"doc_{len(self.vector_db.metadata)}")
                content = doc.get("content", "")
                
                if not content:
                    logger.warning(f"Skipping empty document: {doc_id}")
                    continue
                
                # Chunk large documents
                chunks = self._chunk_text(content, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)

                self.raw_documents.append(
                    {
                        "doc_id": doc_id,
                        "content": content,
                        "type": doc.get("type", "Unknown"),
                        "version": doc.get("version", "1.0"),
                    }
                )
                
                for i, chunk in enumerate(chunks):
                    chunk_id = f"{doc_id}_chunk_{i}"
                    metadata = {
                        "original_doc_id": doc_id,
                        "doc_type": doc.get("type", "Unknown"),
                        "version": doc.get("version", "1.0"),
                        "chunk_index": i,
                        "total_chunks": len(chunks)
                    }
                    
                    try:
                        self.vector_db.add_document(chunk_id, chunk, metadata)
                        ingested_chunks += 1
                    except Exception as e:
                        # Fallback mode: keep raw documents retrievable even if embeddings fail.
                        fallback_only_chunks += 1
                        logger.warning(f"Embedding ingestion failed for {chunk_id}: {str(e)}")
            
            logger.info(
                f"Ingested {len(docs)} documents | vector_chunks={ingested_chunks} | fallback_chunks={fallback_only_chunks}"
            )
            
        except Exception as e:
            logger.error(f"Error ingesting documents: {str(e)}")
            raise
    
    def _chunk_text(self, text: str, chunk_size: int, overlap: int) -> List[str]:
        """
        Chunk text into overlapping segments
        
        Args:
            text: Text to chunk
            chunk_size: Size of each chunk (approximate)
            overlap: Overlap between chunks
            
        Returns:
            List of text chunks
        """
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            
            # Try to break at sentence boundary
            if end < len(text):
                last_period = chunk.rfind('.')
                if last_period > chunk_size * 0.7:
                    end = start + last_period + 1
            
            chunks.append(text[start:end].strip())
            start = end - overlap
        
        return chunks
    
    def retrieve_context(self, query: str, k: int = settings.TOP_K_DOCUMENTS) -> List[str]:
        """
        Retrieve compliance context for a query
        
        Args:
            query: Query text (email content)
            k: Number of documents to retrieve
            
        Returns:
            List of relevant document texts
        """
        try:
            results = self.vector_db.search(query, k=k)
            
            if not results:
                return self._keyword_fallback_retrieve(query, k)
            
            # Extract document texts
            docs = [doc_text for doc_text, _ in results]
            
            logger.debug(f"Retrieved {len(docs)} document chunks")
            return docs
            
        except Exception as e:
            logger.error(f"Error retrieving context: {str(e)}")
            return self._keyword_fallback_retrieve(query, k)

    def _keyword_fallback_retrieve(self, query: str, k: int) -> List[str]:
        """Fallback retrieval using simple keyword overlap when embeddings are unavailable."""
        if not self.raw_documents:
            logger.warning("No fallback raw documents available for retrieval")
            return []

        query_tokens = set(re.findall(r"[a-zA-Z0-9]{3,}", query.lower()))
        if not query_tokens:
            return [d["content"][:700] for d in self.raw_documents[:k]]

        scored_docs: List[Tuple[float, str]] = []
        for doc in self.raw_documents:
            content = doc.get("content", "")
            content_tokens = set(re.findall(r"[a-zA-Z0-9]{3,}", content.lower()))
            overlap = len(query_tokens.intersection(content_tokens))
            if overlap > 0:
                scored_docs.append((float(overlap), content[:900]))

        if not scored_docs:
            logger.warning("Keyword fallback found no overlap; returning top raw docs")
            return [d["content"][:700] for d in self.raw_documents[:k]]

        scored_docs.sort(key=lambda x: x[0], reverse=True)
        docs = [content for _, content in scored_docs[:k]]
        logger.info(f"Fallback retrieval returned {len(docs)} document chunks")
        return docs
    
    def validate_response_grounding(
        self,
        response: str,
        retrieved_docs: List[str]
    ) -> Dict[str, Any]:
        """
        Validate that response is grounded in retrieved documents
        
        Uses LLM to check for hallucination
        """
        return llm_service.validate_against_compliance(response, retrieved_docs)


# Global RAG instance
compliance_rag = ComplianceRAG()
