"""Only the registered validation experiment is callable."""
from threading import local
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request

from ..execution.jobs import Jobs, JobStatus, Context
from .evaluation import evaluate, Evaluation, MONTHLY, SOURCE, LABEL
from .schemas import Frozen
from .walkforward import ROOT, frozen_reader

router = APIRouter(prefix="/api/statistics",tags=["Validation statistics"])
worker = local()


class Submission(Frozen):
    partition: Literal["validation"] = "validation"


class Progress(JobStatus):
    stage: str
    label: str = LABEL


def identity():
    reader = frozen_reader()
    paths = [reader.path/f"{part}.parquet" for part in ("training","validation")]
    paths.extend(ROOT/"data/research/results/phase6"/f"{uid}.json" for uid,_ in MONTHLY.values())
    return (SOURCE,reader.manifest.snapshot_id,reader.manifest.plan_sha256,
            *(p.stat().st_mtime_ns for p in paths))


class StatisticsJobs(Jobs):
    def execute(self,row,tool,body):
        worker.row = row
        try:
            super().execute(row,tool,body)
        finally:
            del worker.row


jobs = StatisticsJobs(1,2,16_000_000,180,900,identity)
jobs.max_result_bytes = 16_000_000
jobs.max_history = 8


def checkpoint(stage=None):
    row = worker.row
    with jobs.lock:
        if row["cancel_requested"] or monotonic()-row["queued_clock"]>jobs.timeout:
            raise HTTPException(408,detail="Statistical evaluation stopped")
        if stage:
            row["stage"] = stage


class Route:
    response_model = Evaluation

    @staticmethod
    def endpoint(body):
        return evaluate(check=checkpoint,progress=checkpoint)


class Tool:
    route = Route
    ident = "research.statistics.validation"


def status(row):
    if row["result_reference"]:
        row["result_reference"] = f"/api/statistics/jobs/{row['id']}/result"
    row.setdefault("stage",row["status"])
    if row["status"]!="running":
        row["stage"] = row["status"]
    return Progress.model_validate(row)


@router.post("/jobs",status_code=202)
def submit(body:Submission,request:Request) -> Progress:
    try:
        parent = getattr(request.state,"request_id",str(uuid4()))
        return status(jobs.submit(Tool,body,Context(),parent))
    except (OSError,ValueError) as exc:
        raise HTTPException(503,detail="Verified Phase 6 inputs unavailable") from exc


@router.get("/jobs/{ident}")
def lookup(ident:str) -> Progress:
    with jobs.lock:
        return status(jobs.view(jobs.lookup(ident)))


@router.delete("/jobs/{ident}")
def cancel(ident:str) -> Progress:
    return status(jobs.cancel(ident))


@router.get("/jobs/{ident}/result")
def result(ident:str) -> Evaluation:
    with jobs.lock:
        row = jobs.lookup(ident)
        if row["status"]!="completed":
            raise HTTPException(409,detail=row["status"])
        payload = row["result"]
    return Evaluation.model_validate_json(payload)
