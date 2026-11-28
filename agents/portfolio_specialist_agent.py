"""Agent 5 (Committee Chair): Hedge Fund Portfolio Specialist (CIO) Agent."""

from dataclasses import dataclass, asdict
from datetime import datetime
from zoneinfo import ZoneInfo

from .sentinel_agent import SentinelReport
from .regime_agent import RegimeState
from .quant_forecast_agent import QuantForecast
from .newsweb_agent import NewswebAudit


# Liquidity tiers from hedge-fund-portfolio-specialist-agent.md Section 5
LIQUIDITY_TIERS = {
    "TIER_1": ["EQNR.OL", "DNB.OL", "AKRBP.OL", "NHY.OL", "MOWI.OL"],
    "TIER_2": ["KOG.OL", "FRO.OL", "YAR.OL", "TEL.OL", "HAUTO.OL"],
    "TIER_3": ["SALM.OL", "STB.OL", "SUBC.OL", "ORK.OL", "TOM.OL"],
}


@dataclass
class PortfolioSpecialistDecision:
    timestamp_cet: str
    decision: str  # EXECUTE_LONG | EXECUTE_SHORT | PASS_NO_TRADE
    rationale_summary: str
    portfolio_gross_exposure: float
    volatility_scalar: float
    basket_allocations: list[dict]
    excluded_constituents: list[dict]
    derivatives_hedging: dict
    compliance_verification: dict

    def to_dict(self) -> dict:
        return asdict(self)


