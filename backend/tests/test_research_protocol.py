"""Configuration-only checks. No prices, outcomes or strategy runners are read."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from random import Random
from uuid import uuid4

from pydantic import ValidationError
import pytest

from app.research.policy import ExperimentLedger, load_plan, validate_scope
from app.research.schemas import ExperimentRecord, ResearchPlan, RunRequest

CONFIG = Path(__file__).resolve().parents[2] / "research/configs/m4-phase1-design-v1.json"


@pytest.fixture
def plan():
    return load_plan(CONFIG)


def request_fields(plan, **changes):
    return {
        "experiment_id": uuid4(),
        "mode": "validation",
        "configuration_hash": plan.configuration_hash(),
        "dataset_sha256": plan.dataset.sha256,
        "split_id": plan.split.id,
        "decision": "2021-11-30",
        "last_fit_observation": "2021-11-30",
        "last_feature_observation": "2021-11-30",
        "fill": "2021-12-01",
        "outcome": {"start":"2021-12-02","end":"2021-12-31"},
        **changes,
    }


def test_template_has_all_strategies_and_partition_order(plan):
    assert len(plan.dataset.assets) == len(plan.universe.extended) == 16
    assert len(plan.universe.primary) == 11
    assert plan.split.training.end < plan.split.validation.start
    assert plan.split.validation.end < plan.split.locked.start
    assert plan.split.locked_history_previously_visible
    assert (plan.primary_strategy,plan.comparator)==("R3","E")
    validate_scope(plan,RunRequest.model_validate(request_fields(plan)))
    daily_outcome={"start":"2021-12-02","end":"2021-12-02"}
    validate_scope(plan,RunRequest.model_validate(request_fields(plan,outcome=daily_outcome)))


@pytest.mark.parametrize("keys,value", [
    (("split","validation","start"),"2017-12-29"),
    (("split","locked","start"),"2021-12-31"),
    (("split","training","end"),"2007-04-10"),
    (("split","locked","end"),"2027-01-01"),
    (("dataset","dataset_id"),"ds_000000000000"),
    (("universe","primary"),["SPY","SPY"]),
    (("universe","extended"),["SPY","MISSING"]),
    (("strategies",),["A","E"]),
    (("primary_strategy",),"R5"),
    (("comparator",),"A"),
    (("search","states"),[1,2]),
    (("search","candidate_limit"),100),
    (("search","state_ess"),[600]),
    (("constraints","max_weight"),.03),
    (("execution","cost_bps_per_half_l1"),-1),
    (("execution","sensitivity_bps_per_half_l1"),[5,25]),
    (("evaluation","sensitivity_blocks"),[21,21]),
    (("revision",),2),
])
def test_incoherent_plan_is_rejected(plan,keys,value):
    data=deepcopy(plan.model_dump(mode="json"))
    target=data
    for key in keys[:-1]:
        target=target[key]
    target[keys[-1]]=value
    with pytest.raises(ValidationError):
        ResearchPlan.model_validate(data)


def test_hash_order_invariance_and_reproducible_seed(plan):
    raw=plan.model_dump(mode="json")
    canonical=ResearchPlan.model_validate_json(json.dumps(raw,sort_keys=True,indent=3))
    assert plan.configuration_hash()==canonical.configuration_hash()
    assert Random(plan.bootstrap_seed).sample(range(100),10)==Random(canonical.bootstrap_seed).sample(range(100),10)
    raw["bootstrap_seed"]+=1
    changed=ResearchPlan.model_validate(raw)
    assert plan.configuration_hash()!=changed.configuration_hash()
    with pytest.raises(ValidationError):
        plan.revision=4


@pytest.mark.parametrize("changes",[
    {"last_fit_observation":"2021-12-01"},
    {"last_fit_observation":"2007-04-10"},
    {"decision":"2021-12-02"},
    {"last_feature_observation":"2021-12-01"},
    {"fill":"2021-11-30"},
    {"fill":"2021-12-02"},
    {"outcome":{"start":"2021-12-02","end":"2022-01-03"}},
    {"configuration_hash":"a"*64},
    {"dataset_sha256":"a"*64},
    {"split_id":"different-split"},
])
def test_future_dates_and_mismatched_provenance_are_rejected(plan,changes):
    with pytest.raises(ValueError):
        validate_scope(plan,RunRequest.model_validate(request_fields(plan,**changes)))


def test_final_test_denied_and_approval_cannot_be_self_supplied(plan):
    fields=request_fields(plan,mode="final_test",outcome={"start":"2022-01-03","end":"2022-02-01"})
    with pytest.raises(PermissionError):
        validate_scope(plan,RunRequest.model_validate(fields))
    with pytest.raises(ValidationError):
        RunRequest.model_validate({**fields,"approval_id":str(uuid4())})


def test_unique_experiment_records_are_serializable_and_bound_to_request(plan):
    request=RunRequest.model_validate(request_fields(plan))
    record=ExperimentRecord(experiment_id=request.experiment_id,hypothesis_id="H1",strategy_id="R3",
                            mode="validation",dataset_id=plan.dataset.dataset_id,dataset_sha256=request.dataset_sha256,
                            split_id=request.split_id,configuration_hash=request.configuration_hash,git_revision="a"*40,
                            model=plan.model,seed=plan.hmm_seed,recorded_at=datetime.now(timezone.utc),
                            software=[{"name":"python","version":"3.12"}],metrics=[{"name":"net_sharpe","value":None,"unit":"ratio"}])
    assert ExperimentRecord.model_validate_json(record.model_dump_json())==record
    ledger=ExperimentLedger(plan)
    ledger.record(request,record)
    assert ledger.snapshot()==(record,)
    with pytest.raises(ValueError,match="already recorded"):
        ledger.record(request,record)
    with pytest.raises(ValueError,match="does not match"):
        ledger.record(RunRequest.model_validate(request_fields(plan)),record)
