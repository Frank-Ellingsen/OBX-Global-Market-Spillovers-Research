#!/usr/bin/env python3
"""
OBX25 Local Cockpit & Process Runner Server (Python stdlib only)
Serves index.html on http://127.0.0.1:8080 and executes pipeline workflows,
agent cycles, tests, and Streamlit apps locally.
"""

import csv
import json
import socket
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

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
        "tax_ledger": _read_csv_rows("07_backtest/tax_ledger_summary.csv"),
        "drift_audit": _read_csv_rows("07_backtest/drift_audit_summary.csv"),
        "jobs": {
            jid: {"status": st["status"], "returncode": st["returncode"], "log": "".join(st["lines"][-80:])}
            for jid, st in _JOBS.items()
        },
    }


class CockpitHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args) -> None:
        pass

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            html_bytes = (PROJECT_ROOT / "index.html").read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_bytes)))
            self.end_headers()
            self.wfile.write(html_bytes)
        elif parsed.path == "/api/status":
            self._send_json(HTTPStatus.OK, _build_status_payload())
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
                if body.get("arm"):
                    halt_path.write_text("HALTED via index.html Cockpit\n", encoding="utf-8")
                else:
                    halt_path.unlink(missing_ok=True)
                self._send_json(HTTPStatus.OK, {"halt_active": halt_path.exists()})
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
