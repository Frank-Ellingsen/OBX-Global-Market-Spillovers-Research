# How to Take Advantage of 24-Hour Global Financial Markets Correlation: Systematic Forecasting and Alpha Modeling for the Oslo Børs

Understanding how information propagates through international financial centres represents one of the foundational challenges of empirical finance. In modern globalized capital markets, trading does not cease when a domestic exchange rings its closing bell. Instead, risk pricing, macroeconomic announcements, liquidity shifts, and commodity shocks circulate across a continuous 24-hour cycle—transmitting from the North American afternoon through the Asian morning session and overnight continuous derivative venues before arriving at European exchanges. 

This research framework establishes a rigorous quantitative blueprint to capture and monetize these sequential information spillovers on the Oslo Børs OBX benchmark. Rather than attempting to forecast long-term valuation levels, the objective is to evaluate whether point-in-time global market signals contain incremental, out-of-sample predictive power for opening price gaps, intraday return persistence, and conditional market volatility.

---

## 1. Research Objectives and Theoretical Foundations

Stock-market data belong to the financial time-series category, where price levels exhibit non-stationarity, strong persistence, and unit roots, whereas differenced return series are far better suited to statistical modeling and inference. Financial asset returns universally demonstrate time-varying variance, volatility clustering, fat tails, structural breaks, and dynamically evolving cross-market correlations. 

The central economic thesis posits that financial markets operate across staggered operational windows, creating predictable information lag structures. Domestic investors at the Oslo Børs face an overnight period of approximately seventeen hours between the domestic market close at 16:25 CET on day $t-1$ and the subsequent market opening at 09:00 CET on day $t$. During this inter-session window, vast quantities of global information are revealed:

* The United States equity, debt, and volatility markets complete their trading day, finalizing broad sentiment, corporate valuations, and risk-free yield curves.
* East Asian markets (Tokyo, Hong Kong, and Shanghai) open and trade, serving as an initial confirmation or counter-reaction to the American session.
* Continuous overnight derivatives, foreign exchange pairs, and commodity benchmarks—most critically Brent crude oil—trade actively up to the Oslo pre-open auction.

The research plan investigates five primary hypotheses:

1. **US Lead-Lag Transmission**: Whether returns, implied volatility, and interest rate movements from the completed US session contain predictive information not yet reflected in the Norwegian market close.
2. **Asian Incremental Value**: Whether Asian equity price discovery confirms, amplifies, or reverses the signals inherited from the US session, providing incremental predictive power beyond the US market alone.
3. **Overnight Exogenous Information**: Whether real-time overnight movements in Brent crude oil, foreign exchange pairs (USD/NOK, EUR/NOK), and index futures provide essential explanatory power for an export- and commodity-oriented market.
4. **Volatility vs. Return Asymmetry**: Whether cross-market international shocks transmit more reliably and stably into conditional volatility than into directional returns.
5. **Regime-Dependent Instability**: Whether cross-market predictive relationships remain stable across calm periods or experience structural shifts during high-volatility, crisis, or risk-off episodes.

---

## 2. The Information Chronology Framework

A foundational principle of this quantitative architecture is the strict enforcement of chronological information ordering. A trading model designed to execute at the Oslo opening bell cannot assume contemporaneous correlation across daily close-to-close metrics, as doing so introduces fatal look-ahead bias.

The modeling framework establishes a fixed pre-open forecast cutoff at 08:45 CET (07:45 UTC standard time) on each Oslo trading date $t$. Every candidate predictor admitted into the feature set must possess an audited source timestamp strictly less than or equal to this cutoff threshold. The subsequent forecast targets are realized strictly after this timestamp is locked.

```
[Day t-1: 16:25 CET] ──► Oslo Børs Closes (Lagged OBX State Finalized)
         │
[Day t-1: 22:00 CET] ──► US Cash Session Closes (S&P 500, Nasdaq, VIX, Treasuries Locked)
         │
[Day t:   06:00 CET] ──► Tokyo Market Closes (Nikkei 225 Finalized)
         │
[Day t:   08:45 CET] ──► PRE-OPEN FORECAST CUTOFF (All Data Frozen; Predictions Generated)
         │
[Day t:   09:00 CET] ──► Oslo Børs Opens (OBX Opening Gap Realized)
         │
[Day t:   16:25 CET] ──► Oslo Børs Closes (OBX Intraday Return Realized)
```

