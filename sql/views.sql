-- SQLite 3.35+, ISO dates and exclusive cancel_date.
CREATE VIEW month_spine AS
WITH RECURSIVE months(month_start) AS (
 SELECT '2023-01-01' UNION ALL
 SELECT date(month_start,'+1 month') FROM months WHERE month_start<'2025-12-01'
)
SELECT month_start,substr(month_start,1,7) AS month,date(month_start,'+1 month','-1 day') AS month_end FROM months;
CREATE VIEW v_account_month AS
SELECT m.month, m.month_start,m.month_end,s.subscription_id,s.customer_id,c.segment,s.plan,
 substr(s.start_date,1,7) AS cohort,s.monthly_price,
 CASE WHEN s.start_date<m.month_start AND (s.cancel_date IS NULL OR s.cancel_date>=m.month_start) THEN 1 ELSE 0 END AS bop,
 CASE WHEN s.start_date BETWEEN m.month_start AND m.month_end THEN 1 ELSE 0 END AS new_account,
 CASE WHEN s.cancel_date BETWEEN m.month_start AND m.month_end THEN 1 ELSE 0 END AS churned,
 CASE WHEN s.start_date<=m.month_end AND (s.cancel_date IS NULL OR s.cancel_date>m.month_end) THEN 1 ELSE 0 END AS eop
FROM month_spine m JOIN subscriptions s ON s.start_date<=m.month_end AND (s.cancel_date IS NULL OR s.cancel_date>=m.month_start)
JOIN customers c ON c.customer_id=s.customer_id;
CREATE VIEW v_revenue_monthly AS
WITH bill AS (
 SELECT i.service_month,s.plan,c.segment,ROUND(SUM(i.amount),2) AS invoiced_revenue
 FROM invoices i JOIN subscriptions s USING(subscription_id) JOIN customers c USING(customer_id)
 GROUP BY i.service_month,s.plan,c.segment
)
SELECT a.month,a.segment,a.plan, SUM(a.bop) AS beginning_accounts,
 SUM(a.new_account) AS new_accounts,SUM(a.churned) AS churned_accounts,SUM(a.eop) AS active_accounts,
 ROUND(SUM(a.bop*a.monthly_price),2) AS beginning_mrr,
 ROUND(SUM(a.eop*a.monthly_price),2) AS mrr,
 ROUND(SUM(a.new_account*a.monthly_price),2) AS new_mrr,
 ROUND(SUM(a.churned*a.monthly_price),2) AS churned_mrr,
 COALESCE(b.invoiced_revenue,0) AS invoiced_revenue
FROM v_account_month a LEFT JOIN bill b ON b.service_month=a.month AND b.plan=a.plan AND b.segment=a.segment
GROUP BY a.month,a.segment,a.plan;
-- Feature adoption counts only paying accounts active at month end.
CREATE VIEW v_feature_monthly AS
WITH eligible AS (
 SELECT a.month,a.segment,a.plan,a.subscription_id,u.analytics,u.automation,u.collaboration,u.integrations
 FROM v_account_month a LEFT JOIN usage u ON u.subscription_id=a.subscription_id AND substr(u.observed_date,1,7)=a.month
 WHERE a.eop=1
), features(feature) AS (VALUES('Analytics'),('Automation'),('Collaboration'),('Integrations'))
SELECT e.month,e.segment,e.plan,f.feature,COUNT(*) AS eligible_accounts,
 SUM(CASE WHEN CASE f.feature WHEN 'Analytics' THEN e.analytics WHEN 'Automation' THEN e.automation WHEN 'Collaboration' THEN e.collaboration ELSE e.integrations END>0 THEN 1 ELSE 0 END) AS adopted_accounts
FROM eligible e CROSS JOIN features f GROUP BY e.month,e.segment,e.plan,f.feature;
-- Sample is accounts active entering the transition month. Use prior service
-- month usage and support; only use outcomes known in transition month.
CREATE VIEW v_churn_drivers AS
WITH prev_support AS (
 SELECT subscription_id,substr(created_date,1,7) AS month,MAX(CASE WHEN resolution_hours>24 THEN 1 ELSE 0 END) AS slow
 FROM support GROUP BY subscription_id,substr(created_date,1,7)
), signals AS (
 SELECT a.month,a.segment,a.plan,
 CASE WHEN COALESCE(u.sessions,0)<9 THEN 'Low (<9)' ELSE '9+ sessions' END AS engagement,
 CASE WHEN COALESCE(p.slow,0)=1 THEN 'Slow (>24h)' ELSE 'No slow ticket' END AS support_bucket,
 a.churned
 FROM v_account_month a
 LEFT JOIN usage u ON u.subscription_id=a.subscription_id AND substr(u.observed_date,1,7)=substr(date(a.month_start,'-1 month'),1,7)
 LEFT JOIN prev_support p ON p.subscription_id=a.subscription_id AND p.month=substr(date(a.month_start,'-1 month'),1,7)
 WHERE a.bop=1
)
SELECT month,segment,plan,engagement,support_bucket,COUNT(*) AS at_risk_accounts,SUM(churned) AS churned_accounts
FROM signals GROUP BY month,segment,plan,engagement,support_bucket;
-- Retention baseline = cohort active at end of acquisition month (no same-month
-- churn by design). Age cells after Dec 2025 are excluded, not coded zero.
CREATE VIEW v_cohort_retention AS
WITH cohort_sizes AS (
 SELECT substr(s.start_date,1,7) AS cohort,c.segment,s.plan,COUNT(*) AS cohort_size
 FROM subscriptions s JOIN customers c USING(customer_id) GROUP BY 1,2,3
), counts AS (
 SELECT cohort,month,segment,plan,SUM(eop) AS retained_accounts FROM v_account_month GROUP BY 1,2,3,4
)
SELECT c.cohort,m.month,c.segment,c.plan,
 (CAST(substr(m.month,1,4) AS INTEGER)-CAST(substr(c.cohort,1,4) AS INTEGER))*12
 + CAST(substr(m.month,6,2) AS INTEGER)-CAST(substr(c.cohort,6,2) AS INTEGER) AS age_months,
 c.cohort_size,COALESCE(k.retained_accounts,0) AS retained_accounts
FROM cohort_sizes c JOIN month_spine m ON m.month>=c.cohort
LEFT JOIN counts k ON k.cohort=c.cohort AND k.month=m.month AND k.segment=c.segment AND k.plan=c.plan;
