"""
Automatic Knowledge Ingestion & RAG VectorDB Updater
=====================================================
Oppdaterer lokal RAG-vektordatabase (ChromaDB) med nye Markdown-rapporter
fra finance_knowledge_bank, med Markdown-aware header chunking,
metadata-bevaring og semantisk verifikasjonstest.

Bruk:
    python update_vectordb.py
    python update_vectordb.py --file "genererte-forskningsrapporter-og-kodefiler.md"
    python update_vectordb.py --dir "G:\\My Drive\\OBX Global Market Spillovers Research\\finance_knowledge_bank"
"""

import os
import sys
import re
import argparse
import hashlib
from pathlib import Path
from typing import List, Dict, Any

# -------------------------------------------------------------------------
# 1. PATH RESOLVER
# -------------------------------------------------------------------------
DEFAULT_KB_PATHS = [
    r"G:\My Drive\OBX Global Market Spillovers Research\finance_knowledge_bank",
    r"G:\Shared drives\OBX Global Market Spillovers Research\finance_knowledge_bank",
    os.path.join(os.getcwd(), "finance_knowledge_bank"),
    os.path.join(os.getcwd(), "..", "finance_knowledge_bank"),
    os.getcwd()
]

def resolve_kb_directory(custom_path: str = None) -> Path:
    if custom_path and os.path.exists(custom_path):
        return Path(custom_path)
    for p in DEFAULT_KB_PATHS:
        if os.path.exists(p):
            return Path(p)
    return Path(os.getcwd())

# -------------------------------------------------------------------------
# 2. MARKDOWN HEADER CHUNKER (Pure Python fallback + LangChain support)
# -------------------------------------------------------------------------
class MarkdownHeaderChunker:
    """
    Deler opp Markdown-dokumenter basert på H1 (#), H2 (##) og H3 (###)
    slik at kodeblokker, formler og tabeller forblir semantisk intakte.
    """
    def __init__(self, min_chunk_len: int = 100, max_chunk_len: int = 2500):
        self.min_chunk_len = min_chunk_len
        self.max_chunk_len = max_chunk_len

    def split_text(self, text: str, source_name: str) -> List[Dict[str, Any]]:
        # Sjekk om langchain_text_splitters er installert
        try:
            from langchain_text_splitters import MarkdownHeaderTextSplitter
            headers = [("#", "H1"), ("##", "H2"), ("###", "H3")]
            splitter = MarkdownHeaderTextSplitter(headers_to_split_on=headers, strip_headers=False)
            lc_docs = splitter.split_text(text)
            chunks = []
            for i, doc in enumerate(lc_docs):
                chunks.append({
                    "content": doc.page_content,
                    "metadata": {
                        "source": source_name,
                        "chunk_index": i,
                        "h1": doc.metadata.get("H1", ""),
                        "h2": doc.metadata.get("H2", ""),
                        "h3": doc.metadata.get("H3", "")
                    }
                })
            return chunks
        except ImportError:
            # Robust ren Python regex-deler
            lines = text.split("\n")
            chunks = []
            current_h1 = ""
            current_h2 = ""
            current_h3 = ""
            current_buffer = []

            for line in lines:
                h1_match = re.match(r"^#\s+(.+)$", line)
                h2_match = re.match(r"^##\s+(.+)$", line)
                h3_match = re.match(r"^###\s+(.+)$", line)

                if h1_match or h2_match or h3_match:
                    if current_buffer:
                        content = "\n".join(current_buffer).strip()
                        if len(content) >= self.min_chunk_len:
                            chunks.append({
                                "content": content,
                                "metadata": {
                                    "source": source_name,
                                    "chunk_index": len(chunks),
                                    "h1": current_h1,
                                    "h2": current_h2,
                                    "h3": current_h3
                                }
                            })
                        current_buffer = []

                    if h1_match:
                        current_h1 = h1_match.group(1).strip()
                        current_h2 = ""
                        current_h3 = ""
                    elif h2_match:
                        current_h2 = h2_match.group(1).strip()
                        current_h3 = ""
                    elif h3_match:
                        current_h3 = h3_match.group(1).strip()

                current_buffer.append(line)

            if current_buffer:
                content = "\n".join(current_buffer).strip()
                if len(content) >= self.min_chunk_len:
                    chunks.append({
                        "content": content,
                        "metadata": {
                            "source": source_name,
                            "chunk_index": len(chunks),
                            "h1": current_h1,
                            "h2": current_h2,
                            "h3": current_h3
                        }
                    })

            return chunks

# -------------------------------------------------------------------------
# 3. EMBEDDING ENGINE RESOLVER
# -------------------------------------------------------------------------
class EmbeddingWrapper:
    """Håndterer BAAI/bge-m3, sentence-transformers, eller Ollama embeddings."""
    def __init__(self, model_name: str = "BAAI/bge-m3"):
        self.model_name = model_name
        self.engine = None
        self._init_engine()

    def _init_engine(self):
        try:
            from sentence_transformers import SentenceTransformer
            print(f"📦 Laster embedding-modell: {self.model_name}...")
            self.engine = SentenceTransformer(self.model_name)
            self.type = "sentence_transformers"
        except Exception as e:
            print(f"⚠️ Kunne ikke laste lokal SentenceTransformer ({e}). Forsøker standard ChromaDB-embedding.")
            self.type = "chroma_default"

    def embed_documents(self, docs: List[str]) -> List[List[float]]:
        if self.type == "sentence_transformers" and self.engine is not None:
            return self.engine.encode(docs, show_progress_bar=True, normalize_embeddings=True).tolist()
        return None  # Lar ChromaDB bruke sin standard hvis ingen modell er definert

    def embed_query(self, query: str) -> List[float]:
        if self.type == "sentence_transformers" and self.engine is not None:
            return self.engine.encode(query, normalize_embeddings=True).tolist()
        return None

