#!/usr/bin/env python3
"""
Interactive Research Workbench & Dynamic Hedge Fund Cockpit
OBX 24-Hour Global Spillover Quantitative Strategy

Streamlined architecture:
  - Imports single-source-of-truth M0-M5 ladder & econometric tests from core.econometrics
  - Guards all Streamlit UI rendering inside render_app() (zero import-time side effects)
  - Uses lock-free short-lived DuckDB read_only connections with Parquet fallback
  - Replaces deprecated use_container_width with width="stretch"
  - Connects every tab to live Layer 5-7 artifacts (no synthetic/hardcoded metrics)
"""

import datetime
import io
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sklearn.linear_model import Ridge

from core.econometrics import (
    ANNUALIZATION_FACTOR,
    diebold_mariano_test,
    get_feature_subsets,
    jobson_korkie_memmel_test,
    pesaran_timmermann_test,
    resolve_project_root,
)

MODEL_LADDER = get_feature_subsets(strict_cutoff=True)


def jobson_korkie_sharpe_test(r_a: np.ndarray, r_b: np.ndarray):
    return jobson_korkie_memmel_test(r_a, r_b)


def load_feature_data(root: Path) -> tuple[pd.DataFrame, str]:
    """Lock-free DuckDB read_only loader with direct Parquet fallback."""
    db_path = root / "obx_spillovers.duckdb"
    pq_path = root / "05_features" / "feature_matrix_daily.parquet"

    if db_path.exists():
        con = None
        try:
            con = duckdb.connect(str(db_path), read_only=True)
            df = con.execute("SELECT * FROM feature_matrix ORDER BY date ASC").df()
            return df, f"DuckDB ({db_path.name})"
        except Exception:
            pass
        finally:
            if con is not None:
                con.close()

    if pq_path.exists():
        df = pd.read_parquet(pq_path)
        if "date" not in df.columns:
            df.insert(0, "date", pd.to_datetime(df.index).tz_localize(None))
        df["date"] = pd.to_datetime(df["date"])
        return df.sort_values("date").reset_index(drop=True), f"Parquet ({pq_path.name})"

    return pd.DataFrame(), "Missing"


def run_walk_forward(
    df: pd.DataFrame,
    target_col: str,
    features: list[str],
    rolling: bool = True,
    train_days: int = 1260,
    step_days: int = 21,
    alpha: float = 10.0,
    cost_bps: float = 5.0,
    threshold_sigma: float = 0.25,
) -> pd.DataFrame:
    valid_cols = [c for c in features if c in df.columns]
    work = df[["date", target_col] + valid_cols].dropna(subset=[target_col]).reset_index(drop=True)
    n = len(work)
    if n <= train_days + step_days:
        return pd.DataFrame()

    y = work[target_col].values.astype(float)
    X_all = work[valid_cols].fillna(0.0).values.astype(float) if valid_cols else None

    preds = np.zeros(n)
    tr_stds = np.zeros(n)
    for start in range(train_days, n, step_days):
        end = min(start + step_days, n)
        tr_start = (start - train_days) if rolling else 0
        y_tr = y[tr_start:start]

        if not valid_cols:
            preds[start:end] = 0.0
            tr_stds[start:end] = float(np.std(y_tr, ddof=1))
        else:
            X_tr = X_all[tr_start:start]
            X_te = X_all[start:end]
            mu = np.mean(X_tr, axis=0)
            sd = np.std(X_tr, axis=0)
            sd[sd < 1e-12] = 1.0
            X_tr_s = (X_tr - mu) / sd
            X_te_s = (X_te - mu) / sd
            m = Ridge(alpha=alpha)
            m.fit(X_tr_s, y_tr)
            preds[start:end] = m.predict(X_te_s)
            tr_stds[start:end] = float(np.std(m.predict(X_tr_s), ddof=1))

    oos = work.iloc[train_days:].copy().reset_index(drop=True)
    oos["actual"] = y[train_days:]
    oos["predicted"] = preds[train_days:]
    thresh = tr_stds[train_days:] * threshold_sigma
    oos["position"] = np.where(oos["predicted"] > thresh, 1.0, np.where(oos["predicted"] < -thresh, -1.0, 0.0))
    oos["turnover"] = np.abs(np.diff(oos["position"].values, prepend=0.0))
    oos["net_ret"] = oos["position"] * oos["actual"] - oos["turnover"] * (cost_bps / 10000.0)
    oos["cum_strat"] = (1.0 + oos["net_ret"]).cumprod() - 1.0
    oos["cum_bench"] = (1.0 + oos["actual"]).cumprod() - 1.0
    return oos


