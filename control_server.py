#!/usr/bin/env python3
"""
OBX25 Local Cockpit & Process Runner Server (Python stdlib only)
Serves index.html on http://127.0.0.1:8080 and executes pipeline workflows,
agent cycles, tests, and Streamlit apps locally.
"""

import csv
import datetime
import json
import socket
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 8080

ALLOWED_JOBS = {
    "full_refresh": [sys.executable, str(PROJECT_ROOT / "update_pipeline.py"), str(PROJECT_ROOT), "--force"],
    "incremental_update": [sys.executable, str(PROJECT_ROOT / "update_pipeline.py"), str(PROJECT_ROOT)],
    "ingest_market": [sys.executable, str(PROJECT_ROOT / "ingest_market_data.py"), str(PROJECT_ROOT)],
    "process_features": [sys.executable, str(PROJECT_ROOT / "process_features.py"), str(PROJECT_ROOT)],
    "tag_regimes": [sys.executable, str(PROJECT_ROOT / "tag_crisis_regimes.py"), str(PROJECT_ROOT)],
    "phase4_diag": [sys.executable, str(PROJECT_ROOT / "run_phase4_diagnostics.py"), str(PROJECT_ROOT)],
    "time_series": [sys.executable, str(PROJECT_ROOT / "scripts" / "time_series_diagnostics.py"), str(PROJECT_ROOT)],
    "run_models": [sys.executable, str(PROJECT_ROOT / "run_all_models.py"), str(PROJECT_ROOT)],
    "preopen_agents": [sys.executable, str(PROJECT_ROOT / "agents" / "orchestrator.py"), str(PROJECT_ROOT), "--execute-preopen"],
    "daily_reconciler": [sys.executable, str(PROJECT_ROOT / "scripts" / "daily_scheduler_and_pnl_reconciler.py")],
    "trader_100k": [sys.executable, str(PROJECT_ROOT / "scripts" / "obx_autonomous_trader_100k.py")],
    "post_close": [sys.executable, str(PROJECT_ROOT / "scripts" / "post_close_accounting.py"), str(PROJECT_ROOT)],
    "narrative_committee": [sys.executable, str(PROJECT_ROOT / "agents" / "news_and_narrative_agent.py"), "nvidia_capex"],
    "sync_vault": [sys.executable, str(PROJECT_ROOT / "finance_knowledge_bank" / "scripts" / "ingest_knowledge_vault.py")],
    "update_vectordb": [sys.executable, str(PROJECT_ROOT / "finance_knowledge_bank" / "scripts" / "update_vectordb.py")],
    "run_tests": [sys.executable, "-m", "unittest", "discover", "-s", str(PROJECT_ROOT / "tests"), "-v"],
}

_JOB_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}


def _is_port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _read_csv_rows(rel_path: str, limit: int | None = None) -> list[dict]:
    p = PROJECT_ROOT / rel_path
    if not p.exists():
        return []
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        rows = list(csv.DictReader(f))
    return rows[-limit:] if limit else rows


