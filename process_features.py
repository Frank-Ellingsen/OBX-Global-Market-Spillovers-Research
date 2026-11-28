#!/usr/bin/env python3
"""
OBX Global Market Spillovers Research
Phase 2 & 3: Market Processing, Global Factor Alignment, and Feature Engineering
Layers:
  - Layer 3: Processed Market Layer (03_processed_market/)
  - Layer 4: Global-Factor Layer (04_global_factors/)
  - Layer 5: Daily Feature Matrix Layer (05_features/)

Enforces:
  - Exact information-chronology pre-open cutoff (08:45 CET / 07:45 UTC standard)
  - Target variables: Opening gap, Intraday return, Close-to-close return, Realized vol, Direction
  - Lagged OBX market metrics (returns, rolling 20d/60d vol, ranges, drawdowns)
  - Completed US session factors (S&P 500, Nasdaq, Small-Cap, VIX, US 10Y/2Y Treasury shifts)
  - Asian confirmation/reversal signals (Nikkei 225, Hang Seng, Shanghai Composite, composite breadth/dispersion)
  - Overnight exogenous commodities & FX (Brent, WTI, Gold, USD/NOK, EUR/NOK, US Futures)
  - Engineered interaction terms (US-Asia same-sign, confirmation strength, reversal flag, spread)
  - Calendar & holiday indicators, audit staleness metrics
"""

import sys
import logging
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("Phase2_3_FeatureEngineering")

ANNUALIZATION_FACTOR = 252

# Mapping from ingest_market_data.py factor files -> (canonical ticker suffix, exchange timezone)
FACTOR_FILE_SPECS = {
    "factor_SP500":            ("^GSPC",     "America/New_York"),
    "factor_NASDAQ":           ("^IXIC",     "America/New_York"),
    "factor_US_SMALLCAP":      ("^RUT",      "America/New_York"),
    "factor_VIX":              ("^VIX",      "America/Chicago"),
    "factor_US_10Y_YIELD_TNX": ("^TNX",      "America/Chicago"),
    "factor_NIKKEI225":        ("^N225",     "Asia/Tokyo"),
    "factor_HANGSENG":         ("^HSI",      "Asia/Hong_Kong"),
    "factor_SHANGHAI_COMP":    ("000001.SS", "Asia/Shanghai"),
    "factor_BRENT_CRUDE":      ("BZ=F",      "America/New_York"),
    "factor_WTI_CRUDE":        ("CL=F",      "America/New_York"),
    "factor_GOLD":             ("GC=F",      "America/New_York"),
    "factor_SP500_FUTURES":    ("ES=F",      "America/New_York"),
    "factor_NASDAQ_FUTURES":   ("NQ=F",      "America/New_York"),
    "factor_USDNOK":           ("USDNOK=X",  "UTC"),
    "factor_EURNOK":           ("EURNOK=X",  "UTC"),
    "factor_EURUSD":           ("EURUSD=X",  "UTC"),
}


def setup_directories(base_dir: Path):
    dirs = [
        base_dir / "03_processed_market",
        base_dir / "04_global_factors",
        base_dir / "05_features",
    ]
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
    return {
        "processed": base_dir / "03_processed_market",
        "global_factors": base_dir / "04_global_factors",
        "features": base_dir / "05_features",
        "raw_oslo": base_dir / "02_raw" / "oslo",
        "raw_global": base_dir / "02_raw" / "global",
        "raw_macro": base_dir / "02_raw" / "macro",
    }


def _normalize_trading_date_index(df: pd.DataFrame, exchange_tz: str = "UTC") -> pd.DataFrame:
    """
    Converts a UTC-stored exchange timestamp back to its exchange-local calendar date
    (then stores as UTC midnight) so positive-UTC exchanges (Oslo, Tokyo, HK, Shanghai)
    are not shifted back by 1 trading day.
    """
    idx = df.index
    if not isinstance(idx, pd.DatetimeIndex):
        idx = pd.to_datetime(idx, utc=True)
    elif idx.tz is None:
        idx = idx.tz_localize("UTC")
    else:
        idx = idx.tz_convert("UTC")

    local_dates = idx.tz_convert(exchange_tz).tz_localize(None).normalize()
    df = df.copy()
    df.index = local_dates.tz_localize("UTC")
    df.index.name = "date_utc"
    return df[~df.index.duplicated(keep="last")].sort_index()


