#!/usr/bin/env python3
"""
Production Ingestion Pipeline for finance_knowledge_bank
Extracts, chunks (Markdown-header-aware), computes BM25 lexical index,
and optionally embeds via local Ollama (nomic-embed-text) into DuckDB Vector Vault.
"""

import hashlib
import json
import math
import pickle
import re
import urllib.request
from collections import Counter
from pathlib import Path

import duckdb
import pandas as pd
from pypdf import PdfReader

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
VAULT_DIR = PROJECT_ROOT / "finance_knowledge_bank"
STORAGE_DIR = VAULT_DIR / "storage"
DB_PATH = STORAGE_DIR / "finance_vector_vault.duckdb"
BM25_PATH = STORAGE_DIR / "bm25_index.pickle"
OLLAMA_EMBED_URL = "http://localhost:11434/api/embeddings"
EMBEDDING_MODEL = "nomic-embed-text"

TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text) if len(t) > 1]


def get_sha256(filepath: Path) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            hasher.update(chunk)
    return hasher.hexdigest()


def ollama_is_available(timeout_s: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=timeout_s):
            return True
    except Exception:
        return False


def get_embedding(text: str, timeout_s: float = 10.0) -> list[float] | None:
    payload = json.dumps({"model": EMBEDDING_MODEL, "prompt": text}).encode("utf-8")
    req = urllib.request.Request(OLLAMA_EMBED_URL, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))["embedding"]
    except Exception:
        return None


def extract_pdf_pages(filepath: Path) -> list[tuple[str, str]]:
    reader = PdfReader(str(filepath))
    pages = []
    for idx, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if text.strip():
            pages.append((f"Page {idx + 1}", text))
    return pages


def extract_markdown_sections(filepath: Path) -> list[tuple[str, str]]:
    """Splits Markdown by headings while preserving section hierarchy."""
    content = filepath.read_text(encoding="utf-8", errors="ignore")
    sections: list[tuple[str, str]] = []
    current_header = "Overview"
    buf: list[str] = []
    for line in content.splitlines():
        if line.startswith("#"):
            if buf and "\n".join(buf).strip():
                sections.append((current_header, "\n".join(buf).strip()))
                buf = []
            current_header = line.lstrip("# ").strip() or "Section"
        else:
            buf.append(line)
    if buf and "\n".join(buf).strip():
        sections.append((current_header, "\n".join(buf).strip()))
    return sections or [("Document", content)]


def chunk_text(text: str, max_words: int = 350, overlap: int = 45) -> list[str]:
    words = text.split()
    if not words:
        return []
    step = max(max_words - overlap, 50)
    chunks = []
    for i in range(0, len(words), step):
        chunk = " ".join(words[i:i + max_words])
        if len(chunk.split()) >= 15:
            chunks.append(chunk)
        if i + max_words >= len(words):
            break
    return chunks


def init_vault():
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute("""
        CREATE TABLE IF NOT EXISTS document_catalog (
            doc_id VARCHAR PRIMARY KEY,
            filename VARCHAR NOT NULL,
            filepath VARCHAR NOT NULL,
            file_type VARCHAR NOT NULL,
            category VARCHAR NOT NULL,
            sha256_hash VARCHAR NOT NULL,
            page_count INTEGER,
            ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS document_chunks (
            chunk_id VARCHAR PRIMARY KEY,
            doc_id VARCHAR,
            chunk_index INTEGER NOT NULL,
            section_header VARCHAR,
            content TEXT NOT NULL,
            token_count INTEGER NOT NULL,
            embedding FLOAT[768],
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS lexical_terms (
            term VARCHAR NOT NULL,
            chunk_id VARCHAR NOT NULL,
            term_frequency INTEGER NOT NULL,
            PRIMARY KEY (term, chunk_id)
        );
    """)
    con.close()


