#!/usr/bin/env python3
"""
OBX Global Market Spillovers Research
Incremental Data Updater & DuckDB Sync Engine (Phase 9)
- Detects the latest date in the DuckDB / Parquet store.
- Runs full refresh if data is stale, otherwise syncs all analytical tables into DuckDB.
- Populates DuckDB tables: feature_matrix, walk_forward_predictions, model_ladder_summary,
  ab_hypothesis_results, feature_ablation_results, garch_x_volatility_summary.
"""

import sys
import subprocess
import logging
import datetime
from pathlib import Path
import pandas as pd
import duckdb

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("IncrementalUpdate")


def get_latest_date(base_dir: Path) -> datetime.date | None:
    pq_path = base_dir / "05_features" / "feature_matrix_daily.parquet"
    db_path = base_dir / "obx_spillovers.duckdb"

    if db_path.exists():
        con = duckdb.connect(str(db_path))
        try:
            res = con.execute("SELECT MAX(date) FROM feature_matrix").fetchone()
            if res and res[0] is not None:
                return pd.to_datetime(res[0]).date()
        except Exception:
            pass
        finally:
            con.close()

    if pq_path.exists():
        df = pd.read_parquet(pq_path)
        if len(df) > 0:
            if "date" in df.columns:
                return pd.to_datetime(df["date"].max()).date()
            return pd.to_datetime(df.index.max()).date()

    return None


def sync_duckdb(base_dir: Path) -> bool:
    pq_path = base_dir / "05_features" / "feature_matrix_daily.parquet"
    db_path = base_dir / "obx_spillovers.duckdb"

    if not pq_path.exists():
        logger.warning(f"Feature matrix not found at {pq_path}. Run process_features.py first.")
        return False

    con = duckdb.connect(str(db_path))
    try:
        pq_sql = str(pq_path).replace("\\", "/")
        con.execute(f"CREATE OR REPLACE TABLE feature_matrix AS SELECT * FROM read_parquet('{pq_sql}')")
        cnt = con.execute("SELECT COUNT(*) FROM feature_matrix").fetchone()[0]
        min_d, max_d = con.execute("SELECT MIN(date), MAX(date) FROM feature_matrix").fetchone()

        # Sync Phase 5-8 analytical artifacts if available
        optional_tables = {
            "walk_forward_predictions": (base_dir / "06_models" / "walk_forward_predictions.parquet", "read_parquet"),
            "garch_x_predictions": (base_dir / "06_models" / "garch_x_volatility_predictions.parquet", "read_parquet"),
            "model_ladder_summary": (base_dir / "07_backtest" / "walk_forward_model_ladder_summary.csv", "read_csv_auto"),
            "ab_hypothesis_results": (base_dir / "07_backtest" / "hypothesis_testing_ab_results.csv", "read_csv_auto"),
            "feature_ablation_results": (base_dir / "07_backtest" / "feature_block_ablation_results.csv", "read_csv_auto"),
            "garch_x_volatility_summary": (base_dir / "07_backtest" / "garch_x_volatility_summary.csv", "read_csv_auto"),
            "multi_target_efficiency": (base_dir / "07_backtest" / "multi_target_efficiency_summary.csv", "read_csv_auto"),
            "logistic_direction_summary": (base_dir / "06_models" / "logistic_direction_summary.csv", "read_csv_auto"),
        }
        synced = ["feature_matrix"]
        for tbl_name, (path, reader) in optional_tables.items():
            if path.exists():
                p_sql = str(path).replace("\\", "/")
                con.execute(f"CREATE OR REPLACE TABLE {tbl_name} AS SELECT * FROM {reader}('{p_sql}')")
                synced.append(tbl_name)

        logger.info(f"✅ DuckDB synchronized ({len(synced)} tables: {', '.join(synced)})")
        logger.info(f"   feature_matrix: {cnt:,} rows ({str(min_d)[:10]} to {str(max_d)[:10]})")
        return True
    finally:
        con.close()


def run_update(base_dir: Path, force_refresh: bool = False):
    logger.info(f"Checking data freshness in: {base_dir}")
    latest_date = get_latest_date(base_dir)
    today = datetime.date.today()

    if latest_date is None:
        logger.warning("No existing data found. Running full pipeline from scratch...")
        force_refresh = True
    else:
        logger.info(f"Latest date in store: {latest_date}")
        days_lag = (today - latest_date).days
        if not force_refresh and (days_lag <= 1 or (days_lag <= 3 and today.weekday() in [0, 6])):
            logger.info(f"✅ Database is already up to date ({latest_date}). Syncing DuckDB tables...")
            sync_duckdb(base_dir)
            return

    if force_refresh or latest_date is None or (today - latest_date).days > 1:
        logger.info("📥 Running full pipeline refresh (Phases 1-8)...")
        scripts = [
            "ingest_market_data.py",
            "process_features.py",
            "tag_crisis_regimes.py",
            "run_phase4_diagnostics.py",
            "run_all_models.py",
        ]
        for script in scripts:
            script_path = base_dir / script
            if script_path.exists():
                logger.info(f"Executing {script}...")
                subprocess.run([sys.executable, str(script_path), str(base_dir)], check=True)
        sync_duckdb(base_dir)


if __name__ == "__main__":
    target_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("G:/My Drive/OBX Global Market Spillovers Research")
    force = "--force" in sys.argv
    if not target_dir.exists():
        target_dir = Path("./")
    run_update(target_dir, force_refresh=force)
