# Antigravity OBX25 Agentic Hedge Fund Blueprint: Architecture, Autonomous Multi-Agent Hierarchy, and Six-Month Forward-Testing Protocol

The deployment of an autonomous systematic hedge fund portfolio targeting the Oslo Børs OBX index demands a strict convergence of two paradigms: point-in-time financial econometrics and autonomous multi-agent orchestration. The core premise established in the foundational research demonstrates that global market information propagates continuously across rotating international trading hubs. Overnight North American asset pricing, early morning Asian confirmation or divergence, and continuous commodity and currency movements are systematically absorbed into European opening prices. 

This blueprint details the operational, technological, and mathematical specifications for the Antigravity OBX25 Portfolio Manager. Commencing a six-month out-of-sample forward paper test on Monday, November 30, 2026, the fund executes a systematic opening-auction arbitrage and overnight volatility strategy on the 25 OBX constituents and OBX derivatives universe.

---

## 1. Executive Framework: The 24-Hour Information Cascade

Empirical analysis across Scandinavian and international equity markets establishes that stock price levels follow non-stationary processes with structural breaks, volatility clustering, and fat-tailed distribution profiles. While long-term equity returns are notoriously noisy, the inter-session window separating the Oslo Børs close at 16:25 CET on day $t-1$ from the subsequent market opening at 09:00 CET on day $t$ creates a seventeen-hour structural lag. During this interval, substantial macro and microeconomic innovations occur outside Norwegian trading hours.

The Antigravity architecture enforces a strict chronological cutoff at 08:45 CET (07:45 UTC standard time). At this exact moment, all global data feeds are locked, an audited feature vector is compiled, and the multi-agent committee generates risk-calibrated execution parameters for the Oslo opening auction uncrossing at 09:00 CET.

### Sequential Timeline of Information Transmission

1. **Oslo Børs Close at 16:25 CET (Day $t-1$)**: The domestic baseline state is finalized. Trailing domestic returns, 20-day and 60-day Parkinson realized volatility, high-low ranges, and constituent trading volumes are locked into the Model 1 (M1) feature set.
2. **US Cash Session Close at 22:00 CET (Day $t-1$)**: The New York Stock Exchange and Nasdaq conclude their sessions. The S&P 500, Nasdaq-100, Russell 2000, CBOE VIX, and FRED 10-year and 2-year Treasury yields are finalized into Model 2 (M2).
3. **Tokyo Cash Session Close at 07:00 CET / 06:00 UTC (Day $t$)**: The Tokyo Stock Exchange concludes trading. The Nikkei 225 daily return is fully locked into Model 3 (M3) an hour and 45 minutes prior to the Oslo forecast cutoff.
4. **Pre-Open Regulatory Window from 07:00 to 08:45 CET (Day $t$)**: The Oslo Børs Newsweb disclosure feed is scanned for corporate filings, earnings announcements, and profit warnings across the 25 OBX constituents.
5. **Pre-Open Forecast Cutoff at 08:45 CET (Day $t$)**: Real-time snapshots of continuous instruments—front-month Brent crude oil futures, gold, USD/NOK, EUR/NOK, and overnight S&P/Nasdaq futures—are frozen into Models 4 and 5 (M4/M5). The unified feature vector is committed to DuckDB.
6. **Pre-Open Auction Window from 08:50 to 08:59 CET (Day $t$)**: Indicative uncrossing prices and order book depth are monitored via the broker OpenAPI.
7. **Oslo Opening Auction Uncrossing at 09:00 CET (Day $t$)**: The opening gap target ($\ln(\text{Open}_t / \text{Close}_{t-1})$) is realized as trades match.
8. **Oslo Cash Session Close at 16:25 CET (Day $t$)**: The intraday target ($\ln(\text{Close}_t / \text{Open}_t)$) is realized and daily performance attribution is completed.

Empirical research across the 2015–2026 dataset demonstrates that international spillovers predict opening gaps with an out-of-sample correlation of $+0.485$ and a directional accuracy exceeding $67\%$, while subsequent intraday returns exhibit near-zero correlation ($+0.028$). Consequently, the fund concentrates its risk allocation strictly on capturing the opening auction repricing and managing overnight gap risk.

---

## 2. Multi-Agent System Architecture: The Six-Agent Hierarchy

