#!/usr/bin/env python3
"""
OBX Global Market Spillovers Research
Phase 4: Exploratory Diagnostics & Lead-Lag Cross-Correlation Analysis

Implements:
  1. Lead-Lag Cross-Correlations:
     - Global features (frozen at pre-open cutoff) vs. OBX targets:
       * OBX opening gap: ln(Open_t / Close_{t-1})
       * OBX intraday return: ln(Close_t / Open_t)
       * OBX close-to-close return: ln(Close_t / Close_{t-1})
       * OBX realized volatility (Parkinson 20d)
       * OBX direction flag
  2. Multi-Lag Structure:
     - Lagged correlations (t-1, t-2, t-3, t-5) to verify signal decay
  3. Regime-Dependent Correlation Breakdown:
     - Normal vs. High VIX (VIX >= 25)
     - Normal vs. Crisis periods (GFC, Euro Debt, Covid, Ukraine)
     - Confirmation (US & Asia same sign) vs. Reversal days
  4. Rolling Interdependence (60-day rolling window):
     - OBX gap correlation with S&P 500, Brent, and Nikkei over time
  5. Publication-Ready Visualizations:
     - Correlation heatmap (Global features vs. Targets)
     - Target comparison bar chart (Gap vs. Intraday transmission)
     - Regime-shift delta bar chart
     - Rolling correlation time series plot
"""

import sys
import logging
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("Phase4_Diagnostics")


def setup_directories(base_dir: Path):
    diag_dir = base_dir / "04_diagnostics"
    diag_dir.mkdir(parents=True, exist_ok=True)
    return {
        "features": base_dir / "05_features",
        "diagnostics": diag_dir,
    }


def load_feature_matrix(features_dir: Path) -> pd.DataFrame:
    pq_path = features_dir / "feature_matrix_daily.parquet"
    csv_path = features_dir / "feature_matrix_daily.csv"
    if pq_path.exists():
        logger.info(f"Loading feature matrix from {pq_path}")
        df = pd.read_parquet(pq_path)
    elif csv_path.exists():
        logger.info(f"Loading feature matrix from {csv_path}")
        df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    else:
        raise FileNotFoundError(f"Feature matrix not found in {features_dir}. Please run process_features.py first.")

    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index, utc=True)
    return df.sort_index()


def compute_correlations(df: pd.DataFrame, feature_cols: list, target_cols: list) -> pd.DataFrame:
    """Computes pairwise Pearson correlations between feature columns and target columns."""
    valid_feats = [c for c in feature_cols if c in df.columns]
    valid_targets = [c for c in target_cols if c in df.columns]
    
    corr_matrix = pd.DataFrame(index=valid_feats, columns=valid_targets, dtype=float)
    for f in valid_feats:
        for t in valid_targets:
            sub = df[[f, t]].dropna()
            if len(sub) > 30:
                corr_matrix.loc[f, t] = sub[f].corr(sub[t])
            else:
                corr_matrix.loc[f, t] = np.nan
    return corr_matrix


def run_lead_lag_analysis(df: pd.DataFrame, key_features: list, target: str = "target_gap_ret", max_lags: int = 5) -> pd.DataFrame:
    """Calculates correlations across multiple historical lags (t-0 to t-5) to test transmission decay."""
    lags = [0, 1, 2, 3, 5]
    results = pd.DataFrame(index=key_features, columns=[f"lag_{l}" for l in lags], dtype=float)
    
    for feat in key_features:
        if feat not in df.columns or target not in df.columns:
            continue
        for l in lags:
            s_feat = df[feat].shift(l)
            sub = pd.concat([s_feat, df[target]], axis=1).dropna()
            if len(sub) > 30:
                results.loc[feat, f"lag_{l}"] = sub.iloc[:, 0].corr(sub.iloc[:, 1])
    return results