# -------------------------------------------------------------------------
# 4. CHROMA VECTOR DATABASE UPSERTER
# -------------------------------------------------------------------------
def upsert_to_chromadb(chunks: List[Dict[str, Any]], db_dir: str = "./chroma_finance_kb", collection_name: str = "obx_knowledge_bank"):
    try:
        import chromadb
        from chromadb.config import Settings
    except ImportError:
        print("❌ Feil: 'chromadb' er ikke installert. Kjør: pip install chromadb sentence-transformers")
        sys.exit(1)

    os.makedirs(db_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=db_dir)
    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )

    embedder = EmbeddingWrapper()

    documents = [c["content"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]
    
    # Generer deterministiske unike ID-er basert på filnavn og innholdshash
    ids = []
    for c in chunks:
        content_hash = hashlib.md5(c["content"].encode("utf-8")).hexdigest()[:12]
        chunk_id = f"{c['metadata']['source']}#chunk_{c['metadata']['chunk_index']}_{content_hash}"
        ids.append(chunk_id)

    print(f"\n🔄 Indekserer {len(documents)} kunnskapsblokker inn i samlingen '{collection_name}'...")
    
    embeddings = embedder.embed_documents(documents)
    
    # Batch-opplasting (Chroma foretrekker partier på f.eks. 100-200)
    batch_size = 100
    for i in range(0, len(documents), batch_size):
        end_idx = min(i + batch_size, len(documents))
        batch_kwargs = {
            "ids": ids[i:end_idx],
            "documents": documents[i:end_idx],
            "metadatas": metadatas[i:end_idx]
        }
        if embeddings is not None:
            batch_kwargs["embeddings"] = embeddings[i:end_idx]
        
        collection.upsert(**batch_kwargs)
        print(f"  ✓ Upserted blokker {i+1} til {end_idx} av {len(documents)}")

    total_count = collection.count()
    print(f"\n✅ Ferdig! Samlingen '{collection_name}' inneholder nå totalt {total_count} indekserte kunnskapsblokker.")

    # -------------------------------------------------------------------------
    # 5. SEMANTISK TEST & VERIFIKASJON
    # -------------------------------------------------------------------------
    test_queries = [
        "Hvordan fungerer Variable Selection Network i TFT-modellen?",
        "Hva er reglene for 3.0x friksjonsvakten og vetorett?",
        "Hva er out-of-sample korrelasjonen for 25-aksjers OBX kurven?"
    ]
    
    print("\n" + "="*70)
    print("🔍 KJØRER AUTOMATISK VERIFIKASJONSTEST AV NYKUNNSKAP")
    print("="*70)
    
    for q in test_queries:
        print(f"\nSpørsmål: '{q}'")
        if embeddings is not None:
            q_emb = embedder.embed_query(q)
            results = collection.query(query_embeddings=[q_emb], n_results=1)
        else:
            results = collection.query(query_texts=[q], n_results=1)
        
        if results and results["documents"] and results["documents"][0]:
            top_doc = results["documents"][0][0]
            top_meta = results["metadatas"][0][0]
            top_h2 = top_meta.get("h2", "Uten tittel")
            snippet = top_doc[:220].replace("\n", " ")
            print(f"  🎯 Treff i seksjon: [{top_h2}] (Kilde: {top_meta.get('source')})")
            print(f"  📝 Utdrag: \"{snippet}...\"")
        else:
            print("  ⚠️ Ingen treff returnert.")

# -------------------------------------------------------------------------
# HOVEDPROGRAM
# -------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Oppdater RAG VectorDB med OBX forskningsrapporter")
    parser.add_argument("--dir", type=str, default=None, help="Sti til finance_knowledge_bank mappen")
    parser.add_argument("--file", type=str, default="genererte-forskningsrapporter-og-kodefiler.md", help="Spesifikk fil som skal indekseres")
    parser.add_argument("--db_dir", type=str, default="./chroma_finance_kb", help="Mappe for persistent ChromaDB")
    args = parser.parse_args()

    kb_dir = resolve_kb_directory(args.dir)
    target_file = kb_dir / args.file

    print(f"📂 Søker i kunnskapsbank: {kb_dir}")
    if not target_file.exists():
        # Let i arbeidskatalogen også
        alt_file = Path(os.getcwd()) / args.file
        if alt_file.exists():
            target_file = alt_file
        else:
            print(f"❌ Fant ikke filen '{args.file}' i hverken '{kb_dir}' eller '{os.getcwd()}'.")
            print("Vennligst last ned 'genererte-forskningsrapporter-og-kodefiler.md' fra Studio-panelet og plasser den i mappen.")
            sys.exit(1)

    print(f"📄 Laster inn: {target_file}")
    with open(target_file, "r", encoding="utf-8") as f:
        text = f.read()

    chunker = MarkdownHeaderChunker()
    chunks = chunker.split_text(text, source_name=args.file)
    print(f"🧩 Dokumentet er delt opp i {len(chunks)} semantiske strukturerte blokker.")

    upsert_to_chromadb(chunks, db_dir=args.db_dir)

if __name__ == "__main__":
    main()
