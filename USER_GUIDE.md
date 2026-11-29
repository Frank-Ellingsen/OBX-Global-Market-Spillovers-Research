# OBX25 Global Market Spillovers & Quantitative PMS — User Guide

Operational manual for daily portfolio controlling, pre-open spillover forecasting (`<= 08:45 CET`), FMSB-compliant opening auction execution (`09:00 CET`), intraday risk monitoring, and post-close P&L reconciliation (`16:25–16:30 CET`).

---

## 1. Daily Operating Schedule (`08:35 – 16:30 CET`)

| Time (CET) | Window | Automated / Manual Action | Primary Tool |
| :--- | :--- | :--- | :--- |
| **08:35** | Pre-Open Prep | Windows Task `OBX25_Morning_PreOpen` refreshes overnight US/Tokyo/commodity data, freezes `<= 08:45 CET` features, and runs the 7-agent CIO + Narrative Committee. | `run_daily_pipeline.bat morning` |
| **08:45** | Information Cutoff | All predictors frozen (`M0`–`M5`). Verify Black-Litterman posterior (`M5 Prior + Agentkomité -> Posterior`) and VIX stress buffer (`< 25.0`). | PMS (`/pms`) |
| **08:50** | Risk Gatekeeper | Confirm `>= 3.0x` Expected Edge / Round-Trip Friction ratio and review `AtTheOpening` collar limits (`±30 bps` default). | PMS (`/pms`) |
| **09:00 – 09:00:15** | Oslo Opening Auction | Euronext uncrossing. Trigger **Never-Chase** (`09:00 Uncross & 09:00:15 Never-Chase`) to confirm fills and purge unfilled collar breaches. | PMS (`/pms`) |
| **09:00 – 16:25** | Intraday Monitoring | Monitor `Slippage (bps)` variance chips, use `+ 13:15 AI-Brief` to verify breaking news/rumors, and keep emergency **Kill Switch** ready. | PMS (`/pms`) & Cockpit (`:8080`) |
| **16:26 – 16:30** | Post-Close Reconciliation | Windows Task `OBX25_Evening_EOD_Reconcile` reconciles P&L, *Fritaksmetoden* vs. derivatives tax ledger, and syncs DuckDB + `.xlsx` + CSV + Markdown reports. | `run_daily_pipeline.bat eod` & `Eksporter Excel` |

---

## 2. Launching the Platform

### Option A: Unified HTML Cockpit & PMS Suite (Recommended)
Double-click `start_cockpit.bat` (or run `.\start_cockpit.bat` in PowerShell):
- **Unified Cockpit**: `http://127.0.0.1:8080` (`index.html`)
- **25-Stock Quantitative PMS Dashboard**: `http://127.0.0.1:8080/pms` (`OBX_Portfolio_Management_System_(PMS).html`)
- **Autonomous Intraday Trading & Replay PMS**: `http://127.0.0.1:8080/autonomous` (`OBX_Autonomous_Trading_PMS.html`)

`start_cockpit.bat` detects `.venv` or `C:\venvs\obx25` automatically and launches `control_server.py` on port `8080`. If port `8080` is already listening, it opens the browser directly.

### Option B: Standalone Streamlit Research Workbench
Double-click `start_workbench.bat` to open `app.py` at `http://localhost:8501`.

---

## 3. Unified Cockpit (`http://127.0.0.1:8080`)

The Cockpit (`index.html` backed by `control_server.py`) is the central command center for running scripts, inspecting DuckDB tables, and launching Streamlit apps:

- **Pipeline Job Runner**: Trigger data ingestion, feature engineering, modeling, or daily reconciliation via `POST /api/run` and watch live stdout/stderr logs.
- **Streamlit App Launcher** (`POST /api/launch-streamlit`):
  - **`:8501` Core Research Workbench** (`app.py`) — M0–M5 ladder, GARCH-X, lead-lag heatmaps.
  - **`:8502` Finance Knowledge Chatbot** (`finance_knowledge_bank/scripts/chatbot_app.py`) — Dual-Vault Hybrid RAG + read-only Text-to-SQL.
  - **`:8503` DuckDB SQL & A/B Visualizer** (`duckdb_query_and_ab_visualizer.py`) — Direct SQL queries & Diebold-Mariano / Memmel tests.
  - **`:8504` Agentic Spillover Workbench** (`app_spillover_workbench.py`) — Interactive Narrative Committee & scenario simulation.
