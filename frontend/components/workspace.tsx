"use client";

import {useState} from "react";
import {Sidebar} from "./sidebar";
import {Dashboard} from "./dashboard";
import {RegimePage} from "./regime-page";
import {NetworkPage} from "./network-page";
import {DependenciesPage} from "./dependencies-page";
import {PortfolioLaboratory} from "./portfolio-laboratory";
import {StressLaboratory} from "./stress-laboratory";
import {MonteCarloLaboratory} from "./monte-carlo-laboratory";
import type {PortfolioSnapshot} from "../lib/simulation";

export function Workspace() {
  const [page, setPage] = useState("overview");
  const [portfolio, setPortfolio] = useState<PortfolioSnapshot>();
  return <div className="shell">
    <Sidebar page={page} onPage={setPage}/>
    <div className="workspace">
      {page === "overview" ? <Dashboard/> :
        page === "regimes" ? <RegimePage/> :
        page === "network" ? <NetworkPage/> :
        page === "portfolio" ? <PortfolioLaboratory onSimulate={snapshot => {
          setPortfolio(snapshot);
          setPage("simulation");
        }} onStress={snapshot => {
          setPortfolio(snapshot);
          setPage("stress");
        }}/> :
        page === "simulation" ? <MonteCarloLaboratory portfolio={portfolio}/> :
        page === "stress" ? <StressLaboratory snapshot={portfolio}/> : <DependenciesPage/>}
    </div>
  </div>;
}
