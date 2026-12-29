# Replication Package: Do Public-Works Assets Reduce Reliance on Workfare?

Repository: https://github.com/Debasatw/MGNREGA-Asset-Paper  
Archived release DOI (`v1.1.0`): https://doi.org/10.5281/zenodo.25745802

> **Do Public-Works Assets Reduce Reliance on Workfare? Evidence from MGNREGA and a Dynamic Model with Administrative Rationing**  
> Debasatwa Sarma Roy — Former Consultant, Ministry of Rural Development, Government of India (`debasatw@outlook.com`)  
> Working Paper & Replication Archive (December 2026, v1.1.0)

This directory **is the repository root**. All Python scripts are pure Python 3.10+ standard library (zero third-party dependencies; see `requirements.txt`) and resolve paths relative to the script's own directory so they work from any working directory.

## Directory Layout

| Path | Description |
|---|---|
| `main.tex`, `Online_Appendix.tex`, `References.bib`, `ecta.bst` | Full LaTeX sources, 52-entry BibTeX bibliography, and bundled LPPL `ecta.bst` style file. |
| `MGNREGA_Structural_Model.pdf` | Compiled main manuscript (55 pp.; Sections 1–10, Tables 1–18, Figures 1–10, Appendix A, References). |
| `Online_Appendix.pdf` | Compiled standalone Online Appendix (11 pp.; Appendices B–F, Tables 19–28, References). |
| `audit_and_simulate.py` | State-year TWFE (Table 4), WCR bootstrap, Monte Carlo (Table 3), GP panel if `external_data/exp_dmd_gp_new.csv` exists (Tables 6–8), fixed-parameter SMM fit verification (Tables 9–10), plus `--smm-estimate` and `--smm-days-sensitivity` (Online Appendix Table 25 Panel C). |
| `replicate_block_panel.py` | 6,718-block panel dynamics & MA (2020) heterogeneity (Table 14, Fig. 8), unit costs (Table 15), IDP vs. IAR cross-walk (Table 16), 60:40 material-share bunching (Table 17, Fig. 9), plus `--robustness` (Table 26 Panel A Oster bounds; Table 28 depreciated stocks & unbalanced/zero-demand `FD(0,1,2)`) and `--rebuild` (raw 1.5 GB CSVs). |
| `replicate_plfs_and_housing.py` | Table 12 (PLFS 2022–23 & 2023–24 rural microdata; `n = 111,640` HHs) and Mission Antyodaya Village Housing Report (2020) summary (skips cleanly if external downloads are absent). |
| `solve_dynamic_bellman.py` | Dynamic buffer-stock VFI model (Section 8.5, Table 13, Fig. 7); `--table13-sensitivity` reproduces `beta in {0.85,0.90,0.92}` and `delta in {0.05,0.10,0.15}` (saves `outputs/bellman_table13_results.json`); `--check-equiv` verifies `-phi * d_t^d` vs. `-phi * d_t^r`; `--sensitivity` reproduces Table 25 Panels A–B. |
| `data/` | Committed, non-PII public aggregate inputs (`state_year/`, 112 KB; `derived/`, 18 MB) + `README.md` + SHA-256 `manifest.json`. |
| `external_data/` | Placeholder for separately downloaded or local-only files (gitignored except `README.md`). |
| `outputs/` | Directory for optional script-generated artifacts (gitignored except `.gitkeep`). |
| `tests/` | Pure-stdlib `unittest` suite (`test_repo.py`) + optional `benchmark_reference.py` for `statsmodels`/`linearmodels` users. |
| `LICENSE`, `CITATION.cff`, `CHANGELOG.md`, `.gitignore` | MIT code license (third-party data excluded), citation metadata, revision log, and ignore rules. |

## Running the Scripts

Enter the repository root after cloning:

```bash
git clone https://github.com/Debasatw/MGNREGA-Asset-Paper.git
cd MGNREGA-Asset-Paper

# Core reproducible runs (use only committed data/ files; GP skips cleanly if absent)
python3 audit_and_simulate.py
python3 replicate_block_panel.py
python3 replicate_block_panel.py --robustness
python3 solve_dynamic_bellman.py
python3 solve_dynamic_bellman.py --table13-sensitivity
python3 solve_dynamic_bellman.py --check-equiv
python3 solve_dynamic_bellman.py --sensitivity

# SMM optimization & Table 25 Panel C private-employment-days sensitivity
python3 audit_and_simulate.py --smm-estimate
python3 audit_and_simulate.py --smm-days-sensitivity

# External-data scripts (require downloads documented in external_data/README.md)
python3 replicate_plfs_and_housing.py
python3 replicate_block_panel.py --rebuild

# Run lightweight CI tests (includes reduced deterministic SMM optimizer check)
python3 -m unittest discover -s tests -v
```

