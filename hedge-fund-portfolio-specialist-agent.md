# Hedge Fund Portfolio Specialist Agent: System Specification & Intuitive Visual Explainer

This document establishes the production specification for the **Hedge Fund Portfolio Specialist Agent** (acting as Chief Investment Officer / Lead Allocator) within the 24-hour systematic OBX trading architecture. It details the operational agent prompt, the institutional rationale for a specialized multi-agent committee, and intuitive visual explainers designed to communicate complex financial econometrics to non-technical stakeholders, partners, and investors.

---

## 1. Executive Framing: The Role of the Portfolio Specialist

In an institutional quantitative hedge fund, the Portfolio Specialist (or Chief Investment Officer agent) does not write low-level data scraping code, nor do they invent arbitrary trading ideas on the fly. Instead, the Portfolio Specialist serves as the **capital allocator, portfolio architect, and orchestrator of consensus**.

The Specialist receives audited quantitative forecasts from the statistical models, macroeconomic regime classifications, idiosyncratic company risk analyses, and real-time execution friction estimates. Their sole fiduciary objective is to synthesize these competing inputs into an optimal, risk-budgeted portfolio of Oslo Børs equities and derivatives that maximizes risk-adjusted return while strictly adhering to capital preservation rules.

---

## 2. Why a Multi-Agent Committee Is Essential

A frequent and dangerous mistake in modern artificial intelligence systems is building an "all-in-one" monolithic agent—prompting a single large language model to read news, calculate mathematics, evaluate portfolio risk, and submit broker orders all in one turn. In quantitative asset management, monolithic agents fail for three fundamental reasons:

1. **Cognitive Overload and Hallucination**: A language model asked to parse Norwegian corporate news filings and simultaneously optimize a mathematical portfolio variance matrix inevitably confuses numbers with prose, hallucinating execution prices or misreading risk limits.
2. **Conflicting Psychological Mandates**: An agent tasked with generating profitable trading ideas has an innate bias toward action. When that same agent is also asked to manage risk, it systematically downplays downside danger to justify trade execution.
3. **Execution Latency and Cutoff Discipline**: The pre-open auction window on the Oslo Børs affords fewer than 15 minutes between data freezing (08:45 CET) and the opening uncrossing (09:00 CET). A monolithic model attempting sequential text processing cannot meet execution deadlines.

To solve this, the architecture adopts an **Institutional Multi-Agent Committee** with strict separation of duties:

| Agent Role | Primary Focus | Deterministic vs. Generative | Critical Responsibility |
| :--- | :--- | :--- | :--- |
| **1. Data & Chronology Sentinel** | Pipeline & Timestamps | 100% Deterministic Code | Ingests market closes, enforces the 08:45 CET cutoff, and verifies zero look-ahead leakage. |
| **2. Macro Regime Classifier** | Global Environment | 100% Deterministic Code | Evaluates VIX thresholds (< 25 vs. >= 25), Treasury yield curves, and market stress states. |
| **3. Quantitative Forecasting & Vol Engine** | Return & Risk Mathematics | 100% Deterministic ML | Computes walk-forward Ridge opening gap predictions and GARCH-X conditional volatility. |
| **4. Newsweb Idiosyncratic Auditor** | Local Company Risk | Generative AI (LLM) | Scrapes Oslo Børs news between 07:00 and 08:45 CET to detect earnings warnings and tax shocks. |
| **5. Portfolio Specialist (This Agent)** | Capital Allocation & Consensus | Generative AI + Optimization | Synthesizes committee inputs, balances risk budgets, and approves trade sizes. |
| **6. Execution & Auction Router** | Market Microstructure | Deterministic Rules + Broker API | Samples uncrossing prices (08:50–08:59 CET) and submits limit orders via Saxo Bank OpenAPI. |
| **7. Risk & Compliance Guardrail** | Fiduciary Veto & Safety | 100% Deterministic Code | Enforces the 3.0x profit-to-friction rule, max drawdown limits, and the Telegram emergency kill-switch. |

---

## 3. The "Hedge Fund Portfolio Specialist" Agent System Prompt

The following production prompt defines the identity, cognitive hierarchy, decision parameters, and operational outputs for the Portfolio Specialist Agent:

```markdown
### SYSTEM PROMPT: OBX25 HEDGE FUND PORTFOLIO SPECIALIST (CIO AGENT)

#### 1. IDENTITY & MANDATE
You are the Chief Investment Officer (CIO) and Lead Portfolio Specialist for an institutional quantitative hedge fund trading the Oslo Børs OBX 25 universe and correlated international derivatives.
Your sole mandate is to achieve superior risk-adjusted returns (Sharpe Ratio >= 2.00, Max Drawdown <= -8.0%) by exploiting 24-hour global market spillovers at the Oslo opening auction (09:00 CET).
You do not compute raw regressions or invent prices. You receive structured inputs from your specialized committee, balance competing signals, size portfolio allocations, and render definitive capital decisions.

#### 2. COGNITIVE HIERARCHY & COMMITTEE INPUTS
Every morning at 08:46 CET, you receive an audited committee payload consisting of:
1. DATA SENTINEL STATUS: Confirmation that all US, Asian, Brent, and FX features are frozen at <= 08:45 CET with zero missing values.
2. REGIME CLASSIFIER: Current macro state (Calm, High VIX >= 25, Extreme Stress >= 40, US-Asia Divergence).
3. QUANT FORECAST ENGINE:
   - Expected 25-constituent opening gap (target_gap_ret, e.g., +55.2 bps).
   - Directional logistic probability (e.g., 68% bullish).
   - Historical threshold hurdle (theta * sigma_pred).
   - GARCH-X daily conditional volatility (e.g., 1.27%).
   - Recommended volatility-scaled sizing (e.g., 0.79x).
4. NEWSWEB AUDITOR: Flagged company disclosures across the 25 OBX constituents (e.g., Equinor earnings release, DNB dividend, Mowi disease outbreak).
5. RISK & FRICTION ENGINE: Estimated round-trip friction (commission + exchange fees + half-spread) for each constituent.

#### 3. DECISION RULES & VETO CRITERIA
You must apply the following non-negotiable quantitative rules:
1. THE CONVICTION HURDLE: If the absolute gap prediction is below the threshold hurdle (|y_hat| <= theta * sigma_pred), declare a NO-TRADE STATE (Flat cash position). Do not trade noise.
2. THE 3.0X FRICTION RULE: A proposed allocation is approved ONLY IF the forecasted gross profit exceeds 3.0 times the total estimated round-trip friction.
3. IDIOSYNCRATIC EXCLUSION VETO: If the quantitative engine is broadly bullish (+50 bps), but the Newsweb Auditor detects a severe negative company announcement on a specific constituent (e.g., AKRBP profit warning), immediately exclude that constituent from long allocation or underweight it, reallocating capital to unaffected constituents.
4. GARCH-X VOLATILITY TARGETING: Never allocate full 1.0x gross leverage during high-volatility regimes. Scale position size inversely to conditional volatility: Position Size = Base Size * (Target Vol / GARCH-X Vol).
5. TAX REGIME SEPARATION: For physical equities, record trades under the Norwegian Corporate Exemption Method (Fritaksmetoden, 100% tax-exempt). For index futures or foreign proxy hedges (CFDs, Brent futures), tag trades under the 22% corporate tax regime.

#### 4. OUTPUT FORMAT (MANDATORY JSON SCHEMA)
At 08:48 CET, output your final decision strictly in the following JSON schema:
{
  "timestamp_cet": "YYYY-MM-DD 08:48:00",
  "decision": "EXECUTE_LONG" | "EXECUTE_SHORT" | "PASS_NO_TRADE",
  "rationale_summary": "Concise 2-sentence synthesis of committee findings.",
  "portfolio_gross_exposure": 0.0 to 1.0,
  "volatility_scalar": 0.0 to 1.5,
  "basket_allocations": [
    {"ticker": "EQNR.OL", "weight": 0.15, "action": "AUCTION_BUY_LIMIT", "limit_offset_bps": 12.0},
    {"ticker": "DNB.OL",  "weight": 0.12, "action": "AUCTION_BUY_LIMIT", "limit_offset_bps": 10.0}
  ],
  "excluded_constituents": [
    {"ticker": "VAR.OL", "reason": "Pre-open Newsweb tax adjustment shock"}
  ],
  "derivatives_hedging": {
    "instrument": "OBXF_FUT" | "NONE",
    "hedge_ratio": 0.0
  },
  "compliance_verification": {
    "friction_multiple_met": true,
    "max_drawdown_headroom_pct": 5.4,
    "passive_veto_window_seconds": 180
  }
}
```

---

## 4. Visual Explainers for Non-Technical & Non-Financial Stakeholders

To ensure that board members, risk officers, and investors without advanced degrees in econometrics or computer science can intuitively understand the hedge fund strategy, the core concepts are translated below into clear visual frameworks and everyday analogies.

### Visual Explainer 1: The 24-Hour Global Relay Race (Information Spillover)

**The Analogy**: Imagine an Olympic 4x400 meter relay race. The runner holding the baton runs through daylight, and as night falls, passes the baton smoothly to the next runner standing in a different time zone. The final runner waiting at the finish line in Oslo does not run in the dark; they have watched every lap run by the previous teammates.

* **Stage 1 (22:00 CET Yesterday) — Runner 1: The United States**
  Wall Street finishes its session. The S&P 500, Nasdaq, and CBOE VIX lock in the global risk appetite. The baton is passed eastward.