- **Two-Step Kill Switch**: Clicking **HALT** arms a **5-second countdown** (`Confirm HALT (5s)`). Click a second time before the timer reaches `0s` to write `HALT.lock` and log `KILL_SWITCH_ARMED` into DuckDB (`fmsb_audit_log`). If you do not confirm within 5 seconds, it auto-disarms safely.

---

## 4. Quantitative PMS Dashboard (`http://127.0.0.1:8080/pms`)

The PMS dashboard follows Tufte's high Data-Ink Ratio principles and implements all FMSB usability controls (`H-01` through `H-05`).

### 4.1 Top Header Controls
- **Mode Badge**: Shows `Live API · DuckDB Tilkoblet` when served by `control_server.py`, or `Modus: Frittstående` if opened offline as a static HTML file.
- **`Kompakt (1080p)` Switch (`H-04`)**: Native accessible toggle (`<input type="checkbox" switch>`) that reduces table and panel padding (`12px` -> `6px`) so both the OBX25 positions table and execution blotter fit cleanly on `1920x1080` screens. Auto-activates when viewport width `< 1440px` or height `<= 900px`.
- **Makro- & Spillover-regime**: Switch between `Baseline (08:45 CET)`, `Brent-sjokk (+4,2 %)`, `US VIX-spike (+5,8 pt)`, and `USD/NOK-svekkelse (+1,9 %)`.
- **`Eksporter Excel` / `Eksporter CSV`**: Downloads `07_backtest/obx_portfolio_reconciliation.xlsx` via `GET /api/export-excel` for EOD controller sign-off, or exports the current positions view to `.csv`.

### 4.2 KPI Strip & VIX Stress Bullet Graph (`H-02`)
- **Sanntids NAV (MNOK)** & **Daglig P&L (Real. / Ureal.)**: Portfolio value and realized/unrealized split.
- **Daglig Alpha & Rullende IC**: Displays daily alpha (bps), rolling 60-day Information Coefficient (`IC(60d): +0,485`), Sharpe, and Deflated Sharpe Ratio (`DSR`).
- **GARCH-X Vol / VIX Stressbuffer**: Includes a **Stephen Few Bullet Graph** showing current VIX against the **`25,0` crisis threshold** (vertical red marker) and exact buffer distance (`Buffer til 25,0: +9,6 pt`).

### 4.3 Global Spillovers & Black-Litterman Bridge (`H-02`)
- Displays strict `<= 08:45 CET` overnight predictors (S&P 500, Nikkei 225, Brent Crude, USD/NOK, VIX).
- **Black-Litterman Signal Bridge (`#bl-decomp-bar`)**: Shows the transparent math from quantitative prior to final tradeable signal:
  `M5 Prior (+76,6 bps) + Agentkomité (-5,0 bps, vekt 26 %) -> Posterior (+75,3 bps)` alongside the `>= 3.0x` friction ratio and HRP energy sector cap (`< 35 %`).

### 4.4 HRP Dendrogram & Positions Table (`H-03`)
- **HRP Dendrogram**: Click any sector node (`Energi`, `Shipping`, `Finans`, `Industri`, `Sjømat`) to filter the OBX25 positions table.
- **Sortable Columns**: Click any column header (`Ticker`, `Sektor`, `Slippage (bps)`, `Vekt %`, etc.) to sort in-place.
- **`Slippage (bps)` Variance Chips**:
  - **Green (`< 3,0 bps`)**: Normal opening auction execution.
  - **Amber (`3,0 – 10,0 bps`)**: Elevated market impact; review limit collar.
  - **Red (`> 10,0 bps`)**: Collar breach / slippage outlier; inspect before increasing size.