The data pipeline processes information chronologically through four distinct operational blocks:

### Lagged Domestic State (Day $t-1$)
The domestic information set is frozen at the Oslo close on day $t-1$. It captures local price momentum, constituent breadth, trading volume relative to historical averages, and trailing realized volatility.

### Completed US Session (Day $t-1$)
Because the New York Stock Exchange and Nasdaq close at 16:00 EST (22:00 CET / 21:00 UTC), their daily session is completely finalized ten hours prior to the Oslo opening auction. This block incorporates headline index returns, intraday ranges, technology-specific performance, implied volatility through the CBOE VIX, and changes in the US 2-year and 10-year Treasury benchmark yields.

### Asian Confirmation/Reversal Session (Day $t$)
The Asian block captures early-morning market reactions. The Tokyo Stock Exchange concludes trading at 15:00 JST (07:00 CET / 06:00 UTC), allowing the full daily session of the Nikkei 225 and TOPIX to be incorporated prior to the pre-open cutoff. For markets that continue trading into the European morning, such as the Hang Seng and Shanghai Composite, only morning session data or point-in-time snapshots taken prior to the 08:45 CET cutoff are permitted.

### Overnight Continuous Derivative & Commodity Venues (Day $t$)
This block evaluates instantaneous market prices frozen at 08:45 CET across assets that trade continuously. It captures S&P 500 and Nasdaq futures contracts (reflecting sentiment post-US cash close), front-month Brent crude oil futures, gold, and key foreign exchange crosses.

---

## 3. Norwegian Market Microstructure and the OBX Universe

The OBX Index serves as the representative tradable benchmark of the Oslo Børs, comprising the 25 most actively traded liquid equities listed on the exchange. The composition of the index imparts unique sector-specific sensitivities that dictate which global factors exert the strongest gravitational pull on domestic prices.

| Ticker | Security Name | Primary Economic Sector | Key Global Transmission Factor |
| :--- | :--- | :--- | :--- |
| **AKER** | Aker | Industrial Investment | Energy & industrial sentiment |
| **AKRBP** | Aker BP | Energy (Exploration & Production) | Brent crude oil & global energy demand |
| **BNOR** | BlueNord | Energy (Oil & Gas) | European gas & Brent crude |
| **BWLPG** | BW LPG | Shipping (LPG Transport) | Global trade flows & Asian energy demand |
| **DNB** | DNB Bank | Financial Services | Norges Bank & US Treasury yield curves |
| **EQNR** | Equinor | Integrated Energy | Global oil, gas, and power markets |
| **FRO** | Frontline | Shipping (Crude Tankers) | Global oil trade routes & geopolitical tensions |
| **GJF** | Gjensidige Forsikring | Insurance & Financials | Nordic fixed income & equity markets |
| **HAUTO** | Höegh Autoliners | Shipping (RoRo Vehicle Transport) | Global automotive trade & consumer demand |
| **KOG** | Kongsberg Gruppen | Defense & Aerospace | European defense spending & geopolitical risk |
| **KMAR** | Kongsberg Maritime | Marine Technology | Commercial shipping & offshore energy CAPEX |
| **MOWI** | Mowi | Seafood (Salmon Aquaculture) | Global consumer demand & EUR/NOK currency |
| **NOD** | Nordic Semiconductor | Technology (Semiconductors) | Nasdaq, US tech sector & Asian supply chains |
| **NHY** | Norsk Hydro | Materials (Aluminium & Energy) | Global commodity prices & industrial activity |
| **NAS** | Norwegian Air Shuttle | Consumer Services (Airlines) | Jet fuel prices, Brent crude & travel demand |
| **ORK** | Orkla | Consumer Goods | Nordic food retail & raw material costs |
| **SALM** | SalMar | Seafood (Salmon Aquaculture) | Global seafood export prices & NOK exchange |
| **STB** | Storebrand | Financials & Asset Management | Long-term sovereign yields & equity markets |
| **SUBC** | Subsea 7 | Energy Services (Offshore Subsea) | Offshore drilling activity & oil company CAPEX |
| **TEL** | Telenor | Telecommunications | Defensive domestic yield & emerging market FX |
| **TGS** | TGS | Energy Services (Geophysical Seismic) | Upstream exploration spending & energy prices |
| **TOM** | TOMRA Systems | Industrial Machinery (Collection & Sorting) | European environmental regulations & ESG |
| **VEND** | Vend Marketplaces | Communication Services (Online Classifieds) | Consumer spending & domestic digital economy |
| **VAR** | Vår Energi | Energy (Exploration & Production) | Brent crude oil & European energy security |
| **YAR** | Yara International | Materials (Fertilizers & Chemicals) | Global natural gas prices & agricultural demand |