To ensure institutional stability, the Antigravity system separates deterministic econometric calculations from autonomous agentic reasoning. The architecture deploys six specialized agents operating in a strict hierarchical pipeline:

### Summary of Agent Responsibilities and Interaction Flow

| Agent | Designation | Core Input | Primary Output | Technology Stack |
| :--- | :--- | :--- | :--- | :--- |
| **Agent 1** | Chronology & Sentinel | Raw broker, FRED, and exchange feeds | Audited point-in-time feature vector (08:45 CET) | Python, DuckDB, Pandas, PyArrow |
| **Agent 2** | Macro Regime Classifier | VIX level/change, 10s2s curve, OBX drawdowns | Operational regime tag and risk scalar | Scikit-learn, Statsmodels |
| **Agent 3** | Quantitative Forecaster | Layer 5 feature matrix and overnight shocks | Expected gap ($\hat{y}_t$) and GARCH-X vol | Ridge $L_2$, Logistic, GARCH-X(1,1) |
| **Agent 4** | Newsweb Idiosyncratic Auditor | Newsweb RSS/API filings (07:00–08:45 CET) | Idiosyncratic risk flags and constituent vetoes | LLM / NLP, BeautifulSoup, Regex |
| **Agent 5** | Execution & Auction Router | Indicative uncrossing prices and $\hat{y}_t$ | Auction limit orders and proxy hedges | Saxo Bank OpenAPI, Requests, WebSockets |
| **Agent 6** | Risk & Compliance Auditor | Proposed orders, equity curves, drawdown limits | Execution approval / veto, kill-switch status | Telegram Daemon, MLflow, Streamlit |

### Detailed Agent Operational Profiles

#### Agent 1: Chronology & Sentinel Data Quality Agent
The operational gatekeeper for data ingestion and timestamp auditability. It tracks international exchange schedules, holiday calendars, and Daylight Saving Time (DST) divergences between North America and Europe. It ingests unadjusted raw prices, corporate actions (dividends, splits), FRED Treasury yields, and overnight commodity and currency ticks. It verifies data integrity by checking for missing bars, stale pricing counters, and anomalous zero returns, freezing the consolidated Layer 5 feature matrix exactly at 08:45 CET.

#### Agent 2: Macro Regime & Crisis Classifier Agent
The contextual evaluator of macro market states and structural breaks. It monitors trailing CBOE VIX levels and daily changes, classifying market regimes into three operational tiers: Calm ($\text{VIX} < 25$), High Volatility ($\text{VIX} \ge 25$), and Extreme Stress ($\text{VIX} \ge 40$). It evaluates the US Treasury 10s2s yield curve slope and trailing OBX peak-to-trough drawdowns, signaling downstream agents to widen no-trade confidence bands or scale down gross leverage when stress flags are active.

#### Agent 3: Quantitative Forecasting & GARCH-X Volatility Sizing Agent
The deterministic mathematical core generating numerical alpha and conditional risk bounds. It executes the walk-forward Ridge regularized model to estimate the expected opening gap $\hat{y}_t$, applies a conviction threshold filter to prevent over-trading when predicted moves are negligible, and fits a daily GARCH-X(1,1) specification incorporating overnight exogenous innovations:

$$\sigma_t^2 = \omega + \alpha \epsilon_{t-1}^2 + \beta \sigma_{t-1}^2 + \gamma_1 |\Delta \text{VIX}_{t-1}| + \gamma_2 |r_{\text{Brent}, t}| + \gamma_3 |r_{\text{ES}, t}|$$

The agent computes the volatility-scaled position sizing factor:

$$\text{Scalar}_t = \min\left(1.5, \frac{\sigma_{\text{target}}}{\hat{\sigma}_{\text{GARCH-X}, t}}\right)$$

#### Agent 4: Pre-Open Newsweb & Idiosyncratic Audit Agent
The qualitative natural language safeguard against company-specific announcements. It monitors the Oslo Børs Newsweb disclosure system from 07:00 to 08:45 CET for all 25 OBX constituents. If the quantitative model forecasts a strong positive gap based on global markets, but a constituent with heavy index weight publishes a negative trading update or regulatory tax warning, the agent issues an idiosyncratic divergence flag to adjust basket weights or exclude the affected asset.

