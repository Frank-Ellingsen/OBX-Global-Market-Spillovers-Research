#!/usr/bin/env python3
"""
News, Narrative & Agentic Committee Module (TradingAgents & FinRobot Architecture)
==================================================================================
Canonical implementation in `agents/news_and_narrative_agent.py` combining:
  - Geopolitical Policy Agent (tariffs, trade barriers, offshore energy policy)
  - Supply Chain & Tech Capex Auditor (NVIDIA/AI capex, semiconductor breadth)
  - Narrative Sentinel (X/FinTwit viral sentiment vs. institutional volume)
  - Macro Crisis & Contagion Agent (2008 Lehman / 2020 COVID flash-crash precedents)
  - Bull vs. Bear Debate Room -> Black-Litterman Quantitative Bridge
  - Independent Fiduciary Risk Guardian (FMSB 2026 & 3.0x Friction Gatekeeper)
  - Auction Execution Router (Aggressive +15..+30 bps Limit Collar, AtTheOpening,
    and 09:00:15 CET Never-Chase Intraday Protocol per Lou, Polk & Skouras 2019)
"""

from __future__ import annotations

import dataclasses
import json
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass
class MarketEvent:
    event_id: str
    timestamp_cet: str
    source_type: str  # 'X_TWITTER', 'TRUTH_SOCIAL', 'EARNINGS_CALL', 'PRESS_RELEASE', 'CENTRAL_BANK'
    author_or_entity: str
    headline: str
    raw_text: str
    sector_impacts: List[str]
    estimated_urgency: str  # 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL_CONTAGION'


@dataclass
class AgentView:
    agent_name: str
    stance: str           # 'BULLISH', 'BEARISH', 'NEUTRAL'
    direction_bps: float  # Expected shift on OBX25 opening gap in basis points
    confidence: float     # 0.0 to 1.0
    key_argument: str
    channel_of_transmission: str


@dataclass
class DebateConsensus:
    bull_arguments: List[str]
    bear_arguments: List[str]
    synthesized_outlook: str
    net_view_bps: float
    consensus_confidence: float
    regime_override: Optional[str] = None


@dataclass
class BlendedForecastResult:
    m5_prior_bps: float
    agent_view_bps: float
    bl_posterior_bps: float
    confidence_weight: float
    trade_decision: str
    friction_multiple: float
    fiduciary_audit_note: str


@dataclass
class AuctionOrderTicket:
    ticker: str
    order_type: str            # 'Limit (Collar)'
    duration: str              # 'AtTheOpening'
    direction: str             # 'Buy' or 'Sell'
    indicative_price: float    # Uncrossing reference at 08:58:30 CET
    collar_bps: float          # Aggressive limit collar offset (+15 to +30 bps)
    limit_price: float         # Routed order price
    never_chase_cutoff: str    # '09:00:15 CET'
    api_payload: Dict


class GeopoliticalPolicyAgent:
    """Analyzes trade barriers, tariffs, executive orders, and offshore energy policy."""

    def evaluate(self, event: MarketEvent) -> AgentView:
        text = f"{event.headline} {event.raw_text}".lower()
        if any(k in text for k in ["tariff", "toll", "trade barrier", "protectionism", "trade war", "handelskrig", "handelsbarriere"]):
            return AgentView(
                agent_name="Geopolitical Policy Agent",
                stance="BEARISH",
                direction_bps=-32.5,
                confidence=0.82,
                key_argument="New tariff threats raise stagflation risk, dampening container/tanker freight rates and global GDP demand for crude oil.",
                channel_of_transmission="Global Trade Volume -> Brent Crude Demand -> OBX Oil & Shipping Underperformance",
            )
        if any(k in text for k in ["deregulation", "drill baby drill", "lng export", "offshore license", "leteaktivitet", "offshore-lisens"]):
            return AgentView(
                agent_name="Geopolitical Policy Agent",
                stance="BULLISH",
                direction_bps=+24.0,
                confidence=0.74,
                key_argument="Favorable offshore leasing and accelerated energy infrastructure capex provide strong tailwinds for Norwegian subsea engineering.",
                channel_of_transmission="US Gulf & North Sea Subsea Capex -> TGS, Subsea 7, Aker Solutions Order Backlog",
            )
        return AgentView(
            agent_name="Geopolitical Policy Agent",
            stance="NEUTRAL",
            direction_bps=0.0,
            confidence=0.30,
            key_argument="No decisive trade policy or regulatory shock identified in the overnight wire.",
            channel_of_transmission="None",
        )