Due to the heavy index concentration in offshore energy, ocean shipping, and marine aquaculture, the OBX is sensitive to international energy pricing and currency fluctuations. The research plan emphasizes that historical index membership must be tracked with precise effective dates (`start_date`, `end_date`) rather than applying the modern index basket backward in time, ensuring that survivorship bias does not distort long-term backtests.

---

## 4. The Systematic Seven-Layer Data Architecture

To ensure auditability, eliminate data leakage, and maintain clean separation of concerns, the quantitative research architecture is partitioned into seven distinct, sequential operational layers:

```
[Layer 1: Reference] ──────┐
                           ├──► [Layer 3: Processed Market] ──┐
[Layer 2: Raw Immutable] ──┘                                  ├──► [Layer 5: Features] ──► [Layer 6: Models] ──► [Layer 7: Backtest]
                                [Layer 4: Global Factors]   ──┘
```

### Layer 1: Reference Layer (`01_reference/`)
Maintains the institutional security master, documenting tickers, ISINs, official exchange identifiers, reporting currencies, and sector classifications. This layer explicitly records historical constituent additions and deletions across semi-annual rebalancing windows, ensuring that backtests reflect the actual opportunity set available on any historical date.

### Layer 2: Raw Immutable Layer (`02_raw/`)
Houses unadjusted, write-once raw market observations and corporate events. Historical cash dividends, stock splits, and rights issues are preserved in dedicated corporate action tables rather than merged into a single adjusted price series. This separation allows researchers to distinguish pure price action from total shareholder return.

### Layer 3: Processed Market Layer (`03_processed_market/`)
Transforms raw price bars into normalized logarithmic and simple return series:
$$R_t = \frac{P_t}{P_{t-1}} - 1$$
$$r_t = \ln\left(\frac{P_t}{P_{t-1}}\right)$$
Computes rolling annualized realized volatility using the standard 252-day project convention:
$$\sigma_{\text{ann}} = \sigma_{\text{daily}} \times \sqrt{252}$$
In addition, this layer tracks trailing drawdowns from running equity peaks and trading volume normalized against rolling historical baselines.

### Layer 4: Global-Factor Layer (`04_global_factors/`)
Normalizes all external international signals to UTC timestamps, organizing them into the completed US session, the Asian confirmation block, and continuous overnight commodities and currencies.

### Layer 5: Consolidated Daily Feature Matrix (`05_features/`)
The primary modeling matrix, containing exactly one row per Oslo trading day. Every explanatory column represents an audited, point-in-time value frozen at 08:45 CET. This layer constructs engineered interaction terms (such as US-Asia confirmation strength and reversal flags), regime flags, calendar indicators, and data-quality audit fields tracking factor age.

### Layer 6: Model Layer (`06_models/`)
Tracks walk-forward training iterations, cross-validation folds, hyperparameter selections, and out-of-sample prediction series across each tier of the modeling ladder.

### Layer 7: Backtest Layer (`07_backtest/`)
Translates out-of-sample predictions into simulated execution positions, calculates turnover, deducts tiered transaction costs, computes net equity curves, and executes statistical hypothesis tests.

---

## 5. Target Formulations and Econometric Mechanics

The research design evaluates five distinct prediction targets, each testing a specific dimension of market efficiency and information absorption:

### 1. OBX Opening Gap Return
$$\text{Target}_{\text{gap}, t} = \ln\left(\frac{\text{Open}_t}{\text{Close}_{t-1}}\right)$$
This target provides the cleanest test of overnight information transmission. Because the opening auction directly aggregates overnight supply and demand imbalances, international spillovers should theoretically be priced into this initial trade.

### 2. OBX Intraday Return
$$\text{Target}_{\text{intra}, t} = \ln\left(\frac{\text{Close}_t}{\text{Open}_t}\right)$$
Evaluates whether global pre-open signals persist throughout the European trading day or whether the market is semi-strong form efficient, fully incorporating overnight news at the open. A strong correlation with the opening gap accompanied by a zero correlation with the intraday return indicates efficient price discovery.