#### Agent 5: Execution & Auction Router Agent
The algorithmic order generation and auction participation engine. It connects directly to the execution venue, samples the indicative uncrossing price and volume during the pre-open auction window (08:50–08:59 CET), calculates the net auction alpha relative to the pre-open price, and routes limit orders into the auction order book only when expected profit exceeds execution friction by at least $3.0\times$.

#### Agent 6: Risk, Compliance & Drift Auditor Agent
The supervisory fiduciary, capital preservation controller, and performance evaluator. It enforces hard risk limits: maximum portfolio leverage, single-stock position caps ($15\%$ max weight), and portfolio trailing drawdown halts ($-8\%$ soft warning, $-13.65\%$ hard stop). It coordinates the 180-second passive veto window in the Streamlit control room, operates the dual-channel Telegram emergency daemon (`emergency_kill_daemon.py`), and tracks daily rolling Diebold-Mariano and Memmel Sharpe metrics to detect statistical signal decay.

---

## 3. Instruments, Venue Selection, and Market Microstructure

Operating an institutional-style portfolio on the Oslo Børs requires explicit accounting for liquidity tiers, clearing mechanisms, transaction fees, and corporate tax structures.

### Tradable Instrument Universe

The portfolio operates across three distinct instrument tiers:

1. **The OBX 25 Constituent Equity Basket**: Direct physical participation in the 25 most liquid shares on Oslo Børs (Equinor, DNB Bank, Aker BP, Norsk Hydro, Mowi, Kongsberg Gruppen, etc.). Liquid physical shares eliminate derivative counterparty drag and provide direct access to the 09:00 CET opening auction.
2. **OBX Index Futures (OBXF) and Options**: Standardized derivatives listed on Euronext Oslo. One index contract corresponds to 100 times the OBX index value. Futures provide clean, capital-efficient directional exposure and overnight hedging, though liquidity is concentrated in front-month contracts.
3. **Overnight Cross-Asset Proxy Hedges**: To hedge overnight macro drift before 08:45 CET, the portfolio monitors and can trade continuous global proxies: ICE Brent Crude futures, CME Micro E-mini S&P 500 futures, and Equinor ADRs traded in New York.

### Institutional Broker and Data Vendor Selection

| Component | Recommended Vendor | Secondary Alternative | Institutional Rationale |
| :--- | :--- | :--- | :--- |
| **Execution Broker** | **Saxo Bank (OpenAPI)** | Interactive Brokers (IBKR) | Saxo provides native Nordic exchange access, direct pre-open auction order entry on Oslo Børs, competitive commission tiers for Norwegian equities, and modern REST/WebSocket OpenAPI integration. |
| **Direct Market Data** | **Infront Active Trader / Euronext** | Massive.com / Polygon.io | Infront is the Nordic industry standard, delivering sub-second Level 2 order books, real-time auction uncrossing data, and integrated Newsweb disclosures. |
| **Macro & Rates Data** | **FRED (St. Louis Fed)** | Yahoo Finance / Alpha Vantage | Automated REST ingestion of US 10Y and 2Y Treasury yields, credit spreads, and official economic release calendars. |
| **Regulatory News Feed** | **Oslo Børs Newsweb (RSS / API)** | Direct Company IR Scrapers | Mandatory disclosure portal for all material non-public information published by Oslo Børs issuers between 07:00 and 08:30 CET. |

### Frictions: Spreads, Fees, Liquidity, and Norwegian Tax Architecture

* **Brokerage Commissions and Exchange Fees**: Professional tiers at Saxo Bank or Interactive Brokers charge approximately $0.03\%$ to $0.05\%$ (3 to 5 bps) on Norwegian domestic equities, with minimum ticket sizes of 29–49 NOK. Euronext trading and clearing fees add approximately 0.5 to 1.0 bps. Every proposed trade must clear a minimum threshold of $3.0\times$ total round-trip estimated friction:
  $$\mathbb{E}[\text{Return}] \ge 3.0 \times (\text{Commission} + \text{Half-Spread} + \text{Slippage})$$
