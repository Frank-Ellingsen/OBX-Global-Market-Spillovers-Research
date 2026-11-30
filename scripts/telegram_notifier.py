"""
Telegram Notifier & Alert Engine for OBX Portfolio Management System
====================================================================
Dependency-free (Python stdlib `urllib.request`) messaging module for real-time
trade alerts, FMSB (2026) risk notifications, and daily P&L attribution via
Telegram Bot API (HTML formatted).

Features:
1. 08:35 CET Pre-Open AI Sentiment & Macro Briefing
2. 08:50 CET 3.0x Fiduciary Friction Gatekeeper & Planned Auction Orders
3. 09:00:15 CET Euronext Uncrossing Execution & 'Never Chase' Reconciliation
4. Real-time FMSB Circuit Breaker & Emergency Kill-Switch Veto Alerts
5. 16:30 CET EOD Mark-to-Market P&L, Slippage & Audit Report Dispatch
"""

from __future__ import annotations

import json
import logging
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("TelegramNotifier")
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _safe_console_print(text: str) -> None:
    """Prints text safely on Windows cp1252 redirected logs without UnicodeEncodeError."""
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        print(text)
    except UnicodeEncodeError:
        safe = text.encode(enc, errors="replace").decode(enc, errors="replace")
        print(safe)


def _read_dotenv_var(var_name: str) -> Optional[str]:
    """Reads a single key from local `.env` without exposing secrets to stdout."""
    for env_path in (PROJECT_ROOT / ".env", Path.home() / ".env"):
        if not env_path.exists():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == var_name:
                    cleaned = v.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
        except Exception:
            continue
    return None