### 3. OBX Close-to-Close Return
$$\text{Target}_{\text{cc}, t} = \ln\left(\frac{\text{Close}_t}{\text{Close}_{t-1}}\right)$$
The conventional daily return benchmark. While standard in academic literature, the research plan notes that close-to-close metrics conflate overnight information transmission with domestic innovations occurring during the European trading session.

### 4. OBX Realized Volatility
$$\text{Target}_{\text{vol}, t} = \sqrt{\frac{1}{4\ln 2} \ln\left(\frac{\text{High}_t}{\text{Low}_t}\right)^2}$$
The primary risk target utilized in GARCH and GARCH-X models. This target tests the hypothesis that cross-market shocks transmit more reliably into conditional second moments (volatility) than into conditional first moments (directional returns).

### 5. Binary Gap Direction
$$\text{Target}_{\text{dir}, t} = \begin{cases} 1 & \text{if } \text{Target}_{\text{gap}, t} \ge 0 \\ 0 & \text{if } \text{Target}_{\text{gap}, t} < 0 \end{cases}$$
A classification formulation designed for logistic regression and machine learning classifiers to assess market-timing accuracy independent of return magnitude.

---

## 6. The Progressive Modeling Ladder (M0 to M5)

To prevent researchers from concluding that complexity equals performance, the research plan structures model evaluation as an incremental ladder. Each tier must justify its inclusion by outperforming its predecessor out-of-sample.

| Tier | Model Designation | Predictor Information Set | Primary Research Hypothesis |
| :--- | :--- | :--- | :--- |
| **M0** | Zero / Naive Baseline | No predictors; forecast is set to constant zero or rolling unconditional mean. | Establishes whether active quantitative forecasting adds any value over random walk assumptions. |
| **M1** | OBX Autoregressive | Lagged domestic returns ($r_{t-1}, r_{t-5}$), trailing volatility ($\sigma_{20d}, \sigma_{60d}$), drawdowns, and range. | Tests whether domestic market momentum and mean-reversion contain predictive structure. |
| **M2** | Plus Completed US | M1 features + S&P 500 return, Nasdaq return, Russell 2000, VIX level/change, and US Treasury yield shifts. | Measures the direct incremental information transmitted from the completed North American session. |
| **M3** | Plus Asian Session | M2 features + Nikkei 225, Hang Seng, Shanghai Composite, equal-weight Asian composite, and breadth. | Tests whether Asian price discovery confirms, amplifies, or reverses US signals. |
| **M4** | Plus Overnight Factors | M3 features + Brent crude oil, WTI crude, USD/NOK, EUR/NOK, and overnight S&P/Nasdaq futures. | Evaluates whether real-time overnight commodity, currency, and futures pricing improves accuracy for Norway. |
| **M5** | Full Interaction & Regimes | M4 features + interaction terms (same-sign indicator, confirmation strength, reversal flags, spreads, and crisis flags). | Evaluates whether non-linear combinations and regime-dependent conditioning enhance risk-adjusted returns. |

### Mathematical Specifications of Core Estimators

#### Regularized Linear Models (Ridge / Lasso / ElasticNet)
To prevent overfitting on correlated global predictors, conditional mean forecasts are estimated using $L_2$-regularized Ridge regression:
$$\hat{\beta} = \arg\min_{\beta} \left\{ \sum_{i=1}^N \left(y_i - \beta_0 - \sum_{j=1}^P x_{ij}\beta_j\right)^2 + \lambda \sum_{j=1}^P \beta_j^2 \right\}$$
where $\lambda > 0$ is a shrinkage hyperparameter optimized strictly over trailing validation folds.

#### Volatility Spillover Models (GARCH-X)
To capture conditional variance clustering alongside exogenous global shocks, the research framework specifies a GARCH-X(1,1) process:
$$r_t = \mu_t + \epsilon_t, \quad \epsilon_t = \sigma_t z_t, \quad z_t \sim \text{i.i.d.}(0,1)$$
$$\sigma_t^2 = \omega + \alpha \epsilon_{t-1}^2 + \beta \sigma_{t-1}^2 + \sum_{k=1}^K \gamma_k X_{k, t-1}$$
where $X_{k, t-1}$ represents exogenous global drivers frozen before the cutoff, including overnight VIX innovations ($\Delta \text{VIX}_{t-1}$), overnight Brent crude returns, and US index futures movements.

---

## 7. Rigorous Walk-Forward Backtesting Framework

