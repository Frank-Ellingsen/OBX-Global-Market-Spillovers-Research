#!/usr/bin/env python3
"""
Antigravity OBX25 Six-Agent Pre-Open Orchestrator
Runs Agents 1 -> 6 in strict chronological sequence (SIMULATION=True by default).
"""

import argparse
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.sentinel_agent import SentinelAgent
from agents.regime_agent import RegimeAgent
from agents.quant_forecast_agent import QuantForecastAgent
from agents.newsweb_agent import NewswebAgent
from agents.portfolio_specialist_agent import PortfolioSpecialistAgent
from agents.execution_agent import ExecutionAgent
from agents.risk_compliance_agent import RiskComplianceAgent
from agents.news_and_narrative_agent import (
    AuctionExecutionRouter,
    MarketEvent,
    SCENARIOS as NARRATIVE_SCENARIOS,
    run_agentic_pre_open_pipeline,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("OBX25_Orchestrator")


def run_preopen_cycle(
    base_dir: Path,
    simulation: bool = True,
    model_tier: str = "M4_Plus_Overnight",
    headlines: list[dict] | None = None,
    narrative_event: MarketEvent | None = None,
) -> dict:
    # 1. Agent 1: Sentinel Data Audit
    sentinel_rep, df = SentinelAgent(base_dir).audit()

    # 2. Agent 2: Macro Regime & KS Covariate Drift
    regime_state = RegimeAgent().evaluate(df)

    # 3. Agent 3: Deterministic Ridge + GARCH-X Forecast
    quant_fc = QuantForecastAgent(base_dir, model_tier=model_tier).forecast(df)

    # 3b. Optional Agentic Narrative Committee & Black-Litterman Posterior Bridge
    narrative_packet = None
    effective_forecast_bps = quant_fc.forecast_gap_bps
    if narrative_event is not None:
        narrative_packet = run_agentic_pre_open_pipeline(
            narrative_event,
            m5_prior_bps=quant_fc.forecast_gap_bps,
            round_trip_friction_bps=15.0,
            required_multiple=3.0,
        )
        effective_forecast_bps = float(narrative_packet["quantitative_bridge"]["bl_posterior_bps"])
        if narrative_packet["debate_consensus"].get("regime_override") == "SYSTEMIC_CRISIS_CONTAGION":
            effective_forecast_bps = 0.0

    # 4. Agent 4: Pre-Open Newsweb Audit
    newsweb_audit = NewswebAgent().scan_headlines(headlines=headlines, use_ollama=False)

    # 5. Agent 5 (CIO): Portfolio Specialist Capital Allocation & Consensus
    cio_decision = PortfolioSpecialistAgent().allocate(sentinel_rep, regime_state, quant_fc, newsweb_audit)

    # 6. Agent 6: Execution & Auction Router (3.0x friction gate + Limit Collar ticket)
    combined_scalar = round(min(1.5, regime_state.regime_risk_scalar * quant_fc.garchx_scalar), 3)
    exec_agent = ExecutionAgent(base_dir, simulation=simulation)
    order_plan = exec_agent.build_order_plan(
        forecast_gap_bps=effective_forecast_bps,
        combined_scalar=combined_scalar,
        veto_tickers=newsweb_audit.veto_tickers,
    )

    # 7. Agent 7: Risk, Compliance & Fail-Safe Gatekeeper
    risk_agent = RiskComplianceAgent(base_dir)
    decision = risk_agent.evaluate(sentinel_rep, regime_state, quant_fc, newsweb_audit, order_plan)

    auction_ticket = None
    if decision.approved and order_plan.direction != 0:
        router_dec = "APPROVED_BUY" if order_plan.direction > 0 else "APPROVED_SELL"
        ticket_obj = AuctionExecutionRouter().build_auction_ticket(router_dec, effective_forecast_bps)
        if ticket_obj is not None:
            auction_ticket = ticket_obj.__dict__

    if decision.approved:
        exec_agent.record_paper_trade(sentinel_rep.latest_feature_date, order_plan)

    packet = {
        "sentinel": sentinel_rep.to_dict(),
        "regime": regime_state.to_dict(),
        "quant": quant_fc.to_dict(),
        "narrative_committee": narrative_packet,
        "newsweb": newsweb_audit.to_dict(),
        "cio_decision": cio_decision.to_dict(),
        "order_plan": order_plan.to_dict(),
        "auction_limit_collar_ticket": auction_ticket,
        "compliance": decision.to_dict(),
    }
    risk_agent.log_packet(packet)

    logger.info(
        f"[OBX25] Date={sentinel_rep.latest_feature_date} | Tier={quant_fc.model_tier} | "
        f"Forecast={effective_forecast_bps:+.1f} bps | Regime={regime_state.tier} | "
        f"GARCH-X={quant_fc.garchx_daily_vol_pct:.2f}% | Sleeve={order_plan.sleeve} | "
        f"Approved={decision.approved} (Lev={decision.final_leverage:.2f}x)"
    )
    return packet


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Antigravity OBX25 Pre-Open Agentic Orchestrator")
    parser.add_argument("base_dir", nargs="?", default=str(PROJECT_ROOT))
    parser.add_argument("--execute-preopen", action="store_true", help="Run the 08:45 CET pre-open decision cycle.")
    parser.add_argument("--model-tier", default="M4_Plus_Overnight", choices=["M4_Plus_Overnight", "M5_Full_Interactions"])
    parser.add_argument("--scenario", default=None, choices=list(NARRATIVE_SCENARIOS.keys()), help="Optional overnight narrative scenario.")
    args = parser.parse_args()
    ev = NARRATIVE_SCENARIOS[args.scenario] if args.scenario else None
    run_preopen_cycle(Path(args.base_dir), simulation=True, model_tier=args.model_tier, narrative_event=ev)