def rebuild_bm25_index(con: duckdb.DuckDBPyConnection) -> None:
    """Builds a pickled BM25 index + lexical_terms table from all document_chunks."""
    rows = con.execute("SELECT chunk_id, content FROM document_chunks ORDER BY chunk_id").fetchall()
    con.execute("DELETE FROM lexical_terms")

    doc_tokens: dict[str, list[str]] = {}
    df_counts: Counter = Counter()
    term_rows: list[tuple[str, str, int]] = []

    for cid, content in rows:
        toks = tokenize(content)
        doc_tokens[cid] = toks
        tf = Counter(toks)
        for term, cnt in tf.items():
            df_counts[term] += 1
            term_rows.append((term, cid, cnt))

    if term_rows:
        df_terms = pd.DataFrame(term_rows, columns=["term", "chunk_id", "term_frequency"])
        con.register("df_terms", df_terms)
        con.execute("INSERT INTO lexical_terms SELECT term, chunk_id, term_frequency FROM df_terms")
        con.unregister("df_terms")

    n_docs = len(doc_tokens)
    avgdl = sum(len(t) for t in doc_tokens.values()) / max(n_docs, 1)
    idf = {
        term: math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
        for term, df in df_counts.items()
    }
    bm25_payload = {
        "n_docs": n_docs,
        "avgdl": avgdl,
        "idf": idf,
        "chunks": {cid: Counter(toks) for cid, toks in doc_tokens.items()},
        "lengths": {cid: len(toks) for cid, toks in doc_tokens.items()},
    }
    with open(BM25_PATH, "wb") as f:
        pickle.dump(bm25_payload, f)


def run_ingestion(use_embeddings: bool | None = None) -> dict:
    init_vault()
    if use_embeddings is None:
        use_embeddings = ollama_is_available()

    supported_exts = {".pdf", ".md", ".txt"}
    vault_files = [
        p for p in VAULT_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in supported_exts and "storage" not in p.parts and "scripts" not in p.parts
    ]
    # Include README.md and docs/ specifications for complete coverage
    docs_dir = PROJECT_ROOT / "docs"
    doc_files = [p for p in docs_dir.rglob("*") if p.is_file() and p.suffix.lower() in supported_exts] if docs_dir.exists() else []
    root_specs = [p for p in PROJECT_ROOT.glob("*.md") if p.is_file()] + doc_files
    files_to_process = sorted(set(vault_files + root_specs))

    con = duckdb.connect(str(DB_PATH))
    processed_docs = 0
    skipped_docs = 0

    try:
        for filepath in files_to_process:
            doc_hash = get_sha256(filepath)
            rel_key = str(filepath.relative_to(PROJECT_ROOT))
            doc_id = hashlib.md5(rel_key.encode("utf-8")).hexdigest()[:12]
            filename = filepath.name

            existing = con.execute("SELECT sha256_hash FROM document_catalog WHERE doc_id = ?", [doc_id]).fetchone()
            if existing and existing[0] == doc_hash:
                skipped_docs += 1
                continue

            if filepath.suffix.lower() == ".pdf":
                sections = extract_pdf_pages(filepath)
                cat = "academic_or_spec"
            else:
                sections = extract_markdown_sections(filepath)
                cat = "architecture_or_compendium"

            con.execute("DELETE FROM document_chunks WHERE doc_id = ?", [doc_id])
            con.execute("DELETE FROM document_catalog WHERE doc_id = ?", [doc_id])
            con.execute(
                """
                INSERT INTO document_catalog (doc_id, filename, filepath, file_type, category, sha256_hash, page_count)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [doc_id, filename, str(filepath), filepath.suffix.lower(), cat, doc_hash, len(sections)],
            )

            chunk_counter = 0
            for sec_header, text in sections:
                for c in chunk_text(text):
                    full_chunk = f"[Document: {filename} > {sec_header}]\n{c}"
                    emb = get_embedding(full_chunk) if use_embeddings else None
                    chunk_id = f"{doc_id}_{chunk_counter}"
                    con.execute(
                        """
                        INSERT INTO document_chunks (chunk_id, doc_id, chunk_index, section_header, content, token_count, embedding)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        [chunk_id, doc_id, chunk_counter, sec_header, full_chunk, len(full_chunk.split()), emb],
                    )
                    chunk_counter += 1
            processed_docs += 1

        rebuild_bm25_index(con)
        total_docs = con.execute("SELECT COUNT(*) FROM document_catalog").fetchone()[0]
        total_chunks = con.execute("SELECT COUNT(*) FROM document_chunks").fetchone()[0]
    finally:
        con.close()

    summary = {
        "processed_docs": processed_docs,
        "skipped_docs": skipped_docs,
        "total_docs": total_docs,
        "total_chunks": total_chunks,
        "embeddings_enabled": bool(use_embeddings),
    }
    print(f"[Vault Sync] {summary}")
    return summary


if __name__ == "__main__":
    run_ingestion()
