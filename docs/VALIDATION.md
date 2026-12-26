# Validation report

- Generator and ETL ran successfully from the repository root.
- 5 source datasets; 37,805 cleaned records; 36 duplicate records removed.
- All 11 SQL/data quality checks returned zero failures.
- All 5 independent unittest checks passed: 36 monthly snapshot calculations, usage adoption, driver/churn and cohort reconciliation, Power BI embedded data round-trip and visual field relationship integrity.
- 42 project/report metadata documents passed Microsoft official PBIP/PBIR JSON schema validation via 10 retrieved schemas. This tests metadata structure, not rendering, role acceptance or the running Analysis Services model.
- Excel workbook opened with openpyxl; cached formulas matched $107,299 MRR, $1,287,588 ARR, 751 active, and 17/731 logo churn. Five cleaned dataset sheets were found. Preview charts visually reviewed.
- Not verified: Windows Power BI Desktop model load, M refresh, DAX runtime evaluation and visual rendering/interaction. Follow local acceptance tests in the build guide. No actual business data or outcome is claimed.