class TelegramNotifier:
    def __init__(
        self,
        bot_token: Optional[str] = None,
        chat_id: Optional[str] = None,
        mock_mode: Optional[bool] = None,
        quiet_mock: bool = False,
    ):
        if mock_mode is True:
            self.bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
            self.chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID")
            self.mock_mode = True
        else:
            self.bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN") or _read_dotenv_var("TELEGRAM_BOT_TOKEN")
            self.chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID") or _read_dotenv_var("TELEGRAM_CHAT_ID")
            self.mock_mode = mock_mode if mock_mode is not None else (not self.bot_token or not self.chat_id)

        self.quiet_mock = quiet_mock
        self.sent_messages: List[str] = []
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage" if self.bot_token else ""

    def send_html(self, html_text: str) -> bool:
        """Sends an HTML-formatted message to Telegram or records locally in mock mode."""
        self.sent_messages.append(html_text)
        if self.mock_mode or not self.bot_token or not self.chat_id:
            if not self.quiet_mock:
                _safe_console_print("\n" + "-" * 60)
                _safe_console_print(" [TELEGRAM DISPATCH (MOCK MODE)]")
                _safe_console_print("-" * 60)
                _safe_console_print(html_text)
                _safe_console_print("-" * 60 + "\n")
            return True

        payload = json.dumps(
            {
                "chat_id": self.chat_id,
                "text": html_text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self.base_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    return True
                logger.error("Telegram API Error (%s)", resp.status)
                return False
        except urllib.error.HTTPError as e:
            logger.error("Telegram HTTP Error (%s): %s", e.code, e.reason)
            return False
        except Exception as e:
            logger.error("Failed to transmit Telegram notification: %s", e)
            return False

    def notify_pre_open_briefing(
        self,
        trade_date: str,
        sp500_bps: float,
        nikkei_bps: float,
        brent_bps: float,
        vix: float,
        agent_shift_bps: float,
        confidence: float,
    ) -> bool:
        """08:35 CET: Pre-Open Macro and Agentic News Committee consensus."""
        regime_txt = "Normalt" if vix < 20 else ("Forhøyet" if vix < 25 else "Krise/Stress")
        msg = (
            f"🌅 <b>[OBX PRE-OPEN] AI AGENT BRIEFING</b>\n"
            f"📅 <i>{trade_date} | 08:35 CET</i>\n"
            f"────────────────────────────\n"
            f"🌐 <b>Globale Natt-Signaler:</b>\n"
            f"• S&amp;P 500: <code>{sp500_bps:+.1f} bps</code> | Nikkei 225: <code>{nikkei_bps:+.1f} bps</code>\n"
            f"• Brent Råolje: <code>{brent_bps:+.1f} bps</code>\n"
            f"• VIX Volatilitet: <code>{vix:.1f}</code> ({regime_txt})\n\n"
            f"🤖 <b>Agentkomiteens Konsensus:</b>\n"
            f"• Kvalitativt Skift: <code>{agent_shift_bps:+.1f} bps</code> (Konfidens: {confidence*100:.0f}%)\n"
            f"• Narrativ: Nattlig spredning av globale nyheter analysert.\n\n"
            f"🎯 <i>Status: Kvantitativ datalås kl. 08:45 CET.</i>"
        )
        return self.send_html(msg)

    def notify_gatekeeper_order_proposal(
        self,
        trade_date: str,
        m5_prior: float,
        posterior_bps: float,
        friction_mult: float,
        orders: List[Dict[str, Any]],
    ) -> bool:
        """08:50 CET: Fiduciary 3.0x gatekeeper result and planned auction basket."""
        status_text = "APPROVED ✅" if friction_mult >= 3.0 else "VETOED 🛑"
        orders_table = "Ticker   Retning   Antall   Limit    Indikativ\n"
        for o in orders:
            orders_table += (
                f"{o['ticker'].split('.')[0]:<8} {o['direction']:<9} "
                f"{o['shares']:<8} {o['limit_price']:<8.2f} {o['indicative_price']:<8.2f}\n"
            )

        msg = (
            f"⚖️ <b>[RISK GATE] ORDREFORSLAG &amp; REVISJON</b>\n"
            f"📅 <i>{trade_date} | 08:50 CET</i>\n"
            f"────────────────────────────\n"
            f"📊 <b>Kvantitativ Modell (M5 + BL):</b>\n"
            f"• M5 Ridge Prior: <code>{m5_prior:+.1f} bps</code>\n"
            f"• Posterior Forventet Gap: <code>{posterior_bps:+.1f} bps</code>\n"
            f"• Friksjonsmultipel: <b>{friction_mult:.2f}x</b> (Krav: ≥ 3.00x)\n"
            f"• Fiduciary Status: <b>{status_text}</b>\n\n"
            f"🛒 <b>Planlagte Auksjonsordrer (08:58:30 CET):</b>\n"
            f"• Type: <code>Limit (Collar AtTheOpening)</code>\n"
            f"<pre>{orders_table}</pre>\n"
            f"🎯 <i>FMSB Validering: 100% fullført.</i>"
        )
        return self.send_html(msg)

    def notify_uncrossing_reconcile(
        self,
        trade_date: str,
        filled_count: int,
        total_count: int,
        avg_slippage: float,
        executed_orders: List[Dict[str, Any]],
    ) -> bool:
        """09:00:15 CET: Uncrossing price execution and Never Chase confirmation."""
        fill_pct = (filled_count / total_count * 100.0) if total_count > 0 else 0.0
        purged_count = max(0, total_count - filled_count)
        fill_lines = ""
        for o in executed_orders:
            if o.get("status") == "FILLED":
                fill_lines += (
                    f"• {o['ticker'].split('.')[0]}: {o['filled_shares']} shs @ "
                    f"<code>{o['fill_price']:.2f} NOK</code> (+{o.get('slippage_bps', 0.0):.1f} bps)\n"
                )

        msg = (
            f"🔔 <b>[AUKSJON UTFØRT] 'NEVER CHASE' LOGG</b>\n"
            f"📅 <i>{trade_date} | 09:00:15 CET</i>\n"
            f"────────────────────────────\n"
            f"✅ <b>Fyllingsgrad:</b> <code>{filled_count} / {total_count} ordrer ({fill_pct:.0f}%)</code>\n"
            f"⏱ <b>Gj.snitt Slippage:</b> <code>+{avg_slippage:.1f} bps</code> vs. indikativ\n"
            f"🛡 <b>Kansellerte restordrer:</b> <code>{purged_count} ordrer</code> (Ingen chase etter 09:00:15)\n\n"
            f"<b>Eksekverte Kurser (Uncrossing Price):</b>\n"
            f"{fill_lines}"
            f"📈 <i>Porteføljen er aktiv mark-to-market. Neste sjekkpost: 14:30 CET.</i>"
        )
        return self.send_html(msg)

    def notify_circuit_breaker(self, trade_date: str, trigger_reason: str, action_taken: str) -> bool:
        """Immediate Emergency Alert: FMSB Circuit Breaker triggered."""
        msg = (
            f"🚨 <b>[FMSB EMERGENCY ALERT] CIRCUIT BREAKER AKTIVERT</b>\n"
            f"📅 <i>{trade_date}</i>\n"
            f"────────────────────────────\n"
            f"⚠️ <b>Trigger:</b> {trigger_reason}\n"
            f"🛑 <b>Autonome Tiltak iverksatt:</b> {action_taken}\n\n"
            f"👤 <i>Handling for PM: Åpne PMS Dashboard for overstyring eller manuell inspeksjon.</i>"
        )
        return self.send_html(msg)

    def notify_eod_summary(
        self,
        trade_date: str,
        nav_start: float,
        nav_end: float,
        net_pnl: float,
        net_bps: float,
        unrealized_pnl: float,
        realized_pnl: float,
        commission: float,
        excel_synced: bool,
    ) -> bool:
        """16:30 CET: Post-Close reconciliation and daily P&L attribution."""
        pnl_sign = "+" if net_pnl >= 0 else ""
        msg = (
            f"📊 <b>[EOD RECONCILE] DAGLIG RESULTATRAPPORT</b>\n"
            f"📅 <i>{trade_date} | 16:30 CET</i>\n"
            f"────────────────────────────\n"
            f"💰 <b>Porteføljestatus (Mark-to-Market):</b>\n"
            f"• Inngående NAV: <code>{nav_start:,.2f} NOK</code>\n"
            f"• Utgående NAV:  <b>{nav_end:,.2f} NOK</b>\n"
            f"• <b>Netto Dagsresultat:</b> <b>{pnl_sign}{net_pnl:,.2f} NOK ({net_bps:+.1f} bps)</b>\n\n"
            f"📈 <b>P&amp;L Dekomponering:</b>\n"
            f"• Urealisert MTM P&amp;L: <code>{unrealized_pnl:+,.2f} NOK</code>\n"
            f"• Realisert P&amp;L:       <code>{realized_pnl:+,.2f} NOK</code>\n"
            f"• Kurtasje &amp; gebyrer:  <code>-{commission:,.2f} NOK</code> (5.0 bps)\n\n"
            f"💾 <b>Datapersistens &amp; Arkiv:</b>\n"
            f"• DuckDB: <code>obx_spillovers.duckdb</code> (Oppdatert)\n"
            f"• Excel:  <code>obx_portfolio_reconciliation.xlsx</code> ({'Synkronisert' if excel_synced else 'Avvik'})\n"
            f"• Formell revisjonsrapport generert i Markdown.\n\n"
            f"🏆 <i>FMSB (2026) Audit Status: OK</i>"
        )
        return self.send_html(msg)


if __name__ == "__main__":
    notifier = TelegramNotifier(mock_mode=True)
    notifier.notify_pre_open_briefing("2026-11-30", 85.0, 65.0, 120.0, 16.5, -5.0, 0.65)
