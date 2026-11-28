#!/usr/bin/env python3
"""
Post-Close Reconciliation, Fritaksmetoden Tax Ledger & Weekly Drift Audit
Implements Sections 5.3, 6.2, and 8.3 of antigravity_upd.md:
  - Reconciles 07_backtest/paper_trade_blotter.csv against realized returns
  - Separates Bucket 1 (AS Physical Equities, 0% Fritaksmetoden) vs Bucket 2 (Derivatives, 22%)
  - Outputs 07_backtest/tax_ledger_summary.csv & 07_backtest/drift_audit_summary.csv
"""

import sys
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.regime_agent import RegimeAgent
from agents.quant_forecast_agent import QuantForecastAgent


def compute_tax_ledger(blotter: pd.DataFrame, fm: pd.DataFrame, notional_nok: float = 1_000_000.0) -> pd.DataFrame:
    """Separates physical EEA equity PnL (0% Fritaksmetoden) from derivatives PnL (22% corporate)."""
    if blotter.empty:
        return pd.DataFrame([
            {"bucket": "Bucket 1: Physical OBX Equities (Fritaksmetoden)", "tax_rate_pct": 0.0, "trades": 0, "gross_pnl_nok": 0.0, "tax_nok": 0.0, "net_pnl_nok": 0.0},
            {"bucket": "Bucket 2: Derivatives (OBXF / Hedges)", "tax_rate_pct": 22.0, "trades": 0, "gross_pnl_nok": 0.0, "tax_nok": 0.0, "net_pnl_nok": 0.0},
        ])

    target_col = "target_basket_gap_ret" if "target_basket_gap_ret" in fm.columns else "target_gap_ret"
    fm_dates = pd.to_datetime(fm.index).strftime("%Y-%m-%d")
    ret_map = dict(zip(fm_dates, fm[target_col].fillna(0.0)))

    eq_pnl, eq_trades = 0.0, 0
    der_pnl, der_trades = 0.0, 0

    for _, row in blotter.iterrows():
        dt = str(row["date"])[:10]
        realized = float(ret_map.get(dt, 0.0))
        direction = int(row.get("direction", 0) or 0)
        lev = float(row.get("gross_leverage", 0.0) or 0.0)
        pnl_nok = direction * lev * realized * notional_nok
        sleeve = str(row.get("sleeve", ""))
        if sleeve == "AS_PHYSICAL_EQUITY":
            eq_pnl += pnl_nok
            eq_trades += 1
        elif sleeve == "DERIVATIVES_OBXF_HEDGE":
            der_pnl += pnl_nok
            der_trades += 1

    der_tax = max(0.0, der_pnl * 0.22)
    return pd.DataFrame([
        {
            "bucket": "Bucket 1: Physical OBX Equities (Fritaksmetoden)",
            "tax_rate_pct": 0.0,
            "trades": eq_trades,
            "gross_pnl_nok": round(eq_pnl, 2),
            "tax_nok": 0.0,
            "net_pnl_nok": round(eq_pnl, 2),
        },
        {
            "bucket": "Bucket 2: Derivatives (OBXF / Hedges)",
            "tax_rate_pct": 22.0,
            "trades": der_trades,
            "gross_pnl_nok": round(der_pnl, 2),
            "tax_nok": round(der_tax, 2),
            "net_pnl_nok": round(der_pnl - der_tax, 2),
        },
    ])


def run_post_close_accounting(base_dir: Path = PROJECT_ROOT) -> dict:
    bt_dir = base_dir / "07_backtest"
    bt_dir.mkdir(parents=True, exist_ok=True)
    fm = pd.read_parquet(base_dir / "05_features" / "feature_matrix_daily.parquet").sort_index()

    blotter_path = bt_dir / "paper_trade_blotter.csv"
    blotter = pd.read_csv(blotter_path) if blotter_path.exists() else pd.DataFrame()

    tax_df = compute_tax_ledger(blotter, fm)
    tax_df.to_csv(bt_dir / "tax_ledger_summary.csv", index=False)

    # Drift audit (KS Covariate Shift + 60d Diebold-Mariano Concept Drift)
    regime_state = RegimeAgent().evaluate(fm)
    quant_fc = QuantForecastAgent(base_dir).forecast(fm)
    drift_df = pd.DataFrame([{
        "as_of_date": pd.to_datetime(fm.index[-1]).strftime("%Y-%m-%d"),
        "regime_tier": regime_state.tier,
        "ks_covariate_drift_pval": regime_state.ks_covariate_drift_pval,
        "covariate_drift_alert": regime_state.covariate_drift_alert,
        "rolling_dm_60d_pval": quant_fc.rolling_dm_60d_pval,
        "concept_drift_alert": quant_fc.concept_drift_alert,
    }])
    drift_df.to_csv(bt_dir / "drift_audit_summary.csv", index=False)
    print(f"[PostClose] Tax ledger & drift audit saved to {bt_dir}")
    return {"tax_buckets": len(tax_df), "drift_date": drift_df.loc[0, "as_of_date"]}


if __name__ == "__main__":
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT_ROOT
    run_post_close_accounting(arg)
