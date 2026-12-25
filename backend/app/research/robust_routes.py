"""Restricted complete-matrix jobs using the statistical worker framework."""
from uuid import uuid4
from time import monotonic

from fastapi import APIRouter, Request, HTTPException

from .statistical_routes import StatisticsJobs, Submission, Progress, worker, Context, identity
from .robustness import Report, evaluate
from .robust_paths import ENGINE, PRIOR, PIN, ROOT
from .selection import generate, PAIRS, LABEL, Candidate
from .policy import load_plan
from .schemas import Frozen

router = APIRouter(prefix="/api/robustness",tags=["Validation robustness"])
jobs = StatisticsJobs(1,2,16_000_000,480,900,
    lambda:(ENGINE,PIN,PRIOR.stat().st_mtime_ns,identity()))
jobs.max_history = 6
jobs.max_result_bytes = 16_000_000


class Registry(Frozen):
    label: str = LABEL
    comparisons: dict[str,tuple[str,str]]
    candidates: list[Candidate]


@router.get("")
def registry() -> Registry:
    plan = load_plan(ROOT/"research/configs/m4-phase1-design-v1.json")
    return Registry(comparisons=PAIRS,candidates=generate(plan)[0])


@router.post("/validate")
def validate(body:Submission) -> Registry:
    return registry()


def check(stage=None):
    row = worker.row
    with jobs.lock:
        if row["cancel_requested"] or monotonic()-row["queued_clock"]>jobs.timeout:
            raise HTTPException(408,detail="Robustness evaluation stopped")
        if stage:
            row["stage"] = stage


class Route:
    response_model = Report

    @staticmethod
    def endpoint(body):
        return evaluate(check,check)


class Tool:
    route = Route
    ident = "research.robustness.validation"


def status(row):
    if row["result_reference"]:
        row["result_reference"] = f"/api/robustness/jobs/{row['id']}/result"
    row["label"] = LABEL
    row["stage"] = row.get("stage","inputs") if row["status"]=="running" else row["status"]
    return Progress.model_validate(row)


@router.post("/jobs",status_code=202)
def submit(body:Submission,request:Request) -> Progress:
    try:
        parent = getattr(request.state,"request_id",str(uuid4()))
        return status(jobs.submit(Tool,body,Context(),parent))
    except (OSError,ValueError) as exc:
        raise HTTPException(503,detail="Verified Phase 7 inputs unavailable") from exc


@router.get("/jobs/{ident}")
def lookup(ident:str) -> Progress:
    with jobs.lock:
        return status(jobs.view(jobs.lookup(ident)))


@router.delete("/jobs/{ident}")
def cancel(ident:str) -> Progress:
    return status(jobs.cancel(ident))


@router.get("/jobs/{ident}/result")
def result(ident:str) -> Report:
    with jobs.lock:
        row = jobs.lookup(ident)
        if row["status"]!="completed":
            raise HTTPException(409,detail=row["status"])
        payload = row["result"]
    return Report.model_validate_json(payload)
