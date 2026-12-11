#!/usr/bin/env python3
"""
Build Embeddings for RAG Chat
Chunks all portfolio data and generates embeddings using OpenAI text-embedding-3-small.
Saves to chat_data/embeddings.json for retrieval at query time.

Optional: the site chat already retrieves with BM25 and needs no key. When this
file exists and the server has an OpenAI or NVIDIA key, dense and BM25 rankings
are fused (api/services/rag.py).
"""
import sys
import json
import math
from pathlib import Path
from ai_config import get_embedding, OPENAI_EMBEDDING_MODEL

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
from api.services.rag import build_corpus  # noqa: E402  (same chunks the BM25 index uses)

OUTPUT_DIR = BASE_DIR / "chat_data"


def build_all_chunks():
    """Build all chunks from portfolio knowledge base + blog data."""
    return build_corpus()


# ============ EMBEDDING ============

def cosine_similarity(a, b):
    """Compute cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0
    return dot / (norm_a * norm_b)


def embed_texts(texts):
    """Generate embeddings for a list of texts using OpenAI."""
    embeddings = []
    batch_size = 10  # Process in batches
    
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        print(f"  Embedding batch {i // batch_size + 1}/{(len(texts) + batch_size - 1) // batch_size}...")
        
        for text in batch:
            embedding = get_embedding(text)
            embeddings.append(embedding)
    
    return embeddings


def main():
    """Build and save embeddings."""
    print("🧠 Building RAG Embeddings")
    
    
    # Build chunks
    chunks = build_all_chunks()
    print(f"  📦 {len(chunks)} chunks created")
    
    # Generate embeddings
    texts = [c["text"] for c in chunks]
    embeddings = embed_texts(texts)
    if not embeddings or embeddings[0] is None:
        print("  ❌ No embeddings generated (offline or API failure). Aborting.")
        return 1
    if len(embeddings) != len(chunks):
        print(f"  ❌ Embedding count mismatch ({len(embeddings)} vs {len(chunks)}). Aborting.")
        return 1
    print(f"  ✅ {len(embeddings)} embeddings generated (dim={len(embeddings[0])})")
    
    # Build output
    output = {
        "model": OPENAI_EMBEDDING_MODEL,
        "dimension": len(embeddings[0]),
        "total_chunks": len(chunks),
        "chunks": []
    }
    
    for chunk, embedding in zip(chunks, embeddings, strict=True):
        output["chunks"].append({
            "id": chunk["id"],
            "type": chunk["type"],
            "title": chunk["title"],
            "text": chunk["text"],
            "embedding": embedding
        })
    
    # Save
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / "embeddings.json"
    output_path.write_text(json.dumps(output, ensure_ascii=False), encoding="utf-8")
    
    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"  💾 Saved: {output_path} ({size_mb:.1f} MB)")
    print("  📊 Chunks by type:")
    types = {}
    for c in chunks:
        types[c["type"]] = types.get(c["type"], 0) + 1
    for t, count in sorted(types.items()):
        print(f"      {t}: {count}")


if __name__ == "__main__":
    raise SystemExit(main())
