# IWAMS AI (repo: IWAMIS-AI)

AI assistant and module dashboards for **WAMIS / IWAMS** (Integrated Works and Accounts
Management System, PWD). Officers ask plain-English questions; every figure is computed in
SQL from WAMIS data; a small local model only routes and narrates; every narrated number
is verified (AF-11) before it is shown.

> **★ Core principle — figure integrity:** no figure may ever be made up; every figure shown must be
> inferred from the source data (see `docs/ARCHITECTURE.md`). Sample data exists only for UI building
> and review; production sets `DATA_MODE=dump` and `REQUIRE_SOURCE_DATA=true`.

**Standalone — never connects to the live IWAMS application.** Two data modes:

| `DATA_MODE` | Data | Needs |
|---|---|---|
| `demo` (default) | realistic sample data generated in code (J&K divisions, roads, schemes, grades) — for UI design and demos | nothing but Docker |
| `dump` | the restored J&K PWD dump (`jkpwd_2026_05_08_from_local.backup`), read-only offline snapshot | `scripts/setup_db.sh` |

RBAC, scoping, routing, AF-11 verification and audit behave identically in both modes.

**AI features:** plain-English Q&A (**IWAMS Sahayak**, with module-wise suggested questions) · per-module charts · **6-month forecasts**
(Holt-Winters seasonal, 80% range, backtested accuracy) with **suggested provisional measures** ·
**delay-risk early warning** per work · **downloads everywhere** (CSV for every table/KPI/forecast, PNG/SVG for every chart, full chat transcript as HTML — every download audit-logged) · every number computed in code, AI narration verified (AF-11).

Built as **engine + domain pack**:

| Layer | Path | What it is |
|---|---|---|
| Engine | `backend/engine/` | Domain-agnostic: orchestrator, template executor, RBAC, JWT auth, AF-11 verifier, tiered LLM router, audit. Seeded from SAHAYAK-AI @ `b109a34` (see `docs/ENGINE_PROVENANCE.md`). |
| Domain pack | `domains/wamis/` | Everything WAMIS: modules, roles, schema map (allowlist + PII denylist), glossary / semantic layer, per-module query templates, theme. |
| API | `backend/api/`, `backend/main.py` | FastAPI: login, modules, KPIs, analyses, chat, audit, user admin. |
| UI | `frontend/` | React (Vite) in the WAMIS look (navy + gold, same sidebar/menu/icons, KPI tiles) with the **IWAMS Sahayak** assistant rail (opened from the **IWAMS AI** button). |

**Isolation:** own compose project `iwamis`, own Postgres (`iwamis-db`, 127.0.0.1:5440),
ports 8010/3010, DB files in `/home/hwtuser2/iwamis-data/pgdata`, network `iwamis-net`. Shares only the host Ollama.
Nothing here touches SAHAYAK-AI or the NHM databases.

- Design (module map, dashboard, analytics, semantic layer): `docs/PHASE1_DESIGN.md`
- Architecture and request flow: `docs/ARCHITECTURE.md`
- Server deployment and DB restore: `docs/DEPLOYMENT.md`

## Run the demo (no database)
```bash
cp .env.example .env            # set JWT_SECRET
docker compose -p iwamis up -d --build
docker compose -p iwamis exec iwamis-backend python cli.py create-user admin --role admin
# open http://<server>:3010
```

## Quick test (no database needed)
```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest -q
```
Tests validate every template against the real WAMIS schema snapshot (columns, allowlist,
PII), plus RBAC scoping, routing, and AF-11 strict mode.
