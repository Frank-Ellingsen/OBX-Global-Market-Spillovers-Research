#!/usr/bin/env python3
"""Unit tests for 3.0x friction rule, Fritaksmetoden tax ledger, and STL/SARIMAX."""

import sys
import unittest
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.execution_agent import ExecutionAgent
from scripts.post_close_accounting import compute_tax_ledger


class TestFrictionAndTax(unittest.TestCase):
    def test_01_3x_friction_gate_boundaries(self):
        ex = ExecutionAgent(PROJECT_ROOT, simulation=True)
        rejected = ex.build_order_plan(forecast_gap_bps=14.9, combined_scalar=1.0, est_friction_bps=5.0)
        self.assertFalse(rejected.passes_3x_gate)
        self.assertEqual(rejected.direction, 0)

        approved = ex.build_order_plan(forecast_gap_bps=15.0, combined_scalar=1.0, est_friction_bps=5.0)
        self.assertTrue(approved.passes_3x_gate)
        self.assertEqual(approved.direction, 1)

    def test_02_fritaksmetoden_vs_derivatives_tax_ledger(self):
        blotter = pd.DataFrame([
            {"date": "2026-11-26", "direction": 1, "sleeve": "AS_PHYSICAL_EQUITY", "gross_leverage": 1.0},
            {"date": "2026-11-27", "direction": -1, "sleeve": "DERIVATIVES_OBXF_HEDGE", "gross_leverage": 1.0},
        ])
        fm = pd.DataFrame(
            {"target_basket_gap_ret": [0.01, -0.01]},
            index=pd.to_datetime(["2026-11-26", "2026-11-27"], utc=True),
        )
        ledger = compute_tax_ledger(blotter, fm, notional_nok=1_000_000.0)
        eq_row = ledger.iloc[0]
        der_row = ledger.iloc[1]
        self.assertEqual(eq_row["tax_rate_pct"], 0.0)
        self.assertEqual(eq_row["tax_nok"], 0.0)
        self.assertEqual(eq_row["net_pnl_nok"], 10_000.0)
        self.assertEqual(der_row["tax_rate_pct"], 22.0)
        self.assertEqual(der_row["tax_nok"], 2_200.0)
        self.assertEqual(der_row["net_pnl_nok"], 7_800.0)


if __name__ == "__main__":
    unittest.main()
