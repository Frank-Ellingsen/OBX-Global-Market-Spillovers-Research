"""Agent 5: Execution & Auction Router Agent (SIMULATION=True Paper-Trading Mode)."""

from dataclasses import dataclass, asdict
from pathlib import Path
import pandas as pd


TOP5_LIQUID_PROXY = ["EQNR.OL", "DNB.OL", "AKRBP.OL", "NHY.OL", "KOG.OL"]


@dataclass
class OrderPlan:
    simulation: bool
    direction: int  # +1 (Long AS Equity), 0 (Flat), -1 (Short Derivatives Hedge)
    sleeve: str     # AS_PHYSICAL_EQUITY | DERIVATIVES_OBXF_HEDGE | FLAT
    instruments: list[str]
    weights: dict[str, float]
    gross_leverage: float
    expected_edge_bps: float
    estimated_friction_bps: float
    friction_multiple: float
    passes_3x_gate: bool
    reason: str

    def to_dict(self) -> dict:
        return asdict(self)


class ExecutionAgent:
    """
    Translates M4/M5 forecast + risk scalars into an auction order plan.
    Enforces:
      - 3.0x friction gate (|edge_bps| >= 3.0 * friction_bps)
      - Fritaksmetoden sleeve separation: Long (+1) via AS physical equities,
        Short (-1) routed to OBXF / Brent derivatives rather than shorting physical EEA shares.
      - Ticket-minimum awareness: Top-5 liquid proxy below 2.5M NOK equity.
    """

    def __init__(self, base_dir: Path, simulation: bool = True, equity_nok: float = 1_000_000.0):
        self.base_dir = Path(base_dir)
        self.simulation = simulation
        self.equity_nok = equity_nok
        self.blotter_path = self.base_dir / "07_backtest" / "paper_trade_blotter.csv"

    def build_order_plan(
        self,
        forecast_gap_bps: float,
        combined_scalar: float,
        veto_tickers: list[str] | None = None,
        est_friction_bps: float = 5.0,
    ) -> OrderPlan:
        abs_edge = abs(forecast_gap_bps)
        friction_mult = abs_edge / max(est_friction_bps, 0.1)
        passes_gate = friction_mult >= 3.0

        if not passes_gate or combined_scalar <= 0.0:
            return OrderPlan(
                simulation=self.simulation,
                direction=0,
                sleeve="FLAT",
                instruments=[],
                weights={},
                gross_leverage=0.0,
                expected_edge_bps=round(forecast_gap_bps, 2),
                estimated_friction_bps=est_friction_bps,
                friction_multiple=round(friction_mult, 2),
                passes_3x_gate=passes_gate,
                reason=f"Edge {abs_edge:.1f} bps < 3.0x friction ({3.0 * est_friction_bps:.1f} bps); staying FLAT.",
            )

        vetoes = {f"{t.replace('.OL', '')}.OL" for t in (veto_tickers or [])}

        if forecast_gap_bps > 0:
            # Long physical EEA equities (Fritaksmetoden-eligible)
            candidates = [tk for tk in TOP5_LIQUID_PROXY if tk not in vetoes]
            if not candidates:
                return OrderPlan(
                    simulation=self.simulation,
                    direction=0,
                    sleeve="FLAT",
                    instruments=[],
                    weights={},
                    gross_leverage=0.0,
                    expected_edge_bps=round(forecast_gap_bps, 2),
                    estimated_friction_bps=est_friction_bps,
                    friction_multiple=round(friction_mult, 2),
                    passes_3x_gate=False,
                    reason="All candidate physical equities vetoed by Newsweb Agent 4.",
                )
            # Single-stock cap 15% when full basket, or equal-weight across Top-5 capped at 0.30 * scalar
            raw_w = min(0.15 * combined_scalar if len(candidates) >= 7 else combined_scalar / len(candidates), 0.30)
            weights = {tk: round(raw_w, 4) for tk in candidates}
            return OrderPlan(
                simulation=self.simulation,
                direction=1,
                sleeve="AS_PHYSICAL_EQUITY",
                instruments=candidates,
                weights=weights,
                gross_leverage=round(sum(weights.values()), 3),
                expected_edge_bps=round(forecast_gap_bps, 2),
                estimated_friction_bps=est_friction_bps,
                friction_multiple=round(friction_mult, 2),
                passes_3x_gate=True,
                reason="Long opening-auction limit basket (AS Fritaksmetoden sleeve).",
            )

        # Negative forecast -> route to derivatives hedge (OBXF) instead of shorting physical equities
        lev = round(min(1.5, combined_scalar), 3)
        return OrderPlan(
            simulation=self.simulation,
            direction=-1,
            sleeve="DERIVATIVES_OBXF_HEDGE",
            instruments=["OBXF"],
            weights={"OBXF": -lev},
            gross_leverage=lev,
            expected_edge_bps=round(forecast_gap_bps, 2),
            estimated_friction_bps=est_friction_bps,
            friction_multiple=round(friction_mult, 2),
            passes_3x_gate=True,
            reason="Negative gap signal routed to OBXF derivatives hedge (avoids physical short borrow).",
        )

    def record_paper_trade(self, as_of_date: str, plan: OrderPlan) -> None:
        self.blotter_path.parent.mkdir(parents=True, exist_ok=True)
        row = pd.DataFrame([{
            "date": as_of_date,
            "simulation": plan.simulation,
            "direction": plan.direction,
            "sleeve": plan.sleeve,
            "instruments": ",".join(plan.instruments),
            "gross_leverage": plan.gross_leverage,
            "expected_edge_bps": plan.expected_edge_bps,
            "friction_multiple": plan.friction_multiple,
            "reason": plan.reason,
        }])
        if self.blotter_path.exists():
            old = pd.read_csv(self.blotter_path)
            out = pd.concat([old, row], ignore_index=True).drop_duplicates(subset=["date"], keep="last")
        else:
            out = row
        out.to_csv(self.blotter_path, index=False)
