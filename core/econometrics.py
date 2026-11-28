"""
Single-source-of-truth econometric tests and M0-M5 feature ladder specifications.
Shared across run_all_models.py, app.py, agents/, and tests/.
"""

import os
from pathlib import Path
import numpy as np
from scipy import stats

ANNUALIZATION_FACTOR = 252


def resolve_project_root() -> Path:
    env_root = os.environ.get("OBX_PROJECT_ROOT")
    if env_root and Path(env_root).exists():
        return Path(env_root)
    here = Path(__file__).resolve().parent.parent
    if (here / "05_features").exists() or (here / "ingest_market_data.py").exists():
        return here
    cwd = Path.cwd()
    if (cwd / "05_features").exists():
        return cwd
    default_gdrive = Path(r"G:\My Drive\OBX Global Market Spillovers Research")
    return default_gdrive if default_gdrive.exists() else cwd


def get_feature_subsets(strict_cutoff: bool = True) -> dict[str, list[str]]:
    """
    Canonical feature columns for M0-M5.
    strict_cutoff=True enforces <= 08:45 CET (Tokyo Nikkei 225 only, excluding
    Hang Seng & Shanghai daily closes that settle at 09:00-10:00 CET/CEST).
    """
    m1_obx = [
        "feat_obx_lag_cc_ret_1d",
        "feat_obx_lag_cc_ret_5d",
        "feat_obx_lag_intraday_ret_1d",
        "feat_obx_lag_gap_ret_1d",
        "feat_obx_lag_vol_20d",
        "feat_obx_lag_vol_60d",
        "feat_obx_lag_drawdown",
        "feat_obx_lag_high_low_range",
        "feat_obx_lag_constituent_breadth",
        "feat_obx_lag_basket_vol_ratio_20d",
    ]
    m2_us = m1_obx + [
        "feat_us_sp500_ret_1d",
        "feat_us_sp500_intraday_ret",
        "feat_us_nasdaq_ret_1d",
        "feat_us_rut_ret_1d",
        "feat_us_vix_level",
        "feat_us_vix_change_1d",
        "feat_macro_us_10y_change_1d",
        "feat_macro_us_2y_change_1d",
        "feat_macro_us_yield_slope_10_2",
    ]
    asia_block = (
        ["feat_asia_nikkei_ret"]
        if strict_cutoff
        else [
            "feat_asia_nikkei_ret",
            "feat_asia_hsi_ret",
            "feat_asia_shanghai_ret",
            "feat_asia_composite_mean_ret",
            "feat_asia_dispersion",
            "feat_asia_breadth_pos_pct",
        ]
    )
    m3_asia = m2_us + asia_block
    m4_overnight = m3_asia + [
        "feat_com_brent_ret_1d",
        "feat_com_wti_ret_1d",
        "feat_com_gold_ret_1d",
        "feat_fx_usdnok_ret_1d",
        "feat_fx_eurnok_ret_1d",
        "feat_fx_eurusd_ret_1d",
        "feat_fut_sp500_ret_1d",
        "feat_fut_nasdaq_ret_1d",
    ]
    inter_block = (
        [
            "feat_inter_us_nikkei_same_sign",
            "feat_inter_us_nikkei_confirm",
            "feat_inter_nikkei_reversal_flag",
            "feat_inter_us_nikkei_spread",
        ]
        if strict_cutoff
        else [
            "feat_inter_us_asia_same_sign",
            "feat_inter_us_asia_confirmation_strength",
            "feat_inter_asia_reversal_flag",
            "feat_inter_us_asia_spread",
        ]
    )
    m5_interactions = m4_overnight + inter_block + [
        "feat_inter_brent_us_confirm",
        "feat_inter_nok_brent_ratio",
        "feat_ctrl_dst_divergence",
        "feat_ctrl_us_holiday",
        "feat_ctrl_asia_holiday",
        "regime_vix_high",
        "regime_crisis_active",
    ]
    return {
        "M0_Naive": [],
        "M1_OBX_Only": m1_obx,
        "M2_Plus_US": m2_us,
        "M3_Plus_Asia": m3_asia,
        "M4_Plus_Overnight": m4_overnight,
        "M5_Full_Interactions": m5_interactions,
    }


