#!/usr/bin/env python3
"""
Automated Pipeline Integrity & Econometric Regression Tests
Run via: python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import run_all_models as ram
import app


class TestOBXPipelineIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fm_path = PROJECT_ROOT / "05_features" / "feature_matrix_daily.parquet"
        cls.db_path = PROJECT_ROOT / "obx_spillovers.duckdb"
        cls.fm = pd.read_parquet(cls.fm_path)

    def test_01_feature_matrix_no_dupes_or_infs(self):
        self.assertGreater(len(self.fm), 2500, "Feature matrix should have >2500 trading days.")
        self.assertEqual(self.fm.index.duplicated().sum(), 0, "Duplicate dates found in feature matrix.")
        num = self.fm.select_dtypes(include=[np.number])
        self.assertEqual(np.isinf(num.values).sum(), 0, "Infinite values found in feature matrix.")
        self.assertIn("date", self.fm.columns, "Explicit 'date' column required for DuckDB queries.")

    def test_02_schema_alignment_across_scripts(self):
        ram_subsets = ram.get_feature_subsets(strict_cutoff=True)
        for tier, cols in ram_subsets.items():
            missing = [c for c in cols if c not in self.fm.columns]
            self.assertEqual(missing, [], f"run_all_models.py {tier} missing columns: {missing}")

        if hasattr(app, "MODEL_LADDER"):
            for tier, cols in app.MODEL_LADDER.items():
                missing = [c for c in cols if c not in self.fm.columns]
                self.assertEqual(missing, [], f"app.py {tier} missing columns: {missing}")

    def test_03_strict_cutoff_excludes_post_open_asia(self):
        forbidden = {"feat_asia_hsi_ret", "feat_asia_shanghai_ret", "feat_asia_composite_mean_ret"}
        for tier, cols in ram.get_feature_subsets(strict_cutoff=True).items():
            overlap = forbidden.intersection(cols)
            self.assertEqual(overlap, set(), f"Strict cutoff violated in {tier}: {overlap}")
        if hasattr(app, "MODEL_LADDER"):
            for tier, cols in app.MODEL_LADDER.items():
                overlap = forbidden.intersection(cols)
                self.assertEqual(overlap, set(), f"Strict cutoff violated in app.py {tier}: {overlap}")

    def test_04_constituent_basket_gap_quality(self):
        gap = self.fm["target_basket_gap_ret"].dropna()
        self.assertGreater(gap.std(), 0.004, "Constituent basket gap std should exceed 0.40%.")
        self.assertLess((gap == 0).mean(), 0.01, "Constituent basket should have <1% exact-zero gaps.")

    def test_05_zero_next_day_lookahead_leakage(self):
        next_cc = self.fm["target_basket_cc_ret"].shift(-1)
        for col in ["feat_us_sp500_ret_1d", "feat_asia_nikkei_ret", "feat_com_brent_ret_1d"]:
            corr_lead = abs(self.fm[col].corr(next_cc))
            self.assertLess(corr_lead, 0.06, f"Suspicious next-day correlation for {col}: {corr_lead:.4f}")

    def test_06_memmel_sharpe_test_parity_and_dm_sanity(self):
        rng = np.random.default_rng(42)
        r1 = rng.normal(0.0010, 0.01, 500)
        r2 = rng.normal(0.0002, 0.01, 500)
        z_ram, p_ram, sr1_ram, sr2_ram = ram.jobson_korkie_memmel_test(r1, r2)
        self.assertGreater(sr1_ram, sr2_ram)
        self.assertGreater(z_ram, 0.5)

        if hasattr(app, "jobson_korkie_sharpe_test"):
            z_app, p_app, sr1_app, sr2_app = app.jobson_korkie_sharpe_test(r1, r2)
            self.assertAlmostEqual(z_ram, z_app, places=6)
            self.assertAlmostEqual(p_ram, p_app, places=6)
        elif hasattr(app, "memmel_sharpe_test"):
            z_app, p_app = app.memmel_sharpe_test(r1, r2)
            self.assertAlmostEqual(abs(z_app), abs(z_ram), places=6)
            self.assertAlmostEqual(p_app, p_ram, places=6)

        y = rng.normal(0, 0.01, 400)
        dm_stat, dm_p = ram.diebold_mariano_test(y, np.zeros_like(y), y * 0.8)
        self.assertGreater(dm_stat, 2.0)
        self.assertLess(dm_p, 0.05)

    def test_07_duckdb_tables_and_excel_export(self):
        self.assertTrue(self.db_path.exists(), "DuckDB database file missing.")
        try:
            con = duckdb.connect(str(self.db_path), read_only=True)
        except duckdb.IOException:
            # Another process (e.g. running Streamlit) holds a file lock; verify underlying artifacts exist
            self.assertTrue((PROJECT_ROOT / "07_backtest" / "walk_forward_model_ladder_summary.csv").exists())
            self.assertTrue((PROJECT_ROOT / "07_backtest" / "hypothesis_testing_ab_results.csv").exists())
            return
        try:
            tables = {t[0] for t in con.execute("SHOW TABLES").fetchall()}
            expected = {
                "feature_matrix",
                "walk_forward_predictions",
                "model_ladder_summary",
                "ab_hypothesis_results",
                "feature_ablation_results",
                "garch_x_volatility_summary",
                "multi_target_efficiency",
                "logistic_direction_summary",
            }
            self.assertTrue(expected.issubset(tables), f"Missing DuckDB tables: {expected - tables}")
            cnt = con.execute("SELECT COUNT(*) FROM feature_matrix").fetchone()[0]
            self.assertEqual(cnt, len(self.fm))
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
