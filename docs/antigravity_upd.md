# ANTIGRAVITY: Autonomous OBX25 Multi-Agent Hedge Fund & 24h Spillover Engine
**Master Project Blueprint, Agentic Architecture, and Operations Runbook**  
*Project Horizon: 6-Month Live Forward-Testing (November 30, 2026 – May 31, 2027)*  
*Operating Venue: Oslo Børs (OBX Universe) & 24-Hour Global Macro Relay*

---

## 1. Executive Charter & Economic Thesis

### 1.1 The Core Quantitative Edge
Stock exchanges do not operate in isolation. In modern globalized financial markets, monetary policy, macroeconomic data, risk appetite, and commodity shocks circulate across a continuous 24-hour cycle. 

Between the closing bell of the Oslo Børs at 16:25 CET on day $t-1$ and the subsequent pre-open auction at 09:00 CET on day $t$, an overnight window of approximately seventeen hours elapses. During this inter-session gap:
1. **The North American session completes (22:00 CET)**: S&P 500, Nasdaq-100, Russell 2000, CBOE VIX, and FRED US Treasury yields (2Y, 10Y, 10s2s spread) settle.
2. **East Asian markets trade and close (07:00 CET / 06:00 UTC)**: Tokyo's Nikkei 225 finalizes its session, serving as an empirical confirmation or reversal of American price action.
3. **Overnight continuous venues trade (up to 08:45 CET)**: Front-month ICE Brent crude oil futures, currency crosses (USD/NOK, EUR/NOK), and CME index futures trade continuously.

Because the Oslo Børs (OBX) is heavily weighted toward offshore energy, maritime shipping, marine aquaculture, and materials, it exhibits pronounced sensitivity to overnight international shocks. Out-of-sample empirical research (2020–2026) demonstrates that:
* Overnight global signals predict **opening auction price gaps (`target_basket_gap_ret`)** with **+0.485 correlation** and a **56.8% to 67.1% directional hit rate** (M4/M5 models).
* Conversely, global overnight signals show **near-zero predictive power on intraday returns (`target_basket_intraday_ret`, correlation +0.028)**, confirming that the Oslo opening auction is semi-strong efficient and prices in overnight news immediately.
* Alpha exists in **pre-open auction limit positioning, volatility-targeted risk sizing, and selective gap capture**, provided execution frictions and company-specific news are rigorously managed.

---

## 2. Deterministic ML vs. Agentic AI: The Boundary Principle

A foundational failure mode in financial AI is deploying generative Large Language Models (LLMs) to perform mathematical optimization, or relying on unconstrained machine learning models without qualitative safety filters. 

Project **Antigravity** enforces a strict structural separation of concerns:

```
┌────────────────────────────────────────────────────────────────────────┐
│                   DETERMINISTIC MACHINE LEARNING LAYER                 │
│                      (100% Closed-Form Mathematics)                    │
│                                                                        │
│  • Feature Processing: Log returns, Parkinson vol, UTC alignment       │
│  • M0–M5 Model Ladder: Walk-forward L2 Ridge regression (shrinkage)    │
│  • Volatility Modeling: Vectorized GARCH-X(1,1) conditional variance   │
│  • Time Series Diagnostics: STL decomposition, SARIMAX, and Prophet    │
│  • Friction Gate: Deterministic 3.0x profit-to-friction verification    │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Quantitative Forecasts & Vol Sizing
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                        AGENTIC AI REASONING LAYER                      │
│                  (Natural Language & Committee Governance)             │
│                                                                        │
│  • Chronology Sentinel: 08:45 CET cutoff enforcement & data validation │
│  • Macro Regime Classifier: VIX thresholds, yield curve stress context │
│  • Newsweb Auditor: Pre-open NLP parsing (07:00–08:45 CET) of filings  │
│  • Portfolio Specialist (CIO): Basket weighting & committee consensus  │
│  • Compliance & Drift Auditor: 180s veto, Telegram kill-switch, KS test│
└────────────────────────────────────────────────────────────────────────┘
```

