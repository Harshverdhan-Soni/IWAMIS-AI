# Architecture

## ★ Core principle — figure integrity (most important feature)

**No figure shown by IWAMS AI may ever be made up. Every number must be inferred from the source data.**

- Every figure (tile, chart, table, badge, forecast, map point, download) is computed by a reviewed,
  validated SQL template against the source database, through the read-only role.
- The language model never produces figures: it only picks an analysis and narrates the computed
  block; AF-11 (strict) withholds any narration containing a number that is not in the computed data.
- Forecasts are computed in code from the source history, and labelled as forecasts with their range
  and backtested accuracy.
- UI text must not state facts about the data that are not computed (no hard-coded claims).
- **Sample data (`DATA_MODE=demo`) is generated, not inferred**: it exists only to build and review
  the UI without a database. It must never be presented as real figures. Production runs `dump`
  (restored dump) or the read-only live connection, with `REQUIRE_SOURCE_DATA=true` so the backend
  refuses to start in demo mode.

IWAMS AI (repo IWAMIS-AI) is standalone: it never connects to the live IWAMS application.

## Data modes
- **demo** (default): `engine/demo.py` generates deterministic, realistic sample rows for every template
  from the template's own output columns. The template is still rendered, so RBAC and scope checks run
  exactly as with real data; only SQL execution is replaced. State (users, audit) uses a local SQLite file.
- **dump**: templates run on the restored J&K PWD dump (`iwamis_jkpwd`) through the SELECT-only role.

```
Officer ──► nginx (iwamis-frontend :3010) ──► FastAPI (iwamis-backend)
                                                │
             JWT → Principal(role, scope) ◄─────┤  role & scope re-read from iwamis_state on every request
                                                │
   question ─► 1 glossary definition?  ─────────┤
             ─► 2 route (glossary + keywords,   │  only templates in modules the role may access
                  small-model shortlist fallback)│
             ─► 3 render template:               │  scope + filters as BOUND params, LIMIT ≤ 200
                  {{scope}} → col = ANY(:ids)    │
             ─► 4 run: dump → iwamis_jkpwd       │  role iwamis_ro: SELECT-only, read-only txn, 15 s timeout
                     demo → engine/demo.py       │  sample rows, same columns, same RBAC
             ─► 5 small model narrates block     │  temperature 0, keep_alive 5m (shared GPU)
             ─► 6 AF-11 verify every figure      │  strict: unverified narration → computed answer
             ─► audit (state DB: SQLite or iwamis_state)
```

## Safety layers (defence in depth)
1. **No free-form SQL.** Only reviewed YAML templates run. Startup + CI reject any template that is
   not a single SELECT, reads a non-allowlisted table, names a column absent from the real schema,
   or selects a PII column (`schema_map.yaml → pii_denylist`).
2. **Read-only DB role** (`iwamis_ro`): SELECT on `jkpwd`, `actpay` only; `default_transaction_read_only=on`;
   `statement_timeout=15s`. Insurance (`ahis*`) and HRMS schemas are not granted.
3. **RBAC fail-closed:** role → modules (`roles.yaml`); division-scoped users get
   `AND <scope col> = ANY(:_scope_ids)` injected; no divisions → denied; mismatched scope → denied.
4. **AF-11 strict:** numbers come from code; the model can only restate them.
5. **Audit:** every login, dashboard load, analysis, chat and denial is logged with template id
   and verification status.

## Why templates + semantic layer (not NL-to-SQL)
A 3B–8B model is reliable at *choosing* among ~25 named analyses and *restating* a small result
block; it is not reliable at writing joins over 974 tables. Templates keep answers correct and
auditable. Guarded NL-to-SQL can be added later as a separate, opt-in path.

## Adding an analysis
Add an entry to `domains/wamis/templates/<module>.yaml` (sql with `{{scope}}` / `{{filters}}`,
`terms` from the glossary, `keywords`, `labels`, `answer`). Run `pytest` — the domain-pack test
checks it against the schema snapshot. No engine code changes.

