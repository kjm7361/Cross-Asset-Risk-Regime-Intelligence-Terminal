from threading import BoundedSemaphore
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError

from ..config import settings
from ..regimes import HMM_CACHE
from ..data_engine import FINGERPRINT_CACHE, PRICE_CACHE, dataset_identity
from .matrices import MATRIX_CACHE
from .jobs import JobInput, JobStatus, Jobs, now
from .registry import registry


def install(app):
    jobs = Jobs(settings.analytics_workers,settings.analytics_queue,settings.analytics_cache_bytes,
                settings.analytics_timeout_seconds,settings.analytics_retention_seconds,lambda:dataset_identity(settings.data_dir))
    tools = registry(app)
    families = {"dashboard","risk","regimes","regime-risk","dependencies","portfolio","simulation","stress"}
    slots = BoundedSemaphore(settings.analytics_sync_slots)

    @app.middleware("http")
    async def trace_request(request:Request, call_next):
        request.state.request_id = uuid4().hex
        started, timestamp = monotonic(), now()
        parts = request.url.path.split("/")
        limited = (len(parts)>2 and parts[1]=="api" and parts[2] in families
                   and parts[2:4]!=["stress","saved"] and request.method in {"GET","POST"})
        acquired = not limited or slots.acquire(blocking=False)
        response = None
        try:
            if acquired:
                response = await call_next(request)
            else:
                response = JSONResponse(status_code=503, headers={"Retry-After":"1"},
                    content={"detail":{"code":"ANALYTICS_CAPACITY","message":"Analytical capacity is busy; retry later."}})
            response.headers["X-Request-ID"] = request.state.request_id
            return response
        finally:
            if limited and acquired:
                slots.release()
            path = getattr(request.scope.get("route"),"path",None)
            jobs.trace(dict(kind="request",id=request.state.request_id,operation=path or "unmatched",
                            received_at=timestamp,response_at=now(),execution_ms=(monotonic()-started)*1000,
                            status=response.status_code if response else 500,
                            error_category=None if response and response.status_code<400 else
                            ("ANALYTICS_CAPACITY" if not acquired else "HTTP_ERROR")))

    @app.get("/api/tools")
    def describe_tools():
        return [tool.describe() for tool in tools.values()]

    @app.post("/api/jobs",status_code=202,response_model=JobStatus)
    def submit(body:JobInput,request:Request):
        tool = tools.get(body.operation)
        if tool is None:
            raise HTTPException(422,detail={"code":"UNKNOWN_TOOL","message":"Unknown quantitative operation."})
        try:
            validated = tool.input_type.model_validate(body.configuration)
        except ValidationError as failure:
            raise HTTPException(422,detail={"code":"INVALID_TOOL_INPUT","message":"Tool input failed validation.",
                "fields":[{"location":error["loc"],"message":error["msg"]} for error in failure.errors()]}) from failure
        return jobs.submit(tool,validated,body.context,request.state.request_id)

    @app.get("/api/jobs",response_model=list[JobStatus])
    def history(limit:int=Query(20,ge=1,le=50)):
        with jobs.lock:
            jobs.cleanup()
            return [jobs.view(row) for row in list(jobs.records.values())[-limit:][::-1]]

    @app.get("/api/jobs/{ident}",response_model=JobStatus)
    def get_status(ident:str):
        with jobs.lock:
            return jobs.view(jobs.lookup(ident))

    @app.get("/api/jobs/{ident}/result")
    def result(ident:str):
        with jobs.lock:
            row = jobs.lookup(ident)
            if row["status"] != "completed":
                raise HTTPException(409,detail={"code":"JOB_RESULT_UNAVAILABLE","message":"Job has no completed result.",
                                               "status":row["status"],"error":row["error"]})
            return Response(row["result"],media_type="application/json")

    @app.post("/api/jobs/{ident}/cancel",response_model=JobStatus)
    def cancel(ident:str):
        return jobs.cancel(ident)

    @app.get("/api/execution/diagnostics")
    def diagnostics():
        with jobs.lock:
            return {"storage":"in-memory per process","cache":jobs.cache.metrics(),"prices":PRICE_CACHE.metrics(),"hmm":HMM_CACHE.metrics(),"matrices":MATRIX_CACHE.metrics(),
                    "events":list(jobs.events)}

    @app.delete("/api/execution/cache")
    def clear_cache():
        jobs.cache.clear()
        PRICE_CACHE.clear()
        FINGERPRINT_CACHE.clear()
        HMM_CACHE.clear()
        MATRIX_CACHE.clear()
        return {"status":"cleared"}
