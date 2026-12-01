"""Design-time guards for proposed research. No runner, loader or authorization route."""
from pathlib import Path
from threading import Lock

from .schemas import ExperimentRecord, ResearchPlan, RunRequest


def load_plan(path: Path) -> ResearchPlan:
    return ResearchPlan.model_validate_json(path.read_text(encoding="utf-8"))


def validate_scope(plan: ResearchPlan, request: RunRequest) -> None:
    """Validate dates and recorded inputs for a future validation run."""
    if request.mode == "final_test":
        raise PermissionError("Phase 1 does not authorize final-test execution")
    if (request.configuration_hash != plan.configuration_hash() or request.dataset_sha256 != plan.dataset.sha256
            or request.split_id != plan.split.id):
        raise ValueError("request does not match the pinned protocol, data and split")
    if not (plan.split.training.start <= request.last_fit_observation <= request.last_feature_observation
            <= request.decision < request.fill < request.outcome.start):
        raise ValueError("fit and feature observations must precede the decision, delayed fill and outcomes")
    if not plan.split.validation.start <= request.outcome.start <= request.outcome.end <= plan.split.validation.end:
        raise ValueError("validation outcomes must stay inside the validation partition")


class ExperimentLedger:
    """In-memory uniqueness guard for validated metadata. Durable storage is future work."""

    def __init__(self, plan: ResearchPlan):
        self.plan = plan
        self._records: dict = {}
        self._lock = Lock()

    def record(self, request: RunRequest, record: ExperimentRecord) -> None:
        validate_scope(self.plan, request)
        if (request.experiment_id != record.experiment_id or request.mode != record.mode
                or request.configuration_hash != record.configuration_hash or request.dataset_sha256 != record.dataset_sha256
                or request.split_id != record.split_id or record.dataset_id != self.plan.dataset.dataset_id
                or record.approval_id is not None):
            raise ValueError("audit record does not match the authorized validation request")
        with self._lock:
            if record.experiment_id in self._records:
                raise ValueError("experiment identifier already recorded")
            self._records[record.experiment_id] = record

    def snapshot(self) -> tuple[ExperimentRecord, ...]:
        with self._lock:
            return tuple(self._records.values())