* **Bid-Ask Spread and Market Impact**: OBX Tier 1 constituents (Equinor, DNB) feature tight spreads during normal hours (2 to 4 bps). However, during the pre-open auction and first 5 minutes of trading, spreads widen to 8–15 bps on mid-cap constituents (such as BlueNord or Höegh Autoliners). The execution engine limits auction orders to no more than $2.5\%$ of the five-day average opening auction volume for each constituent to prevent adverse price impact.
* **Norwegian Corporate Tax Optimization (*Fritaksmetoden*)**: Trading this portfolio as an individual directly triggers ordinary income capital gains taxation ($37.84\%$ effective tax rate) on realized profits. To achieve institutional tax efficiency, the fund operates through a Norwegian holding company (*Aksjeselskap / AS*). Under the Norwegian Tax Exemption Method (*Fritaksmetoden*), capital gains and dividends on qualifying EEA equity shares (the 25 OBX constituents) are $100\%$ exempt from corporate tax within the holding company (subject only to a nominal $3\%$ income inclusion rule for dividends, yielding an effective tax rate of $0.66\%$). However, financial derivatives (index futures, CFDs, options) based on indices or commodities do not fully qualify under *Fritaksmetoden* and are taxed at the general corporate income tax rate of $22\%$. The accounting module separates physical equity basket returns from derivative hedging returns.

---

## 4. Deterministic Machine Learning vs. Agentic AI: The Optimal Boundary

A critical failure mode in quantitative AI systems is forcing Large Language Models to calculate numbers or allowing unconstrained neural networks to trade autonomously. The Antigravity framework enforces a strict, optimal separation of responsibilities:

| Operational Dimension | Deterministic Machine Learning (Ridge / GARCH-X / Logistic) | Agentic AI (LLMs / Multi-Agent Committees) | Optimal Boundary in Antigravity |
| :--- | :--- | :--- | :--- |
| **Price & Gap Forecasting** | **Superior**: Mathematically rigorous, non-hallucinating, regularized ($L_2$ shrinkage), calibrated out-of-sample loss. | **Unsuitable**: Prone to numerical hallucination, non-deterministic outputs, and lack of calibrated loss metrics. | **100% Deterministic**: Ridge regression computes expected basis points ($\hat{y}_t$). |
| **Risk & Volatility Sizing** | **Superior**: GARCH-X(1,1) with MLE convergence reliably models volatility clustering and exogenous shock scaling. | **Unsuitable**: Cannot estimate continuous econometric variance equations or guarantee positive-definite covariance. | **100% Deterministic**: GARCH-X dictates position leverage. |
| **Newsweb Text Parsing** | **Unsuitable**: Traditional NLP misses nuanced Nordic corporate context and regulatory phrasing. | **Superior**: Understands contextual language, semantic negation, guidance revisions, and executive restructuring. | **100% Agentic AI**: Agent 4 extracts sentiment, material impact, and divergence flags. |
| **Execution Veto & Oversight** | **Subordinate**: Can calculate mathematical execution limits, but lacks semantic understanding of anomalous conditions. | **Superior**: Capable of multi-step chain-of-thought verification, cross-agent debate, and human-in-the-loop explanation. | **Agentic AI**: Agent 6 coordinates the 180s veto window and explains trading rationale in plain text. |

---

## 5. Six-Month Walk-Forward Testing Protocol (Nov 30, 2026 – May 31, 2027)

Forward paper testing must adhere to institutional standards to prevent false positives and test real-time operational resilience across corporate earnings seasons and macroeconomic cycles.

### Testing Timeline and Schedule

* **Launch Date**: Monday, November 30, 2026 (Pre-open setup at 08:00 CET, first live auction forecast at 08:45 CET).
* **Test Duration**: Six full calendar months (concluding Friday, May 28, 2027; approximately 124 Oslo Børs trading sessions).
* **Milestone Evaluations**:
  * **Month 1 (Dec 2026)**: Infrastructure audit, API latency tracking, execution fill accuracy, and auction price-slippage verification.
  * **Month 3 (Feb 2027)**: Q4 2026 earnings season evaluation, testing Agent 4’s Newsweb parser during heavy corporate reporting windows.
  * **Month 6 (May 2027)**: Comprehensive statistical audit, Diebold-Mariano validation, Memmel Sharpe confirmation, and review for live capital allocation.

### Quantitative Out-of-Sample Performance Targets

The strategy must achieve the following benchmark hurdles over the 6-month paper testing window to be approved for live capital:

