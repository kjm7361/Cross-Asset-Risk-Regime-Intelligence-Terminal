# Research design artifacts

Public configuration templates live in `configs/`. Protocols, hypotheses, strategies and reports live in the repository's existing `docs/` directory. Typed schemas and design guards live in `backend/app/research/`. Future protected experiment results, research partitions and held-out answers belong in separate controlled storage.

The Phase 1 design exposes no network route, price loader or experiment runner. Load and verify a proposed plan without computing market results.

```bash
cd backend
.venv/bin/python -c 'from pathlib import Path; from app.research.policy import load_plan; print(load_plan(Path("../research/configs/m4-phase1-design-v1.json")).configuration_hash())'
.venv/bin/python -m pytest -q tests/test_research_protocol.py
```
