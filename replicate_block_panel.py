"""
Reproducible block-level econometric pipeline for Section 9 (Tables 14-17,
Figures 8-10, and Online Appendix Tables 26-28) of:
"Do Public-Works Assets Reduce Reliance on Workfare? Evidence from MGNREGA
and a Dynamic Model with Administrative Rationing".

Pure Python stdlib (zero third-party dependencies).
Run from the repository root (works from any working directory):
    python3 replicate_block_panel.py
    python3 replicate_block_panel.py --robustness
    python3 replicate_block_panel.py --rebuild
"""

import collections
import csv
import glob
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DERIVED = os.path.join(ROOT, "data", "derived")
DATA_STATE = os.path.join(ROOT, "data", "state_year")
EXT = os.path.join(ROOT, "external_data")
OUT = os.path.join(ROOT, "outputs")
BLK_CSV = os.path.join(DATA_DERIVED, "block_panel_2014_2025.csv")
CAT_CSV = os.path.join(DATA_DERIVED, "unit_costs_by_category.csv")
MA_CSV = os.path.join(DATA_DERIVED, "ma_blocklevel_2020.csv")
VH_CSV = os.path.join(EXT, "mission_antyodaya_housing_2020", "village-housing-report.csv")


def _require_file(path, hint=""):
    if not os.path.exists(path):
        msg = f"Required input not found: {path}"
        if hint:
            msg += f"\n  Acquisition / placement: {hint}"
        raise FileNotFoundError(msg)
    return path


def _fnum(v):
    if not v:
        return 0.0
    try:
        return float(v)
    except ValueError:
        return 0.0


def _norm_st(s):
    return (
        s.strip()
        .upper()
        .replace("&", "AND")
        .replace("ANDAMAN AND NICOBAR ISLANDS", "ANDAMAN AND NICOBAR")
        .replace("THE DADRA AND NAGAR HAVELI AND DAMAN AND DIU", "DN HAVELI AND DD")
        .replace("DADRA AND NAGAR HAVELI AND DAMAN AND DIU", "DN HAVELI AND DD")
    )


def rebuild_block_panel():
    """Stream-aggregate raw IDP GP-level CSVs (1.5 GB) into compact block summaries."""
    emp_p = os.path.join(EXT, "Employment_Generated_download", "employment-generated.csv")
    ws_p = os.path.join(
        EXT,
        "Work_Structure-wise_Physical__Financial___Mandays_Progress_download",
        "work-structurewise-physical-financial-mandays-progress.csv",
    )
    blk_meta, emp = {}, collections.defaultdict(lambda: [0.0] * 11)
    with open(emp_p, "r", encoding="utf-8-sig") as f:
        rd = csv.reader(f)
        hdr = next(rd)
        ix = {h: i for i, h in enumerate(hdr)}
        for r in rd:
            yr, bc = r[ix["year"]].strip(), r[ix["block_code"]].strip()
            if not bc or not yr:
                continue
            yi = int(yr[:4])
            if bc not in blk_meta:
                blk_meta[bc] = (
                    r[ix["state_code"]].strip(),
                    r[ix["state_name"]].strip(),
                    r[ix["district_code"]].strip(),
                    r[ix["district_name"]].strip(),
                    r[ix["block_name"]].strip(),
                )
            a = emp[(bc, yi)]
            for j, c in enumerate(
                (
                    "reg_hh",
                    "reg_pers",
                    "emp_demand_hh",
                    "emp_demand_pers",
                    "emp_offer_hh",
                    "emp_offer_pers",
                    "emp_avail_hh",
                    "emp_avail_pers",
                    "emp_avail_central_persondays",
                    "emp_avail_states_persondays",
                    "fam_completed_100_days",
                )
            ):
                a[j] += _fnum(r[ix[c]])

    cat_all = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    cat_pos = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    ws = collections.defaultdict(lambda: [0.0] * 14)
    with open(ws_p, "r", encoding="utf-8-sig") as f:
        rd = csv.reader(f)
        hdr = next(rd)
        ix = {h: i for i, h in enumerate(hdr)}
        for r in rd:
            yr, bc = r[ix["year"]].strip(), r[ix["block_code"]].strip()
            if not bc or not yr:
                continue
            yi = int(yr[:4])
            cat = r[ix["work_category"]].strip()
            comp, exp, md = _fnum(r[ix["completed_work"]]), _fnum(r[ix["expenditure_lakhs"]]), _fnum(r[ix["mandays"]])
            ca = cat_all[cat]
            ca[0] += 1; ca[1] += comp; ca[2] += exp; ca[3] += md
            if comp > 0 and exp > 0:
                cp = cat_pos[cat]
                cp[0] += 1; cp[1] += comp; cp[2] += exp; cp[3] += md
            cl, a = cat.lower(), ws[(bc, yi)]
            a[3] += comp; a[4] += exp; a[5] += md
            if "individual" in cl or "category iv" in cl:
                a[0] += comp; a[1] += exp; a[2] += md
            elif "land development" in cl:
                a[6] += comp; a[7] += exp
            elif "water conservation" in cl or "micro irrigation" in cl or "renovation of traditional water" in cl:
                a[8] += comp; a[9] += exp
            elif "drought proofing" in cl:
                a[10] += comp; a[11] += exp
            elif "rural connectivity" in cl:
                a[12] += comp; a[13] += exp

    with open(CAT_CSV, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["work_category", "gp_yr_rows", "completed_all", "exp_lakhs_all", "mandays_all", "completed_pos", "exp_lakhs_pos", "mandays_pos", "unit_cost_rs_all", "unit_cost_rs_pos"])
        for c, ca in sorted(cat_all.items(), key=lambda kv: -kv[1][0]):
            cp = cat_pos[c]
            wr.writerow([c, ca[0], ca[1], round(ca[2], 2), ca[3], cp[1], round(cp[2], 2), cp[3], round(ca[2] * 1e5 / ca[1], 1) if ca[1] > 0 else 0, round(cp[2] * 1e5 / cp[1], 1) if cp[1] > 0 else 0])

    with open(BLK_CSV, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["block_code", "year", "state_code", "state_name", "district_code", "district_name", "block_name", "reg_hh", "reg_pers", "dmd_hh", "dmd_p", "off_hh", "off_p", "av_hh", "av_p", "pd_c", "pd_s", "hh100", "cat4_comp", "cat4_exp", "cat4_md", "tot_comp", "tot_exp", "tot_md", "land_comp", "land_exp", "water_comp", "water_exp", "drought_comp", "drought_exp", "conn_comp", "conn_exp"])
        for bc, yr in sorted(emp):
            m = blk_meta[bc]
            wr.writerow([bc, yr, m[0], m[1], m[2], m[3], m[4]] + [round(x, 2) for x in emp[(bc, yr)]] + [round(x, 3) for x in ws.get((bc, yr), [0.0] * 14)])
    print(f"Rebuilt {BLK_CSV} ({len(emp)} block-years) and {CAT_CSV}.")


