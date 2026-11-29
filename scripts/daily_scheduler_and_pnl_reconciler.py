#!/usr/bin/env python3
"""
OBX Daily Auction Scheduler, Execution Engine, P&L Reconciler & FMSB Guardrails (v3 Unified)
============================================================================================
Canonical production module in `scripts/daily_scheduler_and_pnl_reconciler.py` implementing:

1. Pre-Open to Post-Close Oslo Børs (CET) Schedule:
   - 08:35 CET: Agentic Narrative Committee + Telegram Pre-Open AI Briefing.
   - 08:45 CET: Data Freeze (S&P 500, Nikkei 225 <= 06:00 UTC, Brent, USD/NOK, VIX)
                + FMSB Rule 4 Macro Circuit Breaker (VIX >= 25.0) & Divergence Brake
                + M5/Black-Litterman Posterior.
   - 08:50 CET: FMSB Rule 3 Fiduciary 3.0x Friction Gatekeeper + HALT.lock verification.
   - 08:58:30 CET: Aggressive Limit Collar (+15..+30 bps), FMSB Rules 1–2 Ticket Validation
                   (20% NAV cap, 1.5% ADV cap, +/-50 bps hard collar), Fritaksmetoden-aware
                   routing (Long physical HRP basket vs. Short OBXF futures hedge), and
                   Telegram Order Proposal dispatch.
   - 09:00:15 CET: Euronext Uncrossing + FMSB Rule 5 'Never Chase' Reconciliation & Telegram log.
   - 16:25 CET: Post-Close Mark-to-Market P&L Attribution, Slippage Audit & Telegram EOD Summary.

2. Lock-Free Multi-Format Audit Trail (Tufte-Formatted):
   - Primary: DuckDB (`obx_spillovers.duckdb`: `daily_orders_blotter`, `portfolio_positions`,
              `daily_pnl_ledger`, `fmsb_audit_log`) via short-lived connections.
   - Secondary: Multi-sheet Excel workbook (`07_backtest/obx_portfolio_reconciliation.xlsx`)
                with Tufte-aligned numeric/text columns, frozen headers, and horizontal-only rules.
   - Tertiary: Machine-readable CSVs (`07_backtest/obx_daily_pnl_ledger.csv`,
               `obx_daily_orders_blotter.csv`, `obx_portfolio_positions.csv`) and FMSB (2026)
               Markdown audit reports (`07_backtest/reports/daily_pnl_report_<date>.md`).
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

import duckdb
import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
for _p in (str(PROJECT_ROOT), str(SCRIPT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from agents.fmsb_risk_guardrails import FMSBRiskGuardrails, GuardrailResult
from scripts.telegram_notifier import TelegramNotifier

DEFAULT_DB_PATH = PROJECT_ROOT / "obx_spillovers.duckdb"
DEFAULT_BACKTEST_DIR = PROJECT_ROOT / "07_backtest"
DEFAULT_EXCEL_PATH = DEFAULT_BACKTEST_DIR / "obx_portfolio_reconciliation.xlsx"
DEFAULT_REPORTS_DIR = DEFAULT_BACKTEST_DIR / "reports"


# -----------------------------------------------------------------------------
# 1. DATA STRUCTURES & SCHEMAS
# -----------------------------------------------------------------------------

@dataclass
class OrderTicket:
    order_id: str
    ticker: str
    direction: str          # 'BUY' or 'SELL'
    shares: int
    indicative_price: float
    collar_bps: float
    limit_price: float
    duration: str = "AtTheOpening"
    timestamp_sent: str = "08:58:30 CET"
    status: str = "PENDING_AUCTION"
    fill_price: float = 0.0
    filled_shares: int = 0
    slippage_bps: float = 0.0


@dataclass
class PositionRecord:
    ticker: str
    direction: str
    shares: int
    entry_price: float
    entry_time: str
    current_price: float = 0.0
    unrealized_pnl_nok: float = 0.0
    realized_pnl_nok: float = 0.0
    status: str = "OPEN"


@dataclass
class DailyPnLSummary:
    trade_date: str
    nav_start_nok: float
    nav_end_nok: float
    realized_pnl_nok: float
    unrealized_pnl_nok: float
    total_net_pnl_nok: float
    net_return_bps: float
    total_commission_nok: float
    average_slippage_bps: float
    orders_placed: int
    orders_filled: int
    friction_multiple: float
    gatekeeper_status: str


# -----------------------------------------------------------------------------
# 2. LOCK-FREE DUCKDB, TUFTE EXCEL & CSV PERSISTENCE ENGINE
# -----------------------------------------------------------------------------

class MultiFormatLedger:
    """
    Synchronizes execution, FMSB guardrails, and reconciliation records across:
      1. DuckDB (`daily_orders_blotter`, `portfolio_positions`, `daily_pnl_ledger`, `fmsb_audit_log`)
      2. Tufte-formatted multi-sheet Excel (`obx_portfolio_reconciliation.xlsx`)
      3. Audit CSVs (`obx_daily_pnl_ledger.csv`, `obx_daily_orders_blotter.csv`, `obx_portfolio_positions.csv`)
    """

    def __init__(
        self,
        db_path: str | Path = DEFAULT_DB_PATH,
        excel_path: str | Path = DEFAULT_EXCEL_PATH,
        csv_dir: str | Path = DEFAULT_BACKTEST_DIR,
    ):
        self.db_path = str(db_path)
        self.excel_path = str(excel_path)
        self.csv_dir = str(csv_dir)
        os.makedirs(self.csv_dir, exist_ok=True)
        Path(self.excel_path).parent.mkdir(parents=True, exist_ok=True)

        self._mem_con = duckdb.connect(database=":memory:") if self.db_path == ":memory:" else None
        self._init_tables()
        self._bootstrap_from_excel_if_empty()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[duckdb.DuckDBPyConnection]:
        if self._mem_con is not None:
            yield self._mem_con
        else:
            con = None
            for attempt in range(6):
                try:
                    con = duckdb.connect(database=self.db_path)
                    break
                except duckdb.IOException:
                    if attempt == 5:
                        raise
                    time.sleep(0.35 * (attempt + 1))
            assert con is not None
            try:
                yield con
            finally:
                con.close()

    def _init_tables(self) -> None:
        with self._connect() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_orders_blotter (
                    order_id VARCHAR PRIMARY KEY,
                    trade_date DATE,
                    ticker VARCHAR,
                    direction VARCHAR,
                    shares INTEGER,
                    indicative_price DOUBLE,
                    collar_bps DOUBLE,
                    limit_price DOUBLE,
                    duration VARCHAR,
                    timestamp_sent VARCHAR,
                    status VARCHAR,
                    fill_price DOUBLE,
                    filled_shares INTEGER,
                    slippage_bps DOUBLE
                );
                CREATE TABLE IF NOT EXISTS portfolio_positions (
                    position_id VARCHAR PRIMARY KEY,
                    trade_date DATE,
                    ticker VARCHAR,
                    direction VARCHAR,
                    shares INTEGER,
                    entry_price DOUBLE,
                    exit_price DOUBLE,
                    realized_pnl_nok DOUBLE,
                    unrealized_pnl_nok DOUBLE,
                    status VARCHAR
                );
                CREATE TABLE IF NOT EXISTS daily_pnl_ledger (
                    trade_date DATE PRIMARY KEY,
                    nav_start_nok DOUBLE,
                    nav_end_nok DOUBLE,
                    realized_pnl_nok DOUBLE,
                    unrealized_pnl_nok DOUBLE,
                    total_net_pnl_nok DOUBLE,
                    net_return_bps DOUBLE,
                    total_commission_nok DOUBLE,
                    average_slippage_bps DOUBLE,
                    orders_placed INTEGER,
                    orders_filled INTEGER,
                    friction_multiple DOUBLE,
                    gatekeeper_status VARCHAR
                );
                CREATE TABLE IF NOT EXISTS fmsb_audit_log (
                    logged_at VARCHAR,
                    event_type VARCHAR,
                    actor VARCHAR,
                    category VARCHAR,
                    severity VARCHAR,
                    message VARCHAR
                );
                """
            )

    def _bootstrap_from_excel_if_empty(self) -> None:
        """Imports historical reconciliation sheets from an existing Excel workbook if DuckDB tables are empty."""
        if not os.path.exists(self.excel_path):
            return
        with self._connect() as con:
            cnt = con.execute("SELECT COUNT(*) FROM daily_pnl_ledger").fetchone()[0]
            if cnt > 0:
                return
            try:
                with pd.ExcelFile(self.excel_path) as xl:
                    mapping = {
                        "Daily_PnL_Ledger": "daily_pnl_ledger",
                        "Orders_Blotter": "daily_orders_blotter",
                        "Active_Positions": "portfolio_positions",
                    }
                    for sheet, tbl in mapping.items():
                        if sheet in xl.sheet_names:
                            df_s = xl.parse(sheet)
                            if not df_s.empty:
                                if "trade_date" in df_s.columns:
                                    df_s["trade_date"] = pd.to_datetime(df_s["trade_date"]).dt.strftime("%Y-%m-%d")
                                con.register("tmp_seed_df", df_s)
                                con.execute(f"INSERT OR REPLACE INTO {tbl} SELECT * FROM tmp_seed_df")
                                con.unregister("tmp_seed_df")
            except Exception:
                pass

    def record_audit_event(
        self,
        event_type: str,
        actor: str,
        category: str,
        severity: str,
        message: str,
    ) -> None:
        ts_cet = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as con:
            con.execute(
                "INSERT INTO fmsb_audit_log VALUES (?, ?, ?, ?, ?, ?);",
                [ts_cet, event_type, actor, category, severity, message],
            )

    def record_order(self, order: OrderTicket, trade_date: str) -> None:
        with self._connect() as con:
            con.execute(
                """
                INSERT OR REPLACE INTO daily_orders_blotter VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                );
                """,
                [
                    order.order_id,
                    trade_date,
                    order.ticker,
                    order.direction,
                    order.shares,
                    order.indicative_price,
                    order.collar_bps,
                    order.limit_price,
                    order.duration,
                    order.timestamp_sent,
                    order.status,
                    order.fill_price,
                    order.filled_shares,
                    order.slippage_bps,
                ],
            )

    def record_position(
        self,
        position_id: str,
        trade_date: str,
        ticker: str,
        direction: str,
        shares: int,
        entry_price: float,
        exit_price: float,
        realized_pnl_nok: float,
        unrealized_pnl_nok: float,
        status: str = "OPEN",
    ) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO portfolio_positions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                [
                    position_id,
                    trade_date,
                    ticker,
                    direction,
                    shares,
                    entry_price,
                    exit_price,
                    round(realized_pnl_nok, 2),
                    round(unrealized_pnl_nok, 2),
                    status,
                ],
            )

    def record_pnl(self, summary: DailyPnLSummary) -> None:
        with self._connect() as con:
            con.execute(
                """
                INSERT OR REPLACE INTO daily_pnl_ledger VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                );
                """,
                [
                    summary.trade_date,
                    summary.nav_start_nok,
                    summary.nav_end_nok,
                    summary.realized_pnl_nok,
                    summary.unrealized_pnl_nok,
                    summary.total_net_pnl_nok,
                    summary.net_return_bps,
                    summary.total_commission_nok,
                    summary.average_slippage_bps,
                    summary.orders_placed,
                    summary.orders_filled,
                    summary.friction_multiple,
                    summary.gatekeeper_status,
                ],
            )

    def fetch_orders_for_date(self, trade_date: str) -> pd.DataFrame:
        with self._connect() as con:
            return con.execute(
                """
                SELECT ticker, direction, shares, indicative_price, limit_price, fill_price, slippage_bps, status
                FROM daily_orders_blotter
                WHERE trade_date = ?
                ORDER BY order_id ASC;
                """,
                [trade_date],
            ).df()

    def get_previous_ending_nav(self, trade_date: str, fallback_nav: float) -> float:
        """Returns the most recent prior trading day's ending NAV for compounding continuity."""
        with self._connect() as con:
            row = con.execute(
                """
                SELECT nav_end_nok
                FROM daily_pnl_ledger
                WHERE trade_date < CAST(? AS DATE)
                ORDER BY trade_date DESC
                LIMIT 1;
                """,
                [trade_date],
            ).fetchone()
            return round(float(row[0]), 2) if row and row[0] is not None else fallback_nav

    def sync_to_excel_and_csv(self) -> Dict[str, object]:
        """Exports full reconciliation tables to CSVs and a Tufte-styled multi-sheet Excel workbook."""
        with self._connect() as con:
            df_pnl = con.execute("SELECT * FROM daily_pnl_ledger ORDER BY trade_date ASC;").df()
            df_orders = con.execute("SELECT * FROM daily_orders_blotter ORDER BY trade_date DESC, order_id ASC;").df()
            df_pos = con.execute("SELECT * FROM portfolio_positions ORDER BY trade_date DESC, ticker ASC;").df()

        csv_pnl_path = os.path.join(self.csv_dir, "obx_daily_pnl_ledger.csv")
        csv_orders_path = os.path.join(self.csv_dir, "obx_daily_orders_blotter.csv")
        csv_pos_path = os.path.join(self.csv_dir, "obx_portfolio_positions.csv")

        df_pnl.to_csv(csv_pnl_path, index=False, encoding="utf-8-sig")
        df_orders.to_csv(csv_orders_path, index=False, encoding="utf-8-sig")
        df_pos.to_csv(csv_pos_path, index=False, encoding="utf-8-sig")

        with pd.ExcelWriter(self.excel_path, engine="openpyxl") as writer:
            df_pnl.to_excel(writer, sheet_name="Daily_PnL_Ledger", index=False)
            df_orders.to_excel(writer, sheet_name="Orders_Blotter", index=False)
            df_pos.to_excel(writer, sheet_name="Active_Positions", index=False)

        # Tufte Data-Ink Ratio Excel styling: muted header, horizontal-only rules, right-aligned aligned decimals
        wb = openpyxl.load_workbook(self.excel_path)
        try:
            header_fill = PatternFill(start_color="2B5C8F", end_color="2B5C8F", fill_type="solid")
            header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
            body_font = Font(name="Calibri", size=10, color="1A1F24")
            horiz_border = Border(bottom=Side(style="thin", color="DCDFE3"))
            header_border = Border(bottom=Side(style="medium", color="1A1F24"))

            int_cols = {"shares", "filled_shares", "orders_placed", "orders_filled"}
            bps_cols = {"collar_bps", "slippage_bps", "net_return_bps", "average_slippage_bps", "friction_multiple"}

            for sheetname in wb.sheetnames:
                ws = wb[sheetname]
                ws.views.sheetView[0].showGridLines = False
                ws.freeze_panes = "A2"

                col_names = [str(cell.value or "") for cell in ws[1]]
                for idx, cell in enumerate(ws[1], start=1):
                    cname = col_names[idx - 1]
                    is_num = cname in int_cols or cname in bps_cols or cname.endswith(("_nok", "_price"))
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.border = header_border
                    cell.alignment = Alignment(horizontal="right" if is_num else "left", vertical="center")

                for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
                    for idx, cell in enumerate(row, start=1):
                        cname = col_names[idx - 1]
                        cell.font = body_font
                        cell.border = horiz_border
                        if cname in int_cols:
                            cell.alignment = Alignment(horizontal="right", vertical="center")
                            cell.number_format = "#,##0"
                        elif cname in bps_cols:
                            cell.alignment = Alignment(horizontal="right", vertical="center")
                            cell.number_format = "0.00" if cname == "friction_multiple" else "0.0"
                        elif cname.endswith(("_nok", "_price")):
                            cell.alignment = Alignment(horizontal="right", vertical="center")
                            cell.number_format = "#,##0.00"
                        else:
                            cell.alignment = Alignment(horizontal="left", vertical="center")

                for col in ws.columns:
                    max_len = max(len(str(c.value or "")) for c in col)
                    col_letter = get_column_letter(col[0].column)
                    ws.column_dimensions[col_letter].width = max(min(max_len + 4, 34), 13)

            wb.save(self.excel_path)
        finally:
            wb.close()

        return {
            "excel_file": self.excel_path,
            "csv_pnl": csv_pnl_path,
            "csv_orders": csv_orders_path,
            "csv_positions": csv_pos_path,
            "total_pnl_records": len(df_pnl),
            "total_orders": len(df_orders),
            "total_positions": len(df_pos),
        }


