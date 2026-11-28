"""
Global Market Spillovers and OBX Forecasting: Data Ingestion Pipeline (Layers 1 & 2)
====================================================================================
Author: Based on Frank Ellingsen's US-ASIA-OBX Research Plan
Target Directory: G:\\My Drive\\OBX Global Market Spillovers Research\\

This module implements Phase 1 of the research roadmap:
- Layer 1: Reference Layer (Security Master & 25 OBX Constituents with Effective Dates)
- Layer 2: Raw Immutable Layer (Unadjusted OHLCV, Corporate Actions/Splits, and Global Factors)
- Normalization: UTC timestamps, explicit split/dividend accounting, rate-limit resilience.
"""

import os
import sys
import time
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import numpy as np

# Third-party dependencies: pip install yfinance pandas_datareader
try:
    import yfinance as yf
except ImportError:
    yf = None

try:
    import pandas_datareader.data as web
except ImportError:
    web = None

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("OBX_Ingestion")


# =============================================================================
# 1. LAYER 1: REFERENCE LAYER (SECURITY MASTER & REBALANCING DATES)
# =============================================================================

# The 25 OBX constituents specified in the US-ASIA-OBX research plan
OBX_25_CONSTITUENTS = [
    {"ticker": "EQNR.OL",  "name": "Equinor",                "sector": "Energy",        "isin": "NO0010096985"},
    {"ticker": "DNB.OL",   "name": "DNB Bank",               "sector": "Financials",    "isin": "NO0010161896"},
    {"ticker": "AKRBP.OL", "name": "Aker BP",                "sector": "Energy",        "isin": "NO0010345853"},
    {"ticker": "MOWI.OL",  "name": "Mowi",                   "sector": "Seafood",       "isin": "NO0003054108"},
    {"ticker": "NHY.OL",   "name": "Norsk Hydro",            "sector": "Materials",     "isin": "NO0005052605"},
    {"ticker": "TEL.OL",   "name": "Telenor",                "sector": "Telecom",       "isin": "NO0010063308"},
    {"ticker": "YAR.OL",   "name": "Yara International",     "sector": "Materials",     "isin": "NO0010208051"},
    {"ticker": "ORK.OL",   "name": "Orkla",                  "sector": "Consumer",      "isin": "NO0003733800"},
    {"ticker": "KOG.OL",   "name": "Kongsberg Gruppen",      "sector": "Industrials",   "isin": "NO0003043309"},
    {"ticker": "SALM.OL",  "name": "SalMar",                 "sector": "Seafood",       "isin": "NO0010310956"},
    {"ticker": "GJF.OL",   "name": "Gjensidige Forsikring",  "sector": "Financials",    "isin": "NO0010582521"},
    {"ticker": "TOM.OL",   "name": "TOMRA Systems",          "sector": "Industrials",   "isin": "NO0005668905"},
    {"ticker": "FRO.OL",   "name": "Frontline",              "sector": "Shipping",      "isin": "CY0200352116"},
    {"ticker": "SUBC.OL",  "name": "Subsea 7",               "sector": "Energy Services", "isin": "LU0075646355"},
    {"ticker": "BWLPG.OL", "name": "BW LPG",                 "sector": "Shipping",      "isin": "BMG173841013"},
    {"ticker": "HAUTO.OL", "name": "Höegh Autoliners",       "sector": "Shipping",      "isin": "NO0011082075", "active_start_date": "2021-11-28"},
    {"ticker": "VAR.OL",   "name": "Vår Energi",             "sector": "Energy",        "isin": "NO0011202772", "active_start_date": "2022-02-15"},
    {"ticker": "NOD.OL",   "name": "Nordic Semiconductor",   "sector": "Technology",    "isin": "NO0003055501"},
    {"ticker": "BAKKA.OL", "name": "Bakkafrost",             "sector": "Seafood",       "isin": "FO0000000179"},
    {"ticker": "STB.OL",   "name": "Storebrand",             "sector": "Financials",    "isin": "NO0003053605"},
    {"ticker": "TGS.OL",   "name": "TGS",                    "sector": "Energy Services", "isin": "NO0003078800"},
    {"ticker": "AKER.OL",  "name": "Aker",                   "sector": "Financials",    "isin": "NO0010234552"},
    {"ticker": "BNOR.OL",  "name": "BlueNord",               "sector": "Energy",        "isin": "NO0010315088"},
    {"ticker": "NAS.OL",   "name": "Norwegian Air Shuttle",  "sector": "Industrials",   "isin": "NO0010196140"},
    {"ticker": "VEND.OL",  "name": "Vend Marketplaces",      "sector": "Technology",    "isin": "NO0013096230", "active_start_date": "2015-05-28"},
    {"ticker": "KMAR.OL",  "name": "Kongsberg Maritime",     "sector": "Industrials",   "isin": "NO0013690000", "active_start_date": "2026-04-23"},
]

