# External & Local-Only Data Directory

Files in this directory are **not** committed to GitHub (enforced via `.gitignore`). Place separately downloaded or local-only files here using the exact paths below so the replication scripts detect them automatically.

## 1. MoSPI PLFS Rural Unit-Level Microdata (Required for Table 12)
- **Source:** https://microdata.gov.in (free registration; MoSPI terms restrict redistribution).
- **Datasets:**
  - `DDI-IND-CSO-PLFS-2022-23` (July 2022–June 2023, Visit 1 CSVs)
  - `DDI-IND-CSO-PLFS-2023-24` (July 2023–June 2024, Visit 1 CSVs)
- **Expected local paths:**
  - `external_data/plfs_microdata/2022_23/Data_in_CSV/hhv1.csv` and `perv1.csv`
  - `external_data/plfs_microdata/2023_24/CSV_data_PLFS_2023_2024/hhv1.csv` and `perv1.csv`
- **Size:** ~547 MB unpacked.

## 2. Mission Antyodaya Village Housing Report 2020 (Optional for PWL2020 Housing/IV Checks)
- **Source:** https://indiadataportal.com (free login; retrieved December 2026).
- **Expected local path:** `external_data/mission_antyodaya_housing_2020/village-housing-report.csv`
- **Size:** ~64 MB CSV (~14 MB ZIP). Kept excluded to keep the repository clone lean (~20 MB).

## 3. Raw ISB India Data Portal GP Downloads (Only Needed for `--rebuild`)
- **Source:** https://indiadataportal.com (free login; retrieved December 2026).
- **Expected local paths:**
  - `external_data/Employment_Generated_download/employment-generated.csv`
  - `external_data/Work_Structure-wise_Physical__Financial___Mandays_Progress_download/work-structurewise-physical-financial-mandays-progress.csv`
- **Note:** Pre-aggregated outputs (`block_panel_2014_2025.csv`, `unit_costs_by_category.csv`, and `ma_blocklevel_2020.csv`) are already committed under `data/derived/`.

## 4. `exp_dmd_gp_new.csv` (Required Only for Section 7 / Tables 6–8 GP Rationing Analysis)
- **Provenance & status:** Exported via internal SQL access to MGNREGA MIS tables (FY 2021–22 to FY 2024–25; 255,517 balanced GPs, 31 non-freeze states; zero applicant PII). Although the underlying state/GP aggregates can be obtained from the public MGNREGA MIS portal, this specific SQL export (~54 MB) is **not redistributed** in this repository.
- **Expected local path:** `external_data/exp_dmd_gp_new.csv`
- **Behavior when absent:** `audit_and_simulate.py` skips the GP panel analysis cleanly with an informative message.
