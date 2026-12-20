"""Research preparation and separate decision/validation-outcome access."""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from hashlib import file_digest, sha256
from importlib.metadata import version
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import exchange_calendars as xcals
import numpy as np
import pandas as pd
from pydantic import AwareDatetime, Field, model_validator

from ..data_engine import UNIVERSE, content_identity, dataset_digest, write_parquet
from ..execution.matrices import get_frame
from ..regimes import build_features
from .schemas import Digest, Frozen, Interval, ResearchPlan, Revision

TRANSFORM = "xnys-adjacent-v2"
CALENDAR = "XNYS"
# Issuer launch dates. The inventory records sources and separately lists first observed quotes.
INCEPTION = {ticker:date.fromisoformat(day) for ticker,day in {
    "SPY":"1993-01-22", "QQQ":"1999-03-10", "IWM":"2000-05-22", "EFA":"2001-08-14",
    "EEM":"2003-04-07", "TLT":"2002-07-22", "IEF":"2002-07-22", "SHY":"2002-07-22",
    "LQD":"2002-07-22", "HYG":"2007-04-04", "GLD":"2004-11-18", "SLV":"2006-04-21",
    "USO":"2006-04-10", "DBC":"2006-02-03", "VNQ":"2004-09-23", "UUP":"2007-02-20",
}.items()}


