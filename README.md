# OBX Global Market Spillovers Research

Quantitative research pipeline, agentic pre-open decision system, and interactive DuckDB/Streamlit/HTML PMS workbench for analyzing **24-hour global financial market information transmission** into the **Oslo Børs (OBX)** benchmark.

Designed around strict chronological information ordering (`<= 08:45 CET` pre-open cutoff), a seven-layer data architecture, walk-forward Ridge/Logistic/GARCH-X(1,1) modeling, formal econometric hypothesis testing, and FMSB-compliant `AtTheOpening` execution & reconciliation.

> **Operational Documentation**: See [USER_GUIDE.md](USER_GUIDE.md) for step-by-step daily workflows (`08:35–16:30 CET`), Cockpit & PMS controls, Windows 11 Task Scheduler usage, and troubleshooting.

---

## 1. Core Research Thesis & Hypotheses

Oslo Børs closes at `16:25 CET` on day $t-1$ and reopens at `09:00 CET` on day $t$. During this ~17-hour overnight window, global risk pricing propagates sequentially across North America, East Asia, and continuous overnight derivatives/commodities.

The pipeline evaluates five primary hypotheses:

1. **US Lead-Lag Transmission**: Whether completed US equity, VIX, and Treasury yield shifts (`22:00 CET`) predict Oslo's opening auction and volatility.
2. **Asian Incremental Value**: Whether Tokyo (`^N225`, closing `06:00 UTC` / `07:00 CET`, strictly prior to `08:45 CET`) adds incremental out-of-sample accuracy beyond the US close.
3. **Overnight Exogenous Information**: Whether Brent/WTI crude, gold, USD/NOK, EUR/NOK, and US index futures explain additional variance for an energy- and shipping-heavy Norwegian market.
4. **Volatility vs. Return Asymmetry**: Whether global shocks transmit more reliably into conditional volatility (`GARCH-X(1,1)`) than into directional intraday returns.
5. **Regime-Dependent Instability**: Whether cross-market transmission shifts during crises (2014–2016 Oil Crash, 2020 COVID-19, 2022 Ukraine/Energy Shock) and high-VIX regimes (`VIX >= 25`).

---

## 2. Information Chronology (`<= 08:45 CET` Cutoff)

```text
[Day t-1: 16:25 CET] ──► Oslo Børs Closes (Lagged OBX State Finalized)
         │
[Day t-1: 22:00 CET] ──► US Cash Session Closes (S&P 500, Nasdaq, Russell 2000, VIX, FRED 2Y/10Y)
         │
[Day t:   06:00 UTC] ──► Tokyo Market Closes (Nikkei 225 Finalized; <= 08:45 CET)
         │
[Day t:   08:45 CET] ──► PRE-OPEN FORECAST CUTOFF (All Predictors Frozen)
         │
[Day t:   09:00 CET] ──► Oslo Børs Opens (Opening Auction Gap Realized)
         │
[Day t:   16:25 CET] ──► Oslo Børs Closes (Intraday Return Realized)
```

> **Microstructure & Leakage Controls**:
> - **25-Constituent OBX Basket (`target_basket_gap_ret`)**: Built from individual `equity_*.parquet` opening auction prices to avoid Yahoo Finance's stale `OBX.OL` index `Open` print (`10.0%` exact-zero gaps vs. `< 0.1%` for the constituent basket).
> - **Strict Asian Cutoff**: Models `M3`–`M5` (`strict_cutoff=True`) use **Nikkei 225** only (`06:00 UTC` close). Hang Seng (`^HSI`) and Shanghai (`000001.SS`) daily closes settle at `09:00–10:00 CET/CEST` and are retained in the feature matrix solely for ex-post sensitivity diagnostics.
> - **Calendar & DST Controls**: Explicit US/Europe DST divergence (`feat_ctrl_dst_divergence`), US/Asia holiday masking (`feat_ctrl_us_holiday`, `feat_ctrl_asia_holiday`), and factor staleness counters (`audit_*_staleness_days`).

---

## 3. Seven-Layer Project Architecture

