#!/usr/bin/env python3
"""
DuckDB Query Explorer & A/B Hypothesis Visualizer
=================================================
Queries the live Layer 6 & 7 tables mirrored in index.html
(#tbl-mt, #tbl-ab, #tbl-blotter, #tbl-ladder, #tbl-garch, #tbl-ablation),
computes real out-of-sample A/B equity curves from walk_forward_predictions.parquet,
and exports formatted Excel (.xlsx) reports.
"""

import datetime
import io
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from core.econometrics import (
    ANNUALIZATION_FACTOR,
    diebold_mariano_test,
    jobson_korkie_memmel_test,
    resolve_project_root,
)

FORBIDDEN_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|COPY)\b",
    re.IGNORECASE,
)


def validate_readonly_sql(sql: str) -> str:
    cleaned = sql.strip().rstrip(";")
    if not cleaned.upper().startswith(("SELECT", "WITH")):
        raise ValueError("Only read-only SELECT / WITH queries are permitted.")
    if FORBIDDEN_SQL_RE.search(cleaned):
        raise ValueError("Query blocked by read-only SQL firewall.")
    return cleaned


def _compute_real_oos_daily_returns(pred_pq: Path, cost_bps: float = 5.0, threshold_sigma: float = 0.25) -> pd.DataFrame:
    """Computes real OOS daily net returns for M0, M2, M4, M5 from walk_forward_predictions.parquet."""
    wf = pd.read_parquet(pred_pq)
    wf = wf[wf["window"] == "rolling_5y"].copy()
    if wf.empty:
        return pd.DataFrame()

    cost_dec = cost_bps / 10000.0
    series_map = {}
    dates_ref = None

    for model_key, col_name in [
        ("M0_Naive", "ret_passive_benchmark"),
        ("M2_Plus_US", "ret_m2_us_only"),
        ("M4_Plus_Overnight", "ret_m4_overnight"),
        ("M5_Full_Interactions", "ret_m5_interactions"),
    ]:
        sub = wf[wf["model"] == model_key].sort_index()
        if sub.empty:
            continue
        if dates_ref is None:
            dates_ref = pd.to_datetime(sub.index).strftime("%Y-%m-%d")
        if model_key == "M0_Naive":
            series_map[col_name] = sub["actual"].values.astype(float)
        else:
            thresh = sub["train_pred_std"].values * threshold_sigma
            pos = np.where(sub["predicted"].values > thresh, 1.0, np.where(sub["predicted"].values < -thresh, -1.0, 0.0))
            turn = np.abs(np.diff(pos, prepend=0.0))
            series_map[col_name] = pos * sub["actual"].values - turn * cost_dec

    if dates_ref is None or not series_map:
        return pd.DataFrame()

    out = pd.DataFrame(series_map)
    out.insert(0, "trade_date", dates_ref)
    return out


def build_inmemory_duckdb(root: Path, cost_bps: float = 5.0) -> tuple[duckdb.DuckDBPyConnection, bool]:
    """
    Loads real Layer 6-7 CSV/Parquet artifacts into a lock-free in-memory DuckDB
    connection so it never conflicts with obx_spillovers.duckdb file locks.
    Returns (connection, using_real_data).
    """
    con = duckdb.connect(":memory:")
    csv_tables = {
        "multi_target_efficiency_summary": root / "07_backtest" / "multi_target_efficiency_summary.csv",
        "hypothesis_testing_ab_results": root / "07_backtest" / "hypothesis_testing_ab_results.csv",
        "paper_trade_blotter": root / "07_backtest" / "paper_trade_blotter.csv",
        "walk_forward_model_ladder_summary": root / "07_backtest" / "walk_forward_model_ladder_summary.csv",
        "garch_x_volatility_summary": root / "07_backtest" / "garch_x_volatility_summary.csv",
        "feature_block_ablation_results": root / "07_backtest" / "feature_block_ablation_results.csv",
    }

    loaded_real = False
    for tbl, path in csv_tables.items():
        if path.exists():
            p_sql = str(path).replace("\\", "/")
            con.execute(f"CREATE TABLE {tbl} AS SELECT * FROM read_csv_auto('{p_sql}')")
            loaded_real = True

    pred_pq = root / "06_models" / "walk_forward_predictions.parquet"
    if pred_pq.exists():
        df_oos = _compute_real_oos_daily_returns(pred_pq, cost_bps=cost_bps)
        if not df_oos.empty:
            con.register("df_oos_tmp", df_oos)
            con.execute("CREATE TABLE walk_forward_daily_returns AS SELECT * FROM df_oos_tmp")
            con.unregister("df_oos_tmp")
            loaded_real = True

    return con, loaded_real