* **Deterministic ML Rule**: Calculations of opening gap forecasts ($\hat{y}_t$), regularized regression shrinkage ($\lambda$), GARCH-X volatility targets ($\hat{\sigma}_t$), and transaction cost hurdles ($C_{\text{friction}}$) are **never** calculated by an LLM. They are executed by compiled, reproducible Python libraries (`scikit-learn`, `scipy`, `statsmodels`, `duckdb`).
* **Agentic AI Rule**: LLM agents are deployed exclusively for tasks requiring **semantic interpretation and qualitative reasoning**: parsing Oslo Børs Newsweb company disclosures, identifying macro-micro divergence risks, debating portfolio weight allocations in the morning committee, and providing human-interpretable rationale.

---

## 3. The 6-Agent Committee Hierarchy

```
                            [24h Global Data Ingestion]
                                         │
                                         ▼
                     ┌───────────────────────────────────────┐
                     │ 1. Chronology & Sentinel Data Agent   │
                     │    (Enforces <= 08:45 CET Cutoff)     │
                     └───────────────────┬───────────────────┘
                                         │ Clean Parquet/DuckDB Feature Vector
                                         ▼
                     ┌───────────────────────────────────────┐
                     │ 2. Macro Regime & Crisis Classifier   │
                     │    (VIX Stress, Oil Shock, DST Mode)  │
                     └───────────────────┬───────────────────┘
                                         │ Regime State & Multipliers
                                         ▼
                     ┌───────────────────────────────────────┐
                     │ 3. Quantitative Forecasting & Vol Eng │
                     │    (M5 Ridge, GARCH-X, STL/SARIMAX)   │
                     └───────────────────┬───────────────────┘
                                         │ Raw Forecasts, Sizing & PnL Gate
                    ┌────────────────────┴────────────────────┐
                    │                                         │
                    ▼                                         ▼
┌───────────────────────────────────────┐ ┌───────────────────────────────────────┐
│ 4. Pre-Open Newsweb Idiosyncratic Agt │ │ 5. Portfolio Specialist (CIO Agent)   │
│    (Scrapes 07:00-08:45 CET Filings)  │ │    (Synthesizes Signals, Weights OBX) │
└───────────────────┬───────────────────┘ └───────────────────┬───────────────────┘
                    │ News Flags & Exclusions                 │ Target Portfolio
                    └────────────────────┬────────────────────┘
                                         │
                                         ▼
                     ┌───────────────────────────────────────┐
                     │ 6. Risk, Compliance & Drift Auditor   │
                     │    (3.0x Friction, 180s Veto, Kill-Sw)│
                     └───────────────────┬───────────────────┘
                                         │ Approved Auction Orders
                                         ▼
                            [Saxo OpenAPI Opening Auction]
```

### Agent Roles and Responsibilities

| Agent Name | Engine Type | Operational Window | Primary Output |
| :--- | :--- | :--- | :--- |
| **1. Chronology & Sentinel** | Python CLI / DuckDB | 08:00 – 08:45 CET | Validated point-in-time feature vector in Layer 5 (`feature_matrix_daily.parquet`); verifies zero look-ahead leakage. |
| **2. Macro Regime Classifier** | Rule-Based / ML | 08:45 CET | Classifies market state: *Calm* ($\text{VIX} < 20$), *Elevated* ($20 \le \text{VIX} < 25$), *High Vol* ($25 \le \text{VIX} < 40$), or *Crisis Panic* ($\text{VIX} \ge 40$). |
| **3. Quantitative Forecasting** | Ridge / GARCH-X / SARIMAX | 08:45 CET | Numerical opening gap forecast ($\hat{y}_t$), GARCH-X daily conditional volatility ($\hat{\sigma}_{t}$), and baseline position scalar. |
| **4. Newsweb Idiosyncratic Auditor** | Generative LLM (Ollama / Local) | 08:40 – 08:48 CET | Parses Oslo Børs Newsweb announcements for the 25 constituents; issues exclusion flags for profit warnings or unexpected shocks. |
| **5. Portfolio Specialist (CIO)** | LLM + Quadratic Sizer | 08:48 – 08:50 CET | Reconciles macro signals with micro news; determines capital allocations across the OBX25 basket; outputs human-readable rationale. |
| **6. Risk, Compliance & Drift** | Hard-Gate Python Daemon | 08:50 – 09:00 CET | Validates $3.0\times$ friction hurdle; monitors `-8.0%` max drawdown; runs 180s passive veto window; routes orders to Saxo OpenAPI. |

---

## 4. Advanced Time Series Analysis & Decomposition Layer

To complement regularized machine learning, Project Antigravity incorporates classical time series econometrics to isolate trend, seasonality, and the incremental marginal value of exogenous predictors.