def load_parquet_or_csv(directory: Path, base_name: str, exchange_tz: str = "UTC") -> pd.DataFrame:
    pq_path = directory / f"{base_name}.parquet"
    csv_path = directory / f"{base_name}.csv"
    if pq_path.exists():
        df = pd.read_parquet(pq_path)
    elif csv_path.exists():
        df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    else:
        raise FileNotFoundError(f"Neither {pq_path} nor {csv_path} found.")

    return _normalize_trading_date_index(df, exchange_tz=exchange_tz)


def load_first_available(directory: Path, base_names: list[str], exchange_tz: str = "UTC") -> pd.DataFrame:
    for name in base_names:
        if (directory / f"{name}.parquet").exists() or (directory / f"{name}.csv").exists():
            return load_parquet_or_csv(directory, name, exchange_tz=exchange_tz)
    expected = ", ".join(f"{directory / n}.(parquet|csv)" for n in base_names)
    raise FileNotFoundError(f"None of the expected files were found: {expected}")


def load_global_factors_table(raw_global_dir: Path) -> pd.DataFrame:
    """
    Loads either a pre-merged global_factors_daily.(parquet|csv) or assembles it
    from the individual factor_*.parquet files written by ingest_market_data.py.
    """
    if (raw_global_dir / "global_factors_daily.parquet").exists() or (raw_global_dir / "global_factors_daily.csv").exists():
        return load_parquet_or_csv(raw_global_dir, "global_factors_daily", exchange_tz="UTC")

    series_dict = {}
    for base_name, (ticker_suffix, tz) in FACTOR_FILE_SPECS.items():
        if (raw_global_dir / f"{base_name}.parquet").exists() or (raw_global_dir / f"{base_name}.csv").exists():
            df_f = load_parquet_or_csv(raw_global_dir, base_name, exchange_tz=tz)
            if "Close" in df_f.columns:
                series_dict[f"Close_{ticker_suffix}"] = df_f["Close"]
            if "Open" in df_f.columns and ticker_suffix == "^GSPC":
                series_dict[f"Open_{ticker_suffix}"] = df_f["Open"]
        else:
            logger.warning(f"Missing global factor file: {raw_global_dir / base_name}.parquet")

    if not series_dict:
        raise FileNotFoundError(
            f"No global factor files found in {raw_global_dir}. "
            "Run ingest_market_data.py first."
        )

    combined = pd.DataFrame(series_dict).sort_index()
    return combined


def load_macro_table(raw_macro_dir: Path, raw_global_dir: Path) -> pd.DataFrame | None:
    """
    Loads FRED macro data from either 02_raw/global/macro_fred_daily.parquet
    (produced by ingest_market_data.py) or 02_raw/macro/us_macro_daily.parquet.
    """
    df = None
    if (raw_global_dir / "macro_fred_daily.parquet").exists() or (raw_global_dir / "macro_fred_daily.csv").exists():
        df = load_parquet_or_csv(raw_global_dir, "macro_fred_daily", exchange_tz="UTC")
    elif (raw_macro_dir / "us_macro_daily.parquet").exists() or (raw_macro_dir / "us_macro_daily.csv").exists():
        df = load_parquet_or_csv(raw_macro_dir, "us_macro_daily", exchange_tz="UTC")

    if df is None:
        return None

    rename_map = {
        "US_10Y_TREASURY": "DGS10",
        "US_2Y_TREASURY": "DGS2",
        "FED_FUNDS_EFF": "DFF",
    }
    return df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})


