import assert from 'node:assert/strict';

import {mkdir,mkdtemp,readFile,writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";

const base=process.env.DASHBOARD_BROWSER_URL??"http://localhost:3007";
const api=process.env.DASHBOARD_API_URL??"http://localhost:8007";
const debug=process.env.DASHBOARD_CHROME_URL??"http://localhost:9223";
const directory=await mkdtemp(join(tmpdir(),"risk-dashboard-e2e-"));
const target=await (await fetch(debug+"/json/new?about:blank",{method:"PUT"})).json();
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener('open', resolve, {once: true});
  ws.addEventListener('error', reject, {once: true});
});
let id = 0;
const requests = [];
const pending = new Map();
ws.addEventListener('message', ({data}) => {
  const message = JSON.parse(data);
  if (message.method === 'Network.requestWillBeSent') {
    const req = message.params.request;
    if (req.method === 'POST' && req.postData) {
      const path=new URL(req.url).pathname;
      const body=JSON.parse(req.postData);
      requests.push([path,body]);
      if(path==="/api/jobs"){
        const direct={"simulation.run":"/api/simulation/run","regime.simulate":"/api/regime-risk/simulate","stress.compare":"/api/stress/compare"};
        if(direct[body.operation])requests.push([direct[body.operation],body.configuration]);
      }
    }
  }
  if (!message.id) return;
  const [resolve, reject] = pending.get(message.id);
  pending.delete(message.id);
  message.error ? reject(new Error(message.error.message)) : resolve(message.result);
});
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    pending.set(++id, [resolve, reject]);
    ws.send(JSON.stringify({id, method, params}));
  });
}
async function evaluate(expression) {
  const result = await send('Runtime.evaluate', {expression, returnByValue: true});
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description);
  return result.result.value;
}
async function until(expression) {
  for (let i = 0; i < 160; i++) {
    const result = await evaluate("Boolean(" + expression + ")");
    if (result) return result;
    await new Promise(resolve => setTimeout(resolve, 150));
  }
  throw new Error('Timed out: ' + expression + '\n' + await evaluate('document.body?.innerText'));
}
const findButton = label => `Array.from(document.querySelectorAll('button')).find(b => b.textContent.trim() === ${JSON.stringify(label)})`;
const field = (label, node) => `Array.from(document.querySelectorAll('label')).find(l => l.firstChild?.textContent.trim() === ${JSON.stringify(label)})?.querySelector(${JSON.stringify(node)})`;
async function setField(label, node, value) {
  await until(field(label, node));
  await evaluate(`(() => {
    const el = ${field(label, node)};
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), 'value').set.call(el, ${JSON.stringify(value)});
    el.dispatchEvent(new Event(el.tagName === 'SELECT' ? 'change' : 'input', {bubbles: true}));
  })()`);
}
async function click(label) {
  const target = findButton(label);
  await until(target + ' && !(' + target + ').disabled');
  await evaluate(target + '.click()');
}
const latest=path=>requests.filter(([route])=>route===path).at(-1)?.[1];
const includes=value=>`document.body.innerText.includes(${JSON.stringify(value)})`;
const chart=title=>`[...document.querySelectorAll("figure")].some(f=>f.querySelector("figcaption")?.textContent===${JSON.stringify(title)}&&f.querySelector("canvas"))`;
const metric=label=>`[...document.querySelectorAll(".risk-metric-grid dt")].find(e=>e.textContent===${JSON.stringify(label)})?.nextElementSibling?.textContent`;
async function capture(name, top=0) {
  const output=process.env.DASHBOARD_SCREENSHOTS;
  if(!output)return;
  await mkdir(output,{recursive:true});
  await evaluate(`window.scrollTo(0,${top})`);
  await new Promise(resolve=>setTimeout(resolve,400));
  const {data}=await send("Page.captureScreenshot",{format:"jpeg",quality:87});
  await writeFile(join(output,name+".jpg"),Buffer.from(data,"base64"));
}
async function response(path,payload) {
  const result=await fetch(api+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const data=await result.json();
  assert.equal(result.status,200,JSON.stringify(data).slice(0,800));
  return data;
}

try {
  await send("Network.enable");
  await send("Page.setDownloadBehavior",{behavior:"allow",downloadPath:directory});
  await send("Emulation.setDeviceMetricsOverride",{width:1440,height:1080,deviceScaleFactor:1,mobile:false});
  await send("Page.navigate",{url:base});
  await until("document.readyState==='complete'");
  await click("Portfolio Laboratory");
  await click("Optimize");
  await until(includes("Optimization diagnostics"));
  const optimization=await response("/api/portfolio/optimize",latest("/api/portfolio/optimize"));
  await click("Open risk dashboard");
  await until(`document.querySelector(".risk-workspace")&&${metric("Annualized volatility")}`);
  const riskInput=latest("/api/risk");
  assert.deepEqual(riskInput.weights,optimization.weights);
  const risk=await response("/api/risk",riskInput);
  assert.equal(await evaluate(metric("Historical VaR")),`${(risk.metrics.historical_var*100).toFixed(2)}%`);
  await until(chart("Predicted regime probabilities"));
  const regime=await response("/api/regime-risk/transitions",latest("/api/regime-risk/transitions"));
  const ribbon=await evaluate(`[...document.querySelectorAll('[aria-label="Filtered market regime ribbon"] li')].map(row=>row.textContent)`);
  assert.equal(ribbon.length,regime.states.length);
  for(const [i,state] of regime.states.entries()) {
    assert.ok(ribbon[i].includes(`${state.id} · ${state.label}`));
    assert.ok(ribbon[i].includes(`Filtered ${(100*regime.filtered[i]).toFixed(2)}%`));
    assert.ok(ribbon[i].includes(`next step ${(100*regime.predicted[i]).toFixed(2)}%`));
  }
  assert.ok(ribbon[regime.current_state].includes("most probable"));
  await evaluate('document.querySelector(".risk-method summary").click()');
  assert.equal(await evaluate('document.querySelector(".risk-method").open'),true);
  const method=await evaluate('document.querySelector(".risk-method-body").innerText');
  assert.ok(method.includes(risk.metadata.estimation_start));
  assert.ok(method.includes(risk.metadata.estimation_end));
  assert.ok(method.includes(`${risk.metadata.observations} usable observations`));
  assert.ok(method.includes(`${riskInput.horizon} return periods`));
  await evaluate('document.querySelector(".risk-method summary").click()');
  await click("Exposures");
  await until(chart("Allocation treemap"));
  await until(chart("Signed asset risk contributions"));
  await click("Fit factor exposures");
  await until(includes("observations ·"));
  assert.equal(latest("/api/simulation/run"),undefined);
  await click("Monte Carlo");
  await setField("Risk horizon (trading days)","input","252");
  await setField("Simulation paths","input","100000");
  await click("Run simulation");
  await click("Cancel portfolio monte carlo");
  await until(includes("Calculation cancelled."));
  await setField("Risk horizon (trading days)","input","5");
  await setField("Simulation paths","input","1000");
  await click("Run simulation");
  await until(chart("Monte Carlo portfolio losses"));
  await capture("monte-carlo-dashboard",480);
  assert.equal(latest("/api/jobs").operation,"simulation.run");
  assert.ok(await evaluate(includes("Execution ")));
  assert.deepEqual(latest("/api/simulation/run").weights,optimization.weights);
  const mc=await response("/api/simulation/run",latest("/api/simulation/run"));
  assert.equal(await evaluate(metric("Probability of loss")),`${(mc.metrics.loss_probability.estimate*100).toFixed(2)}%`);
  await click("Summary");
  assert.equal(await evaluate(metric("Monte Carlo VaR")),`${(mc.metrics.var.estimate*100).toFixed(2)}%`);
  await capture("risk-dashboard");
  await click("Monte Carlo");
  await setField("Confidence","select","0.99");
  await setField("Estimation window","input","504");
  await setField("Portfolio notional","input","2000000");
  await until(includes("Settings changed. Run this panel again"));
  assert.equal(await evaluate(metric("Probability of loss")),undefined);
  await click("Summary");
  await until(`${metric("Portfolio notional")}==="2,000,000"`);
  assert.equal(latest("/api/risk").confidence,.99);
  assert.equal(latest("/api/risk").estimation_window,504);
  const newRisk=await response("/api/risk",latest("/api/risk"));
  assert.ok(Math.abs(newRisk.tail.historical.monetary_var-newRisk.tail.historical.var*2e6)<1e-7);
  await click("Stress scenarios");
  const historicalScenarios = field("Historical crisis scenarios", "select");
  await until(`${historicalScenarios}?.querySelector('option[value="gfc_2008"]')`);
  await evaluate(`(() => {
    const select = ${historicalScenarios};
    for (const option of select.options) {
      option.selected = ["gfc_2008", "covid_2020"].includes(option.value);
    }
    select.dispatchEvent(new Event("change", {bubbles: true}));
  })()`);
  await click("Compare stress scenarios");
  await until(includes("Worst modeled loss"));
  const stress=await response("/api/stress/compare",latest("/api/stress/compare"));
  assert.ok(stress.rows.filter(row=>row.result).length>=3);
  assert.deepEqual(latest("/api/stress/compare").scenarios
    .filter(scenario => scenario.historical)
    .map(scenario => scenario.historical.scenario).sort(), ["covid_2020", "gfc_2008"]);
  await click("Run covariance stress");
  await until(includes("One-day Gaussian VaR"));
  await click("Solve reverse shock");
  await until(includes("Scenario assumptions and warnings"));
  await click("History & tails");
  await until(chart("Historical loss distribution"));
  await until(includes("Kupiec"));
  await click("Cross-asset");
  await until(chart("Selected-universe correlation heatmap"));
  await click("Regime comparison");
  await until(includes("Predictive mixture"));
  await click("Run switching risk comparison");
  await until(chart("Baseline and switching loss distributions"));
  const pair=await response("/api/regime-risk/simulate",latest("/api/regime-risk/simulate"));
  const displayed=await evaluate(`[...document.querySelectorAll('[aria-label="Unconditional and Markov-switching risk"] tbody tr')].map(row=>[...row.cells].map(cell=>cell.textContent))`);
  for(const [i,model] of [pair.baseline,pair.switching].entries()) {
    assert.equal(displayed[i][1],`${(100*model.metrics.var.estimate).toFixed(2)}%`);
    assert.equal(displayed[i][2],`${(100*model.metrics.expected_shortfall.estimate).toFixed(2)}%`);
  }
  await click("Reproducibility");
  await click("Download JSON");
  await click("Download CSV");
  await until(includes("current panel results"));
  await new Promise(resolve=>setTimeout(resolve,350));
  const exported=JSON.parse(await readFile(join(directory,"risk-dashboard.json"),"utf8"));
  assert.deepEqual(exported.configuration.weights,optimization.weights);
  assert.equal(exported.configuration.notional,2000000);
  assert.equal(exported.panels.portfolioRisk.request.confidence,.99);
  assert.ok(exported.panels.stress.result.rows.length>=1);
  assert.ok(!exported.panels.simulation);
  assert.ok(exported.panels.switching.result.switching.metrics.var.estimate>0);
  assert.equal(exported.schema,"risk-dashboard-v1");
  assert.match(exported.source_provenance.dataset_sha256,/^[a-f0-9]{64}$/);
  assert.ok(exported.source_provenance.software.numpy);
  if(process.env.DASHBOARD_EXPECT_GIT_COMMIT)assert.equal(exported.git_commit,process.env.DASHBOARD_EXPECT_GIT_COMMIT);
  assert.equal(exported.panels.transitions.result.metadata.model_version,regime.metadata.model_version);
  assert.equal(exported.panels.switching.result.metadata.dataset_id,risk.metadata.dataset_id);
  assert.deepEqual(exported.panels.switching.request.weights,optimization.weights);
  assert.ok(exported.panels.switching.received_at);
  assert.ok(Array.isArray(exported.panels.switching.result.metadata.warnings));
  assert.match(await readFile(join(directory,"risk-dashboard.csv"),"utf8"),/"configuration.notional",2000000/);
  await send("Emulation.setDeviceMetricsOverride",{width:820,height:900,deviceScaleFactor:1,mobile:false});
  await send("Emulation.setEmulatedMedia",{features:[{name:"prefers-reduced-motion",value:"reduce"}]});
  await click("Summary");
  assert.ok(await evaluate("document.documentElement.scrollWidth<=820"));
  await evaluate('document.querySelector(".risk-tabs button").focus()');
  assert.ok(await evaluate('document.activeElement.closest(".risk-tabs")!==null'));
  await setField("As-of date","input","2005-01-03");
  await until(includes("Calculating executive risk summary"));
  await until(includes("Retry executive risk summary"));
  assert.equal(await evaluate(metric("Historical VaR")),undefined);
  await click("Retry executive risk summary");
  await until(includes("Retry executive risk summary"));
  await setField("As-of date","input","");
  await until(`${metric("Portfolio notional")}==="2,000,000"`);
  await setField("Portfolio source","select","manual");
  await setField("Manual weights (%)","textarea","SPY 99\nIEF 1");
  await setField("Estimation window","input","252");
  await setField("As-of date","input","2020-02-20");
  await click("Exposures");
  const contributions=`document.querySelector('[aria-label="Signed asset risk contributions"] tbody tr:last-child')`;
  await until(`${contributions}?.cells[5]?.textContent.startsWith("-")`);
  const hedged=await response("/api/risk",latest("/api/risk"));
  assert.ok(hedged.risk_contributions.IEF.percent<0);
  assert.equal(await evaluate(`${contributions}.cells[5].textContent`),`${(100*hedged.risk_contributions.IEF.percent).toFixed(2)}%`);
  await click("Stress scenarios");
  await click("Open Stress Testing Laboratory");
  await until(includes("Historical replay"));
  for(const [sidebar,ready] of [["Overview","Normalized historical behavior"],["Market Regimes","Latent-state research"],
    ["Cross-Asset Intelligence","Interactive covariance heatmap"],["Correlation Network","NETWORK DENSITY"],
    ["Monte Carlo Simulation","Simulation controls"],["Regime-Aware Risk","Portfolio and regime calibration"]]) {
    await click(sidebar);
    await until(includes(ready));
  }
  console.log(JSON.stringify({optimized:optimization.weights,dataset:risk.metadata.dataset_id,
    historical_var:risk.metrics.historical_var,historical_es:risk.metrics.historical_es,
    monte_carlo_var:mc.metrics.var.estimate,stress_scenarios:stress.rows.length,
    browser:"optimizer handoff, numerical comparison, regime, simulation, stale state, stress, history, dependencies, export, tablet and keyboard passed"}));
} finally {
  ws.close();
  await fetch(debug+"/json/close/"+target.id).catch(()=>{});
}
