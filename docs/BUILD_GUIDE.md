# Build ProductPulse step by step

**Goal:** Create a trustworthy product and revenue dashboard, understand each stage and be ready to explain it in an interview. You do not need an API, a paid Power BI service subscription or a server.

## 1. Download and inspect the data

1. Open the repository and choose **Code → Download ZIP**. Extract it to a short location, such as `C:\Projects\ProductPulse`.
2. Go to [Releases](https://github.com/abhishektapshale21/ProductPulse/releases) and download **ProductPulse_Dataset.zip**; extract exactly the five CSVs directly into `data/raw/`, not inside an extra nested folder. If the release is unavailable, run the generator in step 2. This is synthetic, deterministic simulated SaaS data, not from a commercial company.
3. Open a copy of the CSV in Excel to inspect first rows. Confirm customers, subscriptions, usage, support and invoices connect by IDs. Read the [data dictionary](DATA_DICTIONARY.md). Save changes only to a copy; avoid accidental Excel date transformations.

## 2. Install tools and create a Python environment

Install Python 3.11 or 3.12 from [python.org](https://www.python.org/downloads/), a Python IDE, and current [Power BI Desktop](https://www.microsoft.com/en-us/power-platform/products/power-bi/desktop) for Windows. SQLite ships with Python. Excel is useful for the .xlsx output; a spreadsheet viewer can open it too.

Open PowerShell in the project folder:
```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Generate data only if you did not download it:
.\.venv\Scripts\python.exe src/generate.py
```

Understand the generator: seed defines repeatable randomness; 1,200 customers acquire fixed plans across 36 months. Usage summaries by subscription-month have four nonnegative feature counts summing to sessions. Some customers cancel during later months. Prior low engagement and slow support increase synthetic cancellation probability. Invoices cover billable service days of each month.

## 3. Pandas cleaning and validation

Read `src/etl.py`, then run:
```powershell
.\.venv\Scripts\python.exe src/etl.py
```
ETL steps:
- Trim strings, remove exact duplicates and sort by business key. Why trim first? A whitespace variation must not evade deduplication.
- Fail on null or conflicting primary keys rather than choosing arbitrary duplicates.
- Parse ISO dates and preserve absent cancellation dates as missing.
- Insert into constrained SQLite tables. Foreign keys and CHECK constraints reject bad references/counts.
- Run 11 temporal, relational, revenue-proration and balance checks, then write reporting files and database.

Inspect `data/reporting/quality_report.json`: expected clean counts = 1,200 + 1,200 + 15,337 + 4,731 + 15,337 = 37,805; every failed check = 0. There are 36 duplicates removed. Modify a copy of one source date intentionally and see a validation error (restore the source afterward).

## 4. Understand SQL and see results

Open `sql/schema.sql`, `sql/views.sql`, and `sql/analysis.sql`. The actual Python script uses SQLite; no paid hosted database required. To execute a query:
```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('data/reporting/productpulse.sqlite'); print(c.execute('SELECT month, SUM(mrr) AS MRR, SUM(active_accounts) AS accounts FROM v_revenue_monthly GROUP BY month ORDER BY month DESC LIMIT 3').fetchall())"
```

### Why views instead of one giant JOIN?
A single subscription can have many invoices, tickets and usage observations. Joining all three detail tables directly multiplies rows and inflates revenue. Instead build account-month snapshots; aggregate independent facts to the proper grain; then join revenue at month × segment × plan. Each visual gets its own safe fact table.

### Calculate metrics correctly

A subscriber joining November 12 counts in November EOM if still active; a cancellation January 10 counts in January churn and not January EOM. 
- MRR = closing active subscription prices.
- ARR = MRR × 12. Invoiced revenue is not ARR or MRR.
- BOP + new − churn = EOP; revenue has the equivalent bridge because prices are fixed.
- December churn = 17/731 = 2.33%, not 17/751.
- Adoption = eligible active paying accounts using feature / eligible active paying accounts. Analytics = 729/751.
- Cohort size = accounts joining the same calendar month. At month age 12 include only cohorts with 12 elapsed months observed.

## 5. Generate Excel and visuals

```powershell
.\.venv\Scripts\python.exe src/report.py
```
Open `assets/ProductPulse_Analysis.xlsx`. Overview has linked formula KPIs and two trend charts. Inspect Monthly KPIs, Feature Adoption, Churn Drivers and Cohort Matrix, then the five cleaned data sheets. Cohort matrix future cells are blank, because we don't yet know their retention. The image `assets/analytics_preview.png` is a Python render, not a screenshot of Power BI.

## 6. Build and open the native Power BI project

```powershell
.\.venv\Scripts\python.exe src/build_powerbi.py
```
Open **powerbi/ProductPulse.pbip** in Power BI Desktop. The shortcut references the report; the report's .pbir references the semantic model by relative path. TMSL (`model.bim`) stores tables, relationships, compressed data imports and DAX; PBIR stores pages and visuals separately. It is native editable source, not a compiled .pbix. If Desktop opens a blank model immediately, select **Refresh**. Choose **View → Themes → Browse for themes** and import `powerbi/ProductPulse.theme.json` if desired.

### Manual rebuild fallback / learn from scratch

Open a **new Power BI Desktop** report and choose **Home → Get data → Text/CSV**, then import these seven files from `data/reporting/`: Month, Segment, Plan, RevenueMonthly, FeatureMonthly, ChurnDrivers, CohortRetention. Choose **Transform data** and rename queries to exact filenames without .csv; verify strings for month/segment/plan; use whole number for counts and age_months, decimal number for mrr and invoice columns. Set month as text YYYY-MM to preserve a chronological discrete axis; apply changes.

Open Model view. Create the following one-to-many relationships with single-direction dim-to-fact filtering.

| Dimension one side | Fact many side |
|---|---|
| Month[month] | RevenueMonthly[month], FeatureMonthly[month], ChurnDrivers[month] |
| Segment[segment] | All four reporting facts[segment] |
| Plan[plan] | All four reporting facts[plan] |

Do not connect Month to CohortRetention. The month dimension is a calendar snapshot selector; cohort age is a different concept. Disable accidental auto-created many-to-many relationships. Confirm 11 active relationships.

In Data/Model view, select RevenueMonthly, **New measure**, and add MRR:
```dax
MRR = 
VAR CurrentMonth = MAX('Month'[month])
RETURN CALCULATE(SUM(RevenueMonthly[mrr]),
          KEEPFILTERS('Month'[month] = CurrentMonth))
```
Then create ARR = [MRR] * 12 and Logo Churn Rate = DIVIDE([Churned Accounts], [Beginning Accounts]). Add Beginning Accounts and Churned Accounts first from `powerbi/measures.dax`. Create every named measure separately in its designated table; use stated formats. Repeat for FeatureMonthly, ChurnDrivers, CohortRetention. DAX measures are evaluated under current filter context; SQL calculates underlying counts once.

### Design four pages

1. **Revenue & retention:** Add three slicers (Month[month], Segment[segment], Plan[plan]); four KPI cards (MRR, ARR, Active Accounts, Logo Churn Rate). Draw MRR and Active Accounts line charts by Month[month]; clustered columns New/Churned Accounts by month; bar MRR by Plan. No month filter means cards display latest period while trends show all periods.
2. **Feature adoption:** Same slicers. Bar chart feature vs Adoption Rate, clustered columns segment vs Adoption Rate with feature legend, and trend line Month[month] with feature legend. Group adoption by feature; its underlying repeated denominator isn't a count of unique people across all features.
3. **Churn drivers:** Same slicers; cards Account Month Exposures, Driver Churned Accounts, Driver Churn Rate; column chart engagement bucket, support bucket legend, Driver Churn Rate; support exposure bar; line month vs Driver Churn Rate with engagement legend. These rates are descriptive account-month transitions, not a predictive model verdict.
4. **Cohort retention:** Slicers cohort, Segment, Plan (not Month); cards Month 12 Retention and Month 12 Eligible Accounts; Matrix rows cohort, columns age_months, values Retention Rate. Turn on percentage background color conditional formatting for the matrix and hide age totals if needed.

Set canvas 1280 × 720. Use blue and teal, consistent currency and percentage formatting. Check visuals react to slicers by selecting December 2025 and Starter, resetting the filters, and selecting separate cohorts. Desktop runtime must be tested locally; this project was authored and checked on Linux.

## 7. Validate and practice

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_pipeline.py" -v
# optional online JSON schema validation:
.\.venv\Scripts\python.exe tests/validate_pbir.py
```
Compare report page 1 no filters to MRR $107,299, ARR $1,287,588, 751 active, 2.33% churn; if not equal, check model relationships, aggregation and refresh. Compare feature, driver and cohort pages against `docs/results.json`. Independently run the seven queries in `sql/analysis.sql` against SQLite.

## 8. Present the project

Start with the business question, walk the interviewer from five datasets to cleaning → SQL views → semantic model → DAX and report, then show two decisions from insights. Admit the dataset is simulated and the driver association is not causal. Study the 25 project-specific interview questions in [INTERVIEW_QA.md](INTERVIEW_QA.md). Run the work yourself and explain your contribution accurately.
