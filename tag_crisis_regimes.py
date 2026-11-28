#!/usr/bin/env python3
"""
OBX Global Market Spillovers Research
Phase 3 Extension: Historical Crisis Episodes & Quantitative Regime Tagging

This script extends '05_features/feature_matrix_daily.parquet' by adding:
1. Historical Major Crisis Regimes:
   - 2008 Global Financial Crisis / Subprime Collapse
   - 2010-2012 European Sovereign Debt Crisis
   - 2014-2016 Oil Price Crash (critical for Norway & OBX)
   - 2020 COVID-19 Global Pandemic & Market Crash
   - 2022 Russia-Ukraine War / European Energy Shock
   - Composite 'regime_crisis_active' flag
2. Quantitative Data-Driven Volatility & Drawdown Regimes:
   - VIX High (>= 25) and VIX Extreme (>= 40)
   - OBX Bear Market / Severe Drawdown (<= -15%)
   - Realized Volatility Cluster (Top 15% historical percentile)
   - Energy Shock Regime (|Brent return| >= 3%)
3. Newsweb / Outlier Diagnostics:
   - Identifies the top 20 largest historical OBX opening gap drops & spikes
   - Exports an audit table ('top_outliers_for_newsweb_audit.csv') designed
     for manual Newsweb / corporate disclosure verification.
"""

import sys
import logging
from pathlib import Path
import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("RegimeAndCrisisTagging")

# Define Historical Macro Crisis Windows (Dates in UTC)
CRISIS_PERIODS = {
    "regime_gfc_2008": {
        "start": "2007-08-01",
        "end": "2009-06-30",
        "description": "2008 Subprime Mortgage & Global Financial Crisis (Lehman bankruptcy, peak liquidity shock)"
    },
    "regime_euro_debt_crisis": {
        "start": "2010-05-01",
        "end": "2012-07-31",
        "description": "European Sovereign Debt Crisis (PIIGS bailouts, Draghi 'whatever it takes')"
    },
    "regime_oil_crash_2014": {
        "start": "2014-06-01",
        "end": "2016-02-28",
        "description": "OPEC / Shale Oil Price War (Brent crude drops from $115 to $28/bbl)"
    },
    "regime_covid_2020": {
        "start": "2020-02-20",
        "end": "2020-06-30",
        "description": "COVID-19 Global Outbreak (Worldwide lockdowns, negative oil prices, VIX spike to 82)"
    },
    "regime_ukraine_invasion_2022": {
        "start": "2022-02-24",
        "end": "2022-06-30",
        "description": "Russia-Ukraine War & European Energy Shock (gas/oil supply disruption, stagflation shock)"
    }
}


def load_feature_matrix(base_dir: Path) -> pd.DataFrame:
    features_dir = base_dir / "05_features"
    pq_path = features_dir / "feature_matrix_daily.parquet"
    csv_path = features_dir / "feature_matrix_daily.csv"

    if pq_path.exists():
        logger.info(f"Loading feature matrix from {pq_path}")
        df = pd.read_parquet(pq_path)
    elif csv_path.exists():
        logger.info(f"Loading feature matrix from {csv_path}")
        df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    else:
        raise FileNotFoundError(
            f"Feature matrix not found in {features_dir}. "
            "Please run 'process_features.py' first."
        )

    # Ensure index is datetime and sorted
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index, utc=True)
    else:
        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        else:
            df.index = df.index.tz_convert("UTC")

    df = df.sort_index()
    return df