Random train/test splits or cross-validation schemes that shuffle observations across time violate temporal ordering and introduce look-ahead leakage. The research methodology enforces a walk-forward protocol simulating the exact information set available on each historical trading day.

```
Historical Timeline ────────────────────────────────────────────────────────►
[   3 to 5-Year Initial Training Window   ] [Next 1 Month Test]
    │                                             │
    └─ Slide / Expand Window 1 Month ─────────────┴─► [Next 1 Month Test]
```

### Protocol Execution Steps
1. **Window Definition**: Initialize a minimum burn-in period of 3 to 5 years (756 to 1,260 trading observations).
2. **Model Training**: Fit model parameters using either an expanding window (all historical data up to date $t$) or a rolling 5-year window (discarding observations older than 1,260 days).
3. **Out-of-Sample Forecasting**: Generate a one-step-ahead forecast $\hat{y}_{t+1}$ for the next unseen trading month.
4. **Position Mapping**: Translate the numerical forecast into a trading position using a predefined threshold rule:
$$\text{Position}_t = \begin{cases} +1 & \text{if } \hat{y}_t > +\theta \cdot \hat{\sigma}_{\text{pred}} \\ 0 & \text{if } |\hat{y}_t| \le \theta \cdot \hat{\sigma}_{\text{pred}} \\ -1 & \text{if } \hat{y}_t < -\theta \cdot \hat{\sigma}_{\text{pred}} \end{cases}$$
where $\theta$ represents a threshold scalar tuned on historical validation data to enforce a neutral, no-trade band during low-conviction periods.
5. **Execution Simulation & Cost Accounting**: Calculate portfolio turnover as the absolute daily change in target exposure:
$$\text{Turnover}_t = |\text{Position}_t - \text{Position}_{t-1}|$$
Deduct execution costs across multiple sensitivity tiers:
$$\text{Cost}_t = \text{Turnover}_t \times c_{\text{tier}}$$
$$\text{Net Return}_t = \text{Position}_t \times R_{\text{realized}, t} - \text{Cost}_t$$
6. **Advance & Re-estimate**: Advance the evaluation calendar by one month and repeat the procedure until the end of the historical sample.

### Benchmark Alignment Principle
When evaluating an active strategy predicting the **OBX opening gap**, comparing the equity curve against a standard buy-and-hold index is methodologically flawed because buy-and-hold captures both opening gaps and intraday moves. The research framework requires constructing a **cumulative gap-return benchmark**:
$$\text{Benchmark}_{\text{gap}, T} = \prod_{t=1}^T \left(1 + \text{Target}_{\text{gap}, t}\right)$$
A passive buy-and-hold comparison is reserved exclusively for strategies that hold positions across the full domestic trading day.

---

## 8. Robustness Controls and A/B Hypothesis Testing

To ensure that reported outperformance is statistically genuine and economically reproducible, the research architecture implements formal statistical hypothesis testing and bias controls.

### Diebold-Mariano (DM) Forecast Accuracy Test
Tests whether a challenger model (e.g., M5 with Asia and Brent) generates forecast errors that are statistically smaller than a baseline model (e.g., M2 US-only).
Let the forecast error loss differential be $d_t = e_{\text{baseline}, t}^2 - e_{\text{challenger}, t}^2$. The null hypothesis states zero difference in expected predictive accuracy:
$$H_0: \mathbb{E}[d_t] = 0$$
$$\text{DM} = \frac{\bar{d}}{\sqrt{\hat{\sigma}^2_d / T}} \xrightarrow{d} \mathcal{N}(0, 1)$$
where long-run variance $\hat{\sigma}^2_d$ is estimated using a Newey-West heteroskedasticity and autocorrelation consistent (HAC) spectral density estimator.

### Jobson-Korkie & Memmel Sharpe Ratio Test
Evaluates whether strategy net Sharpe ratios differ significantly from passive benchmarks:
$$H_0: \text{SR}_{\text{strategy}} - \text{SR}_{\text{benchmark}} = 0$$
Applying Memmel's correction to account for non-normal return distributions and cross-strategy return covariance:
$$z = \frac{\hat{\sigma}_B \hat{\mu}_A - \hat{\sigma}_A \hat{\mu}_B}{\sqrt{\frac{1}{T}\left[2\hat{\sigma}_A^2\hat{\sigma}_B^2 - 2\hat{\sigma}_A\hat{\sigma}_B\sigma_{AB} + \frac{1}{2}\hat{\mu}_A^2\hat{\sigma}_B^2 + \frac{1}{2}\hat{\mu}_B^2\hat{\sigma}_A^2 - \frac{\hat{\mu}_A\hat{\mu}_B}{\hat{\sigma}_A\hat{\sigma}_B}\sigma_{AB}^2\right]}}$$