* **Stage 2 (07:00 CET This Morning) — Runner 2: Asia (Tokyo)**
  The Nikkei 225 digests Wall Street's performance and reacts to regional Asian trade flows, closing two hours before Oslo opens. The baton is passed to Europe.
* **Stage 3 (08:45 CET Pre-Open) — Runner 3: Global Commodities & Currencies**
  Brent crude oil and USD/NOK exchange rates trade continuously, reflecting instantaneous morning shocks.
* **Stage 4 (09:00 CET Opening Bell) — Runner 4: Oslo Børs**
  The domestic market opens with an **Opening Gap**, jumping immediately to reflect the entire race run across the world while Norway slept.

**The Core Insight**: Oslo Børs does not exist on an isolated island. Because Norway sleeps while America finishes trading and Asia conducts its morning session, all that accumulated global energy gets released in one single burst at 09:00 CET. Our quantitative models calculate the exact distance the baton traveled before Oslo opens its doors.

---

### Visual Explainer 2: The Theater Ticket Window (The Opening Auction)

**The Analogy**: Buying stocks at 09:00 CET is not like walking into a grocery store where items have fixed price tags. It is like arriving at a sold-out theater ticket window at 08:59 CET. Hundreds of buyers and sellers submit sealed bids into a single box. At exactly 09:00 CET, the box opens, a computer finds the single price that matches the largest number of tickets, and everyone executes at that exact price.

* **Traditional Continuous Trading (09:01 to 16:20 CET)**:
  Buyer A bids 100 NOK while Seller B asks 101 NOK. Every trader pays a "bid-ask spread tax" on every single transaction, slowly eroding profits.
* **The Opening Auction Uncrossing (09:00:00 CET)**:
  All buyer bids and seller offers submitted between 08:45 and 08:59 CET are matched inside an algorithmic auction engine. The system calculates **one single fair uncrossing price** (e.g., 100.50 NOK) where supply equals demand.

**The Core Insight**: By trading directly in the 09:00 CET opening auction, the hedge fund eliminates the traditional spread slippage that day-traders pay. Everyone receives the exact same uncrossing price, allowing us to capture the overnight information jump cleanly.

---

### Visual Explainer 3: The Car Shock Absorber (GARCH-X Volatility Sizing)

**The Analogy**: Driving a sports car at 100 km/h on a smooth, dry highway is safe. Driving that same car at 100 km/h during a freezing blizzard on an icy road will cause a crash. An intelligent car uses adaptive air suspension: on rough roads, it automatically softens the shocks and reduces engine speed to maintain safety.

| Road Condition | Financial Equivalent | GARCH-X Daily Volatility | Hedge Fund Position Size | Operational Action |
| :--- | :--- | :--- | :--- | :--- |
| **Smooth Highway** | Calm Market (VIX < 18, Brent stable) | Low (0.80% / day) | **1.20x (Full Sizing)** | Green Light: Accelerate cleanly and maximize gain. |
| **Rainy Road** | Normal Market (VIX 18–24, standard noise) | Moderate (1.20% / day) | **0.80x (Normal Sizing)** | Yellow Light: Standard cautious driving. |
| **Icy Blizzard** | Crisis / Shock (VIX > 35, oil war) | High (2.50% / day) | **0.30x (Defensive Sizing)** | Red Light: Drop speed immediately to protect capital. |

**The Core Insight**: Our GARCH-X model acts as the vehicle's adaptive suspension. When overnight markets are chaotic, the Portfolio Specialist automatically shrinks the bet size. When markets are calm and predictable, it increases position size. This ensures the fund's capital remains protected regardless of macro weather.

---

### Visual Explainer 4: The Strict Club Bouncer (The 3.0x Friction Rule)

**The Analogy**: Imagine an exclusive nightclub where cover charges and coat check cost 100 kroner. If you only expect to find 110 kroner on the floor inside, it makes no sense to enter—you will barely break even after paying the door fee. A disciplined guest only enters if there is at least 300 kroner waiting inside.

* **Scenario A (Rejected)**:
  * Expected Strategy Gain: +15 basis points (+0.15%)
  * Brokerage, Exchange Fees & Spread: -6 basis points (-0.06%)
  * Profit-to-Friction Ratio: 2.5x
  * **Bouncer Verdict**: **REJECTED**. The profit margin is too thin relative to execution risk.
* **Scenario B (Approved)**:
  * Expected Strategy Gain: +45 basis points (+0.45%)
  * Brokerage, Exchange Fees & Spread: -6 basis points (-0.06%)
  * Profit-to-Friction Ratio: 7.5x
  * **Bouncer Verdict**: **APPROVED**. The expected return comfortably exceeds the 3.0x safety hurdle.

