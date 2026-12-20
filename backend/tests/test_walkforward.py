from datetime import date

import numpy as np
import pandas as pd
import pytest

from app.research.walkforward import (Config, EqualWeight, FixedWeight, Model, Result, State,
                                      Target, _replay, mark, trade, validate)
from test_research_dataset import prices, frozen


def cash():
    return State(nav=100, cash=100, shares={}, weights={}, values={})


def test_single_asset_compounding():
    state, opening = trade(cash(), {"A":1}, {"A":10})
    assert opening == 1
    for price, expected in [(11,110), (8.8,88), (13.2,132)]:
        state = mark(state, {"A":price}, date(2018,1,2))
        assert state.nav == pytest.approx(expected)


def test_two_asset_drift_and_rebalance():
    state, _ = trade(cash(), {"A":.6,"B":.4}, {"A":10,"B":20})
    state = mark(state, {"A":12,"B":18}, date(2018,1,3))
    assert state.nav == 108
    assert state.weights == pytest.approx({"A":2/3,"B":1/3})
    new, turnover = trade(state, {"A":.5,"B":.5}, {"A":12,"B":18})
    assert turnover == pytest.approx(1/6)
    assert new.values == {"A":54,"B":54}


@pytest.fixture
def reader(prices, tmp_path):
    return frozen(prices, tmp_path)[2]


def replay(reader, end="2018-02-05", strategy=None, **kwargs):
    return _replay(reader, Config(through=date.fromisoformat(end), **kwargs), strategy or EqualWeight())


def test_opening_boundary_and_terminal(reader, tmp_path):
    result = replay(reader, "2018-02-01")
    opening, last = result.executions
    assert opening.signal == date(2017,12,29)
    assert opening.actual == date(2018,1,2)
    assert opening.first_outcome == date(2018,1,3)
    assert opening.pretrade == {"CASH":1}
    assert opening.turnover == pytest.approx(1)
    assert result.marks[0].gross_return is None
    assert last.status == "terminal" and last.actual is None
    assert all(m.net_return is None for m in result.marks)
    assert Result.model_validate_json(result.save(tmp_path).read_bytes()) == result


def test_fill_return_and_next_return(prices, tmp_path):
    panel = prices.copy()
    panel.loc["2018-01-02":"2018-02-05"] = 100.
    panel.loc["2018-02-01": "2018-02-05","SPY"] = [210,231,231]
    reader = frozen(panel,tmp_path)[2]
    result = replay(reader)
    fill, after = result.marks[-3:-1]
    assert fill.gross_return == pytest.approx(.1)
    assert result.executions[1].pretrade["SPY"] == pytest.approx(2.1/12.1)
    assert after.gross_return == pytest.approx(.1/11)


@pytest.mark.parametrize("cancel",[False,True])
def test_delay_or_cancel(prices,tmp_path,cancel):
    panel = prices.copy()
    panel.loc["2018-01-02": "2018-01-30" if cancel else "2018-01-02","SPY"] = np.nan
    result = replay(frozen(panel,tmp_path)[2])
    order = result.executions[0]
    assert order.delayed[0] == date(2018,1,2)
    assert order.status == ("cancelled" if cancel else "filled")
    assert order.actual == (None if cancel else date(2018,1,3))


def test_missing_mark_reconciliation(prices,tmp_path):
    panel = prices.copy()
    panel.loc["2018-01-03","IEF"] = np.nan
    result = replay(frozen(panel,tmp_path)[2],"2018-01-05")
    first, missing, resumed, last = result.marks
    assert missing.state is None and missing.missing == ("IEF",)
    assert resumed.gross_return is None and not resumed.eligible_for_inference
    assert resumed.gap_return == pytest.approx(resumed.state.nav / first.state.nav - 1)
    assert last.eligible_for_inference and result.coverage == pytest.approx(1/3)