### 4.1 Structural Time Series Decomposition (STL)
Using `statsmodels.tsa.seasonal.STL`, the daily return and volatility series are decomposed into:
$$Y_t = T_t + S_t + I_t$$
where:
* **Trend ($T_t$)**: Captures long-term multi-week macro momentum and oil cycle trends.
* **Seasonality ($S_t$)**: Isolates systemic intra-week patterns:
  * *Monday Effect*: Higher dispersion and risk-premium realization following weekend headline accumulation.
  * *Friday Pre-Weekend Hedging*: Position lightening prior to non-trading intervals.
  * *Triple Witching / Expiry Days*: Volume and gap distortion during quarterly derivative expirations.
* **Irregular / Residual ($I_t$)**: The stationary shock component modeled by the quantitative agents.

### 4.2 Endogenous vs. Exogenous Forecasting (SARIMAX vs. Prophet)
The system runs parallel models with and without external market signals to measure the pure information spillover:

#### 1. Endogenous Baseline (No Exogenous Factors)
* **SARIMA($p, d, q$)**: Models $Y_t$ purely on lagged domestic OBX price action:
  $$\phi(B)(1 - B)^d Y_t = \theta(B)\epsilon_t$$
* **Prophet Baseline**: Models growth curve and calendar seasonality without international regressors:
  $$y(t) = g(t) + s(t) + h(t) + \epsilon_t$$

#### 2. Exogenous Spillover Specification (With Global Regressors)
* **SARIMAX($p, d, q$) with Exogenous Covariates ($X_t \le 08:45\text{ CET}$)**:
  $$Y_t = \mu + \sum_{i=1}^p \phi_i Y_{t-i} + \sum_{j=1}^q \theta_j \epsilon_{t-j} + \boldsymbol{\beta}^T \mathbf{X}_t + \epsilon_t$$
  where $\mathbf{X}_t$ includes:
  * `feat_us_sp500_ret`: Completed S&P 500 log return from day $t-1$.
  * `feat_us_vix_change`: Gårsdagens VIX endring ($\Delta \text{VIX}_{t-1}$).
  * `feat_asia_nikkei_ret`: Tokyo Nikkei 225 return finalized at 07:00 CET.
  * `feat_overnight_brent_ret`: Front-month Brent crude return from 16:25 to 08:45 CET.
  * `feat_overnight_usdnok_ret`: USD/NOK currency return up to 08:45 CET.
* **Facebook Prophet with Additive Regressors**:
  $$y(t) = g(t) + s(t) + h(t) + \sum_{k=1}^K \beta_k X_{k}(t) + \epsilon_t$$
  * *Waterfall Attribution*: Decomposes today's predicted gap into explicit basis-point contributions (e.g., $+32\text{ bps}$ from S&P 500, $+14\text{ bps}$ from Brent, $-4\text{ bps}$ from Nikkei = $+42\text{ bps}$ forecast).

---

## 5. Portfolio Construction, Microstructure & Norwegian Tax Architecture

### 5.1 Universe Specification
1. **Primary Cash Asset (25 OBX Constituents)**:
   * Traded directly in the Oslo Børs pre-open auction (08:45–09:00 CET).
   * Eliminates derivative tracking error and funding drag.
2. **Derivative Hedging & Proxies**:
   * **Euronext OBX Futures (OBXF)**: Used for macro portfolio hedging and directional bias adjustment.
   * **ICE Brent Crude Oil Futures**: Overnight proxy hedge for energy beta.
   * **CME Micro E-mini S&P Futures (MES)**: Global risk overlay.

### 5.2 Microstructure & Execution Friction Model
Before any trade is routed to market, the **Friction Guardrail** computes total estimated slippage:
$$C_{\text{friction}} = \text{Commission}_{\text{broker}} + \text{Fee}_{\text{exchange/clearing}} + \frac{1}{2}\text{Spread}_{\text{auction}} + \text{Slippage}_{\text{market\_impact}}$$

* **Broker Commission**: $3.0\text{ to }5.0\text{ bps}$ (institutional Saxo / IBKR schedule).
* **Exchange & Clearing**: $0.75\text{ bps}$ (Euronext Oslo fee schedule).
* **Auction Spread**: $5.0\text{ to }15.0\text{ bps}$ (dependent on constituent market cap).
* **The 3.0x Friction Rule**:
  $$\text{Trade Condition}: |\hat{y}_t| \ge 3.0 \times C_{\text{friction}}$$
  If a stock faces $12\text{ bps}$ round-trip friction, the model requires a predicted opening edge of at least $+36\text{ bps}$ to authorize capital deployment.

