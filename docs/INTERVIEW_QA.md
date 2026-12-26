# ProductPulse — 25 likely interview questions and answers

1. **Explain ProductPulse in 60 seconds.**  
   I created a reproducible analytics workflow for a simulated SaaS business. Five connected datasets represent customers, subscriptions, usage, support and prorated invoices. Pandas cleans duplicates and dates, SQLite enforces relationships and builds reporting views, and a Power BI semantic model/DAX reports revenue, feature adoption, churn and cohort retention. December 2025 snapshot shows $107,299 MRR and 751 active accounts. I recommend testing integration onboarding and support improvements, not asserting causality from synthetic data.

2. **What business problem did you solve?**  
   SaaS leaders need to know whether revenue and active accounts grow, which features customers use, and where retention may be weak. ProductPulse integrates otherwise separate operational datasets, computes consistent measures and converts them into decisions. It distinguishes recurring contract value from billed revenue.

3. **Where did the data come from?**  
   All five datasets are original simulated records from a seeded Python generator (4217), covering Jan 2023–Dec 2025. There are 1,200 customers, 1,200 subscriptions, 15,337 usage observations, 4,731 support tickets and 15,337 invoices after cleaning. No PII or commercial data. The algorithm intentionally creates churn-risk associations, so findings demonstrate methodology only.

4. **Explain the schema and grain.**  
   Customers has one customer_id row per account. Subscriptions has one subscription_id linked to one customer for this simulation. Usage is one subscription-month; support is one ticket; invoices one prorated subscription-month. The three child tables link through subscription_id. The reporting star model includes Month, Segment and Plan dimensions with four fact tables.

5. **What cleaning did you do with Pandas?**  
   I trimmed whitespace before dropping exact duplicates, checked null/conflicting business keys, parsed ISO dates, and sorted rows by key. Any conflicting duplicate raises an error rather than silently keeping the first. Numeric and relationship constraints are checked in SQL. The test output records duplicates removed per table (36 total).

6. **How did you validate the data?**  
   SQLite primary/foreign keys and CHECK/UNIQUE constraints enforce identity, references and nonnegative numbers; ETL adds 11 named tests for temporal alignment, proration, MRR/account bridges, eligible bounds and invoice coverage. Independent Python tests recompute all 36 snapshots. A failed check stops the build.

7. **Why SQLite, and could you migrate to PostgreSQL?**  
   Python's bundled SQLite makes the demo reproducible without a server. SQL views and normalized keys separate analytics from visualization. PostgreSQL can use equivalent date functions and types (for example generate_series for month_spine, DATE/NUMERIC and checked foreign keys); the exact SQL here uses SQLite date functions and is not drop-in PostgreSQL syntax.

8. **Why not join usage, support and invoices directly?**  
   Their grains differ. If a subscription has three tickets and two fact records, a broad join can create six rows and inflate revenue. I first calculate safe cohort/account-month facts and aggregate each fact to its reporting grain, such as month × segment × plan, before combining.

9. **What is MRR?**  
   Monthly Recurring Revenue is a normalized recurring monthly plan value at a defined snapshot. Here, sum fixed monthly_price of subscriptions active on month-end. December: $107,299. It is not cumulative revenue or the total of actual invoices.

10. **What is ARR?**  
    Annual Recurring Revenue is the annualized recurring run rate, here 12 × month-end MRR = $1,287,588. It is not cash received or a guarantee of next year's revenue. In a billing system with annual plans, normalize recurring contract value before calculation.

11. **Why is December billed revenue different from MRR?**  
    Invoices are prorated by the days served in the month. Some accounts start or cancel halfway through December. Month-end MRR uses full recurring monthly plan amounts for accounts still active. December invoice total is $106,366.56, not $107,299.

12. **How is logo churn computed?**  
    Opening account base denotes accounts active before month start. Logo churn = cancellation events of opening customers during month / beginning accounts. Dec 2025 = 17/731 = 2.33%. Never divide by ending accounts. Sales and cancellations reconcile 731 + 37 − 17 = 751.