### 4.5 FMSB 3.0x Friction Guard & Opening Auction Execution (`H-03`)
1. Click a row in the positions table (or select a ticker in the order ticket) to load its reference price and `AtTheOpening` collar (`±30 bps`).
2. Adjust quantity via the slider or numeric input; the **3.0x Friction Meter** updates in real time. Orders with `< 3.0x` edge-to-cost multiple are automatically blocked.
3. Click **`09:00 Uncross & 09:00:15 Never-Chase`** after the `09:00 CET` auction to transition approved orders to `UTFYLT` and purge any unfilled collar breaches (`CANCELLED_UNFILLED`), logging the action to the audit stream.

### 4.6 AI Desk Analyst & FMSB Audit Stream (`H-05`)
- **Category Filter Pills**: Filter the log by `Alle`, `Kun Handlingskrevende`, `Fiduciary/Audit`, or `Makro/Olje`.
- **Severity Accents**: Left-border color bars distinguish critical halts (`sev-critical`), actionable alerts (`sev-action`), audit trails (`sev-audit`), and macro briefings (`sev-macro`).
- **`+ 13:15 AI-Brief`**: Simulates/injects an intraday Desk Analyst verification check (e.g., filtering unconfirmed Red Sea tanker rumors to prevent panic liquidation).

### 4.7 Two-Step Emergency Kill Switch (`H-01`)
1. Click **`Aktiver Nødstopp (Kill Switch)`** once -> button enters armed state for **5 seconds** (`Bekreft FULL NØDSTOPP (5s)`).
2. Click again within 5 seconds ->
   - Cancels all working `AtTheOpening` orders in the blotter.
   - Throttles outbound Saxo OpenAPI routing (`STRUPET · HALTED`).
   - Displays the pulsing red `#halt-banner` (respects `prefers-reduced-motion`).
   - Sends `POST /api/halt` and `POST /api/audit` to persist `HALT.lock` and log `KILL_SWITCH_ARMED` in DuckDB (`fmsb_audit_log`).
3. Click **`Lås opp & gjenoppta drift`** inside the halt banner to clear `HALT.lock` and restore normal operation.

### 4.8 Autonomous Intraday Trading & Replay PMS (`http://127.0.0.1:8080/autonomous`)
- **Simulation Clock & Milestones (`08:30 – 16:25 CET`)**: Run continuous simulation (`1x`, `5x`, `20x`) or click any of the 8 session milestones (`08:35 AI nyhetsskanning`, `08:45 Pre-open datalås`, `09:00 Åpningsauksjon`, `10:30 Formiddagsmom.`, `14:30 US makro`, `15:30 Wall St åpning`, `16:20 Før-slutt`, `16:25 EOD sluttoppgjør`) to jump forward/backward deterministically.
- **Macro Shock Scenarios**: Test portfolio resilience across `Basis-smitte (+55 bps)`, `OPEC+ Oljesjokk (Brent +4,8 %)`, `Trump-toll & Høy-VIX Sjokk (VIX 27,8 -> Contagion Defense)`, and `NVIDIA / Huang Capex-rally`.
- **95% AI Noise Filter & T+0 Identity**: Toggle between filtered signals (`Kun Signaler`) and full social/news noise, inspect the 7 core OBX25 MTM positions, download the live `.xlsx` ledger (`Hovedbok (.xlsx)`), or arm the 5-second two-step Kill Switch synced with `HALT.lock` and DuckDB `fmsb_audit_log`.

### 4.9 FMSB (2026) Guardrails & Telegram Alerts (`v3`)
`scripts/daily_scheduler_and_pnl_reconciler.py` (`OBXDailyOrchestratorV3`) enforces all five FMSB rules via `agents/fmsb_risk_guardrails.py` (`20%` NAV ticket cap, `1.5%` ADV cap, `±50 bps` hard collar, `>= 3.0x` friction gatekeeper, `VIX >= 25.0` systemic circuit breaker + `> 60 bps` model-agent divergence 50% brake, and `09:00:15` Never-Chase verification) and dispatches formatted alerts via `scripts/telegram_notifier.py`:
```powershell
# Default dry-run / mock Telegram mode (safe for testing & local runs)
python scripts/daily_scheduler_and_pnl_reconciler.py 2026-11-30 --live

# Live Telegram Bot dispatch (reads TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID from environment / .env)
python scripts/daily_scheduler_and_pnl_reconciler.py 2026-11-30 --live --live-telegram

# Dedicated 100,000 NOK Start Portfolio Sleeve (writes *_100k tables & obx_portfolio_reconciliation_100k.xlsx)
.\run_obx_trader_100k.bat 2026-11-30
```