# Benchmark & Index
INDEX_TICKERS = {
    "OBX_INDEX": "OBX.OL"  # Oslo Børs OBX Benchmark Index
}

# Global Factors (US, Asia, Overnight, Commodities, FX, Rates)
GLOBAL_FACTORS = {
    # Completed US Session
    "SP500": "^GSPC",
    "NASDAQ": "^IXIC",
    "US_SMALLCAP": "^RUT",
    "VIX": "^VIX",
    "US_10Y_YIELD_TNX": "^TNX",
    
    # Asian Session (Available by Pre-Open Cutoff)
    "NIKKEI225": "^N225",       # Tokyo (Closes before Oslo Open)
    "HANGSENG": "^HSI",         # Hong Kong (Morning session only before cutoff)
    "SHANGHAI_COMP": "000001.SS",# Shanghai (Morning session only before cutoff)
    
    # Overnight Exogenous & Commodities
    "BRENT_CRUDE": "BZ=F",      # Continuous Brent Futures
    "WTI_CRUDE": "CL=F",        # WTI Crude
    "GOLD": "GC=F",             # Safe-haven risk proxy
    
    # Continuous US Index Futures
    "SP500_FUTURES": "ES=F",
    "NASDAQ_FUTURES": "NQ=F",
    
    # Foreign Exchange (Currencies vs NOK & Crosses)
    "USDNOK": "USDNOK=X",
    "EURNOK": "EURNOK=X",
    "EURUSD": "EURUSD=X",
}

# FRED Series (Daily US Macro & Yield Curve)
FRED_SERIES = {
    "US_10Y_TREASURY": "DGS10",
    "US_2Y_TREASURY": "DGS2",
    "FED_FUNDS_EFF": "DFF",
}


