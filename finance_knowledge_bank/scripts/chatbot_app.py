#!/usr/bin/env python3
"""
Streamlit Web UI for the Financial Knowledge Bank RAG & Data-Chatbot.
Run with: streamlit run finance_knowledge_bank/scripts/chatbot_app.py
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ingest_knowledge_vault import run_ingestion
from rag_engine import FinancialRAGService
from text_to_sql_engine import generate_and_execute_sql

st.set_page_config(
    page_title="OBX25 Knowledge & Data Cockpit",
    page_icon="🧠",
    layout="wide",
)

st.title("🧠 OBX25 Quantitative Knowledge & Data Cockpit")
st.caption("Dual-Engine Grounded RAG (BM25 + Dense Vector RRF) & Read-Only DuckDB Text-to-SQL")


@st.cache_resource
def load_rag():
    return FinancialRAGService()


rag_service = load_rag()
stats = rag_service.vault_stats()

with st.sidebar:
    st.header("🗄️ Knowledge Vault Status")
    st.metric("Indexed Documents", f"{stats['docs']:,}", help="PDFs & Markdown blueprints in finance_knowledge_bank.")
    st.metric("Indexed Chunks", f"{stats['chunks']:,}", help="Semantic chunks indexed in BM25 + DuckDB.")
    st.metric("Vector Embeddings", f"{stats['embedded_chunks']:,}", help="768d nomic-embed-text embeddings (when Ollama is running).")

    if st.button("🔄 Sync Knowledge Vault", use_container_width=True, help="Re-scans finance_knowledge_bank/ and project .md files."):
        with st.spinner("Syncing knowledge vault..."):
            res = run_ingestion()
            st.success(f"Synced {res['total_docs']} docs ({res['total_chunks']} chunks).")
            st.rerun()

    st.divider()
    query_mode = st.radio(
        "Operating Engine",
        ["Hybrid Document RAG", "Analytical Text-to-SQL"],
        help="RAG searches PDFs & blueprints; Text-to-SQL queries obx_spillovers.duckdb."
    )
    if st.button("🧹 Clear Chat History", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Welcome to the **OBX25 Knowledge & Data Cockpit**. "
                "Ask about our academic spillover papers, `<= 08:45 CET` chronology rules, *Fritaksmetoden*, "
                "or switch to **Analytical Text-to-SQL** to query `obx_spillovers.duckdb` directly."
            ),
        }
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Enter your research or data question..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        if query_mode == "Hybrid Document RAG":
            with st.spinner("Searching knowledge vault..."):
                history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages[-4:-1]]
                response = rag_service.ask(prompt, conversation_history=history)
                st.markdown(response)
                st.session_state.messages.append({"role": "assistant", "content": response})
        else:
            with st.spinner("Executing read-only DuckDB SQL..."):
                try:
                    sql, cols, data = generate_and_execute_sql(prompt)
                    st.code(sql, language="sql")
                    if data:
                        st.dataframe(pd.DataFrame(data, columns=cols), use_container_width=True, hide_index=True)
                        answer = f"Executed read-only SQL cleanly. Returned {len(data)} rows."
                    else:
                        answer = "Query executed cleanly; 0 rows returned."
                    st.session_state.messages.append({"role": "assistant", "content": f"```sql\n{sql}\n```\n\n{answer}"})
                except Exception as e:
                    err_msg = f"SQL Execution Error: {e}"
                    st.error(err_msg)
                    st.session_state.messages.append({"role": "assistant", "content": err_msg})