class PortfolioSpecialistAgent:
    """
    Capital allocator and committee synthesizer.
    All numerical weights, caps (15% max single stock), and 3.0x friction rules
    are computed deterministically; prose rationale summarizes committee state.
    """

    def __init__(self, theta_sigma: float = 0.25, est_friction_bps: float = 5.0, max_dd_limit_pct: float = 8.0):
        self.theta_sigma = theta_sigma
        self.est_friction_bps = est_friction_bps
        self.max_dd_limit_pct = max_dd_limit_pct

    def allocate(
        self,
        sentinel: SentinelReport,
        regime: RegimeState,
        quant: QuantForecast,
        newsweb: NewswebAudit,
        trailing_paper_dd_pct: float = 0.0,
    ) -> PortfolioSpecialistDecision:
        now_cet = datetime.now(ZoneInfo("Europe/Oslo")).strftime("%Y-%m-%d %H:%M:%S")
        hurdle_bps = self.theta_sigma * quant.train_pred_std_bps
        abs_edge = abs(quant.forecast_gap_bps)
        friction_mult = abs_edge / max(self.est_friction_bps, 0.1)
        friction_met = friction_mult >= 3.0
        vol_scalar = round(min(1.5, max(0.0, regime.regime_risk_scalar * quant.garchx_scalar)), 3)
        headroom_pct = round(max(0.0, self.max_dd_limit_pct - abs(trailing_paper_dd_pct)), 2)

        veto_set = {f"{t.replace('.OL', '')}.OL" for t in newsweb.veto_tickers}
        excluded = [{"ticker": tk, "reason": "Pre-open Newsweb idiosyncratic risk flag"} for tk in sorted(veto_set)]

        # Rule 1 & 2: Conviction hurdle + 3.0x friction rule + Sentinel/Newsweb global safety
        if (not sentinel.passed) or newsweb.global_veto or (abs_edge <= hurdle_bps) or (not friction_met):
            reasons = []
            if not sentinel.passed:
                reasons.append("Sentinel data check failed")
            if newsweb.global_veto:
                reasons.append("Newsweb global veto active")
            if abs_edge <= hurdle_bps:
                reasons.append(f"|forecast| {abs_edge:.1f} bps <= hurdle {hurdle_bps:.1f} bps")
            if not friction_met:
                reasons.append(f"friction multiple {friction_mult:.1f}x < 3.0x")
            return PortfolioSpecialistDecision(
                timestamp_cet=now_cet,
                decision="PASS_NO_TRADE",
                rationale_summary=f"Committee holds FLAT cash ({'; '.join(reasons)}). Regime={regime.tier}, GARCH-X vol={quant.garchx_daily_vol_pct:.2f}%.",
                portfolio_gross_exposure=0.0,
                volatility_scalar=vol_scalar,
                basket_allocations=[],
                excluded_constituents=excluded,
                derivatives_hedging={"instrument": "NONE", "hedge_ratio": 0.0},
                compliance_verification={
                    "friction_multiple_met": friction_met,
                    "max_drawdown_headroom_pct": headroom_pct,
                    "passive_veto_window_seconds": 180,
                },
            )

        if quant.forecast_gap_bps > 0:
            # Rule 3, 4, 5: Long physical EEA equities (Fritaksmetoden), excluding vetoed names, 15% single-stock cap
            universe = LIQUIDITY_TIERS["TIER_1"] + LIQUIDITY_TIERS["TIER_2"] + LIQUIDITY_TIERS["TIER_3"]
            eligible = [tk for tk in universe if tk not in veto_set]
            target_gross = min(1.0, vol_scalar)
            per_name = min(0.15, target_gross / max(len(eligible), 1))
            allocs = []
            for tk in eligible:
                offset = 12.0 if tk in LIQUIDITY_TIERS["TIER_1"] else (8.0 if tk in LIQUIDITY_TIERS["TIER_2"] else 5.0)
                allocs.append({
                    "ticker": tk,
                    "weight": round(per_name, 4),
                    "action": "AUCTION_BUY_LIMIT",
                    "limit_offset_bps": offset,
                    "tax_bucket": "FRITAKSMETODEN_0PCT",
                })
            gross = round(sum(a["weight"] for a in allocs), 4)
            return PortfolioSpecialistDecision(
                timestamp_cet=now_cet,
                decision="EXECUTE_LONG",
                rationale_summary=(
                    f"{quant.model_tier} forecasts {quant.forecast_gap_bps:+.1f} bps ({friction_mult:.1f}x friction) in {regime.tier} regime. "
                    f"Allocating {gross*100:.1f}% across {len(allocs)} physical OBX equities under Fritaksmetoden (GARCH-X vol {quant.garchx_daily_vol_pct:.2f}%)."
                ),
                portfolio_gross_exposure=gross,
                volatility_scalar=vol_scalar,
                basket_allocations=allocs,
                excluded_constituents=excluded,
                derivatives_hedging={"instrument": "NONE", "hedge_ratio": 0.0},
                compliance_verification={
                    "friction_multiple_met": True,
                    "max_drawdown_headroom_pct": headroom_pct,
                    "passive_veto_window_seconds": 180,
                },
            )

        # Negative forecast -> route via OBXF futures (22% corporate tax bucket)
        hedge_ratio = round(min(1.0, vol_scalar), 3)
        return PortfolioSpecialistDecision(
            timestamp_cet=now_cet,
            decision="EXECUTE_SHORT",
            rationale_summary=(
                f"{quant.model_tier} forecasts {quant.forecast_gap_bps:+.1f} bps ({friction_mult:.1f}x friction) in {regime.tier} regime. "
                f"Routing {hedge_ratio:.2f}x short exposure to OBXF_FUT (22% tax bucket) to avoid physical short-borrow friction."
            ),
            portfolio_gross_exposure=hedge_ratio,
            volatility_scalar=vol_scalar,
            basket_allocations=[],
            excluded_constituents=excluded,
            derivatives_hedging={"instrument": "OBXF_FUT", "hedge_ratio": -hedge_ratio, "tax_bucket": "CORPORATE_22PCT"},
            compliance_verification={
                "friction_multiple_met": True,
                "max_drawdown_headroom_pct": headroom_pct,
                "passive_veto_window_seconds": 180,
            },
        )
