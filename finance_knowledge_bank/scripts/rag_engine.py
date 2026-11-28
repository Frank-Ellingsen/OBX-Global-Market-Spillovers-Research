#!/usr/bin/env python3
"""
Hybrid Retrieval & RAG Execution Engine
Combines DuckDB Dense Vector Search + Sparse BM25 Lexical Search via
Reciprocal Rank Fusion (RRF, k=60), with Ollama synthesis + offline extractive fallback.
"""

import json
import pickle
import re
import urllib.request
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
VAULT_DIR = PROJECT_ROOT / "finance_knowledge_bank"
STORAGE_DIR = VAULT_DIR / "storage"
DB_PATH = STORAGE_DIR / "finance_vector_vault.duckdb"
BM25_PATH = STORAGE_DIR / "bm25_index.pickle"

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
OLLAMA_EMBED_URL = "http://localhost:11434/api/embeddings"
EMBED_MODEL = "nomic-embed-text"
LLM_MODEL = "llama3.1:8b"

TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")


class FinancialRAGService:
    def __init__(self, db_path: Path = DB_PATH, bm25_path: Path = BM25_PATH):
        self.db_path = Path(db_path)
        self.bm25_path = Path(bm25_path)

    def _tokenize(self, text: str) -> list[str]:
        return [t.lower() for t in TOKEN_RE.findall(text) if len(t) > 1]

    def get_query_embedding(self, query: str, timeout_s: float = 4.0) -> list[float] | None:
        payload = json.dumps({"model": EMBED_MODEL, "prompt": query}).encode("utf-8")
        req = urllib.request.Request(OLLAMA_EMBED_URL, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8"))["embedding"]
        except Exception:
            return None

    def dense_vector_search(self, query_emb: list[float] | None, top_k: int = 15) -> list[tuple[str, str, float]]:
        if query_emb is None or not self.db_path.exists():
            return []
        con = duckdb.connect(str(self.db_path), read_only=True)
        try:
            has_emb = con.execute("SELECT COUNT(*) FROM document_chunks WHERE embedding IS NOT NULL").fetchone()[0]
            if not has_emb:
                return []
            return con.execute(
                """
                SELECT chunk_id, content, array_cosine_similarity(embedding, ?::FLOAT[768]) AS score
                FROM document_chunks
                WHERE embedding IS NOT NULL
                ORDER BY score DESC
                LIMIT ?
                """,
                [query_emb, top_k],
            ).fetchall()
        finally:
            con.close()

    def bm25_lexical_search(self, query: str, top_k: int = 15) -> list[tuple[str, str, float]]:
        q_tokens = self._tokenize(query)
        if not q_tokens or not self.bm25_path.exists() or not self.db_path.exists():
            return []

        with open(self.bm25_path, "rb") as f:
            bm25 = pickle.load(f)

        k1, b = 1.5, 0.75
        avgdl = max(bm25["avgdl"], 1.0)
        idf = bm25["idf"]
        scores: list[tuple[str, float]] = []

        for cid, tf_map in bm25["chunks"].items():
            dl = bm25["lengths"][cid]
            s = 0.0
            for t in q_tokens:
                if t not in tf_map:
                    continue
                tf = tf_map[t]
                s += idf.get(t, 0.0) * (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / avgdl))
            if s > 0:
                scores.append((cid, s))

        scores.sort(key=lambda x: x[1], reverse=True)
        top_ids = [cid for cid, _ in scores[:top_k]]
        if not top_ids:
            return []

        con = duckdb.connect(str(self.db_path), read_only=True)
        try:
            placeholders = ",".join(["?"] * len(top_ids))
            rows = dict(con.execute(f"SELECT chunk_id, content FROM document_chunks WHERE chunk_id IN ({placeholders})", top_ids).fetchall())
        finally:
            con.close()

        return [(cid, rows[cid], sc) for cid, sc in scores[:top_k] if cid in rows]

    def hybrid_search(self, query: str, top_k: int = 5) -> list[dict]:
        query_emb = self.get_query_embedding(query)
        dense_hits = self.dense_vector_search(query_emb, top_k=15)
        lexical_hits = self.bm25_lexical_search(query, top_k=15)

        rrf_scores: dict[str, float] = {}
        content_map: dict[str, str] = {}
        k_constant = 60

        for rank, (cid, content, _) in enumerate(dense_hits):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (k_constant + rank + 1))
            content_map[cid] = content

        for rank, (cid, content, _) in enumerate(lexical_hits):
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + (1.0 / (k_constant + rank + 1))
            content_map[cid] = content

        sorted_chunks = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        return [{"chunk_id": cid, "score": round(score, 5), "content": content_map[cid]} for cid, score in sorted_chunks]

    def vault_stats(self) -> dict:
        if not self.db_path.exists():
            return {"docs": 0, "chunks": 0, "embedded_chunks": 0}
        con = duckdb.connect(str(self.db_path), read_only=True)
        try:
            docs = con.execute("SELECT COUNT(*) FROM document_catalog").fetchone()[0]
            chunks = con.execute("SELECT COUNT(*) FROM document_chunks").fetchone()[0]
            emb = con.execute("SELECT COUNT(*) FROM document_chunks WHERE embedding IS NOT NULL").fetchone()[0]
            return {"docs": docs, "chunks": chunks, "embedded_chunks": emb}
        finally:
            con.close()

    def ask(self, query: str, conversation_history: list | None = None) -> str:
        hits = self.hybrid_search(query, top_k=4)
        if not hits:
            return "The knowledge bank does not contain indexed evidence matching this query. Run `ingest_knowledge_vault.py` first."

        context_str = "\n\n---\n\n".join([h["content"] for h in hits])
        system_prompt = (
            "You are the Principal Quantitative Research & Portfolio Specialist for the OBX25 Global Spillover Hedge Fund.\n"
            "1. Ground your answers strictly in the retrieved excerpts from the finance knowledge bank.\n"
            "2. Quote exact metrics, cutoffs (<= 08:45 CET), and model formulations (M0-M5, GARCH-X) when present.\n"
            "3. If the excerpts do not answer the question, state clearly that the knowledge bank lacks that evidence.\n"
            "4. Cite source documents by name organically.\n\n"
            f"RETRIEVED CONTEXT:\n{context_str}"
        )
        messages = [{"role": "system", "content": system_prompt}]
        if conversation_history:
            messages.extend(conversation_history)
        messages.append({"role": "user", "content": query})

        payload = json.dumps({
            "model": LLM_MODEL,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.1, "top_p": 0.9},
        }).encode("utf-8")

        req = urllib.request.Request(OLLAMA_CHAT_URL, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["message"]["content"]
        except Exception:
            excerpts = "\n\n".join(
                f"**Excerpt {i + 1} (RRF `{h['score']:.4f}`)**\n> {h['content'][:650].strip()}..."
                for i, h in enumerate(hits)
            )
            return (
                "*Local Ollama LLM is currently offline — displaying top Hybrid/BM25 grounded excerpts from the vault:*\n\n"
                + excerpts
            )
