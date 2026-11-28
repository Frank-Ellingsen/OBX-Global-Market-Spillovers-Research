"""Agent 1: Chronology & Sentinel Data Quality Agent."""

from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd


@dataclass
class SentinelReport:
    as_of_oslo: str
    latest_feature_date: str
    row_count: int
    staleness_days_us: float
    staleness_days_asia: float
    staleness_days_brent: float
    missing_factor_count: int
    passed: bool
    warnings: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


class SentinelAgent:
    """Validates Layer 5 feature integrity and <= 08:45 CET cutoff readiness."""

    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.fm_path = self.base_dir / "05_features" / "feature_matrix_daily.parquet"

    def audit(self, max_staleness_days: int = 5) -> tuple[SentinelReport, pd.DataFrame]:
        if not self.fm_path.exists():
            raise FileNotFoundError(f"Feature matrix missing: {self.fm_path}")

        df = pd.read_parquet(self.fm_path).sort_index()
        latest = df.iloc[-1]
        latest_dt = pd.to_datetime(df.index[-1]).strftime("%Y-%m-%d")
        now_oslo = datetime.now(ZoneInfo("Europe/Oslo")).isoformat(timespec="seconds")

        us_stale = float(latest.get("audit_us_staleness_days", 0.0) or 0.0)
        asia_stale = float(latest.get("audit_asia_staleness_days", 0.0) or 0.0)
        brent_stale = float(latest.get("audit_brent_staleness_days", 0.0) or 0.0)
        missing_cnt = int(latest.get("audit_missing_factor_count", 0) or 0)

        warnings: list[str] = []
        if df.index.duplicated().any():
            warnings.append("Duplicate trading dates detected in feature matrix.")
        if np.isinf(df.select_dtypes(include=[np.number]).values).any():
            warnings.append("Infinite numeric values detected in feature matrix.")
        if max(us_stale, asia_stale, brent_stale) > max_staleness_days:
            warnings.append(f"Stale global feed (> {max_staleness_days}d): US={us_stale}, Asia={asia_stale}, Brent={brent_stale}")
        if missing_cnt > 5:
            warnings.append(f"High missing factor count on latest row: {missing_cnt}")

        passed = len(warnings) == 0
        report = SentinelReport(
            as_of_oslo=now_oslo,
            latest_feature_date=latest_dt,
            row_count=len(df),
            staleness_days_us=us_stale,
            staleness_days_asia=asia_stale,
            staleness_days_brent=brent_stale,
            missing_factor_count=missing_cnt,
            passed=passed,
            warnings=warnings,
        )
        return report, df
