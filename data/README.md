# Replication Input Data Directory (`data/`)

This directory contains only **small, public, non-PII aggregate tables** (~18.2 MB total; SHA-256 checksums in `manifest.json`) that can be safely redistributed alongside the replication scripts.

## Included Files

### `state_year/` (112 KB)
- `21-22_demand_offer.csv` through `24-25_demand_offer.csv`: State-year MGNREGA demand/offer MIS summaries.
- `individual_asset_report 21-22.csv` through `24-25.csv`: State-year completed individual asset reports (total and housing).
- `avg_wage_paid 20-21.csv` through `23-24.csv`: State-year average MGNREGA daily wages paid.
- `Labour_Wage_Rate.parquet`: State-year PLFS rural casual market wage rates (decoded by `audit_and_simulate.py`).
- `Unemployment and Labour Participation data statewise.xlsx`: State-year PLFS rural unemployment and LFPR.
- `Data_HHs.xlsx`: State/UT-level post-asset household exit summary table.

### `derived/` (18 MB)
- `block_panel_2014_2025.csv`: 12-year block-level panel aggregated from ISB India Data Portal CSVs (`employment-generated.csv` and `work-structurewise-physical-financial-mandays-progress.csv`).
- `unit_costs_by_category.csv`: National work-category totals and unit costs (FY 2020–21 to FY 2025–26).
- `ma_blocklevel_2020.csv`: Mission Antyodaya (2020) block-level pre-period infrastructure indicators.

## Excluded Files

Separately downloaded, large, and local-only files belong in `external_data/` (not committed; see `../external_data/README.md`):
1. `exp_dmd_gp_new.csv` (`54 MB`): Exported via internal SQL access from MGNREGA MIS tables (underlying GP/state aggregates are obtainable from MIS, but this SQL export is not redistributed in the repository).
2. `mission_antyodaya_housing_2020/village-housing-report.csv` (`64 MB`): Download from https://indiadataportal.com.
3. `plfs_microdata/` (`547 MB`): Download with free registration from https://microdata.gov.in (redistribution governed by MoSPI terms).
4. Raw ISB India Data Portal GP CSVs (`employment-generated.csv`, `work-structurewise-physical-financial-mandays-progress.csv`).
5. Archived MGNREGA CDR PostgreSQL microdata (access terminated June 2026 ahead of the July 1, 2026 VB-G RAM G transition).