| Performance Metric | Minimum Acceptance Hurdle | Historical Backtest Benchmark (M5) | Action on Failure |
| :--- | :--- | :--- | :--- |
| **Directional Hit Rate** | $\ge 54.0\%$ | $56.8\%$ | If $< 52\%$, freeze trading and recalibrate Ridge $\lambda$. |
| **Annualized Net Sharpe** | $\ge 2.00$ (net of 5 bps fees) | $3.86$ | If $< 1.27$ (passive benchmark), re-evaluate feature set. |
| **Maximum Drawdown** | $\le -8.0\%$ (paper test limit) | $-13.65\%$ (historical 6Y max) | Breaching $-8.0\%$ triggers emergency circuit breaker. |
| **Profit-to-Friction Ratio** | $\ge 3.0\times$ | $4.2\times$ | If $< 2.5\times$, increase conviction threshold $\theta$. |
| **Auction Fill Slippage** | $\le 4.0\text{ bps}$ vs. forecast | $2.1\text{ bps}$ | Audit broker limit order placement logic. |

---

## 6. MLOps Architecture: Tracking, Feature Selection, and Drift Diagnostics

A systematic hedge fund requires an automated MLOps backbone to detect when market dynamics shift and when machine learning models lose predictive efficacy.

### Experiment Tracking with MLflow

MLflow is integrated directly into the daily walk-forward modeling engine. On every trading day $t$, the system logs parameters (Ridge penalty $\lambda$, threshold $\theta$, window lengths, fee assumptions), outputs (gap forecast in bps, GARCH-X volatility, rolling Sharpe, Diebold-Mariano statistics), and artifacts (feature importance vectors, lead-lag matrices, and decision packets).

### Statistical Drift and Model Degradation Diagnostics

The system monitors three forms of drift in real time:

1. **Covariate Shift (Feature Drift)**: Evaluated via a two-sample Kolmogorov-Smirnov (KS) test comparing the trailing 60-day distribution of key predictors against long-term training distributions. A KS test $p$-value $< 0.01$ prompts Agent 2 to adjust risk weighting.
2. **Concept Drift (Alpha Decay)**: Evaluated via a rolling 60-day Diebold-Mariano test comparing M5 forecasting loss against the naive baseline M0. If the $p$-value rises above $0.10$ for 15 consecutive days, the model has lost its statistical edge and initiates hyperparameter re-tuning.
3. **Target Drift (Volatility Clustering)**: Monitored by tracking real-time Parkinson realized volatility against the GARCH-X forecast $\hat{\sigma}_t$. Persistent divergence ($|\sigma_{\text{realized}} - \hat{\sigma}_t| > 2.0\text{ standard errors}$) triggers position down-scaling.

---

## 7. Production Engineering: Repository Layout, Virtual Environment, and Task Scheduler

The fund runs as a containerized or local server process orchestrated via native Windows Task Scheduler and standard Python virtual environments.

### Repository Layout

```text
G:\My Drive\OBX Global Market Spillovers Research\
├── .venv/                              # Python 3.11/3.12 virtual environment
├── .github/
│   └── workflows/
│       └── integrity_tests.yml         # CI pipeline running unittests on push
├── 01_reference/                       # Layer 1: Security master, constituent dates
├── 02_raw/                             # Layer 2: Immutable raw OHLCV, FRED, corporate actions
├── 03_processed_market/                # Layer 3: Log returns, realized vol, targets
├── 04_global_factors/                  # Layer 4: Aligned UTC global series
├── 04_diagnostics/                     # Phase 4 plots, lead-lag matrices
├── 05_features/                        # Layer 5: feature_matrix_daily.parquet, dictionary
├── 06_models/                          # Layer 6: Model weights, MLflow artifacts
├── 07_backtest/                        # Layer 7: Out-of-sample trade logs, tear-sheets
├── agents/                             # Agentic AI implementations
│   ├── sentinel_agent.py               # Agent 1: Data ingestion & cutoff audit
│   ├── regime_agent.py                 # Agent 2: Macro regime & VIX classifier
│   ├── quant_forecast_agent.py         # Agent 3: M5 Ridge & GARCH-X engine
│   ├── newsweb_agent.py                # Agent 4: 07:00–08:45 Newsweb scraper & LLM parser
│   ├── execution_agent.py              # Agent 5: Saxo Bank auction order router
│   └── risk_compliance_agent.py        # Agent 6: Circuit breakers & veto controller
├── tests/                              # Integrity test suite (no-lookahead, schema)
├── app.py                              # Streamlit Research Workbench
├── update_pipeline.py                  # Incremental update pipeline
├── run_all_models.py                   # Walk-forward modeling engine
├── tag_crisis_regimes.py               # Macro regime & outlier tagger
├── obx_spillovers.duckdb               # High-speed analytical SQL database
├── requirements.txt                    # Exact pinned dependencies
└── start_workbench.bat                 # Windows one-click workbench launcher
```

