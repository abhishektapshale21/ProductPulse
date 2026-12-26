-- Run against data/reporting/productpulse.sqlite after python src/etl.py
-- Q1: Month-end MRR and ARR; not total invoiced revenue.
SELECT month,ROUND(SUM(mrr),2) AS mrr,ROUND(12*SUM(mrr),2) AS arr,
 SUM(active_accounts) AS active_accounts, SUM(churned_accounts) AS churned_accounts,
 ROUND(100.0*SUM(churned_accounts)/NULLIF(SUM(beginning_accounts),0),2) AS churn_pct
FROM v_revenue_monthly GROUP BY month ORDER BY month;
-- Q2: Month-over-month net new MRR bridge.
SELECT month,SUM(beginning_mrr) AS bop_mrr,SUM(new_mrr) AS new_mrr,
 SUM(churned_mrr) AS lost_mrr,SUM(mrr) AS eop_mrr
FROM v_revenue_monthly GROUP BY month ORDER BY month;
-- Q3: December 2025 feature adoption.
SELECT feature,SUM(adopted_accounts) AS adopters,SUM(eligible_accounts) AS eligible,
 ROUND(100.0*SUM(adopted_accounts)/NULLIF(SUM(eligible_accounts),0),2) AS adoption_pct
FROM v_feature_monthly WHERE month='2025-12' GROUP BY feature ORDER BY adoption_pct DESC;
-- Q4: Calculate transition-level churn rates by signals, not unweighted group averages.
SELECT engagement,support_bucket,SUM(at_risk_accounts) AS exposure,
 SUM(churned_accounts) AS churned,
 ROUND(100.0*SUM(churned_accounts)/NULLIF(SUM(at_risk_accounts),0),2) AS churn_pct
FROM v_churn_drivers GROUP BY engagement,support_bucket ORDER BY churn_pct DESC;
-- Q5: Cohort retention, using age-eligible denominators only.
SELECT cohort,age_months,SUM(cohort_size) AS cohort_size,SUM(retained_accounts) AS retained,
 ROUND(100.0*SUM(retained_accounts)/NULLIF(SUM(cohort_size),0),2) AS retained_pct
FROM v_cohort_retention GROUP BY cohort,age_months ORDER BY cohort,age_months;
-- Q6: Weighted 12-month retention.
SELECT SUM(retained_accounts) AS retained,SUM(cohort_size) AS eligible,
 ROUND(100.0*SUM(retained_accounts)/NULLIF(SUM(cohort_size),0),2) AS retention_pct
FROM v_cohort_retention WHERE age_months=12;
-- Q7: Plan contribution and revenue per account.
SELECT plan,SUM(mrr) AS mrr,SUM(active_accounts) AS active_accounts,
 ROUND(SUM(mrr)/NULLIF(SUM(active_accounts),0),2) AS revenue_per_account
FROM v_revenue_monthly WHERE month='2025-12' GROUP BY plan ORDER BY mrr DESC;