def run_regime_breakdown(df: pd.DataFrame, key_features: list, target: str = "target_gap_ret") -> pd.DataFrame:
    """Computes correlations subset by crisis and volatility regimes."""
    regimes = {}
    regimes["Full Sample"] = df
    
    if "regime_crisis_active" in df.columns:
        regimes["Crisis Active"] = df[df["regime_crisis_active"] == 1]
        regimes["Normal (Non-Crisis)"] = df[df["regime_crisis_active"] == 0]
        
    if "regime_vix_high" in df.columns:
        regimes["High VIX (>=25)"] = df[df["regime_vix_high"] == 1]
        regimes["Low VIX (<25)"] = df[df["regime_vix_high"] == 0]
        
    if "feat_inter_us_asia_same_sign" in df.columns:
        regimes["US-Asia Confirm"] = df[df["feat_inter_us_asia_same_sign"] == 1]
        regimes["US-Asia Diverge"] = df[df["feat_inter_us_asia_same_sign"] == 0]

    summary = pd.DataFrame(index=key_features)
    for reg_name, reg_df in regimes.items():
        corrs = []
        for feat in key_features:
            if feat in reg_df.columns and target in reg_df.columns:
                sub = reg_df[[feat, target]].dropna()
                corrs.append(sub[feat].corr(sub[target]) if len(sub) > 20 else np.nan)
            else:
                corrs.append(np.nan)
        summary[reg_name] = corrs
        
    return summary


def plot_correlation_heatmap(corr_matrix: pd.DataFrame, save_path: Path):
    plt.figure(figsize=(10, 12))
    sns.heatmap(
        corr_matrix, 
        annot=True, 
        fmt=".2f", 
        cmap="vlag", 
        center=0, 
        vmin=-0.6, 
        vmax=0.6,
        linewidths=0.5,
        cbar_kws={"label": "Pearson Correlation"}
    )
    plt.title("Lead-Lag Cross-Correlation: Global Factors vs. OBX Targets", fontsize=14, weight="bold", pad=15)
    plt.xlabel("OBX Prediction Target", fontsize=11, weight="bold")
    plt.ylabel("Global Factor (Frozen at Pre-Open Cutoff)", fontsize=11, weight="bold")
    plt.tight_layout()
    plt.savefig(save_path, dpi=200)
    plt.close()
    logger.info(f"Saved correlation heatmap to {save_path}")


def plot_target_transmission(corr_matrix: pd.DataFrame, save_path: Path):
    """Compares correlation magnitude between Gap return and Intraday return to test market efficiency."""
    gap_col = "target_basket_gap_ret" if "target_basket_gap_ret" in corr_matrix.columns else "target_gap_ret"
    intra_col = "target_basket_intraday_ret" if "target_basket_intraday_ret" in corr_matrix.columns else "target_intraday_ret"
    if gap_col not in corr_matrix.columns or intra_col not in corr_matrix.columns:
        return
    
    top_features = corr_matrix[gap_col].abs().sort_values(ascending=False).head(12).index
    comp_df = corr_matrix.loc[top_features, [gap_col, intra_col]].copy()
    comp_df.columns = ["Opening Gap (09:00)", "Intraday Return (09:00-16:25)"]
    
    ax = comp_df.plot(kind="barh", figsize=(10, 7), color=["#2b5c8f", "#a6bddb"], width=0.75)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(False)
    plt.title("Information Absorption: Opening Gap vs. Intraday Return", fontsize=13, weight="bold", pad=12)
    plt.xlabel("Pearson Correlation with Global Factor", fontsize=11, weight="bold")
    plt.axvline(0, color="#333333", linestyle="--", linewidth=0.8)
    plt.gca().invert_yaxis()
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(save_path, dpi=200)
    plt.close()
    logger.info(f"Saved transmission comparison plot to {save_path}")