### 5.3 Norwegian Tax Optimization: *Fritaksmetoden*
Trading as a private individual in Norway triggers a flat effective tax rate of **37.84%** on realized equity gains, creating significant drag on short-term alpha strategies. 

Project Antigravity operates through a Norwegian holding entity (**Aksjeselskap / AS**):

```
                       ┌────────────────────────────────┐
                       │   Norwegian Holding AS Entity  │
                       └───────────────┬────────────────┘
                                       │
            ┌──────────────────────────┴──────────────────────────┐
            ▼                                                     ▼
┌───────────────────────────────┐             ┌───────────────────────────────┐
│     BØTTE 1: Fysiske Aksjer   │             │      BØTTE 2: Finansielle     │
│   (25 OBX-aksjer innen EØS)   │             │           Derivater           │
│                               │             │ (OBX Futures, Oljefutures, FX)│
├───────────────────────────────┤             ├───────────────────────────────┤
│  SKATTEFRITAK (Fritaksmetoden)│             │      ORDINÆR SELSKAPSSKATT    │
│  • 0% skatt på realisert gevinst│           │  • 22% skatt på gevinst       │
│  • 0% fradrag for tap         │             │  • 22% skattefradrag for tap  │
│  • 3% sjablongregel på utbytte│             │  • Full tapsføring mot derivat│
└───────────────────────────────┘             └───────────────────────────────┘
```

* **Physical Equities (Bucket 1)**: All 25 OBX constituent shares qualify under *Fritaksmetoden*. Capital gains realized across short-term auction trades are **100% tax-free** within the holding company, allowing 100% of profits to compound without annual tax drag.
* **Derivatives (Bucket 2)**: Index futures (OBXF) and commodity futures fall outside *Fritaksmetoden* and are taxed at the standard corporate rate of **22%**. The accounting engine tracks physical and derivative sub-accounts in separate ledgers.

---

## 6. Implementation Runbook & Technology Stack

### 6.1 Core Software Environment
* **Language & Runtime**: Python 3.11+ in a dedicated virtual environment (`.venv`).
* **Version Control**: Git repository with feature branches and strict pre-commit test hooks.
* **Storage & Analytics**: **DuckDB** embedded analytical database (`obx_spillovers.duckdb`) and compressed Parquet storage.
* **Experiment Tracking**: **MLflow** local tracking server logging model hyperparameters, loss metrics, and feature coefficients.
* **IDE & Dev Tools**: VS Code with Pylance, Black formatter, and GitLens.
* **Broker Connectivity**: Saxo Bank OpenAPI (REST + WebSocket streaming).

### 6.2 Repository Directory Layout

```
antigravity-obx25/
├── .github/
│   └── workflows/
│       └── integrity_tests.yml        # Automated CI/CD test suite
├── .vscode/
│   ├── launch.json                    # VS Code debugging configurations
│   └── settings.json                  # Python formatting and environment paths
├── 01_reference/                      # Security master, ISINs, constituent dates
├── 02_raw/                            # Raw market OHLCV, FRED macro, snapshots
├── 03_processed_market/               # Normalized returns, Parkinson volatility
├── 04_global_factors/                 # Timezone-aligned US, Asia, and commodity data
├── 05_features/                       # Consolidated feature matrix (DuckDB/Parquet)
├── 06_models/                         # MLflow artifacts, saved Ridge/GARCH weights
├── 07_backtest/                       # Out-of-sample logs, tearsheets, trade audits
├── agents/                            # Multi-agent Python modules
│   ├── __init__.py
│   ├── chronology_sentinel_agent.py   # Layer 5 cutoff and integrity guardian
│   ├── macro_regime_agent.py          # VIX and crisis classifier
│   ├── quant_forecast_agent.py        # Ridge, GARCH-X, and SARIMAX engine
│   ├── newsweb_auditor_agent.py       # Pre-open Newsweb scraper & NLP parser
│   ├── portfolio_specialist_agent.py  # CIO allocation and synthesis engine
│   ├── risk_compliance_agent.py       # 3.0x friction, veto window, kill-switch
│   └── orchestrator.py                # Master execution conductor
├── finance_knowledge_bank/            # PDFs, research papers, econometric documentation
├── rag/                               # Hybrid BM25 + Vector RAG engine
│   ├── indexer.py
│   └── chatbot_ui.py
├── scripts/
│   ├── update_pipeline.py             # Incremental data refresh
│   └── post_close_accounting.py       # End-of-day PnL, drift audit, tax ledger
├── tests/                             # Comprehensive test suite
│   ├── test_chronology.py             # Look-ahead bias verification
│   ├── test_friction.py               # Fee and spread model validation
│   └── test_tax_accounting.py         # Fritaksmetoden ledger verification
├── app.py                             # Interactive Streamlit Research Workbench
├── requirements.txt                   # Frozen production dependencies
└── start_workbench.bat                # Windows launcher script
```

