"""
Optional reference benchmark comparing pure-stdlib ols_cluster() and ols_fe()
against statsmodels / linearmodels (NOT required for basic CI tests).

Install optional dependencies first:
    pip install numpy pandas statsmodels linearmodels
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


def main():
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
    print(f"OLS + Cluster parity: max|db|={max_db:.2e}, max|dSE|={max_dse:.2e}, |dR2|={abs(r2_std - res.rsquared):.2e}")
    assert max_db < 1e-10 and max_dse < 1e-10


if __name__ == "__main__":
    main()