### Continuous Integration vs.\ Full Structural Validation
- **Routine CI (`Replication CI`, `.github/workflows/ci.yml`):** Runs automatically on every push/PR across Python `3.11` and `3.13`. Executes the 14 pure-stdlib unit tests (including a fast reduced-`S` SMM check) and committed-data smoke tests. It does **not** run the full 15,000-unit SMM optimization or compile LaTeX PDFs.
- **Release / Manual Validation (`Full Structural Validation`, `.github/workflows/full_validation.yml`):** Trigger manually via GitHub Actions (`workflow_dispatch`) before tagging a release. Runs:
  1. `audit_and_simulate.py --smm-estimate` (`S = 15,000`, 3 runs: two 5-parameter starts plus 4-parameter `sigma = 2.0`) and `solve_dynamic_bellman.py --table13-sensitivity` (post-Howard Bellman residual `tol = 1e-8`).
  2. `tests/validate_structural_outputs.py`, which **fails the workflow** if any run fails to converge, produces non-finite/out-of-bounds parameters, hits the utility penalty floor, or drifts outside rounding tolerance of Tables 9 and 13.
  3. Clean-checkout `latexmk -pdf` compilation of `main.tex` and `Online_Appendix.tex` (with BibTeX).
  - **Artifacts uploaded:** `structural-validation-json` (`outputs/smm_estimation_results.json`, `outputs/bellman_table13_results.json`) and `compiled-manuscript-pdfs` (`main.pdf`, `Online_Appendix.pdf`).
  - **Interpreting convergence outputs in the JSON artifacts:**
    - `smm_estimation_results.json`: `status: "CONVERGED"` (`converged: true`) means Nelder–Mead satisfied **both** objective spread `f_spread < 1e-4` and scaled simplex diameter `x_diam < 1e-2` before `max_iter = 150`. Note that numerical convergence of each start does **not** guarantee identical estimates for weakly identified parameters: Start A (`J = 0.0828`, `111` iters) and Start B (`J = 0.1118`, `134` iters) agree closely on `(c*, sigma_z, mu_R)` but differ modestly on `rho_R` (`0.559` vs. `0.594`) and CRRA curvature `sigma` (`2.23` vs. `2.99`) along a flat ridge. `J` is the diagonal-weighted Hansen over-identification statistic (large `p` indicates failure to reject the moment conditions).
    - `bellman_table13_results.json`: `converged: true` and `squeeze_converged: true` require the fresh post-Howard Bellman operator residual `max|T(V) - V|` (`resid`, `squeeze_resid`) to fall strictly below `1e-8`. `floor_hits: 0` confirms no grid state enters the consumption-penalty approximation region below `C_BAR + 10`. `top_end` reports the share of simulated households at the upper savings boundary (`Rs. 200,000`).

### Wild Cluster Restricted (WCR) Bootstrap Specification
`audit_and_simulate.py:run_wcr_check()` runs `B = 9,999` replications with seed `2026`, null imposed on the restricted regression, Webb 6-point weights (`±√1.5, ±1, ±√0.5`), and studentized `t`-statistics using the exact absorbed-design rank (`df_abs = 2G + T - 2 = 64` for `G = 31, T = 4`, residual df `n - df_abs - k = 56`), printing both exact-rank and legacy (`n - k`) CR1 SEs side by side.

## Honest Replication Status & Table-to-Script Mapping

Status key: **Full** = reproduces from committed repo; **Partial** = requires separately downloaded external file (`external_data/`); **Archived** = non-replicable static snapshot (CDR access ended June 2026) or exploratory verification not yet wrapped in a single CLI call.