def build_excel_tearsheet(res: pd.DataFrame, root: Path, model_label: str, cost_bps: float) -> bytes:
    buf = io.BytesIO()
    ann_ret = res["net_ret"].mean() * ANNUALIZATION_FACTOR
    ann_vol = res["net_ret"].std(ddof=1) * np.sqrt(ANNUALIZATION_FACTOR)
    sharpe = ann_ret / ann_vol if ann_vol > 1e-12 else 0.0
    eq = 1.0 + res["cum_strat"]
    max_dd = ((eq - eq.cummax()) / eq.cummax()).min()

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame([
            {"Metric": "Model Tier", "Value": model_label},
            {"Metric": "Annualized Net Return", "Value": f"{ann_ret * 100:.2f}%"},
            {"Metric": "Annualized Net Volatility", "Value": f"{ann_vol * 100:.2f}%"},
            {"Metric": "Net Sharpe Ratio", "Value": f"{sharpe:.2f}"},
            {"Metric": "Max Drawdown", "Value": f"{max_dd * 100:.2f}%"},
            {"Metric": "Transaction Cost (bps)", "Value": f"{cost_bps:.1f}"},
            {"Metric": "OOS Trading Days", "Value": len(res)},
        ]).to_excel(writer, sheet_name="Executive_Summary", index=False)

        for sheet, rel in [
            ("AB_Hypothesis_Tests", "07_backtest/hypothesis_testing_ab_results.csv"),
            ("Feature_Ablation", "07_backtest/feature_block_ablation_results.csv"),
            ("Tax_Ledger", "07_backtest/tax_ledger_summary.csv"),
        ]:
            p = root / rel
            if p.exists():
                pd.read_csv(p).to_excel(writer, sheet_name=sheet, index=False)

        res[["date", "actual", "predicted", "position", "turnover", "net_ret", "cum_strat", "cum_bench"]].to_excel(
            writer, sheet_name="Daily_Trades", index=False
        )
    return buf.getvalue()