| Layer / Folder | Purpose | Key Artifacts |
| :--- | :--- | :--- |
| **Layer 1** `01_reference/` | Security master with per-stock effective listing dates (26 tracked securities, incl. `HAUTO.OL`, `VAR.OL`, `VEND.OL`, `KMAR.OL`) | `obx_security_master.parquet`, `.csv` |
| **Layer 2** `02_raw/` | Unadjusted OHLCV (`oslo/`, `global/`), FRED macro (`macro_fred_daily.parquet`), corporate actions (`corporate_actions/`), and `<= 08:45 CET` snapshots (`snapshots/`) | `index_OBX.parquet`, `equity_*.parquet`, `factor_*.parquet`, `obx_corporate_actions.parquet` |
| **Layer 3** `03_processed_market/` | Log returns, Parkinson realized volatility, lagged OBX dynamics, and 25-constituent basket targets | `obx_processed_targets_and_features.parquet` |
| **Layer 4** `04_global_factors/` | Exchange-timezone-normalized global factors aligned to Oslo trading dates | `global_factors_aligned_utc.parquet` |
| **Phase 4** `04_diagnostics/` | Lead-lag correlation matrices, lag-decay structure, regime breakdowns, and publication figures | `phase4_diagnostics_summary.txt`, `fig1_*.png`..`fig3_*.png` |
| **Layer 5** `05_features/` | Consolidated daily feature matrix (`2,964 × 84` through `2026-11-27`), crisis/volatility regime tags, Newsweb outlier audit | `feature_matrix_daily.parquet`, `feature_data_dictionary.csv`, `top_outliers_for_newsweb_audit.csv`, `regime_comparison_summary.csv` |
| **Layer 6** `06_models/` | Out-of-sample walk-forward predictions (Ridge, Logistic, GARCH-X) | `walk_forward_predictions.parquet`, `garch_x_volatility_predictions.parquet`, `logistic_direction_summary.csv` |
| **Layer 7** `07_backtest/` | Multi-tier cost backtests (`0/2/5/10 bps`), A/B hypothesis tests, feature ablation, multi-sheet Excel portfolio reconciliation, daily P&L/blotter CSVs, and FMSB audit reports (`reports/`) | `walk_forward_model_ladder_summary.csv`, `hypothesis_testing_ab_results.csv`, `obx_portfolio_reconciliation.xlsx`, `obx_daily_pnl_ledger.csv`, `tax_ledger_summary.csv` |
| **Core & Agents** `core/`, `agents/` | Single-source econometrics (`core/econometrics.py`), 7-agent CIO hierarchy, 4-agent Narrative Committee, FMSB (2026) Rules 1–5 risk guardrails, Black-Litterman bridge, and `AtTheOpening` Limit-Collar router | `agents/orchestrator.py`, `agents/news_and_narrative_agent.py`, `agents/fmsb_risk_guardrails.py` |
| **Ops & RAG** `scripts/`, `finance_knowledge_bank/` | Daily auction scheduler & P&L reconciler (v3), Telegram alert engine (`urllib`), *Fritaksmetoden* tax/drift accounting, STL/SARIMAX diagnostics, usability/FMSB specs, and Dual-Vault RAG (`DuckDB/BM25` + `ChromaDB`) | `scripts/daily_scheduler_and_pnl_reconciler.py`, `scripts/telegram_notifier.py`, `finance_knowledge_bank/scripts/update_vectordb.py`, `chatbot_app.py` |
| **Notebooks & Tests** `notebooks/`, `tests/` | PyCaret time-series workbench and 24-test automated `unittest` + headless Streamlit `AppTest` + HTTP Cockpit/PMS suite | `notebooks/obx_pycaret_timeseries_analysis.ipynb`, `tests/test_*.py` |
| **Analytics DB** | Embedded analytical SQL store synced with research, live P&L reconciliation tables, and persistent `fmsb_audit_log` | `obx_spillovers.duckdb` |

---

## 4. Pipeline & Cockpit Modules