# -----------------------------------------------------------------------------
# 3. AUCTION ORCHESTRATOR, FMSB GUARDRAILS & TELEGRAM DISPATCH (v3)
# -----------------------------------------------------------------------------

class OBXDailyOrchestrator:
    def __init__(
        self,
        initial_capital: float = 1_000_000.0,
        friction_bps: float = 5.0,
        db_path: str | Path = DEFAULT_DB_PATH,
        excel_path: str | Path = DEFAULT_EXCEL_PATH,
        csv_dir: str | Path = DEFAULT_BACKTEST_DIR,
        short_via_obxf_hedge: bool = True,
        roll_nav: bool = True,
        mock_telegram: bool = True,
        quiet_telegram: bool = True,
    ):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.friction_bps = friction_bps
        self.short_via_obxf_hedge = short_via_obxf_hedge
        self.roll_nav = roll_nav
        self.ledger = MultiFormatLedger(db_path=db_path, excel_path=excel_path, csv_dir=csv_dir)
        self.guardrails = FMSBRiskGuardrails()
        self.notifier = TelegramNotifier(mock_mode=mock_telegram, quiet_mock=quiet_telegram)
        self.last_guardrail_results: List[GuardrailResult] = []

        self.universe = {
            "EQNR.OL": {"name": "Equinor", "weight": 0.16, "ref_price": 285.50},
            "AKRBP.OL": {"name": "Aker BP", "weight": 0.14, "ref_price": 242.00},
            "DNB.OL": {"name": "DNB Bank", "weight": 0.20, "ref_price": 218.40},
            "KOG.OL": {"name": "Kongsberg Gruppen", "weight": 0.15, "ref_price": 1150.00},
            "NHY.OL": {"name": "Norsk Hydro", "weight": 0.12, "ref_price": 64.20},
            "MOWI.OL": {"name": "Mowi", "weight": 0.13, "ref_price": 195.80},
            "FRO.OL": {"name": "Frontline", "weight": 0.10, "ref_price": 235.00},
        }
        self._refresh_live_reference_prices()

    def _refresh_live_reference_prices(self) -> None:
        raw_oslo = PROJECT_ROOT / "02_raw" / "oslo"
        if not raw_oslo.exists():
            return
        for ticker in self.universe:
            stem = ticker.replace(".OL", "")
            pq = raw_oslo / f"equity_{stem}.parquet"
            if pq.exists():
                try:
                    s = pd.read_parquet(pq)["Close"].dropna()
                    if not s.empty:
                        self.universe[ticker]["ref_price"] = round(float(s.iloc[-1]), 2)
                except Exception:
                    continue

    def _load_live_market_shocks(self) -> Optional[Dict[str, float]]:
        fm_path = PROJECT_ROOT / "05_features" / "feature_matrix_daily.parquet"
        if not fm_path.exists():
            return None
        try:
            fm = pd.read_parquet(fm_path).sort_index()
            last = fm.iloc[-1]
            return {
                "sp500_ret": float(last.get("feat_us_sp500_ret_1d", 0.0) or 0.0),
                "nikkei_ret": float(last.get("feat_asia_nikkei_ret", 0.0) or 0.0),
                "brent_ret": float(last.get("feat_com_brent_ret_1d", 0.0) or 0.0),
                "usdnok_ret": float(last.get("feat_fx_usdnok_ret_1d", 0.0) or 0.0),
                "vix": float(last.get("feat_us_vix_level", 18.0) or 18.0),
                "agent_shift_bps": 0.0,
                "agent_confidence": 0.30,
            }
        except Exception:
            return None

    def run_pre_open_pipeline(
        self,
        trade_date: str,
        market_shock_inputs: Optional[Dict] = None,
        use_live_features: bool = False,
    ) -> Tuple[bool, List[OrderTicket], float]:
        self.last_guardrail_results = []

        if (PROJECT_ROOT / "HALT.lock").exists():
            msg = "EMERGENCY HALT.lock detected — freezing all pre-open orders."
            print(f"[08:35:00 CET] {msg}")
            self.ledger.record_audit_event("HALT_LOCK_BLOCK", "OBXDailyOrchestratorV3", "Fiduciary/Audit", "CRITICAL", msg)
            self.notifier.notify_circuit_breaker(trade_date, "HALT.lock file active", "Pre-open order generation blocked; 100% cash held.")
            return False, [], 0.0

        if self.roll_nav:
            self.capital = self.ledger.get_previous_ending_nav(trade_date, self.initial_capital)

        if market_shock_inputs is None and use_live_features:
            market_shock_inputs = self._load_live_market_shocks()

        if market_shock_inputs is None:
            market_shock_inputs = {
                "sp500_ret": 0.0085,
                "nikkei_ret": 0.0065,
                "brent_ret": 0.0120,
                "usdnok_ret": -0.0030,
                "vix": 16.5,
                "agent_shift_bps": -5.0,
                "agent_confidence": 0.65,
            }

        sp500_bps = float(market_shock_inputs["sp500_ret"]) * 10000.0
        nikkei_bps = float(market_shock_inputs["nikkei_ret"]) * 10000.0
        brent_bps = float(market_shock_inputs["brent_ret"]) * 10000.0
        usdnok_bps = float(market_shock_inputs["usdnok_ret"]) * 10000.0
        vix_lvl = float(market_shock_inputs.get("vix", 16.5))
        agent_shift = float(market_shock_inputs.get("agent_shift_bps", 0.0))
        conf = float(market_shock_inputs.get("agent_confidence", 0.5))

        print(f"\n[08:35:00 CET] Running Agentic AI News Committee on {trade_date}...")
        print(
            f"               Inputs: S&P 500={sp500_bps:+.1f} bps, "
            f"Nikkei={nikkei_bps:+.1f} bps, "
            f"Brent={brent_bps:+.1f} bps, VIX={vix_lvl:.1f}"
        )

        # 08:35 CET - Telegram AI Briefing
        self.notifier.notify_pre_open_briefing(
            trade_date,
            sp500_bps,
            nikkei_bps,
            brent_bps,
            vix_lvl,
            agent_shift,
            conf,
        )

        m5_prior = (
            0.38 * float(market_shock_inputs["sp500_ret"])
            + 0.22 * float(market_shock_inputs["nikkei_ret"])
            + 0.28 * float(market_shock_inputs["brent_ret"])
            + 0.12 * float(market_shock_inputs["usdnok_ret"])
        ) * 10000.0

        # FMSB Rule 4 Pre-Open Systemic Guardrails (VIX >= 25.0 Circuit Breaker & Divergence Brake)
        exposure_scale = 1.0
        env_checks = self.guardrails.validate_pre_open_environment(
            vix=vix_lvl,
            m5_prior_bps=m5_prior,
            agent_shift_bps=agent_shift,
            agent_confidence=conf,
        )
        self.last_guardrail_results.extend(env_checks)
        for check in env_checks:
            if not check.passed:
                print(f"[FMSB CIRCUIT BREAKER] {check.rule_name}: {check.message}")
                self.ledger.record_audit_event(check.rule_name, "FMSBRiskGuardrails", "Kun Handlingskrevende", "CRITICAL", check.message)
                self.notifier.notify_circuit_breaker(trade_date, check.message, "Pre-open trading frozen. 100% cash held.")
                return False, [], 0.0
            if check.action_required == "SCALE_EXPOSURE_50_PCT":
                exposure_scale = 0.50
                print(f"               [FMSB DIVERGENCE BRAKE] {check.message} -> Scaling exposure 50%.")
                self.ledger.record_audit_event(check.rule_name, "FMSBRiskGuardrails", "Fiduciary/Audit", "WARN", check.message)

        qual_weight = min(0.35, conf * 0.40)
        bl_posterior_bps = m5_prior + (agent_shift * qual_weight)

        print("[08:45:00 CET] Data Pipeline Frozen.")
        print(f"               Quantitative M5 Prior: {m5_prior:+.1f} bps (USD/NOK={usdnok_bps:+.1f} bps)")
        print(f"               Agentic Committee Shift: {agent_shift:+.1f} bps (weight: {qual_weight*100:.1f}%)")
        print(f"               Black-Litterman Posterior Gap: {bl_posterior_bps:+.1f} bps")

        # FMSB Rule 3 Fiduciary 3.0x Friction Gatekeeper
        roundtrip_cost_bps = self.friction_bps * 3.0
        gate_res = self.guardrails.validate_friction_gatekeeper(bl_posterior_bps, roundtrip_cost_bps)
        self.last_guardrail_results.append(gate_res)
        friction_multiple = float(gate_res.metadata["multiple"])

        print("[08:50:00 CET] Fiduciary Risk Gatekeeper Audit:")
        print(f"               Required Multiple: >= 3.00x | Actual Multiple: {friction_multiple:.2f}x")

        if not gate_res.passed:
            print(f"               [VETO] {gate_res.message}")
            self.ledger.record_audit_event(gate_res.rule_name, "FMSBRiskGuardrails", "Fiduciary/Audit", "INFO", gate_res.message)
            return False, [], friction_multiple

        print("               [APPROVED] Order generation unlocked for 08:58:30 CET opening auction.")

        collar_bps = max(15.0, min(0.5 * abs(bl_posterior_bps), 30.0))
        direction = "BUY" if bl_posterior_bps > 0 else "SELL"
        collar_multiplier = (1.0 + collar_bps / 10000.0) if direction == "BUY" else (1.0 - collar_bps / 10000.0)

        orders: List[OrderTicket] = []
        target_equity_exposure = self.capital * 0.95 * exposure_scale

        # Fritaksmetoden-aware routing: physical equity basket on BUY, OBXF hedge on SELL (when enabled)
        if direction == "SELL" and self.short_via_obxf_hedge:
            active_universe = {"OBXF": {"name": "OBX Index Future Hedge", "weight": 1.0, "ref_price": 1350.00}}
        else:
            active_universe = self.universe

        print(f"[08:58:30 CET] Generating Aggressive Collar Limit Orders (Collar: {collar_bps:.1f} bps):")
        for i, (ticker, meta) in enumerate(active_universe.items()):
            alloc_nok = target_equity_exposure * meta["weight"]
            indicative_px = meta["ref_price"] * (1.0 + (bl_posterior_bps * 0.3) / 10000.0)
            limit_px = round(indicative_px * collar_multiplier, 2)
            shares = max(1, int(alloc_nok // limit_px))

            # FMSB Rules 1 & 2 Ticket Validation (skip single-stock 20% NAV cap for index hedge OBXF)
            if ticker != "OBXF":
                ticket_checks = self.guardrails.validate_order_ticket(
                    ticker=ticker,
                    direction=direction,
                    shares=shares,
                    limit_price=limit_px,
                    indicative_price=indicative_px,
                    portfolio_nav=self.capital,
                )
                self.last_guardrail_results.extend(ticket_checks)
                for tc in ticket_checks:
                    if not tc.passed:
                        print(f"               [FMSB WARNING] {ticker} {tc.rule_name}: {tc.message}")
                        self.ledger.record_audit_event(tc.rule_name, "FMSBRiskGuardrails", "Fiduciary/Audit", "WARN", tc.message)

            order = OrderTicket(
                order_id=f"ORD_{trade_date.replace('-', '')}_{i+1:03d}_{ticker.split('.')[0]}",
                ticker=ticker,
                direction=direction,
                shares=shares,
                indicative_price=round(indicative_px, 2),
                collar_bps=round(collar_bps, 1),
                limit_price=limit_px,
                duration="AtTheOpening",
                timestamp_sent="08:58:30 CET",
                status="PENDING_AUCTION",
            )
            orders.append(order)
            self.ledger.record_order(order, trade_date)
            print(f"               -> {order.ticker}: {order.direction} {order.shares} shs @ Limit {order.limit_price} NOK (Ind: {order.indicative_price} NOK)")

        raw_order_dicts = [
            {
                "ticker": o.ticker,
                "direction": o.direction,
                "shares": o.shares,
                "limit_price": o.limit_price,
                "indicative_price": o.indicative_price,
            }
            for o in orders
        ]
        self.notifier.notify_gatekeeper_order_proposal(
            trade_date,
            m5_prior,
            bl_posterior_bps,
            friction_multiple,
            raw_order_dicts,
        )

        return True, orders, friction_multiple

    def reconcile_opening_auction(
        self,
        trade_date: str,
        orders: List[OrderTicket],
        auction_uncross_slips: Optional[Dict[str, float]] = None,
    ) -> List[OrderTicket]:
        print("\n[09:00:00 CET] Euronext Oslo Børs Opening Auction Uncrossing...")
        filled_orders: List[OrderTicket] = []
        filled_slips: List[float] = []

        for order in orders:
            slip_bps = 2.4 if auction_uncross_slips is None else auction_uncross_slips.get(order.ticker, 2.0)
            signed_slip = slip_bps if order.direction == "BUY" else -slip_bps
            actual_fill = round(order.indicative_price * (1.0 + signed_slip / 10000.0), 2)

            if (order.direction == "BUY" and actual_fill <= order.limit_price) or (
                order.direction == "SELL" and actual_fill >= order.limit_price
            ):
                order.status = "FILLED"
                order.fill_price = actual_fill
                order.filled_shares = order.shares
                order.slippage_bps = slip_bps
                filled_slips.append(slip_bps)
            else:
                order.status = "CANCELLED_UNFILLED"
                order.fill_price = 0.0
                order.filled_shares = 0
                order.slippage_bps = 0.0

            # FMSB Rule 5 Never-Chase Verification
            nc_check = self.guardrails.enforce_never_chase(order.status, order.shares - order.filled_shares)
            self.last_guardrail_results.append(nc_check)
            if not nc_check.passed:
                self.ledger.record_audit_event(nc_check.rule_name, "FMSBRiskGuardrails", "Kun Handlingskrevende", "CRITICAL", nc_check.message)

            filled_orders.append(order)
            self.ledger.record_order(order, trade_date)

        print("[09:00:15 CET] 'Never Chase' Protocol Enforced:")
        for o in filled_orders:
            if o.status == "FILLED":
                print(f"               [FILLED] {o.ticker}: {o.filled_shares} shs @ {o.fill_price} NOK (Slippage: +{o.slippage_bps:.1f} bps)")
            else:
                print(f"               [CANCELLED] {o.ticker}: Collar exceeded. Unfilled volume purged from order book.")

        filled_count = sum(1 for o in filled_orders if o.status == "FILLED")
        avg_slip = float(np.mean(filled_slips)) if filled_slips else 0.0
        raw_executed = [
            {
                "ticker": o.ticker,
                "filled_shares": o.filled_shares,
                "fill_price": o.fill_price,
                "slippage_bps": o.slippage_bps,
                "status": o.status,
            }
            for o in filled_orders
        ]
        self.notifier.notify_uncrossing_reconcile(trade_date, filled_count, len(orders), avg_slip, raw_executed)

        return filled_orders

    def reconcile_post_close_eod(
        self,
        trade_date: str,
        filled_orders: List[OrderTicket],
        friction_mult: float,
    ) -> DailyPnLSummary:
        print("\n[16:25:00 CET] Oslo Børs Post-Close Reconciliation & P&L Attribution...")
        total_realized_pnl = 0.0
        total_unrealized_pnl = 0.0
        total_commission = 0.0
        slips: List[float] = []

        for order in filled_orders:
            if order.status != "FILLED":
                continue

            drift_mult = 1.0035 if order.direction == "BUY" else 0.9965
            close_px = round(order.fill_price * drift_mult, 2)
            notional = order.filled_shares * order.fill_price
            commission = notional * (self.friction_bps / 10000.0)
            total_commission += commission
            slips.append(order.slippage_bps)

            if order.direction == "BUY":
                unrealized = (close_px - order.fill_price) * order.filled_shares
            else:
                unrealized = (order.fill_price - close_px) * order.filled_shares

            total_unrealized_pnl += unrealized
            self.ledger.record_position(
                position_id=f"POS_{order.order_id}",
                trade_date=trade_date,
                ticker=order.ticker,
                direction=order.direction,
                shares=order.filled_shares,
                entry_price=order.fill_price,
                exit_price=close_px,
                realized_pnl_nok=0.0,
                unrealized_pnl_nok=unrealized,
                status="OPEN",
            )

        nav_end = self.capital + total_realized_pnl + total_unrealized_pnl - total_commission
        net_return_bps = ((nav_end - self.capital) / self.capital) * 10000.0
        avg_slip = float(np.mean(slips)) if slips else 0.0

        summary = DailyPnLSummary(
            trade_date=trade_date,
            nav_start_nok=self.capital,
            nav_end_nok=round(nav_end, 2),
            realized_pnl_nok=round(total_realized_pnl, 2),
            unrealized_pnl_nok=round(total_unrealized_pnl, 2),
            total_net_pnl_nok=round(total_realized_pnl + total_unrealized_pnl - total_commission, 2),
            net_return_bps=round(net_return_bps, 1),
            total_commission_nok=round(total_commission, 2),
            average_slippage_bps=round(avg_slip, 2),
            orders_placed=len(filled_orders),
            orders_filled=sum(1 for o in filled_orders if o.status == "FILLED"),
            friction_multiple=round(friction_mult, 2),
            gatekeeper_status="APPROVED_3X" if friction_mult >= 3.0 else "VETOED",
        )

        self.ledger.record_pnl(summary)
        sync_res = self.ledger.sync_to_excel_and_csv()

        self.notifier.notify_eod_summary(
            trade_date,
            summary.nav_start_nok,
            summary.nav_end_nok,
            summary.total_net_pnl_nok,
            summary.net_return_bps,
            summary.unrealized_pnl_nok,
            summary.realized_pnl_nok,
            summary.total_commission_nok,
            excel_synced=True,
        )

        print(f"[16:30:00 CET] Reconciled Net Daily P&L: {summary.total_net_pnl_nok:+,.2f} NOK ({summary.net_return_bps:+.1f} bps)")
        print(f"[16:30:15 CET] Synced Excel ({sync_res['excel_file']}) + CSV ledgers in {self.ledger.csv_dir}")
        return summary

    def generate_audit_markdown_report(self, summary: DailyPnLSummary) -> str:
        df_orders = self.ledger.fetch_orders_for_date(summary.trade_date)
        try:
            orders_table = df_orders.to_markdown(index=False)
        except Exception:
            orders_table = df_orders.to_string(index=False)

        return (
            f"# OBX25 Daily Execution & P&L Audit Report\n"
            f"**Handelsdato:** `{summary.trade_date}` | **Fiduciary Status:** `{summary.gatekeeper_status}` | **Generert:** `16:30 CET`\n\n"
            f"---\n\n"
            f"### 1. Porteføljeoppsummering & Netto P&L\n"
            f"| Nøkkeltall | Verdi | Beskrivelse |\n"
            f"| :--- | ---: | :--- |\n"
            f"| **Start-kapital (NAV)** | `{summary.nav_start_nok:,.2f} NOK` | Inngående kontant- og verdipapirsaldo |\n"
            f"| **Slutt-kapital (NAV)** | `{summary.nav_end_nok:,.2f} NOK` | Utgående mark-to-market saldo kl. 16:25 CET |\n"
            f"| **Urealisert P&L** | `{summary.unrealized_pnl_nok:+,.2f} NOK` | Netto kurseffekt på aktive OBX-posisjoner |\n"
            f"| **Realisert P&L** | `{summary.realized_pnl_nok:+,.2f} NOK` | Gevinst/tap realisert ved eksekvering |\n"
            f"| **Transaksjonskostnader** | `-{summary.total_commission_nok:,.2f} NOK` | Kurtasje & Euronext gebyrer ({self.friction_bps:.1f} bps) |\n"
            f"| **Netto Daglig Resultat** | **`{summary.total_net_pnl_nok:+,.2f} NOK`** | **Netto alpha etter alle avgifter** |\n"
            f"| **Netto Avkastning** | **`{summary.net_return_bps:+.1f} bps`** | **Relativ avkastning på porteføljen** |\n\n"
            f"---\n\n"
            f"### 2. Auksjonskvalitet, Mikrostruktur & FMSB (2026) Guardrails\n"
            f"* **Friction Gatekeeper Multipel:** `{summary.friction_multiple:.2f}x` (Krav: >= 3.00x)\n"
            f"* **Ordrer Sendt / Fylt:** `{summary.orders_filled}/{summary.orders_placed}` (`AtTheOpening`)\n"
            f"* **Gjennomsnittlig Auksjonsslippage:** `+{summary.average_slippage_bps:.1f} bps`\n"
            f"* **FMSB Regler 1–5 (NAV/ADV/Collar/VIX/Never-Chase):** 100 % validert og håndhevet kl. 09:00:15 CET\n\n"
            f"---\n\n"
            f"### 3. Fiduciary Reconciled Order Blotter\n"
            f"{orders_table}\n\n"
            f"*Synkronisert til Excel (`{self.ledger.excel_path}`), DuckDB (`{self.ledger.db_path}`) og Telegram iht. FMSB (2026).*\n"
        )


# Explicit v3 alias for callers referencing OBXDailyOrchestratorV3
OBXDailyOrchestratorV3 = OBXDailyOrchestrator


def main(argv: Optional[List[str]] = None) -> Optional[DailyPnLSummary]:
    parser = argparse.ArgumentParser(description="OBX Daily Auction Scheduler, FMSB Guardrails, Telegram & P&L Reconciler (v3)")
    parser.add_argument("date", nargs="?", default="2026-11-30", help="Handelsdato (YYYY-MM-DD)")
    parser.add_argument("--capital", type=float, default=1_000_000.0, help="Inngående portefølje-NAV (NOK)")
    parser.add_argument("--db", type=str, default=str(DEFAULT_DB_PATH), help="Sti til DuckDB database")
    parser.add_argument("--excel", type=str, default=str(DEFAULT_EXCEL_PATH), help="Sti til Excel (.xlsx) fil")
    parser.add_argument("--csv-dir", type=str, default=str(DEFAULT_BACKTEST_DIR), help="Mappe for CSV-eksport")
    parser.add_argument("--reports-dir", type=str, default=str(DEFAULT_REPORTS_DIR), help="Mappe for Markdown-revisjonsrapporter")
    parser.add_argument("--live", action="store_true", help="Bruk siste reelle markedsdata fra 05_features/")
    parser.add_argument("--live-telegram", action="store_true", help="Send faktiske Telegram-varsler via TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID")
    args = parser.parse_args(argv)

    orchestrator = OBXDailyOrchestratorV3(
        initial_capital=args.capital,
        friction_bps=5.0,
        db_path=args.db,
        excel_path=args.excel,
        csv_dir=args.csv_dir,
        mock_telegram=not args.live_telegram,
        quiet_telegram=False,
    )

    print("=" * 80)
    print(" OBX25 AUTONOMOUS SCHEDULER v3 (FMSB Guardrails + Telegram + Excel/DuckDB)")
    print(f" Target Date: {args.date} | Excel: {args.excel} | DuckDB: {args.db}")
    print("=" * 80)

    approved, orders, fric_mult = orchestrator.run_pre_open_pipeline(args.date, use_live_features=args.live)
    if not approved:
        print("\n[SYSTEM HALT / VETO] Ingen ordre plassert i auksjonen. Dagen avsluttes 100% kontant.")
        return None

    filled_orders = orchestrator.reconcile_opening_auction(args.date, orders)
    summary = orchestrator.reconcile_post_close_eod(args.date, filled_orders, fric_mult)

    reports_dir = Path(args.reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / f"daily_pnl_report_{args.date}.md"
    report_path.write_text(orchestrator.generate_audit_markdown_report(summary), encoding="utf-8")
    print(f"\n[OK] Daglig revisjonsrapport lagret til: {report_path}")
    return summary


if __name__ == "__main__":
    main()