def diebold_mariano_test(y_true: np.ndarray, y_pred_base: np.ndarray, y_pred_challenger: np.ndarray, max_lag: int = 5):
    """Diebold-Mariano test with Newey-West HAC variance (positive DM => challenger has lower MSE)."""
    d = (y_true - y_pred_base) ** 2 - (y_true - y_pred_challenger) ** 2
    n = len(d)
    if n < 30:
        return np.nan, np.nan

    mean_d = np.mean(d)
    dc = d - mean_d
    hac_var = float(np.dot(dc, dc) / n)
    for lag in range(1, min(max_lag, n // 4) + 1):
        w = 1.0 - lag / (max_lag + 1.0)
        hac_var += 2.0 * w * float(np.dot(dc[lag:], dc[:-lag]) / n)

    var_mean = hac_var / n
    if var_mean <= 1e-18:
        return np.nan, np.nan

    dm_stat = mean_d / np.sqrt(var_mean)
    p_val = 2.0 * (1.0 - stats.norm.cdf(abs(dm_stat)))
    return float(dm_stat), float(p_val)


def jobson_korkie_memmel_test(r_a: np.ndarray, r_b: np.ndarray):
    """Jobson-Korkie Sharpe equality test with Memmel (2003) correction (positive z => SR_A > SR_B)."""
    n = len(r_a)
    if n < 30:
        return np.nan, np.nan, np.nan, np.nan

    mu_a, mu_b = np.mean(r_a), np.mean(r_b)
    s_a, s_b = np.std(r_a, ddof=1), np.std(r_b, ddof=1)
    if s_a <= 1e-12 or s_b <= 1e-12:
        return np.nan, np.nan, 0.0, 0.0

    sr_a_ann = (mu_a / s_a) * np.sqrt(ANNUALIZATION_FACTOR)
    sr_b_ann = (mu_b / s_b) * np.sqrt(ANNUALIZATION_FACTOR)
    cov_ab = np.cov(r_a, r_b, ddof=1)[0, 1]

    denom_inner = (
        2.0 * (s_a ** 2) * (s_b ** 2)
        - 2.0 * s_a * s_b * cov_ab
        + 0.5 * (mu_a ** 2) * (s_b ** 2)
        + 0.5 * (mu_b ** 2) * (s_a ** 2)
        - (mu_a * mu_b / (s_a * s_b)) * (cov_ab ** 2)
    )
    var_num = denom_inner / n
    if var_num <= 1e-24:
        return np.nan, np.nan, float(sr_a_ann), float(sr_b_ann)

    z_stat = (s_b * mu_a - s_a * mu_b) / np.sqrt(var_num)
    p_val = 2.0 * (1.0 - stats.norm.cdf(abs(z_stat)))
    return float(z_stat), float(p_val), float(sr_a_ann), float(sr_b_ann)


def pesaran_timmermann_test(y_true: np.ndarray, y_pred: np.ndarray):
    """Pesaran-Timmermann (1992) non-parametric directional market-timing test."""
    n = len(y_true)
    if n < 30:
        return np.nan, np.nan, np.nan
    y_pos = (y_true > 0).astype(int)
    p_pos = (y_pred > 0).astype(int)
    p_hat = float(np.mean(y_pos == p_pos))
    py, px = float(np.mean(y_pos)), float(np.mean(p_pos))
    p_star = py * px + (1.0 - py) * (1.0 - px)
    var_p = (p_star * (1.0 - p_star)) / n
    if var_p <= 1e-12:
        return np.nan, np.nan, p_hat
    pt_stat = (p_hat - p_star) / np.sqrt(var_p)
    p_val = 1.0 - stats.norm.cdf(pt_stat)
    return float(pt_stat), float(p_val), p_hat