| Table / Figure | Analysis | Script / Flag | Required Inputs | Status |
|---|---|---|---|---|
| Table 1 (Panels A, C) | State-year & exit summary stats | `audit_and_simulate.py` | `data/state_year/` | Full |
| Table 2 | CDR administrative anomalies (189.67M applicants) | Static SQL archive | CDR PostgreSQL (ended June 2026) | Archived |
| Table 3 / Fig. 3 | Illustrative Monte Carlo simulation | `audit_and_simulate.py` | None (pure simulation) | Full |
| Table 4 / Table 5 | State-year TWFE + WCR & shift-share diagnostics | `audit_and_simulate.py` | `data/state_year/` | Full (Table 4); Partial (Table 5 Excel/2014 shares) |
| Tables 6–8 / Fig. 5 | 255,517-GP rationing panel | `audit_and_simulate.py` | `external_data/exp_dmd_gp_new.csv` | Partial (internal SQL MIS export, not committed) |
| Table 9 | SMM estimation (15k units, 2 starts, Jacobian SEs) | `audit_and_simulate.py --smm-estimate` | Hard-coded empirical moments | Full (saves `outputs/smm_estimation_results.json`) |
| Table 10 / Fig. 6 | SMM counterfactuals | `audit_and_simulate.py` (fixed-theta fit check) | Hard-coded empirical moments | Full (fixed-theta verification) |
| Table 11 | SMM fixed-parameter / material-rationing sensitivity | Separate estimation runs | Hard-coded empirical moments | Partial |
| Table 12 | PLFS 2022–24 rural microdata validation | `replicate_plfs_and_housing.py` | `external_data/plfs_microdata/` | Partial (MoSPI registration required) |
| Table 13 / Fig. 7 | Dynamic Bellman VFI, `beta`/`delta` sensitivity & 10-yr IRF | `solve_dynamic_bellman.py` & `--table13-sensitivity` | None (pure VFI; seeds `2026`/`123`) | Full (saves `outputs/bellman_table13_results.json`) |
| Table 14 / Fig. 8 | Block Panel A (Cols. 1–5), Panel B (Cols. 6–10), pre-trend & MA splits | `replicate_block_panel.py` | `data/derived/` | Full (all 10 cols + pre-trend + 12-yr check) |
| Table 15 | Category unit costs (`₹5.77L Cr.`, FY 2020–26) | `replicate_block_panel.py` | `data/derived/unit_costs_by_category.csv` | Full |
| Table 16 | IDP Cat. IV vs. IAR cross-walk & top-12 states | `replicate_block_panel.py` | `data/derived/`, `data/state_year/` | Full |
| Table 17 / Fig. 9 | 60:40 material-share bunching; RD / 2SLS / AR CIs | `replicate_block_panel.py` (bunching only) | `data/derived/`, `data/state_year/` | Full (bunching); Archived (RD / 2SLS / AR CIs) |
| Table 18 | Executive cross-tier synthesis | Manual summary table | Above results | Full |
| Online App. Tables 19–23 | Notebook audit, archival & 2014 shares | Static audit tables | Preliminary notebooks / 2014 XLSX | Archived |
| Online App. Table 24 | Tauchen `P_z` and rationing `P_R` matrices | `solve_dynamic_bellman.py` | None | Full |
| Online App. Table 25 | Panels A–B (Bellman grid/rat.) & Panel C (25–80 priv. days) | `solve_dynamic_bellman.py --sensitivity`; `audit_and_simulate.py --smm-days-sensitivity` | None | Full |
| Online App. Table 26 | Panel A: Oster bounds; Panel B: `Cat4 × NonH%` | `replicate_block_panel.py --robustness` | `data/derived/`, `data/state_year/` | Full (saves `outputs/block_robustness_results.json`) |
| Online App. Table 27 / Fig. 10 | 11-year `PWL_2020` reduced-form event study | `replicate_block_panel.py --robustness` | `external_data/mission_antyodaya_housing_2020/village-housing-report.csv` | Partial (requires MA housing CSV) |
| Online App. Table 28 | Depreciated stocks `A_{bt}(δ)` & unbalanced `FD(0,1,2)` | `replicate_block_panel.py --robustness` | `data/derived/` | Full |

## Compiling the Manuscript from a Fresh Clone

Requires TeX Live 2025 (or equivalent with `pdflatex`, `bibtex`, `lmodern`, `microtype`, `pgfplots`, `tikz`, `booktabs`, `threeparttable`, `tfrupee`, `natbib`, `hyperref`). `ecta.bst` (LPPL) is bundled directly in the repository root.

```bash
# Run from the repository root (MGNREGA-Asset-Paper/)
pdflatex main.tex && bibtex main && pdflatex main.tex && pdflatex main.tex
pdflatex Online_Appendix.tex && bibtex Online_Appendix && pdflatex Online_Appendix.tex && pdflatex Online_Appendix.tex
```

## Data Sources & Retrieval Dates

- **Committed public aggregates (`data/`, see `data/manifest.json` for SHA-256 checksums):** State-year MIS demand/offer/asset/wage CSVs, decoded `Labour_Wage_Rate.parquet`, PLFS state-year XLSX, `Data_HHs.xlsx`, pre-aggregated `block_panel_2014_2025.csv`, `unit_costs_by_category.csv`, and `ma_blocklevel_2020.csv`.
- **Excluded external / local-only data (`external_data/`, see `external_data/README.md`):**
  - `exp_dmd_gp_new.csv` (`54 MB`): Exported via internal SQL from MGNREGA MIS tables (underlying aggregates are publicly obtainable from MIS, but this SQL export is not redistributed in the repo).
  - `mission_antyodaya_housing_2020/village-housing-report.csv` (`64 MB`): ISB India Data Portal (`https://indiadataportal.com`, retrieved December 2026).
  - `plfs_microdata/` (`547 MB`): MoSPI PLFS Visit 1 unit-level CSVs FY 2022–23 (`DDI-IND-CSO-PLFS-2022-23`) and FY 2023–24 (`DDI-IND-CSO-PLFS-2023-24`, `https://microdata.gov.in`, retrieved December 2026; registration required).
  - Raw 1.5 GB ISB IDP GP CSVs (`employment-generated.csv`, `work-structurewise-...csv`).
- **Non-replicable live source:** Direct PostgreSQL access to MGNREGA's Central Data Repository (CDR) terminated in June 2026 ahead of the July 1, 2026 VB-G RAM G transition (enacted December 2025). IHDS-3 public-use microdata remained pending public release on ICPSR as of December 2026.
