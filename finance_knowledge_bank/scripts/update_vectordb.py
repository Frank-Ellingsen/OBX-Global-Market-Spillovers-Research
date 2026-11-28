#!/usr/bin/env python3
"""
Automatic Knowledge Ingestion & Dual-Vault RAG VectorDB Updater
===============================================================
Canonical location: `finance_knowledge_bank/scripts/update_vectordb.py`
Updates both:
  1. Local ChromaDB vector collection (`%LOCALAPPDATA%/OBX25_Spillovers/chroma_finance_kb` on Google Drive mounts)
     using Markdown-header-aware chunking (`H1`/`H2`/`H3`) and locally cached embeddings.
  2. Project-canonical DuckDB + BM25 Knowledge Vault (`finance_vector_vault.duckdb`).
"""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

VAULT_SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = VAULT_SCRIPTS_DIR.parent.parent


def _default_chroma_dir() -> Path:
    root_str = str(PROJECT_ROOT).lower()
    if "my drive" in root_str or "shared drives" in root_str:
        local_base = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()))
        return local_base / "OBX25_Spillovers" / "chroma_finance_kb"
    return PROJECT_ROOT / "finance_knowledge_bank" / "storage" / "chroma_finance_kb"


DEFAULT_CHROMA_DIR = _default_chroma_dir()
_MODEL_CACHE: Dict[str, Any] = {}

DEFAULT_KB_PATHS = [
    str(PROJECT_ROOT / "finance_knowledge_bank"),
    r"G:\My Drive\OBX Global Market Spillovers Research\finance_knowledge_bank",
    r"G:\Shared drives\OBX Global Market Spillovers Research\finance_knowledge_bank",
    os.path.join(os.getcwd(), "finance_knowledge_bank"),
]


def resolve_kb_directory(custom_path: Optional[str] = None) -> Path:
    if custom_path and os.path.exists(custom_path):
        return Path(custom_path)
    for p in DEFAULT_KB_PATHS:
        if os.path.exists(p):
            return Path(p)
    return PROJECT_ROOT / "finance_knowledge_bank"


class MarkdownHeaderChunker:
    """Splits Markdown documents on H1 (#), H2 (##), and H3 (###) boundaries."""

    def __init__(self, min_chunk_len: int = 80, max_chunk_len: int = 2500):
        self.min_chunk_len = min_chunk_len
        self.max_chunk_len = max_chunk_len

    def split_text(self, text: str, source_name: str) -> List[Dict[str, Any]]:
        try:
            from langchain_text_splitters import MarkdownHeaderTextSplitter

            headers = [("#", "H1"), ("##", "H2"), ("###", "H3")]
            splitter = MarkdownHeaderTextSplitter(headers_to_split_on=headers, strip_headers=False)
            lc_docs = splitter.split_text(text)
            chunks: List[Dict[str, Any]] = []
            for doc in lc_docs:
                content = doc.page_content.strip()
                if len(content) < self.min_chunk_len:
                    continue
                chunks.append(
                    {
                        "content": content[: self.max_chunk_len],
                        "metadata": {
                            "source": source_name,
                            "chunk_index": len(chunks),
                            "h1": str(doc.metadata.get("H1", "")),
                            "h2": str(doc.metadata.get("H2", "")),
                            "h3": str(doc.metadata.get("H3", "")),
                        },
                    }
                )
            if chunks:
                return chunks
        except ImportError:
            pass

        lines = text.split("\n")
        chunks = []
        current_h1, current_h2, current_h3 = "", "", ""
        current_buffer: List[str] = []

        for line in lines:
            h1_match = re.match(r"^#\s+(.+)$", line)
            h2_match = re.match(r"^##\s+(.+)$", line)
            h3_match = re.match(r"^###\s+(.+)$", line)

            if h1_match or h2_match or h3_match:
                if current_buffer:
                    content = "\n".join(current_buffer).strip()
                    if len(content) >= self.min_chunk_len:
                        chunks.append(
                            {
                                "content": content[: self.max_chunk_len],
                                "metadata": {
                                    "source": source_name,
                                    "chunk_index": len(chunks),
                                    "h1": current_h1,
                                    "h2": current_h2,
                                    "h3": current_h3,
                                },
                            }
                        )
                    current_buffer = []

                if h1_match:
                    current_h1, current_h2, current_h3 = h1_match.group(1).strip(), "", ""
                elif h2_match:
                    current_h2, current_h3 = h2_match.group(1).strip(), ""
                elif h3_match:
                    current_h3 = h3_match.group(1).strip()

            current_buffer.append(line)

        if current_buffer:
            content = "\n".join(current_buffer).strip()
            if len(content) >= self.min_chunk_len:
                chunks.append(
                    {
                        "content": content[: self.max_chunk_len],
                        "metadata": {
                            "source": source_name,
                            "chunk_index": len(chunks),
                            "h1": current_h1,
                            "h2": current_h2,
                            "h3": current_h3,
                        },
                    }
                )

        return chunks


