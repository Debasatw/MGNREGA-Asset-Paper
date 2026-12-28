# Replication Input Data Directory

This directory contains only **small, public, non-PII aggregate tables** (~18.2 MB total) that can be safely redistributed alongside the replication scripts.

## Included Files

### `state_year/` (112 KB)
- `21-22_demand_offer.csv` through `24-25_demand_offer.csv` — State-year MGNREGA demand/offer MIS summaries.
- `individual_asset_report 21-22.csv` through `24-25.csv` — State-year completed individual asset reports (total and housing).
- `avg_wage_paid 20-21.csv` through `23-24.csv` — State-year average MGNREGA daily wages paid.
- `Labour_Wage_Rate.parquet` — State-year PLFS rural casual market wage rates (decoded by `audit_and_simulate.py`).
- `Unemployment and Labour Participation data statewise.xlsx` — State-year PLFS rural unemployment and LFPR.
- `Data_HHs.xlsx` — State/UT-level post-asset household exit summary table.

### `derived/` (18 MB)
- `block_panel_2014_2025.csv` — 12-year block-level panel aggregated from ISB India Data Portal CSVs (`employment-generated.csv` and `work-structurewise-physical-financial-mandays-progress.csv`).
- `unit_costs_by_category.csv` — National work-category totals and unit costs (FY 2020–21 to FY 2025–26).
- `ma_blocklevel_2020.csv` — Mission Antyodaya (2020) block-level pre-period infrastructure indicators.

## Intentionally Excluded Files (Download Separately)

The following files are **not** committed to GitHub (enforced via `.gitignore`):
1. **MoSPI PLFS unit-level microdata** (`547 MB`, FY 2022–23 `DDI-IND-CSO-PLFS-2022-23` and FY 2023–24 `DDI-IND-CSO-PLFS-2023-24`) — requires free registration at https://microdata.gov.in; redistribution is governed by MoSPI terms.
2. **Raw ISB India Data Portal downloads** (`employment-generated.csv`, `work-structurewise-physical-financial-mandays-progress.csv`, and `village-housing-report.csv`, `64 MB–1.5 GB`) — freely available with registration at https://indiadataportal.com.
3. **Archived MGNREGA CDR SQL microdata & GP-level files** (`exp_dmd_gp_new.csv`, applicant/job-card tables) — direct CDR access ended June 2026 ahead of the July 1, 2026 VB-G RAM G transition; restricted/non-redistributable.