def add_historical_crisis_flags(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Tagging historical crisis episodes...")
    crisis_cols = []
    for col_name, info in CRISIS_PERIODS.items():
        start_dt = pd.to_datetime(info["start"], utc=True)
        end_dt = pd.to_datetime(info["end"], utc=True)
        mask = (df.index >= start_dt) & (df.index <= end_dt)
        df[col_name] = mask.astype(int)
        crisis_cols.append(col_name)
        count = mask.sum()
        logger.info(f"  - {col_name}: {count} trading days [{info['description']}]")

    # Composite crisis active flag
    df["regime_crisis_active"] = (df[crisis_cols].sum(axis=1) > 0).astype(int)
    logger.info(f"  - Total crisis-active days: {df['regime_crisis_active'].sum()} / {len(df)}")
    return df


def add_quantitative_regimes(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Computing quantitative data-driven regimes...")

    # 1. VIX Volatility Regimes
    vix_col = "feat_us_vix_level" if "feat_us_vix_level" in df.columns else None
    if vix_col:
        df["regime_vix_elevated"] = (df[vix_col] >= 20.0).astype(int)
        df["regime_vix_high"] = (df[vix_col] >= 25.0).astype(int)
        df["regime_vix_extreme"] = (df[vix_col] >= 40.0).astype(int)
    else:
        df["regime_vix_elevated"] = 0
        df["regime_vix_high"] = 0
        df["regime_vix_extreme"] = 0

    # 2. OBX Drawdown / Bear Market Regime
    dd_col = next((c for c in ["feat_obx_lag_drawdown", "obx_drawdown_from_peak"] if c in df.columns), None)
    if dd_col:
        df["regime_bear_market"] = (df[dd_col] <= -0.15).astype(int)
        df["regime_severe_drawdown"] = (df[dd_col] <= -0.25).astype(int)
    else:
        df["regime_bear_market"] = 0
        df["regime_severe_drawdown"] = 0

    # 3. Realized Volatility Cluster (Top 15% percentile)
    vol_col = next((c for c in ["feat_obx_lag_vol_20d", "obx_vol_20d", "target_realized_vol_20d"] if c in df.columns), None)
    if vol_col:
        valid_vol = df[vol_col].dropna()
        if len(valid_vol) > 50:
            vol_threshold = np.nanpercentile(valid_vol, 85)
            df["regime_high_realized_vol"] = (df[vol_col] >= vol_threshold).astype(int)
            logger.info(f"  - High Realized Vol 85th percentile threshold: {vol_threshold:.4f}")
        else:
            df["regime_high_realized_vol"] = 0
    else:
        df["regime_high_realized_vol"] = 0

    # 4. Commodity / Brent Shock Regime
    brent_col = next((c for c in ["feat_com_brent_ret_1d", "feat_brent_ret"] if c in df.columns), None)
    if brent_col:
        df["regime_brent_shock"] = (df[brent_col].abs() >= 0.03).astype(int)
        df["regime_brent_negative_shock"] = (df[brent_col] <= -0.03).astype(int)
    else:
        df["regime_brent_shock"] = 0
        df["regime_brent_negative_shock"] = 0

    return df


def generate_newsweb_audit_table(df: pd.DataFrame, base_dir: Path, n_outliers: int = 25):
    logger.info("Generating Newsweb / Outlier Audit Table...")
    target_col = "target_basket_gap_ret" if "target_basket_gap_ret" in df.columns else ("target_gap_ret" if "target_gap_ret" in df.columns else None)
    if not target_col:
        logger.warning("target_basket_gap_ret / target_gap_ret not found, skipping outlier audit table.")
        return

    sp500_col = next((c for c in ["feat_us_sp500_ret_1d", "feat_us_sp500_ret"] if c in df.columns), None)
    asia_col = next((c for c in ["feat_asia_composite_mean_ret", "feat_asia_composite_ret"] if c in df.columns), None)
    brent_col = next((c for c in ["feat_com_brent_ret_1d", "feat_brent_ret"] if c in df.columns), None)
    fx_col = next((c for c in ["feat_fx_usdnok_ret_1d", "feat_fx_usdnok_ret"] if c in df.columns), None)

    # Extract non-null gap returns
    valid = df.dropna(subset=[target_col]).copy()
    if len(valid) == 0:
        return

    # Largest drops (negative gaps)
    top_drops = valid.sort_values(by=target_col, ascending=True).head(n_outliers).copy()
    top_drops["outlier_type"] = "NEGATIVE_GAP_DROP"

    # Largest spikes (positive gaps)
    top_spikes = valid.sort_values(by=target_col, ascending=False).head(n_outliers).copy()
    top_spikes["outlier_type"] = "POSITIVE_GAP_SPIKE"

    audit_df = pd.concat([top_drops, top_spikes]).copy()

    # Select audit columns
    audit_cols = [
        "outlier_type",
        target_col,
        "target_intraday_ret" if "target_intraday_ret" in audit_df.columns else None,
        "target_cc_ret" if "target_cc_ret" in audit_df.columns else None,
        sp500_col,
        "feat_us_vix_level" if "feat_us_vix_level" in audit_df.columns else None,
        asia_col,
        brent_col,
        fx_col,
        "regime_crisis_active",
    ]
    # Filter for existing columns
    audit_cols = [c for c in audit_cols if c is not None and c in audit_df.columns]
    audit_table = audit_df[audit_cols].copy()

    # Add explanatory placeholder columns for Newsweb manual audit
    us_series = audit_table[sp500_col] if sp500_col and sp500_col in audit_table.columns else 0
    audit_table["global_spillover_alignment"] = np.where(
        (audit_table[target_col] * us_series) > 0,
        "Confirmed by US Close",
        "Divergent / Local Shock"
    )
    audit_table["newsweb_candidate_check"] = np.where(
        audit_table["global_spillover_alignment"] == "Divergent / Local Shock",
        "HIGH PRIORITY: Check Newsweb for pre-open domestic news",
        "Global spillover likely driver"
    )

    out_csv = base_dir / "05_features" / "top_outliers_for_newsweb_audit.csv"
    audit_table.to_csv(out_csv)
    logger.info(f"Saved {len(audit_table)} top outlier dates to: {out_csv}")
    print("\n" + "=" * 80)
    print("TOP 5 LARGEST OBX GAP DROPS (Candidates for Newsweb & Crisis Audit):")
    print("=" * 80)
    preview_cols = [c for c in [target_col, sp500_col, brent_col, "feat_us_vix_level"] if c and c in top_drops.columns]
    print(top_drops[preview_cols].head(5))
    print("=" * 80 + "\n")


def generate_regime_summary(df: pd.DataFrame, base_dir: Path):
    logger.info("Computing Regime Summary Statistics...")
    target_col = "target_basket_gap_ret" if "target_basket_gap_ret" in df.columns else ("target_gap_ret" if "target_gap_ret" in df.columns else None)
    if not target_col:
        return

    sp500_col = next((c for c in ["feat_us_sp500_ret_1d", "feat_us_sp500_ret"] if c in df.columns), None)

    regime_cols = [
        "regime_crisis_active",
        "regime_gfc_2008",
        "regime_covid_2020",
        "regime_oil_crash_2014",
        "regime_ukraine_invasion_2022",
        "regime_vix_high",
        "regime_bear_market",
        "regime_high_realized_vol"
    ]
    regime_cols = [c for c in regime_cols if c in df.columns]

    summary_rows = []
    base_stats = {
        "Regime": "All Days (Baseline)",
        "Count": len(df.dropna(subset=[target_col])),
        "Gap Mean (%)": df[target_col].mean() * 100,
        "Gap Std (%)": df[target_col].std() * 100,
        "US-Gap Corr": df[target_col].corr(df[sp500_col]) if sp500_col else np.nan
    }
    summary_rows.append(base_stats)

    for reg in regime_cols:
        sub = df[df[reg] == 1].dropna(subset=[target_col])
        if len(sub) > 0:
            corr_val = sub[target_col].corr(sub[sp500_col]) if sp500_col else np.nan
            summary_rows.append({
                "Regime": reg,
                "Count": len(sub),
                "Gap Mean (%)": sub[target_col].mean() * 100,
                "Gap Std (%)": sub[target_col].std() * 100,
                "US-Gap Corr": corr_val
            })

    summary_df = pd.DataFrame(summary_rows)
    out_path = base_dir / "05_features" / "regime_comparison_summary.csv"
    summary_df.to_csv(out_path, index=False)
    logger.info(f"Saved regime comparison summary to: {out_path}")
    print("\n" + "=" * 80)
    print("REGIME BREAKDOWN SUMMARY (Mean, Volatility, and US Correlation):")
    print("=" * 80)
    print(summary_df.to_string(index=False))
    print("=" * 80 + "\n")


def main():
    if len(sys.argv) > 1:
        base_dir = Path(sys.argv[1])
    else:
        base_dir = Path(r"G:\My Drive\OBX Global Market Spillovers Research")
        if not base_dir.exists():
            base_dir = Path(".")

    logger.info(f"Base Project Directory: {base_dir.resolve()}")

    try:
        df = load_feature_matrix(base_dir)
    except Exception as e:
        logger.error(f"Failed to load feature matrix: {e}")
        sys.exit(1)

    initial_cols = len(df.columns)

    # 1. Add historical crisis windows
    df = add_historical_crisis_flags(df)

    # 2. Add quantitative volatility, drawdown, and commodity regimes
    df = add_quantitative_regimes(df)

    # 3. Export audit and diagnostics
    generate_newsweb_audit_table(df, base_dir)
    generate_regime_summary(df, base_dir)

    # 4. Save enhanced feature matrix
    out_pq = base_dir / "05_features" / "feature_matrix_daily.parquet"
    out_csv = base_dir / "05_features" / "feature_matrix_daily.csv"

    df.to_parquet(out_pq)
    df.to_csv(out_csv)
    logger.info(f"Updated feature matrix saved successfully with {len(df.columns)} columns (added {len(df.columns) - initial_cols} regime features).")
    logger.info("Done!")


if __name__ == "__main__":
    main()