### Virtual Environment Configuration

Execute the following commands in PowerShell to establish the dedicated environment:

```powershell
cd "G:\My Drive\OBX Global Market Spillovers Research"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install pandas numpy scipy scikit-learn duckdb streamlit openpyxl yfinance pandas_datareader matplotlib seaborn pyarrow statsmodels mlflow requests beautifulsoup4
```

### Windows Task Scheduler Automation (Autonomous Execution)

To achieve full autonomous operation, three recurring tasks are configured in Windows Task Scheduler:

1. **Task 1: Pre-Open Overnight Ingestion & Sentinel Audit (Mon–Fri at 08:30 CET)**:
   Executes `update_pipeline.py` with arguments `"G:\My Drive\OBX Global Market Spillovers Research" --incremental` to ingest finalized US closes, Tokyo closes, FRED yields, and update `feature_matrix_daily.parquet`.
2. **Task 2: Newsweb Scraper & Qualitative Audit (Mon–Fri at 08:40 CET)**:
   Executes `agents/newsweb_agent.py` with argument `--scan-preopen` to parse disclosures published between 07:00 and 08:40 CET and cache company-specific warnings.
3. **Task 3: Pre-Open Forecast, Agentic Committee & Order Entry (Mon–Fri at 08:45 CET)**:
   Executes `agents/orchestrator.py` with argument `--execute-preopen` to lock the feature vector at 08:45 CET, generate M5 gap forecasts, size positions with GARCH-X, verify Newsweb flags, log the run to MLflow, and route orders to Saxo OpenAPI with the 180-second veto timer.

---

## 8. Antigravity Operational Checklist: Monday November 30 Launch Runbook

Follow these structured stages to initialize the six-month forward test:

### Stage 1: Repository and Code Integrity Verification
1. Pull the latest Git commit on the main branch in VS Code.
2. Execute the full test suite in PowerShell: `python -m unittest discover -s tests -v`.
3. Confirm zero errors, zero look-ahead leakages, and 100% schema alignment across all pipeline layers.

### Stage 2: Database Synchronization and Freshness Validation
1. Execute the full pipeline sync: `python update_pipeline.py "G:\My Drive\OBX Global Market Spillovers Research" --force`.
2. Inspect DuckDB to verify record counts and dates: `SELECT MAX(date), COUNT(*) FROM feature_matrix_daily`.
3. Confirm that the total observation count is 2,964+ and includes data through the preceding Friday close.

### Stage 3: Broker Venue and API Connection Verification
1. Verify Saxo Bank OpenAPI authentication token validity and WebSocket heartbeat.
2. Confirm that simulation mode is active (`SIMULATION=True`) to prevent live capital exposure.
3. Transmit a test ping to verify that round-trip order routing latency remains below 150 milliseconds.

### Stage 4: MLOps Tracking and Supervisory Alerting Check
1. Start the local MLflow tracking server: `mlflow server --backend-store-uri sqlite:///mlflow.db --default-artifact-root ./06_models/mlflow`.
2. Confirm the Streamlit workbench is operational at `http://localhost:8501`.
3. Send a test ping to the Telegram emergency kill daemon to confirm the `/status` command returns green.

### Stage 5: Pre-Open Live Execution Routine (Monday at 08:45 CET)
1. At 08:45 CET: The ingestion pipeline locks the feature vector; the M5 model outputs the predicted gap return and GARCH-X conditional volatility.
2. At 08:46 CET: The Newsweb agent verifies that no unexpected profit warnings or regulatory shocks affect the 25 OBX constituents.
3. At 08:47 CET: The 180-second passive approval countdown displays in the Streamlit control room with audible alerting.
4. At 08:50 CET: The auction router samples the indicative uncrossing price, evaluates the net auction edge against the 3.0x friction requirement, and submits limit orders.
5. At 09:00 CET: The Oslo Børs opening auction matches; execution fills and slippage metrics are recorded in Layer 7 and synchronized to DuckDB.
