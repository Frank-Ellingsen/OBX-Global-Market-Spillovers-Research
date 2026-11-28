#!/usr/bin/env python3
"""
OBX Global Market Spillovers Research
Phase 5, 6, 7 & 8: Walk-Forward Modeling, GARCH-X Volatility, Backtesting & Hypothesis Testing

Implements the complete specification from how-to-take-advantage-of-24h-global-financial-markets-correl.md:
  - Progressive Modeling Ladder M0 (Naive) through M5 (Full US-Asia-Overnight-Interactions)
  - Multi-Target Evaluation across all 5 targets:
      1. target_gap_ret (Ridge walk-forward, rolling 5y & expanding, tuned lambda)
      2. target_intraday_ret (Ridge walk-forward, semi-strong efficiency test)
      3. target_cc_ret (Ridge walk-forward, close-to-close benchmark)
      4. target_gap_dir (Logistic Regression walk-forward classifier + ROC-AUC + PT test)
      5. target_realized_vol_daily (GARCH(1,1) vs GARCH-X(1,1) volatility spillover MLE)
  - Strict point-in-time training & trailing prediction-std thresholding (zero look-ahead)
  - Multi-tier transaction costs (0, 2, 5, 10 bps) & Benchmark Alignment (Cumulative Gap Benchmark)
  - Formal Hypothesis Testing: Diebold-Mariano (Newey-West HAC), Jobson-Korkie + Memmel Sharpe,
    and Pesaran-Timmermann directional timing test
  - Systematic Feature Block Ablation (Drop Asia, Drop Overnight/Brent/FX, Drop US, Drop Interactions)
  - Outputs persisted to 06_models/ and 07_backtest/
"""

import sys
import logging
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats, optimize, signal
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, accuracy_score, roc_auc_score

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("Phase5_6_7_8_ModelingEngine")

ANNUALIZATION_FACTOR = 252
RIDGE_ALPHA_GRID = [0.1, 1.0, 10.0, 50.0, 200.0]


def setup_directories(base_dir: Path):
    model_dir = base_dir / "06_models"
    bt_dir = base_dir / "07_backtest"
    model_dir.mkdir(parents=True, exist_ok=True)
    bt_dir.mkdir(parents=True, exist_ok=True)
    return model_dir, bt_dir


def load_feature_matrix(base_dir: Path) -> pd.DataFrame:
    pq_path = base_dir / "05_features" / "feature_matrix_daily.parquet"
    csv_path = base_dir / "05_features" / "feature_matrix_daily.csv"
    if pq_path.exists():
        df = pd.read_parquet(pq_path)
    elif csv_path.exists():
        df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    else:
        raise FileNotFoundError(f"Feature matrix not found in {base_dir / '05_features'}")

    if not isinstance(df.index, pd.DatetimeIndex):
        if "date" in df.columns:
            df.index = pd.to_datetime(df["date"], utc=True)
        else:
            df.index = pd.to_datetime(df.index, utc=True)
    df.sort_index(inplace=True)
    return df


