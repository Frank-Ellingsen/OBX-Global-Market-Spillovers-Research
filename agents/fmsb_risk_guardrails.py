"""
FMSB (2026) AI in Trading Risk Guardrails Engine
================================================
Comprehensive compliance, pre-trade controls, and execution circuit breakers
designed in accordance with the Financial Markets Standards Board (FMSB 2026)
guidelines for Autonomous and Agentic AI trading systems.

Key Guardrails:
1. Rule 1 - Fat-Finger & Maximum Sizing Guard:
   - Order notional cap: Max 20.0% of portfolio NAV per ticket.
   - ADV Participation cap: Max 1.5% of 30-day Average Daily Volume.
2. Rule 2 - Hard Price Collar Cap:
   - Aggressive collars capped at +/- 50.0 bps from indicative uncrossing price.
3. Rule 3 - Fiduciary 3.0x Friction Gatekeeper:
   - Requires |Posterior Edge| / Roundtrip Friction >= 3.00x.
4. Rule 4 - Systemic Stress & Macro Circuit Breaker:
   - VIX threshold: Trading halted or hedged if VIX >= 25.0.
   - Model-agent divergence brake: If quantitative model and qualitative LLM
     sharply contradict (> 60 bps divergence with >= 70% confidence), exposure cut 50%.
5. Rule 5 - 'Never Chase' Execution Invariant:
   - Mandatory 'AtTheOpening' duration on Euronext Oslo Børs.
   - Hard purge timestamp at 09:00:15 CET.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# 30-day Average Daily Volume (shares) for OBX25 core basket on Euronext Oslo Børs
OSLO_ADV_SHARES: Dict[str, int] = {
    "EQNR.OL": 2_800_000,
    "AKRBP.OL": 1_400_000,
    "DNB.OL": 1_900_000,
    "KOG.OL": 350_000,
    "NHY.OL": 4_200_000,
    "MOWI.OL": 950_000,
    "FRO.OL": 800_000,
}


@dataclass
class GuardrailResult:
    passed: bool
    rule_name: str
    message: str
    action_required: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class FMSBRiskGuardrails:
    def __init__(
        self,
        max_single_order_nav_pct: float = 0.20,
        max_adv_participation_pct: float = 0.015,
        max_hard_collar_bps: float = 50.0,
        min_friction_multiple: float = 3.00,
        vix_circuit_breaker_threshold: float = 25.0,
    ):
        self.max_single_order_nav_pct = max_single_order_nav_pct
        self.max_adv_participation_pct = max_adv_participation_pct
        self.max_hard_collar_bps = max_hard_collar_bps
        self.min_friction_multiple = min_friction_multiple
        self.vix_circuit_breaker_threshold = vix_circuit_breaker_threshold

    def validate_pre_open_environment(
        self,
        vix: float,
        m5_prior_bps: float,
        agent_shift_bps: float,
        agent_confidence: float,
    ) -> List[GuardrailResult]:
        """Validates systemic conditions before model execution (Rule 4)."""
        results: List[GuardrailResult] = []

        # 1. Macro Stress Check
        if vix >= self.vix_circuit_breaker_threshold:
            results.append(
                GuardrailResult(
                    passed=False,
                    rule_name="RULE_4_VIX_CIRCUIT_BREAKER",
                    message=f"VIX ({vix:.1f}) exceeds systemic stress threshold ({self.vix_circuit_breaker_threshold:.1f}).",
                    action_required="SYSTEMIC_VETO_FREEZE_CASH",
                    metadata={"vix": vix, "threshold": self.vix_circuit_breaker_threshold},
                )
            )
        else:
            results.append(
                GuardrailResult(
                    passed=True,
                    rule_name="RULE_4_VIX_CIRCUIT_BREAKER",
                    message=f"VIX ({vix:.1f}) is within normal parameters (< {self.vix_circuit_breaker_threshold:.1f}).",
                    action_required="PROCEED",
                    metadata={"vix": vix},
                )
            )

        # 2. Model-Agent Divergence Check
        divergence = abs(m5_prior_bps - agent_shift_bps)
        if divergence > 60.0 and agent_confidence >= 0.70:
            results.append(
                GuardrailResult(
                    passed=True,  # Soft guardrail: scales back sizing by 50%
                    rule_name="RULE_4_DIVERGENCE_BRAKE",
                    message=f"High model-agent divergence ({divergence:.1f} bps) with high confidence ({agent_confidence*100:.0f}%).",
                    action_required="SCALE_EXPOSURE_50_PCT",
                    metadata={"divergence_bps": divergence, "agent_conf": agent_confidence},
                )
            )

        return results

    def validate_friction_gatekeeper(
        self,
        posterior_edge_bps: float,
        roundtrip_cost_bps: float,
    ) -> GuardrailResult:
        """Validates that expected alpha sufficiently clears execution friction (Rule 3)."""
        multiple = abs(posterior_edge_bps) / roundtrip_cost_bps if roundtrip_cost_bps > 0 else 0.0
        passed = multiple >= self.min_friction_multiple

        if passed:
            msg = f"Edge multiple {multiple:.2f}x satisfies minimum requirement (>= {self.min_friction_multiple:.2f}x)."
            act = "UNLOCK_AUCTION_ORDER_ROUTING"
        else:
            msg = (
                f"Edge multiple {multiple:.2f}x is below fiduciary threshold (>= {self.min_friction_multiple:.2f}x). "
                "Expected edge too small to overcome friction."
            )
            act = "VETO_ORDER_GENERATION_KEEP_CASH"

        return GuardrailResult(
            passed=passed,
            rule_name="RULE_3_FIDUCIARY_GATEKEEPER",
            message=msg,
            action_required=act,
            metadata={
                "multiple": round(multiple, 2),
                "edge_bps": posterior_edge_bps,
                "cost_bps": roundtrip_cost_bps,
            },
        )

    def validate_order_ticket(
        self,
        ticker: str,
        direction: str,
        shares: int,
        limit_price: float,
        indicative_price: float,
        portfolio_nav: float,
        adv_shares: Optional[int] = None,
    ) -> List[GuardrailResult]:
        """Validates individual order tickets against fat-finger and collar limits (Rules 1 & 2)."""
        results: List[GuardrailResult] = []
        notional_nok = shares * limit_price
        resolved_adv = adv_shares if adv_shares is not None else OSLO_ADV_SHARES.get(ticker, 2_000_000)

        # Sizing relative to NAV
        max_notional_nav = portfolio_nav * self.max_single_order_nav_pct
        if notional_nok > max_notional_nav:
            results.append(
                GuardrailResult(
                    passed=False,
                    rule_name="RULE_1_FAT_FINGER_NAV_CAP",
                    message=f"{ticker} order value ({notional_nok:,.0f} NOK) exceeds {self.max_single_order_nav_pct*100:.0f}% NAV cap ({max_notional_nav:,.0f} NOK).",
                    action_required="REDUCE_ORDER_SIZE",
                    metadata={"notional_nok": notional_nok, "cap_nok": max_notional_nav, "direction": direction},
                )
            )

        # ADV participation cap
        max_shares_adv = int(resolved_adv * self.max_adv_participation_pct)
        if shares > max_shares_adv:
            results.append(
                GuardrailResult(
                    passed=False,
                    rule_name="RULE_1_ADV_PARTICIPATION_CAP",
                    message=f"{ticker} shares ({shares:,}) exceeds {self.max_adv_participation_pct*100:.1f}% ADV cap ({max_shares_adv:,} shares).",
                    action_required="CAP_SHARES_TO_ADV",
                    metadata={"shares": shares, "cap_shares": max_shares_adv},
                )
            )

        # Hard Price Collar Cap
        collar_bps = (abs(limit_price - indicative_price) / indicative_price * 10000.0) if indicative_price > 0 else 0.0
        if collar_bps > self.max_hard_collar_bps:
            results.append(
                GuardrailResult(
                    passed=False,
                    rule_name="RULE_2_HARD_PRICE_COLLAR",
                    message=f"{ticker} collar ({collar_bps:.1f} bps) exceeds maximum permissible collar ({self.max_hard_collar_bps:.1f} bps).",
                    action_required="CLAMP_COLLAR_PRICE",
                    metadata={"collar_bps": collar_bps, "max_collar_bps": self.max_hard_collar_bps},
                )
            )
        else:
            results.append(
                GuardrailResult(
                    passed=True,
                    rule_name="RULE_2_HARD_PRICE_COLLAR",
                    message=f"{ticker} collar ({collar_bps:.1f} bps) is within safety boundaries.",
                    action_required="PROCEED",
                    metadata={"collar_bps": collar_bps},
                )
            )

        return results

    def enforce_never_chase(self, order_status: str, unfilled_shares: int) -> GuardrailResult:
        """Verifies that unfilled auction volume is immediately purged at 09:00:15 (Rule 5)."""
        if unfilled_shares > 0 and order_status != "CANCELLED_UNFILLED":
            return GuardrailResult(
                passed=False,
                rule_name="RULE_5_NEVER_CHASE",
                message="Unfilled auction shares detected in active continuous trading book!",
                action_required="EMERGENCY_PURGE_ORDER_BOOK",
                metadata={"unfilled_shares": unfilled_shares, "order_status": order_status},
            )
        return GuardrailResult(
            passed=True,
            rule_name="RULE_5_NEVER_CHASE",
            message="Never-Chase rule verified: 0 shares leaked to continuous trading.",
            action_required="PROCEED",
            metadata={"unfilled_shares": unfilled_shares, "order_status": order_status},
        )