## Forecasting & early warning (computed in code)

**Monthly outlook** (`engine/forecast.py`, settings in each template's `forecast:` block):
- History comes from the template's own monthly query (RBAC/scope applied), gaps filled as 0.
- ≥ 24 months → **Holt-Winters additive** (level + trend + 12-month season — captures the
  J&K working season / winter dip). 6–23 months → **Holt damped trend**. < 6 → no forecast.
- Parameters by grid search on one-step-ahead error; **80% range** from residual spread,
  widened with the horizon (√h).
- **Backtest:** refit without the last 6 months, compare → accuracy = 100 − WAPE. Below 60%
  the outlook is flagged "treat with caution".
- Headline comparison = **same months last year** (seasonal work), else last 6 months.
- Forecast starts after the **last month present in the data** (the dump is a snapshot).
- `good_direction` (up/down/neutral) decides whether a change is shown as favourable.

**Suggested provisional measures**: rule text in the domain pack (`advice.decline/rise/stable/
seasonal`), filled with computed figures — deterministic, auditable, labelled "for officer
decision". The LLM may narrate the forecast; AF-11 verifies every figure it uses.

**Delay-risk early warning** (`execution.delay_risk_*`): for ongoing works not yet past their due
date, projected completion = commence + elapsed × 100 ÷ progress%. Works whose projection lands
after the due date are listed with the projected slip, so action can be taken while it still helps.

## Downloads (`frontend/src/export.js`, `frontend/src/xlsx.js`)
- **Excel (formatted)** — wherever a CSV is offered. A real .xlsx built in the browser (no extra
  package): title, scope and timestamp rows; navy header with white bold text; zebra rows and borders;
  Indian digit grouping (12,34,567.00); real Excel dates (dd-mmm-yyyy) and months; frozen header row;
  autofilter; column widths fitted; print set to fit page width with page numbers; source note at the
  bottom. Work Trace downloads one workbook with a sheet per section.
- **CSV (UTF-8 with BOM, so Excel opens Hindi/Urdu text and ₹ correctly; raw numbers, readable headers)
  for every analysis table, KPI group, stage bar, forecast (actual + forecast + 80% range), dashboard
  outlook and every Copilot answer (tables, digests, forecasts).
- **PNG (2× resolution) / SVG** for every chart, regenerated as a standalone figure with title, scope
  and timestamp — ready for reports and presentations.
- **Chat transcript** (HTML: questions, answers, tables, charts, verification notes; print → PDF).
- Exports contain only data the user can already see (same RBAC scope). Each download is recorded in
  the audit log (`POST /api/audit/export`, action type `Export`) — what was downloaded, not the data.

## Names & suggestions
- User-facing names come from `domains/wamis/domain.yaml`: `name` (IWAMS AI), `theme.assistant_name`
  (IWAMS Sahayak), `theme.assistant_launcher` (IWAMS AI button). Internal ids (repo, containers,
  `domains/wamis`) are unchanged.
- **Module-wise suggested questions:** `modules.yaml → suggestions` (shown while the user is in that
  module) and `domain.yaml → home_suggestions` (dashboard). `tests/test_suggestions.py` asks every
  suggestion and checks it is answered from its own module — no suggestion can lead to a dead end.

## Common filters, home strip, badges, Work Trace (v10)

Added after comparing with the live JKPWD dashboards.

- **Common filter bar** (division · district · financial year · asset type) above every
  module. Each template declares which filters it supports (`filters:` in its YAML); the
  API reports `not_applied` for an active filter a template cannot use, and the UI tags
  that card "Not filtered by …" instead of silently showing unfiltered figures.
  Values are type-checked in `sqlbuild.clean_params` (ints, `YYYY-YY` FY, road|bridge|building)
  and always bound — a malformed value is dropped, never inlined.
  FY basis: proposals by `created_on`, works by `aa_approval_date`, everything else by
  its own event date (see glossary `financial_year`). Forecasts ignore the FY filter
  (they need the full monthly history).
- **Home headline strip** (`domain.yaml → headline`) and **sidebar badges**
  (`domain.yaml → badges`: items waiting at every stage except the last). Each tile or
  badge runs only if the role can open that module. `GET /api/home`.
- **Budget vs expenditure** (`billing.budget_vs_expenditure`, state-level only) as a
  grouped column chart (`chart.type: columns`) with the table beside it.
- **Work Trace** (`domain.yaml → trace`, `engine/trace.py`, `GET /api/trace/search`,
  `GET /api/trace/{id}`): one page per work. Overview and each section are ordinary
  hidden templates, so RBAC and division scope apply per section; sections the role
  cannot open are shown as "Not available to your role". Rows with a `project_id`
  anywhere in the app open the trace; IWAMS Sahayak answers "trace work 1050" /
  "trace Akhnoor road".
- **Units**: amounts are shown in ₹ lakh (as in IWAMS screens; `amount_unit_label`),
  snow-clearance length in km. Charts show "354 L" / "12.4 Cr".
- AF-11 now also checks decimal figures (e.g. "538.42 lakh"), since lakh amounts are small numbers.

## More analyses from the live-dashboard comparison (v12)

| Module | Added | Source tables |
|---|---|---|
| Contractor | Enlistment validity — expired / ≤30 days / 31–90 days / valid beyond 90 (stage bar); contractors vs suppliers by department | contractor (`enlistment_valid`, `is_contractor` — TBC) |
| Quality | QC stage reviews JE → AEE → EE → SQCC action (the live "QC ATR"); inspections by asset type split satisfactory / requires improvement / unsatisfactory | quality_control_stages_txn, quality_control_details, quality_control |
| Safety | Planned vs audited (incl. past scheduled date); audits and ATR submitted/pending by road / bridge / building | road_safety_audit_planning, road_safety_audit(+_issues, _atr) |
| Financial Mgmt. | Average days a bill spends at each desk; bills by ledger type; budget transactions by head of account (FY filter); works' progressive expenditure vs allotment | acc_bill_stage_wise_delay, acc_bill_box_txn, account_buddget_fund_transaction, acc_head_mst, account_work_balance |
| Maintenance | Completed works by DLP status (within / ended / not recorded — TBC); road length under maintenance by financial year | project.maintenance_end_date, maintenance_history.length_of_road |

Not added (needs confirmation first): QC Tier-1 / Tier-2 split (no tier column found in the dump).

## GIS map (v13)

`GIS Map` page (sidebar → Main). Layers are hidden map templates (`chart.type: map`), listed in
`domain.yaml → map.layers`: works (own coordinate from `project_revision_history` when valid — only 1 in
the dump — otherwise the average of the work's QC inspection-photo coordinates; each point states its
source), road
accidents, quality-inspection sites (`quality_control_lat_lng`), snow-clearance photos and
road-cutting permissions. Each layer runs only if the role can open its module, honours division
scope and the common filters, and plots only coordinates that parse as numbers inside J&K
(lat 32–37.5, lng 72.5–80.5) — the SQL tolerates text or numeric coordinate columns.
Map layers may return up to 15,000 points (`MAP_LIMIT`; drawn on a canvas); every other analysis keeps the 200-row cap.

The map is drawn without a library: Web-Mercator tiles as images + an SVG point layer (drag, wheel
zoom, hover tooltip, click for details → Work Trace). Base-map tiles come from `map.tile_url`
(OpenStreetMap by default, with attribution) and are fetched **by the user's browser**; only tile
coordinates leave the browser, never IWAMS data. If tiles are unreachable the points still plot on
a grid, labelled by division. For heavy or offline use, point `tile_url` at a department tile
server (or set it to "" for no base map). Point details download as Excel/CSV per layer.