---

## 7. Autonomous Scheduling: Windows Task Scheduler

To ensure completely autonomous operation without human intervention, three daily tasks are registered in Windows Task Scheduler:

```powershell
# ==============================================================================
# Windows Task Scheduler PowerShell Setup Script
# Run in an Administrative PowerShell session within the project root
# ==============================================================================

$ProjectDir = "G:\My Drive\OBX Global Market Spillovers Research"
$PythonExe  = "$ProjectDir\.venv\Scripts\python.exe"

# 1. MORNING DATA INGESTION & PIPELINE REFRESH (08:30 CET, Mon-Fri)
# Pulls US closes, Tokyo closes, FRED yields, and updates Layer 5 Parquet
$Action1 = New-ScheduledTaskAction -Execute $PythonExe -Argument "scripts\update_pipeline.py --incremental" -WorkingDirectory $ProjectDir
$Trigger1 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:30"
Register-ScheduledTask -TaskName "Antigravity_01_DataRefresh" -Action $Action1 -Trigger $Trigger1 -Description "Pulls global closes and updates feature matrix" -Force

# 2. PRE-OPEN NEWSWEB AUDIT (08:40 CET, Mon-Fri)
# Scrapes Oslo Børs filings from 07:00-08:40 CET and flags constituent surprises
$Action2 = New-ScheduledTaskAction -Execute $PythonExe -Argument "agents\newsweb_auditor_agent.py --scan-preopen" -WorkingDirectory $ProjectDir
$Trigger2 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:40"
Register-ScheduledTask -TaskName "Antigravity_02_NewswebAudit" -Action $Action2 -Trigger $Trigger2 -Description "Audits pre-open corporate disclosures" -Force

# 3. MASTER PRE-OPEN EXECUTION CYCLE (08:45 CET, Mon-Fri)
# Freezes features, runs M5 Ridge/GARCH-X, launches 180s veto, routes to Saxo auction
$Action3 = New-ScheduledTaskAction -Execute $PythonExe -Argument "agents\orchestrator.py --execute-preopen" -WorkingDirectory $ProjectDir
$Trigger3 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:45"
Register-ScheduledTask -TaskName "Antigravity_03_PreOpenExecution" -Action $Action3 -Trigger $Trigger3 -Description "Executes pre-open auction portfolio cycle" -Force

# 4. POST-CLOSE RECONCILIATION & DRIFT AUDIT (16:35 CET, Mon-Fri)
# Reconciles fills, records daily PnL, logs to MLflow, and checks statistical drift
$Action4 = New-ScheduledTaskAction -Execute $PythonExe -Argument "scripts\post_close_accounting.py" -WorkingDirectory $ProjectDir
$Trigger4 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "16:35"
Register-ScheduledTask -TaskName "Antigravity_04_PostCloseAudit" -Action $Action4 -Trigger $Trigger4 -Description "Runs post-close accounting and drift tests" -Force
```

---

## 8. 6-Month Forward-Testing Protocol (30.11.2026 – 31.05.2027)

### 8.1 The Testing Milestones
The 6-month paper execution window encompasses approximately 124 live trading days:

```
[Month 1: Dec 2026] ──► Baseline Plumbing & Execution Latency Audit
          │
[Month 2: Jan 2027] ──► First Quarterly Rebalance & Corporate Actions Audit
          │
[Month 3: Feb 2027] ──► Q4 Corporate Earnings Stress Test (High Newsweb Flow)
          │
[Month 4: Mar 2027] ──► US/Europe Spring DST Divergence Handling Audit
          │
[Month 5: Apr 2027] ──► Easter Liquidity Compression & Holiday Masking Audit
          │
[Month 6: May 2027] ──► Final Econometric Audit & Go/No-Go Institutional Review
```