class EmbeddingWrapper:
    CANDIDATES = [
        "sentence-transformers/all-MiniLM-L6-v2",
        "intfloat/multilingual-e5-small",
        "BAAI/bge-m3",
    ]

    def __init__(self, model_name: Optional[str] = None, allow_download: bool = False):
        self.requested_model = model_name
        self.allow_download = allow_download
        self.model_name = ""
        self.engine = None
        self.type = "local_hash_384"
        self._init_engine()

    def _init_engine(self) -> None:
        candidates = [self.requested_model] if self.requested_model else self.CANDIDATES
        try:
            from sentence_transformers import SentenceTransformer

            for cand in candidates:
                if not cand:
                    continue
                cache_key = f"{cand}:{self.allow_download}"
                if cache_key in _MODEL_CACHE:
                    self.engine = _MODEL_CACHE[cache_key]
                    self.model_name = cand
                    self.type = "sentence_transformers"
                    return
                try:
                    eng = SentenceTransformer(cand, local_files_only=not self.allow_download)
                    _MODEL_CACHE[cache_key] = eng
                    self.engine = eng
                    self.model_name = cand
                    self.type = "sentence_transformers"
                    print(f"[Embeddings] Loaded local SentenceTransformer: {cand}")
                    return
                except Exception:
                    continue
        except ImportError:
            pass

        print("[Embeddings] Using fast deterministic local 384-d lexical-ngram embedder.")
        self.type = "local_hash_384"
        self.model_name = "local_hash_384"

    @staticmethod
    def _hash_embed(text: str, dim: int = 384) -> List[float]:
        vec = [0.0] * dim
        tokens = re.findall(r"[a-zA-Z0-9æøåÆØÅ]{2,}", text.lower())
        for tok in tokens:
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
            vec[h % dim] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def _is_e5(self) -> bool:
        return "e5" in self.model_name.lower()

    def embed_documents(self, docs: List[str]) -> Optional[List[List[float]]]:
        if self.type == "sentence_transformers" and self.engine is not None:
            inputs = [f"passage: {d}" for d in docs] if self._is_e5() else docs
            return self.engine.encode(inputs, batch_size=32, show_progress_bar=False, normalize_embeddings=True).tolist()
        return [self._hash_embed(d) for d in docs]

    def embed_query(self, query: str) -> Optional[List[float]]:
        if self.type == "sentence_transformers" and self.engine is not None:
            q_in = f"query: {query}" if self._is_e5() else query
            return self.engine.encode(q_in, show_progress_bar=False, normalize_embeddings=True).tolist()
        return self._hash_embed(query)