def render_app() -> None:
    st.set_page_config(page_title="OBX25 Global Spillover Cockpit", page_icon="🦅", layout="wide")

    st.sidebar.title("🦅 OBX25 Hedge Fund Cockpit")
    st.sidebar.caption("Strict <= 08:45 CET · 25-Constituent Basket · 7-Agent CIO")

    root_str = st.sidebar.text_input(
        "Project Root",
        value=str(resolve_project_root()),
        help="Root folder containing 01_reference..07_backtest and obx_spillovers.duckdb.",
    )
    root = Path(root_str)
    df, source_label = load_feature_data(root)
    if df.empty:
        st.error(f"No feature matrix found in {root}. Run `update_pipeline.py` first.")
        return

    max_d = pd.to_datetime(df["date"]).max()
    st.sidebar.metric("Data Source", source_label, help="Lock-free DuckDB read_only with Parquet fallback.")
    st.sidebar.metric("Trading Days", f"{len(df):,}", f"Latest: {max_d.strftime('%Y-%m-%d')}")

    st.sidebar.divider()
    target_cols = [c for c in ["target_basket_gap_ret", "target_basket_intraday_ret", "target_basket_cc_ret", "target_gap_ret", "target_intraday_ret"] if c in df.columns]
    selected_target = st.sidebar.selectbox(
        "Primary Target",
        options=target_cols,
        index=0,
        help="target_basket_gap_ret captures true 09:00 Oslo auction gaps across all 25 constituents.",
    )
    rolling_mode = st.sidebar.radio("Window Mode", ["Rolling 5Y", "Expanding"], index=0, help="Rolling adapts to structural shifts; Expanding retains full history.") == "Rolling 5Y"
    train_days = st.sidebar.slider("Training Window (Days)", 504, 2016, 1260, 126, help="1,260 trading days = 5 years.")
    cost_bps = st.sidebar.slider("Transaction Cost (bps)", 0.0, 20.0, 5.0, 0.5, help="One-way cost deducted per unit of turnover.")
    threshold_sigma = st.sidebar.slider("Conviction Band (θ × σ_pred)", 0.0, 1.0, 0.25, 0.05, help="No-trade band using strictly trailing training prediction dispersion.")
    l2_alpha = st.sidebar.slider("Ridge Penalty (λ)", 0.1, 200.0, 10.0, 5.0, help="L2 shrinkage applied to standardized predictors.")

    tab_data, tab_wf, tab_ab, tab_vol, tab_agents, tab_export = st.tabs([
        "📊 Data & Diagnostics",
        "🚀 Walk-Forward Modeling",
        "🔬 A/B Hypothesis Testing",
        "📉 Volatility (GARCH-X) & Ablation",
        "🤖 Agent Control Room",
        "📑 Excel Tear-Sheet Export",
    ])

    # TAB 1: DATA & DIAGNOSTICS
    with tab_data:
        st.subheader("Data Architecture, Chronology & Factor Correlations")
        with st.expander("ℹ️ How to interpret Data & Diagnostics + Visual Explainers", expanded=False):
            st.markdown(
                "- **24h Relay Race (`<= 08:45 CET`)**: US closes `22:00 CET` -> Tokyo Nikkei closes `06:00 UTC` -> Brent/FX frozen `08:45 CET` -> Oslo auction uncrosses `09:00 CET`.\n"
                "- **Theater Ticket Counter (Opening Auction)**: Single `09:00` clearing price eliminates continuous bid-ask bounce.\n"
                "- **Two Tax Buckets (*Fritaksmetoden*)**: Physical OBX shares compound at `0%` tax inside an AS; `OBXF` hedges sit in the `22%` corporate bucket."
            )

        preview_cols = [c for c in ["date", "target_basket_gap_ret", "target_basket_intraday_ret", "feat_us_sp500_ret_1d", "feat_asia_nikkei_ret", "feat_com_brent_ret_1d", "feat_us_vix_level", "feat_ctrl_dst_divergence", "feat_ctrl_us_holiday"] if c in df.columns]
        st.dataframe(df[preview_cols].tail(8).sort_values("date", ascending=False), width="stretch", hide_index=True)

        m5_cols = [c for c in MODEL_LADDER["M5_Full_Interactions"] if c in df.columns]
        corrs = df[m5_cols].apply(lambda s: s.corr(df[selected_target])).dropna().sort_values()
        fig_corr = go.Figure(go.Bar(
            x=corrs.values,
            y=corrs.index,
            orientation="h",
            marker=dict(color="#2b5c8f"),
            hovertemplate="<b>%{y}</b>: %{x:+.4f}<extra></extra>",
        ))
        fig_corr.update_layout(title=f"Lead-Lag Pearson Correlation vs. {selected_target}", height=max(420, len(corrs) * 18), margin=dict(l=220, r=20, t=40, b=30))
        st.plotly_chart(fig_corr, width="stretch")

    # TAB 2: WALK-FORWARD MODELING
    with tab_wf:
        st.subheader("Point-in-Time Walk-Forward Strategy Simulator")
        with st.expander("ℹ️ Zero Look-Ahead Protocol & Pre-Open Auction Sizing", expanded=False):
            st.markdown(
                "- Standardization (`z-score`), Ridge fitting, and conviction band (`θ × σ_pred`) are computed strictly inside each training window.\n"
                "- Opening-gap backtests measure overnight information value (`Open_t / Close_{t-1}`); live `08:45 CET` execution applies forecasts to auction limit pricing and proxy hedges."
            )

        tier_choice = st.selectbox("Model Ladder Tier (Strict <= 08:45 CET)", list(MODEL_LADDER.keys()), index=4, help="M4_Plus_Overnight is the empirically optimal parsimonious tier.")
        if st.button("▶️ Run Walk-Forward Simulation", type="primary"):
            res = run_walk_forward(
                df, selected_target, MODEL_LADDER[tier_choice],
                rolling=rolling_mode, train_days=train_days, alpha=l2_alpha,
                cost_bps=cost_bps, threshold_sigma=threshold_sigma,
            )
            st.session_state["wf_res"] = res
            st.session_state["wf_tier"] = tier_choice

        if "wf_res" in st.session_state and not st.session_state["wf_res"].empty:
            res = st.session_state["wf_res"]
            ann_r = res["net_ret"].mean() * ANNUALIZATION_FACTOR
            ann_v = res["net_ret"].std(ddof=1) * np.sqrt(ANNUALIZATION_FACTOR)
            sr = ann_r / ann_v if ann_v > 1e-12 else 0.0
            b_sr = (res["actual"].mean() / (res["actual"].std(ddof=1) + 1e-12)) * np.sqrt(ANNUALIZATION_FACTOR)
            eq = 1.0 + res["cum_strat"]
            mdd = ((eq - eq.cummax()) / eq.cummax()).min()
            hit = float((res["actual"] > 0).eq(res["predicted"] > 0).mean())

            k = st.columns(6)
            k[0].metric("Net Ann. Return", f"{ann_r * 100:.2f}%", help="Annualized mean net return after costs.")
            k[1].metric("Net Sharpe", f"{sr:.2f}", help="Annualized net Sharpe ratio.")
            k[2].metric("Max Drawdown", f"{mdd * 100:.2f}%", help="Worst peak-to-trough equity decline.")
            k[3].metric("Hit Rate", f"{hit * 100:.1f}%", help="Directional sign accuracy.")
            k[4].metric("Benchmark Sharpe", f"{b_sr:.2f}", help="Passive aligned target Sharpe.")
            k[5].metric("Turnover", f"{res['turnover'].sum():.0f}", help="Cumulative position transitions.")

            fig_eq = go.Figure()
            fig_eq.add_trace(go.Scatter(x=res["date"], y=res["cum_strat"] * 100, name=f"{st.session_state['wf_tier']} (Net)", line=dict(color="#2b5c8f", width=2.2)))
            fig_eq.add_trace(go.Scatter(x=res["date"], y=res["cum_bench"] * 100, name="Aligned Benchmark", line=dict(color="#7f8c8d", width=1.4, dash="dot")))
            fig_eq.update_layout(title="Cumulative Out-of-Sample Return (%)", hovermode="x unified", height=420)
            st.plotly_chart(fig_eq, width="stretch")

    # TAB 3: A/B HYPOTHESIS TESTING (100% LIVE COMPUTATION)
    with tab_ab:
        st.subheader("Live Econometric A/B Hypothesis Testing")
        with st.expander("ℹ️ Diebold-Mariano (HAC), Jobson-Korkie Memmel & Pesaran-Timmermann", expanded=False):
            st.markdown(
                "- Computes exact live statistics directly on out-of-sample walk-forward series (zero synthetic or hardcoded numbers).\n"
                "- **DM > 0** ($p < 0.05$): Challenger has significantly lower squared forecast error.\n"
                "- **Memmel z > 0** ($p < 0.05$): Challenger achieves significantly higher net Sharpe ratio."
            )

        ca, cb = st.columns(2)
        base_t = ca.selectbox("Baseline Model (A)", list(MODEL_LADDER.keys()), index=2, help="Benchmark model (e.g., M2_Plus_US).")
        chal_t = cb.selectbox("Challenger Model (B)", list(MODEL_LADDER.keys()), index=4, help="Challenger model (e.g., M4_Plus_Overnight).")

        if st.button("🧪 Run Live A/B Tests", type="primary"):
            res_a = run_walk_forward(df, selected_target, MODEL_LADDER[base_t], rolling=rolling_mode, train_days=train_days, alpha=l2_alpha, cost_bps=cost_bps, threshold_sigma=threshold_sigma)
            res_b = run_walk_forward(df, selected_target, MODEL_LADDER[chal_t], rolling=rolling_mode, train_days=train_days, alpha=l2_alpha, cost_bps=cost_bps, threshold_sigma=threshold_sigma)
            dm_s, dm_p = diebold_mariano_test(res_b["actual"].values, res_a["predicted"].values, res_b["predicted"].values)
            jk_z, jk_p, sr_b, sr_a = jobson_korkie_memmel_test(res_b["net_ret"].values, res_a["net_ret"].values)
            pt_s, pt_p, hit_b = pesaran_timmermann_test(res_b["actual"].values, res_b["predicted"].values)

            m = st.columns(3)
            m[0].metric("Diebold-Mariano (HAC)", f"{dm_s:+.3f}", f"p = {dm_p:.4f}", help="Positive => Challenger has lower MSE.")
            m[1].metric("Memmel Sharpe z-stat", f"{jk_z:+.3f}", f"SR {sr_b:.2f} vs {sr_a:.2f} (p={jk_p:.4f})", help="Tests H0: Sharpe_B == Sharpe_A.")
            m[2].metric("Pesaran-Timmermann", f"{pt_s:+.3f}", f"Hit {hit_b*100:.1f}% (p={pt_p:.4f})", help="Directional timing skill test.")

        ab_csv = root / "07_backtest" / "hypothesis_testing_ab_results.csv"
        if ab_csv.exists():
            st.markdown("#### Pre-Computed Batch A/B Benchmark Table (`07_backtest/hypothesis_testing_ab_results.csv`)")
            st.dataframe(pd.read_csv(ab_csv), width="stretch", hide_index=True)

    # TAB 4: VOLATILITY, MULTI-TARGET, STL/SARIMAX & ABLATION
    with tab_vol:
        st.subheader("GARCH-X(1,1) Volatility, SARIMAX Waterfall & Feature Ablation")
        for title, rel in [
            ("1. GARCH(1,1) vs. GARCH-X(1,1) Out-of-Sample Volatility", "07_backtest/garch_x_volatility_summary.csv"),
            ("2. Multi-Target Semi-Strong Efficiency (Basket vs. Yahoo OBX.OL)", "07_backtest/multi_target_efficiency_summary.csv"),
            ("3. Systematic Feature Block Ablation (@ 5 bps)", "07_backtest/feature_block_ablation_results.csv"),
            ("4. SARIMA vs. SARIMAX Global Spillover Check", "04_diagnostics/sarimax_vs_sarima_summary.csv"),
            ("5. Latest Pre-Open SARIMAX Waterfall Attribution (bps)", "04_diagnostics/latest_waterfall_attribution.csv"),
        ]:
            p = root / rel
            if p.exists():
                st.markdown(f"#### {title}")
                st.dataframe(pd.read_csv(p), width="stretch", hide_index=True)

    # TAB 5: AGENT CONTROL ROOM
    with tab_agents:
        st.subheader("🤖 OBX25 7-Agent Committee Control Room (SIMULATION=True)")
        halt_file = root / "HALT.lock"
        hc1, hc2, hc3 = st.columns([1, 1, 2])
        agent_tier = hc1.selectbox("CIO Model Tier", ["M4_Plus_Overnight", "M5_Full_Interactions"], index=0)
        live_nw = hc2.checkbox("Scan Live Newsweb", value=False, help="Queries Oslo Børs Newsweb API (<=8s timeout).")
        if halt_file.exists():
            if hc3.button("🟢 Disarm HALT.lock"):
                halt_file.unlink(missing_ok=True)
                st.rerun()
            st.error("🚨 EMERGENCY HALT ACTIVE (`HALT.lock` present) — All orders forced to FLAT (0).")
        else:
            if hc3.button("🚨 Arm HALT.lock Kill-Switch"):
                halt_file.write_text("HALTED via Streamlit\n", encoding="utf-8")
                st.rerun()

        if st.button("⚡ Run Pre-Open 7-Agent Cycle", type="primary"):
            from agents.newsweb_agent import NewswebAgent
            from agents.orchestrator import run_preopen_cycle

            items = NewswebAgent().fetch_live_newsweb_headlines() if live_nw else []
            st.session_state["agent_pkt"] = run_preopen_cycle(root, simulation=True, model_tier=agent_tier, headlines=items)

        if "agent_pkt" in st.session_state:
            pkt = st.session_state["agent_pkt"]
            cio = pkt["cio_decision"]
            ac = st.columns(5)
            ac[0].metric("Sentinel", "PASS" if pkt["sentinel"]["passed"] else "FAIL", pkt["sentinel"]["latest_feature_date"])
            ac[1].metric("Regime", pkt["regime"]["tier"], f"VIX {pkt['regime']['vix_level']}")
            ac[2].metric("Quant Forecast", f"{pkt['quant']['forecast_gap_bps']:+.1f} bps", f"Vol {pkt['quant']['garchx_daily_vol_pct']:.2f}%")
            ac[3].metric("CIO Decision", cio["decision"], f"Exp {cio['portfolio_gross_exposure']:.2f}x")
            ac[4].metric("Compliance", "APPROVED" if pkt["compliance"]["approved"] else "FLAT/VETO", f"{pkt['compliance']['final_leverage']:.2f}x")
            st.info(cio["rationale_summary"])
            if cio["basket_allocations"]:
                st.dataframe(pd.DataFrame(cio["basket_allocations"]), width="stretch", hide_index=True)

        for title, rel in [
            ("Paper-Trade Blotter", "07_backtest/paper_trade_blotter.csv"),
            ("Fritaksmetoden vs. Derivatives Tax Ledger", "07_backtest/tax_ledger_summary.csv"),
            ("KS Covariate & 60d DM Drift Audit", "07_backtest/drift_audit_summary.csv"),
        ]:
            p = root / rel
            if p.exists():
                st.markdown(f"#### {title}")
                st.dataframe(pd.read_csv(p).tail(15), width="stretch", hide_index=True)

    # TAB 6: EXCEL TEAR-SHEET EXPORT
    with tab_export:
        st.subheader("📑 Audit-Ready Multi-Tab Excel Tear-Sheet")
        res_for_xlsx = st.session_state.get("wf_res")
        tier_for_xlsx = st.session_state.get("wf_tier", "M4_Plus_Overnight")
        if res_for_xlsx is None or res_for_xlsx.empty:
            res_for_xlsx = run_walk_forward(df, selected_target, MODEL_LADDER[tier_for_xlsx], rolling=rolling_mode, train_days=train_days, alpha=l2_alpha, cost_bps=cost_bps, threshold_sigma=threshold_sigma)
        xlsx_bytes = build_excel_tearsheet(res_for_xlsx, root, tier_for_xlsx, cost_bps)
        st.download_button(
            label="📥 Download Institutional Excel Tear-Sheet (.xlsx)",
            data=xlsx_bytes,
            file_name=f"OBX25_Tearsheet_{datetime.date.today().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
        )


if __name__ == "__main__":
    render_app()