def build_constituent_basket_features(raw_oslo_dir: Path, oslo_dates: pd.DatetimeIndex) -> pd.DataFrame:
    """
    Constructs an equal-weight 25-constituent OBX basket from 02_raw/oslo/equity_*.parquet.
    Unlike Yahoo Finance's OBX.OL index (whose Open frequently prints stale near Prev Close),
    individual constituent Opens reflect true Oslo Børs 09:00 opening auction prices.
    Also computes lagged constituent breadth and aggregate Oslo volume ratio.
    """
    eq_files = sorted(raw_oslo_dir.glob("equity_*.parquet"))
    if not eq_files:
        logger.warning("No equity_*.parquet files found in 02_raw/oslo; skipping constituent basket.")
        return pd.DataFrame(index=oslo_dates)

    gap_dict, intra_dict, cc_dict, vol_dict = {}, {}, {}, {}
    for fpath in eq_files:
        eq = load_parquet_or_csv(raw_oslo_dir, fpath.stem, exchange_tz="Europe/Oslo")
        if not {"Open", "Close", "Volume"}.issubset(eq.columns):
            continue
        op = eq["Open"].replace(0, np.nan)
        cl = eq["Close"].replace(0, np.nan)
        prev_cl = cl.shift(1)
        gap_dict[fpath.stem] = np.log(op / prev_cl)
        intra_dict[fpath.stem] = np.log(cl / op)
        cc_dict[fpath.stem] = np.log(cl / prev_cl)
        vol_dict[fpath.stem] = eq["Volume"].fillna(0.0)

    gap_df = pd.DataFrame(gap_dict).reindex(oslo_dates)
    intra_df = pd.DataFrame(intra_dict).reindex(oslo_dates)
    cc_df = pd.DataFrame(cc_dict).reindex(oslo_dates)
    vol_sum = pd.DataFrame(vol_dict).reindex(oslo_dates).sum(axis=1)

    out = pd.DataFrame(index=oslo_dates)
    out["target_basket_gap_ret"] = gap_df.mean(axis=1)
    out["target_basket_intraday_ret"] = intra_df.mean(axis=1)
    out["target_basket_cc_ret"] = cc_df.mean(axis=1)
    out["target_basket_gap_dir"] = (out["target_basket_gap_ret"] > 0).astype(int)

    # Lagged domestic state (strictly t-1)
    out["feat_obx_lag_constituent_breadth"] = (cc_df > 0).mean(axis=1).shift(1)
    vol_mean_20d = vol_sum.shift(1).rolling(20).mean().replace(0, np.nan)
    out["feat_obx_lag_basket_vol_ratio_20d"] = vol_sum.shift(1) / vol_mean_20d
    logger.info(f"Built 25-constituent OBX basket from {len(eq_files)} equities (gap std={out['target_basket_gap_ret'].std()*100:.3f}%).")
    return out


def process_obx_targets_and_market(raw_oslo_dir: Path, out_processed_dir: Path) -> pd.DataFrame:
    """
    Computes OBX returns, realized volatility, and the 5 key prediction targets:
      1. target_gap_ret / target_basket_gap_ret: ln(Open_t / Close_{t-1})
      2. target_intraday_ret / target_basket_intraday_ret: ln(Close_t / Open_t)
      3. target_cc_ret / target_basket_cc_ret: ln(Close_t / Close_{t-1})
      4. target_realized_vol_daily & target_realized_vol_20d: Parkinson volatility
      5. target_gap_dir / target_basket_gap_dir: 1 if gap > 0 else 0
    """
    logger.info("Computing OBX returns, targets, and market dynamics...")
    obx_raw = load_first_available(raw_oslo_dir, ["index_OBX", "obx_index_daily"], exchange_tz="Europe/Oslo")
    
    df = obx_raw.copy()
    close = df["Close"]
    open_p = df["Open"]
    high = df["High"]
    low = df["Low"]
    volume = df["Volume"]
    
    # Core return definitions
    prev_close = close.shift(1)
    
    # Prediction Targets (strict > 0 avoids classifying exact-zero stale prints as positive)
    target_gap_ret = np.log(open_p / prev_close)
    target_intraday_ret = np.log(close / open_p)
    target_cc_ret = np.log(close / prev_close)
    target_gap_dir = (target_gap_ret > 0).astype(int)
    
    # Realized Volatility: Parkinson High-Low volatility measure + rolling Close-to-Close
    # Parkinson volatility: sqrt( (1 / (4 * ln(2))) * ln(H/L)^2 )
    parkinson_daily = np.sqrt((1.0 / (4.0 * np.log(2.0))) * (np.log(high / low.replace(0, np.nan)) ** 2))
    target_realized_vol_20d = parkinson_daily.rolling(20).mean() * np.sqrt(ANNUALIZATION_FACTOR)
    
    # Historical / Lagged Market Features (Strictly at t-1)
    lag_cc_ret_1d = target_cc_ret.shift(1)
    lag_cc_ret_5d = np.log(close.shift(1) / close.shift(6))
    lag_intraday_ret_1d = target_intraday_ret.shift(1)
    lag_gap_ret_1d = target_gap_ret.shift(1)
    
    lag_vol_20d = target_realized_vol_20d.shift(1)
    lag_vol_60d = parkinson_daily.rolling(60).mean().shift(1) * np.sqrt(ANNUALIZATION_FACTOR)
    
    # Drawdown and peak tracking at t-1
    roll_peak = close.shift(1).cummax()
    lag_drawdown = (close.shift(1) - roll_peak) / roll_peak
    lag_high_low_range = np.log(high / low.replace(0, np.nan)).shift(1)
    
    # Volume dynamics at t-1 (guard against zero index volume)
    vol_mean_20d = volume.shift(1).rolling(20).mean().replace(0, np.nan)
    lag_vol_ratio_20d = volume.shift(1) / vol_mean_20d
    
    processed = pd.DataFrame(index=df.index)
    
    # Targets
    processed["target_gap_ret"] = target_gap_ret
    processed["target_intraday_ret"] = target_intraday_ret
    processed["target_cc_ret"] = target_cc_ret
    processed["target_gap_dir"] = target_gap_dir
    processed["target_realized_vol_daily"] = parkinson_daily
    processed["target_realized_vol_20d"] = target_realized_vol_20d
    
    # Features (Lagged OBX)
    processed["feat_obx_lag_cc_ret_1d"] = lag_cc_ret_1d
    processed["feat_obx_lag_cc_ret_5d"] = lag_cc_ret_5d
    processed["feat_obx_lag_intraday_ret_1d"] = lag_intraday_ret_1d
    processed["feat_obx_lag_gap_ret_1d"] = lag_gap_ret_1d
    processed["feat_obx_lag_vol_20d"] = lag_vol_20d
    processed["feat_obx_lag_vol_60d"] = lag_vol_60d
    processed["feat_obx_lag_drawdown"] = lag_drawdown
    processed["feat_obx_lag_high_low_range"] = lag_high_low_range
    processed["feat_obx_lag_volume_ratio_20d"] = lag_vol_ratio_20d

    # Merge 25-constituent OBX basket targets, breadth, and aggregate volume
    basket_df = build_constituent_basket_features(raw_oslo_dir, df.index)
    if not basket_df.empty:
        processed = pd.concat([processed, basket_df], axis=1)
    
    # Save to Layer 3
    processed.to_parquet(out_processed_dir / "obx_processed_targets_and_features.parquet")
    processed.to_csv(out_processed_dir / "obx_processed_targets_and_features.csv")
    logger.info(f"Saved Layer 3 OBX processed dataset ({len(processed)} rows).")
    return processed