class TechCapexAuditorAgent:
    """Analyzes MegaCap AI infrastructure, semiconductor supply chains, and market breadth."""

    def evaluate(self, event: MarketEvent) -> AgentView:
        text = f"{event.headline} {event.raw_text}".lower()
        if any(k in text for k in ["nvidia", "huang", "blackwell", "semiconductor", "halvleder", "ai capex", "ai-capex", "hyperscaler"]):
            if any(k in text for k in ["record demand", "off the charts", "exceeding", "surge", "guidance beat", "boost capex", "shortage", "eksploderer", "overgår", "øker"]):
                return AgentView(
                    agent_name="Tech Capex Auditor",
                    stance="BULLISH",
                    direction_bps=+18.0,
                    confidence=0.68,
                    key_argument="Surging AI capex lifts global risk appetite (S&P 500 futures +80 bps), though OBX sector weights attenuate pure tech beta.",
                    channel_of_transmission="Global Risk-On Sentiment -> US Futures Lift -> Modest OBX Opening Beta (+0.35x of US move)",
                )
            if any(k in text for k in ["export ban", "china restriction", "delay", "supply bottleneck", "eksportforbud", "forsinkelse"]):
                return AgentView(
                    agent_name="Tech Capex Auditor",
                    stance="BEARISH",
                    direction_bps=-22.0,
                    confidence=0.75,
                    key_argument="Tech de-risking triggers risk-parity liquidations across liquid international equity sleeves.",
                    channel_of_transmission="US Tech Liquidation -> Cross-Asset Deleveraging -> European Opening Gap Contagion",
                )
        return AgentView(
            agent_name="Tech Capex Auditor",
            stance="NEUTRAL",
            direction_bps=0.0,
            confidence=0.25,
            key_argument="No significant AI supply chain or semiconductor signals detected.",
            channel_of_transmission="None",
        )


class NarrativeSentinelAgent:
    """Monitors viral social dynamics on X/FinTwit to separate retail flow from institutional volume."""

    def evaluate(self, event: MarketEvent) -> AgentView:
        text = f"{event.headline} {event.raw_text}".lower()
        if event.source_type == "X_TWITTER" or any(k in text for k in ["musk", "x.com", "fintwit", "viral"]):
            if any(k in text for k in ["crash", "liquidity crunch", "bubble", "overvalued", "recession", "likviditetsskvis", "gjeld", "krakk"]):
                return AgentView(
                    agent_name="Narrative Sentinel (X / Social)",
                    stance="BEARISH",
                    direction_bps=-16.0,
                    confidence=0.60,
                    key_argument="Viral pessimism on X amplifies retail stop-loss cascades ahead of European pre-market open.",
                    channel_of_transmission="Social Media Contagion -> Pre-Market Bid Withdrawal -> Wider Opening Auction Spreads",
                )
            if any(k in text for k in ["rocket", "breakout", "all-time high", "short squeeze", "bullish", "eufori"]):
                return AgentView(
                    agent_name="Narrative Sentinel (X / Social)",
                    stance="BULLISH",
                    direction_bps=+14.0,
                    confidence=0.52,
                    key_argument="High retail excitement drives opening broker buy imbalances (Nordnet/Avanza).",
                    channel_of_transmission="Retail Morning Order Imbalance -> Opening Price Distortion (Mean-Reversion Risk after 10:00)",
                )
        return AgentView(
            agent_name="Narrative Sentinel (X / Social)",
            stance="NEUTRAL",
            direction_bps=0.0,
            confidence=0.20,
            key_argument="Social sentiment within normal baseline ranges.",
            channel_of_transmission="None",
        )


class MacroCrisisAgent:
    """Historical crisis pattern matcher (2008 Lehman, 2020 COVID lockdowns, systemic contagion)."""

    def evaluate(self, event: MarketEvent) -> AgentView:
        text = f"{event.headline} {event.raw_text}".lower()
        if any(k in text for k in [
            "lockdown", "pandemic", "bank failure", "lehman", "emergency rate cut",
            "margin call", "circuit breaker", "nedstengning", "unntakstilstand", "systemkollaps",
        ]):
            return AgentView(
                agent_name="Macro Crisis & Contagion Agent",
                stance="BEARISH",
                direction_bps=-95.0,
                confidence=0.96,
                key_argument="Systemic black-swan crisis triggered. Historical precedents (2008, 2020) show cross-market correlations surge toward 1.0 as liquidity evaporates.",
                channel_of_transmission="EMERGENCY OVERRIDE: Global Dollar Scramble -> Forced Equities Unwinding -> Immediate VETO / Hedge Mode",
            )
        return AgentView(
            agent_name="Macro Crisis & Contagion Agent",
            stance="NEUTRAL",
            direction_bps=0.0,
            confidence=0.15,
            key_argument="Systemic macro indicators (credit spreads, interbank rates) indicate orderly market functioning.",
            channel_of_transmission="None",
        )