| Module | Phase / Role | Description |
| :--- | :--- | :--- |
| `ingest_market_data.py` | Phase 1 | Builds Layer 1 security master, downloads `OBX.OL`, 25 constituents, corporate actions, 16 global factors, and FRED Treasury yields; includes `capture_preopen_snapshot_0845()`. |
| `process_features.py` | Phases 2–3 | Normalizes exchange timezones, builds 25-constituent basket targets, computes `M1`–`M5` features, DST/holiday controls, and outputs `05_features/feature_matrix_daily.parquet`. |
| `tag_crisis_regimes.py` | Phase 3 Ext | Adds historical crisis flags, VIX/drawdown/realized-vol regimes, and exports the Newsweb outlier audit table. |
| `run_phase4_diagnostics.py` | Phase 4 | Computes lead-lag correlations, lag decay (`t-0` to `t-5`), regime correlation tables, and saves diagnostic plots in `04_diagnostics/`. |
| `run_all_models.py` | Phases 5–8 | Runs rolling (5Y) & expanding walk-forward Ridge (`M0`–`M5`), Logistic classifier, `GARCH(1,1)` vs. `GARCH-X(1,1)`, Diebold-Mariano (HAC), Jobson-Korkie & Memmel Sharpe tests, and feature ablation. |
| `update_pipeline.py` | Phase 9 | Checks data freshness, runs incremental/full pipeline refresh when stale (`--force` supported), and syncs research tables into `obx_spillovers.duckdb`. |
| `agents/orchestrator.py` | Pre-Open `08:45` | Executes the 7-agent CIO hierarchy + optional qualitative `news_and_narrative_agent.py` Black-Litterman posterior & `AtTheOpening` Limit-Collar ticket. |
| `agents/fmsb_risk_guardrails.py` | FMSB Guardrails | Deterministic FMSB (2026) Rules 1–5 engine: 20% NAV ticket cap, 1.5% ADV cap, ±50 bps hard collar, ≥3.0x friction gate, VIX ≥25.0 circuit breaker & divergence brake, and 09:00:15 Never-Chase invariant. |
| `scripts/daily_scheduler_and_pnl_reconciler.py` | Intraday / `16:25` | v3 Orchestrator (`OBXDailyOrchestratorV3`) combining `08:35–16:30 CET` auction collar routing, FMSB Rules 1–5 checks, `TelegramNotifier` alerts (`--live-telegram`), `09:00:15 CET` Never-Chase reconciliation, EOD P&L attribution, and DuckDB/Excel/CSV/Markdown sync. |
| `scripts/telegram_notifier.py` | Alerting | Dependency-free (`urllib.request`) HTML Telegram Bot dispatcher for `08:35` briefings, `08:50` order proposals, `09:00:15` Never-Chase logs, FMSB circuit breakers, and `16:30` EOD P&L summaries (defaults to dry-run mock mode). |
| `index.html` & `control_server.py` | Unified Hub `:8080` | Local web cockpit launching all pipeline jobs, serving both `/pms` and `/autonomous`, exposing `/api/status`, `/api/run`, `/api/launch-streamlit`, `/api/halt`, `/api/audit`, and `/api/export-excel`, and launching Streamlit apps (`:8501`–`:8504`). |
| `OBX_Portfolio_Management_System_(PMS).html` | Quantitative PMS (`/pms`) | Institutional 25-stock Quantitative PMS with two-step 5s Kill Switch & DuckDB `fmsb_audit_log`, VIX vs `25.0` Bullet Graph & `IC(60d)`, Black-Litterman decomposition bar, HRP dendrogram, sortable `Slippage (bps)` table, `09:00:15` Never-Chase button, severity-filtered AI Briefing stream, and `Kompakt (1080p)` switch. |
| `OBX_Autonomous_Trading_PMS.html` | Autonomous PMS (`/autonomous`) | Interactive `08:30–16:25 CET` paper-trading & scenario replay terminal (`1x/5x/20x` clock, 8 time-jump milestones, 4 macro shock scenarios, 95% AI noise filter, 7 core OBX25 MTM positions, two-step Kill Switch, and `T+0` reconciliation identity). |
| `scripts/obx_autonomous_trader_100k.py` / `run_obx_trader_100k.bat` | 100k Start Sleeve | Autonomous `100,000 NOK` start-portfolio engine (`2026-11-30`) with isolated DuckDB tables (`*_100k`), Tufte Excel (`07_backtest/obx_portfolio_reconciliation_100k.xlsx`), CSVs (`07_backtest/100k_sleeve/`), FMSB Rules 1–5, and Telegram dispatch. |
| `run_daily_pipeline.bat` / `setup_windows_tasks.bat` / `scripts/setup_task_scheduler.ps1` | Automation | Unified Windows 11 Task Scheduler installer (`-WakeToRun`, `-AllowStartIfOnBatteries`, `-RunLevel Limited`) registering `OBX25_Morning_PreOpen` (`08:35`), `OBX25_Evening_EOD_Reconcile` (`16:26`), `OBX25_TradingDesk_Morning_0835` (`08:35`), and `OBX25_TradingDesk_Evening_1625` (`16:25`, Mon–Fri). |
| `start_cockpit.bat` / `start_workbench.bat` | Launchers | Windows one-click launchers for the `:8080` HTML Cockpit and `:8501` Streamlit Research Workbench. |

---

## 5. Modeling Ladder (`M0` to `M5`)