def process_global_factors(raw_global_dir: Path, raw_macro_dir: Path, out_global_dir: Path, oslo_dates: pd.DatetimeIndex) -> pd.DataFrame:
    """
    Standardizes global factors across US, Asia, Overnight Commodities/FX, and Macro,
    aligned to Oslo trading day t.
    """
    logger.info("Aligning global factor layer...")
    global_df = load_global_factors_table(raw_global_dir)
    macro_df = load_macro_table(raw_macro_dir, raw_global_dir)
    
    # Reindex/Forward-fill across weekday trading dates so shift(1) never lands on a weekend
    all_dates = global_df.index.union(oslo_dates).sort_values()
    all_dates = all_dates[all_dates.dayofweek < 5]

    # Capture raw availability BEFORE forward-filling for holiday masking & staleness audit
    raw_aligned = global_df.reindex(all_dates)
    us_missing_prior = raw_aligned["Close_^GSPC"].isna().shift(1).fillna(False)
    asia_missing_same = raw_aligned["Close_^N225"].isna()

    def _staleness_days(series: pd.Series, shift_n: int = 0) -> pd.Series:
        obs_dates = pd.Series(series.index.where(series.notna()), index=series.index).ffill()
        if shift_n > 0:
            obs_dates = obs_dates.shift(shift_n)
        return (series.index.to_series() - obs_dates).dt.days

    us_staleness = _staleness_days(raw_aligned["Close_^GSPC"], shift_n=1)
    asia_staleness = _staleness_days(raw_aligned["Close_^N225"], shift_n=0)
    brent_staleness = _staleness_days(raw_aligned["Close_BZ=F"], shift_n=1)

    global_df = raw_aligned.ffill()
    if macro_df is not None:
        macro_df = macro_df.reindex(all_dates).ffill()
        
    factors = pd.DataFrame(index=oslo_dates)
    factors["feat_ctrl_us_holiday"] = us_missing_prior.reindex(oslo_dates).astype(int)
    factors["feat_ctrl_asia_holiday"] = asia_missing_same.reindex(oslo_dates).astype(int)
    factors["audit_us_staleness_days"] = us_staleness.reindex(oslo_dates)
    factors["audit_asia_staleness_days"] = asia_staleness.reindex(oslo_dates)
    factors["audit_brent_staleness_days"] = brent_staleness.reindex(oslo_dates)
    
    # -------------------------------------------------------------
    # 1. US Session Block (Completed US session prior to Oslo open)
    # On Oslo date t, the completed US session is date t-1 (or most recent prior trading day)
    # -------------------------------------------------------------
    # S&P 500, Nasdaq, Small-Cap, VIX
    sp500_close = global_df["Close_^GSPC"]
    nasdaq_close = global_df["Close_^IXIC"]
    rut_close = global_df["Close_^RUT"]
    vix_close = global_df["Close_^VIX"]
    
    # Prior completed US session returns
    # shift(1) relative to Oslo trading calendar ensures no look-ahead
    factors["feat_us_sp500_ret_1d"] = np.log(sp500_close / sp500_close.shift(1)).shift(1)
    factors["feat_us_nasdaq_ret_1d"] = np.log(nasdaq_close / nasdaq_close.shift(1)).shift(1)
    factors["feat_us_rut_ret_1d"] = np.log(rut_close / rut_close.shift(1)).shift(1)
    factors["feat_us_vix_level"] = vix_close.shift(1)
    factors["feat_us_vix_change_1d"] = (vix_close - vix_close.shift(1)).shift(1)
    
    # US Intraday return (Close_{t-1} / Open_{t-1})
    if "Open_^GSPC" in global_df.columns:
        factors["feat_us_sp500_intraday_ret"] = np.log(global_df["Close_^GSPC"] / global_df["Open_^GSPC"]).shift(1)
    
    # US Macro / Rates from FRED
    if macro_df is not None:
        if "DGS10" in macro_df.columns:
            dgs10 = macro_df["DGS10"]
            factors["feat_macro_us_10y_yield"] = dgs10.shift(1)
            factors["feat_macro_us_10y_change_1d"] = (dgs10 - dgs10.shift(1)).shift(1)
        if "DGS2" in macro_df.columns:
            dgs2 = macro_df["DGS2"]
            factors["feat_macro_us_2y_yield"] = dgs2.shift(1)
            factors["feat_macro_us_2y_change_1d"] = (dgs2 - dgs2.shift(1)).shift(1)
            if "DGS10" in macro_df.columns:
                factors["feat_macro_us_yield_slope_10_2"] = (macro_df["DGS10"] - macro_df["DGS2"]).shift(1)
                
    # -------------------------------------------------------------
    # 2. Asian Session Block (Same calendar day t morning in Asia)
    # Nikkei closes around 06:00 UTC, which is 2-3 hours before Oslo open (07:45 UTC pre-open cutoff)
    # -------------------------------------------------------------
    nikkei_close = global_df["Close_^N225"]
    hsi_close = global_df["Close_^HSI"]
    shanghai_close = global_df["Close_000001.SS"]
    
    # Asian returns available on date t morning
    factors["feat_asia_nikkei_ret"] = np.log(nikkei_close / nikkei_close.shift(1))
    factors["feat_asia_hsi_ret"] = np.log(hsi_close / hsi_close.shift(1))
    factors["feat_asia_shanghai_ret"] = np.log(shanghai_close / shanghai_close.shift(1))
    
    # Composite Asian signals
    asia_cols = ["feat_asia_nikkei_ret", "feat_asia_hsi_ret", "feat_asia_shanghai_ret"]
    factors["feat_asia_composite_mean_ret"] = factors[asia_cols].mean(axis=1)
    factors["feat_asia_dispersion"] = factors[asia_cols].std(axis=1)
    factors["feat_asia_breadth_pos_pct"] = (factors[asia_cols] > 0).mean(axis=1)
    
    # -------------------------------------------------------------
    # 3. Overnight Continuous Commodities & FX (Brent, FX, Futures)
    # Evaluated at cutoff. For daily bars, shift(1) provides the clean close.
    # -------------------------------------------------------------
    brent_close = global_df["Close_BZ=F"]
    wti_close = global_df["Close_CL=F"]
    gold_close = global_df["Close_GC=F"]
    usdnok_close = global_df["Close_USDNOK=X"]
    eurnok_close = global_df["Close_EURNOK=X"]
    eurusd_close = global_df["Close_EURUSD=X"]
    es_close = global_df["Close_ES=F"]
    nq_close = global_df["Close_NQ=F"]
    
    factors["feat_com_brent_ret_1d"] = np.log(brent_close / brent_close.shift(1)).shift(1)
    factors["feat_com_wti_ret_1d"] = np.log(wti_close / wti_close.shift(1)).shift(1)
    factors["feat_com_gold_ret_1d"] = np.log(gold_close / gold_close.shift(1)).shift(1)
    
    factors["feat_fx_usdnok_ret_1d"] = np.log(usdnok_close / usdnok_close.shift(1)).shift(1)
    factors["feat_fx_eurnok_ret_1d"] = np.log(eurnok_close / eurnok_close.shift(1)).shift(1)
    factors["feat_fx_eurusd_ret_1d"] = np.log(eurusd_close / eurusd_close.shift(1)).shift(1)
    
    factors["feat_fut_sp500_ret_1d"] = np.log(es_close / es_close.shift(1)).shift(1)
    factors["feat_fut_nasdaq_ret_1d"] = np.log(nq_close / nq_close.shift(1)).shift(1)
    
    # Save to Layer 4
    factors.to_parquet(out_global_dir / "global_factors_aligned_utc.parquet")
    factors.to_csv(out_global_dir / "global_factors_aligned_utc.csv")
    logger.info(f"Saved Layer 4 Global Factors ({len(factors)} rows).")
    return factors