def get_feature_subsets(strict_cutoff: bool = True) -> dict:
    """
    Canonical feature columns matching process_features.py & tag_crisis_regimes.py for M0-M5.
    When strict_cutoff=True (default), M3-M5 enforce the strict 08:45 CET pre-open cutoff
    using Tokyo Nikkei 225 only (excluding Hang Seng and Shanghai daily closes that settle
    at 09:00-10:00 CET/CEST).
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


# =============================================================================
# STATISTICAL HYPOTHESIS TESTS (SECTION 8)
# =============================================================================

def diebold_mariano_test(y_true: np.ndarray, y_pred_base: np.ndarray, y_pred_challenger: np.ndarray, max_lag: int = 5):
    """
    Diebold-Mariano test with Newey-West HAC long-run variance.
    d_t = e_base^2 - e_challenger^2 (positive DM => challenger has lower MSE).
    """
    e1 = (y_true - y_pred_base) ** 2
    e2 = (y_true - y_pred_challenger) ** 2
    d = e1 - e2
    n = len(d)
    if n < 30:
        return np.nan, np.nan

    mean_d = np.mean(d)
    d_centered = d - mean_d
    gamma0 = np.dot(d_centered, d_centered) / n
    hac_var = gamma0
    for lag in range(1, min(max_lag, n // 4) + 1):
        weight = 1.0 - lag / (max_lag + 1.0)
        cov_l = np.dot(d_centered[lag:], d_centered[:-lag]) / n
        hac_var += 2.0 * weight * cov_l

    var_mean = hac_var / n
    if var_mean <= 1e-18:
        return np.nan, np.nan

    dm_stat = mean_d / np.sqrt(var_mean)
    p_val = 2.0 * (1.0 - stats.norm.cdf(np.abs(dm_stat)))
    return float(dm_stat), float(p_val)


def jobson_korkie_memmel_test(r_a: np.ndarray, r_b: np.ndarray):
    """
    Jobson-Korkie Sharpe Ratio equality test with Memmel (2003) correction.
    H0: SR_A - SR_B = 0 (positive z => strategy A has higher Sharpe than B).
    """
    n = len(r_a)
    if n < 30:
        return np.nan, np.nan, np.nan, np.nan

    mu_a, mu_b = np.mean(r_a), np.mean(r_b)
    s_a, s_b = np.std(r_a, ddof=1), np.std(r_b, ddof=1)
    if s_a <= 1e-12 or s_b <= 1e-12:
        return np.nan, np.nan, 0.0, 0.0

    sr_a_daily = mu_a / s_a
    sr_b_daily = mu_b / s_b
    sr_a_ann = sr_a_daily * np.sqrt(ANNUALIZATION_FACTOR)
    sr_b_ann = sr_b_daily * np.sqrt(ANNUALIZATION_FACTOR)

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
    p_val = 2.0 * (1.0 - stats.norm.cdf(np.abs(z_stat)))
    return float(z_stat), float(p_val), float(sr_a_ann), float(sr_b_ann)


def pesaran_timmermann_test(y_true: np.ndarray, y_pred: np.ndarray):
    """Pesaran-Timmermann (1992) non-parametric directional market-timing test."""
    n = len(y_true)
    if n < 30:
        return np.nan, np.nan, np.nan
    y_pos = (y_true >= 0).astype(int)
    p_pos = (y_pred >= 0).astype(int)
    p_hat = np.mean(y_pos == p_pos)
    py = np.mean(y_pos)
    px = np.mean(p_pos)
    p_star = py * px + (1.0 - py) * (1.0 - px)
    var_p_hat = (p_star * (1.0 - p_star)) / n
    if var_p_hat <= 1e-12:
        return np.nan, np.nan, float(p_hat)
    pt_stat = (p_hat - p_star) / np.sqrt(var_p_hat)
    p_val = 1.0 - stats.norm.cdf(pt_stat)
    return float(pt_stat), float(p_val), float(p_hat)


# =============================================================================
# WALK-FORWARD RIDGE REGRESSION & LOGISTIC CLASSIFICATION
# =============================================================================

def _tune_ridge_alpha(X_tr: np.ndarray, y_tr: np.ndarray) -> float:
    """Temporal 80/20 validation split strictly inside the training window (no shuffling)."""
    split = int(len(y_tr) * 0.8)
    if split < 60 or len(y_tr) - split < 20:
        return 10.0
    X_fit, y_fit = X_tr[:split], y_tr[:split]
    X_val, y_val = X_tr[split:], y_tr[split:]
    best_alpha, best_mse = 10.0, np.inf
    for alpha in RIDGE_ALPHA_GRID:
        m = Ridge(alpha=alpha)
        m.fit(X_fit, y_fit)
        mse = mean_squared_error(y_val, m.predict(X_val))
        if mse < best_mse:
            best_mse = mse
            best_alpha = alpha
    return best_alpha


def run_walk_forward_ridge(
    df: pd.DataFrame,
    features: list,
    target_col: str,
    model_name: str,
    train_years: int = 5,
    rolling: bool = True,
    step_days: int = 21,
) -> pd.DataFrame:
    """Point-in-time monthly walk-forward Ridge regression with trailing lambda tuning."""
    valid_cols = [c for c in features if c in df.columns]
    if features and not valid_cols:
        raise ValueError(f"Model {model_name} matched 0 columns in feature matrix.")

    # Fill isolated missing feature cells (e.g., WTI negative-price log-return day) with 0 after subsetting target
    work = df[[target_col] + valid_cols].dropna(subset=[target_col]).copy()
    min_train_obs = int(train_years * ANNUALIZATION_FACTOR)
    if len(work) <= min_train_obs + step_days:
        raise ValueError(f"Insufficient data ({len(work)} rows) for {train_years}y window.")

    records = []
    for start_idx in range(min_train_obs, len(work), step_days):
        end_idx = min(start_idx + step_days, len(work))
        train_start = (start_idx - min_train_obs) if rolling else 0
        train_slice = work.iloc[train_start:start_idx]
        test_slice = work.iloc[start_idx:end_idx]

        y_train = train_slice[target_col].values
        y_test = test_slice[target_col].values

        if model_name == "M0_Naive" or len(valid_cols) == 0:
            preds = np.zeros(len(y_test))
            train_pred_std = np.std(y_train, ddof=1)
        else:
            X_train = train_slice[valid_cols].values.astype(float)
            X_test = test_slice[valid_cols].values.astype(float)

            mu_X = np.nanmean(X_train, axis=0)
            std_X = np.nanstd(X_train, axis=0)
            std_X[std_X < 1e-12] = 1.0

            X_tr_std = np.nan_to_num((X_train - mu_X) / std_X, nan=0.0)
            X_te_std = np.nan_to_num((X_test - mu_X) / std_X, nan=0.0)

            best_alpha = _tune_ridge_alpha(X_tr_std, y_train)
            model = Ridge(alpha=best_alpha)
            model.fit(X_tr_std, y_train)
            preds = model.predict(X_te_std)
            train_pred_std = float(np.std(model.predict(X_tr_std), ddof=1))

        for d, yt, yp in zip(test_slice.index, y_test, preds):
            records.append({
                "date": d,
                "model": model_name,
                "window": "rolling_5y" if rolling else "expanding",
                "target": target_col,
                "actual": yt,
                "predicted": yp,
                "train_pred_std": train_pred_std,
            })

    return pd.DataFrame(records).set_index("date")


def run_walk_forward_logistic(
    df: pd.DataFrame,
    features: list,
    target_col: str = "target_gap_dir",
    model_name: str = "M5_Full_Interactions",
    train_years: int = 5,
    rolling: bool = True,
    step_days: int = 21,
) -> pd.DataFrame:
    """Walk-forward L2-regularized Logistic Regression for binary gap direction."""
    valid_cols = [c for c in features if c in df.columns]
    work = df[[target_col] + valid_cols].dropna(subset=[target_col]).copy()
    min_train_obs = int(train_years * ANNUALIZATION_FACTOR)

    records = []
    for start_idx in range(min_train_obs, len(work), step_days):
        end_idx = min(start_idx + step_days, len(work))
        train_start = (start_idx - min_train_obs) if rolling else 0
        train_slice = work.iloc[train_start:start_idx]
        test_slice = work.iloc[start_idx:end_idx]

        y_train = train_slice[target_col].astype(int).values
        y_test = test_slice[target_col].astype(int).values

        if len(valid_cols) == 0 or len(np.unique(y_train)) < 2:
            probs = np.full(len(y_test), np.mean(y_train))
        else:
            X_train = train_slice[valid_cols].values.astype(float)
            X_test = test_slice[valid_cols].values.astype(float)
            mu_X = np.nanmean(X_train, axis=0)
            std_X = np.nanstd(X_train, axis=0)
            std_X[std_X < 1e-12] = 1.0
            X_tr_std = np.nan_to_num((X_train - mu_X) / std_X, nan=0.0)
            X_te_std = np.nan_to_num((X_test - mu_X) / std_X, nan=0.0)

            clf = LogisticRegression(C=0.5, max_iter=500)
            clf.fit(X_tr_std, y_train)
            probs = clf.predict_proba(X_te_std)[:, 1]

        for d, yt, pr in zip(test_slice.index, y_test, probs):
            records.append({
                "date": d,
                "model": model_name,
                "actual_dir": int(yt),
                "pred_prob": float(pr),
                "pred_dir": int(pr >= 0.5),
            })

    return pd.DataFrame(records).set_index("date")


# =============================================================================
# GARCH(1,1) AND GARCH-X(1,1) VOLATILITY SPILLOVER MODELS (SECTION 6)
# =============================================================================

def _fit_garch_x_mle(eps: np.ndarray, X_exog: np.ndarray | None = None):
    """
    Fits GARCH(1,1) or GARCH-X(1,1) by Gaussian quasi-maximum likelihood:
      sigma_t^2 = omega + alpha * eps_{t-1}^2 + beta * sigma_{t-1}^2 + sum_k gamma_k * X_{k, t-1}
    Returns (params, sigma2_path).
    """
    n = len(eps)
    var_init = max(float(np.var(eps)), 1e-8)
    k = 0 if X_exog is None else X_exog.shape[1]

    eps2 = eps ** 2
    eps2_lag = np.empty(n)
    eps2_lag[0] = var_init
    eps2_lag[1:] = eps2[:-1]

    def _sigma2_recursion(params):
        omega, alpha, beta = params[0], params[1], params[2]
        drive = omega + alpha * eps2_lag
        if k > 0:
            drive = drive + X_exog @ params[3:]
        # Solve s2[t] - beta * s2[t-1] = drive[t] via C-speed IIR filter
        zi = np.array([var_init * beta])
        s2, _ = signal.lfilter([1.0], [1.0, -beta], drive, zi=zi)
        s2[0] = var_init
        return np.maximum(s2, 1e-10)

    def _neg_loglik(params):
        omega, alpha, beta = params[0], params[1], params[2]
        if omega <= 1e-12 or alpha < 0 or beta < 0 or (alpha + beta) >= 0.995:
            return 1e12
        s2 = _sigma2_recursion(params)
        return 0.5 * float(np.sum(np.log(s2) + (eps ** 2) / s2))

    x0 = np.array([var_init * 0.05, 0.08, 0.88] + [0.0] * k)
    bounds = [(1e-10, var_init * 2.0), (0.0, 0.5), (0.0, 0.98)] + [(0.0, var_init * 5.0)] * k
    res = optimize.minimize(_neg_loglik, x0, method="L-BFGS-B", bounds=bounds)
    params = res.x
    return params, _sigma2_recursion(params)


def run_walk_forward_garch_x(df: pd.DataFrame, train_years: int = 5, step_days: int = 63) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Walk-forward comparison of baseline GARCH(1,1) vs GARCH-X(1,1) with exogenous global shocks:
      - VIX positive innovation: max(Delta VIX, 0)
      - |Brent return|
      - |S&P 500 futures return|
    Evaluated against daily Parkinson realized volatility (target_realized_vol_daily).
    """
    exog_cols = ["feat_us_vix_change_1d", "feat_com_brent_ret_1d", "feat_fut_sp500_ret_1d"]
    needed = ["target_cc_ret", "target_realized_vol_daily"] + [c for c in exog_cols if c in df.columns]
    work = df[needed].dropna().copy()

    # Scale returns to percentage points for numerical stability in GARCH MLE
    ret_pct = work["target_cc_ret"].values * 100.0
    rv_pct = work["target_realized_vol_daily"].values * 100.0

    # Non-negative exogenous shock magnitudes (frozen at pre-open cutoff t)
    X_raw = np.column_stack([
        np.maximum(work["feat_us_vix_change_1d"].values, 0.0),
        np.abs(work["feat_com_brent_ret_1d"].values) * 100.0,
        np.abs(work["feat_fut_sp500_ret_1d"].values) * 100.0,
    ])

    min_train = int(train_years * ANNUALIZATION_FACTOR)
    records = []

    for start_idx in range(min_train, len(work), step_days):
        end_idx = min(start_idx + step_days, len(work))
        train_start = start_idx - min_train

        r_tr = ret_pct[train_start:start_idx]
        mu_tr = np.mean(r_tr)
        eps_tr = r_tr - mu_tr

        # Normalize exogenous shocks using training std only
        X_tr = X_raw[train_start:start_idx]
        x_scale = np.std(X_tr, axis=0)
        x_scale[x_scale < 1e-8] = 1.0
        X_tr_s = X_tr / x_scale
        X_te_s = X_raw[start_idx:end_idx] / x_scale

        # Fit GARCH(1,1) and GARCH-X(1,1)
        p_garch, s2_garch_tr = _fit_garch_x_mle(eps_tr, None)
        p_garchx, s2_garchx_tr = _fit_garch_x_mle(eps_tr, X_tr_s)

        # Roll forward one-step-ahead variance forecasts across test block
        last_s2_g = s2_garch_tr[-1]
        last_s2_gx = s2_garchx_tr[-1]
        last_eps = eps_tr[-1]

        for j in range(end_idx - start_idx):
            idx_global = start_idx + j
            s2_g = max(p_garch[0] + p_garch[1] * (last_eps ** 2) + p_garch[2] * last_s2_g, 1e-10)
            s2_gx = max(
                p_garchx[0]
                + p_garchx[1] * (last_eps ** 2)
                + p_garchx[2] * last_s2_gx
                + float(np.dot(p_garchx[3:], X_te_s[j])),
                1e-10,
            )
            records.append({
                "date": work.index[idx_global],
                "actual_rv_daily": rv_pct[idx_global] / 100.0,
                "pred_garch_vol": np.sqrt(s2_g) / 100.0,
                "pred_garchx_vol": np.sqrt(s2_gx) / 100.0,
            })
            last_eps = ret_pct[idx_global] - mu_tr
            last_s2_g = s2_g
            last_s2_gx = s2_gx

    vol_df = pd.DataFrame(records).set_index("date")

    # Metrics: RMSE, MAE, QLIKE, R^2, DM test
    y_true = vol_df["actual_rv_daily"].values
    p_g = vol_df["pred_garch_vol"].values
    p_gx = vol_df["pred_garchx_vol"].values

    def _qlike(y_vol, f_vol):
        y2 = np.maximum(y_vol ** 2, 1e-10)
        f2 = np.maximum(f_vol ** 2, 1e-10)
        return float(np.mean(y2 / f2 - np.log(y2 / f2) - 1.0))

    dm_stat, dm_p = diebold_mariano_test(y_true, p_g, p_gx)
    summary = pd.DataFrame([
        {
            "model": "GARCH(1,1) Baseline",
            "rmse_vol_pct": round(np.sqrt(mean_squared_error(y_true, p_g)) * 100, 4),
            "mae_vol_pct": round(mean_absolute_error(y_true, p_g) * 100, 4),
            "qlike": round(_qlike(y_true, p_g), 4),
            "corr_with_rv": round(float(np.corrcoef(y_true, p_g)[0, 1]), 4),
            "dm_vs_garch_stat": 0.0,
            "dm_vs_garch_pval": 1.0,
        },
        {
            "model": "GARCH-X(1,1) Global Spillovers",
            "rmse_vol_pct": round(np.sqrt(mean_squared_error(y_true, p_gx)) * 100, 4),
            "mae_vol_pct": round(mean_absolute_error(y_true, p_gx) * 100, 4),
            "qlike": round(_qlike(y_true, p_gx), 4),
            "corr_with_rv": round(float(np.corrcoef(y_true, p_gx)[0, 1]), 4),
            "dm_vs_garch_stat": round(dm_stat, 3) if not np.isnan(dm_stat) else np.nan,
            "dm_vs_garch_pval": round(dm_p, 4) if not np.isnan(dm_p) else np.nan,
        },
    ])
    return vol_df, summary