| Tier | Name | Feature Set (Strict `<= 08:45 CET`) |
| :--- | :--- | :--- |
| **M0** | `M0_Naive` | Constant zero / unconditional baseline |
| **M1** | `M1_OBX_Only` | Lagged OBX returns (`1d`, `5d`, intraday, gap), `20d`/`60d` Parkinson vol, drawdown, high-low range, constituent breadth, aggregate volume ratio (`10` features) |
| **M2** | `M2_Plus_US` | `M1` + S&P 500, S&P intraday, Nasdaq, Russell 2000, VIX level/change, US 10Y/2Y yield changes & 10s2s slope (`19` features) |
| **M3** | `M3_Plus_Asia` | `M2` + Tokyo Nikkei 225 return (`20` features) |
| **M4** | `M4_Plus_Overnight` | `M3` + Brent, WTI, Gold, USD/NOK, EUR/NOK, EUR/USD, S&P & Nasdaq futures (`28` features) |
| **M5** | `M5_Full_Interactions` | `M4` + US–Nikkei same-sign/confirm/reversal/spread, Brent–US confirm, NOK–Brent ratio, DST/holiday controls, VIX & crisis flags (`39` features) |

---

## 6. Key Empirical Findings (`2015–2026`, OOS `2020–2026`)

- **Semi-Strong Efficiency at the Oslo Open**:
  - Overnight global signals predict **25-constituent opening gaps (`target_basket_gap_ret`)** with **`+0.485` OOS correlation** and **`67.1%` hit rate** (`M4`), whereas **intraday returns (`target_basket_intraday_ret`)** show near-zero predictability (`+0.028` OOS correlation).
- **Nikkei 225 & Overnight Incremental Value**:
  - Logistic gap-direction ROC-AUC improves monotonically from **`0.489`** (`M1`) → **`0.678`** (`M2`) → **`0.729`** (`M3 +Nikkei`) → **`0.734`** (`M4 +Brent/FX`), with Pesaran-Timmermann $p < 0.0001$.
  - Diebold-Mariano (HAC): `M3 (+Nikkei)` vs. `M2 (US Only)` is statistically significant ($p = 0.0191$); `M4 (+Overnight)` vs. `M2` is significant ($p = 0.0259$, Memmel Sharpe $p = 0.0084$).
- **Volatility Spillovers (`GARCH-X(1,1)`)**:
  - Incorporating VIX innovations, `|Brent|`, and `|S&P Futures|` improves out-of-sample QLIKE (`0.4043` vs. `0.4191`) and realized-volatility correlation (`0.6416` vs. `0.6100`) over `GARCH(1,1)`.

> **Live Execution Note**: Opening-gap backtests (`ln(Open_t / Close_{t-1})`) measure overnight information value. For live `08:45 CET` deployment, apply forecasts to **opening-auction limit pricing**, **overnight proxy hedging** (Brent futures / EQNR ADR), or **GARCH-X risk-budget scaling**.

---

## 7. Quick Start

### Prerequisites
Python 3.10+ with `requirements.txt`:
```powershell
pip install -r requirements.txt
```

### Launch the Unified Cockpit & Quantitative PMS (`:8080`)
Double-click `start_cockpit.bat` or run:
```powershell
.\start_cockpit.bat
```
- **Unified Cockpit**: **http://127.0.0.1:8080**
- **Quantitative PMS Dashboard**: **http://127.0.0.1:8080/pms**

### Run the Full Research Pipeline
```powershell
python update_pipeline.py "G:\My Drive\OBX Global Market Spillovers Research" --force
```

### Run Automated Integrity & PMS Tests (24 Tests)
```powershell
python -m unittest discover -s "G:\My Drive\OBX Global Market Spillovers Research\tests" -v
```
Tests verify: no duplicate dates or `inf`s, 100% schema alignment across scripts, strict `<= 08:45 CET` cutoff enforcement, constituent basket gap quality, zero `t+1` look-ahead leakage, Memmel/DM math parity, DuckDB table & `fmsb_audit_log` sync, Dual-Vault RAG indexing, and Cockpit/PMS HTTP routes (`/pms`, `/api/status`, `/api/audit`, `/api/export-excel`).

### Launch the Streamlit Research Workbench (`:8501`)
Double-click `start_workbench.bat` or run:
```powershell
.\start_workbench.bat
```
Then open **http://localhost:8501** (or launch `:8501`–`:8504` directly from the Unified Cockpit).

### Install Windows 11 Daily Automation (`08:35` & `16:26 CET`)
```powershell
.\setup_windows_tasks.bat
```
Registers `OBX25_Morning_PreOpen` (`08:35` Mon–Fri) and `OBX25_Evening_EOD_Reconcile` (`16:26` Mon–Fri) in Windows Task Scheduler under `/rl LIMITED` so `G:\My Drive` remains accessible. See [USER_GUIDE.md](USER_GUIDE.md) for full operating instructions.
