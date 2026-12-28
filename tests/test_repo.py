"""
Lightweight pure-Python stdlib test suite (zero third-party dependencies).
Runs directly from any working directory:
    python3 -m unittest discover -s tests -v
"""

import csv
import hashlib
import json
import math
import os
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import audit_and_simulate as aas
import replicate_block_panel as rbp
import replicate_plfs_and_housing as rph
import solve_dynamic_bellman as sdb


class TestRepoStructureAndData(unittest.TestCase):
    def test_root_resolution(self):
        for mod in (aas, rbp, rph, sdb):
            self.assertEqual(os.path.abspath(mod.ROOT), os.path.abspath(REPO_ROOT))

    def test_manifest_sha256_and_sizes(self):
        mp = os.path.join(REPO_ROOT, "data", "manifest.json")
        self.assertTrue(os.path.exists(mp))
        with open(mp, encoding="utf-8") as mf:
            manifest = json.loads(mf.read())
        self.assertGreaterEqual(len(manifest["committed_files"]), 18)
        for item in manifest["committed_files"]:
            fp = os.path.join(REPO_ROOT, item["path"])
            self.assertTrue(os.path.exists(fp), f"Missing {fp}")
            self.assertLess(item["bytes"], 100 * 1024 * 1024, f"Exceeds 100 MB: {fp}")
            with open(fp, "rb") as df:
                actual = hashlib.sha256(df.read()).hexdigest()
            self.assertEqual(actual, item["sha256"], f"Checksum mismatch: {fp}")

    def test_block_panel_sample_sizes(self):
        byr = {}
        nonwb_states = set()
        with open(rbp.BLK_CSV, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                yr = int(r["year"])
                bc = r["block_code"]
                if "WEST BENGAL" in r["state_name"].upper():
                    continue
                nonwb_states.add(r["state_code"])
                byr.setdefault(bc, {})[yr] = float(r["dmd_p"])
        bal6_pos = sum(1 for d in byr.values() if all(y in d and d[y] > 0 for y in range(2020, 2026)))
        bal12_all = sum(1 for d in byr.values() if all(y in d for y in range(2014, 2026)))
        self.assertEqual(bal6_pos, 6718)
        self.assertEqual(bal12_all, 6409)
        self.assertGreaterEqual(len(nonwb_states), 30)


class TestEconometricSafeguards(unittest.TestCase):
    def test_invert_singular_raises(self):
        with self.assertRaises(ValueError):
            aas.invert([[1.0, 2.0], [2.0, 4.0]])
        with self.assertRaises(ValueError):
            rbp.inv([[1.0, 2.0], [2.0, 4.0]])

    def test_ols_cluster_exact_line(self):
        # y = 1 + 2*x exactly -> beta = [1, 2], R2 = 1.0
        X = [[1.0, float(i)] for i in range(1, 13)]
        y = [1.0 + 2.0 * x[1] for x in X]
        cl = [i % 4 for i in range(12)]
        beta, se, r2 = aas.ols_cluster(y, X, cl)
        self.assertAlmostEqual(beta[0], 1.0, places=9)
        self.assertAlmostEqual(beta[1], 2.0, places=9)
        self.assertAlmostEqual(r2, 1.0, places=9)
        self.assertTrue(all(math.isfinite(s) and s < 1e-8 for s in se))

    def test_ols_fe_recovers_slope(self):
        # y_{gt} = alpha_g + 3.0 * x_{gt}
        fe = [g for g in range(5) for _ in range(4)]
        x = [float((g + 1) * (t + 1) + (t % 2)) for g in range(5) for t in range(4)]
        y = [10.0 * g + 3.0 * xi for g, xi in zip(fe, x)]
        beta, sd, ss, r2 = rbp.ols_fe(y, [x], fe, fe, fe)
        self.assertAlmostEqual(beta[0], 3.0, places=9)
        self.assertAlmostEqual(r2, 1.0, places=9)
        self.assertTrue(math.isfinite(sd[0]) and math.isfinite(ss[0]))


class TestBellmanSolver(unittest.TestCase):
    def test_tauchen_rows_sum_to_one(self):
        _, Pz = sdb.tauchen(5, rho=0.60, sig_eps=0.74, m=2.0)
        for row in Pz:
            self.assertAlmostEqual(sum(row), 1.0, places=9)

    def test_vfi_convergence_and_finite_outputs(self):
        zg, Pz = sdb.tauchen(5, rho=0.60, sig_eps=0.74, m=2.0)
        rc, Pr = sdb.rat_chain(100.0, 50.0, 0.35, 0.1036)
        V, pb, pd, pc, bv, iters, resid, conv, floor_hits = sdb.solve_vfi_diag(zg, Pz, rc, Pr)
        self.assertTrue(conv, f"VFI did not converge: iters={iters}, resid={resid}")
        self.assertLess(resid, 1e-6)
        self.assertEqual(floor_hits, 0)
        for iz in range(5):
            for ir in range(2):
                for ib in range(len(bv)):
                    self.assertTrue(math.isfinite(V[iz][ir][ib]))
                    self.assertGreater(pc[iz][ir][ib], sdb.C_BAR + 10.0)
                    self.assertGreaterEqual(pd[iz][ir][ib], 0.0)
                    self.assertLessEqual(pd[iz][ir][ib], min(100.0, rc[ir]) + 1e-9)

    def test_twoway_demean_trends_converges(self):
        keys = [(s, y) for s in range(6) for y in range(4)]
        vals = [float(s * 3 + y * 2 + (s * y) % 5) for s, y in keys]
        _, iters, resid, conv = aas.twoway_demean_trends(vals, keys, return_diag=True)
        self.assertTrue(conv, f"Alternating projection failed: iters={iters}, resid={resid}")
        self.assertLess(resid, 1e-10)

    def test_latent_demand_equivalence(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            sdb.check_latent_equivalence()
        out = buf.getvalue()
        self.assertIn("max|dV|=0.00e+00", out)
        self.assertIn("max|dd-dr|=0.00e+00", out)
        self.assertIn("floor_hits=0", out)


class TestSMMOptimizerReduced(unittest.TestCase):
    def test_smm_optimizer_and_jacobian_reduced(self):
        # Fast deterministic reduced-S test (S=500) verifying stopping criteria, status, and finite Jacobian SEs
        eval_m, obj = aas._build_smm_evaluator(n_sim=500, seed=2026)
        se_data = [1.484, 0.01124, 0.02811, 0.01498, 0.12148, 0.0899]
        w_diag = [1.0 / (s * s) for s in se_data]
        th, J, it, conv, status, f_sp, x_dm = aas._nelder_mead(
            lambda t: obj(t, 16857.0, sigma_fixed=2.0),
            [28.0, 0.70, 105.0, 0.55],
            [3.0, 0.15, 8.0, 0.12],
            max_iter=20,
            tol=1e-4,
            x_tol=1e-2,
            return_diag=True,
        )
        self.assertIn(status, ("CONVERGED", "MAX_ITER_REACHED"))
        self.assertEqual(conv, status == "CONVERGED")
        self.assertTrue(math.isfinite(J) and math.isfinite(f_sp) and math.isfinite(x_dm))
        ses, ms = aas._smm_jacobian_se(eval_m, th, 16857.0, w_diag, sigma_fixed=2.0)
        self.assertEqual(len(ses), 4)
        self.assertEqual(len(ms), 6)
        self.assertTrue(all(math.isfinite(s) and s >= 0.0 for s in ses))

    def test_nelder_mead_sorts_before_max_iter_return(self):
        # Final (1st) iteration reflects worst vertex onto a better minimum; must return that best point
        def q(x):
            return (x[0] - 2.0) ** 2 + (x[1] - 2.0) ** 2
        best_x, best_f, it, conv, status, f_sp, x_dm = aas._nelder_mead(
            q, [0.5, 0.5], [1.0, 1.0], max_iter=1, tol=1e-12, x_tol=1e-12, return_diag=True
        )
        self.assertFalse(conv)
        self.assertEqual(status, "MAX_ITER_REACHED")
        self.assertAlmostEqual(best_f, q(best_x), places=12)
        self.assertLessEqual(best_f, q([0.5, 0.5]) + 1e-12)
        self.assertGreaterEqual(f_sp, 0.0)
        self.assertGreaterEqual(x_dm, 0.0)

    def test_vfi_stops_on_post_howard_residual_and_tight_limit(self):
        zg, Pz = sdb.tauchen(5, rho=0.60, sig_eps=0.74, m=2.0)
        rc, Pr = sdb.rat_chain(100.0, 50.0, 0.35, 0.1036)
        _, _, _, _, _, it1, res1, conv1, _ = sdb.solve_vfi_diag(zg, Pz, rc, Pr, max_iter=1, tol=1e-12)
        self.assertEqual(it1, 1)
        self.assertFalse(conv1)
        self.assertGreater(res1, 1e-12)

    def test_production_solve_vfi_matches_diag(self):
        zg, Pz = sdb.tauchen(5, rho=0.60, sig_eps=0.74, m=2.0)
        rc, Pr = sdb.rat_chain(100.0, 50.0, 0.35, 0.1036)
        V_prod, pb_prod, pd_prod, pc_prod, bv_prod = sdb.solve_vfi(zg, Pz, rc, Pr)
        V_diag, pb_diag, pd_diag, pc_diag, bv_diag, _, resid, conv, floor_hits = sdb.solve_vfi_diag(zg, Pz, rc, Pr)
        self.assertTrue(conv)
        self.assertLess(resid, 1e-8)
        self.assertEqual(floor_hits, 0)
        self.assertEqual(bv_prod, bv_diag)
        self.assertEqual(pb_prod, pb_diag)
        self.assertEqual(V_prod, V_diag)
        self.assertEqual(pd_prod, pd_diag)
        self.assertEqual(pc_prod, pc_diag)


if __name__ == "__main__":
    unittest.main()