def d1(vals, g):
    c, s = collections.Counter(g), collections.defaultdict(float)
    for v, gi in zip(vals, g):
        s[gi] += v
    return [v - s[gi] / c[gi] for v, gi in zip(vals, g)]


def inv(M):
    k = len(M)
    A = [M[i][:] + [1.0 if i == j else 0.0 for j in range(k)] for i in range(k)]
    max_diag = max((abs(M[i][i]) for i in range(k)), default=1.0) or 1.0
    min_piv = float("inf")
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(A[r][c]))
        A[c], A[p] = A[p], A[c]
        d = A[c][c]
        if abs(d) < 1e-12 * max_diag:
            raise ValueError(f"Singular or ill-conditioned matrix at column {c} (pivot={d:.3e}, max_diag={max_diag:.3e}).")
        min_piv = min(min_piv, abs(d))
        A[c] = [x / d for x in A[c]]
        for r in range(k):
            if r != c:
                f = A[r][c]
                A[r] = [A[r][j] - f * A[c][j] for j in range(2 * k)]
    if max_diag / max(min_piv, 1e-30) > 1e10:
        raise ValueError(f"Ill-conditioned matrix (pivot ratio={max_diag / min_piv:.2e} > 1e10).")
    return [r[k:] for r in A]


def ols_fe(y_raw, X_raw, fe_g, cl_d, cl_s):
    n, k = len(y_raw), len(X_raw)
    y = d1(y_raw, fe_g)
    X = [d1(col, fe_g) for col in X_raw]
    XtX = [[sum(X[a][i] * X[b][i] for i in range(n)) for b in range(k)] for a in range(k)]
    Xty = [sum(X[a][i] * y[i] for i in range(n)) for a in range(k)]
    Xi = inv(XtX)
    beta = [sum(Xi[a][b] * Xty[b] for b in range(k)) for a in range(k)]
    res = [y[i] - sum(beta[a] * X[a][i] for a in range(k)) for i in range(n)]
    r2 = 1.0 - sum(e * e for e in res) / sum(yi * yi for yi in y)
    nfe = len(set(fe_g))

    def se(cl):
        sc = collections.defaultdict(lambda: [0.0] * k)
        for i in range(n):
            ei, s = res[i], sc[cl[i]]
            for a in range(k):
                s[a] += X[a][i] * ei
        G = len(sc)
        mt = [[sum(sc[g][a] * sc[g][b] for g in sc) for b in range(k)] for a in range(k)]
        tmp = [[sum(Xi[a][p] * mt[p][b] for p in range(k)) for b in range(k)] for a in range(k)]
        V = [[sum(tmp[a][p] * Xi[p][b] for p in range(k)) for b in range(k)] for a in range(k)]
        adj = (G / (G - 1)) * ((n - 1) / max(1, n - nfe - k))
        return [math.sqrt(max(0.0, V[a][a]) * adj) for a in range(k)]

    return beta, se(cl_d), se(cl_s), r2


