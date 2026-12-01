"""Bounded in-memory execution with honest cancellation and deadline semantics."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import BoundedSemaphore, RLock
from time import monotonic
from uuid import uuid4
from typing import Literal
import json
import logging

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .cache import Cache

log = logging.getLogger(__name__)


def now():
    return datetime.now(timezone.utc)


class Context(BaseModel):
    model_config = ConfigDict(extra="forbid")
    experiment_id: str | None = Field(None, max_length=100)
    agent_id: str | None = Field(None, max_length=100)
    agent_role: str | None = Field(None, max_length=100)
    parent_message_id: str | None = Field(None, max_length=100)
    tool_call_id: str | None = Field(None, max_length=100)
    correlation_id: str | None = Field(None, max_length=100)
    attempt: int = Field(1, ge=1, le=1000)
    requested_at: datetime | None = None


class JobInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: str = Field(max_length=64)
    configuration: dict
    context: Context = Field(default_factory=Context)


class JobStatus(BaseModel):
    id: str
    operation: str
    configuration: dict
    context: Context
    status: Literal["queued","running","completed","failed","cancelled"]
    submitted_at: datetime
    queued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    execution_ms: float | None
    queue_ms: float | None
    cache_status: Literal["hit","miss","shared"] | None
    parent_request_id: str
    error: dict | None
    result_reference: str | None
    dataset_id: str | None
    model_version: str
    cancel_requested: bool
    deadline_exceeded: bool


class Jobs:
    def __init__(self, workers, queue, max_bytes, timeout, retention, identity):
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="quant-job")
        self.admission = BoundedSemaphore(workers+queue)
        self.cache = Cache(max_bytes)
        self.timeout = timeout
        self.retention = retention
        self.identity = identity
        self.records = {}
        self.events = deque(maxlen=128)
        self.lock = RLock()
        self.max_history = 96
        self.max_result_bytes = 1_000_000

    def cleanup(self):
        finished = [(ident, row) for ident,row in self.records.items() if row.get("finished_clock") is not None]
        for ident, row in finished:
            if monotonic()-row["finished_clock"] > self.retention or len(self.records) >= self.max_history:
                del self.records[ident]

    def trace(self, event):
        with self.lock:
            self.events.append(event)

    def submit(self, tool, body, context, parent):
        identity = self.identity()
        with self.lock:
            self.cleanup()
            if not self.admission.acquire(blocking=False):
                raise HTTPException(503, detail={"code":"ANALYTICS_CAPACITY","message":"Job queue is full; retry later."})
            ident = uuid4().hex
            row = dict(id=ident,operation=tool.ident,configuration=body.model_dump(mode="json"),status="queued",
                       submitted_at=now(),queued_at=now(),started_at=None,completed_at=None,
                       execution_ms=None,queue_ms=None,cache_status=None, parent_request_id=parent,
                       context=context.model_dump(mode="json"),error=None,result_reference=None,dataset_id=None,
                       model_version="phase9-tools-v1",cancel_requested=False,deadline_exceeded=False)
            self.records[ident] = row
            row["queued_clock"] = monotonic()
            row["dataset_identity"] = identity
            row["future"] = self.pool.submit(self.execute, row, tool, body)
            return self.view(row)

    def execute(self, row, tool, body):
        start = monotonic()
        status, data, error = "failed", None, None
        try:
            with self.lock:
                row.update(status="running",started_at=now(),queue_ms=(start-row["queued_clock"])*1000)
                row["started_clock"] = start
            identity = row["dataset_identity"]
            key = (row["model_version"], identity, tool.ident, body.model_dump_json())
            def calculate():
                if identity != self.identity():
                    raise HTTPException(409, detail={"code":"DATASET_CHANGED","message":"Dataset changed after submission; resubmit."})
                result = tool.route.response_model.model_validate(tool.route.endpoint(body)).model_dump_json(by_alias=True)
                if identity != self.identity():
                    raise HTTPException(409, detail={"code":"DATASET_CHANGED","message":"Dataset changed during execution; resubmit."})
                if len(result.encode()) > self.max_result_bytes:
                    raise HTTPException(413, detail={"code":"RESULT_TOO_LARGE","message":"Result exceeds the in-memory job limit."})
                return result
            if start-row["queued_clock"] >= self.timeout:
                raise HTTPException(408, detail={"code":"JOB_TIMEOUT","message":"Job expired while queued."})
            if identity != self.identity():
                raise HTTPException(409, detail={"code":"DATASET_CHANGED","message":"Dataset changed after submission; resubmit."})
            data, cache_status = self.cache.get(key, calculate, lambda value:len(value.encode()))
            if identity != self.identity():
                raise HTTPException(409, detail={"code":"DATASET_CHANGED","message":"Dataset changed during execution; resubmit."})
            result = json.loads(data)
            meta = result.get("metadata", result)
            with self.lock:
                row.update(cache_status=cache_status,dataset_id=meta.get("dataset_id"))
            status = "completed"
        except HTTPException as failure:
            detail = failure.detail if isinstance(failure.detail,dict) else {"message":str(failure.detail)}
            error = {"code":detail.get("code","CALCULATION_FAILED"),"message":detail.get("message","Calculation failed.")}
        except Exception:
            log.exception("Quantitative job failed id=%s operation=%s",row["id"],tool.ident)
            error = {"code":"CALCULATION_FAILED","message":"The calculation failed unexpectedly."}
        finally:
            with self.lock:
                if row["cancel_requested"]:
                    status,error = "cancelled",None
                elif monotonic()-row["queued_clock"] > self.timeout:
                    status,error = "failed",{"code":"JOB_TIMEOUT","message":"Deadline exceeded; calculation has stopped and result was discarded."}
                    row["deadline_exceeded"] = True
                self.finish(row,status,error,data if status == "completed" else None,start)

    def finish(self,row,status,error,data,start=None):
        row.update(status=status,error=error,result=data,completed_at=now(),finished_clock=monotonic())
        if start is not None:
            row["execution_ms"] = (monotonic()-start)*1000
        if data is not None:
            row["result_reference"] = f"/api/jobs/{row['id']}/result"
        self.trace({"kind":"job",**{key:row[key] for key in ("id","operation","parent_request_id","status","submitted_at",
                   "queued_at","started_at","completed_at","execution_ms","queue_ms","cache_status","dataset_id","model_version")},
                   "error_category":error["code"] if error else None})
        self.admission.release()

    def view(self,row):
        visible = {k:v for k,v in row.items() if k not in {"queued_clock","started_clock","finished_clock","future","result","dataset_identity"}}
        if row["status"] in {"queued","running"}:
            visible["deadline_exceeded"] = monotonic()-row["queued_clock"] >= self.timeout
        return visible

    def lookup(self,ident):
        self.cleanup()
        row = self.records.get(ident)
        if not row:
            raise HTTPException(404,detail={"code":"JOB_NOT_FOUND","message":"Job does not exist or has expired."})
        return row

    def cancel(self,ident):
        with self.lock:
            row = self.lookup(ident)
            if row["status"] == "queued" and row["future"].cancel():
                self.finish(row,"cancelled",None,None)
            elif row["status"] in {"running","queued"}:
                row["cancel_requested"] = True
            return self.view(row)
