"""
Optional reference benchmark comparing pure-stdlib audit_and_simulate.ols_cluster()
and replicate_block_panel.ols_fe() against statsmodels (NOT required for basic CI tests).

Install optional dependencies first:
    pip install numpy statsmodels
Run from repository root:
    python3 tests/benchmark_reference.py
"""

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

try:
    import numpy as np
    import statsmodels.api as sm
except ImportError as exc:
    print(f"Optional benchmark skipped (missing package): {exc}")
    sys.exit(0)

import audit_and_simulate as aas
import replicate_block_panel as rbp


def test_ols_cluster():
    rng = np.random.default_rng(2026)
    n, g_cnt = 120, 20
    cl = np.repeat(np.arange(g_cnt), n // g_cnt)
    x1 = rng.normal(size=n)
    x2 = rng.normal(size=n)
    u = rng.normal(scale=0.5, size=g_cnt)[cl] + rng.normal(scale=0.8, size=n)
    y = 1.5 + 2.0 * x1 - 0.7 * x2 + u
    X = np.column_stack([np.ones(n), x1, x2])

    b_std, se_std, r2_std = aas.ols_cluster(y.tolist(), X.tolist(), cl.tolist())
    res = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": cl})

    max_db = float(np.max(np.abs(np.array(b_std) - res.params)))
    max_dse = float(np.max(np.abs(np.array(se_std) - res.bse)))
    print(f"ols_cluster parity: max|db|={max_db:.2e}, max|dSE|={max_dse:.2e}, |dR2|={abs(r2_std - res.rsquared):.2e}")
    assert max_db < 1e-10 and max_dse < 1e-10


def test_ols_fe():
    rng = np.random.default_rng(2027)
    n_st, n_d_per_st, n_obs_per_d = 6, 4, 8
    n_d = n_st * n_d_per_st
    st_cl, d_cl = [], []
    for s in range(n_st):
        for j in range(n_d_per_st):
            d = s * n_d_per_st + j
            for _ in range(n_obs_per_d):
                st_cl.append(s)
                d_cl.append(d)
    st_cl = np.array(st_cl)
    d_cl = np.array(d_cl)
    n = len(d_cl)
    x1 = rng.normal(size=n)
    x2 = rng.normal(size=n)
    fe_eff = rng.normal(scale=2.0, size=n_d)[d_cl]
    y = fe_eff + 1.8 * x1 - 0.9 * x2 + rng.normal(scale=0.6, size=n)

    b_fe, se_d_fe, se_s_fe, r2w_fe = rbp.ols_fe(y.tolist(), [x1.tolist(), x2.tolist()], d_cl.tolist(), d_cl.tolist(), st_cl.tolist())
    # Reference OLS with explicit district FE dummies (rank = n_d + 2)
    D = np.eye(n_d)[d_cl]
    Xd = np.column_stack([x1, x2, D])
    res_d = sm.OLS(y, Xd).fit(cov_type="cluster", cov_kwds={"groups": d_cl})
    res_s = sm.OLS(y, Xd).fit(cov_type="cluster", cov_kwds={"groups": st_cl})

    max_db = float(np.max(np.abs(np.array(b_fe) - res_d.params[:2])))
    # statsmodels CR1 uses (n-1)/(n-k_full) where k_full = n_d + 2, matching n - nfe - k
    max_dsed = float(np.max(np.abs(np.array(se_d_fe) - res_d.bse[:2])))
    max_dses = float(np.max(np.abs(np.array(se_s_fe) - res_s.bse[:2])))
    print(f"ols_fe parity: max|db|={max_db:.2e}, max|dSE_d|={max_dsed:.2e}, max|dSE_s|={max_dses:.2e}, r2w={r2w_fe:.4f}")
    assert max_db < 1e-10 and max_dsed < 1e-10 and max_dses < 1e-10


if __name__ == "__main__":
    test_ols_cluster()
    test_ols_fe()
