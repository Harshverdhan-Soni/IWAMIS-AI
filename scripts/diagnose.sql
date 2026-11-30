\pset footer off
\echo == 1 column types
SELECT table_name||'.'||column_name AS col, data_type FROM information_schema.columns
WHERE table_schema='jkpwd' AND (table_name, column_name) IN (
 ('contractor','enlistment_valid'),('contractor','valid_to'),('contractor','is_contractor'),('contractor','in_active'),('contractor','classs'),
 ('infrastructure_road','pci_value'),('infrastructure_road','last_resurfacing_date'),('project','commence_date'),('project','scheduled_days'),
 ('project','progress'),('project','infra_road'),('project','infra_bridge'),('project','infra_building'),('project','maintenance_end_date'),
 ('boq_contract','date_of_aggreement'),('account_buddget_fund_transaction','fin_year_id'),('account_buddget_fund_transaction','head_id'),
 ('account_buddget_fund_transaction','project_id'),('acc_financial_year_mst','financial_year_id'),('acc_head_mst','head_id'),
 ('quality_control_details','overall_grading'),('quality_grade_mst','grading_id'),('snow_clearance_tracking','length_of_clearance'),
 ('finance_scheme_allocation','financial_year')) ORDER BY 1;
\echo == 2 amounts (n, median, p90, p99, max)
SELECT 'project.approve_amount' k, count(*), percentile_cont(.5) WITHIN GROUP (ORDER BY approve_amount), percentile_cont(.9) WITHIN GROUP (ORDER BY approve_amount), percentile_cont(.99) WITHIN GROUP (ORDER BY approve_amount), max(approve_amount) FROM jkpwd.project WHERE approve_amount>0
UNION ALL SELECT 'project.ts_approve_amount', count(*), percentile_cont(.5) WITHIN GROUP (ORDER BY ts_approve_amount), percentile_cont(.9) WITHIN GROUP (ORDER BY ts_approve_amount), percentile_cont(.99) WITHIN GROUP (ORDER BY ts_approve_amount), max(ts_approve_amount) FROM jkpwd.project WHERE ts_approve_amount>0
UNION ALL SELECT 'ra_bill.bill_value', count(*), percentile_cont(.5) WITHIN GROUP (ORDER BY bill_value), percentile_cont(.9) WITHIN GROUP (ORDER BY bill_value), percentile_cont(.99) WITHIN GROUP (ORDER BY bill_value), max(bill_value) FROM jkpwd.account_running_account_bill WHERE bill_value>0
UNION ALL SELECT 'bill_box.total_amount', count(*), percentile_cont(.5) WITHIN GROUP (ORDER BY total_amount), percentile_cont(.9) WITHIN GROUP (ORDER BY total_amount), percentile_cont(.99) WITHIN GROUP (ORDER BY total_amount), max(total_amount) FROM jkpwd.acc_bill_box_txn WHERE total_amount>0
UNION ALL SELECT 'tender.estimated_cost', count(*), percentile_cont(.5) WITHIN GROUP (ORDER BY estimated_cost), percentile_cont(.9) WITHIN GROUP (ORDER BY estimated_cost), percentile_cont(.99) WITHIN GROUP (ORDER BY estimated_cost), max(estimated_cost) FROM jkpwd.tender WHERE estimated_cost>0
UNION ALL SELECT 'boq.allotted_amount', count(*), percentile_cont(.5) WITHIN GROUP (ORDER BY allotted_amount), percentile_cont(.9) WITHIN GROUP (ORDER BY allotted_amount), percentile_cont(.99) WITHIN GROUP (ORDER BY allotted_amount), max(allotted_amount) FROM jkpwd.boq_contract WHERE allotted_amount>0
UNION ALL SELECT 'maint.maintenance_expenditure', count(*), percentile_cont(.5) WITHIN GROUP (ORDER BY maintenance_expenditure), percentile_cont(.9) WITHIN GROUP (ORDER BY maintenance_expenditure), percentile_cont(.99) WITHIN GROUP (ORDER BY maintenance_expenditure), max(maintenance_expenditure) FROM jkpwd.maintenance_history WHERE maintenance_expenditure>0;
\echo == 3 date ranges
SELECT 'project.commence_date' k, min(commence_date)::text, max(commence_date)::text, count(*) FILTER (WHERE commence_date<'1990-01-01' OR commence_date>'2035-01-01') bad FROM jkpwd.project
UNION ALL SELECT 'boq.date_of_aggreement', min(date_of_aggreement)::text, max(date_of_aggreement)::text, count(*) FILTER (WHERE date_of_aggreement<'1990-01-01' OR date_of_aggreement>'2035-01-01') FROM jkpwd.boq_contract
UNION ALL SELECT 'road.last_resurfacing_date', min(last_resurfacing_date)::text, max(last_resurfacing_date)::text, count(*) FILTER (WHERE last_resurfacing_date<'1990-01-01' OR last_resurfacing_date>'2035-01-01') FROM jkpwd.infrastructure_road
UNION ALL SELECT 'project.maintenance_end_date', min(maintenance_end_date)::text, max(maintenance_end_date)::text, count(maintenance_end_date) FROM jkpwd.project;
\echo == 4 value samples
SELECT 'contractor.enlistment_valid' k, enlistment_valid::text v, count(*) FROM jkpwd.contractor GROUP BY 2 ORDER BY 3 DESC LIMIT 6;
SELECT 'contractor.valid_to' k, min(valid_to)::text, max(valid_to)::text, count(valid_to) FROM jkpwd.contractor;
SELECT 'contractor.is_contractor' k, is_contractor::text, count(*) FROM jkpwd.contractor GROUP BY 2;
SELECT 'road.pci_value' k, pci_value::text, count(*) FROM jkpwd.infrastructure_road GROUP BY 2 ORDER BY 3 DESC LIMIT 8;
SELECT 'project.progress' k, CASE WHEN progress IS NULL THEN 'null' WHEN progress=0 THEN '0' WHEN progress<5 THEN '0-5' WHEN progress<100 THEN '5-99' WHEN progress=100 THEN '100' ELSE '>100' END b, count(*) FROM jkpwd.project GROUP BY 2 ORDER BY 2;
SELECT 'project.infra_road' k, CASE WHEN infra_road IS NULL THEN 'null' WHEN infra_road::text IN ('0','') THEN 'zero/blank' ELSE 'value' END, count(*) FROM jkpwd.project GROUP BY 2
UNION ALL SELECT 'project.infra_bridge', CASE WHEN infra_bridge IS NULL THEN 'null' WHEN infra_bridge::text IN ('0','') THEN 'zero/blank' ELSE 'value' END, count(*) FROM jkpwd.project GROUP BY 2
UNION ALL SELECT 'project.infra_building', CASE WHEN infra_building IS NULL THEN 'null' WHEN infra_building::text IN ('0','') THEN 'zero/blank' ELSE 'value' END, count(*) FROM jkpwd.project GROUP BY 2;
SELECT 'quality_grade_mst' k, grading_id::text, grading_name FROM jkpwd.quality_grade_mst;
SELECT 'qc_details.overall_grading' k, overall_grading::text, count(*) FROM jkpwd.quality_control_details GROUP BY 2 ORDER BY 3 DESC LIMIT 6;
SELECT 'counts' k, (SELECT count(*) FROM jkpwd.quality_control) qc, (SELECT count(*) FROM jkpwd.quality_control_details) qcd, (SELECT count(*) FROM jkpwd.quality_control_road) qcr, (SELECT count(*) FROM jkpwd.quality_control_stages_txn) stages, (SELECT count(*) FROM jkpwd.road_accident) accidents, (SELECT count(*) FROM jkpwd.finance_scheme_allocation) alloc, (SELECT count(*) FROM jkpwd.finance_expenditure) expend, (SELECT count(*) FROM jkpwd.account_buddget_fund_transaction) budget_txn, (SELECT count(*) FROM jkpwd.account_work_balance) work_bal;
SELECT 'snow.length_of_clearance' k, count(length_of_clearance), min(length_of_clearance)::text, percentile_cont(.5) WITHIN GROUP (ORDER BY length_of_clearance::numeric), max(length_of_clearance)::text FROM jkpwd.snow_clearance_tracking WHERE length_of_clearance::text ~ '^[0-9.]+$';
SELECT 'fin_year_mst' k, financial_year_id::text, financial_year FROM jkpwd.acc_financial_year_mst ORDER BY 2 LIMIT 12;