### 8.2 Operational Acceptance Hurdles

| Metric | Minimum Required Gate | Historical OOS Benchmark (2020–2026) | Remedial Action on Breach |
| :--- | :--- | :--- | :--- |
| **Directional Hit Rate** | $\ge 54.0\%$ | $56.8\%$ (M5) / $67.1\%$ (M4) | Review feature weights; retune threshold $\theta$. |
| **Net Sharpe Ratio (net 5 bps)** | $\ge 2.00$ | $3.86$ | Widen no-trade band; increase friction filter. |
| **Maximum Paper Drawdown** | $\le -8.0\%$ | $-13.65\%$ (historical peak) | Reduce gross leverage; engage $0.50\times$ vol scale. |
| **Hard Stop Emergency Drawdown** | $-10.0\%$ | N/A | **Full Trading Halt (`HALT.lock`)**; manual review. |
| **Execution Slippage** | $\le 4.0\text{ bps}$ over model | $2.5\text{ bps}$ | Adjust limit price offset relative to uncrossing. |

### 8.3 Statistical Drift & Model Health Monitoring
Every Friday post-close, `scripts/post_close_accounting.py` computes two formal statistical checks:
1. **Covariate Shift (Input Feature Drift)**:
   * Two-sample **Kolmogorov-Smirnov (KS) test** comparing the trailing 60-day distribution of global regressors against the 5-year training baseline.
   * If KS $p < 0.01$ across $> 30\%$ of features, a macro regime shift is flagged.
2. **Concept Drift (Alpha Decay)**:
   * **Rolling 60-day Diebold-Mariano Test**: Compares model forecast errors against the naive baseline (M0). If $p > 0.10$ for 15 consecutive days, the model's predictive edge has decayed, triggering an automated hyperparameter re-tuning cycle.

---

## 9. Visual Explainers: Plain-Language Guides for Non-Technical Audiences

These five visual metaphors provide intuitive explanations of the fund's mechanics for non-technical stakeholders, investment committees, and board members.

---

### Explainer 1: The 24-Hour Information Relay Race
*How global markets pass the risk baton while Norway sleeps.*

```
[NEW YORK: 22:00 CET]
"American investors digest corporate earnings, interest rate decisions,
 and market sentiment. S&P 500 closes and locks the first leg of the race."
        │
        ▼ (The Information Baton Passes Across the Pacific)
[TOKYO: 07:00 CET]
"Japanese markets wake up and trade on Wall Street's news. Nikkei 225 closes,
 confirming or reversing American market sentiment."
        │
        ▼ (The Baton Passes to European Pre-Markets)
[GLOBAL COMMODITIES: 08:45 CET]
"Brent crude oil, gold, and currencies trade actively. All global signals are
 frozen at 08:45 CET. The Antigravity AI calculates the final score."
        │
        ▼ (The Final Sprint)
[OSLO BØRS: 09:00 CET]
"Oslo opens with a jump (opening gap). Antigravity has already positioned its
 runners in the opening auction to capture the prize."
```

* **The Core Point**: We do not predict what will happen next week. We simply read the news that has already happened in America, Asia, and the oil markets while Oslo was asleep, and calculate what the Norwegian market must price in when it opens.

---

### Explainer 2: The Theater Ticket Counter (The Opening Auction)
*Why we trade in the 09:00 CET auction instead of regular continuous trading.*

```
CONTINUOUS DAY TRADING (The Open Bazaar)
• Traders shout individual bids and asks all day long.
• You pay a "spread tax" on every trade (buying at the ask, selling at the bid).
• High-frequency algorithms front-run your orders.

VS.

THE PRE-OPEN AUCTION (The Fair Ticket Counter)
• Between 08:45 and 09:00 CET, orders gather silently in the dark.
• At exactly 09:00 CET, the computer calculates ONE single fair clearing price
  where the maximum number of shares can cross.
• Everyone gets the exact same price. Zero spread tax, maximum fairness.
```

* **The Core Point**: By trading in the opening auction, we avoid paying market-maker spreads and trade at the exact institutional clearing price where overnight information is concentrated.

---

