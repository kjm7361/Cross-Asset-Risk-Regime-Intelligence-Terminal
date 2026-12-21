"""Typed validation jobs only. Input never includes a path, price tape or executable."""
from fastapi import APIRouter, HTTPException, Request as HTTPRequest
from pydantic import model_validator

from ..execution.jobs import JobStatus
from .benchmarks import Code, Definition, REGISTRY, validate_config
from .costs import RATES, Proportional
from .conditional import REGIMES, RegimeCode
from .replay_jobs import ReplayJobs, Request
from .walkforward import Result, ROOT
from .policy import load_plan

router = APIRouter(prefix="/api/benchmarks", tags=["Validation benchmarks"])
jobs = ReplayJobs()


class Submission(Request):
    strategy: Code | RegimeCode

    @model_validator(mode="after")
    def authorized(self):
        plan = load_plan(ROOT/"research/configs/m4-phase1-design-v1.json")
        validate_config(self.strategy, self.config, plan)
        return self


@router.get("/costs")
def costs() -> list[Proportional]:
    return [Proportional(bps=k) for k in RATES]


@router.get("")
def definitions() -> list[Definition]:
    return list(REGISTRY.values())


@router.get("/regimes")
def regime_definitions() -> list[Definition]:
    return list(REGIMES.values())


@router.post("/validate")
def check(body: Submission) -> Submission:
    return body


def status(row):
    if row["result_reference"]:
        row["result_reference"] = f"/api/benchmarks/jobs/{row['id']}/result"
    return JobStatus.model_validate(row)


@router.post("/jobs", status_code=202)
def submit(body: Submission, request: HTTPRequest) -> JobStatus:
    try:
        return status(jobs.enqueue(body, getattr(request.state, "request_id", str(body.experiment))))
    except (OSError, ValueError) as exc:
        raise HTTPException(503, detail="Verified validation snapshot unavailable") from exc


@router.get("/jobs/{ident}")
def lookup(ident: str) -> JobStatus:
    with jobs.lock:
        return status(jobs.view(jobs.lookup(ident)))


@router.delete("/jobs/{ident}")
def cancel(ident: str) -> JobStatus:
    return status(jobs.cancel(ident))


@router.get("/jobs/{ident}/result")
def result(ident: str) -> Result:
    try:
        return jobs.result(ident)
    except ValueError as exc:
        raise HTTPException(409, detail=str(exc)) from exc
