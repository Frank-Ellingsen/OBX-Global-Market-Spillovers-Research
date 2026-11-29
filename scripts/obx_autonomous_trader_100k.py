#!/usr/bin/env python3
"""
OBX25 Autonomous Trading Engine & P&L Reconciler (100k NOK Start Portfolio Sleeve)
==================================================================================
Start Portfolio: 100 000.00 NOK
Start Date:      2026-11-30 (Mandag)
Universe:        OBX25 Top 7 Core Basket (HRP Cluster Allocation)
Fiduciary Std:   FMSB (2026) AI in Trading Guardrails & Euronext Call Auction Rules
Output Formats:
  - DuckDB (`obx_spillovers.duckdb`: `daily_orders_blotter_100k`,
            `portfolio_positions_100k`, `daily_pnl_ledger_100k`, `fmsb_audit_log`)
  - Tufte-styled Excel (`07_backtest/obx_portfolio_reconciliation_100k.xlsx`)
  - Audit CSVs (`07_backtest/100k_sleeve/obx_*.csv`)
  - FMSB Markdown Report (`07_backtest/reports/daily_pnl_report_100k_<date>.md`)
  - Telegram Alerts (`scripts/telegram_notifier.py`, stdlib `urllib.request`)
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
from typing import Dict, Iterator, List, Optional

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
DEFAULT_100K_CSV_DIR = DEFAULT_BACKTEST_DIR / "100k_sleeve"
DEFAULT_100K_EXCEL_PATH = DEFAULT_BACKTEST_DIR / "obx_portfolio_reconciliation_100k.xlsx"
DEFAULT_REPORTS_DIR = DEFAULT_BACKTEST_DIR / "reports"


# -----------------------------------------------------------------------------
# 1. DATA STRUCTURES & SCHEMAS
# -----------------------------------------------------------------------------

@dataclass
class OrderTicket:
    order_id: str
    trade_date: str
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
    position_id: str
    trade_date: str
    ticker: str
    direction: str
    shares: int
    entry_price: float
    exit_price: float
    realized_pnl_nok: float
    unrealized_pnl_nok: float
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
# 2. LOCK-FREE MULTI-FORMAT PERSISTENCE FOR 100K SLEEVE
# -----------------------------------------------------------------------------

class MultiFormatLedger100k:
    """
    Lock-free persistence engine writing the 100,000 NOK autonomous sleeve to:
      - DuckDB (`daily_orders_blotter_100k`, `portfolio_positions_100k`, `daily_pnl_ledger_100k`, `fmsb_audit_log`)
      - Tufte-styled multi-sheet Excel (`07_backtest/obx_portfolio_reconciliation_100k.xlsx`)
      - UTF-8-SIG CSVs (`07_backtest/100k_sleeve/obx_*.csv`)
    """

    def __init__(
        self,
        db_path: str | Path = DEFAULT_DB_PATH,
        excel_path: str | Path = DEFAULT_100K_EXCEL_PATH,
        csv_dir: str | Path = DEFAULT_100K_CSV_DIR,
    ):
        self.db_path = str(db_path)
        self.excel_path = str(excel_path)
        self.csv_dir = str(csv_dir)
        os.makedirs(self.csv_dir, exist_ok=True)
        Path(self.excel_path).parent.mkdir(parents=True, exist_ok=True)

        self._mem_con = duckdb.connect(database=":memory:") if self.db_path == ":memory:" else None
        self._init_tables()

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
                CREATE TABLE IF NOT EXISTS daily_orders_blotter_100k (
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
                CREATE TABLE IF NOT EXISTS portfolio_positions_100k (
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
                CREATE TABLE IF NOT EXISTS daily_pnl_ledger_100k (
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

    def record_audit_event(
        self,
        event_type: str,
        category: str,
        severity: str,
        message: str,
    ) -> None:
        ts_cet = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as con:
            con.execute(
                "INSERT INTO fmsb_audit_log VALUES (?, ?, ?, ?, ?, ?);",
                [ts_cet, event_type, "OBXAutonomousTrader100k", category, severity, message],
            )

    def record_order(self, order: OrderTicket) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO daily_orders_blotter_100k VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                [
                    order.order_id,
                    order.trade_date,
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

    def record_position(self, pos: PositionRecord) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO portfolio_positions_100k VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                [
                    pos.position_id,
                    pos.trade_date,
                    pos.ticker,
                    pos.direction,
                    pos.shares,
                    pos.entry_price,
                    pos.exit_price,
                    round(pos.realized_pnl_nok, 2),
                    round(pos.unrealized_pnl_nok, 2),
                    pos.status,
                ],
            )

    def record_pnl(self, s: DailyPnLSummary) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO daily_pnl_ledger_100k VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);",
                [
                    s.trade_date,
                    s.nav_start_nok,
                    s.nav_end_nok,
                    s.realized_pnl_nok,
                    s.unrealized_pnl_nok,
                    s.total_net_pnl_nok,
                    s.net_return_bps,
                    s.total_commission_nok,
                    s.average_slippage_bps,
                    s.orders_placed,
                    s.orders_filled,
                    s.friction_multiple,
                    s.gatekeeper_status,
                ],
            )

    def fetch_orders_for_date(self, trade_date: str) -> pd.DataFrame:
        with self._connect() as con:
            return con.execute(
                """
                SELECT ticker, direction, shares, indicative_price, limit_price, fill_price, slippage_bps, status
                FROM daily_orders_blotter_100k
                WHERE trade_date = ?
                ORDER BY order_id ASC;
                """,
                [trade_date],
            ).df()

    def get_previous_ending_nav(self, trade_date: str, fallback_nav: float) -> float:
        with self._connect() as con:
            row = con.execute(
                """
                SELECT nav_end_nok
                FROM daily_pnl_ledger_100k
                WHERE trade_date < CAST(? AS DATE)
                ORDER BY trade_date DESC
                LIMIT 1;
                """,
                [trade_date],
            ).fetchone()
            return round(float(row[0]), 2) if row and row[0] is not None else fallback_nav

    def sync_to_excel_and_csv(self) -> Dict[str, object]:
        os.makedirs(self.csv_dir, exist_ok=True)
        with self._connect() as con:
            df_pnl = con.execute("SELECT * FROM daily_pnl_ledger_100k ORDER BY trade_date ASC;").df()
            df_orders = con.execute("SELECT * FROM daily_orders_blotter_100k ORDER BY trade_date DESC, order_id ASC;").df()
            df_pos = con.execute("SELECT * FROM portfolio_positions_100k ORDER BY trade_date DESC, ticker ASC;").df()

        csv_pnl = os.path.join(self.csv_dir, "obx_daily_pnl_ledger.csv")
        csv_orders = os.path.join(self.csv_dir, "obx_daily_orders_blotter.csv")
        csv_pos = os.path.join(self.csv_dir, "obx_portfolio_positions.csv")

        df_pnl.to_csv(csv_pnl, index=False, encoding="utf-8-sig")
        df_orders.to_csv(csv_orders, index=False, encoding="utf-8-sig")
        df_pos.to_csv(csv_pos, index=False, encoding="utf-8-sig")

        with pd.ExcelWriter(self.excel_path, engine="openpyxl") as writer:
            df_pnl.to_excel(writer, sheet_name="Daily_PnL_Ledger", index=False)
            df_orders.to_excel(writer, sheet_name="Orders_Blotter", index=False)
            df_pos.to_excel(writer, sheet_name="Active_Positions", index=False)

        # Tufte Data-Ink Ratio Excel formatting: hidden gridlines, horizontal-only rules, right-aligned numbers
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
                ws.row_dimensions[1].height = 22

                for row_idx, row in enumerate(ws.iter_rows(min_row=2, max_row=ws.max_row), start=2):
                    ws.row_dimensions[row_idx].height = 19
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

        print(f"[16:30:15 CET] Data synkronisert til Excel: {self.excel_path} og CSV i {self.csv_dir}")
        return {
            "excel_file": self.excel_path,
            "csv_pnl": csv_pnl,
            "csv_orders": csv_orders,
            "csv_positions": csv_pos,
        }


# Backward-compatible alias for direct imports
MultiFormatLedger = MultiFormatLedger100k


# -----------------------------------------------------------------------------
# 3. AUTONOMOUS TRADING ENGINE FOR 100,000 NOK START PORTFOLIO
# -----------------------------------------------------------------------------

class OBXAutonomousTrader100k:
    def __init__(
        self,
        initial_capital: float = 100_000.0,
        friction_bps: float = 5.0,
        db_path: str | Path = DEFAULT_DB_PATH,
        excel_path: str | Path = DEFAULT_100K_EXCEL_PATH,
        csv_dir: str | Path = DEFAULT_100K_CSV_DIR,
        reports_dir: str | Path = DEFAULT_REPORTS_DIR,
        roll_nav: bool = True,
        mock_telegram: bool = True,
        quiet_telegram: bool = False,
    ):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.friction_bps = friction_bps
        self.reports_dir = Path(reports_dir)
        self.roll_nav = roll_nav

        self.ledger = MultiFormatLedger100k(db_path=db_path, excel_path=excel_path, csv_dir=csv_dir)
        self.guardrails = FMSBRiskGuardrails(max_single_order_nav_pct=0.25)
        self.notifier = TelegramNotifier(mock_mode=mock_telegram, quiet_mock=quiet_telegram)
        self.last_guardrail_results: List[GuardrailResult] = []

        # Canonical HRP start-basket for 100,000 NOK portfolio
        self.universe = {
            "EQNR.OL":  {"name": "Equinor",           "weight": 0.16, "ref_price": 285.50, "indicative": 286.14, "limit": 287.00, "shares": 52},
            "AKRBP.OL": {"name": "Aker BP",           "weight": 0.14, "ref_price": 242.00, "indicative": 242.55, "limit": 243.27, "shares": 54},
            "DNB.OL":   {"name": "DNB Bank",          "weight": 0.20, "ref_price": 218.40, "indicative": 218.89, "limit": 219.55, "shares": 86},
            "KOG.OL":   {"name": "Kongsberg Gruppen", "weight": 0.15, "ref_price": 1150.00, "indicative": 1152.60, "limit": 1156.06, "shares": 12},
            "NHY.OL":   {"name": "Norsk Hydro",       "weight": 0.12, "ref_price": 64.20,  "indicative": 64.35,  "limit": 64.54,  "shares": 176},
            "MOWI.OL":  {"name": "Mowi",              "weight": 0.13, "ref_price": 195.80, "indicative": 196.24, "limit": 196.83, "shares": 62},
            "FRO.OL":   {"name": "Frontline",         "weight": 0.10, "ref_price": 235.00, "indicative": 235.53, "limit": 236.24, "shares": 40},
        }

    def execute_start_day(
        self,
        trade_date: str = "2026-11-30",
        market_shock_inputs: Optional[Dict[str, float]] = None,
        auction_uncross_slips: Optional[Dict[str, float]] = None,
    ) -> DailyPnLSummary:
        self.last_guardrail_results = []
        if self.roll_nav:
            self.capital = self.ledger.get_previous_ending_nav(trade_date, self.initial_capital)

        print("=" * 80)
        print(" OBX25 AUTONOM TRADING MOTOR — 100 000 NOK STARTPORTEFØLJE")
        print(f" Handelsdato: {trade_date} | NAV: {self.capital:,.2f} NOK | Euronext Call Auction")
        print("=" * 80)

        if (PROJECT_ROOT / "HALT.lock").exists():
            msg = "EMERGENCY HALT.lock active — 100k autonomous trader frozen in 100% cash."
            print(f"[08:35:00 CET] {msg}")
            self.ledger.record_audit_event("HALT_LOCK_BLOCK", "Fiduciary/Audit", "CRITICAL", msg)
            self.notifier.notify_circuit_breaker(trade_date, "HALT.lock file active", "100k portfolio held 100% in cash.")
            return self._record_cash_veto_day(trade_date, 0.0, "HALTED")

        if market_shock_inputs is None:
            sp500_bps = 85.0
            nikkei_bps = 65.0
            brent_bps = 120.0
            vix = 16.5
            agent_shift_bps = -5.0
            agent_conf = 0.65
            m5_prior_bps = 76.6
            bl_posterior_bps = 75.3
        else:
            sp500_bps = float(market_shock_inputs.get("sp500_bps", 85.0))
            nikkei_bps = float(market_shock_inputs.get("nikkei_bps", 65.0))
            brent_bps = float(market_shock_inputs.get("brent_bps", 120.0))
            vix = float(market_shock_inputs.get("vix", 16.5))
            agent_shift_bps = float(market_shock_inputs.get("agent_shift_bps", -5.0))
            agent_conf = float(market_shock_inputs.get("agent_confidence", 0.65))
            m5_prior_bps = float(
                market_shock_inputs.get(
                    "m5_prior_bps",
                    0.38 * sp500_bps + 0.22 * nikkei_bps + 0.28 * brent_bps - 3.6,
                )
            )
            qual_weight = min(0.35, agent_conf * 0.40)
            bl_posterior_bps = float(
                market_shock_inputs.get("bl_posterior_bps", m5_prior_bps + agent_shift_bps * qual_weight)
            )

        # Step 1: 08:35 CET Pre-Open AI Briefing
        self.notifier.notify_pre_open_briefing(
            trade_date,
            sp500_bps,
            nikkei_bps,
            brent_bps,
            vix,
            agent_shift_bps,
            agent_conf,
        )

        # Step 2: FMSB Rule 4 Pre-Open Macro & Divergence Check
        exposure_scale = 1.0
        env_checks = self.guardrails.validate_pre_open_environment(
            vix=vix,
            m5_prior_bps=m5_prior_bps,
            agent_shift_bps=agent_shift_bps,
            agent_confidence=agent_conf,
        )
        self.last_guardrail_results.extend(env_checks)
        for check in env_checks:
            if not check.passed:
                print(f"[FMSB CIRCUIT BREAKER] {check.rule_name}: {check.message}")
                self.ledger.record_audit_event(check.rule_name, "Kun Handlingskrevende", "CRITICAL", check.message)
                self.notifier.notify_circuit_breaker(trade_date, check.message, "100k start portfolio frozen in 100% cash.")
                return self._record_cash_veto_day(trade_date, 0.0, "VETOED_VIX")
            if check.action_required == "SCALE_EXPOSURE_50_PCT":
                exposure_scale = 0.50
                self.ledger.record_audit_event(check.rule_name, "Fiduciary/Audit", "WARN", check.message)

        # Step 3: 08:50 CET FMSB Rule 3 Fiduciary 3.0x Friction Gatekeeper
        roundtrip_fee_bps = self.friction_bps * 3.0  # 15.0 bps all-in roundtrip friction
        gate_res = self.guardrails.validate_friction_gatekeeper(bl_posterior_bps, roundtrip_fee_bps)
        self.last_guardrail_results.append(gate_res)
        fric_mult = float(gate_res.metadata["multiple"])
        print(f"\n[08:50:00 CET] FMSB Fiduciary Risk Gatekeeper: {gate_res.message}")

        if not gate_res.passed:
            print("[VETO] Auksjonsedge for lav. Handelsdagen avbrytes 100% kontant.")
            self.ledger.record_audit_event(gate_res.rule_name, "Fiduciary/Audit", "INFO", gate_res.message)
            return self._record_cash_veto_day(trade_date, fric_mult, "VETOED")

        # Step 4: 08:58:30 CET Order Generation with +30 bps Collar & FMSB Rules 1-2 Ticket Checks
        planned_orders: List[OrderTicket] = []
        total_planned_notional = 0.0
        nav_scale = (self.capital / 100_000.0) * exposure_scale

        for i, (ticker, meta) in enumerate(self.universe.items()):
            scaled_shares = max(1, int(round(meta["shares"] * nav_scale)))
            order = OrderTicket(
                order_id=f"ORD100K_{trade_date.replace('-', '')}_{i+1:03d}_{ticker.split('.')[0]}",
                trade_date=trade_date,
                ticker=ticker,
                direction="BUY",
                shares=scaled_shares,
                indicative_price=meta["indicative"],
                collar_bps=30.0,
                limit_price=meta["limit"],
                duration="AtTheOpening",
                timestamp_sent="08:58:30 CET",
                status="PENDING_AUCTION",
            )
            ticket_checks = self.guardrails.validate_order_ticket(
                ticker=ticker,
                direction=order.direction,
                shares=order.shares,
                limit_price=order.limit_price,
                indicative_price=order.indicative_price,
                portfolio_nav=self.capital,
            )
            self.last_guardrail_results.extend(ticket_checks)
            failed_tc = [tc for tc in ticket_checks if not tc.passed]
            if failed_tc:
                for tc in failed_tc:
                    print(f"[FMSB ORDER VETO] {ticker}: {tc.message}")
                    self.ledger.record_audit_event(tc.rule_name, "Fiduciary/Audit", "WARN", tc.message)
                continue

            planned_orders.append(order)
            total_planned_notional += order.shares * order.limit_price
            self.ledger.record_order(order)

        raw_proposals = [
            {
                "ticker": o.ticker,
                "direction": o.direction,
                "shares": o.shares,
                "limit_price": o.limit_price,
                "indicative_price": o.indicative_price,
            }
            for o in planned_orders
        ]
        self.notifier.notify_gatekeeper_order_proposal(
            trade_date,
            m5_prior_bps,
            bl_posterior_bps,
            fric_mult,
            raw_proposals,
        )

        # Step 5: 09:00:00 CET Euronext Opening Auction Uncrossing & 09:00:15 Never-Chase
        print("\n[09:00:00 CET] Euronext Opening Auction Uncrossing...")
        filled_orders: List[OrderTicket] = []
        filled_slips: List[float] = []

        for o in planned_orders:
            slip_bps = 2.4 if auction_uncross_slips is None else auction_uncross_slips.get(o.ticker, 2.4)
            actual_fill = round(o.indicative_price * (1.0 + slip_bps / 10000.0), 2)
            if actual_fill <= o.limit_price:
                o.status = "FILLED"
                o.fill_price = actual_fill
                o.filled_shares = o.shares
                o.slippage_bps = slip_bps
                filled_slips.append(slip_bps)
            else:
                o.status = "CANCELLED_UNFILLED"
                o.fill_price = 0.0
                o.filled_shares = 0
                o.slippage_bps = 0.0

            nc_res = self.guardrails.enforce_never_chase(o.status, o.shares - o.filled_shares)
            self.last_guardrail_results.append(nc_res)
            filled_orders.append(o)
            self.ledger.record_order(o)

        filled_count = sum(1 for o in filled_orders if o.status == "FILLED")
        avg_uncross_slip = float(np.mean(filled_slips)) if filled_slips else 0.0
        print(
            f"[09:00:15 CET] 'Never Chase' håndhevet: {filled_count}/{len(planned_orders)} ordrer fylt. "
            "Null uutfylt volum lekket til kontinuerlig handel."
        )
        self.notifier.notify_uncrossing_reconcile(
            trade_date,
            filled_count,
            len(planned_orders),
            avg_uncross_slip,
            [
                {
                    "ticker": o.ticker,
                    "filled_shares": o.filled_shares,
                    "fill_price": o.fill_price,
                    "slippage_bps": o.slippage_bps,
                    "status": o.status,
                }
                for o in filled_orders
            ],
        )

        # Step 6: 16:25 CET Post-Close EOD Reconciliation & Mark-to-Market
        print("\n[16:25:00 CET] Oslo Børs Post-Close EOD Avstemming & Mark-to-Market...")
        total_commission = 0.0
        total_unrealized_pnl = 0.0
        slips: List[float] = []

        for o in filled_orders:
            if o.status != "FILLED":
                continue
            close_px = round(o.fill_price * 1.0035, 2)  # +35 bps intraday drift
            notional = o.filled_shares * o.fill_price
            comm = notional * (self.friction_bps / 10000.0)
            total_commission += comm
            slips.append(o.slippage_bps)

            unrealized = (close_px - o.fill_price) * o.filled_shares
            total_unrealized_pnl += unrealized

            self.ledger.record_position(
                PositionRecord(
                    position_id=f"POS_{o.order_id}",
                    trade_date=trade_date,
                    ticker=o.ticker,
                    direction=o.direction,
                    shares=o.filled_shares,
                    entry_price=o.fill_price,
                    exit_price=close_px,
                    realized_pnl_nok=0.0,
                    unrealized_pnl_nok=unrealized,
                    status="OPEN",
                )
            )

        nav_end = self.capital + total_unrealized_pnl - total_commission
        net_return_bps = ((nav_end - self.capital) / self.capital) * 10000.0

        summary = DailyPnLSummary(
            trade_date=trade_date,
            nav_start_nok=round(self.capital, 2),
            nav_end_nok=round(nav_end, 2),
            realized_pnl_nok=0.0,
            unrealized_pnl_nok=round(total_unrealized_pnl, 2),
            total_net_pnl_nok=round(total_unrealized_pnl - total_commission, 2),
            net_return_bps=round(net_return_bps, 1),
            total_commission_nok=round(total_commission, 2),
            average_slippage_bps=round(float(np.mean(slips)) if slips else 0.0, 2),
            orders_placed=len(planned_orders),
            orders_filled=filled_count,
            friction_multiple=round(fric_mult, 2),
            gatekeeper_status="APPROVED_3X",
        )

        self.ledger.record_pnl(summary)
        self.ledger.sync_to_excel_and_csv()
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

        self.reports_dir.mkdir(parents=True, exist_ok=True)
        report_path = self.reports_dir / f"daily_pnl_report_100k_{trade_date}.md"
        report_path.write_text(self.generate_audit_markdown_report(summary, total_planned_notional), encoding="utf-8")

        print(f"\n[OK] Handelsdag {trade_date} fullført for 100k startportefølje.")
        print(
            f"     Inngående NAV: {summary.nav_start_nok:,.2f} NOK -> Utgående NAV: {summary.nav_end_nok:,.2f} NOK "
            f"({summary.total_net_pnl_nok:+,.2f} NOK / {summary.net_return_bps:+.1f} bps)."
        )
        print(f"     Revisjonsrapport: {report_path}")
        return summary

    def _record_cash_veto_day(self, trade_date: str, fric_mult: float, status: str) -> DailyPnLSummary:
        summary = DailyPnLSummary(
            trade_date=trade_date,
            nav_start_nok=round(self.capital, 2),
            nav_end_nok=round(self.capital, 2),
            realized_pnl_nok=0.0,
            unrealized_pnl_nok=0.0,
            total_net_pnl_nok=0.0,
            net_return_bps=0.0,
            total_commission_nok=0.0,
            average_slippage_bps=0.0,
            orders_placed=0,
            orders_filled=0,
            friction_multiple=round(fric_mult, 2),
            gatekeeper_status=status,
        )
        self.ledger.record_pnl(summary)
        self.ledger.sync_to_excel_and_csv()
        return summary

    def generate_audit_markdown_report(self, summary: DailyPnLSummary, total_planned_notional: float = 0.0) -> str:
        df_blotter = self.ledger.fetch_orders_for_date(summary.trade_date)
        try:
            blotter_md = df_blotter.to_markdown(index=False)
        except Exception:
            blotter_md = df_blotter.to_string(index=False)

        cash_reserve = max(0.0, summary.nav_start_nok - total_planned_notional)
        return (
            f"# OBX25 Startportefølje (100k NOK) — Dagsrevisjon\n"
            f"**Handelsdato:** `{summary.trade_date}` | **FMSB Status:** `{summary.gatekeeper_status}` | **NAV:** `{summary.nav_end_nok:,.2f} NOK`\n\n"
            f"### 1. Porteføljeavstemming & Netto P&L\n"
            f"| Metrikk | Verdi | Beskrivelse |\n"
            f"| :--- | ---: | :--- |\n"
            f"| **Inngående NAV** | `{summary.nav_start_nok:,.2f} NOK` | Kontantbeholdning ved oppstart |\n"
            f"| **Planlagt Allokering** | `{total_planned_notional:,.2f} NOK` | Kontantreserve: `{cash_reserve:,.2f} NOK` |\n"
            f"| **Utgående NAV** | `{summary.nav_end_nok:,.2f} NOK` | Mark-to-market saldo kl. 16:25 CET |\n"
            f"| **Urealisert MTM P&L** | `{summary.unrealized_pnl_nok:+,.2f} NOK` | Gevinst på 7 HRP kjerneaksjer |\n"
            f"| **Transaksjonskostnader** | `-{summary.total_commission_nok:,.2f} NOK` | {self.friction_bps:.1f} bps all-in kurtasje og avgifter |\n"
            f"| **Netto Dagsresultat** | **`{summary.total_net_pnl_nok:+,.2f} NOK`** | **Netto alpha tilskrevet porteføljen** |\n"
            f"| **Netto Avkastning** | **`{summary.net_return_bps:+.1f} bps`** | **Relativ avkastning etter all friksjon** |\n\n"
            f"### 2. Auksjonsordre Blotter (Euronext Oslo Børs)\n"
            f"{blotter_md}\n\n"
            f"*Revisjonen er ført i henhold til FMSB (2026) AI in Trading standarder.*\n"
        )


# -----------------------------------------------------------------------------
# 4. CLI ENTRYPOINT
# -----------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> DailyPnLSummary:
    parser = argparse.ArgumentParser(description="OBX25 Autonomous Trader — 100k NOK Start Portfolio")
    parser.add_argument("date", nargs="?", default="2026-11-30", help="Handelsdato (YYYY-MM-DD)")
    parser.add_argument("--capital", type=float, default=100_000.0, help="Startportefølje kapital (NOK)")
    parser.add_argument("--db", type=str, default=str(DEFAULT_DB_PATH), help="DuckDB filsti")
    parser.add_argument("--excel", type=str, default=str(DEFAULT_100K_EXCEL_PATH), help="Excel filsti")
    parser.add_argument("--csv-dir", type=str, default=str(DEFAULT_100K_CSV_DIR), help="Mappe for CSV ledgere")
    parser.add_argument("--reports-dir", type=str, default=str(DEFAULT_REPORTS_DIR), help="Mappe for Markdown revisjonsrapport")
    parser.add_argument("--live-telegram", action="store_true", help="Send faktiske Telegram-varsler via TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID")
    args = parser.parse_args(argv)

    trader = OBXAutonomousTrader100k(
        initial_capital=args.capital,
        friction_bps=5.0,
        db_path=args.db,
        excel_path=args.excel,
        csv_dir=args.csv_dir,
        reports_dir=args.reports_dir,
        mock_telegram=not args.live_telegram,
        quiet_telegram=False,
    )
    return trader.execute_start_day(args.date)


if __name__ == "__main__":
    main()