# =============================================================================
# BACKTEST EVALUATION (SECTION 7)
# =============================================================================

def evaluate_backtest_strategy(pred_df: pd.DataFrame, cost_bps: float = 5.0, threshold_sigma: float = 0.25):
    """
    Applies strictly point-in-time position rules (+1, 0, -1) using training-window
    prediction dispersion (zero look-ahead), deducts tiered costs, and computes
    aligned cumulative benchmark.
    """
    df = pred_df.copy()
    sig_thresh = df["train_pred_std"] * threshold_sigma

    df["position"] = 0
    df.loc[df["predicted"] > sig_thresh, "position"] = 1
    df.loc[df["predicted"] < -sig_thresh, "position"] = -1

    df["turnover"] = (df["position"] - df["position"].shift(1).fillna(0)).abs()
    cost_decimal = cost_bps / 10000.0
    df["cost"] = df["turnover"] * cost_decimal

    df["gross_ret"] = df["position"] * df["actual"]
    df["net_ret"] = df["gross_ret"] - df["cost"]
    df["cum_net"] = (1.0 + df["net_ret"]).cumprod()
    df["cum_benchmark"] = (1.0 + df["actual"]).cumprod()

    ann_ret = df["net_ret"].mean() * ANNUALIZATION_FACTOR
    ann_vol = df["net_ret"].std(ddof=1) * np.sqrt(ANNUALIZATION_FACTOR)
    sharpe = (ann_ret / ann_vol) if ann_vol > 1e-12 else 0.0

    peak = df["cum_net"].cummax()
    max_dd = ((df["cum_net"] - peak) / peak).min()

    mae = mean_absolute_error(df["actual"], df["predicted"])
    rmse = np.sqrt(mean_squared_error(df["actual"], df["predicted"]))
    hit_rate = accuracy_score(df["actual"] >= 0, df["predicted"] >= 0)
    pt_stat, pt_pval, _ = pesaran_timmermann_test(df["actual"].values, df["predicted"].values)

    return {
        "annualized_net_return": ann_ret,
        "annualized_net_volatility": ann_vol,
        "sharpe_ratio": sharpe,
        "max_drawdown": max_dd,
        "total_turnover": df["turnover"].sum(),
        "total_costs_bps": df["cost"].sum() * 10000,
        "mae": mae,
        "rmse": rmse,
        "hit_rate": hit_rate,
        "pt_stat": pt_stat,
        "pt_pval": pt_pval,
        "obs_count": len(df),
        "series": df,
    }