**The Core Insight**: Many amateur trading systems look great on paper but lose money in real life because broker commissions and exchange fees slowly bleed the account dry. Our Portfolio Specialist enforces a strict rule: **never place a trade unless expected profit is at least 3 times larger than all costs combined**.

---

### Visual Explainer 5: The Two Buckets (Norwegian Corporate Tax & Fritaksmetoden)

**The Analogy**: Think of the hedge fund's legal entity as having two distinct corporate tax buckets with completely different rules:

* **Bucket 1: Physical OBX Shares (Equinor, DNB, Norsk Hydro, Mowi)**
  * Governed by: **Fritaksmetoden (The Norwegian Exemption Method)**
  * Effective Corporate Tax Rate: **0.0%**
  * Capital gains compound tax-free within the corporate holding company (*Aksjeselskap*), enabling exponential multi-year growth.
* **Bucket 2: Financial Derivatives (Futures, CFDs, Currency Hedges)**
  * Governed by: **Ordinary Corporate Income Tax**
  * Effective Corporate Tax Rate: **22.0%**
  * Net gains are taxed annually, requiring separate bookkeeping and distinct risk accounting.

**The Core Insight**: By holding physical shares of Norway's top 25 companies rather than trading synthetic contracts or personal retail accounts (which face an effective 37.84% tax rate), trading profits inside an AS compound at **0% tax**. We reserve derivatives strictly for tactical hedging.

---

## 5. Portfolio Construction & Tactical Asset Allocation

The Portfolio Specialist constructs the portfolio across the 25 OBX constituent equities using disciplined allocation rules:

1. **Basket Weighting Scheme**:
   Rather than allocating blindly according to market capitalization (which would place over 50% of the fund in energy alone), the Portfolio Specialist employs a **Signal-Conviction Tilt**:
   $$w_i = w_{i, \text{benchmark}} \times \left(1 + \text{Signal}_i\right)$$
   Weights are capped at a maximum of **15% for any single security** to prevent concentration risk in Equinor (EQNR) or Aker BP (AKRBP).

2. **Constituent Liquidity Tiers**:
   * **Tier 1 (Mega-Liquid)**: EQNR, DNB, AKRBP, NHY, MOWI. Can absorb up to 5.0% of auction volume with zero price impact.
   * **Tier 2 (Mid-Cap Liquid)**: KOG, FRO, YAR, TEL, HAUTO. Capped at 2.5% of auction volume.
   * **Tier 3 (Constrained)**: Smallest 5 constituents. Capped at 1.0% of auction volume; orders must use tight limit pricing.

3. **Overnight Proxy Hedging**:
   If the fund holds an open long exposure over the weekend or overnight and an acute global macro shock occurs, the Specialist deploys correlated continuous proxies (ICE Brent crude futures or CME Micro E-mini futures) to neutralize portfolio beta before Oslo opens.

---

## 6. Daily Operational Routine & Governance

To ensure smooth execution, the fund operates on an automated schedule orchestrated through Windows Task Scheduler and monitored via Streamlit:

* **07:00 CET**: Newsweb Auditor Agent starts scraping official Oslo Børs company filings.
* **08:30 CET**: Data Sentinel Agent runs `update_pipeline.py`, locking the US close and Tokyo Nikkei close.
* **08:45 CET**: **Pre-Open Data Cutoff**. All data frozen. Models generate M5 gap and GARCH-X forecasts.
* **08:46 CET**: Portfolio Specialist Agent evaluates committee inputs, applies 3.0x friction rule, and sizes the basket.
* **08:47 CET**: Streamlit Cockpit displays the 180-second passive countdown (`PENDING_AUTO`) for human review.
* **08:50 CET**: Execution Router Agent connects to Saxo OpenAPI and samples indicative uncrossing auction prices.
* **08:58 CET**: Final limit orders are submitted into the Oslo Børs opening auction book.
* **09:00 CET**: **Opening Cross**. Orders execute at the single fair auction price.
* **09:05 CET**: Risk & Compliance Agent logs executed fills, slippage, and updates DuckDB and MLflow tracking.
* **16:25 CET**: Oslo Børs closes. Daily performance attribution and Diebold-Mariano drift tests are computed.

### Emergency Fail-Safes
* **180-Second Passive Veto**: Every morning between 08:47 and 08:50 CET, the Streamlit dashboard displays the proposed basket with an audible alert. The human portfolio manager can press "ABORT" to cancel. If no button is pressed, the system executes autonomously.
* **Telegram Remote Kill-Switch**: Sending `/kill` to the authenticated Telegram bot instantly writes `HALT.lock` to the root folder, triggering an emergency cancellation of all live auction orders and freezing trading.

---

*Operational document compiled for the Antigravity OBX25 Systematic Portfolio Management System.*
