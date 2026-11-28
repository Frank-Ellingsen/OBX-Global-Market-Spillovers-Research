#!/usr/bin/env python3
"""Unit tests for the Six-Agent OBX25 Portfolio Management Hierarchy (SIMULATION=True)."""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.orchestrator import run_preopen_cycle
from agents.newsweb_agent import NewswebAgent
from agents.execution_agent import ExecutionAgent
from agents.portfolio_specialist_agent import PortfolioSpecialistAgent
from agents.sentinel_agent import SentinelReport
from agents.regime_agent import RegimeState
from agents.quant_forecast_agent import QuantForecast


class TestOBX25Agents(unittest.TestCase):
    def test_01_newsweb_keyword_veto(self):
        agent = NewswebAgent()
        audit = agent.scan_headlines([{"ticker": "EQNR", "headline": "Equinor issues profit warning for Q4"}])
        self.assertIn("EQNR", audit.veto_tickers)
        self.assertTrue(audit.global_veto)

    def test_02_execution_3x_friction_gate_and_sleeve_separation(self):
        ex = ExecutionAgent(PROJECT_ROOT, simulation=True)
        flat_plan = ex.build_order_plan(forecast_gap_bps=8.0, combined_scalar=1.0, est_friction_bps=5.0)
        self.assertEqual(flat_plan.direction, 0)
        self.assertFalse(flat_plan.passes_3x_gate)

        long_plan = ex.build_order_plan(forecast_gap_bps=25.0, combined_scalar=1.0, est_friction_bps=5.0)
        self.assertEqual(long_plan.direction, 1)
        self.assertEqual(long_plan.sleeve, "AS_PHYSICAL_EQUITY")

        short_plan = ex.build_order_plan(forecast_gap_bps=-25.0, combined_scalar=1.0, est_friction_bps=5.0)
        self.assertEqual(short_plan.direction, -1)
        self.assertEqual(short_plan.sleeve, "DERIVATIVES_OBXF_HEDGE")

    def test_03_preopen_orchestrator_simulation_cycle(self):
        packet = run_preopen_cycle(PROJECT_ROOT, simulation=True, model_tier="M4_Plus_Overnight")
        for key in ("sentinel", "regime", "quant", "newsweb", "cio_decision", "order_plan", "compliance"):
            self.assertIn(key, packet)
        self.assertTrue(packet["sentinel"]["passed"])
        self.assertTrue(packet["order_plan"]["simulation"])

    def test_04_portfolio_specialist_cio_rules_and_halt_lock(self):
        cio = PortfolioSpecialistAgent(theta_sigma=0.25, est_friction_bps=5.0)
        s_ok = SentinelReport("2026-11-28T08:45:00+01:00", "2026-11-27", 2964, 1.0, 0.0, 1.0, 0, True, [])
        reg = RegimeState("HIGH_VOL", 26.0, 0.25, -0.05, 0.20, False, 0.60)
        q_long = QuantForecast("M4_Plus_Overnight", "target_basket_gap_ret", 35.0, 20.0, 1.25, 0.80, 0.02, False)
        nw_veto = NewswebAgent().scan_headlines([{"ticker": "AKRBP", "headline": "Aker BP minor guidance update"}])
        nw_veto.veto_tickers = ["AKRBP"]
        nw_veto.global_veto = False

        dec = cio.allocate(s_ok, reg, q_long, nw_veto)
        self.assertEqual(dec.decision, "EXECUTE_LONG")
        self.assertTrue(dec.compliance_verification["friction_multiple_met"])
        self.assertEqual(dec.compliance_verification["passive_veto_window_seconds"], 180)
        tickers = [a["ticker"] for a in dec.basket_allocations]
        self.assertNotIn("AKRBP.OL", tickers)
        self.assertTrue(all(a["weight"] <= 0.15 for a in dec.basket_allocations))

        # Verify HALT.lock forces FLAT
        halt_path = PROJECT_ROOT / "HALT.lock"
        try:
            halt_path.write_text("TEST_HALT\n", encoding="utf-8")
            pkt = run_preopen_cycle(PROJECT_ROOT, simulation=True, model_tier="M4_Plus_Overnight")
            self.assertFalse(pkt["compliance"]["approved"])
            self.assertTrue(pkt["compliance"]["kill_switch_triggered"])
            self.assertEqual(pkt["compliance"]["final_direction"], 0)
        finally:
            halt_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
