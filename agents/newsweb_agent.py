"""Agent 4: Pre-Open Newsweb & Idiosyncratic Auditor (07:00-08:45 CET)."""

import json
import urllib.request
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from zoneinfo import ZoneInfo


RISK_KEYWORDS = ("profit warning", "resultatvarsel", "emissions", "emisjon", "downgrade", "tax", "grunnrenteskatt", "suspended")
OBX_TICKER_SET = {
    "AKER", "AKRBP", "BNOR", "BWLPG", "DNB", "EQNR", "FRO", "GJF", "HAUTO",
    "KOG", "KMAR", "MOWI", "NOD", "NHY", "NAS", "ORK", "SALM", "STB",
    "SUBC", "TEL", "TGS", "TOM", "VEND", "VAR", "YAR", "BAKKA",
}


@dataclass
class NewswebAudit:
    scanned_count: int
    veto_tickers: list[str]
    max_severity: int  # 0=none, 1=low, 2=moderate, 3=critical
    global_veto: bool
    summary: str

    def to_dict(self) -> dict:
        return asdict(self)


class NewswebAgent:
    """
    Scans pre-open corporate disclosures with a hard <= 15s timeout.
    Uses local Ollama if available for structured JSON classification, falling back
    deterministically to keyword matching so the 08:45 CET window is never blocked.
    """

    def __init__(self, ollama_url: str = "http://localhost:11434/api/generate", model: str = "llama3.1"):
        self.ollama_url = ollama_url
        self.model = model

    def _classify_with_ollama(self, headline: str, timeout_s: float = 5.0) -> dict | None:
        prompt = (
            "Classify this Oslo Bors pre-open headline as JSON with keys "
            '{"severity": 0|1|2|3, "veto": true|false, "reason": "short"}: '
            f"{headline}"
        )
        payload = json.dumps({"model": self.model, "prompt": prompt, "stream": False, "format": "json"}).encode()
        req = urllib.request.Request(self.ollama_url, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return json.loads(data.get("response", "{}"))
        except Exception:
            return None

    def fetch_live_newsweb_headlines(self, timeout_s: float = 8.0) -> list[dict]:
        """
        Fetches today's Oslo Bors Newsweb announcements from Euronext/Oslo Bors public JSON API
        with a hard timeout, filtering to the OBX 25 universe. Returns [] cleanly if unreachable.
        """
        today_str = datetime.now(ZoneInfo("Europe/Oslo")).strftime("%Y-%m-%d")
        url = f"https://api3.oslo.oslobors.no/v1/newsreader/list?fromDate={today_str}&toDate={today_str}"
        req = urllib.request.Request(url, headers={"User-Agent": "OBX25-Research/1.0", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            messages = payload.get("data", {}).get("messages", []) if isinstance(payload, dict) else []
            out = []
            for msg in messages:
                issuer_sign = str(msg.get("issuerSign", "")).upper().replace(".OL", "")
                title = str(msg.get("title", "")).strip()
                if issuer_sign in OBX_TICKER_SET and title:
                    out.append({"ticker": issuer_sign, "headline": title, "published": msg.get("publishedTime", "")})
            return out
        except Exception:
            return []

    def scan_headlines(self, headlines: list[dict] | None = None, use_ollama: bool = False, fetch_live: bool = False) -> NewswebAudit:
        """
        headlines: optional list of {"ticker": "EQNR", "headline": "..."}.
        If fetch_live=True and headlines is None, queries Newsweb public API (<=8s timeout).
        """
        items = headlines if headlines is not None else (self.fetch_live_newsweb_headlines() if fetch_live else [])
        veto_tickers: list[str] = []
        max_sev = 0

        for item in items:
            ticker = str(item.get("ticker", "")).upper()
            text = str(item.get("headline", ""))
            low = text.lower()

            sev = 0
            veto = False
            if use_ollama:
                parsed = self._classify_with_ollama(f"{ticker}: {text}")
                if isinstance(parsed, dict):
                    sev = int(parsed.get("severity", 0) or 0)
                    veto = bool(parsed.get("veto", False))

            if sev == 0 and any(kw in low for kw in RISK_KEYWORDS):
                sev = 3
                veto = True

            max_sev = max(max_sev, sev)
            if veto and ticker:
                veto_tickers.append(ticker)

        return NewswebAudit(
            scanned_count=len(items),
            veto_tickers=sorted(set(veto_tickers)),
            max_severity=max_sev,
            global_veto=len(veto_tickers) >= 3 or max_sev >= 3,
            summary="No material pre-open idiosyncratic vetoes." if not veto_tickers else f"Vetoed: {', '.join(sorted(set(veto_tickers)))}",
        )