def upsert_to_chromadb(
    chunks: List[Dict[str, Any]],
    db_dir: str = str(DEFAULT_CHROMA_DIR),
    collection_name: str = "obx_knowledge_bank",
    model_name: Optional[str] = None,
    allow_download: bool = False,
    run_verification: bool = True,
) -> Dict[str, Any]:
    import chromadb

    os.makedirs(db_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=db_dir)
    embedder = EmbeddingWrapper(model_name=model_name, allow_download=allow_download)
    safe_col_name = f"{collection_name}_st"
    collection = client.get_or_create_collection(
        name=safe_col_name,
        metadata={"hnsw:space": "cosine", "embedder": embedder.model_name or "local_hash_384"},
    )

    documents = [c["content"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]
    ids = [
        f"{c['metadata']['source']}#chunk_{c['metadata']['chunk_index']}_{hashlib.md5(c['content'].encode('utf-8')).hexdigest()[:12]}"
        for c in chunks
    ]

    embeddings = embedder.embed_documents(documents)
    batch_size = 100
    for i in range(0, len(documents), batch_size):
        end_idx = min(i + batch_size, len(documents))
        batch_kwargs: Dict[str, Any] = {
            "ids": ids[i:end_idx],
            "documents": documents[i:end_idx],
            "metadatas": metadatas[i:end_idx],
        }
        if embeddings is not None:
            batch_kwargs["embeddings"] = embeddings[i:end_idx]
        collection.upsert(**batch_kwargs)

    total_count = collection.count()
    verification_hits: List[Dict[str, str]] = []

    if run_verification:
        test_queries = [
            "Hvordan fungerer Variable Selection Network i TFT-modellen?",
            "Hva er reglene for 3.0x friksjonsvakten og vetorett?",
            "Hva er out-of-sample korrelasjonen for 25-aksjers OBX kurven?",
        ]
        print("\n" + "=" * 70)
        print(" RUNNING SEMANTIC VERIFICATION SUITE (CHROMADB)")
        print("=" * 70)
        for q in test_queries:
            q_emb = embedder.embed_query(q)
            results = collection.query(query_embeddings=[q_emb], n_results=1)
            if results and results.get("documents") and results["documents"][0]:
                top_doc = results["documents"][0][0]
                top_meta = results["metadatas"][0][0]
                top_sec = top_meta.get("h2") or top_meta.get("h1") or "Overview"
                snippet = top_doc[:200].replace("\n", " ")
                verification_hits.append(
                    {
                        "query": q,
                        "source": str(top_meta.get("source", "")),
                        "section": str(top_sec),
                        "snippet": snippet,
                    }
                )
                print(f"\nQ: {q}\n  -> [{top_sec}] ({top_meta.get('source')}): {snippet}...")

    return {
        "collection": safe_col_name,
        "embedder": embedder.model_name,
        "upserted_chunks": len(documents),
        "total_collection_chunks": total_count,
        "verification_hits": verification_hits,
    }


def sync_duckdb_vault() -> Optional[Dict[str, Any]]:
    if str(VAULT_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(VAULT_SCRIPTS_DIR))
    from ingest_knowledge_vault import run_ingestion

    return run_ingestion()


def run_vectordb_update(
    kb_dir: Optional[str] = None,
    target_filename: str = "genererte-forskningsrapporter-og-kodefiler.md",
    index_all_md: bool = False,
    db_dir: str = str(DEFAULT_CHROMA_DIR),
    sync_duckdb: bool = True,
    allow_download: bool = False,
    run_verification: bool = True,
) -> Dict[str, Any]:
    resolved_kb = resolve_kb_directory(kb_dir)
    chunker = MarkdownHeaderChunker()
    all_chunks: List[Dict[str, Any]] = []

    if index_all_md:
        md_files = sorted(
            p for p in resolved_kb.rglob("*.md")
            if "storage" not in p.parts and "scripts" not in p.parts
        )
    else:
        candidate = resolved_kb / target_filename
        if not candidate.exists():
            alt = PROJECT_ROOT / target_filename
            if alt.exists():
                candidate = alt
            else:
                raise FileNotFoundError(f"Could not find '{target_filename}' in '{resolved_kb}' or '{PROJECT_ROOT}'.")
        md_files = [candidate]

    for md_path in md_files:
        text = md_path.read_text(encoding="utf-8", errors="ignore")
        all_chunks.extend(chunker.split_text(text, source_name=md_path.name))

    print(f"[VectorDB] Split {len(md_files)} Markdown file(s) into {len(all_chunks)} structured chunks.")
    chroma_summary = upsert_to_chromadb(
        all_chunks,
        db_dir=db_dir,
        allow_download=allow_download,
        run_verification=run_verification,
    )
    duckdb_summary = sync_duckdb_vault() if sync_duckdb else None

    return {
        "files_indexed": [p.name for p in md_files],
        "chunks_built": len(all_chunks),
        "chroma": chroma_summary,
        "duckdb_vault": duckdb_summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Update ChromaDB and DuckDB Knowledge Vaults with OBX research reports")
    parser.add_argument("--dir", type=str, default=None, help="Path to finance_knowledge_bank directory")
    parser.add_argument("--file", type=str, default="genererte-forskningsrapporter-og-kodefiler.md", help="Specific Markdown file to index")
    parser.add_argument("--all", action="store_true", help="Index all Markdown files in finance_knowledge_bank")
    parser.add_argument("--db_dir", type=str, default=str(DEFAULT_CHROMA_DIR), help="Directory for persistent ChromaDB")
    parser.add_argument("--skip-duckdb", action="store_true", help="Skip DuckDB + BM25 vault synchronization")
    parser.add_argument("--allow-download", action="store_true", help="Allow HuggingFace model download if not cached locally")
    args = parser.parse_args()

    summary = run_vectordb_update(
        kb_dir=args.dir,
        target_filename=args.file,
        index_all_md=args.all,
        db_dir=args.db_dir,
        sync_duckdb=not args.skip_duckdb,
        allow_download=args.allow_download,
        run_verification=True,
    )
    print(
        f"\n[Summary] ChromaDB chunks={summary['chroma']['total_collection_chunks']} "
        f"({summary['chroma']['embedder']}) | DuckDB vault={summary['duckdb_vault']}"
    )


if __name__ == "__main__":
    main()
