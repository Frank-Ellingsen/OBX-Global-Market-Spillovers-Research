"""Agent 3: Deterministic Quantitative Forecaster (M4/M5 Ridge + GARCH-X)."""

from dataclasses import dataclass, asdict
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

import run_all_models as ram


@dataclass
class QuantForecast:
    model_tier: str
    target_col: str
    forecast_gap_bps: float
    train_pred_std_bps: float
    garchx_daily_vol_pct: float
    garchx_scalar: float
    rolling_dm_60d_pval: float
    concept_drift_alert: bool

    def to_dict(self) -> dict:
        return asdict(self)


class QuantForecastAgent:
    """
    100% deterministic econometric forecasting core.
    Defaults to M4_Plus_Overnight (strict <= 08:45 CET) per empirical review.
    """

    def __init__(self, base_dir: Path, model_tier: str = "M4_Plus_Overnight", target_col: str = "target_basket_gap_ret"):
        self.base_dir = Path(base_dir)
        self.model_tier = model_tier
        self.target_col = target_col

    def forecast(self, df: pd.DataFrame, train_years: int = 5, target_vol_daily: float = 0.01) -> QuantForecast:
        subsets = ram.get_feature_subsets(strict_cutoff=True)
        feats = [c for c in subsets[self.model_tier] if c in df.columns]

        work = df[[self.target_col] + feats].dropna(subset=[self.target_col]).copy()
        n_train = min(int(train_years * 252), len(work) - 1)
        train_slice = work.iloc[-(n_train + 1):-1]
        latest_row = work.iloc[-1:]

        X_tr = train_slice[feats].values.astype(float)
        y_tr = train_slice[self.target_col].values.astype(float)
        X_now = latest_row[feats].values.astype(float)

        mu = np.nanmean(X_tr, axis=0)
        sd = np.nanstd(X_tr, axis=0)
        sd[sd < 1e-12] = 1.0
        X_tr_s = np.nan_to_num((X_tr - mu) / sd, nan=0.0)
        X_now_s = np.nan_to_num((X_now - mu) / sd, nan=0.0)

        alpha = ram._tune_ridge_alpha(X_tr_s, y_tr)
        model = Ridge(alpha=alpha)
        model.fit(X_tr_s, y_tr)

        pred = float(model.predict(X_now_s)[0])
        train_pred_std = float(np.std(model.predict(X_tr_s), ddof=1))

        # GARCH-X conditional volatility from Layer 6 predictions (fallback to trailing 20d RV)
        garchx_vol = float(df["feat_obx_lag_vol_20d"].iloc[-1]) / np.sqrt(252)
        garch_pq = self.base_dir / "06_models" / "garch_x_volatility_predictions.parquet"
        if garch_pq.exists():
            gdf = pd.read_parquet(garch_pq)
            if not gdf.empty and "pred_garchx_vol" in gdf.columns:
                garchx_vol = float(gdf["pred_garchx_vol"].iloc[-1])

        garchx_scalar = min(1.5, max(0.25, target_vol_daily / max(garchx_vol, 1e-4)))

        # Rolling 60d Diebold-Mariano concept drift check vs M0 (zero)
        dm_pval = 0.05
        wf_pq = self.base_dir / "06_models" / "walk_forward_predictions.parquet"
        if wf_pq.exists():
            wf = pd.read_parquet(wf_pq)
            sub = wf[(wf["model"] == self.model_tier) & (wf["window"] == "rolling_5y")].tail(60)
            if len(sub) >= 30:
                _, p = ram.diebold_mariano_test(sub["actual"].values, np.zeros(len(sub)), sub["predicted"].values)
                if not np.isnan(p):
                    dm_pval = float(p)

        return QuantForecast(
            model_tier=self.model_tier,
            target_col=self.target_col,
            forecast_gap_bps=round(pred * 10000.0, 2),
            train_pred_std_bps=round(train_pred_std * 10000.0, 2),
            garchx_daily_vol_pct=round(garchx_vol * 100.0, 3),
            garchx_scalar=round(garchx_scalar, 3),
            rolling_dm_60d_pval=round(dm_pval, 4),
            concept_drift_alert=dm_pval > 0.10,
        )
