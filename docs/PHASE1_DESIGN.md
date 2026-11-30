# Phase-1 design — module map, dashboard, analytics, semantic layer

_Generated from the domain pack (`domains/wamis/`); regenerate after editing the YAML._

## 1. Module map (12 IWAMS modules)

| # | Module | Phase | Main tables |
|---|---|---|---|
| 01 | Human Resource Management | later | hrms.* (org tables for RBAC only) |
| 02 | Contractor Information System | 1 | contractor, contractor_class, contractor_category |
| 03 | Infrastructure Management (Road, Bridge, Buildings) | 1 | infrastructure_road / _bridge / _building / _culvert |
| 04 | Project / Work Proposal | 1 | project (AA/TS), finance_scheme |
| 05 | Tendering & BOQ | 1 | tender, boq_contract |
| 06 | Project Execution | 1 | project, project_stages, project_extend_time_request |
| 07 | Quality Control | 1 | quality_control, quality_control_road, quality_grade_mst, quality_test_report |
| 08 | Billing and Accounting | 1 | account_running_account_bill, acc_bill_box_txn, finance_scheme_allocation |
| 09 | Maintenance | 1b | maintenance*, maintenance_performance_evaluation* |
| 10 | Safety Audit (Road, Bridge, Buildings) | 1b | road safety / accident tables, rsa_grade |
| 11 | Snow Clearance | 1b | snow_clearance_planning / _tracking |
| 12 | Citizen's Charter | later | complaint, road cutting, building valuation |

## 2. Dashboard layout

```
┌ Top bar: IWAMIS·AI · user · role · scope (All divisions / N divisions) · Sign out ┐
├ Data-snapshot notice (until live sync)                                            ┤
├ Left nav: Dashboard + only the modules the role can access (02–08 in Phase 1)     ┤
│ Dashboard: one tile per permitted module = its headline KPI card                  │
│            + plain-English chat (routes across permitted modules)                 │
│ Module page: all KPI cards · "Analyses" (one-click tables) · module-scoped chat   │
└───────────────────────────────────────────────────────────────────────────────────┘
```
Every number on screen is computed in SQL. Chat answers carry a badge:
*Figures verified* / *Computed from WAMIS data* / *AI text withheld — computed figures shown*.

## 3. Per-module analytics

### 02 Contractor Information System

| Analysis | Type | Row scope |
|---|---|---|
| Contractor register | **KPI card** | department-wide |
| Contractors whose enlistment expires in the next 90 days | table | department-wide |
| Contractors by class | table | department-wide |

### 03 Infrastructure Management (Road, Bridge, Buildings)

| Analysis | Type | Row scope |
|---|---|---|
| Asset register | **KPI card** | `r.division_id` |
| Roads in poorest condition (lowest PCI) | table | `r.division_id` |
| Road network by division | table | `r.division_id` |

### 04 Project / Work Proposal

| Analysis | Type | Row scope |
|---|---|---|
| Proposal pipeline (AA / TS) | **KPI card** | `p.division` |
| AA-approved works awaiting Technical Sanction | table | `p.division` |
| Sanctioned works and amount by scheme | table | `p.division` |

### 05 Tendering & BOQ

| Analysis | Type | Row scope |
|---|---|---|
| Tendering overview | **KPI card** | `t.division` |
| Tenders with bid opening in the next 30 days | table | `t.division` |
| Contracts awarded (BOQ / agreement) | table | `t.division` |

### 06 Project Execution

| Analysis | Type | Row scope |
|---|---|---|
| Execution overview | **KPI card** | `p.division` |
| Works delayed beyond scheduled completion | table | `p.division` |
| Extension of Time (EOT) requests | **KPI card** | `p.division` |
| Physical progress by division | table | `p.division` |

### 07 Quality Control

| Analysis | Type | Row scope |
|---|---|---|
| Quality inspections | **KPI card** | `p.division` |
| Overall quality grade distribution | table | `p.division` |
| Most recent quality inspections | table | `p.division` |

### 08 Billing and Accounting

| Analysis | Type | Row scope |
|---|---|---|
| Running account bills | **KPI card** | `p.division` |
| Bills received and passed in accounts (bill box) | **KPI card** | `x.division_id` |
| Works with the highest billed value | table | `p.division` |
| Scheme allocations by financial year | table | department-wide |

## 4. RBAC matrix

| Role | Scope | contractor | infrastructure | proposal | tendering | execution | quality | billing |
|---|---|---|---|---|---|---|---|---|
| System Administrator | state | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Development Commissioner (Works) | state | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Chief Engineer | state | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Superintending Engineer | divisions | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Executive Engineer | divisions | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Assistant Executive Engineer | divisions | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |  |
| Junior Engineer | divisions |  | ✓ | ✓ |  | ✓ | ✓ |  |
| Accounts (Divisional Accountant / AAO) | divisions | ✓ |  |  | ✓ |  |  | ✓ |
| Quality Control Monitor | state |  | ✓ |  |  | ✓ | ✓ |  |

