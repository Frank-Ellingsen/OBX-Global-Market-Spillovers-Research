"""Agent 2: Macro Regime & Drift Classifier Agent."""

from dataclasses import dataclass, asdict
import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class RegimeState:
    tier: str  # CALM | HIGH_VOL | EXTREME_STRESS
    vix_level: float
    yield_slope_10_2: float
    obx_drawdown: float
    ks_covariate_drift_pval: float
    covariate_drift_alert: bool
    regime_risk_scalar: float

    def to_dict(self) -> dict:
        return asdict(self)


class RegimeAgent:
    """Classifies macro stress tier and checks 60-day KS covariate shift."""

    def evaluate(self, df: pd.DataFrame) -> RegimeState:
        latest = df.iloc[-1]
        vix = float(latest.get("feat_us_vix_level", 18.0) or 18.0)
        slope = float(latest.get("feat_macro_us_yield_slope_10_2", 0.0) or 0.0)
        drawdown = float(latest.get("feat_obx_lag_drawdown", 0.0) or 0.0)

        if vix >= 40.0 or drawdown <= -0.25:
            tier, scalar = "EXTREME_STRESS", 0.25
        elif vix >= 25.0 or drawdown <= -0.15:
            tier, scalar = "HIGH_VOL", 0.60
        else:
            tier, scalar = "CALM", 1.00

        # Two-sample KS test on key global drivers: trailing 60d vs prior 5Y baseline
        min_p = 1.0
        for col in ["feat_us_sp500_ret_1d", "feat_asia_nikkei_ret", "feat_com_brent_ret_1d"]:
            if col in df.columns and len(df) > 300:
                s = df[col].dropna()
                if len(s) > 120:
                    recent = s.iloc[-60:].values
                    baseline = s.iloc[-1260:-60].values if len(s) > 1260 else s.iloc[:-60].values
                    _, p_val = stats.ks_2samp(baseline, recent)
                    min_p = min(min_p, float(p_val))

        drift_alert = min_p < 0.01
        if drift_alert:
            scalar = min(scalar, 0.75)

        return RegimeState(
            tier=tier,
            vix_level=round(vix, 2),
            yield_slope_10_2=round(slope, 3),
            obx_drawdown=round(drawdown, 4),
            ks_covariate_drift_pval=round(min_p, 4),
            covariate_drift_alert=drift_alert,
            regime_risk_scalar=scalar,
        )