### Systematic Feature Ablation
To verify that incremental alpha originates from specific international factors rather than parameter proliferation, the backtesting engine executes systematic feature block ablation, sequentially dropping:
* The Asian equity block ($\Delta \text{Sharpe}_{\text{Asia}}$)
* The overnight commodity and currency block ($\Delta \text{Sharpe}_{\text{Brent/FX}}$)
* The US session block ($\Delta \text{Sharpe}_{\text{US}}$)
* The non-linear interaction block ($\Delta \text{Sharpe}_{\text{Interactions}}$)

### Robustness & Risk Controls
* **Look-Ahead Bias**: Enforced by UTC-normalized timestamps and a pre-open cutoff filter ($t_{\text{source}} \le 08:45\text{ CET}$).
* **Daylight Saving Time (DST) Transitions**: Explicitly tracking the 2-to-3 week divergence in spring and autumn between North American and European clock changes, during which US market closes shift by one hour relative to CET.
* **Holiday Masking**: Introducing binary flags for US holidays (Thanksgiving, Independence Day, MLK Day) and Asian holidays (Lunar New Year, Golden Week) to prevent carrying forward stale zero-return prints.
* **Corporate Action Audit**: Explicit tracking of cash dividends and stock splits to isolate price behavior from capital distributions.
* **Transaction Cost Sensitivity**: Evaluating performance across 0 bps, 2 bps, 5 bps, and 10 bps per trade to determine minimum liquidity hurdles.

---

## 9. Implementation Roadmap and Strategic Interpretation Standards

The research project follows a structured nine-phase operational sequence:

```
[Phase 1: Ingestion & Reference Master] ──► [Phase 2 & 3: Return Processing & Feature Alignment]
                                                                │
[Phase 5 & 6: Modeling Ladder & Volatility] ◄── [Phase 4: Exploratory Lead-Lag Diagnostics]
         │
[Phase 7 & 8: Walk-Forward Backtesting & A/B Tests] ──► [Phase 9: Interactive Streamlit Workbench]
```

1. **Phase 1 (Data Foundation)**: Ingest 25-stock OBX constituents, corporate actions, US equities, Asian markets, commodities, and FRED Treasury series (`ingest_market_data.py`).
2. **Phase 2 & 3 (Feature Engineering)**: Compute logarithmic returns, Parkinson volatility, and align global variables to the 08:45 CET pre-open cutoff (`process_features.py`).
3. **Phase 4 (Exploratory Diagnostics)**: Run lead-lag cross-correlations, information absorption tests, and rolling correlation windows across historical crisis regimes (`run_phase4_diagnostics.py`, `tag_crisis_regimes.py`).
4. **Phase 5 & 6 (Predictive Modeling)**: Estimate regularized Ridge regressions, logistic direction classifiers, and GARCH-X volatility models (`run_all_models.py`).
5. **Phase 7 (Walk-Forward Backtest)**: Execute expanding and rolling 5-year out-of-sample simulations with multi-tier transaction costs (`run_all_models.py`).
6. **Phase 8 (Hypothesis Testing & Ablation)**: Perform Diebold-Mariano tests, Sharpe ratio tests, and feature ablation tables.
7. **Phase 9 (Visual Analytics & Operations)**: Deploy the interactive DuckDB-backed research cockpit and automated Excel tear-sheet generator (`app.py`, `update_pipeline.py`).

### Strategic Interpretation Standards

The project is not intended to prove that stock markets are perpetually inefficient or effortlessly exploitable. The core research objective is to determine whether international market signals contain **stable, statistically significant, and economically actionable out-of-sample information** for Norwegian asset prices after accounting for transaction costs, market microstructure, and model-selection bias.

A negative finding remains an economically meaningful outcome. If Asian equity trading adds no incremental explanatory power once the preceding US session and overnight Brent crude movements are controlled for, that directly answers the economic research hypothesis regarding international information efficiency. Similarly, if global factors fail to predict directional price returns but significantly improve conditional volatility forecasts, the model delivers actionable value for quantitative risk management, options pricing, and dynamic portfolio hedging.
