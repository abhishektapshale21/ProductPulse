# ProductPulse
## SaaS Product & Revenue Intelligence Platform

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB) ![SQLite](https://img.shields.io/badge/SQL-SQLite-003B57) ![Power BI](https://img.shields.io/badge/Power_BI-PBIP-F2C811) ![Data](https://img.shields.io/badge/Data-Synthetic-teal)

Turn five related SaaS datasets into a trustworthy revenue and product analytics model. ProductPulse connects subscription lifecycle events, product engagement, support interactions and invoices to answer: **Are we growing? Which product capabilities drive engagement? Where might we intervene to reduce churn?**

![Verified Python preview of ProductPulse analytics, not a Power BI screenshot](assets/analytics_preview.png)

> This is a reproducible portfolio simulation, not data supplied by a real company. The preview above is rendered from verified SQL outputs; native Power BI source files are included, but opening/rendering them in Power BI Desktop remains a local acceptance test.

## Results at December 2025

| Metric | Observed value |
|---|---:|
| Month-end recurring revenue (MRR) | **$107,299** |
| Annualized run rate (ARR = 12 × MRR) | $1,287,588 |
| Active paying accounts | 751 |
| New accounts / churned accounts | 37 / 17 |
| Logo churn | 2.33% (17 / 731 opening accounts) |
| Invoiced December revenue | $106,366.56 |
| Integrations adoption | 69.51% (522 / 751 eligible) |
| 12-month cohort retention | 65.81% (485 / 737 eligible) |

Across 14,137 beginning-of-month account transitions, low prior engagement (<9 sessions) **and** a slow prior support ticket (>24 h) corresponded to 11.28% churn (29/257) versus 1.85% (197/10,665) for 9+ sessions without slow tickets. This is descriptive, and the generator intentionally embeds this association. Do not present it as real-world causal or experimental evidence.

### Recommended product actions

- Target onboarding and integration discoverability: integrations lag analytics adoption (69.5% vs 97.1%).
- Design a customer success experiment for low engagement and slow support; measure randomized incremental retention rather than claim an impact from association.
- Review age-12 retention by acquisition cohort and segment; prioritize high-value cohorts with consistently low retention.
- Publish MRR alongside invoiced revenue and explain the timing/proration difference.

## Architecture

```mermaid
flowchart LR
    A[Customers] --> E[Pandas cleaning]
    B[Subscriptions] --> E
    C[Monthly feature usage] --> E
    D[Support tickets] --> E
    F[Invoices] --> E
    E --> V[SQLite schema and integrity checks]
    V --> S[SQL reporting views]
    S --> W[Excel audit workbook and preview]
    S --> P[PBIP semantic model + DAX]
    P --> R[4 Power BI report pages]
```

## Getting started

1. **Download the source** from the repository's green **Code → Download ZIP** button and extract it into a short path (e.g. `C:\Projects\ProductPulse`).
2. **Download the dataset** [from Releases](https://github.com/abhishektapshale21/ProductPulse/releases) as `ProductPulse_Dataset.zip`, extract all five CSVs into `data/raw/`. Or use the included generator (same result with the same seed):
3. Run in the project folder (Windows PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# If you did not download the dataset:
.\.venv\Scripts\python.exe src/generate.py
.\.venv\Scripts\python.exe src/etl.py
.\.venv\Scripts\python.exe src/report.py
.\.venv\Scripts\python.exe src/build_powerbi.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_pipeline.py" -v
```

On macOS/Linux activate the virtual environment with `source .venv/bin/activate` and replace the explicit Windows interpreter with `python`.

4. Open `powerbi/ProductPulse.pbip` in current **Power BI Desktop for Windows**. The SQL mart results are embedded into the import-mode semantic model as compressed JSON, avoiding file-path and login issues. Select **Refresh**; the model should populate, then compare the Power BI results to this README. If a Power BI release rejects a report file, follow the reproducible manual import steps in the [build guide](docs/BUILD_GUIDE.md). You may manually import `powerbi/ProductPulse.theme.json` for the custom colors.

### What gets built?

- **Raw data:** five deterministic, linked CSVs; 37,805 clean records total.
- **ETL/SQL:** a normalized SQLite database with primary keys, foreign keys, explicit event dates, 11 data quality rules and reusable views.
- **Reporting layer:** 314 revenue rows, 1,256 feature rows, 839 driver rows and 4,205 cohort age rows; separate shared Month, Segment and Plan dimensions.
- **Power BI:** source-controlled PBIP, TMSL model, PBIR metadata for four pages / 32 visuals, 18 DAX measures and 11 active relationships. DAX respects filter context; latest snapshot semantics avoid adding monthly stock balances.
- **Excel:** cleaned source sheets, monthly KPI sheet, feature and driver tables, cohort matrix, formulas and charts (generated by `src/report.py`).

## Explore the project

| File | Purpose |
|---|---|
| `src/generate.py` | Synthetic data generator, seed 4217 |
| `src/etl.py` | Pandas cleaning, validation and SQLite mart export |
| `sql/schema.sql` / `sql/views.sql` | Relational schema and reusable view logic |
| `sql/analysis.sql` | Seven business queries |
| `src/report.py` | Excel and visual preview from SQL results |
| `src/build_powerbi.py` | Deterministic native Power BI project generation |
| `powerbi/ProductPulse.pbip` | Power BI Desktop project shortcut |
| `powerbi/measures.dax` | 18 reusable DAX measures, format strings |
| [Build tutorial](docs/BUILD_GUIDE.md) | Beginner steps, relational model, dashboard recreation |
| [Data dictionary](docs/DATA_DICTIONARY.md) | Dataset grains, keys, date/metric semantics |
| [25 interview questions](docs/INTERVIEW_QA.md) | Project-based answers and demonstrations |
| [Exact results](docs/results.json) | Machine-readable checked outcomes |
| `tests/test_pipeline.py` | SQL, data, PBI data and field-reference checks |

## KPI semantics and caveats

- MRR is the **month-end** sum of fixed recurring plan prices. ARR is annualized MRR, not actual future bookings. Invoices are separately prorated.
- Cancellation date is exclusive; active at EOM only if no cancellation date or later than EOM. New and churned accounts reconcile BOP to EOP. Plans are fixed; upgrades, contractions and reactivation are not modeled.
- Adoption = EOM-paying accounts with >0 feature sessions in that month / EOM-paying accounts. Cross-feature totals are feature-account exposures, not unique customers; interpret rates per feature.
- Churn analysis uses preceding-month activity and observed ticket resolution duration, not the cancellation month's usage. The simplified support feature assumes a prior-month ticket's resolution time is known before the following transition; production should use actual resolved timestamps and censor unresolved tickets.
- Cohort retention observes actual month-end status by subscription-start cohort, omitting future age cells for recent cohorts. The 12-month denominator includes only mature cohorts.
- For a realistic production model add time-varying pricing, annual billing recognition, late-arriving events, trial conversion, account hierarchies, refund policy and independent event data.

## Reproducibility and validation

The downloaded data is original simulated data, with intentionally inserted duplicates and stray whitespace. ETL trims whitespace before deduplication, rejects conflicting keys and tests relational, date, non-negative, proration, balance and exposure invariants. The included tests independently reconcile all 36 monthly results with Pandas and confirm embedded data and report field references. Five automated tests and 42 official PBIP/PBIR JSON schema validations passed. See [validation report](docs/VALIDATION.md) for boundaries.

Power BI uses the documented [PBIP](https://learn.microsoft.com/power-bi/developer/projects/projects-overview), [PBIR](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) and [TMSL model](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset) formats. Desktop runtime validation is a separate step. To validate PBIR file schemas against Microsoft's official network sources, run `python tests/validate_pbir.py`.

**Stack:** Python, Pandas, SQL (SQLite), Power BI Desktop, DAX, Excel. No cloud keys or private data required.