def main():
    if "--rebuild" in sys.argv:
        rebuild_block_panel()

    panel, meta, byr = {}, {}, collections.defaultdict(set)
    with open(BLK_CSV) as f:
        for r in csv.DictReader(f):
            bc, yr = r["block_code"], int(r["year"])
            byr[yr].add(bc)
            if bc not in meta:
                meta[bc] = (r["state_code"], _norm_st(r["state_name"]), r["district_code"])
            panel[(bc, yr)] = {k: float(r[k]) for k in ("reg_hh", "dmd_hh", "dmd_p", "off_p", "pd_c", "pd_s", "cat4_comp", "cat4_exp", "tot_comp", "tot_exp", "tot_md")}

    wb = {meta[b][0] for b in meta if "WEST BENGAL" in meta[b][1]}
    nonwb_all = set(meta) - {b for b in meta if meta[b][0] in wb}
    bal_pos = [b for b in sorted(set.intersection(*[byr[y] for y in range(2020, 2026)]) & nonwb_all) if all(panel[(b, y)]["dmd_p"] > 0 for y in range(2020, 2026))]
    bal_12_all = sorted(set.intersection(*[byr[y] for y in range(2014, 2026)]) & nonwb_all)
    bal_12_pos = [b for b in bal_12_all if all(panel[(b, y)]["dmd_p"] > 0 for y in range(2014, 2026))]
    bal_11_pos = [b for b in bal_pos if all((b, y) in panel and panel[(b, y)]["dmd_p"] > 0 for y in range(2015, 2020))]

    print("=== BLOCK PANEL SAMPLE RETENTION (EXCL. WEST BENGAL) ===")
    print(f"  6-yr balanced FY 2020-25 (dmd_p > 0) : {len(bal_pos)} blocks")
    print(f"  12-yr balanced FY 2014-25 (present)  : {len(bal_12_all)} blocks")
    print(f"  12-yr balanced FY 2014-25 (dmd_p > 0): {len(bal_12_pos)} blocks")
    print(f"  11-yr FY 2015-25 (dmd_p > 0, LD base): {len(bal_11_pos)} blocks")

    # Helper for Table 14 Col (1) static TWFE (Block + District x Year FE approximation via block demeaning then dist-yr demeaning)
    def _twoway_blk_dy(vals, blks, dys, max_it=80, tol=1e-9):
        v = vals[:]
        for _ in range(max_it):
            v0 = v[:]
            v = d1(v, blks)
            v = d1(v, dys)
            if max(abs(v[i] - v0[i]) for i in range(len(v))) < tol:
                break
        return v

    print("\n=== TABLE 14 PANEL A: FULL COLUMNS (1)-(5) ===")
    # Col (1) Static TWFE FY 2020-24 (N=33,590)
    ys1, xs1, bs1, dys1, cds1, css1 = [], [], [], [], [], []
    for b in bal_pos:
        sc, _, dc = meta[b]
        for y in range(2020, 2025):
            ys1.append(math.log(panel[(b, y)]["dmd_p"]))
            xs1.append(math.log(1 + panel[(b, y)]["cat4_comp"]))
            bs1.append(b); dys1.append((dc, y)); cds1.append(dc); css1.append(sc)
    yd1 = _twoway_blk_dy(ys1, bs1, dys1)
    xd1 = _twoway_blk_dy(xs1, bs1, dys1)
    b1, sd1, ss1, r21 = ols_fe(yd1, [xd1], [0] * len(yd1), cds1, css1)
    print(f"  Col (1) Static 20-24 [N={len(yd1)}, R2w={r21:.3f}]: Cat4_t={b1[0]:+.4f} (SE_d={sd1[0]:.4f}, SE_s={ss1[0]:.4f})")

    # Col (2)-(3) FD(0,1,2) FY 2023-25 (N=20,154)
    yv, x0, x1, x2, xe, fg, cd, cs = [], [], [], [], [], [], [], []
    for b in bal_pos:
        sc, _, dc = meta[b]
        for y in range(2023, 2026):
            yv.append(math.log(panel[(b, y)]["dmd_p"]) - math.log(panel[(b, y - 1)]["dmd_p"]))
            x0.append(math.log(1 + panel[(b, y)]["cat4_comp"]) - math.log(1 + panel[(b, y - 1)]["cat4_comp"]))
            x1.append(math.log(1 + panel[(b, y - 1)]["cat4_comp"]) - math.log(1 + panel[(b, y - 2)]["cat4_comp"]))
            x2.append(math.log(1 + panel[(b, y - 2)]["cat4_comp"]) - math.log(1 + panel[(b, y - 3)]["cat4_comp"]))
            xe.append(math.log(1 + panel[(b, y)]["tot_exp"]) - math.log(1 + panel[(b, y - 1)]["tot_exp"]))
            fg.append((dc, y)); cd.append(dc); cs.append(sc)
    b2, sd2, ss2, r22 = ols_fe(yv, [x0, x1, x2], fg, cd, cs)
    print(f"  Col (2) FD(0,1,2)    [N={len(yv)}, R2w={r22:.3f}]: t={b2[0]:+.4f} ({sd2[0]:.4f}/{ss2[0]:.4f}), t-1={b2[1]:+.4f} ({sd2[1]:.4f}/{ss2[1]:.4f}), t-2={b2[2]:+.4f} ({sd2[2]:.4f}/{ss2[2]:.4f})")
    b3, sd3, ss3, r23 = ols_fe(yv, [x0, x1, x2, xe], fg, cd, cs)
    print(f"  Col (3) FD+Exp       [N={len(yv)}, R2w={r23:.3f}]: t={b3[0]:+.4f} ({sd3[0]:.4f}/{ss3[0]:.4f}), t-1={b3[1]:+.4f} ({sd3[1]:.4f}/{ss3[1]:.4f}), Exp={b3[3]:+.4f}")

    # Col (4)-(5) Lead-Lag FY 2022-24 (N=20,154)
    yl, xl_f, xl_0, xl_1, xl_e, fgl, cdl, csl = [], [], [], [], [], [], [], []
    for b in bal_pos:
        sc, _, dc = meta[b]
        for y in range(2022, 2025):
            yl.append(math.log(panel[(b, y)]["dmd_p"]) - math.log(panel[(b, y - 1)]["dmd_p"]))
            xl_f.append(math.log(1 + panel[(b, y + 1)]["cat4_comp"]) - math.log(1 + panel[(b, y)]["cat4_comp"]))
            xl_0.append(math.log(1 + panel[(b, y)]["cat4_comp"]) - math.log(1 + panel[(b, y - 1)]["cat4_comp"]))
            xl_1.append(math.log(1 + panel[(b, y - 1)]["cat4_comp"]) - math.log(1 + panel[(b, y - 2)]["cat4_comp"]))
            xl_e.append(math.log(1 + panel[(b, y)]["tot_exp"]) - math.log(1 + panel[(b, y - 1)]["tot_exp"]))
            fgl.append((dc, y)); cdl.append(dc); csl.append(sc)
    b4, sd4, ss4, r24 = ols_fe(yl, [xl_f, xl_0, xl_1], fgl, cdl, csl)
    print(f"  Col (4) Lead-Lag     [N={len(yl)}, R2w={r24:.3f}]: t+1={b4[0]:+.4f} ({sd4[0]:.4f}/{ss4[0]:.4f}), t={b4[1]:+.4f}, t-1={b4[2]:+.4f}")
    b5, sd5, ss5, r25 = ols_fe(yl, [xl_f, xl_0, xl_1, xl_e], fgl, cdl, csl)
    print(f"  Col (5) LL+Exp       [N={len(yl)}, R2w={r25:.3f}]: t+1={b5[0]:+.4f} ({sd5[0]:.4f}/{ss5[0]:.4f}), t={b5[1]:+.4f}, Exp={b5[3]:+.4f}")

    # Pre-trend regression: 2015-19 demand growth on future 2020-24 Cat4 intensity (N=6,299)
    pt_b = [b for b in bal_11_pos if (sum(panel[(b, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0) >= 50]
    py, px, pfg, pcd, pcs = [], [], [], [], []
    for bk in pt_b:
        sc, _, dc = meta[bk]
        reg = sum(panel[(bk, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0
        py.append(math.log(panel[(bk, 2019)]["dmd_p"]) - math.log(panel[(bk, 2015)]["dmd_p"]))
        px.append(math.log(1 + 100 * sum(panel[(bk, y)]["cat4_comp"] for y in range(2020, 2024)) / reg))
        pfg.append(dc); pcd.append(dc); pcs.append(sc)
    bp, sdp, ssp, _ = ols_fe(py, [px], pfg, pcd, pcs)
    print(f"  Pre-trend 15-19      [N={len(py)}]: future Cat4={bp[0]:+.4f} (SE_d={sdp[0]:.4f}, SE_s={ssp[0]:.4f})")

    # Table 14 Panel B (Cols 6-10) + Mission Antyodaya (2020) heterogeneity
    ma = {}
    with open(MA_CSV, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            vs = _fnum(r.get("villages_surveyed", ""))
            if vs > 0:
                ma[r["block_code"].strip()] = {
                    "bank": _fnum(r.get("bank", "")) / vs,
                    "road": _fnum(r.get("all_weather_road", "")) / vs,
                    "elec12": _fnum(r.get("elec_domes_12hrs", "")) / vs,
                    "tap100": _fnum(r.get("tap_100", "")) / vs,
                    "mandi": _fnum(r.get("mandi", "")) / vs,
                    "lnhh": math.log(1 + _fnum(r.get("tot_hh", ""))),
                }
    ld_blks = [b for b in bal_11_pos if b in ma and (sum(panel[(b, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0) >= 50]
    ld_12_blks = [b for b in bal_12_pos if b in ma and (sum(panel[(b, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0) >= 50]
    print(f"  LD matched (11-yr base)={len(ld_blks)} | LD matched (strict 12-yr base)={len(ld_12_blks)}")

    def run_ld(lbl, bset, dep="dmd_p", y_end=2024, exp_mode="tot"):
        yv, fg, cd, cs = [], [], [], []
        xs = [[] for _ in range(9)]
        for bk in bset:
            sc, _, dc = meta[bk]
            if dep == "pd":
                v0, v1 = panel[(bk, 2020)]["pd_c"] + panel[(bk, 2020)]["pd_s"], panel[(bk, y_end)]["pd_c"] + panel[(bk, y_end)]["pd_s"]
                if v0 <= 0 or v1 <= 0:
                    continue
                yv.append(math.log(v1) - math.log(v0))
            else:
                v0, v1 = panel[(bk, 2020)][dep], panel[(bk, y_end)][dep]
                if v0 <= 0 or v1 <= 0:
                    continue
                yv.append(math.log(v1) - math.log(v0))
            reg = sum(panel[(bk, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0
            m = ma[bk]
            if exp_mode == "excat4":
                exp_val = math.log(1 + 100 * max(0.0, sum(panel[(bk, y)]["tot_exp"] - panel[(bk, y)]["cat4_exp"] for y in range(2020, y_end))) / reg)
            else:
                exp_val = math.log(1 + 100 * sum(panel[(bk, y)]["tot_exp"] for y in range(2020, y_end)) / reg)
            vals = [math.log(1 + 100 * sum(panel[(bk, y)]["cat4_comp"] for y in range(2020, y_end)) / reg), math.log(panel[(bk, 2019)]["dmd_p"]) - math.log(panel[(bk, 2015)]["dmd_p"]), exp_val, m["bank"], m["road"], m["elec12"], m["tap100"], m["mandi"], m["lnhh"]]
            for j, v in enumerate(vals):
                xs[j].append(v)
            fg.append(dc); cd.append(dc); cs.append(sc)
        b_h, sd_h, ss_h, r2_h = ols_fe(yv, xs, fg, cd, cs)
        print(f"  {lbl:22s} N={len(yv):4d}: b={b_h[0]:+.4f} (SE_d={sd_h[0]:.4f}, t={b_h[0]/sd_h[0]:+.2f} | SE_s={ss_h[0]:.4f}, t={b_h[0]/ss_h[0]:+.2f}) R2w={r2_h:.3f}")
        return {"label": lbl, "N": len(yv), "b": b_h[0], "se_d": sd_h[0], "se_s": ss_h[0], "r2w": r2_h}

    print("\n=== TABLE 14 PANEL B: COLS (6)-(10) & MA (2020) HETEROGENEITY ===")
    ld_out = []
    ld_out.append(run_ld("Col (6) 20->24 D_p", ld_blks))
    ld_out.append(run_ld("Col (7) 20->24 D_HH", ld_blks, dep="dmd_hh"))
    ld_out.append(run_ld("Col (8) 20->24 PD", ld_blks, dep="pd"))
    ld_out.append(run_ld("Col (9) 20->25 D_p", ld_blks, y_end=2025))
    ld_out.append(run_ld("Col (10) Excl. KA", [b for b in ld_blks if "KARNATAKA" not in meta[b][1]]))
    ld_out.append(run_ld("Check: 12-yr LD base", ld_12_blks))
    ld_out.append(run_ld("Check: Exp excl Cat4", ld_blks, exp_mode="excat4"))
    for col in ("bank", "road", "elec12"):
        med = statistics.median(ma[bk][col] for bk in ld_blks)
        run_ld(f"Low {col} (<={med:.2f})", [bk for bk in ld_blks if ma[bk][col] <= med])
        run_ld(f"High {col} (>{med:.2f})", [bk for bk in ld_blks if ma[bk][col] > med])

    # Table 15 summary
    with open(CAT_CSV) as f:
        rows = list(csv.DictReader(f))
    tot_e = sum(float(r["exp_lakhs_all"]) for r in rows)
    tot_c = sum(float(r["completed_all"]) for r in rows)
    c4 = [r for r in rows if "Individual" in r["work_category"]][0]
    print(f"\n=== TABLE 15: UNIT COSTS (FY 2020-26) ===\n  All works: {int(tot_c):,} completed, Rs.{tot_e/100:,.1f} Cr | Cat IV: {int(float(c4['completed_all'])):,} completed, Rs.{float(c4['exp_lakhs_all'])/100:,.1f} Cr (Rs.{float(c4['unit_cost_rs_all']):,.0f}/work)")

    # Table 17 / Figure 9: 60:40 District Material-Share Density
    wage = {}
    for fp in sorted(glob.glob(os.path.join(DATA_STATE, "avg_wage_paid *.csv"))):
        with open(fp, "r", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh); next(rd)
            for r in rd:
                st = r[1].strip().upper()
                if st not in ("DN HAVELI AND DD", "LAKSHADWEEP", "TOTAL", ""):
                    wage[(st, int(os.path.basename(fp).split()[-1][:2]) + 2000)] = float(r[15])
    de, dm, dst = collections.defaultdict(float), collections.defaultdict(float), {}
    for b in bal_pos:
        sc, sn, dc = meta[b]; dst[dc] = sn
        for y in range(2020, 2024):
            de[(dc, y)] += panel[(b, y)]["tot_exp"] * 1e5
            dm[(dc, y)] += panel[(b, y)]["tot_md"]
    dmat = [1.0 - (dm[k] * wage[(dst[k[0]], k[1])]) / de[k] for k in de if de[k] > 0 and (dst[k[0]], k[1]) in wage]
    lo = sum(1 for v in dmat if 0.35 <= v < 0.40)
    hi = sum(1 for v in dmat if 0.40 <= v < 0.45)
    print(f"\n=== TABLE 17 / FIG 9: 60:40 MATERIAL SHARE (n={len(dmat)} dist-yrs) ===\n  [0.35,0.40)={lo}, [0.40,0.45)={hi} ({100*(hi-lo)/lo:+.1f}%)")

    # Table 16 (Cross-walk & Top-12 State Unit Costs, FY 2021-24, excl. WB)
    c4_st, ex_st = collections.defaultdict(float), collections.defaultdict(float)
    for b in panel:
        bc, yr = b
        st = meta[bc][1]
        if yr < 2021 or yr > 2024 or "WEST BENGAL" in st or st in ("DN HAVELI AND DD", "LAKSHADWEEP"):
            continue
        c4_st[st] += panel[b]["cat4_comp"]
        ex_st[st] += panel[b]["cat4_exp"] / 100.0
    it_st, inh_st = collections.defaultdict(float), collections.defaultdict(float)
    for fp in sorted(glob.glob(os.path.join(DATA_STATE, "individual_asset_report *.csv"))):
        with open(fp, "r", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                st = _norm_st(r.get("States", ""))
                if st in ("TOTAL", "", "WEST BENGAL", "DN HAVELI AND DD", "LAKSHADWEEP"):
                    continue
                if st == "TELENGANA":
                    st = "TELANGANA"
                tot = _fnum(r["Total"])
                h = _fnum(r["Rural Housing and Related Works(2)"])
                it_st[st] += tot
                inh_st[st] += tot - h
    tot_c4, tot_ex = sum(c4_st.values()), sum(ex_st.values())
    tot_it, tot_inh = sum(it_st.values()), sum(inh_st.values())
    print(f"\n=== TABLE 16: IDP CAT IV vs IAR (FY 21-24, excl. WB) ===")
    print(f"  IDP Cat IV: {int(tot_c4):,} works, Rs.{tot_ex:,.1f} Cr (UC Rs.{tot_ex*1e7/tot_c4:,.0f})")
    print(f"  IAR Total:  {int(tot_it):,} (Non-H {100*tot_inh/tot_it:.1f}%, IAR/IDP {100*tot_it/tot_c4:.2f}%)")
    for st, w in sorted(c4_st.items(), key=lambda kv: -kv[1])[:12]:
        e = ex_st[st]
        uc = e * 1e7 / w
        nhp = 100.0 * inh_st[st] / it_st[st] if it_st[st] > 0 else 0.0
        print(f"  {st:16s}: {w/1e6:5.2f}M | Rs.{e:8.1f} Cr | UC Rs.{uc:6,.0f} | IAR={int(it_st[st]):7,} ({nhp:4.1f}% NH)")


def run_robustness(panel, meta, bal_pos, ld_blks, ma):
    """Reproduce Online Appendix Tables 26 (Oster + interaction), 27 (PWL2020 ES), and 28 (stocks + unbalanced)."""
    print("\n=== ONLINE APPENDIX TABLE 26 PANEL A: OSTER (2019) BOUNDS ===")
    yv, x_c4, x_pre, x_exp, fg, cd, cs = [], [], [], [], [], [], []
    m_cols = [[] for _ in range(6)]
    for bk in ld_blks:
        sc, _, dc = meta[bk]
        reg = sum(panel[(bk, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0
        m = ma[bk]
        yv.append(math.log(panel[(bk, 2024)]["dmd_p"]) - math.log(panel[(bk, 2020)]["dmd_p"]))
        x_c4.append(math.log(1 + 100 * sum(panel[(bk, y)]["cat4_comp"] for y in range(2020, 2024)) / reg))
        x_pre.append(math.log(panel[(bk, 2019)]["dmd_p"]) - math.log(panel[(bk, 2015)]["dmd_p"]))
        x_exp.append(math.log(1 + 100 * sum(panel[(bk, y)]["tot_exp"] for y in range(2020, 2024)) / reg))
        for j, k in enumerate(("bank", "road", "elec12", "tap100", "mandi", "lnhh")):
            m_cols[j].append(m[k])
        fg.append(dc); cd.append(dc); cs.append(sc)
    rob_out = {
        "table26a_oster": [],
        "table26b_interaction": None,
        "table27_pwl_event_study": {"status": "skipped_missing_external_file", "path": VH_CSV, "reference_year": "FY 2019-20", "results": []},
        "table28a_depreciated_stocks": [],
        "table28b_unbalanced_fd": {"zero_demand_rows_fy2020_25": 0, "specs": []},
    }
    b_un, _, _, r_un = ols_fe(yv, [x_c4], fg, cd, cs)
    b_fb, _, _, r_fb = ols_fe(yv, [x_c4, x_exp], fg, cd, cs)
    b_fl, _, _, r_fl = ols_fe(yv, [x_c4, x_pre, x_exp] + m_cols, fg, cd, cs)
    for lbl, bo, ro in [("Unrestricted", b_un[0], r_un), ("Fixed budget", b_fb[0], r_fb)]:
        for mult in (1.3, 1.5, 2.0):
            rmax = mult * r_fl
            delta_s = (b_fl[0] * (rmax - r_fl)) / ((bo - b_fl[0]) * (r_fl - ro)) if abs(bo - b_fl[0]) > 1e-12 else 0.0
            b_star = b_fl[0] - 1.0 * (bo - b_fl[0]) * ((rmax - r_fl) / max(r_fl - ro, 1e-12))
            print(f"  {lbl:13s} Rmax={mult}x ({rmax:.4f}): b_o={bo:+.4f} (R2={ro:.5f}), b_t={b_fl[0]:+.4f} (R2={r_fl:.5f}), delta*={delta_s:+.2f}, b*(1)={b_star:+.4f}")
            rob_out["table26a_oster"].append({"comparison": lbl, "N": len(yv), "n_districts": len(set(cd)), "n_states": len(set(cs)), "rmax_mult": mult, "rmax": rmax, "beta_short": bo, "r2_short": ro, "beta_full": b_fl[0], "r2_full": r_fl, "delta_star": delta_s, "beta_star_d1": b_star})

    print("\n=== ONLINE APPENDIX TABLE 28 PANEL A: DEPRECIATED ASSET STOCKS (FY 2022-25) ===")
    for delta in (0.05, 0.10, 0.15):
        for add_exp in (False, True):
            ya, xf, xs, xe, fga, cda, csa = [], [], [], [], [], [], []
            for b in bal_pos:
                sc, _, dc = meta[b]
                A = {}
                for y in range(2020, 2026):
                    prev = A[y - 1] if (y - 1) in A else 0.0
                    A[y] = (1.0 - delta) * prev + panel[(b, y)]["cat4_comp"]
                for y in range(2022, 2026):
                    ya.append(math.log(panel[(b, y)]["dmd_p"]) - math.log(panel[(b, y - 1)]["dmd_p"]))
                    xf.append(math.log(1 + panel[(b, y)]["cat4_comp"]) - math.log(1 + panel[(b, y - 1)]["cat4_comp"]))
                    xs.append(math.log(1 + A[y - 1]) - math.log(1 + (A[y - 2] if (y - 2) in A else 0.0)))
                    xe.append(math.log(1 + panel[(b, y)]["tot_exp"]) - math.log(1 + panel[(b, y - 1)]["tot_exp"]))
                    fga.append((dc, y)); cda.append(dc); csa.append(sc)
            Xr = [xf, xs, xe] if add_exp else [xf, xs]
            bt, sdt, sst, r2s = ols_fe(ya, Xr, fga, cda, csa)
            print(f"  delta={delta:.2f} {'+Exp' if add_exp else 'noExp'}: flow={bt[0]:+.4f} ({sdt[0]:.4f}/{sst[0]:.4f}) | stock={bt[1]:+.4f} ({sdt[1]:.4f}/{sst[1]:.4f})")
            rob_out["table28a_depreciated_stocks"].append({"delta": delta, "controls_exp": add_exp, "N": len(ya), "n_blocks": len(bal_pos), "n_districts": len(set(cda)), "n_states": len(set(csa)), "r2w": r2s, "flow_b": bt[0], "flow_se_d": sdt[0], "flow_se_s": sst[0], "stock_b": bt[1], "stock_se_d": sdt[1], "stock_se_s": sst[1]})

    print("\n=== ONLINE APPENDIX TABLE 28 PANEL B: UNBALANCED & ZERO-DEMAND FD(0,1,2) RECONCILIATION ===")
    nonwb_blks = sorted(b for b in meta if "WEST BENGAL" not in meta[b][1])
    z_20_25 = sum(1 for b in nonwb_blks for y in range(2020, 2026) if (b, y) in panel and panel[(b, y)]["dmd_p"] == 0)
    rob_out["table28b_unbalanced_fd"]["zero_demand_rows_fy2020_25"] = z_20_25
    for spec_name, require_bal, allow_zero in [
        ("Spec A: Bal >0, ln D", True, False),
        ("Spec B: Unbal >0, ln D", False, False),
        ("Spec C: Unbal all, ln(1+D)", False, True),
    ]:
        ys, x0s, x1s, x2s, fgs, cds, css = [], [], [], [], [], [], []
        b_used = set()
        for b in (bal_pos if require_bal else nonwb_blks):
            sc, _, dc = meta[b]
            for y in range(2023, 2026):
                if not all((b, yy) in panel for yy in (y, y - 1, y - 2, y - 3)):
                    continue
                d0, d1_ = panel[(b, y)]["dmd_p"], panel[(b, y - 1)]["dmd_p"]
                if not allow_zero and (d0 <= 0 or d1_ <= 0):
                    continue
                ys.append((math.log(1 + d0) - math.log(1 + d1_)) if allow_zero else (math.log(d0) - math.log(d1_)))
                x0s.append(math.log(1 + panel[(b, y)]["cat4_comp"]) - math.log(1 + panel[(b, y - 1)]["cat4_comp"]))
                x1s.append(math.log(1 + panel[(b, y - 1)]["cat4_comp"]) - math.log(1 + panel[(b, y - 2)]["cat4_comp"]))
                x2s.append(math.log(1 + panel[(b, y - 2)]["cat4_comp"]) - math.log(1 + panel[(b, y - 3)]["cat4_comp"]))
                fgs.append((dc, y)); cds.append(dc); css.append(sc); b_used.add(b)
        bt, sdt, sst, r2u = ols_fe(ys, [x0s, x1s, x2s], fgs, cds, css)
        print(f"  {spec_name:26s} N={len(ys):5d}: t={bt[0]:+.4f} ({sdt[0]:.4f}) | t-1={bt[1]:+.4f} ({sdt[1]:.4f}) | t-2={bt[2]:+.4f} ({sdt[2]:.4f})")
        rob_out["table28b_unbalanced_fd"]["specs"].append({"spec": spec_name, "N": len(ys), "n_blocks": len(b_used), "n_districts": len(set(cds)), "n_states": len(set(css)), "r2w": r2u, "b_t0": bt[0], "se_d0": sdt[0], "se_s0": sst[0], "b_t1": bt[1], "se_d1": sdt[1], "se_s1": sst[1], "b_t2": bt[2], "se_d2": sdt[2], "se_s2": sst[2]})
    print(f"  Total non-WB zero-demand rows (FY 2020-25): {z_20_25} (see Table 28 notes for 90 -> 89 reconciliation).")

    print("\n=== ONLINE APPENDIX TABLE 26 PANEL B: CONTINUOUS Cat4 x NonH% INTERACTION ===")
    it_st, inh_st = collections.defaultdict(float), collections.defaultdict(float)
    for fp in sorted(glob.glob(os.path.join(DATA_STATE, "individual_asset_report *.csv"))):
        with open(fp, "r", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                st = _norm_st(r.get("States", ""))
                if st in ("TOTAL", "", "WEST BENGAL", "DN HAVELI AND DD", "LAKSHADWEEP"):
                    continue
                if st == "TELENGANA":
                    st = "TELANGANA"
                tot = _fnum(r["Total"])
                it_st[st] += tot
                inh_st[st] += tot - _fnum(r["Rural Housing and Related Works(2)"])
    nh_sh = {st: inh_st[st] / it_st[st] for st in it_st if it_st[st] > 0}
    iy, ic4, iint, ipre, iexp, ifg, icd, ics = [], [], [], [], [], [], [], []
    im = [[] for _ in range(6)]
    for bk in ld_blks:
        sc, sn, dc = meta[bk]
        if sn == "ANDHRA PRADESH" or sn not in nh_sh or it_st[sn] < 50:
            continue
        reg = sum(panel[(bk, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0
        c4v = math.log(1 + 100 * sum(panel[(bk, y)]["cat4_comp"] for y in range(2020, 2024)) / reg)
        m = ma[bk]
        iy.append(math.log(panel[(bk, 2024)]["dmd_p"]) - math.log(panel[(bk, 2020)]["dmd_p"]))
        ic4.append(c4v); iint.append(c4v * nh_sh[sn])
        ipre.append(math.log(panel[(bk, 2019)]["dmd_p"]) - math.log(panel[(bk, 2015)]["dmd_p"]))
        iexp.append(math.log(1 + 100 * sum(panel[(bk, y)]["tot_exp"] for y in range(2020, 2024)) / reg))
        for j, k in enumerate(("bank", "road", "elec12", "tap100", "mandi", "lnhh")):
            im[j].append(m[k])
        ifg.append(dc); icd.append(dc); ics.append(sc)
    bi, sdi, ssi, r2i = ols_fe(iy, [ic4, iint, ipre, iexp] + im, ifg, icd, ics)
    print(f"  N={len(iy)}, R2w={r2i:.4f} | Cat4(0%)={bi[0]:+.4f} (SE_d={sdi[0]:.4f}, SE_s={ssi[0]:.4f}) | Cat4xNonH%={bi[1]:+.4f} (SE_d={sdi[1]:.4f}, SE_s={ssi[1]:.4f})")
    print(f"  Implied slope: 60%={bi[0]+0.6*bi[1]:+.4f} | 100%={bi[0]+bi[1]:+.4f}")

    if not os.path.exists(VH_CSV):
        print(f"\n  [Skipped] Table 27 (PWL2020 event study): {VH_CSV} not found (download separately; see external_data/README.md).")
    else:
        print("\n=== ONLINE APPENDIX TABLE 27: 11-YEAR PWL_2020 EVENT STUDY (REF = FY 2019-20) ===")
        rob_out["table27_pwl_event_study"]["status"] = "computed"
        pwl = collections.defaultdict(float)
        with open(VH_CSV, encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                bc = r["block_code"].strip()
                if bc:
                    pwl[bc] += _fnum(r.get("pmay_permanent_wait_list", ""))
        for yr in range(2015, 2026):
            if yr == 2019:
                print("  FY 2019-20: +0.0000 (reference year)")
                rob_out["table27_pwl_event_study"]["results"].append({"fy": "FY 2019-20", "coef": 0.0, "reference": True})
                continue
            ey, ep, efg, ecd, ecs = [], [], [], [], []
            em = [[] for _ in range(6)]
            for bk in ld_blks:
                if (bk, yr) not in panel or (bk, 2019) not in panel:
                    continue
                d0, d1_ = panel[(bk, 2019)]["dmd_p"], panel[(bk, yr)]["dmd_p"]
                if d0 <= 0 or d1_ <= 0:
                    continue
                sc, _, dc = meta[bk]
                reg = sum(panel[(bk, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0
                ey.append(math.log(d1_) - math.log(d0))
                ep.append(math.log(1 + 100 * pwl.get(bk, 0.0) / reg))
                for j, k in enumerate(("bank", "road", "elec12", "tap100", "mandi", "lnhh")):
                    em[j].append(ma[bk][k])
                efg.append(dc); ecd.append(dc); ecs.append(sc)
            be, sde, sse, _ = ols_fe(ey, [ep] + em, efg, ecd, ecs)
            fy_lbl = f"FY {yr}-{str(yr+1)[-2:]}"
            print(f"  {fy_lbl}: {be[0]:+.4f} (SE_d={sde[0]:.4f}, t_d={be[0]/sde[0]:+.2f} | SE_s={sse[0]:.4f}, t_s={be[0]/sse[0]:+.2f})")
            rob_out["table27_pwl_event_study"]["results"].append({"fy": fy_lbl, "N": len(ey), "coef": be[0], "se_d": sde[0], "se_s": sse[0]})

    import json
    os.makedirs(OUT, exist_ok=True)
    rob_out["table26b_interaction"] = {
        "moderator_window": "FY 2021-22 to FY 2024-25 (descriptive composition diagnostic, NOT predetermined)",
        "filter": "IAR >= 50 entries, excl. Andhra Pradesh (3 entries)",
        "N": len(iy),
        "n_districts": len(set(icd)),
        "n_states": len(set(ics)),
        "r2w": r2i,
        "cat4_0": bi[0], "se_d0": sdi[0], "se_s0": ssi[0],
        "inter": bi[1], "se_d1": sdi[1], "se_s1": ssi[1],
        "slope_60": bi[0] + 0.6 * bi[1],
        "slope_100": bi[0] + bi[1],
    }
    with open(os.path.join(OUT, "block_robustness_results.json"), "w", encoding="utf-8") as fh:
        json.dump(rob_out, fh, indent=2)
    print(f"  Saved {os.path.join(OUT, 'block_robustness_results.json')}")


if __name__ == "__main__":
    if "--robustness" in sys.argv:
        _require_file(BLK_CSV, "Committed under data/derived/.")
        _require_file(MA_CSV, "Committed under data/derived/.")
        panel, meta, byr = {}, {}, collections.defaultdict(set)
        with open(BLK_CSV) as f:
            for r in csv.DictReader(f):
                bc, yr = r["block_code"], int(r["year"])
                byr[yr].add(bc)
                if bc not in meta:
                    meta[bc] = (r["state_code"], _norm_st(r["state_name"]), r["district_code"])
                panel[(bc, yr)] = {k: float(r[k]) for k in ("reg_hh", "dmd_hh", "dmd_p", "off_p", "pd_c", "pd_s", "cat4_comp", "cat4_exp", "tot_comp", "tot_exp", "tot_md")}
        wb = {meta[b][0] for b in meta if "WEST BENGAL" in meta[b][1]}
        bal_pos = [b for b in sorted(set.intersection(*[byr[y] for y in range(2020, 2026)]) - {b for b in meta if meta[b][0] in wb}) if all(panel[(b, y)]["dmd_p"] > 0 for y in range(2020, 2026))]
        bal_14 = [b for b in bal_pos if all((b, y) in panel and panel[(b, y)]["dmd_p"] > 0 for y in range(2015, 2020))]
        ma = {}
        with open(MA_CSV, "r", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                vs = _fnum(r.get("villages_surveyed", ""))
                if vs > 0:
                    ma[r["block_code"].strip()] = {"bank": _fnum(r.get("bank", "")) / vs, "road": _fnum(r.get("all_weather_road", "")) / vs, "elec12": _fnum(r.get("elec_domes_12hrs", "")) / vs, "tap100": _fnum(r.get("tap_100", "")) / vs, "mandi": _fnum(r.get("mandi", "")) / vs, "lnhh": math.log(1 + _fnum(r.get("tot_hh", "")))}
        ld_blks = [b for b in bal_14 if b in ma and (sum(panel[(b, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0) >= 50]
        run_robustness(panel, meta, bal_pos, ld_blks, ma)
    else:
        main()
