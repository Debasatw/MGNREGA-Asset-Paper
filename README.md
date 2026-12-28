# Replication Package: Do Public-Works Assets Reduce Reliance on Workfare?

Repository: https://github.com/Debasatw/MGNREGA-Asset-Paper

This directory contains the LaTeX manuscript, compiled PDFs, bibliography, redistributable public summary datasets (`data/`), and pure-Python replication scripts (standard library only, zero third-party dependencies) for:

> **Do Public-Works Assets Reduce Reliance on Workfare? Evidence from MGNREGA and a Dynamic Model with Administrative Rationing**  
> Debasatwa Sarma Roy (December 2026)

## Contents

| File | Description |
|---|---|
| `main.tex` | Full LaTeX source (compiles cleanly with `pdflatex` + `bibtex` and `ecta.bst`). |
| `References.bib` | Verified BibTeX bibliography (51 entries, *Econometrica* style). |
| `audit_and_simulate.py` | Reproduces Sections 4, 6, 7, and 8: includes a pure-Python Snappy/dictionary Parquet decoder for `Labour_Wage_Rate.parquet`, clean TWFE + state-trends regressions (Table 4), wild cluster restricted bootstrap (`B = 9,999`, Webb 6-point weights), illustrative Monte Carlo simulation (Table 3), 255,517-GP panel analysis (Tables 6–8), and SMM estimation/counterfactuals (Tables 9–10). |
| `replicate_block_panel.py` | Reproduces Section 9 (Tables 14–17 and Figures 8–10): 6,718-block distributed-lag regressions, Mission Antyodaya (2020) heterogeneity splits, Category IV empirical unit costs (`₹5.77 lakh crore`), IDP Category IV vs. `individual_asset_report` cross-walk and top-12 state unit costs (Table 16), and the 60:40 district material-share bunching check (Table 17 / Figure 9), plus the 11-year PWL2020 event study (Figure 10). Pass `--rebuild` to regenerate the compact block/category summaries directly from the raw 1.5 GB ISB India Data Portal CSVs. |
| `replicate_plfs_and_housing.py` | Reproduces Table 12 (PLFS 2022–23 and 2023–24 rural unit-level microdata validation moments; `n = 111,640` HHs) and summarizes the Mission Antyodaya Village Housing Report (2020; `7,106` blocks, `22.59M` PMAY-G Permanent Waitlist households). |
| `solve_dynamic_bellman.py` | Solves the infinite-horizon dynamic buffer-stock VFI model (Section 8.5, Table 13, Figure 7) with exogenous decaying durable-asset grants (`t=0` construction, `t>=1` gross yield `theta*A_0=Rs.8,060/yr`) and endogenous liquid savings. Pass `--check-equiv` to verify machine-precision equivalence of `-\phi d_t^d` vs. `-\phi d_t^r`. |

## Running the Scripts

Run from the repository root (`MGNREGA Paper/`):

```bash
python3 MGNREGA_Structural_Model/audit_and_simulate.py
python3 MGNREGA_Structural_Model/replicate_block_panel.py
```

To rebuild the compact block summaries from raw downloaded India Data Portal CSVs:

```bash
python3 MGNREGA_Structural_Model/replicate_block_panel.py --rebuild
```

## Compiling the Manuscript

```bash
cd MGNREGA_Structural_Model
pdflatex main.tex && bibtex main && pdflatex main.tex && pdflatex main.tex
```

The compiled manuscript is saved as `../MGNREGA_Structural_Model.pdf`.

| `Online_Appendix.tex` / `.pdf` | Standalone Online Appendix containing Appendices B–F (preliminary audit, archival tables, 2014 baseline shares, Bellman numerical convergence & transition matrices, Oster/event-study/interaction/stock/sample robustness tables). |
| `requirements.txt` | Dependency specification (zero third-party packages; Python 3.10+ stdlib only). |
| `CHANGELOG.md` | Revision log documenting every substantive modification. |
| `.gitignore` | Excludes build artifacts, caches, credentials, raw 1+ GB downloads, CDR snapshots, and registered MoSPI PLFS microdata. |
| `data/` | Redistributable public aggregate inputs (`data/state_year/`, 112 KB; `data/derived/`, 18 MB). See `data/README.md` for inventory and excluded files. |
| `MGNREGA_Structural_Model.pdf` | Compiled main manuscript PDF (53 pp., matching `main.tex`). |

## Retrieval Dates & Public vs. Non-Accessible Data

- **Non-replicable live source (static archive only):** Direct PostgreSQL access to MGNREGA's Central Data Repository (CDR) ended in June 2026 ahead of the July 1, 2026 transition to VB-G RAM G (enacted December 2025). The November 2025 SQL snapshot (189.67M applicants) cannot be re-queried independently.
- **Publicly archived sources:** State-year MIS demand/offer/asset/wage CSVs, PLFS XLSX and decoded `Labour_Wage_Rate.parquet`, IMD rainfall PDFs, `exp_dmd_gp_new.csv`, and `Data_HHs.xlsx`.
- **ISB India Data Portal sources (free login, `https://indiadataportal.com`, retrieved December 2026):** `employment-generated.csv` (FY 2014–15 to 2025–26), `work-structurewise-physical-financial-mandays-progress.csv` (FY 2020–21 to 2025–26), Mission Antyodaya `ma_blocklevel_2020.csv`, and `mission_antyodaya_housing_2020/village-housing-report.csv`.
- **MoSPI PLFS unit-level microdata (free login, `https://microdata.gov.in`, retrieved December 2026):** Visit 1 CSVs (`hhv1.csv`, `perv1.csv`) and layout/district-code sheets for FY 2022–23 (`DDI-IND-CSO-PLFS-2022-23`) and FY 2023–24 (`DDI-IND-CSO-PLFS-2023-24`).

*(Note: IHDS-3 public-use microdata remained pending public release on ICPSR as of December 2026. Check redistribution terms before publishing registered MoSPI PLFS unit-level microdata or archived CDR records; do not upload credentials, local paths, or restricted microdata to a public GitHub repository.)*

## Table-to-Script & Seed Mapping

- **Tables 3–4, 6–11 & Figures 3, 5–6:** `audit_and_simulate.py` (seed `2026`, `B=9,999` Webb WCR, `S=15,000` SMM).
- **Table 12 (PLFS 2022–24):** `replicate_plfs_and_housing.py` (official MoSPI multipliers; `n=111,640` rural HHs).
- **Table 13, Figure 7, & Online Appendix E (Tables 24–25):** `solve_dynamic_bellman.py` (`n_hh=8,000`, seeds `2026` SS / `123` IRF; `--check-equiv` verifies `max|dV|=0.00`).
- **Tables 14–17, Figures 8–10, & Online Appendix F (Tables 26–28):** `replicate_block_panel.py` (6,718 six-year balanced blocks FY 2020–26; 6,409 12-year balanced blocks FY 2014–26; 5,339 matched long-difference blocks FY 2020–24).