def file_sha(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def sessions(start, end):
    return xcals.get_calendar(CALENDAR,start=str(start),end=str(end)).sessions_in_range(pd.Timestamp(start), pd.Timestamp(end)).tz_localize(None)


class Finding(Frozen):
    severity: Literal["critical","warning","informational"]
    code: str
    count: int = Field(gt=0)


def align_prices(raw, calendar):
    index = raw.index
    if not isinstance(index,pd.DatetimeIndex) or index.hasnans or index.has_duplicates or not index.is_monotonic_increasing:
        raise ValueError("critical: invalid, duplicate or non-monotonic source dates")
    if raw.columns.has_duplicates or any(c not in UNIVERSE for c in raw):
        raise ValueError("critical: invalid or duplicate ticker")
    values = raw.apply(pd.to_numeric,errors="raise")
    if np.isinf(values).any().any() or (values<=0).any().any():
        raise ValueError("critical: adjusted closes must be positive and finite when observed")
    if len(index.difference(calendar)):
        raise ValueError("critical: source rows fall outside scheduled sessions")
    for ticker in values:
        if (values[ticker].notna() & (values.index < pd.Timestamp(INCEPTION[ticker]))).any():
            raise ValueError("critical: pre-inception price observation")
    aligned = values.reindex(calendar)
    report = []
    for code,count in (("absent_sessions",len(calendar.difference(index))),
                       ("missing_after_asset_entry",int((aligned.notna().cummax() & aligned.isna()).sum().sum()))):
        if count:
            report.append(Finding(severity="warning",code=code,count=count))
    early=int((~aligned.notna().cummax()).sum().sum())
    if early:
        report.append(Finding(severity="informational",code="cells_before_first_observed_quote",count=early))
    return aligned, tuple(report)


def eligible_mask(prices, universe, minimum, completeness, lookback=756):
    observed = prices[list(universe)].notna()
    adjacent = observed & observed.shift(fill_value=False)
    # Ignore early pre-inception slots in the quote-completeness denominator.
    since_entry = observed.cummax().rolling(lookback,min_periods=1).sum().replace(0,np.nan)
    ratio = observed.rolling(lookback,min_periods=1).sum()/since_entry
    return (adjacent.rolling(lookback,min_periods=1).sum() >= minimum) & (ratio >= completeness) & observed


def research_returns(prices, log=False):
    change = prices.div(prices.shift())
    return np.log(change) if log else change-1


class Partition(Frozen):
    label: Literal["training","validation","quarantined"]
    interval: Interval
    sessions: int
    observed_prices: int
    usable_adjacent_returns: int
    complete_primary_returns: int
    file_sha256: Digest


class Snapshot(Frozen):
    snapshot_id: Digest
    transformation: Literal["xnys-adjacent-v2"]
    calendar: Literal["XNYS"]
    calendar_version: str
    source_sha256: Digest
    plan: ResearchPlan
    plan_sha256: Digest
    git_revision: Revision
    retrieval_timestamp: AwareDatetime
    prepared_at: AwareDatetime
    asset_classes: tuple[tuple[str,str], ...]
    fund_inceptions: tuple[tuple[str,date], ...]
    partitions: tuple[Partition, ...]
    findings: tuple[Finding, ...]
    macro_policy: Literal["excluded_from_primary"]

    @model_validator(mode="after")
    def consistent(self):
        verify_identity(self,self.plan)
        identity = snapshot_identity(self.source_sha256,self.plan_sha256,self.calendar_version)
        if self.snapshot_id != identity:
            raise ValueError("snapshot ID does not match its versioned inputs")
        return self


def snapshot_identity(source_sha,plan_sha,calendar_version):
    return sha256(json.dumps([source_sha,plan_sha,TRANSFORM,CALENDAR,calendar_version]).encode()).hexdigest()


def verify_identity(manifest, plan):
    if manifest.plan_sha256 != plan.configuration_hash() or manifest.plan != plan:
        raise ValueError("snapshot does not match the pinned research plan")
    if manifest.source_sha256 != plan.dataset.sha256:
        raise ValueError("snapshot source does not match the pinned dataset")
    expected = {"training":plan.split.training,"validation":plan.split.validation,"quarantined":plan.split.locked}
    if len(manifest.partitions)!=3 or {p.label:p.interval for p in manifest.partitions} != expected:
        raise ValueError("snapshot partitions do not match the disjoint protocol")


def prepare(raw, source, retrieval_timestamp, plan, root:Path, git_revision):
    digest=dataset_digest(raw,source)
    if digest != plan.dataset.sha256:
        raise ValueError("price source differs from the frozen Phase 1 dataset")
    calendar_version=version("exchange-calendars")
    identity=snapshot_identity(digest,plan.configuration_hash(),calendar_version)
    root.mkdir(parents=True,exist_ok=True)
    destination=root/identity
    if destination.exists():
        raise FileExistsError("immutable snapshot already exists")
    calendar=sessions(plan.dataset.coverage.start, plan.dataset.coverage.end)
    prices, findings=align_prices(raw,calendar)
    # Quarantine counts depend only on date/quote availability, never returns.
    prices=prices.loc[plan.split.training.start:plan.split.locked.end]
    before_lock=prices.loc[:plan.split.validation.end]
    extreme=int((research_returns(before_lock).abs()>.5).sum().sum())
    if extreme:
        findings += (Finding(severity="warning",code="prelock_adjusted_return_over_50pct_review",count=extreme),)
    observed=prices.notna()
    usable=observed & observed.shift(fill_value=False)
    intervals=(("training",plan.split.training),("validation",plan.split.validation),("quarantined",plan.split.locked))
    with TemporaryDirectory(dir=root) as tmp:
        staging=Path(tmp)/identity
        staging.mkdir()
        quarantine=staging/"quarantine"
        quarantine.mkdir(mode=0o700)
        partitions=[]
        for label,interval in intervals:
            directory=quarantine if label=="quarantined" else staging
            subset=prices.loc[interval.start:interval.end]
            if not len(subset) or subset.index[0].date()!=interval.start or subset.index[-1].date()!=interval.end:
                raise ValueError(f"{label} endpoints are not scheduled sessions")
            file=directory/f"{label}.parquet"
            write_parquet(subset,file)
            if label=="quarantined":
                file.chmod(0o600)
            adj=usable.loc[interval.start:interval.end]
            partitions.append(Partition(label=label,interval=interval,sessions=len(subset),
                observed_prices=int(subset.count().sum()),usable_adjacent_returns=int(adj.sum().sum()),
                complete_primary_returns=int(adj[list(plan.universe.primary)].all(axis=1).sum()),file_sha256=file_sha(file)))
        if partitions[0].complete_primary_returns < plan.universe.min_complete_returns or (
                partitions[1].complete_primary_returns < plan.evaluation.minimum_paired_sessions):
            raise ValueError("preparation failed minimum structural training/validation coverage")
        manifest=Snapshot(snapshot_id=identity,transformation=TRANSFORM,calendar=CALENDAR,calendar_version=calendar_version,
            source_sha256=digest,plan=plan,plan_sha256=plan.configuration_hash(),git_revision=git_revision,
            retrieval_timestamp=retrieval_timestamp,prepared_at=datetime.now(timezone.utc),
            asset_classes=tuple((ticker,UNIVERSE[ticker][1]) for ticker in plan.universe.extended),
            fund_inceptions=tuple((ticker,INCEPTION[ticker]) for ticker in plan.universe.extended),
            partitions=partitions,findings=findings,macro_policy="excluded_from_primary")
        verify_identity(manifest,plan)
        (staging/"manifest.json").write_text(manifest.model_dump_json(indent=2)+"\n")
        staging.rename(destination)
    return destination,manifest


@dataclass(frozen=True)
class DecisionData:
    snapshot_id: str
    decision: date
    eligible_assets: tuple[str,...]
    prices: pd.DataFrame
    simple_returns: pd.DataFrame
    log_returns: pd.DataFrame
    hmm_features: pd.DataFrame
    split_id: str
    purpose: str


class ResearchReader:
    """Deliberately has no method that opens the quarantine path."""

    def __init__(self,path:Path,plan:ResearchPlan):
        self.path=path
        self.manifest=Snapshot.model_validate_json((path/"manifest.json").read_text())
        verify_identity(self.manifest,plan)
        if path.name!=self.manifest.snapshot_id:
            raise ValueError("snapshot directory does not match its identifier")
        self.plan=plan

    def _permitted_prefix(self, through, columns=None):
        if not self.plan.split.training.start <= through <= self.plan.split.validation.end:
            raise PermissionError("research development access stops at validation end")
        frames=[]
        for part in self.manifest.partitions:
            if part.label in {"training","validation"} and part.interval.start <= through:
                path=self.path/f"{part.label}.parquet"
                stamp,digest=content_identity(path)
                if digest!=part.file_sha256:
                    raise ValueError("research snapshot integrity mismatch")
                frame=pd.read_parquet(path, columns=columns, filters=[(part_index(path),"<=",pd.Timestamp(through))])
                if content_identity(path)[0]!=stamp:
                    raise ValueError("research snapshot changed while reading")
                frames.append(frame)
        return pd.concat(frames).loc[:through]

    def decision(self,*,as_of:date,split_id:str,configuration_hash:str,purpose:str,universe:Literal["primary","extended","equity_bond"]="primary",
                 window:int|None=None):
        self._authorize(split_id,configuration_hash,purpose)
        if universe not in {"primary","extended","equity_bond"} or (window is not None and window<1):
            raise ValueError("invalid universe or decision window")
        assets=("SPY","IEF") if universe=="equity_bond" else getattr(self.plan.universe,universe)
        columns=list(dict.fromkeys((*assets,*self.plan.universe.regime_features)))
        prices=self._permitted_prefix(as_of,columns)
        if not len(prices) or prices.index[-1].date()!=as_of:
            raise ValueError("decision must be an observed calendar session")
        mask=eligible_mask(prices,assets,self.plan.universe.min_complete_returns,self.plan.universe.min_predecision_completeness)
        eligible=tuple(t for t in assets if mask.iloc[-1][t])
        if universe in {"primary","equity_bond"} and eligible!=assets:
            eligible=()
        if eligible:
            joint_quotes = prices[list(eligible)].where(prices[list(eligible)].notna().all(axis=1), axis=0)
            common_mask = eligible_mask(joint_quotes, eligible, self.plan.universe.min_complete_returns,
                                        self.plan.universe.min_predecision_completeness)
            if not common_mask.iloc[-1].all():
                eligible=()
        def returns(log):
            matrix=get_frame((self.manifest.snapshot_id,"research-adjacent",as_of,assets,log),
                             lambda:research_returns(prices[list(assets)],log))
            return matrix.tail(window) if window else matrix
        return DecisionData(self.manifest.snapshot_id,as_of,eligible,prices[list(assets)].tail(window) if window else prices[list(assets)],
            returns(False),returns(True),build_features(prices),split_id,purpose)

    def validation_marks(self, *, through: date, split_id: str, configuration_hash: str, purpose: str):
        """Accounting only. Include the opening mark but no cross-boundary return."""
        self._authorize(split_id, configuration_hash, purpose)
        interval = self.plan.split.validation
        if not interval.start <= through <= interval.end:
            raise PermissionError("marks must stay inside validation")
        return self._permitted_prefix(through).loc[interval.start:through].copy()

    def validation_outcomes(self,*,fill:date,interval:Interval,split_id:str,configuration_hash:str,purpose:str):
        self._authorize(split_id,configuration_hash,purpose)
        if not (fill < interval.start and self.plan.split.validation.start <= interval.start
                <= interval.end <= self.plan.split.validation.end):
            raise PermissionError("outcomes must follow execution and stay in validation")
        prices=self._permitted_prefix(interval.end)
        if pd.Timestamp(fill) not in prices.index:
            raise ValueError("fill must be a calendar session")
        result=research_returns(prices).loc[interval.start:interval.end]
        result.attrs.update(snapshot_id=self.manifest.snapshot_id,split_id=split_id,
                            configuration_hash=configuration_hash,fill=fill.isoformat(),purpose=purpose)
        return result

    def _authorize(self, split_id, configuration_hash, purpose):
        if not purpose.strip():
            raise ValueError("record an access purpose")
        if split_id!=self.plan.split.id or configuration_hash!=self.manifest.plan_sha256:
            raise PermissionError("access requires matching split and protocol hash")


def part_index(path):
    import pyarrow.parquet as pq
    return pq.ParquetFile(path).schema_arrow.pandas_metadata["index_columns"][0]


def released_macro(series,as_of):
    """Filter explicitly vintage-tagged observations. Current FRED cache is ineligible."""
    if not {"reference_date","released_at","vintage_at"} <= set(series.columns):
        raise ValueError("macro predictor requires release and vintage timestamps")
    if pd.Timestamp(as_of).tzinfo is None:
        raise ValueError("decision timestamp must include timezone")
    if not all(isinstance(series[col].dtype,pd.DatetimeTZDtype) for col in ("released_at","vintage_at")):
        raise ValueError("release and vintage timestamps must include timezone")
    available=series[(series.released_at<=as_of)&(series.vintage_at<=as_of)]
    return available.sort_values("vintage_at").drop_duplicates("reference_date",keep="last")
