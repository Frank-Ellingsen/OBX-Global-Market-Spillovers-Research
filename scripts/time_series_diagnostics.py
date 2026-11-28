#!/usr/bin/env python3
"""
Phase 4 Extension: Structural Time Series Decomposition (STL) & SARIMA vs. SARIMAX
Implements Section 4 of antigravity_upd.md:
  - STL decomposition (period=5 trading days) -> 04_diagnostics/stl_decomposition.csv
  - Endogenous SARIMA(1,0,1) vs Exogenous SARIMAX(1,0,1) -> 04_diagnostics/sarimax_vs_sarima_summary.csv
  - Latest-day Waterfall Attribution (bps per global driver) -> 04_diagnostics/latest_waterfall_attribution.csv
"""

import sys
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.statespace.sarimax import SARIMAX
from sklearn.metrics import mean_squared_error, mean_absolute_error

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXOG_COLS = [
    "feat_us_sp500_ret_1d",
    "feat_us_vix_change_1d",
    "feat_asia_nikkei_ret",
    "feat_com_brent_ret_1d",
    "feat_fx_usdnok_ret_1d",
]


def run_time_series_diagnostics(base_dir: Path = PROJECT_ROOT) -> dict:
    fm_path = base_dir / "05_features" / "feature_matrix_daily.parquet"
    diag_dir = base_dir / "04_diagnostics"
    diag_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(fm_path).sort_index()
    target_col = "target_basket_gap_ret" if "target_basket_gap_ret" in df.columns else "target_gap_ret"

    # 1. STL Decomposition (5-day trading week seasonality)
    y = df[target_col].dropna()
    stl_res = STL(y, period=5, robust=True).fit()
    stl_df = pd.DataFrame({
        "observed": stl_res.observed,
        "trend": stl_res.trend,
        "seasonal": stl_res.seasonal,
        "resid": stl_res.resid,
    })
    stl_df.to_csv(diag_dir / "stl_decomposition.csv")

    # 2. SARIMA vs SARIMAX (trailing 5Y fit, last 252d OOS)
    cols = [target_col] + [c for c in EXOG_COLS if c in df.columns]
    work = df[cols].dropna().tail(1260 + 252)
    train = work.iloc[:-252]
    test = work.iloc[-252:]

    y_tr, y_te = train[target_col].values, test[target_col].values
    ex_cols = [c for c in EXOG_COLS if c in work.columns]
    X_tr, X_te = train[ex_cols].values, test[ex_cols].values

    sarima_fit = SARIMAX(y_tr, order=(1, 0, 1), enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
    pred_endo = sarima_fit.apply(y_te).fittedvalues

    sarimax_fit = SARIMAX(y_tr, exog=X_tr, order=(1, 0, 1), enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
    pred_exo = sarimax_fit.apply(y_te, exog=X_te).fittedvalues

    summary = pd.DataFrame([
        {
            "model": "SARIMA(1,0,1) Endogenous",
            "aic": round(float(sarima_fit.aic), 2),
            "oos_rmse_pct": round(float(np.sqrt(mean_squared_error(y_te, pred_endo)) * 100), 4),
            "oos_mae_pct": round(float(mean_absolute_error(y_te, pred_endo) * 100), 4),
            "oos_corr": round(float(np.corrcoef(y_te, pred_endo)[0, 1]), 4),
        },
        {
            "model": "SARIMAX(1,0,1) + Global Exog",
            "aic": round(float(sarimax_fit.aic), 2),
            "oos_rmse_pct": round(float(np.sqrt(mean_squared_error(y_te, pred_exo)) * 100), 4),
            "oos_mae_pct": round(float(mean_absolute_error(y_te, pred_exo) * 100), 4),
            "oos_corr": round(float(np.corrcoef(y_te, pred_exo)[0, 1]), 4),
        },
    ])
    summary.to_csv(diag_dir / "sarimax_vs_sarima_summary.csv", index=False)

    # 3. Waterfall Attribution for the latest trading day
    latest_x = work[ex_cols].iloc[-1]
    betas = sarimax_fit.params[:len(ex_cols)]
    waterfall_rows = []
    for col, beta in zip(ex_cols, betas):
        contrib_bps = float(beta * latest_x[col] * 10000.0)
        waterfall_rows.append({
            "factor": col,
            "latest_value": round(float(latest_x[col]), 6),
            "beta": round(float(beta), 4),
            "contribution_bps": round(contrib_bps, 2),
        })
    wf_df = pd.DataFrame(waterfall_rows)
    wf_df.to_csv(diag_dir / "latest_waterfall_attribution.csv", index=False)

    print(f"[TimeSeries] STL + SARIMAX complete. SARIMAX OOS Corr={summary.loc[1, 'oos_corr']}")
    return {"stl_rows": len(stl_df), "sarimax_oos_corr": float(summary.loc[1, "oos_corr"])}


if __name__ == "__main__":
    arg = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT_ROOT
    run_time_series_diagnostics(arg)
