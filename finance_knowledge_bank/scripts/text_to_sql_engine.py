#!/usr/bin/env python3
"""
Deterministic Read-Only Text-to-SQL Engine for DuckDB Research Tables.
Uses the exact obx_spillovers.duckdb schema (with Parquet/CSV in-memory fallback if locked)
and deterministic query templates when Ollama is offline.
"""

import json
import re
import urllib.request
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
RESEARCH_DB = PROJECT_ROOT / "obx_spillovers.duckdb"
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
LLM_MODEL = "llama3.1:8b"

FORBIDDEN_SQL_RE = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|COPY)\b", re.IGNORECASE)

SCHEMA_CONTEXT = """
DuckDB Tables in obx_spillovers.duckdb:
1. feature_matrix(date TIMESTAMP, target_basket_gap_ret DOUBLE, target_basket_intraday_ret DOUBLE, target_basket_cc_ret DOUBLE, target_gap_ret DOUBLE, feat_us_sp500_ret_1d DOUBLE, feat_asia_nikkei_ret DOUBLE, feat_com_brent_ret_1d DOUBLE, feat_us_vix_level DOUBLE, regime_vix_high INTEGER, regime_covid_2020 INTEGER, regime_crisis_active INTEGER)
2. model_ladder_summary(window VARCHAR, target VARCHAR, model VARCHAR, cost_bps DOUBLE, sharpe_ratio DOUBLE, ann_return DOUBLE, ann_vol DOUBLE, max_drawdown DOUBLE, hit_rate DOUBLE, pt_pval DOUBLE, mae DOUBLE, rmse DOUBLE, turnover DOUBLE)
3. ab_hypothesis_results(comparison VARCHAR, test VARCHAR, stat DOUBLE, p_value DOUBLE, statistically_significant_5pct VARCHAR)
4. feature_ablation_results(configuration VARCHAR, feature_count INTEGER, sharpe_ratio_5bps DOUBLE, delta_sharpe_vs_m5 DOUBLE, ann_net_return DOUBLE, hit_rate DOUBLE, rmse DOUBLE)
5. garch_x_volatility_summary(model VARCHAR, rmse_vol_pct DOUBLE, mae_vol_pct DOUBLE, qlike DOUBLE, corr_with_rv DOUBLE, dm_vs_garch_stat DOUBLE, dm_vs_garch_pval DOUBLE)
6. multi_target_efficiency(target VARCHAR, model VARCHAR, oos_corr DOUBLE, sharpe_5bps DOUBLE, ann_return_5bps DOUBLE, hit_rate DOUBLE, rmse_pct DOUBLE)
7. logistic_direction_summary(model VARCHAR, accuracy_pct DOUBLE, roc_auc DOUBLE, pt_stat DOUBLE, pt_pval DOUBLE)
"""


def validate_readonly_sql(sql: str) -> str:
    cleaned = sql.strip().rstrip(";")
    if not cleaned.upper().startswith(("SELECT", "WITH")):
        raise ValueError("Only read-only SELECT / WITH queries are permitted.")
    if FORBIDDEN_SQL_RE.search(cleaned):
        raise ValueError("Query rejected by read-only SQL firewall.")
    return cleaned


def _fallback_sql_for_query(user_query: str) -> str:
    q = user_query.lower()
    if "sharpe" in q or "ladder" in q or "m4" in q or "m5" in q or "m2" in q:
        return 'SELECT "window", model, cost_bps, sharpe_ratio, ann_return, max_drawdown, hit_rate FROM model_ladder_summary WHERE cost_bps = 5.0 ORDER BY "window", sharpe_ratio DESC'
    if "garch" in q or "vol" in q:
        return "SELECT * FROM garch_x_volatility_summary"
    if "ablation" in q or "drop" in q:
        return "SELECT * FROM feature_ablation_results"
    if "diebold" in q or "memmel" in q or "hypothesis" in q or "ab" in q:
        return "SELECT * FROM ab_hypothesis_results"
    if "logistic" in q or "auc" in q or "direction" in q:
        return "SELECT * FROM logistic_direction_summary"
    if "gap" in q or "largest" in q or "2024" in q or "2025" in q or "2026" in q:
        return "SELECT date, ROUND(target_basket_gap_ret * 100, 3) AS basket_gap_pct, ROUND(feat_us_sp500_ret_1d * 100, 2) AS sp500_pct, ROUND(feat_asia_nikkei_ret * 100, 2) AS nikkei_pct, ROUND(feat_us_vix_level, 2) AS vix FROM feature_matrix ORDER BY ABS(target_basket_gap_ret) DESC LIMIT 10"
    return "SELECT target, model, oos_corr, sharpe_5bps, hit_rate, rmse_pct FROM multi_target_efficiency WHERE target IN ('target_basket_gap_ret', 'target_basket_intraday_ret')"


def _execute_readonly(sql: str, db_path: Path = RESEARCH_DB) -> tuple[list[str], list]:
    if db_path.exists():
        con = None
        try:
            con = duckdb.connect(str(db_path), read_only=True)
            df = con.execute(sql).df()
            return list(df.columns), df.values.tolist()
        except Exception:
            pass
        finally:
            if con is not None:
                con.close()

    # Lock-free in-memory DuckDB fallback over Parquet/CSV
    con = duckdb.connect(":memory:")
    try:
        root = db_path.parent
        mappings = {
            "feature_matrix": (root / "05_features" / "feature_matrix_daily.parquet", "read_parquet"),
            "model_ladder_summary": (root / "07_backtest" / "walk_forward_model_ladder_summary.csv", "read_csv_auto"),
            "ab_hypothesis_results": (root / "07_backtest" / "hypothesis_testing_ab_results.csv", "read_csv_auto"),
            "feature_ablation_results": (root / "07_backtest" / "feature_block_ablation_results.csv", "read_csv_auto"),
            "garch_x_volatility_summary": (root / "07_backtest" / "garch_x_volatility_summary.csv", "read_csv_auto"),
            "multi_target_efficiency": (root / "07_backtest" / "multi_target_efficiency_summary.csv", "read_csv_auto"),
            "logistic_direction_summary": (root / "06_models" / "logistic_direction_summary.csv", "read_csv_auto"),
        }
        for name, (fpath, reader) in mappings.items():
            if fpath.exists():
                p_sql = str(fpath).replace("\\", "/")
                con.execute(f"CREATE VIEW {name} AS SELECT * FROM {reader}('{p_sql}')")
        df = con.execute(sql).df()
        return list(df.columns), df.values.tolist()
    finally:
        con.close()


def generate_and_execute_sql(user_query: str) -> tuple[str, list[str], list]:
    prompt = (
        "Translate this financial user request into a single read-only DuckDB SELECT query.\n"
        'Output ONLY valid JSON: {"sql": "SELECT ...", "explanation": "..."}\n\n'
        f"SCHEMA:\n{SCHEMA_CONTEXT}\n\nREQUEST: {user_query}"
    )
    payload = json.dumps({
        "model": LLM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "format": "json",
        "stream": False,
    }).encode("utf-8")

    query_sql = None
    req = urllib.request.Request(OLLAMA_CHAT_URL, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=12.0) as resp:
            res = json.loads(resp.read().decode("utf-8"))
            query_sql = json.loads(res["message"]["content"])["sql"]
    except Exception:
        query_sql = _fallback_sql_for_query(user_query)

    safe_sql = validate_readonly_sql(query_sql)
    columns, rows = _execute_readonly(safe_sql)
    return safe_sql, columns, rows