def build_reference_layer(base_dir: Path) -> pd.DataFrame:
    """
    Constructs and persists the Layer 1 Reference Layer (Security Master).
    Preserves per-security effective start/end dates for survivorship bias tracking.
    """
    ref_dir = base_dir / "01_reference"
    ref_dir.mkdir(parents=True, exist_ok=True)
    
    df_ref = pd.DataFrame(OBX_25_CONSTITUENTS)
    df_ref["exchange"] = "Oslo Børs (XOSL)"
    df_ref["currency"] = "NOK"
    if "active_start_date" not in df_ref.columns:
        df_ref["active_start_date"] = "2015-01-01"
    else:
        df_ref["active_start_date"] = df_ref["active_start_date"].fillna("2015-01-01")
    df_ref["active_end_date"] = "PRESENT"
    df_ref["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    
    out_parquet = ref_dir / "obx_security_master.parquet"
    out_csv = ref_dir / "obx_security_master.csv"
    
    df_ref.to_parquet(out_parquet, index=False)
    df_ref.to_csv(out_csv, index=False)
    logger.info(f"Layer 1 saved: {len(df_ref)} securities -> {out_parquet}")
    return df_ref


def capture_preopen_snapshot_0845(base_dir: Path) -> pd.DataFrame:
    """
    Captures audited intraday <= 08:45 CET pre-open snapshots for continuous
    overnight futures, commodities, and FX crosses into 02_raw/snapshots/.
    Enforces strict cutoff timestamp <= 08:45 Europe/Oslo.
    """
    if yf is None:
        raise ImportError("Please install yfinance: pip install yfinance")

    from zoneinfo import ZoneInfo
    oslo_tz = ZoneInfo("Europe/Oslo")
    now_oslo = datetime.now(oslo_tz)
    cutoff_oslo = now_oslo.replace(hour=8, minute=45, second=0, microsecond=0)
    snap_date = now_oslo.strftime("%Y-%m-%d")

    snapshot_tickers = {
        "BRENT_CRUDE": "BZ=F",
        "WTI_CRUDE": "CL=F",
        "GOLD": "GC=F",
        "SP500_FUTURES": "ES=F",
        "NASDAQ_FUTURES": "NQ=F",
        "USDNOK": "USDNOK=X",
        "EURNOK": "EURNOK=X",
        "EURUSD": "EURUSD=X",
    }

    rows = []
    for name, tk in snapshot_tickers.items():
        try:
            bars = yf.Ticker(tk).history(period="2d", interval="15m")
            if bars.empty:
                continue
            if bars.index.tz is None:
                bars.index = bars.index.tz_localize("UTC")
            bars_oslo = bars.tz_convert(oslo_tz)
            valid = bars_oslo[bars_oslo.index <= cutoff_oslo]
            if valid.empty:
                continue
            last_bar = valid.iloc[-1]
            rows.append({
                "date": snap_date,
                "factor": name,
                "ticker": tk,
                "price": float(last_bar["Close"]),
                "bar_timestamp_oslo": valid.index[-1].isoformat(),
                "cutoff_oslo": cutoff_oslo.isoformat(),
            })
        except Exception as e:
            logger.warning(f"Snapshot fetch failed for {tk}: {e}")

    if not rows:
        return pd.DataFrame()

    snap_dir = base_dir / "02_raw" / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_path = snap_dir / "preopen_0845_snapshots.parquet"
    df_new = pd.DataFrame(rows)
    if snap_path.exists():
        df_old = pd.read_parquet(snap_path)
        df_all = pd.concat([df_old, df_new], ignore_index=True).drop_duplicates(subset=["date", "factor"], keep="last")
    else:
        df_all = df_new
    df_all.to_parquet(snap_path, index=False)
    logger.info(f"Saved {len(df_new)} pre-open <=08:45 CET snapshots to {snap_path}")
    return df_all


# =============================================================================
# 2. LAYER 2: RAW DATA INGESTION (IMMUTABLE OHLCV & EXPLICIT CORPORATE ACTIONS)
# =============================================================================

def fetch_ticker_data_with_actions(
    ticker: str,
    start_date: str = "2015-01-01",
    end_date: Optional[str] = None
) -> Dict[str, pd.DataFrame]:
    """
    Downloads unadjusted OHLCV, explicit cash dividends, and stock splits.
    Preserves both price-return and total-return audit trails.
    """
    if yf is None:
        raise ImportError("Please install yfinance: pip install yfinance")
    
    if end_date is None:
        end_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        
    t = yf.Ticker(ticker)
    
    # 1. Fetch raw unadjusted daily bars
    df_history = t.history(start=start_date, end=end_date, auto_adjust=False, actions=True)
    
    if df_history.empty:
        logger.warning(f"No history returned for {ticker}")
        return {"history": pd.DataFrame(), "corporate_actions": pd.DataFrame()}
    
    # Standardize index to UTC
    if df_history.index.tz is None:
        df_history.index = df_history.index.tz_localize("UTC")
    else:
        df_history.index = df_history.index.tz_convert("UTC")
        
    df_history.index.name = "timestamp_utc"
    
    # Extract explicit corporate actions into a dedicated audit table
    actions_list = []
    if "Dividends" in df_history.columns:
        divs = df_history[df_history["Dividends"] > 0]["Dividends"]
        for dt, val in divs.items():
            actions_list.append({"timestamp_utc": dt, "action_type": "DIVIDEND", "value": val})
            
    if "Stock Splits" in df_history.columns:
        splits = df_history[df_history["Stock Splits"] > 0]["Stock Splits"]
        for dt, val in splits.items():
            actions_list.append({"timestamp_utc": dt, "action_type": "SPLIT", "value": val})
            
    df_actions = pd.DataFrame(actions_list)
    if not df_actions.empty:
        df_actions["ticker"] = ticker
        df_actions["ingestion_timestamp_utc"] = datetime.now(timezone.utc).isoformat()
        
    # Retain unadjusted columns + metadata
    keep_cols = ["Open", "High", "Low", "Close", "Adj Close", "Volume"]
    cols_to_keep = [c for c in keep_cols if c in df_history.columns]
    df_clean_history = df_history[cols_to_keep].copy()
    df_clean_history["ticker"] = ticker
    df_clean_history["ingestion_timestamp_utc"] = datetime.now(timezone.utc).isoformat()
    
    return {"history": df_clean_history, "corporate_actions": df_actions}


def fetch_fred_series(series_dict: Dict[str, str], start_date: str = "2015-01-01") -> pd.DataFrame:
    """
    Pulls daily macro and yield curve data directly from St. Louis FRED.
    """
    if web is None:
        logger.warning("pandas_datareader not installed. Skipping FRED pull.")
        return pd.DataFrame()
    
    dfs = []
    for factor_name, series_id in series_dict.items():
        try:
            logger.info(f"Fetching FRED series: {factor_name} ({series_id})...")
            df = web.DataReader(series_id, "fred", start_date)
            df.columns = [factor_name]
            dfs.append(df)
            time.sleep(0.5)
        except Exception as e:
            logger.error(f"Failed to fetch FRED series {series_id}: {e}")
            
    if not dfs:
        return pd.DataFrame()
        
    merged = pd.concat(dfs, axis=1)
    if merged.index.tz is None:
        merged.index = merged.index.tz_localize("UTC")
    merged.index.name = "timestamp_utc"
    merged["ingestion_timestamp_utc"] = datetime.now(timezone.utc).isoformat()
    return merged


def run_pipeline(
    base_dir: str = "G:\\My Drive\\OBX Global Market Spillovers Research",
    start_date: str = "2015-01-01"
):
    """
    Main orchestration routine for Layer 1 and Layer 2 ingestion.
    """
    base_path = Path(base_dir)
    logger.info(f"Starting Ingestion Pipeline. Root path: {base_path}")
    
    # 1. Build Reference Layer (01_reference)
    build_reference_layer(base_path)
    
    # Create Layer 2 Raw directories
    raw_oslo_dir = base_path / "02_raw" / "oslo"
    raw_global_dir = base_path / "02_raw" / "global"
    raw_actions_dir = base_path / "02_raw" / "corporate_actions"
    
    for d in [raw_oslo_dir, raw_global_dir, raw_actions_dir]:
        d.mkdir(parents=True, exist_ok=True)
        
    # 2. Fetch OBX Index & Constituents
    logger.info("--- Ingesting Oslo Market Layer (OBX Index & 25 Constituents) ---")
    all_actions = []
    
    # A. OBX Index
    obx_data = fetch_ticker_data_with_actions(INDEX_TICKERS["OBX_INDEX"], start_date=start_date)
    if not obx_data["history"].empty:
        obx_data["history"].to_parquet(raw_oslo_dir / "index_OBX.parquet")
        logger.info("Saved OBX index raw history.")
        
    # B. 25 Constituents
    for item in OBX_25_CONSTITUENTS:
        ticker = item["ticker"]
        clean_name = ticker.replace(".OL", "")
        logger.info(f"Downloading constituent: {clean_name} ({ticker})...")
        res = fetch_ticker_data_with_actions(ticker, start_date=start_date)
        
        if not res["history"].empty:
            res["history"].to_parquet(raw_oslo_dir / f"equity_{clean_name}.parquet")
            
        if not res["corporate_actions"].empty:
            all_actions.append(res["corporate_actions"])
            
        time.sleep(0.3)  # Rate-limit courtesy
        
    if all_actions:
        df_all_actions = pd.concat(all_actions, ignore_index=True)
        df_all_actions.to_parquet(raw_actions_dir / "obx_corporate_actions.parquet", index=False)
        df_all_actions.to_csv(raw_actions_dir / "obx_corporate_actions.csv", index=False)
        logger.info(f"Saved {len(df_all_actions)} corporate actions to {raw_actions_dir}")
        
    # 3. Fetch Global Factors (US, Asia, Futures, Commodities, FX)
    logger.info("--- Ingesting Global Factors Layer ---")
    for factor_name, ticker in GLOBAL_FACTORS.items():
        logger.info(f"Downloading global factor: {factor_name} ({ticker})...")
        res = fetch_ticker_data_with_actions(ticker, start_date=start_date)
        if not res["history"].empty:
            res["history"].to_parquet(raw_global_dir / f"factor_{factor_name}.parquet")
        time.sleep(0.3)
        
    # 4. Fetch FRED Macro Series
    logger.info("--- Ingesting St. Louis FRED Yield Curve & Macro ---")
    df_fred = fetch_fred_series(FRED_SERIES, start_date=start_date)
    if not df_fred.empty:
        df_fred.to_parquet(raw_global_dir / "macro_fred_daily.parquet")
        logger.info("Saved FRED daily macro dataset.")
        
    logger.info("✅ Phase 1 Data Ingestion Completed Successfully!")


if __name__ == "__main__":
    # If passed a custom directory path as first argument, use it; otherwise default
    target_path = sys.argv[1] if len(sys.argv) > 1 else "G:\\My Drive\\OBX Global Market Spillovers Research"
    run_pipeline(base_dir=target_path, start_date="2015-01-01")