class DebateRoom:
    """Synthesizes insights from domain agents into an adversarial Bull vs. Bear debate."""

    def conduct_debate(self, views: List[AgentView], m5_quantitative_prior_bps: float) -> DebateConsensus:
        bull_args: List[str] = []
        bear_args: List[str] = []
        weighted_shift = 0.0
        total_weight = 1e-5
        crisis_flag = None

        for v in views:
            if v.agent_name == "Macro Crisis & Contagion Agent" and v.confidence > 0.85 and abs(v.direction_bps) > 50:
                crisis_flag = "SYSTEMIC_CRISIS_CONTAGION"

            if v.stance == "BULLISH":
                bull_args.append(f"[{v.agent_name}] {v.key_argument} (Impact: +{v.direction_bps:.1f} bps, Conf: {v.confidence:.0%})")
            elif v.stance == "BEARISH":
                bear_args.append(f"[{v.agent_name}] {v.key_argument} (Impact: {v.direction_bps:.1f} bps, Conf: {v.confidence:.0%})")

            weighted_shift += v.direction_bps * v.confidence
            total_weight += v.confidence

        net_view_bps = weighted_shift / total_weight if total_weight > 0 else 0.0
        consensus_conf = min(0.95, total_weight / (len(views) * 0.8))

        if crisis_flag:
            summary = "CRITICAL RISK REGIME: Bear Analyst dominates. Evidence points to systemic liquidity stress akin to 2008/2020."
        elif net_view_bps > 10.0:
            summary = f"NET BULLISH BIAS (+{net_view_bps:.1f} bps): Pro-growth tech and energy tailwinds outweigh trade frictions."
        elif net_view_bps < -10.0:
            summary = f"NET BEARISH BIAS ({net_view_bps:.1f} bps): Geopolitical and stagflationary headwinds dictate defensive sizing."
        else:
            summary = "BALANCED COMMITTEE DEBATE: Opposing forces neutralize each other; Quantitative Prior retains primary authority."

        return DebateConsensus(
            bull_arguments=bull_args or ["No strong bullish catalysts identified overnight."],
            bear_arguments=bear_args or ["No critical bearish headwinds identified overnight."],
            synthesized_outlook=summary,
            net_view_bps=round(net_view_bps, 2),
            consensus_confidence=round(consensus_conf, 4),
            regime_override=crisis_flag,
        )


class BlackLittermanQuantitativeBridge:
    """Blends M4/M5 Ridge statistical forecast with Committee Qualitative Consensus view."""

    def blend(self, m5_prior_bps: float, consensus: DebateConsensus, prior_vol_bps: float = 85.0) -> Tuple[float, float]:
        if consensus.regime_override == "SYSTEMIC_CRISIS_CONTAGION":
            return (m5_prior_bps * 0.10) + (consensus.net_view_bps * 0.90), 0.90

        tau = 0.05
        prior_var = prior_vol_bps ** 2
        view_var = ((1.0 - consensus.consensus_confidence + 0.05) / (consensus.consensus_confidence + 0.05)) * (prior_var * 0.5)

        w_prior = 1.0 / (tau * prior_var)
        w_view = 1.0 / view_var

        bl_posterior_bps = (w_prior * m5_prior_bps + w_view * (m5_prior_bps + consensus.net_view_bps)) / (w_prior + w_view)
        confidence_weight = w_view / (w_prior + w_view)
        return bl_posterior_bps, confidence_weight