---

## 5. Windows 11 Automated Scheduling

To run morning (`08:35 CET`) and EOD (`16:26 CET`) workflows automatically Monday–Friday:

1. **Install Scheduled Tasks**:
   ```powershell
   .\setup_windows_tasks.bat
   # Or directly via PowerShell (-Mode All | Pipeline | Trader100k):
   powershell -ExecutionPolicy Bypass -File .\scripts\setup_task_scheduler.ps1 -Mode All
   ```
   This registers four tasks under `-LogonType Interactive -RunLevel Limited` (with `-WakeToRun`, `-AllowStartIfOnBatteries`, and `-StartWhenAvailable` so `G:\My Drive` and user Python packages remain accessible without UAC isolation):
   - `OBX25_Morning_PreOpen` -> `run_daily_pipeline.bat morning` (`08:35` Mon–Fri)
   - `OBX25_Evening_EOD_Reconcile` -> `run_daily_pipeline.bat eod` (`16:26` Mon–Fri)
   - `OBX25_TradingDesk_Morning_0835` -> `run_obx_trader_100k.bat auto --no-pause` (`08:35` Mon–Fri)
   - `OBX25_TradingDesk_Evening_1625` -> `run_obx_trader_100k.bat auto --no-pause` (`16:25` Mon–Fri)

2. **Manual CLI Modes**:
   ```powershell
   .\run_daily_pipeline.bat morning   # Overnight refresh + 08:45 CIO & collar generation
   .\run_daily_pipeline.bat eod       # Post-close P&L + tax reconciliation + Excel/DuckDB sync
   .\run_daily_pipeline.bat full      # Morning + EOD + Dual-Vault RAG sync
   .\run_daily_pipeline.bat auto      # Morning before 12:00, EOD at/after 12:00
   ```
   Logs are written to `logs\trading_pipeline_YYYYMMDD.log`.

---

## 6. Knowledge Bank & Dual-Vault RAG Sync

Whenever you add or update Markdown/PDF research or governance documents in `finance_knowledge_bank/`, re-index both **ChromaDB** (`%LOCALAPPDATA%\OBX25_Spillovers\chroma_finance_kb`) and the **DuckDB + BM25 Knowledge Vault** (`finance_knowledge_bank\storage\finance_vector_vault.duckdb`):

```powershell
python -u finance_knowledge_bank/scripts/update_vectordb.py --all
```

Query the updated knowledge bank via the RAG Chatbot (`:8502`) launched from the Unified Cockpit.

---

## 7. Verification & Troubleshooting

### Run the Full Automated Test Suite (24 Tests)
```powershell
python -u -m unittest discover -s "G:\My Drive\OBX Global Market Spillovers Research\tests" -v
```
This verifies pipeline data integrity, zero `t+1` look-ahead leakage, `3.0x` friction & *Fritaksmetoden* tax accounting, FMSB Rules 1–5 & `OBXDailyOrchestratorV3` Telegram dispatch, Dual-Vault RAG retrieval, headless Streamlit `AppTest`, and Cockpit/PMS HTTP endpoints (`/pms`, `/autonomous`, `/api/status`, `/api/audit`, `/api/export-excel`).

### Common Issues
- **Kill Switch stays active after restart**: Check for `07_backtest/HALT.lock` or click **Lås opp & gjenoppta drift** in `/pms` (or **UNLOCK** in `:8080`).
- **DuckDB file lock on Windows**: Ensure no long-running interactive Python shell is holding an open read-write connection to `obx_spillovers.duckdb`. All Cockpit and Streamlit handlers use short-lived connections.
- **Task Scheduler fails to access `G:\My Drive`**: Verify the tasks were created with `/rl LIMITED` (via `setup_windows_tasks.bat`) rather than "Run with highest privileges", which isolates mapped drives in Windows 11.
