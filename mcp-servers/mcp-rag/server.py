import os
import uuid
import asyncio
import logging
from typing import List, Optional

# Third-party imports
from pinecone import Pinecone
from sentence_transformers import SentenceTransformer, CrossEncoder
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pinecone_text.sparse import BM25Encoder
from mcp.server.fastmcp import FastMCP, Context

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp-rag")

mcp = FastMCP("Semiconductor Knowledge Base")

# --- INITIALIZATION ---

# 1. Vector Database
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index_name = os.getenv("PINECONE_INDEX", "semi-intel-index")
index = pc.Index(index_name)

# 2. Embedding Model (Dense Vectors)
# Optimized for semantic search
model = SentenceTransformer('all-MiniLM-L6-v2')

# 3. Re-ranking Model (Optimization: Cross-Encoder)
# Reranks top-k results for high precision
reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

# 4. Sparse Encoder (Optimization: Hybrid Search / BM25)
# Used for keyword matching (Part Numbers)
bm25 = BM25Encoder.default()

# 5. Text Splitter (Enterprise Chunking)
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=500,
    chunk_overlap=50,
    separators=["\n\n", "\n", " ", ""]
)

# --- BACKGROUND TASKS ---

async def _heavy_ingest(text: str, source: str, doc_type: str):
    """
    Background worker to split, encode, and upsert documents.
    Prevents API timeouts on large files.
    """
    try:
        logger.info(f"Starting ingestion for {source}...")
        chunks = text_splitter.split_text(text)
        
        vectors = []
        for chunk in chunks:
            # Generate ID
            chunk_id = str(uuid.uuid4())
            
            # A. Dense Encoding
            dense_vector = model.encode(chunk).tolist()
            
            # B. Sparse Encoding (Optimization: Hybrid)
            sparse_vector = bm25.encode_documents(chunk)
            
            vectors.append({
                "id": chunk_id,
                "values": dense_vector,
                "sparse_values": sparse_vector,
                "metadata": {
                    "text": chunk,
                    "source": source,
                    "source_type": doc_type
                }
            })
        
        # Batch Upsert (100 at a time)
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            index.upsert(vectors=batch)
            
        logger.info(f"Ingestion complete for {source}. {len(chunks)} chunks added.")
        
    except Exception as e:
        logger.error(f"Ingestion failed for {source}: {e}")

# --- MCP TOOLS ---

@mcp.tool()
def query_knowledge_base(query: str, doc_type: str = "all", top_k: int = 5) -> str:
    """
    Advanced Hybrid Search (Semantic + Keyword) with Re-ranking.
    
    Args:
        query: The user question or keyword.
        doc_type: Optional filter (e.g., 'datasheet', 'report', 'meeting_note').
        top_k: Number of results to return (default 5).
    """
    try:
        # 1. Generate Vectors
        dense_vector = model.encode(query).tolist()
        sparse_vector = bm25.encode_queries(query)
        
        # 2. Build Filter
        filter_dict = {}
        if doc_type != "all":
            filter_dict = {"source_type": doc_type}

        # 3. Hybrid Query (Optimization: Fetch more results for re-ranking)
        # Fetch 3x the requested amount to allow the Re-ranker to filter noise
        fetch_k = top_k * 3
        
        results = index.query(
            vector=dense_vector,
            sparse_vector=sparse_vector,
            top_k=fetch_k,
            include_metadata=True,
            filter=filter_dict
        )
        
        if not results['matches']:
            return "No relevant data found in Knowledge Base."

        # 4. Prepare for Re-ranking
        passages = []
        metadata_map = {}
        
        for match in results['matches']:
            text = match['metadata'].get('text', '')
            passages.append([query, text])
            metadata_map[text] = match['metadata']

        # 5. Re-rank (Optimization: Cross-Encoder)
        # Scores the semantic relationship between Query and Document
        scores = reranker.predict(passages)
        
        # Sort by Re-ranker score (High to Low)
        ranked_results = sorted(zip(passages, scores), key=lambda x: x[1], reverse=True)
        
        # 6. Format Output
        final_context = []
        for (q, text), score in ranked_results[:top_k]:
            # Threshold filter (Optional: ignore very low scores)
            if score > -2.0: # Logits can be negative, threshold depends on model
                meta = metadata_map[text]
                source = meta.get('source', 'Unknown')
                doc_type_meta = meta.get('source_type', 'General')
                
                final_context.append(
                    f"[Source: {source} ({doc_type_meta}) | Relevance: {score:.2f}]\n{text}\n"
                )

        return "\n---\n".join(final_context) if final_context else "No relevant data found after re-ranking."

    except Exception as e:
        return f"Search error: {str(e)}"

@mcp.tool()
async def ingest_text_snippet(text: str, source: str, doc_type: str = "general", ctx: Context = None) -> str:
    """
    Ingests text into the Knowledge Base asynchronously.
    
    Args:
        text: The raw text content.
        source: Filename or URL source.
        doc_type: Category (datasheet, report, email).
    """
    if not text or len(text) < 10:
        return "Text too short to ingest."

    # Optimization: Async Background Task
    # FastMCP context allows us to trigger work without blocking response
    # We use asyncio.create_task to detach execution
    asyncio.create_task(_heavy_ingest(text, source, doc_type))
    
    return f"Ingestion queued for '{source}'. It will be searchable shortly."

if __name__ == "__main__":
    mcp.run()