@pytest.mark.parametrize("mode",["rolling","expanding"])
def test_exact_decision_window(reader,prices,mode):
    class Probe(EqualWeight):
        def decide(self, context):
            prefix = prices.loc["2007-04-11":str(context.close.date()),list(context.assets)]
            expected = prefix.pct_change(fill_method=None).iloc[1:]
            if mode == "rolling":
                expected = expected.tail(252)
            pd.testing.assert_frame_equal(context.returns, expected, check_freq=False)
            context.returns.iloc[:] = 999
            return super().decide(context)
    model = Model(covariance_estimator="sample",estimation_window=mode)
    result = replay(reader,strategy=Probe(),model=model)
    assert all(d.target for d in result.decisions)


def test_frozen_refit_and_future_mutation(prices,tmp_path):
    model = Model(covariance_estimator="sample",refit="quarterly")
    class CovarianceProbe(EqualWeight):
        def decide(self, context):
            assert context.fit.end < context.returns.index[0].date()
            assert context.filtered.index.equals(context.returns.index)
            assert np.isclose(sum(context.predicted),1)
            return Target(weights=dict.fromkeys(context.assets,1/len(context.assets)),
                          objective=float(context.returns.cov().to_numpy().trace()))
    def simulate(panel):
        return replay(frozen(panel,tmp_path)[2],"2018-04-04",CovarianceProbe(),model=model,hmm=True)
    a = simulate(prices)
    changed = prices.copy()
    changed.loc["2018-02-01":,"SPY"] *= 2
    changed.loc["2018-02-02","QQQ"] = np.nan
    b = simulate(changed)
    assert len(a.fits) == 2 and a.fits[0] == b.fits[0]
    assert a.decisions[:2] == b.decisions[:2]
    assert all(d.target and d.fit_id == a.fits[0].identifier for d in a.decisions[:3])
    assert a.executions[1].target == b.executions[1].target
    assert a.executions[1].pretrade != b.executions[1].pretrade


def test_replay_fixed_and_quarantine(reader):
    weights = dict.fromkeys(reader.plan.universe.primary,1/11)
    a,b = [replay(reader,strategy=FixedWeight(weights)) for _ in range(2)]
    assert a.decisions == b.decisions and a.executions == b.executions
    assert a.configuration_hash == b.configuration_hash
    with pytest.raises(PermissionError):
        replay(reader,"2022-01-03")
    with pytest.raises(ValueError):
        Config(partition="quarantined")


@pytest.mark.parametrize("weights",[{"B":.5,"A":.5},{"A":-.1,"B":1.1},{"A":.4,"B":.5},
                                    {"A":float("nan"),"B":.5},{"A":.8,"B":.2}])
def test_invalid_target(weights):
    with pytest.raises(ValueError):
        validate(Target(weights=weights),("A","B"),.7)


def test_quarterly_extended_and_skipped_decision(reader):
    model = Model(covariance_estimator="sample", rebalance="quarterly")
    result = replay(reader,"2018-04-04",model=model,universe="extended")
    assert [d.close.date() for d in result.decisions] == [date(2017,12,29),date(2018,3,29)]
    assert len(result.decisions[0].added) == 16
    skipped = replay(reader,minimum=500)
    assert all(d.failure and d.target is None for d in skipped.decisions)
    assert not skipped.executions and skipped.coverage == 0


def test_validation_marks_reject_quarantine(reader):
    with pytest.raises(PermissionError):
        reader.validation_marks(through=date(2022,1,3),split_id=reader.plan.split.id,
            configuration_hash=reader.plan.configuration_hash(),purpose="test")


def test_bounded_reference_job(reader,monkeypatch):
    from app.research import replay_jobs, walkforward
    monkeypatch.setattr(replay_jobs,"frozen_reader",lambda:reader)
    monkeypatch.setattr(walkforward,"frozen_reader",lambda:reader)
    jobs = replay_jobs.ReplayJobs()
    try:
        with pytest.raises(ValueError):
            replay_jobs.Request(strategy="R3")
        with pytest.raises(PermissionError):
            jobs.enqueue(replay_jobs.Request(config=Config(through=date(2022,1,3))))
        request = replay_jobs.Request(config=Config(through=date(2018,1,5)))
        ident = jobs.enqueue(request)["id"]
        jobs.lookup(ident)["future"].result(timeout=10)
        assert jobs.result(ident).experiment == request.experiment
    finally:
        jobs.pool.shutdown()