def engineer_interaction_and_regime_features(processed_obx: pd.DataFrame, global_factors: pd.DataFrame, out_features_dir: Path) -> pd.DataFrame:
    """
    Merges Layer 3 and Layer 4 into Layer 5 (Consolidated Daily Feature Matrix),
    generating interaction terms, calendar flags, and data staleness checks.
    """
    logger.info("Assembling Layer 5 Consolidated Daily Feature Matrix...")
    
    matrix = pd.concat([processed_obx, global_factors], axis=1)
    
    # Filter strictly to valid OBX trading days where targets exist
    matrix = matrix.loc[processed_obx.index].copy()
    
    # -------------------------------------------------------------
    # Cross-Market Interactions (M5 Specification)
    # -------------------------------------------------------------
    us_ret = matrix["feat_us_sp500_ret_1d"]
    asia_ret = matrix["feat_asia_composite_mean_ret"]
    nikkei_ret = matrix["feat_asia_nikkei_ret"]

    # Strict pre-08:45 CET US-Nikkei interactions (Tokyo closes 06:00 UTC)
    matrix["feat_inter_us_nikkei_same_sign"] = ((us_ret * nikkei_ret) > 0).astype(int)
    matrix["feat_inter_us_nikkei_confirm"] = us_ret * nikkei_ret
    matrix["feat_inter_nikkei_reversal_flag"] = ((us_ret * nikkei_ret) < 0).astype(int)
    matrix["feat_inter_us_nikkei_spread"] = us_ret - nikkei_ret
    
    # Broad US-Asia interactions (retained for ex-post sensitivity comparison)
    matrix["feat_inter_us_asia_same_sign"] = ((us_ret * asia_ret) > 0).astype(int)
    matrix["feat_inter_us_asia_confirmation_strength"] = us_ret * asia_ret
    matrix["feat_inter_asia_reversal_flag"] = ((us_ret * asia_ret) < 0).astype(int)
    matrix["feat_inter_us_asia_spread"] = us_ret - asia_ret
    
    # Commodity & FX Interactions with Equity Signals
    matrix["feat_inter_brent_us_confirm"] = matrix["feat_com_brent_ret_1d"] * us_ret
    matrix["feat_inter_nok_brent_ratio"] = matrix["feat_fx_usdnok_ret_1d"] - matrix["feat_com_brent_ret_1d"]
    
    # -------------------------------------------------------------
    # Regime, Calendar, and Control Indicators
    # -------------------------------------------------------------
    # High-Volatility Regime Flag (e.g., VIX > 25 or top quintile)
    vix = matrix["feat_us_vix_level"]
    matrix["feat_ctrl_high_vol_regime"] = (vix >= 25.0).astype(int)
    
    # Day-of-week indicators (Monday=0, Friday=4)
    matrix["feat_ctrl_day_of_week"] = matrix.index.dayofweek
    matrix["feat_ctrl_is_monday"] = (matrix.index.dayofweek == 0).astype(int)
    matrix["feat_ctrl_is_friday"] = (matrix.index.dayofweek == 4).astype(int)
    
    # Month-end / Quarter-end indicator
    matrix["feat_ctrl_is_month_end"] = matrix.index.is_month_end.astype(int)
    matrix["feat_ctrl_is_quarter_end"] = matrix.index.is_quarter_end.astype(int)

    # US-Europe Daylight Saving Time (DST) divergence indicator (spring/autumn 2-3 week shift)
    tz_oslo = ZoneInfo("Europe/Oslo")
    tz_ny = ZoneInfo("America/New_York")
    dst_flags = []
    for dt in matrix.index:
        noon_utc = dt.to_pydatetime().replace(hour=12, minute=0, second=0)
        offset_diff_hrs = (noon_utc.astimezone(tz_oslo).utcoffset() - noon_utc.astimezone(tz_ny).utcoffset()).total_seconds() / 3600.0
        dst_flags.append(1 if abs(offset_diff_hrs - 6.0) > 0.1 else 0)
    matrix["feat_ctrl_dst_divergence"] = dst_flags
    
    # Audit fields: Missing factor count
    feature_cols = [c for c in matrix.columns if c.startswith("feat_")]
    matrix["audit_missing_factor_count"] = matrix[feature_cols].isna().sum(axis=1)
    
    # Drop warm-up / burn-in rows with missing essential features
    # Keeping clean dataset starting from when rolling calculations stabilize
    clean_matrix = matrix.dropna(subset=["target_gap_ret", "feat_us_sp500_ret_1d", "feat_obx_lag_vol_20d"]).copy()

    # Expose explicit 'date' column for DuckDB SQL compatibility while retaining DatetimeIndex
    if "date" not in clean_matrix.columns:
        clean_matrix.insert(0, "date", clean_matrix.index.tz_localize(None))
    
    # Save to Layer 5
    clean_matrix.to_parquet(out_features_dir / "feature_matrix_daily.parquet")
    clean_matrix.to_csv(out_features_dir / "feature_matrix_daily.csv")
    
    # Generate Feature Data Dictionary
    data_dict = {
        "column_name": list(clean_matrix.columns),
        "category": [
            "target" if col.startswith("target_") else
            "feature_obx_lag" if col.startswith("feat_obx_") else
            "feature_us_session" if col.startswith("feat_us_") else
            "feature_asia_session" if col.startswith("feat_asia_") else
            "feature_commodity_fx" if col.startswith("feat_com_") or col.startswith("feat_fx_") or col.startswith("feat_fut_") else
            "feature_macro" if col.startswith("feat_macro_") else
            "feature_interaction" if col.startswith("feat_inter_") else
            "control_regime" if col.startswith("feat_ctrl_") else "audit"
            for col in clean_matrix.columns
        ],
        "dtype": [str(clean_matrix[col].dtype) for col in clean_matrix.columns]
    }
    pd.DataFrame(data_dict).to_csv(out_features_dir / "feature_data_dictionary.csv", index=False)
    
    logger.info(f"✅ Phase 2 & 3 Completed Successfully!")
    logger.info(f"Final Feature Matrix: {clean_matrix.shape[0]} rows, {clean_matrix.shape[1]} columns.")
    logger.info(f"Saved to: {out_features_dir / 'feature_matrix_daily.parquet'}")
    return clean_matrix


def main():
    base_path_arg = sys.argv[1] if len(sys.argv) > 1 else r"G:\My Drive\OBX Global Market Spillovers Research"
    base_dir = Path(base_path_arg)
    
    if not base_dir.exists():
        logger.error(f"Base path does not exist: {base_dir}")
        sys.exit(1)
        
    paths = setup_directories(base_dir)
    
    # 1. Layer 3: Processed Market & Targets
    processed_obx = process_obx_targets_and_market(paths["raw_oslo"], paths["processed"])
    
    # 2. Layer 4: Global Factors Aligned to Oslo Open
    global_factors = process_global_factors(paths["raw_global"], paths["raw_macro"], paths["global_factors"], processed_obx.index)
    
    # 3. Layer 5: Consolidated Daily Feature Matrix
    engineer_interaction_and_regime_features(processed_obx, global_factors, paths["features"])


if __name__ == "__main__":
    main()