def run_full_suite(base_dir: Path, primary_target: str = "target_basket_gap_ret"):
    logger.info("Initializing Phase 5, 6, 7 & 8 Modeling & Backtesting Suite (Strict <= 08:45 CET)...")
    model_dir, bt_dir = setup_directories(base_dir)

    df = load_feature_matrix(base_dir)
    if primary_target not in df.columns:
        primary_target = "target_gap_ret"
    feature_subsets = get_feature_subsets(strict_cutoff=True)

    logger.info(f"Loaded Feature Matrix: {df.shape[0]} rows x {df.shape[1]} columns")
    for name, feats in feature_subsets.items():
        matched = [c for c in feats if c in df.columns]
        logger.info(f"  {name}: {len(matched)}/{len(feats)} features matched")

    # -------------------------------------------------------------------------
    # 1. Primary Target (target_gap_ret): Rolling 5Y & Expanding Walk-Forward
    # -------------------------------------------------------------------------
    summary_rows = []
    all_predictions = []
    rolling_preds_by_model = {}

    for window_mode, is_rolling in [("rolling_5y", True), ("expanding", False)]:
        logger.info(f"=== Running {window_mode} walk-forward on {primary_target} ===")
        for name, feats in feature_subsets.items():
            preds = run_walk_forward_ridge(
                df=df,
                features=feats,
                target_col=primary_target,
                model_name=name,
                train_years=5,
                rolling=is_rolling,
                step_days=21,
            )
            all_predictions.append(preds)
            if is_rolling:
                rolling_preds_by_model[name] = preds

            for cost in [0.0, 2.0, 5.0, 10.0]:
                ev = evaluate_backtest_strategy(preds, cost_bps=cost)
                summary_rows.append({
                    "window": window_mode,
                    "target": primary_target,
                    "model": name,
                    "cost_bps": cost,
                    "sharpe_ratio": round(ev["sharpe_ratio"], 3),
                    "ann_return": round(ev["annualized_net_return"] * 100, 2),
                    "ann_vol": round(ev["annualized_net_volatility"] * 100, 2),
                    "max_drawdown": round(ev["max_drawdown"] * 100, 2),
                    "hit_rate": round(ev["hit_rate"] * 100, 2),
                    "pt_pval": round(ev["pt_pval"], 4) if not np.isnan(ev["pt_pval"]) else np.nan,
                    "mae": round(ev["mae"] * 100, 4),
                    "rmse": round(ev["rmse"] * 100, 4),
                    "turnover": round(ev["total_turnover"], 1),
                })

    summary_df = pd.DataFrame(summary_rows)
    summary_csv = bt_dir / "walk_forward_model_ladder_summary.csv"
    summary_df.to_csv(summary_csv, index=False)
    logger.info(f"Saved M0-M5 ladder summary (rolling & expanding) -> {summary_csv}")

    comb_preds = pd.concat(all_predictions)
    preds_pq = model_dir / "walk_forward_predictions.parquet"
    comb_preds.to_parquet(preds_pq)
    logger.info(f"Saved consolidated walk-forward predictions -> {preds_pq}")

    # -------------------------------------------------------------------------
    # 2. Multi-Target Evaluation (Constituent Basket vs Yahoo OBX.OL Efficiency)
    # -------------------------------------------------------------------------
    multi_target_rows = []
    eval_targets = [
        t for t in [
            "target_basket_gap_ret",
            "target_basket_intraday_ret",
            "target_basket_cc_ret",
            "target_gap_ret",
            "target_intraday_ret",
            "target_cc_ret",
        ]
        if t in df.columns
    ]
    for t_col in eval_targets:
        for name in ["M0_Naive", "M2_Plus_US", "M4_Plus_Overnight", "M5_Full_Interactions"]:
            preds_t = (
                rolling_preds_by_model[name]
                if t_col == primary_target
                else run_walk_forward_ridge(df, feature_subsets[name], t_col, name, train_years=5, rolling=True)
            )
            ev = evaluate_backtest_strategy(preds_t, cost_bps=5.0)
            corr_oos = float(np.corrcoef(preds_t["actual"], preds_t["predicted"])[0, 1]) if preds_t["predicted"].std() > 0 else 0.0
            multi_target_rows.append({
                "target": t_col,
                "model": name,
                "oos_corr": round(corr_oos, 4),
                "sharpe_5bps": round(ev["sharpe_ratio"], 3),
                "ann_return_5bps": round(ev["annualized_net_return"] * 100, 2),
                "hit_rate": round(ev["hit_rate"] * 100, 2),
                "rmse_pct": round(ev["rmse"] * 100, 4),
            })
    mt_df = pd.DataFrame(multi_target_rows)
    mt_csv = bt_dir / "multi_target_efficiency_summary.csv"
    mt_df.to_csv(mt_csv, index=False)
    logger.info(f"Saved multi-target efficiency comparison -> {mt_csv}")

    # -------------------------------------------------------------------------
    # 3. Binary Gap Direction Classifier (Logistic Regression Walk-Forward)
    # -------------------------------------------------------------------------
    dir_target = "target_basket_gap_dir" if "target_basket_gap_dir" in df.columns else "target_gap_dir"
    logger.info(f"Running Logistic Regression walk-forward classifier on {dir_target}...")
    clf_rows = []
    for name in ["M1_OBX_Only", "M2_Plus_US", "M3_Plus_Asia", "M4_Plus_Overnight", "M5_Full_Interactions"]:
        clf_df = run_walk_forward_logistic(df, feature_subsets[name], dir_target, name, train_years=5, rolling=True)
        acc = accuracy_score(clf_df["actual_dir"], clf_df["pred_dir"])
        auc = roc_auc_score(clf_df["actual_dir"], clf_df["pred_prob"])
        pt_stat, pt_p, _ = pesaran_timmermann_test(clf_df["actual_dir"].values - 0.5, clf_df["pred_prob"].values - 0.5)
        clf_rows.append({
            "model": name,
            "accuracy_pct": round(acc * 100, 2),
            "roc_auc": round(auc, 4),
            "pt_stat": round(pt_stat, 3) if not np.isnan(pt_stat) else np.nan,
            "pt_pval": round(pt_p, 4) if not np.isnan(pt_p) else np.nan,
        })
    clf_summary = pd.DataFrame(clf_rows)
    clf_csv = model_dir / "logistic_direction_summary.csv"
    clf_summary.to_csv(clf_csv, index=False)
    logger.info(f"Saved Logistic Direction Classifier summary -> {clf_csv}")

    # -------------------------------------------------------------------------
    # 4. GARCH(1,1) vs GARCH-X(1,1) Volatility Spillover Model
    # -------------------------------------------------------------------------
    logger.info("Running walk-forward GARCH(1,1) vs GARCH-X(1,1) volatility spillover models...")
    vol_preds, vol_summary = run_walk_forward_garch_x(df, train_years=5, step_days=63)
    vol_preds.to_parquet(model_dir / "garch_x_volatility_predictions.parquet")
    vol_summary.to_csv(bt_dir / "garch_x_volatility_summary.csv", index=False)
    logger.info(f"Saved GARCH-X volatility results -> {bt_dir / 'garch_x_volatility_summary.csv'}")

    # -------------------------------------------------------------------------
    # 5. Formal A/B Hypothesis Testing (DM + Jobson-Korkie Memmel + PT)
    # -------------------------------------------------------------------------
    m0 = rolling_preds_by_model["M0_Naive"]
    m2 = rolling_preds_by_model["M2_Plus_US"]
    m3 = rolling_preds_by_model["M3_Plus_Asia"]
    m4 = rolling_preds_by_model["M4_Plus_Overnight"]
    m5 = rolling_preds_by_model["M5_Full_Interactions"]

    ev_m2 = evaluate_backtest_strategy(m2, cost_bps=5.0)["series"]
    ev_m4 = evaluate_backtest_strategy(m4, cost_bps=5.0)["series"]
    ev_m5 = evaluate_backtest_strategy(m5, cost_bps=5.0)["series"]

    ab_tests = []
    for label, base_df, chal_df in [
        ("M5 (Full) vs. M0 (Naive Baseline)", m0, m5),
        ("M2 (US Session) vs. M0 (Naive Baseline)", m0, m2),
        ("M3 (Plus Asia) vs. M2 (US Only)", m2, m3),
        ("M4 (Plus Overnight) vs. M2 (US Only)", m2, m4),
        ("M5 (Full) vs. M2 (US Only)", m2, m5),
    ]:
        dm_stat, dm_p = diebold_mariano_test(chal_df["actual"].values, base_df["predicted"].values, chal_df["predicted"].values)
        ab_tests.append({
            "comparison": label,
            "test": "Diebold-Mariano (Newey-West HAC)",
            "stat": round(dm_stat, 3) if not np.isnan(dm_stat) else np.nan,
            "p_value": round(dm_p, 4) if not np.isnan(dm_p) else np.nan,
            "statistically_significant_5pct": "YES" if (not np.isnan(dm_p) and dm_p < 0.05) else "NO",
        })

    for label, r_a, r_b in [
        ("M5 (5bps Net) vs. Passive Gap Benchmark", ev_m5["net_ret"].values, ev_m5["actual"].values),
        ("M2 (5bps Net) vs. Passive Gap Benchmark", ev_m2["net_ret"].values, ev_m2["actual"].values),
        ("M5 (5bps Net) vs. M2 (5bps Net)", ev_m5["net_ret"].values, ev_m2["net_ret"].values),
        ("M4 (5bps Net) vs. M2 (5bps Net)", ev_m4["net_ret"].values, ev_m2["net_ret"].values),
    ]:
        jk_z, jk_p, sr_a, sr_b = jobson_korkie_memmel_test(r_a, r_b)
        ab_tests.append({
            "comparison": f"{label} (SR {sr_a:.2f} vs {sr_b:.2f})",
            "test": "Jobson-Korkie & Memmel Sharpe Test",
            "stat": round(jk_z, 3) if not np.isnan(jk_z) else np.nan,
            "p_value": round(jk_p, 4) if not np.isnan(jk_p) else np.nan,
            "statistically_significant_5pct": "YES" if (not np.isnan(jk_p) and jk_p < 0.05) else "NO",
        })

    ab_df = pd.DataFrame(ab_tests)
    ab_csv = bt_dir / "hypothesis_testing_ab_results.csv"
    ab_df.to_csv(ab_csv, index=False)
    logger.info(f"Saved A/B hypothesis test results -> {ab_csv}")

    # Feature Ablation (respecting strict Nikkei naming)
    logger.info("Executing Feature Block Ablation...")
    m5_feats = feature_subsets["M5_Full_Interactions"]
    ablation_sets = {
        "Full Model (M5 Strict <=08:45 CET)": m5_feats,
        "Ablation: Drop Asia Block (Nikkei)": [f for f in m5_feats if not f.startswith("feat_asia_") and "nikkei" not in f and "asia" not in f],
        "Ablation: Drop Overnight Block (Brent/FX/Futures)": [
            f for f in m5_feats if not (f.startswith("feat_com_") or f.startswith("feat_fx_") or f.startswith("feat_fut_") or "brent" in f or "nok" in f)
        ],
        "Ablation: Drop US Session Block": [f for f in m5_feats if not (f.startswith("feat_us_") or f.startswith("feat_macro_"))],
        "Ablation: Drop Interactions & Regimes": feature_subsets["M4_Plus_Overnight"],
    }

    ablation_rows = []
    full_sharpe = None
    for abl_name, abl_feats in ablation_sets.items():
        abl_preds = run_walk_forward_ridge(df, abl_feats, primary_target, abl_name, train_years=5, rolling=True)
        ev_abl = evaluate_backtest_strategy(abl_preds, cost_bps=5.0)
        if full_sharpe is None:
            full_sharpe = ev_abl["sharpe_ratio"]
        ablation_rows.append({
            "configuration": abl_name,
            "feature_count": len([c for c in abl_feats if c in df.columns]),
            "sharpe_ratio_5bps": round(ev_abl["sharpe_ratio"], 3),
            "delta_sharpe_vs_m5": round(ev_abl["sharpe_ratio"] - full_sharpe, 3),
            "ann_net_return": round(ev_abl["annualized_net_return"] * 100, 2),
            "hit_rate": round(ev_abl["hit_rate"] * 100, 2),
            "rmse": round(ev_abl["rmse"] * 100, 4),
        })

    ablation_df = pd.DataFrame(ablation_rows)
    ablation_csv = bt_dir / "feature_block_ablation_results.csv"
    ablation_df.to_csv(ablation_csv, index=False)
    logger.info(f"Saved feature ablation results -> {ablation_csv}")
    logger.info("✅ Phase 5, 6, 7 & 8 Batch Modeling & Backtesting Complete!")


if __name__ == "__main__":
    target_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("G:/My Drive/OBX Global Market Spillovers Research")
    if not target_path.exists():
        target_path = Path(".")
    run_full_suite(target_path)
