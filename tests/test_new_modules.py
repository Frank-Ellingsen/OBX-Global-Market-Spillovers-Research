#!/usr/bin/env python3
"""
Integration & Headless UI Tests for Canonical Relocated & Unified Modules:
  - agents/news_and_narrative_agent.py (4-Agent Debate, Black-Litterman, Limit Collar)
  - finance_knowledge_bank/scripts/update_vectordb.py (MarkdownHeaderChunker + ChromaDB verification)
  - scripts/daily_scheduler_and_pnl_reconciler.py (MultiFormatLedger, Never-Chase, Tufte Excel/CSV/DuckDB sync)
  - app_spillover_workbench.py (Streamlit AppTest + Read-only DuckDB firewall + P&L reconciliation tab)
"""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VAULT_SCRIPTS = PROJECT_ROOT / "finance_knowledge_bank" / "scripts"
for p in (PROJECT_ROOT, VAULT_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from agents.news_and_narrative_agent import (
    SCENARIOS,
    AuctionExecutionRouter,
    run_agentic_pre_open_pipeline,
)
from agents.orchestrator import run_preopen_cycle
from app_spillover_workbench import execute_readonly_duckdb, load_market_data
from scripts.daily_scheduler_and_pnl_reconciler import OBXDailyOrchestrator
from update_vectordb import MarkdownHeaderChunker, run_vectordb_update


class TestIncorporatedModules(unittest.TestCase):
    def test_01_narrative_committee_scenarios_and_limit_collar(self):
        # 1. Tariffs scenario: Bearish shift reduces posterior; under 15 bps friction -> FRICTION_VETO
        res_tariffs = run_agentic_pre_open_pipeline(
            SCENARIOS["trump_tariffs"],
            m5_prior_bps=38.5,
            round_trip_friction_bps=15.0,
        )
        self.assertLess(res_tariffs["debate_consensus"]["net_view_bps"], 0.0)
        self.assertLess(res_tariffs["quantitative_bridge"]["bl_posterior_bps"], 38.5)
        self.assertEqual(res_tariffs["fiduciary_gatekeeper"]["decision"], "FRICTION_VETO")
        self.assertIsNone(res_tariffs["auction_execution_ticket"])

        # 2. NVIDIA AI capex scenario: Bullish shift -> APPROVED_BUY + AtTheOpening Limit Collar Ticket
        res_nvda = run_agentic_pre_open_pipeline(SCENARIOS["nvidia_capex"], m5_prior_bps=38.5)
        self.assertTrue(res_nvda["fiduciary_gatekeeper"]["decision"].startswith("APPROVED_BUY"))
        ticket = res_nvda["auction_execution_ticket"]
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket["duration"], "AtTheOpening")
        self.assertEqual(ticket["never_chase_cutoff"], "09:00:15 CET")
        self.assertGreaterEqual(ticket["collar_bps"], 15.0)
        self.assertLessEqual(ticket["collar_bps"], 30.0)
        self.assertGreater(ticket["limit_price"], ticket["indicative_price"])

        # 3. Systemic crisis scenario: 90% BL override + EMERGENCY_HALT_VETO
        res_crisis = run_agentic_pre_open_pipeline(SCENARIOS["crisis_2020"], m5_prior_bps=38.5)
        self.assertEqual(res_crisis["debate_consensus"]["regime_override"], "SYSTEMIC_CRISIS_CONTAGION")
        self.assertEqual(res_crisis["quantitative_bridge"]["qualitative_weight_pct"], 90.0)
        self.assertEqual(res_crisis["fiduciary_gatekeeper"]["decision"], "EMERGENCY_HALT_VETO")
        self.assertIsNone(res_crisis["auction_execution_ticket"])

        # 4. Short hedge collar routing check
        short_ticket = AuctionExecutionRouter().build_auction_ticket("APPROVED_SELL", -48.0)
        self.assertIsNotNone(short_ticket)
        self.assertEqual(short_ticket.ticker, "OBXF_HEDGE")
        self.assertLess(short_ticket.limit_price, short_ticket.indicative_price)

    def test_02_orchestrator_narrative_bridge(self):
        pkt_crisis = run_preopen_cycle(
            PROJECT_ROOT,
            simulation=True,
            model_tier="M4_Plus_Overnight",
            narrative_event=SCENARIOS["crisis_2020"],
        )
        self.assertIsNotNone(pkt_crisis["narrative_committee"])
        self.assertEqual(pkt_crisis["order_plan"]["direction"], 0)
        self.assertIsNone(pkt_crisis["auction_limit_collar_ticket"])

    def test_03_daily_scheduler_and_pnl_reconciler_multiformat(self):
        tmp_dir = Path(tempfile.mkdtemp(prefix="obx_recon_test_"))
        try:
            seed_xlsx = PROJECT_ROOT / "07_backtest" / "obx_portfolio_reconciliation.xlsx"
            target_xlsx = tmp_dir / "obx_portfolio_reconciliation.xlsx"
            if seed_xlsx.exists():
                shutil.copy2(seed_xlsx, target_xlsx)

            orch = OBXDailyOrchestrator(
                initial_capital=1_000_000.0,
                friction_bps=5.0,
                db_path=":memory:",
                excel_path=target_xlsx,
                csv_dir=tmp_dir,
            )

            # A) Low-edge day must be VETOED by 3.0x gatekeeper
            veto_ok, veto_orders, veto_mult = orch.run_pre_open_pipeline(
                "2026-12-02",
                market_shock_inputs={
                    "sp500_ret": 0.0010,
                    "nikkei_ret": 0.0005,
                    "brent_ret": 0.0010,
                    "usdnok_ret": 0.0,
                    "vix": 18.0,
                    "agent_shift_bps": 0.0,
                    "agent_confidence": 0.3,
                },
            )
            self.assertFalse(veto_ok)
            self.assertEqual(len(veto_orders), 0)
            self.assertLess(veto_mult, 3.0)

            # B) High-conviction day: 7 AtTheOpening orders, 1 order exceeds collar -> CANCELLED_UNFILLED (Never-Chase)
            ok, orders, f_mult = orch.run_pre_open_pipeline("2026-12-03")
            self.assertTrue(ok)
            self.assertEqual(len(orders), 7)
            self.assertGreaterEqual(f_mult, 3.0)

            slips = {o.ticker: 2.4 for o in orders}
            slips["FRO.OL"] = 45.0  # Exceeds +30 bps collar -> must cancel unfilled!
            filled = orch.reconcile_opening_auction("2026-12-03", orders, auction_uncross_slips=slips)
            fro_order = [o for o in filled if o.ticker == "FRO.OL"][0]
            self.assertEqual(fro_order.status, "CANCELLED_UNFILLED")
            self.assertEqual(fro_order.filled_shares, 0)

            summary = orch.reconcile_post_close_eod("2026-12-03", filled, f_mult)
            self.assertEqual(summary.orders_placed, 7)
            self.assertEqual(summary.orders_filled, 6)
            self.assertGreater(summary.total_net_pnl_nok, 0.0)
            if seed_xlsx.exists():
                self.assertGreater(summary.nav_start_nok, 1_000_000.0)

            md = orch.generate_audit_markdown_report(summary)
            self.assertIn("OBX25 Daily Execution & P&L Audit Report", md)
            self.assertIn("2026-12-03", md)

            # Verify multi-sheet Excel + CSV artifacts + bootstrapped history
            self.assertTrue(target_xlsx.exists())
            self.assertTrue((tmp_dir / "obx_daily_pnl_ledger.csv").exists())
            self.assertTrue((tmp_dir / "obx_daily_orders_blotter.csv").exists())
            self.assertTrue((tmp_dir / "obx_portfolio_positions.csv").exists())

            wb = openpyxl.load_workbook(target_xlsx)
            self.assertEqual(wb.sheetnames, ["Daily_PnL_Ledger", "Orders_Blotter", "Active_Positions"])
            # Tufte gridline check: worksheet gridlines hidden
            self.assertFalse(wb["Daily_PnL_Ledger"].views.sheetView[0].showGridLines)
            # Bootstrapped 2026-11-30 + 2026-12-01 + new 2026-12-03 = >= 3 rows (+ header = >= 4)
            if seed_xlsx.exists():
                self.assertGreaterEqual(wb["Daily_PnL_Ledger"].max_row, 4)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_04_update_vectordb_chunker_and_chromadb_verification(self):
        md_file = PROJECT_ROOT / "finance_knowledge_bank" / "genererte-forskningsrapporter-og-kodefiler.md"
        self.assertTrue(md_file.exists())

        chunker = MarkdownHeaderChunker()
        chunks = chunker.split_text(md_file.read_text(encoding="utf-8"), source_name=md_file.name)
        self.assertGreaterEqual(len(chunks), 5)

        temp_dir = tempfile.mkdtemp(prefix="chroma_obx_test_")
        try:
            summary = run_vectordb_update(
                target_filename=md_file.name,
                db_dir=temp_dir,
                sync_duckdb=False,
                allow_download=False,
                run_verification=True,
            )
            self.assertEqual(summary["chroma"]["upserted_chunks"], len(chunks))
            self.assertEqual(len(summary["chroma"]["verification_hits"]), 3)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_05_spillover_workbench_live_data_and_headless_apptest(self):
        df, src = load_market_data(str(PROJECT_ROOT))
        self.assertGreater(len(df), 500)
        self.assertTrue("DuckDB" in src or "Parquet" in src)

        res_df = execute_readonly_duckdb(PROJECT_ROOT, df, "SELECT COUNT(*) AS n FROM market_data")
        self.assertEqual(int(res_df["n"].iloc[0]), len(df))

        with self.assertRaises(ValueError):
            execute_readonly_duckdb(PROJECT_ROOT, df, "DROP TABLE market_data")

        at = AppTest.from_file(str(PROJECT_ROOT / "app_spillover_workbench.py"), default_timeout=20).run()
        self.assertFalse(at.exception, f"Unexpected exception in app_spillover_workbench.py: {at.exception}")
        self.assertGreaterEqual(len(at.tabs), 8)

        at.selectbox[0].select("Jensen Huang (NVIDIA): Blackwell AI-Etterspørsel Eksploderer").run()
        self.assertFalse(at.exception)

        at.checkbox[0].check().run()
        self.assertFalse(at.exception)
        self.assertTrue(len(at.error) >= 1)

    def test_06_pms_dashboard_batch_scripts_and_cockpit_routes(self):
        import json
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        import control_server
        from rag_engine import FinancialRAGService

        # 1. Verify batch automation scripts exist, avoid deprecated wmic, and target valid modules
        run_bat = (PROJECT_ROOT / "run_daily_pipeline.bat").read_text(encoding="utf-8")
        setup_bat = (PROJECT_ROOT / "setup_windows_tasks.bat").read_text(encoding="utf-8")
        self.assertNotIn("wmic os get", run_bat.lower())
        self.assertIn(r"scripts\daily_scheduler_and_pnl_reconciler.py", run_bat)
        self.assertIn(r"finance_knowledge_bank\scripts\update_vectordb.py", run_bat)
        self.assertIn("run_daily_pipeline.bat", setup_bat)

        # 2. Verify portfolio-manager-best-practice-dashboards.md is in finance_knowledge_bank and indexed in RAG
        bp_doc = PROJECT_ROOT / "finance_knowledge_bank" / "portfolio-manager-best-practice-dashboards.md"
        self.assertTrue(bp_doc.exists())
        rag = FinancialRAGService()
        hits = rag.hybrid_search("Hierarchical Risk Parity dendrogram Recursive Bisection Stephen Few", top_k=4)
        self.assertTrue(any("portfolio-manager-best-practice-dashboards.md" in h["content"] for h in hits))

        # 3. Verify Cockpit HTTP server serves /pms (and URL-encoded filename) with security headers + live ledger API
        srv = ThreadingHTTPServer(("127.0.0.1", 0), control_server.CockpitHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/pms", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertEqual(resp.headers.get("X-Frame-Options"), "SAMEORIGIN")
                html = resp.read().decode("utf-8")
                self.assertNotIn("<api-shim>", html)
                self.assertIn('command="--sort"', html)
                self.assertIn('aria-sort="descending"', html)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/OBX_Portfolio_Management_System_%28PMS%29.html", timeout=5) as resp2:
                self.assertEqual(resp2.status, 200)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5) as api_resp:
                payload = json.loads(api_resp.read().decode("utf-8"))
                self.assertIn("daily_pnl_ledger", payload)
                self.assertIn("daily_orders_blotter", payload)
                self.assertIn("portfolio_positions", payload)
                self.assertGreaterEqual(len(payload["daily_pnl_ledger"]), 1)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_07_pms_usability_audit_remediations(self):
        import json
        import threading
        import urllib.request
        from http.server import ThreadingHTTPServer
        import control_server
        from rag_engine import FinancialRAGService

        # 1. Verify simulert-brukertest-pms.md is relocated and indexed in Dual-Vault RAG
        audit_doc = PROJECT_ROOT / "finance_knowledge_bank" / "simulert-brukertest-pms.md"
        self.assertTrue(audit_doc.exists())
        self.assertFalse((PROJECT_ROOT / "simulert-brukertest-pms.md").exists())

        rag = FinancialRAGService()
        hits = rag.hybrid_search("System Usability Scale H-01 Slide to Halt VIX Slippage", top_k=4)
        self.assertTrue(any("simulert-brukertest-pms.md" in h["content"] for h in hits))

        # 2. Verify P0-P2 remediations across /pms, /, /api/audit, /api/status, and /api/export-excel
        srv = ThreadingHTTPServer(("127.0.0.1", 0), control_server.CockpitHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/pms", timeout=5) as resp:
                pms_html = resp.read().decode("utf-8")
                self.assertIn('id="kpi-vix-bullet-fill"', pms_html)
                self.assertIn('id="kpi-ic"', pms_html)
                self.assertIn('id="bl-decomp-bar"', pms_html)
                self.assertIn('data-sort-key="slippageBps"', pms_html)
                self.assertIn('id="compact-mode-switch"', pms_html)
                self.assertIn("input-switch-polyfill", pms_html)
                self.assertIn("runUncrossAndNeverChase()", pms_html)
                self.assertIn("setAuditFilter(", pms_html)
                self.assertIn("injectIntradayAiBriefing()", pms_html)
                self.assertIn("exportPortfolioExcel()", pms_html)
                self.assertIn("killArmTimer", pms_html)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as idx_resp:
                idx_html = idx_resp.read().decode("utf-8")
                self.assertIn("haltCountdownTimer", idx_html)

            audit_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/audit",
                data=json.dumps({
                    "event_type": "UNITTEST_FMSB_CHECK",
                    "actor": "test_07",
                    "category": "audit",
                    "severity": "audit",
                    "message": "Simulated FMSB usability audit log verification.",
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(audit_req, timeout=5) as audit_resp:
                self.assertEqual(audit_resp.status, 200)
                audit_json = json.loads(audit_resp.read().decode("utf-8"))
                self.assertTrue(audit_json.get("logged"))

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5) as st_resp:
                st_payload = json.loads(st_resp.read().decode("utf-8"))
                self.assertIn("fmsb_audit_log", st_payload)
                self.assertTrue(
                    any(r.get("event_type") == "UNITTEST_FMSB_CHECK" for r in st_payload["fmsb_audit_log"])
                )

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/export-excel", timeout=5) as xl_resp:
                self.assertEqual(xl_resp.status, 200)
                self.assertIn("spreadsheetml.sheet", xl_resp.headers.get("Content-Type", ""))
                xl_bytes = xl_resp.read()
                self.assertTrue(xl_bytes.startswith(b"PK"))
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