class FiduciaryRiskGuardian:
    """Enforces FMSB 2026 algorithmic governance and configurable Friction Multiple rule."""

    def __init__(self, round_trip_friction_bps: float = 12.0, required_multiple: float = 3.0):
        self.friction_bps = round_trip_friction_bps
        self.required_multiple = required_multiple

    def audit_trade(self, expected_gross_bps: float, consensus: DebateConsensus) -> Tuple[str, float, str]:
        if consensus.regime_override == "SYSTEMIC_CRISIS_CONTAGION":
            return (
                "EMERGENCY_HALT_VETO",
                0.0,
                "VETO: Systemic contagion flag triggered by Macro Crisis Agent. All long orders frozen.",
            )

        abs_edge = abs(expected_gross_bps)
        multiple = abs_edge / self.friction_bps if self.friction_bps > 0 else 0.0

        if multiple < self.required_multiple:
            return (
                "FRICTION_VETO",
                multiple,
                f"VETO: Friction ratio {multiple:.2f}x is below strict {self.required_multiple:.1f}x threshold "
                f"(Edge: {abs_edge:.1f} bps vs Cost: {self.friction_bps:.1f} bps).",
            )

        direction = "BUY (LONG AUCTION)" if expected_gross_bps > 0 else "SELL (SHORT/HEDGE AUCTION)"
        return (
            f"APPROVED_{direction}",
            multiple,
            f"APPROVED: Friction ratio {multiple:.2f}x exceeds {self.required_multiple:.1f}x gatekeeper requirement with {abs_edge:.1f} bps edge.",
        )


class AuctionExecutionRouter:
    """
    Implements optimal opening-auction execution on Euronext Oslo Børs:
      1. Aggressive Limit Collar (+15 to +30 bps) guarantees uncrossing priority while capping slippage.
      2. 'AtTheOpening' duration purges any unexecuted residual immediately after 09:00 uncrossing.
      3. 'Never Chase Intraday' protocol (09:00:15 CET) prevents crossing continuous intraday spreads.
    """

    def __init__(self, max_collar_bps: float = 30.0, default_ref_price: float = 100.0):
        self.max_collar_bps = max_collar_bps
        self.default_ref_price = default_ref_price

    def build_auction_ticket(
        self,
        decision: str,
        posterior_bps: float,
        ticker: str = "OBX25_BASKET",
        indicative_price: Optional[float] = None,
    ) -> Optional[AuctionOrderTicket]:
        if not decision.startswith("APPROVED_"):
            return None

        p_ref = indicative_price if indicative_price is not None else self.default_ref_price
        is_buy = "BUY" in decision or posterior_bps > 0
        direction = "Buy" if is_buy else "Sell"
        routed_ticker = ticker if is_buy else ("OBXF_HEDGE" if ticker == "OBX25_BASKET" else ticker)

        abs_edge = abs(posterior_bps)
        collar_bps = max(15.0, min(0.5 * abs_edge, self.max_collar_bps))
        limit_price = round(p_ref * (1.0 + collar_bps / 10000.0), 2) if is_buy else round(p_ref * (1.0 - collar_bps / 10000.0), 2)

        api_payload = {
            "Uic": 123456,
            "Ticker": routed_ticker,
            "AssetType": "Stock" if is_buy else "StockIndexFuture",
            "OrderType": "Limit",
            "OrderDuration": {"DurationType": "AtTheOpening"},
            "BuySell": direction,
            "OrderPrice": limit_price,
            "ExecutionPolicy": "AggressiveCollarAuction",
            "CollarBps": round(collar_bps, 1),
            "NonChaseProtocol": {
                "EnforceNeverChase": True,
                "CutoffTimestamp": "09:00:15 CET",
                "Rationale": "Overnight alpha vanishes intraday; crossing spread after 09:00 incurs structural friction loss.",
            },
        }

        return AuctionOrderTicket(
            ticker=routed_ticker,
            order_type="Limit (Collar)",
            duration="AtTheOpening",
            direction=direction,
            indicative_price=p_ref,
            collar_bps=round(collar_bps, 1),
            limit_price=limit_price,
            never_chase_cutoff="09:00:15 CET",
            api_payload=api_payload,
        )


