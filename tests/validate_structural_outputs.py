"""
Post-run numerical validator for Full Structural Validation workflow.
Reads outputs/smm_estimation_results.json and outputs/bellman_table13_results.json
and exits non-zero if any convergence, feasibility, residual, floor-hit, or
table-parity assertion fails.
"""

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SMM_JSON = os.path.join(ROOT, "outputs", "smm_estimation_results.json")
BEL_JSON = os.path.join(ROOT, "outputs", "bellman_table13_results.json")


def validate_smm():
    with open(SMM_JSON, encoding="utf-8") as f:
        data = json.load(f)
    assert data["n_sim"] == 15000, f"Expected n_sim=15000, got {data['n_sim']}"
    runs = data["runs"]
    assert len(runs) == 3, f"Expected 3 SMM runs, got {len(runs)}"
    # Feasible bounds matching _build_smm_evaluator()
    lo_hi = [(6.0, 100.0), (0.05, 2.5), (20.0, 220.0), (-0.2, 0.98), (0.5, 6.0)]
    for r in runs:
        lbl = r["label"]
        assert r["converged"] is True and r["status"] == "CONVERGED", f"{lbl} did not converge: {r['status']}"
        assert math.isfinite(r["J"]) and r["J"] < 2.0, f"{lbl} bad J={r['J']}"
        th, se = r["theta"], r["se"]
        assert len(th) == len(se)
        for j, (v, s) in enumerate(zip(th, se)):
            assert math.isfinite(v) and math.isfinite(s) and s > 0.0, f"{lbl} param {j} non-finite/non-positive SE"
            lo, hi = lo_hi[j]
            assert lo < v < hi, f"{lbl} param {j}={v} outside ({lo}, {hi})"
        # Check Table 9 headline parameter parity within loose MC/Nelder-Mead tolerances
        assert abs(th[0] - 28.60) < 0.50, f"{lbl} c*={th[0]:.3f} far from Table 9 (28.60)"
        assert abs(th[1] - 0.741) < 0.05, f"{lbl} sig_z={th[1]:.3f} far from Table 9 (0.741)"
        assert abs(th[2] - 107.5) < 2.0, f"{lbl} mu_R={th[2]:.2f} far from Table 9 (107.5)"
        assert abs(th[3] - 0.586) < 0.10, f"{lbl} rho_R={th[3]:.3f} far from Table 9 (0.586)"
    print(f"SMM validation PASSED ({len(runs)}/3 runs CONVERGED, finite SEs, Table 9 parity OK).")


def validate_bellman():
    with open(BEL_JSON, encoding="utf-8") as f:
        rows = json.load(f)
    expected = {
        (0.90, 0.10): (31.16, 31733.0, -3.50, 21395.0),
        (0.85, 0.10): (33.39, 27519.0, -5.44, 21781.0),
        (0.92, 0.10): (29.59, 36803.0, -2.38, 20581.0),
        (0.90, 0.05): (31.16, 31733.0, -3.50, 25306.0),
        (0.90, 0.15): (31.16, 31733.0, -3.50, 18194.0),
    }
    assert len(rows) == len(expected), f"Expected {len(expected)} Bellman rows, got {len(rows)}"
    for r in rows:
        key = (r["beta"], r["delta"])
        assert key in expected, f"Unexpected spec {key}"
        assert r["converged"] is True and r["resid"] < 1e-8, f"{key} baseline resid={r['resid']}"
        assert r["squeeze_converged"] is True and r["squeeze_resid"] < 1e-8, f"{key} squeeze resid={r['squeeze_resid']}"
        assert r["floor_hits"] == 0, f"{key} floor_hits={r['floor_hits']}"
        ed, eb, ecev, epv = expected[key]
        assert abs(r["d"] - ed) < 0.05, f"{key} d={r['d']:.3f} vs {ed}"
        assert abs(r["b"] - eb) < 50.0, f"{key} b={r['b']:.1f} vs {eb}"
        assert abs(r["cev"] - ecev) < 0.05, f"{key} cev={r['cev']:.3f} vs {ecev}"
        assert abs(r["pv"] - epv) < 50.0, f"{key} pv={r['pv']:.1f} vs {epv}"
    print(f"Bellman validation PASSED ({len(rows)}/5 baseline+squeeze converged <1e-8, floor_hits=0, Table 13 parity OK).")


if __name__ == "__main__":
    validate_smm()
    validate_bellman()
