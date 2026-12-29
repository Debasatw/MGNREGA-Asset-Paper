# Revision Changelog

## December 28, 2026 — Independent-Review Revision (`suggestions.md`)

### Priority 1: Essential Corrections
- **Epistemic discipline & Abstract (#1):** Rewrote the abstract to separate theoretical predictions, empirical conditional associations, structural model simulations, and unidentified causal effects; replaced over-strong wording ("confirms", "proves", "cleanest block IV", "zero collider bias") across the manuscript.
- **Unit reconciliation (#2):** Added explicit reconciliation paragraph in Section 8.1 distinguishing MIS household-day entitlements (`45.553` person-days per demanding household) from the single-earner/per-adult-equivalent consumption scale (`c* = Rs. 28,601/yr`, `Y_bar^p = Rs. 16,857/yr`) and PLFS multi-earner household consumption (`Rs. 106.6k–126.0k/yr`).
- **Exogenous asset grants & numerical transparency (#3):** Renamed Section 8.5 to *Dynamic Buffer-Stock Model with Exogenous Productive-Asset Grants*, clarifying that `V(b, z, R; A_t)` uses no endogenous `A`-grid and solves the decaying path via backward induction.
- **Extensive vs. intensive margin (#4):** Separated `Rs. 8,060/yr` (calibrated to the `-45.05%` mean-days reduction) from `Rs. 9,700/yr` (45.05% extensive-margin zero-demand exit) everywhere.
- **Notation & `phi` definition (#5):** Standardized `d_t^d` (demanded) vs. `d_t^r = min{d_t^d, R_t}` (realized) and defined composite `phi`.
- **Fiscal benchmark framing (#6):** Reframed `Rs. 21,395 (54.0%)` as *ten-year present value of simulated MGNREGA wage outlays avoided*, listing all omitted costs/benefits.

### Priority 2: Empirical & Methodological Upgrades
- **Explicit depreciated asset stocks (#7):** Added `A_{bt}(delta)` for `delta = 0.05, 0.10, 0.15` (FY 2022–25, `N = 26,872`, and LD 2020->24); Online Appendix Table F3 Panel A.
- **Unbalanced / zero-demand block sample (#8):** Audited 148 excluded non-WB blocks (`Spec A / B / C` with `ln(1+D)`); transparently reported lag attenuation/reversal (`+0.0041 / +0.0065` in `Spec C`); Online Appendix Table F3 Panel B.
- **Oster (2019) bounds (#9):** Reported unrestricted vs. fixed-budget inputs (`b_o, b_t, R^2_o, R^2_t, R_max, delta*, b*`) at `1.3x, 1.5x, 2.0x`; Online Appendix Table F1 Panel A.
- **PWL2020 IV repositioning (#10):** Highlighted weaker `F_s`, wide AR CIs, housing-deprivation exclusion caveat, and housing-convergence channel.
- **Continuous asset-composition interaction (#11):** Reported `Cat4 x NonH%` interaction (`-0.0657**` at 0%, `+0.0473` interaction, `-0.0373` at 60%, `-0.0184` at 100%) and full uncertainty; Online Appendix Table F1 Panel B.
- **Bellman grid convergence (#12):** Checked `N_b = 20, 40, 80` and `b_max = 200k, 300k, 400k` (Online Appendix Table E2 Panel A); replaced "wide untruncated grid" with "wide bounded grid with low upper-bound mass".
- **Rationing sensitivity (#13):** Varied `cap_lo = 35, 50, 65`, `r_bar = 5.0%, 10.4%, 15.0%`, and `p_11 = 0.20, 0.35, 0.50` (Online Appendix Table E2 Panel B).

### Priority 3: Appendix, Reproducibility & Presentation
- **Standalone Online Appendix (`Online_Appendix.pdf`, #14 & #16):** Moved Appendices B–D completely out of `main.pdf` (retaining Appendix A proofs in `main.pdf`) and added Appendices E–F containing all 10 requested technical/robustness items.
- **Replication package docs (#15):** Added `requirements.txt`, `CHANGELOG.md`, and updated `README.md` with retrieval dates, exact source descriptions, and public vs. non-accessible CDR boundaries.
- **Conclusion & Table 18 (#17 & #19):** Reorganized Conclusion around the 7 requested points + guiding quote; condensed Introduction contributions to 3 pillars; replaced subjective 1–5 credibility scores in Table 18 with objective evidence-type tags.

## Second Independent Review Pass (December 2026)

1. **Equation (23) & latent-demand equivalence:** Replaced `-phi * d_t^r` with `-phi * d_t^d` in Section 8.5 (`solve_dynamic_bellman.py --check-equiv` confirms `max|dV|=0.00`, `max|d^d-d^r|=0.00`, `max|db|=0`, `max|dc|=0.00`).
2. **Block-panel sample definitions:** Standardized 6,718 (6-yr balanced FY 2020–26, ₹5.77 lakh crore works), 6,409 (12-yr balanced FY 2014–26), and 5,339 (matched LD FY 2020–24) across Abstract, Intro, Section 9, Table 14, and Online Appendix Table 22; separated 255,517 GPs (31 non-freeze states) from 32-state TWFE.
3. **District vs. state inference clarity:** Removed unexplained significance stars from Abstract, Table 18, and Conclusion; added explicit district-star notes to Online Appendix Tables 26 and 28; moderated Section 9.1 wording ("sign pattern predicted", "conditional on cumulative total expenditure", "suggestive heterogeneity patterns").
4. **Bellman Table 13 / Table 25 reconciliation:** Re-ran all grid and rationing checks with unified `n_hh=8,000` and CRN seeds `2026`/`123`, reproducing Table 13 row-for-row (`31.16d`, `₹31,733`, `-3.50%`, `-13.83d`, `₹21,395`) and documenting the `b_max=300k` discrete-node non-monotonicity (`28.90d` vs. `29.55d`).
5. **Zero-demand observation reconciliation (Table 28):** Reconciled 163 zero-demand block-year rows (FY 2020–25) → 90 zero pairs in FY 2023–25 → 1 excluded (`block_code 7544`, missing FY 2021–22 lags) → exact `89` (`20,397 - 20,308`).
6. **Capital-stock & yield timing + 40-day SMM sensitivity:** Explicitly defined `A_0`, gross yield `theta = 8,060/39,650 ≈ 0.2033`, and `t=0`/`t=1` timing; added SMM re-estimation across `25, 40, 60, 80` assumed private-employment days (Online Appendix Table 25 Panel C).
7. **Consistency fixes:** Standardized weighted national exit rate to `45.05%`, updated Section 1.2 framing away from "focused causal question", polished Abstract institutional transition phrasing, and added table-to-script/seed mapping and redistribution guidance to `README.md`.

## Repository Hardening & Reproducibility Audit (December 2026, v1.0.0)

- **Repository layout & metadata:** Bundled LPPL `ecta.bst`, created `outputs/`, `tests/`, `.github/workflows/ci.yml`, `external_data/README.md`, `LICENSE` (MIT for code only), `CITATION.cff`, and SHA-256 `data/manifest.json`; untracked `__pycache__/solve_dynamic_bellman.cpython-313.pyc`.
- **Root-path & data-path fixes:** Updated `audit_and_simulate.py`, `replicate_block_panel.py`, `replicate_plfs_and_housing.py`, and `solve_dynamic_bellman.py` so `ROOT` resolves to the repository root (works from any cwd), pointing directly to `data/state_year/`, `data/derived/`, and `external_data/` with informative missing-file messages and graceful skips.
- **Econometric safeguards:** Added singular/ill-conditioned matrix checks to `invert()` and `inv()`, and documented the exact WCR bootstrap specification (`B=9,999`, seed `2026`, null imposed, studentized, Webb 6-point weights).
- **New pure-stdlib CLI routines:** Added `--smm-estimate` and `--smm-days-sensitivity` (`audit_and_simulate.py`), `--robustness` for Oster bounds, depreciated stocks, and unbalanced/zero-demand `FD(0,1,2)` (`replicate_block_panel.py`), and `--sensitivity` plus expanded `--check-equiv` (`solve_dynamic_bellman.py`).
- **`exp_dmd_gp_new.csv` clarification:** Harmonized `README.md`, `data/README.md`, and `external_data/README.md` (exported via internal SQL from MGNREGA MIS tables; publicly obtainable from MIS, kept excluded from GitHub).
- **Tests & CI:** Added pure-stdlib `unittest` suite (`tests/test_repo.py`), optional `tests/benchmark_reference.py`, and GitHub Actions workflow `.github/workflows/ci.yml`.

## Post-v1.0.0 Independent Review Amendments (December 28, 2026)

1. **Theory fixes (`main.tex` Section 4 & Appendix A):**
   - **Proposition 4 (`prop:vol`):** Fixed hand-to-mouth flaw — in static `kappa=0, b=0`, future shocks do not enter today's FOC; reformulated around *contemporaneous* risk, or *future* variance when `kappa > 0` or endogenous savings (`Section 8.5`) operate.
   - **Envelope condition (`eq:env_general`):** Derived separately for interior (`d* < R`) and rationed (`d* = R`, including `w_g * dR/ds`) regimes.
   - **FOC & KKT (`eq:foc_int`, `eq:kkt_corner`):** Wrote explicit chain-rule continuation derivative `(dV/ds')(dg/dd)`.
   - **Proposition 5 (`prop:assets`):** Replaced invalid additive derivative of `min{d*, R}` with regime-dependent derivatives (interior stock `-theta/w_g < 0`, rationed construction `dR/dI >= 0`, next-period stock `-theta/w_g < 0`).
   - **Proposition 2 (`prop:wp`) & asset-unit mapping:** Stated directly as a mean-preserving spread in private income; added mapping paragraph from completed-work counts to capital value and calibrated gross yield `theta*A_t`.
2. **Empirical & institutional wording (`main.tex`):**
   - Described `-0.0360` explicitly as a *budget-conditional composition association* noting mediator/collider risk from post-baseline cumulative expenditure.
   - Replaced Table 17 `"Clean, imprecise"` with `"Excl. unres., impr."` (exclusion restriction unresolved).
   - Relabeled Table 10 `$8,060` row as `calibrated yield` and fixed stale LaTeX comments (`Tables 14, 15, 17`; `Figs. 9, 10`).
   - Added December 24, 2026 footnote citing **Bill No. LXXX of 2026** (Rajya Sabha, *Gazette of India Extraordinary* Part II—Sec. 2; proposed amendment, *not* enacted law).
3. **Archival status fix (`Online_Appendix.tex` Table 19):** Changed `exp_dmd_gp_new.csv` to `Local SQL (excl.)`, distinguished committed vs. external/registration/archived datasets, and added IMD/2014 XLSX to `data/manifest.json`.
4. **Full script parity & machine-readable outputs:**
   - `replicate_block_panel.py`: explicit `bal_6_pos=6,718`, `bal_12_all=6,409`, `bal_12_pos=6,269`, `bal_11_pos=6,330`; implemented ALL 10 Table 14 columns + pre-trend regression (`N=6,299`), `exCat4` & 12-yr LD checks, Table 26 Panel B (`Cat4 x NonH%`), Table 27 (`PWL_2020` event study when CSV present), fixed stale `TABLE 12/13/14` print labels, and saved `outputs/block_robustness_results.json`.
   - `audit_and_simulate.py`: added convergence criterion (`tol=1e-10`) to `twoway_demean_trends()`, optional `df_abs` to `ols_cluster()`, and upgraded `--smm-estimate` to 15,000 units, two 5-parameter starts, separate 4-parameter fixed-`sigma=2.0` model, finite-difference Jacobian SEs, moment `z`-scores, convergence status, and `outputs/smm_estimation_results.json`.
   - `solve_dynamic_bellman.py`: added `solve_vfi_diag()` (iterations, residual, convergence, floor hits), `--table13-sensitivity` (`beta in {0.85,0.90,0.92}`, `delta in {0.05,0.10,0.15}`), and `outputs/bellman_table13_results.json`.
   - `replicate_plfs_and_housing.py`: narrowed docstring to match exact implementation.
5. **Tests & CI:** Strengthened `tests/test_repo.py` with VFI residual (`< 1e-6`), `floor_hits == 0`, and alternating-projection convergence tests; added end-to-end smoke test job to `.github/workflows/ci.yml`.

## Required Changes Review Pass (December 29, 2026)

1. **Structural-model consistency (`main.tex` Section 4 & Appendix A):**
   - Adopted one coherent **Option A structural transition** (`s' = g(s, d, epsilon')`) throughout the Bellman equation, FOC, KKT corner, envelope condition (explicit `dg/ds` chain rule), and Euler equation, removing the demand-independent `pi(s'|s)` mismatch.
   - Explicitly separated **ex-ante** (contemporaneous risk in Prop. 4) from **ex-post** private-income timing (`eq:opt_rule`, Table 3, SMM Tables 9–10, Bellman Table 13); clarified that `sigma_z` does not directly identify ex-ante precautionary demand.
   - Qualified **Proposition 4**'s dynamic future-volatility sign claim (`can affect` via state feedback or precautionary savings; positive sign requires stated monotonicity/non-offsetting assumptions).
2. **SMM convergence & diagonal-weighting caveats (`audit_and_simulate.py`, `main.tex`):**
   - Strengthened `_nelder_mead()` to require **both** objective spread (`f_spread < tol`) and scaled simplex diameter (`x_diam < x_tol`), returning explicit convergence flags and storing diagnostics in `outputs/smm_estimation_results.json`.
   - Stated diagonal-weighting approximation explicitly in Section 8.2 and recorded `weighting_matrix_type`, `empirical_moments`, `empirical_se`, and `w_diag` in JSON.
3. **Post-Howard Bellman residual (`solve_dynamic_bellman.py`):**
   - Updated `solve_vfi_diag()` to compute the fresh Bellman operator residual `max|T(V) - V|` *after* the final Howard policy-evaluation steps and base `converged` strictly on that final residual.
4. **Absorbed degrees of freedom & reference benchmark (`audit_and_simulate.py`, `tests/benchmark_reference.py`):**
   - Passed exact absorbed-design rank (`df_abs = 2G + T - 2 = 64` for `G=31, T=4`, `resid_df = 56`) into `run_wcr_check()`, printing both exact-rank and legacy (`n-k`) CR1 SEs transparently.
   - Extended `tests/benchmark_reference.py` to actually import and benchmark `replicate_block_panel.ols_fe()` (both district- and state-clustered SEs) alongside `ols_cluster()`.
5. **README, full robustness JSON & moderator timing (`README.md`, `replicate_block_panel.py`, `Online_Appendix.tex`):**
   - Updated README clone commands (`git clone ... && cd MGNREGA-Asset-Paper`) and added `--table13-sensitivity`.
   - Expanded `outputs/block_robustness_results.json` to save **all** robustness outputs (Table 26A Oster, Table 26B interaction, Table 27 event study or skipped status, Table 28A depreciated stocks, Table 28B unbalanced/zero-demand FD).
   - Documented Table 26B moderator window (`FY 2021-22 to FY 2024-25`, overlapping `2020->2024` outcome) explicitly as a *descriptive composition diagnostic*, not a predetermined/causal moderator.
6. **Reduced deterministic SMM test (`tests/test_repo.py`):** Added `TestSMMOptimizerReduced` (`S=500`, `max_iter=20`) exercising optimizer status, convergence flags, and finite Jacobian SEs inside CI.

## Final Follow-up Review Pass (December 29, 2026)

1. **Steady-state effective wage (`main.tex` `eq:eff_wage`):** Corrected geometric-series denominator from `1 - beta*kappa` to `1 - beta*rho_s` (convergence condition `beta*rho_s < 1`, reducing to `1 - beta` for local-linear `rho_s = 1` and `Lambda = w_bar` when `kappa = 0`).
2. **Two-sided kink KKT & rationed envelope (`main.tex` `eq:kkt_corner`, `eq:env_general`):** Added explicit left/right derivatives `L_- >= 0` and `L_+ <= 0` (`L_+ = beta E[V_{s'} g_d] - phi <= 0` ruling out rational over-demand) and included full moving-kink term `(dR_t/ds) * L_-` (wage utility, `-phi`, and `beta E[V_{s'} g_d]`) in the rationed envelope derivative.
3. **Kernel & exogenous investment path (`main.tex` Section 4):** Defined induced kernel `pi(s'|s,d) = Pr(g(s,d,eps')=s')` (reducing to `pi(s'|s)` when `g_d = 0`), replaced free `I'` with an exogenous sequence `{I_t}` and time-indexed `V_t(s,A)`.
4. **Scope of `prop:wp`, `prop:assets`, and Section 8.5:** Labeled `prop:wp` and proof as *ex-ante* precautionary demand; scoped `prop:assets`'s `-theta/w_g` derivative to the *static-state ex-post rule (`kappa=0`)*; stated explicitly in Section 8.5 that `solve_dynamic_bellman.py` implements the `kappa=0` special case (no demand-induced state feedback).
5. **Nelder–Mead final sort (`audit_and_simulate.py`):** Re-sorts the final simplex and recomputes `f_spread`/`x_diam` before returning `MAX_ITER_REACHED`, verified by deterministic unit test.
6. **VFI post-Howard stopping rule (`solve_dynamic_bellman.py`):** Evaluates fresh Bellman residual `max|T(V)-V|` after Howard steps *inside* the outer loop and stops only when `final_resid < tol`; upgraded `run_table13_sensitivity()` squeeze solves to use `solve_vfi_diag()` and report both baseline and squeeze residuals.
7. **Release validation & tests (`tests/test_repo.py`, `.github/workflows/full_validation.yml`):** Added 2 deterministic unit tests (`13/13 OK`) and a manual/release workflow for full `S=15,000` SMM estimation and Table 13 sensitivity JSON artifacts.

## Workflow, Production VFI & Global Kink Pass (December 29, 2026)

1. **Consolidated production VFI (`solve_dynamic_bellman.py`):** Delegated `solve_vfi()` directly to `solve_vfi_diag()` (default `tol=1e-8`) and updated `check_latent_equivalence()` to stop on the post-Howard Bellman residual, ensuring `main()`, `run_sensitivity()`, `run_table13_sensitivity()`, and `check_latent_equivalence()` all share one stopping criterion.
2. **Production VFI parity test (`tests/test_repo.py`):** Added `test_production_solve_vfi_matches_diag` confirming exact equality with `solve_vfi_diag()`, `resid < 1e-8`, and `floor_hits == 0` (`14/14 OK`).
3. **Strict full-validation workflow (`tests/validate_structural_outputs.py`, `.github/workflows/full_validation.yml`):** Enforced post-run validation checks for SMM convergence, bounds, finite SEs, Bellman baseline/squeeze residuals (`< 1e-8`), zero floor hits, and Table 9/13 parity; added a `compile_pdfs` job compiling both `main.tex` and `Online_Appendix.tex` and uploading PDFs as artifacts.
4. **Global over-demand kink condition (`main.tex` `eq:kkt_corner`):** Explicitly required `beta E[V_{s'} g_d] <= phi` for all `d >= R_t` to globally rule out over-demand, noting that `L_+(R_t) <= 0` alone is a local necessary condition.
5. **Workflow documentation (`README.md`):** Added a section explaining how to trigger `Full Structural Validation`, its artifacts, pass/fail criteria, and how it differs from routine `Replication CI`.

## Validated Artifact Reconciliation — Release `v1.1.0` (December 29, 2026)

1. **Table 9, Intro, Section 8.1, Table 18, and Conclusion reconciled with `smm_estimation_results.json`:** Updated headline 5-parameter Start A estimates (`c*=28.600`, `sigma_z=0.7364`, `mu_R=107.28`, `rho_R=0.5593**`, `sigma=2.2289 (SE 1.8668)`, `phi=4.17e-8`, `J=0.0828`, `p=0.773`, `|z|<=0.23`, untargeted `+0.00018`) and restricted 4-parameter estimates (`J=0.1086`, `p=0.947`).
2. **Transparent multi-start ridge note:** Replaced `"same global basin"` with exact comparison of Start A (`J=0.0828`, 111 iters) vs. Start B (`J=0.1118`, 134 iters, `sigma=2.9883 (SE 3.3864)`, untargeted `-0.00004`), noting tight agreement on `(c*, sigma_z, mu_R)` alongside modest drift in `rho_R` and weakly identified `sigma`.
3. **Table 10 provenance note:** Documented that Table 10 Panels A-B retain the archived `[28.601, 0.7405, 107.51, 0.5861, 2.3917]` draw, while re-evaluation at validated Start A keeps all CRRA counterfactuals within `0.10 pp`.
4. **Bellman tolerance & README convergence guide:** Updated `tol=10^{-6}` to `tol=10^{-8}` in Table 13 notes and Online Appendix E, and documented every convergence field (`status`, `f_spread`, `x_diam`, `resid`, `squeeze_resid`, `floor_hits`, `top_end`) in `README.md`.
5. **Global KKT qualification preserved:** Verified `main.tex` `eq:kkt_corner` retains the explicit global bound `beta E[V_{s'} g_d] <= phi` for all `d >= R_t`.
6. **Table 10 provenance & asset-grant exogeneity scope:** Explicitly framed Table 10 / Figure 6 opening as archived counterfactual benchmarks with validated Start A as a robustness check (`<= 0.10 pp` CRRA shift), and added a sentence in Section 8.5 distinguishing household-level exogeneity from endogenous government targeting/allocation.
7. **Zenodo DOI added:** Recorded persistent archive DOI `https://doi.org/10.5281/zenodo.25745802` for release `v1.1.0` in `CITATION.cff`, `README.md`, and `main.tex` Data Availability.