def run_agentic_pre_open_pipeline(
    event: MarketEvent,
    m5_prior_bps: float = 38.5,
    round_trip_friction_bps: float = 12.0,
    required_multiple: float = 3.0,
    indicative_price: float = 100.0,
) -> Dict:
    """Runs the full 5-stage qualitative-to-quantitative pre-open cycle before 08:45 CET."""
    agents = [
        GeopoliticalPolicyAgent(),
        TechCapexAuditorAgent(),
        NarrativeSentinelAgent(),
        MacroCrisisAgent(),
    ]
    views = [agent.evaluate(event) for agent in agents]

    consensus = DebateRoom().conduct_debate(views, m5_prior_bps)
    bl_posterior_bps, weight = BlackLittermanQuantitativeBridge().blend(m5_prior_bps, consensus)
    decision, multiple, audit_note = FiduciaryRiskGuardian(
        round_trip_friction_bps=round_trip_friction_bps,
        required_multiple=required_multiple,
    ).audit_trade(bl_posterior_bps, consensus)
    auction_ticket = AuctionExecutionRouter(default_ref_price=indicative_price).build_auction_ticket(
        decision, bl_posterior_bps
    )

    return {
        "event_summary": {
            "event_id": event.event_id,
            "source": event.source_type,
            "author": event.author_or_entity,
            "headline": event.headline,
            "raw_text": event.raw_text,
            "timestamp": event.timestamp_cet,
            "urgency": event.estimated_urgency,
        },
        "agent_views": [dataclasses.asdict(v) for v in views],
        "debate_consensus": dataclasses.asdict(consensus),
        "quantitative_bridge": {
            "m5_prior_bps": round(m5_prior_bps, 2),
            "agent_shift_bps": round(consensus.net_view_bps, 2),
            "bl_posterior_bps": round(bl_posterior_bps, 2),
            "qualitative_weight_pct": round(weight * 100, 1),
        },
        "fiduciary_gatekeeper": {
            "decision": decision,
            "round_trip_friction_bps": round(round_trip_friction_bps, 2),
            "required_multiple": round(required_multiple, 2),
            "friction_multiple": round(multiple, 2),
            "audit_note": audit_note,
        },
        "auction_execution_ticket": dataclasses.asdict(auction_ticket) if auction_ticket else None,
    }


SCENARIOS: Dict[str, MarketEvent] = {
    "trump_tariffs": MarketEvent(
        event_id="EVT_001",
        timestamp_cet="06:45 CET",
        source_type="TRUTH_SOCIAL",
        author_or_entity="Donald J. Trump",
        headline="Announcement of 25% Universal Tariff on Foreign Steel, Autos & Global Shipping Hubs",
        raw_text="Starting immediately, universal tariffs will be placed on foreign manufacturing and shipping ports to protect American workers.",
        sector_impacts=["SHIPPING", "ENERGY_OFFSHORE", "BROAD_EQUITY"],
        estimated_urgency="HIGH",
    ),
    "nvidia_capex": MarketEvent(
        event_id="EVT_002",
        timestamp_cet="04:15 CET",
        source_type="EARNINGS_CALL",
        author_or_entity="Jensen Huang (NVIDIA CEO)",
        headline="NVIDIA Blackwell Demand Off the Charts; Global Hyperscalers Accelerate 2027 AI Data Center Spend",
        raw_text="The demand for Blackwell chips is exceeding all expectations. Hyperscaler capex plans are increasing by 35% year-over-year.",
        sector_impacts=["TECH_SEMIS", "BROAD_EQUITY"],
        estimated_urgency="MEDIUM",
    ),
    "musk_fintwit": MarketEvent(
        event_id="EVT_003",
        timestamp_cet="07:10 CET",
        source_type="X_TWITTER",
        author_or_entity="Elon Musk (@elonmusk)",
        headline="Musk warns on global commercial real estate debt maturity and corporate liquidity crunch",
        raw_text="The amount of commercial debt coming due in 2026/2027 is staggering. Liquidity crunch warning for European banks.",
        sector_impacts=["BROAD_EQUITY", "BANKING"],
        estimated_urgency="MEDIUM",
    ),
    "crisis_2020": MarketEvent(
        event_id="EVT_004",
        timestamp_cet="05:30 CET",
        source_type="PRESS_RELEASE",
        author_or_entity="WHO & Global Central Banks",
        headline="Global Emergency: Nationwide Lockdowns Enacted Across Europe, Flight Restrictions Imposed",
        raw_text="Coordinated emergency lockdowns initiated. International travel suspended indefinitely as infection curve surges.",
        sector_impacts=["ENERGY_OFFSHORE", "SHIPPING", "SALMON", "BROAD_EQUITY"],
        estimated_urgency="CRITICAL_CONTAGION",
    ),
}


def main(argv: Optional[List[str]] = None) -> Dict:
    args = argv if argv is not None else sys.argv[1:]
    scenario_key = args[0] if args else "trump_tariffs"
    selected_event = SCENARIOS.get(scenario_key, SCENARIOS["trump_tariffs"])

    print("\n================================================================================")
    print(" AGENTIC AI PRE-OPEN COMMITTEE PIPELINE (FMSB 2026 COMPLIANT)")
    print(f" Scenario: {selected_event.headline}")
    print("================================================================================\n")

    res = run_agentic_pre_open_pipeline(selected_event, m5_prior_bps=38.5)
    print(json.dumps(res, indent=2))
    return res


if __name__ == "__main__":
    main()
