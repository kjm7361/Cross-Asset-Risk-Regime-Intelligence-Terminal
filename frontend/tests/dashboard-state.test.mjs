import assert from "node:assert/strict";
import test from "node:test";
import {currentResult,dashboardInputs,initialConfig,inputKey,matchingTailInputs,optimizationInput,researchCsv,validateConfig} from "../lib/dashboard-state.ts";

test("all portfolio engines receive exact optimizer weights and the common cutoff",()=>{
  const weights={SPY:.1234567890123456,IEF:.8765432109876544};
  const config={...initialConfig,source:"laboratory",weights,asOf:"2022-03-02"};
  assert.equal(validateConfig(config),null);
  const inputs=dashboardInputs(config,weights);
  for(const input of [inputs.risk,inputs.history,inputs.backtest,inputs.regimeRisk,inputs.simulation,inputs.switching,inputs.stress.portfolio])
    assert.deepEqual(input.weights,weights);
  for(const input of [inputs.risk,inputs.history,inputs.regimeRisk,inputs.simulation,inputs.stress.calibration,optimizationInput(config)])
    assert.equal(input.as_of,config.asOf);
});

test("notional, confidence and lookback invalidate only relevant results",()=>{
  const original=dashboardInputs(initialConfig,initialConfig.weights);
  const changed=dashboardInputs({...initialConfig,notional:2e6,confidence:.99,window:126},initialConfig.weights);
  assert.equal(changed.risk.notional,2e6);
  assert.equal(changed.backtest.confidence,.99);
  assert.equal(changed.dependencies.estimation_window,126);
  const notionalOnly=dashboardInputs({...initialConfig,notional:2e6},initialConfig.weights);
  for(const name of ["history","transitions","dependencies","factor","backtest"])
    assert.equal(inputKey(original[name]),inputKey(notionalOnly[name]));
  const pending={key:inputKey(original.risk),data:{volatility:.125}};
  assert.equal(currentResult(pending,inputKey(changed.risk)),undefined);
  assert.deepEqual(currentResult(pending,inputKey(original.risk)),{volatility:.125});
});

test("compare tails only on the same weights, horizon, confidence and dataset",()=>{
  const sample={horizon:5,confidence:.975,dataset:"cached",weights:{SPY:.6,IEF:.4}};
  assert.equal(matchingTailInputs(sample,{...sample,weights:{...sample.weights,GLD:0}}),true);
  for(const mismatch of [{horizon:1},{confidence:.99},{dataset:"new"},{weights:{SPY:.7,IEF:.3}}])
    assert.equal(matchingTailInputs(sample,{...sample,...mismatch}),false);
});

test("invalid allocations and inconsistent dates fail validation",()=>{
  assert.match(validateConfig({...initialConfig,weights:{SPY:-.1,IEF:1.1}}),/nonnegative/);
  assert.match(validateConfig({...initialConfig,through:"2022-02-03",asOf:"2022-02-01"}),/cannot follow/);
});

test("export keeps numerical values and neutralizes quoted spreadsheet formulas",()=>{
  const csv=researchCsv({weight:.1234567890123456,result:{pnl:-12,label:'  =EXAMPLE("a")'}});
  assert.match(csv,/"weight",0\.1234567890123456/);
  assert.match(csv,/"result.pnl",-12/);
  assert.match(csv,/"result.label","'  =EXAMPLE\(""a""\)"/);
});