def _read_latest_packet() -> dict | None:
    p = PROJECT_ROOT / "07_backtest" / "agent_decision_packets.jsonl"
    if not p.exists():
        return None
    lines = [ln.strip() for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
    return json.loads(lines[-1]) if lines else None


def _record_fmsb_audit(event_type: str, actor: str, category: str, severity: str, message: str) -> bool:
    """Persists an immutable FMSB (2026) audit record into obx_spillovers.duckdb using a short-lived connection."""
    db_path = PROJECT_ROOT / "obx_spillovers.duckdb"
    ts_cet = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    con = None
    try:
        con = duckdb.connect(str(db_path))
        con.execute(
            """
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
        con.execute(
            "INSERT INTO fmsb_audit_log VALUES (?, ?, ?, ?, ?, ?);",
            [ts_cet, event_type, actor, category, severity, message],
        )
        return True
    except Exception:
        return False
    finally:
        if con is not None:
            con.close()


def _read_fmsb_audit(limit: int = 20) -> list[dict]:
    db_path = PROJECT_ROOT / "obx_spillovers.duckdb"
    if not db_path.exists():
        return []
    con = None
    try:
        con = duckdb.connect(str(db_path), read_only=True)
        tables = {t[0] for t in con.execute("SHOW TABLES").fetchall()}
        if "fmsb_audit_log" not in tables:
            return []
        rows = con.execute(
            "SELECT logged_at, event_type, actor, category, severity, message FROM fmsb_audit_log ORDER BY logged_at DESC LIMIT ?;",
            [limit],
        ).fetchall()
        cols = ["logged_at", "event_type", "actor", "category", "severity", "message"]
        return [dict(zip(cols, r)) for r in rows]
    except Exception:
        return []
    finally:
        if con is not None:
            con.close()


def _start_job(job_id: str) -> dict:
    if job_id not in ALLOWED_JOBS:
        raise ValueError(f"Unknown job: {job_id}")
    with _JOB_LOCK:
        cur = _JOBS.get(job_id)
        if cur and cur["status"] == "running":
            return {"job_id": job_id, "status": "running", "log": "".join(cur["lines"])}

        state = {"status": "running", "returncode": None, "lines": [f"$ {' '.join(ALLOWED_JOBS[job_id])}\n"]}
        _JOBS[job_id] = state

    def _runner():
        proc = subprocess.Popen(
            ALLOWED_JOBS[job_id],
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            with _JOB_LOCK:
                state["lines"].append(line)
                if len(state["lines"]) > 400:
                    state["lines"] = state["lines"][-400:]
        rc = proc.wait()
        with _JOB_LOCK:
            state["returncode"] = rc
            state["status"] = "ok" if rc == 0 else "error"
            state["lines"].append(f"\n[Finished with exit code {rc}]\n")

    threading.Thread(target=_runner, daemon=True).start()
    return {"job_id": job_id, "status": "running", "log": "".join(state["lines"])}


def _launch_streamlit(target: str) -> dict:
    if target == "workbench":
        port, script = 8501, PROJECT_ROOT / "app.py"
    elif target == "chatbot":
        port, script = 8502, PROJECT_ROOT / "finance_knowledge_bank" / "scripts" / "chatbot_app.py"
    elif target == "visualizer":
        port, script = 8503, PROJECT_ROOT / "duckdb_query_and_ab_visualizer.py"
    elif target == "spillover":
        port, script = 8504, PROJECT_ROOT / "app_spillover_workbench.py"
    else:
        raise ValueError("Invalid Streamlit target")

    url = f"http://localhost:{port}"
    if not _is_port_open(port):
        creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", str(script), "--server.port", str(port), "--server.headless", "true"],
            cwd=str(PROJECT_ROOT),
            creationflags=creationflags,
        )
    return {"target": target, "url": url, "already_running": _is_port_open(port)}


def _build_status_payload() -> dict:
    ladder = [r for r in _read_csv_rows("07_backtest/walk_forward_model_ladder_summary.csv") if r.get("window") == "rolling_5y" and r.get("cost_bps") == "5.0"]
    return {
        "halt_active": (PROJECT_ROOT / "HALT.lock").exists(),
        "streamlit_8501": _is_port_open(8501),
        "streamlit_8502": _is_port_open(8502),
        "ladder_5bps": ladder,
        "multi_target": _read_csv_rows("07_backtest/multi_target_efficiency_summary.csv"),
        "garch_x": _read_csv_rows("07_backtest/garch_x_volatility_summary.csv"),
        "ab_tests": _read_csv_rows("07_backtest/hypothesis_testing_ab_results.csv"),
        "ablation": _read_csv_rows("07_backtest/feature_block_ablation_results.csv"),
        "latest_packet": _read_latest_packet(),
        "blotter": _read_csv_rows("07_backtest/paper_trade_blotter.csv", limit=10),
        "daily_pnl_ledger": _read_csv_rows("07_backtest/obx_daily_pnl_ledger.csv", limit=10),
        "daily_orders_blotter": _read_csv_rows("07_backtest/obx_daily_orders_blotter.csv", limit=14),
        "portfolio_positions": _read_csv_rows("07_backtest/obx_portfolio_positions.csv", limit=14),
        "daily_pnl_ledger_100k": _read_csv_rows("07_backtest/100k_sleeve/obx_daily_pnl_ledger.csv", limit=10),
        "daily_orders_blotter_100k": _read_csv_rows("07_backtest/100k_sleeve/obx_daily_orders_blotter.csv", limit=14),
        "portfolio_positions_100k": _read_csv_rows("07_backtest/100k_sleeve/obx_portfolio_positions.csv", limit=14),
        "tax_ledger": _read_csv_rows("07_backtest/tax_ledger_summary.csv"),
        "drift_audit": _read_csv_rows("07_backtest/drift_audit_summary.csv"),
        "fmsb_audit_log": _read_fmsb_audit(limit=20),
        "jobs": {
            jid: {"status": st["status"], "returncode": st["returncode"], "log": "".join(st["lines"][-80:])}
            for jid, st in _JOBS.items()
        },
    }


class CockpitHandler(BaseHTTPRequestHandler):
    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), geolocation=(), microphone=()")

    def _send_json(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._send_security_headers()
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html_file(self, html_path: Path) -> None:
        html_bytes = html_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self._send_security_headers()
        self.send_header("Content-Length", str(len(html_bytes)))
        self.end_headers()
        self.wfile.write(html_bytes)

    def log_message(self, format: str, *args) -> None:
        pass

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        decoded_path = unquote(parsed.path)
        if decoded_path in ("/", "/index.html"):
            self._send_html_file(PROJECT_ROOT / "index.html")
        elif decoded_path in ("/pms", "/pms.html", "/OBX_Portfolio_Management_System_(PMS).html"):
            pms_path = PROJECT_ROOT / "OBX_Portfolio_Management_System_(PMS).html"
            if pms_path.exists():
                self._send_html_file(pms_path)
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "PMS HTML not found"})
        elif decoded_path in ("/autonomous", "/autonomous.html", "/OBX_Autonomous_Trading_PMS.html"):
            auto_path = PROJECT_ROOT / "OBX_Autonomous_Trading_PMS.html"
            if auto_path.exists():
                self._send_html_file(auto_path)
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Autonomous PMS HTML not found"})
        elif decoded_path == "/api/status":
            self._send_json(HTTPStatus.OK, _build_status_payload())
        elif decoded_path == "/api/export-excel":
            qs = parse_qs(parsed.query)
            sleeve = (qs.get("sleeve", [""])[0] or "").lower()
            if sleeve == "100k":
                xlsx_name = "obx_portfolio_reconciliation_100k.xlsx"
            else:
                xlsx_name = "obx_portfolio_reconciliation.xlsx"
            xlsx_path = PROJECT_ROOT / "07_backtest" / xlsx_name
            if xlsx_path.exists():
                raw_xlsx = xlsx_path.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                self.send_header("Content-Disposition", f'attachment; filename="{xlsx_name}"')
                self._send_security_headers()
                self.send_header("Content-Length", str(len(raw_xlsx)))
                self.end_headers()
                self.wfile.write(raw_xlsx)
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Excel reconciliation workbook ({xlsx_name}) not found"})
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}

        try:
            if parsed.path == "/api/run":
                res = _start_job(body.get("job_id", ""))
                self._send_json(HTTPStatus.OK, res)
            elif parsed.path == "/api/launch-streamlit":
                res = _launch_streamlit(body.get("target", "workbench"))
                self._send_json(HTTPStatus.OK, res)
            elif parsed.path == "/api/halt":
                halt_path = PROJECT_ROOT / "HALT.lock"
                actor = str(body.get("actor", "COCKPIT_OPERATOR"))
                if body.get("arm"):
                    halt_path.write_text(f"HALTED by {actor}\n", encoding="utf-8")
                    _record_fmsb_audit("KILL_SWITCH_ARMED", actor, "Fiduciary/Audit", "CRITICAL", "Emergency Kill Switch armed; HALT.lock created and outbound API throttled.")
                else:
                    halt_path.unlink(missing_ok=True)
                    _record_fmsb_audit("KILL_SWITCH_DISARMED", actor, "Fiduciary/Audit", "INFO", "Emergency Kill Switch disarmed; HALT.lock cleared.")
                self._send_json(HTTPStatus.OK, {"halt_active": halt_path.exists()})
            elif parsed.path == "/api/audit":
                ok = _record_fmsb_audit(
                    event_type=str(body.get("event_type", "PMS_EVENT")),
                    actor=str(body.get("actor", "PMS_DESK")),
                    category=str(body.get("category", "Fiduciary/Audit")),
                    severity=str(body.get("severity", "INFO")),
                    message=str(body.get("message", "")),
                )
                self._send_json(HTTPStatus.OK, {"logged": ok})
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
        except Exception as e:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(e)})


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), CockpitHandler)
    url = f"http://{HOST}:{PORT}"
    print(f"OBX25 Cockpit Server running at {url} (Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down cockpit server...")
        server.shutdown()


if __name__ == "__main__":
    main()
