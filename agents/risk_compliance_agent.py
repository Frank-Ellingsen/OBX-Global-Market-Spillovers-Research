"""Agent 6: Risk, Compliance & Fail-Safe Veto Controller."""

import json
from dataclasses import dataclass, asdict
from pathlib import Path

from .sentinel_agent import SentinelReport
from .regime_agent import RegimeState
from .quant_forecast_agent import QuantForecast
from .newsweb_agent import NewswebAudit
from .execution_agent import OrderPlan


@dataclass
class ComplianceDecision:
    approved: bool
    final_direction: int
    final_leverage: float
    kill_switch_triggered: bool
    veto_reasons: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


class RiskComplianceAgent:
    """
    Fail-safe fiduciary gatekeeper. Defaults to FLAT (0) if Sentinel fails,
    Newsweb triggers a global veto, or trailing paper-test drawdown breaches -8.0%.
    """

    def __init__(self, base_dir: Path, max_leverage: float = 1.5, paper_dd_limit: float = -0.08):
        self.base_dir = Path(base_dir)
        self.max_leverage = max_leverage
        self.paper_dd_limit = paper_dd_limit
        self.log_path = self.base_dir / "07_backtest" / "agent_decision_packets.jsonl"
        self.halt_lock_path = self.base_dir / "HALT.lock"

    def evaluate(
        self,
        sentinel: SentinelReport,
        regime: RegimeState,
        quant: QuantForecast,
        newsweb: NewswebAudit,
        plan: OrderPlan,
        trailing_paper_drawdown: float = 0.0,
    ) -> ComplianceDecision:
        vetoes: list[str] = []
        kill_switch = False

        if self.halt_lock_path.exists():
            kill_switch = True
            vetoes.append("Emergency HALT.lock file detected in project root.")
        if not sentinel.passed:
            vetoes.append(f"Sentinel audit failed: {'; '.join(sentinel.warnings)}")
        if newsweb.global_veto:
            vetoes.append(f"Newsweb critical veto: {newsweb.summary}")
        if trailing_paper_drawdown <= self.paper_dd_limit:
            kill_switch = True
            vetoes.append(f"Drawdown circuit breaker triggered ({trailing_paper_drawdown*100:.2f}% <= {self.paper_dd_limit*100:.1f}%).")
        if plan.gross_leverage > self.max_leverage:
            vetoes.append(f"Leverage {plan.gross_leverage:.2f}x exceeds {self.max_leverage:.2f}x cap.")

        approved = (len(vetoes) == 0) and (plan.direction != 0)
        final_dir = plan.direction if approved else 0
        final_lev = plan.gross_leverage if approved else 0.0

        return ComplianceDecision(
            approved=approved,
            final_direction=final_dir,
            final_leverage=final_lev,
            kill_switch_triggered=kill_switch,
            veto_reasons=vetoes,
        )

    def log_packet(self, packet: dict) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(packet) + "\n")