13. **How do you handle cancellation dates?**  
    cancel_date is the first day not in service (exclusive). A customer is active on day d when start_date ≤ d and cancel_date is missing or later than d. For BOP the account must be active immediately before month's first day. The source generator excludes same-month joins/cancellations for simpler churn attribution.

14. **What is the MRR bridge?**  
    Beginning MRR + new MRR − lost MRR = closing MRR in this fixed-price simulation. A production bridge must include expansion and contraction MRR, discounts, reactivations and FX change. SQL verifies the simplified bridge per reporting slice.

15. **What is feature adoption and why use a denominator?**  
    Count EOM-paying accounts with more than zero sessions of a feature during that month, divided by EOM-paying accounts. Counts alone favor larger plans/segments. In December, integrations = 522/751 = 69.5%, analytics = 729/751 = 97.1%. Consider targeted integrations onboarding.

16. **What is cohort retention?**  
    Cohort = subscribers whose service begins in the same calendar month. At each elapsed month age, retained_accounts / cohort_size. At age 12, 485 of 737 eligible customers remain (65.8%). Younger cohorts cannot yet contribute to age-12, so future cells are blank, not zero.

17. **How did you analyze churn drivers without target leakage?**  
    For each transition month I use previous-month engagement (<9 sessions vs ≥9) and previous-month support slow-ticket indicator (>24 hours). Outcome = cancellation during this subsequent month, restricting to customers in the opening base. This avoids using cancellation-month activity, but production must also respect actual ticket resolved timestamps and censor observations not yet known.

18. **What were the churn-driver findings?**  
    29/257 = 11.28% for prior low usage and slow ticket vs 197/10,665 = 1.85% for stronger engagement/no slow ticket. Observations are account-month transitions. The data is simulated with this dependency by design; rates are association, not proof of a causal or commercial effect. 

19. **What did you recommend based on the findings?**  
    Run an experiment improving integrations onboarding; create a support SLA follow-up for low-usage accounts with slow tickets. Define success using subsequent retention and adoption, include a comparison group, and stratify by plan/tenure. Measure results, don't claim a churn reduction before testing.

20. **What is a SQL view? Why use it?**  
    A view is a saved logical query, a reusable interface that keeps definitions in one place. I define v_revenue_monthly, v_feature_monthly, v_churn_drivers and v_cohort_retention so the dashboard and Excel use the same data contract. Views do not automatically store rows; preaggregation/materialized tables are future scaling options.

21. **How is the Power BI model designed?**  
    It imports four marts and three dimensions (Month, Segment, Plan) with 11 one-to-many active relationships; cross-filter is one-direction. Cohort has no Month relationship because cohort age is a distinct time axis. Power BI's native model.bim and PBIR files are source-controlled. Verify report in Desktop and inspect Model view.

22. **Explain a DAX measure and filter context.**  
    A measure is calculated in the context of the current visual/filter selection; a calculated column has row context and stores per-row results. MRR computes CurrentMonth = MAX('Month'[month]), then CALCULATE(SUM(RevenueMonthly[mrr]), KEEPFILTERS('Month'[month] = CurrentMonth)). This preserves segment/plan filtering and avoids adding multiple month-end balances together.

23. **Why use DIVIDE instead of arithmetic division?**  
    DIVIDE handles zero denominators by returning blank by default. A month with no opening base has undefined churn, not meaningful 0% churn. Ratios are computed from summed numerator and denominator, not averages of row percentages.

24. **How did you use Excel?**  
    The generated workbook includes the cleaned raw sheets, SQL monthly KPI results, feature adoption, driver rates, charts and retention matrix. Formula links in Overview reference the latest monthly KPI values. Excel gives a reviewable audit/export path alongside a Power BI interactive report.

25. **How would you scale and productionize the project?**  
    Replace CSV generation with incremental ingestion from a transactional database/billing provider; define immutable event timestamps and CDC. Use PostgreSQL or warehouse, tests for uniqueness and late data, partitioning, orchestrated refresh, lineage and access controls. Model pricing changes, currency, trial lifecycle, refunds and plan changes; validate retention behavior on independent real data. For Power BI use incremental refresh, dimensional model, RLS, refresh monitoring and a controlled deployment. Prove reliability with observed data, not claims.