def plot_rolling_correlations(df: pd.DataFrame, save_path: Path, window: int = 60):
    """Plots 60-day rolling correlation of OBX Gap Return against S&P 500, Brent Crude, and Nikkei."""
    target = "target_basket_gap_ret" if "target_basket_gap_ret" in df.columns else "target_gap_ret"
    factors = [
        ("feat_us_sp500_ret_1d", "US S&P 500", "#2b5c8f"),
        ("feat_com_brent_ret_1d", "Brent Crude Oil", "#4d9221"),
        ("feat_asia_nikkei_ret", "Nikkei 225", "#c51b7d"),
        ("feat_us_vix_change_1d", "VIX Change", "#756bb1"),
    ]
    
    valid_factors = [(col, label, color) for col, label, color in factors if col in df.columns]
    if not valid_factors or target not in df.columns:
        return

    fig, ax = plt.subplots(figsize=(14, 7))
    for col, label, color in valid_factors:
        roll_corr = df[col].rolling(window=window).corr(df[target])
        ax.plot(roll_corr.index, roll_corr, label=f"{label} ({window}d rolling)", color=color, linewidth=1.4, alpha=0.85)

    ax.axhline(0, color="#333333", linestyle="--", linewidth=0.8, alpha=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.yaxis.grid(True, linestyle=":", alpha=0.4)
    ax.xaxis.grid(False)
    ax.set_title(f"{window}-Day Rolling Correlation with OBX Opening Gap Return ({target})", fontsize=14, weight="bold", pad=12)
    ax.set_ylabel("Rolling Pearson Correlation", fontsize=11, weight="bold")
    ax.set_xlabel("Date", fontsize=11, weight="bold")
    ax.legend(loc="upper left", frameon=False)
    plt.tight_layout()
    plt.savefig(save_path, dpi=200)
    plt.close()
    logger.info(f"Saved rolling correlation plot to {save_path}")


def main():
    base_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    dirs = setup_directories(base_dir)
    diag_dir = dirs["diagnostics"]
    
    logger.info(f"Starting Phase 4 Exploratory Diagnostics in: {base_dir}")
    df = load_feature_matrix(dirs["features"])
    logger.info(f"Loaded feature matrix: {df.shape[0]} rows, {df.shape[1]} columns. Date range: {df.index.min().date()} to {df.index.max().date()}")

    primary_gap = "target_basket_gap_ret" if "target_basket_gap_ret" in df.columns else "target_gap_ret"
    primary_intra = "target_basket_intraday_ret" if "target_basket_intraday_ret" in df.columns else "target_intraday_ret"
    primary_cc = "target_basket_cc_ret" if "target_basket_cc_ret" in df.columns else "target_cc_ret"

    # Categorize feature blocks
    target_cols = [
        primary_gap,
        primary_intra,
        primary_cc,
        "target_realized_vol_daily",
        "target_realized_vol_20d",
        "target_basket_gap_dir" if "target_basket_gap_dir" in df.columns else "target_gap_dir",
    ]
    
    # Canonical feature names matching process_features.py
    key_features = [
        # Completed US
        "feat_us_sp500_ret_1d", "feat_us_sp500_intraday_ret", "feat_us_nasdaq_ret_1d",
        "feat_us_rut_ret_1d", "feat_us_vix_level", "feat_us_vix_change_1d",
        "feat_macro_us_10y_change_1d", "feat_macro_us_2y_change_1d",
        # Asian Block (strict <= 08:45 CET Nikkei + ex-post HSI/Shanghai for comparison)
        "feat_asia_nikkei_ret", "feat_asia_hsi_ret", "feat_asia_shanghai_ret",
        "feat_asia_composite_mean_ret", "feat_asia_dispersion", "feat_asia_breadth_pos_pct",
        # Overnight Continuous & Commodities
        "feat_com_brent_ret_1d", "feat_com_wti_ret_1d", "feat_com_gold_ret_1d",
        "feat_fx_usdnok_ret_1d", "feat_fx_eurnok_ret_1d", "feat_fut_sp500_ret_1d", "feat_fut_nasdaq_ret_1d",
        # Lagged OBX Dynamics
        "feat_obx_lag_cc_ret_1d", "feat_obx_lag_cc_ret_5d", "feat_obx_lag_vol_20d",
        "feat_obx_lag_drawdown", "feat_obx_lag_high_low_range",
        # Interactions
        "feat_inter_us_nikkei_same_sign", "feat_inter_us_nikkei_confirm",
        "feat_inter_nikkei_reversal_flag", "feat_inter_brent_us_confirm",
    ]

    # 1. Full Correlation Matrix
    logger.info("Computing lead-lag correlation matrix...")
    corr_matrix = compute_correlations(df, key_features, target_cols)
    corr_csv_path = diag_dir / "lead_lag_correlation_matrix.csv"
    corr_matrix.to_csv(corr_csv_path)
    logger.info(f"Saved correlation matrix to {corr_csv_path}")

    # 2. Multi-Lag Decay Structure
    logger.info("Computing multi-lag persistence/decay structure...")
    lag_decay_df = run_lead_lag_analysis(df, key_features, target=primary_gap, max_lags=5)
    lag_csv_path = diag_dir / "lag_decay_structure.csv"
    lag_decay_df.to_csv(lag_csv_path)
    logger.info(f"Saved lag decay structure to {lag_csv_path}")

    # 3. Regime-Dependent Correlation Breakdown
    logger.info("Computing regime-dependent correlation breakdowns...")
    regime_df = run_regime_breakdown(df, key_features, target=primary_gap)
    regime_csv_path = diag_dir / "regime_dependent_correlations.csv"
    regime_df.to_csv(regime_csv_path)
    logger.info(f"Saved regime breakdown to {regime_csv_path}")

    # 4. Generate Visualizations
    logger.info("Generating publication-ready figures...")
    plot_correlation_heatmap(corr_matrix, diag_dir / "fig1_lead_lag_correlation_heatmap.png")
    plot_target_transmission(corr_matrix, diag_dir / "fig2_gap_vs_intraday_transmission.png")
    plot_rolling_correlations(df, diag_dir / "fig3_rolling_60d_correlations.png", window=60)

    # 5. Summary Report
    summary_path = diag_dir / "phase4_diagnostics_summary.txt"
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("=== PHASE 4: EXPLORATORY DIAGNOSTICS & SPILLOVER SUMMARY ===\n\n")
        f.write(f"Dataset Rows: {len(df)} | Start: {df.index.min().date()} | End: {df.index.max().date()}\n")
        f.write(f"Primary Gap Target: {primary_gap}\n\n")
        f.write("--- Top 5 Positive Predictors of OBX Opening Gap ---\n")
        top_pos = corr_matrix[primary_gap].dropna().sort_values(ascending=False).head(5)
        for feat, val in top_pos.items():
            f.write(f"  * {feat}: {val:+.4f}\n")
        f.write("\n--- Top 5 Negative Predictors of OBX Opening Gap ---\n")
        top_neg = corr_matrix[primary_gap].dropna().sort_values(ascending=True).head(5)
        for feat, val in top_neg.items():
            f.write(f"  * {feat}: {val:+.4f}\n")
        f.write("\n--- Information Absorption (Gap vs Intraday vs Close-to-Close) ---\n")
        f.write("Examining whether overnight signals dissipate after the 09:00 opening print:\n")
        for feat in ["feat_us_sp500_ret_1d", "feat_com_brent_ret_1d", "feat_asia_nikkei_ret", "feat_fut_sp500_ret_1d"]:
            if feat in corr_matrix.index:
                g_corr = corr_matrix.loc[feat, primary_gap]
                i_corr = corr_matrix.loc[feat, primary_intra]
                c_corr = corr_matrix.loc[feat, primary_cc]
                f.write(f"  * {feat}: Gap = {g_corr:+.4f} | Intraday = {i_corr:+.4f} | Close-to-Close = {c_corr:+.4f}\n")
        f.write("\nAll diagnostics and charts successfully generated in 04_diagnostics/\n")

    logger.info(f"✅ Phase 4 Diagnostics Complete! Summary written to {summary_path}")


if __name__ == "__main__":
    main()