def export_to_excel(df: pd.DataFrame, sheet_name: str = "Query_Results") -> bytes:
    """Generates a styled .xlsx workbook in memory."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        sname = sheet_name[:31]
        df.to_excel(writer, index=False, sheet_name=sname)
        ws = writer.sheets[sname]

        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

        header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        thin_border = Border(
            left=Side(style="thin", color="E0E0E0"),
            right=Side(style="thin", color="E0E0E0"),
            top=Side(style="thin", color="E0E0E0"),
            bottom=Side(style="thin", color="E0E0E0"),
        )

        for col_idx, col in enumerate(df.columns, 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            max_len = max(df[col].astype(str).map(len).max() if len(df) > 0 else 10, len(str(col))) + 3
            ws.column_dimensions[cell.column_letter].width = min(max(max_len, 12), 45)

        for row_idx in range(2, len(df) + 2):
            for col_idx in range(1, len(df.columns) + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.border = thin_border
                if isinstance(cell.value, (int, float)):
                    col_name = str(df.columns[col_idx - 1]).lower()
                    cell.number_format = "0.000" if "corr" in col_name or "p_val" in col_name else "#,##0.00"

    return output.getvalue()


def render_app() -> None:
    st.set_page_config(
        page_title="OBX25 DuckDB Query & A/B Visualizer",
        page_icon="🔍",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    root = resolve_project_root()
    with st.sidebar:
        st.header("🔍 DuckDB Explorer")
        cost_bps = st.slider("Cost Tier for OOS Curves (bps)", 0.0, 15.0, 5.0, 0.5, help="Applied to real turnover in walk_forward_predictions.parquet.")

    con, loaded_real = build_inmemory_duckdb(root, cost_bps=cost_bps)
    tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]

    st.title("🔍 DuckDB Query Explorer & A/B Hypothesis Visualizer")
    st.caption(
        f"Data Mode: **{'Live Layer 6–7 Artifacts' if loaded_real else 'No Artifacts Found'}** · "
        f"Tables Loaded: `{', '.join(tables)}`"
    )

    if not loaded_real:
        st.warning("No Layer 6/7 artifacts found. Run `run_all_models.py` first.")
        return

    tabs = st.tabs([
        "📊 SQL Query & Excel Export",
        "📈 A/B Hypothesis Visualizer (Real OOS)",
        "📑 Index.html Table Mirror",
    ])

    # TAB 1: READ-ONLY SQL QUERY & EXCEL EXPORT
    with tabs[0]:
        st.subheader("Read-Only DuckDB SQL Explorer")
        query_map = {
            "Multi-Target Efficiency (#tbl-mt)": "SELECT * FROM multi_target_efficiency_summary ORDER BY target, sharpe_5bps DESC",
            "Significant A/B Tests (p < 0.05) (#tbl-ab)": "SELECT * FROM hypothesis_testing_ab_results WHERE statistically_significant_5pct = 'YES' ORDER BY p_value ASC",
            "Paper Blotter >= 3.0x Friction (#tbl-blotter)": "SELECT * FROM paper_trade_blotter WHERE friction_multiple >= 3.0 ORDER BY date DESC",
            "M0-M5 Ladder @ 5 bps (#tbl-ladder)": 'SELECT "window", model, sharpe_ratio, ann_return, max_drawdown, hit_rate, rmse FROM walk_forward_model_ladder_summary WHERE cost_bps = 5.0 ORDER BY "window", sharpe_ratio DESC',
            "GARCH-X & Ablation": "SELECT * FROM feature_block_ablation_results",
        }
        shortcut = st.selectbox("One-Click Preset Queries:", list(query_map.keys()))
        sql_input = st.text_area("Read-Only SQL (SELECT / WITH):", value=query_map[shortcut], height=110)

        try:
            safe_sql = validate_readonly_sql(sql_input)
            query_res = con.execute(safe_sql).df()
            st.success(f"Returned {len(query_res)} rows ({datetime.datetime.now().strftime('%H:%M:%S')}).")
            st.dataframe(query_res, width="stretch", hide_index=True)

            excel_bytes = export_to_excel(query_res, sheet_name="OBX_DuckDB_Query")
            st.download_button(
                label="📥 Download Query Result (.xlsx)",
                data=excel_bytes,
                file_name=f"obx_duckdb_query_{datetime.date.today().strftime('%Y%m%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
            )
        except Exception as e:
            st.error(f"SQL Error: {e}")

    # TAB 2: REAL OOS A/B HYPOTHESIS VISUALIZER
    with tabs[1]:
        st.subheader("Out-of-Sample A/B Equity Curve & Alpha Spread")
        if "walk_forward_daily_returns" not in tables:
            st.info("`06_models/walk_forward_predictions.parquet` not found.")
        else:
            c1, c2 = st.columns(2)
            model_a = c1.selectbox("Baseline Model (A):", ["ret_m2_us_only", "ret_passive_benchmark"], index=0)
            model_b = c2.selectbox("Challenger Model (B):", ["ret_m4_overnight", "ret_m5_interactions"], index=0)

            df_curve = con.execute("SELECT * FROM walk_forward_daily_returns ORDER BY trade_date").df()
            df_curve["trade_date"] = pd.to_datetime(df_curve["trade_date"])
            df_curve["cum_a"] = (1.0 + df_curve[model_a]).cumprod()
            df_curve["cum_b"] = (1.0 + df_curve[model_b]).cumprod()
            df_curve["cum_bench"] = (1.0 + df_curve["ret_passive_benchmark"]).cumprod()
            df_curve["spread_b_minus_a"] = (df_curve["cum_b"] - df_curve["cum_a"]) * 100.0

            jk_z, jk_p, sr_b, sr_a = jobson_korkie_memmel_test(df_curve[model_b].values, df_curve[model_a].values)
            tot_a = (df_curve["cum_a"].iloc[-1] - 1.0) * 100.0
            tot_b = (df_curve["cum_b"].iloc[-1] - 1.0) * 100.0

            k = st.columns(4)
            k[0].metric("Model A Cumulative", f"{tot_a:.1f}%", f"Sharpe {sr_a:.2f}")
            k[1].metric("Model B Cumulative", f"{tot_b:.1f}%", f"Sharpe {sr_b:.2f}")
            k[2].metric("Alpha Spread (B - A)", f"{tot_b - tot_a:+.1f} pp")
            k[3].metric("Memmel Sharpe Test", f"z = {jk_z:+.2f}", f"p = {jk_p:.4f}")

            fig = make_subplots(
                rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.7, 0.3],
                subplot_titles=("Cumulative Net Wealth (1.00 NOK Start)", "A/B Alpha Spread (B - A, Percentage Points)"),
            )
            fig.add_trace(go.Scatter(x=df_curve["trade_date"], y=df_curve["cum_b"], name=f"Model B ({model_b})", line=dict(color="#2e6f40", width=2.4)), row=1, col=1)
            fig.add_trace(go.Scatter(x=df_curve["trade_date"], y=df_curve["cum_a"], name=f"Model A ({model_a})", line=dict(color="#2b5c8f", width=2.0)), row=1, col=1)
            fig.add_trace(go.Scatter(x=df_curve["trade_date"], y=df_curve["cum_bench"], name="Passive Gap Benchmark", line=dict(color="#8a8886", width=1.4, dash="dot")), row=1, col=1)
            fig.add_trace(go.Scatter(x=df_curve["trade_date"], y=df_curve["spread_b_minus_a"], name="Alpha Spread", line=dict(color="#b91c1c", width=1.8), fill="tozeroy", fillcolor="rgba(185, 28, 28, 0.08)"), row=2, col=1)
            fig.update_layout(height=620, hovermode="x unified", plot_bgcolor="#ffffff", paper_bgcolor="#ffffff", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
            fig.update_xaxes(showgrid=False)
            fig.update_yaxes(showgrid=True, gridcolor="#eceef0")
            st.plotly_chart(fig, width="stretch")

    # TAB 3: INDEX.HTML MIRROR
    with tabs[2]:
        st.subheader("Mirrored Cockpit Tables")
        for title, tbl in [
            ("#tbl-mt · Multi-Target Efficiency", "multi_target_efficiency_summary"),
            ("#tbl-ab · Formal A/B Hypothesis Tests", "hypothesis_testing_ab_results"),
            ("#tbl-blotter · Paper-Trade Blotter", "paper_trade_blotter"),
        ]:
            if tbl in tables:
                st.markdown(f"#### {title}")
                st.dataframe(con.execute(f"SELECT * FROM {tbl}").df(), width="stretch", hide_index=True)


if __name__ == "__main__":
    render_app()