### Explainer 3: The Automotive Shock Absorber (GARCH-X Volatility Targeting)
*How the system protects capital when market seas get rough.*

```
CALM WEATHER (VIX = 15, Oil Stable)
┌───────────────────────────────────────────────┐
│ Road is smooth and dry.                       │
│ Shock absorber remains relaxed.               │
│ Portfolio Position Size: 1.00x (Full Capital) │
└───────────────────────────────────────────────┘

VS.

HURRICANE / CRISIS (VIX = 35, Oil Crashing)
┌───────────────────────────────────────────────┐
│ Road is full of deep potholes and black ice.  │
│ GARCH-X shock absorber tightens instantly.    │
│ Portfolio Position Size: 0.50x - 0.70x        │
│ (Capital is automatically protected)          │
└───────────────────────────────────────────────┘
```

* **The Core Point**: The system does not take the same risk every day. When global volatility is high, it automatically downscales trade sizes to ensure no single bad day can damage the fund.

---

### Explainer 4: The Nightclub Bouncer (The 3.0x Friction Rule)
*Why the fund stays home on low-conviction days.*

```
THE OPPORTUNITY:
"A stock is predicted to open +0.10% higher."
        │
        ▼
THE BOUNCER EXAMINES THE COSTS:
• Broker commission:  0.04%
• Exchange fee:       0.01%
• Bid-Ask spread:     0.05%
───────────────────────────
• Total Round-Trip:   0.10%
        │
        ▼
THE BOUNCER'S VERDICT:
"REJECTED. You are paying 0.10% in fees to make 0.10% in profit.
 The house takes everything; the investor takes nothing."

MINIMUM REQUIRED TO ENTER:
Predicted Gain must be at least 3.0x Total Friction (>= +0.30%).
Only 49 trades qualified over 6 years — but their win quality was exceptional.
```

* **The Core Point**: Most trading algorithms fail because they over-trade and bleed capital to brokers. Antigravity acts like a strict bouncer: it only enters the market when the expected profit dwarfs all trading fees.

---

### Explainer 5: The Two Tax Buckets (*Fritaksmetoden*)
*How a Norwegian holding company compounds gains at 0% tax.*

```
                ┌──────────────────────────────────────┐
                │     Norwegian AS Company Account     │
                └──────────────────┬───────────────────┘
                                   │
         ┌─────────────────────────┴─────────────────────────┐
         ▼                                                   ▼
┌─────────────────────────────────┐         ┌─────────────────────────────────┐
│   BUCKET 1: Physical Equities   │         │     BUCKET 2: Derivatives       │
│    (25 OBX EEA Common Shares)   │         │ (Futures Contracts, CFDs, FX)   │
├─────────────────────────────────┤         ├─────────────────────────────────┤
│ TAX RATE: 0% (Fritaksmetoden)   │         │ TAX RATE: 22% (Corporate Tax)   │
│ • Gains are 100% tax-free       │         │ • Gains taxed at 22% annually   │
│ • Losses cannot be deducted     │         │ • Losses deductible at 22%      │
│ • Full institutional compounding│         │ • Booked in separate sub-ledger │
└─────────────────────────────────┘         └─────────────────────────────────┘
```

* **The Core Point**: By trading physical OBX shares through a Norwegian AS, the fund legally eliminates capital gains tax drag under *Fritaksmetoden*, allowing 100% of trading profits to be reinvested into the strategy.

---

## 10. Verification and Pre-Launch Checklist

Before starting paper execution on **Monday, November 30, 2026 at 08:30 CET**, execute the following system checks:

```powershell
# 1. Verify Virtual Environment and Dependencies
cd "G:\My Drive\OBX Global Market Spillovers Research"
.\.venv\Scripts\activate
pip check

# 2. Run Automated System Integrity Tests
python -m unittest discover -s tests -v

# 3. Check DuckDB Table Freshness
python -c "import duckdb; con = duckdb.connect('obx_spillovers.duckdb'); print(con.execute('SELECT MAX(date) FROM feature_matrix_daily').fetchall())"

# 4. Verify Task Scheduler Registrations
Get-ScheduledTask -TaskName "Antigravity_*" | Select-Object TaskName, State, LastRunTime

# 5. Launch the Streamlit Research Workbench
streamlit run app.py
```

*Project Antigravity is fully specified, architecturally partitioned, and ready for forward deployment.*
