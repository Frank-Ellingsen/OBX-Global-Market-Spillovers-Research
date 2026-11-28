#!/usr/bin/env python3
"""Tests for finance_knowledge_bank RAG ingestion, BM25/RRF retrieval, and read-only Text-to-SQL."""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "finance_knowledge_bank" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from rag_engine import FinancialRAGService
from text_to_sql_engine import generate_and_execute_sql, validate_readonly_sql


class TestFinanceKnowledgeChatbot(unittest.TestCase):
    def test_01_hybrid_rag_retrieval_finds_key_concepts(self):
        rag = FinancialRAGService()
        stats = rag.vault_stats()
        self.assertGreater(stats["docs"], 10)
        self.assertGreater(stats["chunks"], 100)

        hits = rag.hybrid_search("GARCH-X 08:45 CET Nikkei 225 opening gap", top_k=4)
        self.assertGreater(len(hits), 0)
        combined = " ".join(h["content"] for h in hits)
        self.assertTrue("08:45" in combined or "GARCH-X" in combined or "Nikkei" in combined)

    def test_02_readonly_sql_firewall_and_execution(self):
        with self.assertRaises(ValueError):
            validate_readonly_sql("DROP TABLE feature_matrix")
        with self.assertRaises(ValueError):
            validate_readonly_sql("DELETE FROM model_ladder_summary")

        sql, cols, rows = generate_and_execute_sql("Compare M4 and M5 Sharpe ratio at 5 bps")
        self.assertTrue(sql.upper().startswith("SELECT"))
        self.assertIn("sharpe_ratio", cols)
        self.assertGreater(len(rows), 0)


if __name__ == "__main__":
    unittest.main()