Contractor-register aggregates and scheme allocations are department-wide; everything else is filtered to the user's divisions.

## 5. Semantic layer (glossary)

| Term | Officers may say | Definition | Status |
|---|---|---|---|
| work | work, works, project, projects | A row in jkpwd.project — one proposed/sanctioned work. | confirmed |
| aa | aa, administrative approval, admin approval, a/a | Administrative Approval — project.aa_approval_date is set. | confirmed |
| ts | ts, technical sanction, tech sanction, t/s | Technical Sanction — project.ts_approval_date is set. | confirmed |
| sanctioned_amount | sanctioned amount, approved amount, aa amount, sanctioned cost | project.approve_amount (amount approved at AA). Unit: TBC. | TBC |
| ts_amount | ts amount, technically sanctioned amount | project.ts_approve_amount. Unit: TBC. | TBC |
| scheduled_completion | due date, scheduled completion, completion date, deadline | project.commence_date + project.scheduled_days. | TBC |
| delayed | delayed, overdue, behind schedule, late | A work whose scheduled completion date has passed and whose physical progress (project.progress) is below 100%. Approved EOT is NOT yet added to the due date (TBC: decide whether delay should be measured after approved_days from project_extend_time_request). | TBC |
| in_progress | ongoing, in progress, running, under execution | Works with project.progress greater than 0 and less than 100. | TBC |
| completed | completed, finished, done, 100 percent | Works with project.progress >= 100. | TBC |
| progress | progress, physical progress, percentage complete, completion percentage | project.progress (percent, 0–100). | TBC |
| eot | eot, extension of time, time extension, extension | A row in jkpwd.project_extend_time_request. approved_days = days granted. | confirmed |
| tender | tender, tenders, nit, bid | A row in jkpwd.tender. | confirmed |
| estimated_cost | estimated cost, tender value, put to tender cost | tender.estimated_cost. Unit: TBC. | TBC |
| allotted_cost | allotted cost, awarded cost, contract value, allotted amount | tender.alloted_cost (cost at award). Unit: TBC. | TBC |
| contractor | contractor, contractors, firm, firms | A row in jkpwd.contractor (personal/bank fields are never exposed). | confirmed |
| enlistment_validity | enlistment, registration validity, valid till, expiring | contractor.enlistment_valid — date the enlistment is valid until. | TBC |
| blacklisted | blacklisted, blacklist, debarred, barred | contractor.blacklisted = true (or is_barred = true). | confirmed |
| quality_inspection | quality inspection, qc inspection, inspection, quality check | A row in jkpwd.quality_control (2-tier quality monitoring visit). | confirmed |
| overall_grade | grade, grading, overall grading, quality grade | quality_control.overall_grading, labelled via quality_grade_mst. | TBC |
| running_bill | running bill, ra bill, running account bill, bill | A row in jkpwd.account_running_account_bill; bill_value = value of this bill. | TBC |
| bill_box | bill box, bills received, bills in accounts, treasury bill | jkpwd.acc_bill_box_txn — bills received in accounts; amount_pass = amount passed. | TBC |
| pci | pci, pavement condition, road condition, condition index | infrastructure_road.pci_value (Pavement Condition Index). | TBC |
| road_length | road length, length of road, km of road, network length | Sum of infrastructure_road.length_of_road. Unit: TBC. | TBC |

## 6. To confirm after restore / with PWD users (blocks go-live, not development)

1. **Amount units** — rupees or lakhs for `approve_amount`, `estimated_cost`, `alloted_cost`, `bill_value`, `total_amount`, `amount_pass`. Labels say "unit TBC" until confirmed.
2. **Status code meanings** — every integer `status` column under `codes:` in `glossary.yaml`. Phase-1 templates avoid them (they use dates and amounts) until decoded.
3. **"Delayed" definition** — should approved EOT days extend the due date before a work counts as delayed?
4. **`project.progress`** — is it the physical progress % officers use?
5. **Quality grading** — does `quality_control.overall_grading` store `quality_grade_mst.grading_id`?
6. **PCI scale** and the "poor road" threshold; **road length unit** (km or m).
7. **Org hierarchy** — circle→division and zone→circle relations (for SE/CE scoping). Until then SE/CE accounts get an explicit division list.
8. **Data freshness** — dump internal name `jkpwd_2025_12_31`; confirm the cut-off from `logs/freshness_*.csv`.
9. **Row counts** — modules whose tables turn out near-empty move to a later phase.
