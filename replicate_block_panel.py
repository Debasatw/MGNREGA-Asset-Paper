"""
Reproducible block-level econometric pipeline for Section 9 (Tables 12-15 and
Figures 7-8) of:
"Do Public-Works Assets Reduce Reliance on Workfare? Evidence from MGNREGA
and a Dynamic Model with Administrative Rationing".

Pure Python stdlib (zero third-party dependencies).
Run from the repository root:
    python3 MGNREGA_Structural_Model/replicate_block_panel.py
Requires the ISB India Data Portal CSVs in external_data/ (already unpacked
into external_data/block_panel_2014_2025.csv and unit_costs_by_category.csv;
pass --rebuild to regenerate both summaries from the raw 1.5 GB GP CSVs).
"""

import collections
import csv
import glob
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = os.path.join(ROOT, "external_data")
BLK_CSV = os.path.join(EXT, "block_panel_2014_2025.csv")
CAT_CSV = os.path.join(EXT, "unit_costs_by_category.csv")
MA_CSV = os.path.join(EXT, "mission_antyodaya_2020", "ma_blocklevel_2020.csv")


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
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(A[r][c]))
        A[c], A[p] = A[p], A[c]
        d = A[c][c]
        A[c] = [x / d for x in A[c]]
        for r in range(k):
            if r != c:
                f = A[r][c]
                A[r] = [A[r][j] - f * A[c][j] for j in range(2 * k)]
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
    bal_pos = [b for b in sorted(set.intersection(*[byr[y] for y in range(2020, 2026)]) - {b for b in meta if meta[b][0] in wb}) if all(panel[(b, y)]["dmd_p"] > 0 for y in range(2020, 2026))]
    bal_14 = [b for b in bal_pos if all((b, y) in panel and panel[(b, y)]["dmd_p"] > 0 for y in range(2015, 2020))]

    print(f"=== BLOCK PANEL SUMMARY ===\n  Balanced 2020-25 (excl. WB): {len(bal_pos)} blocks | 2015-25: {len(bal_14)} blocks")

    # Table 12 Panel A: FD(0,1,2) & Lead-Lag (District x Year FE)
    yv, x0, x1, x2, fg, cd, cs = [], [], [], [], [], [], []
    for b in bal_pos:
        sc, _, dc = meta[b]
        for y in range(2023, 2026):
            yv.append(math.log(panel[(b, y)]["dmd_p"]) - math.log(panel[(b, y - 1)]["dmd_p"]))
            x0.append(math.log(1 + panel[(b, y)]["cat4_comp"]) - math.log(1 + panel[(b, y - 1)]["cat4_comp"]))
            x1.append(math.log(1 + panel[(b, y - 1)]["cat4_comp"]) - math.log(1 + panel[(b, y - 2)]["cat4_comp"]))
            x2.append(math.log(1 + panel[(b, y - 2)]["cat4_comp"]) - math.log(1 + panel[(b, y - 3)]["cat4_comp"]))
            fg.append((dc, y)); cd.append(dc); cs.append(sc)
    b, sd, ss, r2 = ols_fe(yv, [x0, x1, x2], fg, cd, cs)
    print("\n=== TABLE 12 COL (2): FD(0,1,2) [N=%d, R2w=%.4f] ===" % (len(yv), r2))
    for nm, bj, dj, sj in zip(("Cat4_t", "Cat4_{t-1}", "Cat4_{t-2}"), b, sd, ss):
        print(f"  {nm:12s}: {bj:+.5f} (SE_d={dj:.5f}, t={bj/dj:+.2f} | SE_s={sj:.5f}, t={bj/sj:+.2f})")

    # Table 12 Panel B + Mission Antyodaya (2020) heterogeneity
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
    ld_blks = [b for b in bal_14 if b in ma and (sum(panel[(b, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0) >= 50]

    def run_ld(lbl, bset):
        yv, fg, cd, cs = [], [], [], []
        xs = [[] for _ in range(9)]
        for bk in bset:
            sc, _, dc = meta[bk]
            reg = sum(panel[(bk, y)]["reg_hh"] for y in range(2020, 2024)) / 4.0
            m = ma[bk]
            yv.append(math.log(panel[(bk, 2024)]["dmd_p"]) - math.log(panel[(bk, 2020)]["dmd_p"]))
            vals = [math.log(1 + 100 * sum(panel[(bk, y)]["cat4_comp"] for y in range(2020, 2024)) / reg), math.log(panel[(bk, 2019)]["dmd_p"]) - math.log(panel[(bk, 2015)]["dmd_p"]), math.log(1 + 100 * sum(panel[(bk, y)]["tot_exp"] for y in range(2020, 2024)) / reg), m["bank"], m["road"], m["elec12"], m["tap100"], m["mandi"], m["lnhh"]]
            for j, v in enumerate(vals):
                xs[j].append(v)
            fg.append(dc); cd.append(dc); cs.append(sc)
        b_h, sd_h, ss_h, _ = ols_fe(yv, xs, fg, cd, cs)
        print(f"  {lbl:20s} N={len(yv):4d}: b={b_h[0]:+.4f} (SE_d={sd_h[0]:.4f}, t={b_h[0]/sd_h[0]:+.2f} | SE_s={ss_h[0]:.4f}, t={b_h[0]/ss_h[0]:+.2f})")

    print("\n=== TABLE 12 COL (6) & MA (2020) HETEROGENEITY (LD 2020->2024) ===")
    run_ld("All LD blocks", ld_blks)
    for col in ("bank", "road", "elec12"):
        med = statistics.median(ma[bk][col] for bk in ld_blks)
        run_ld(f"Low {col} (<={med:.2f})", [bk for bk in ld_blks if ma[bk][col] <= med])
        run_ld(f"High {col} (>{med:.2f})", [bk for bk in ld_blks if ma[bk][col] > med])

    # Table 13 summary
    with open(CAT_CSV) as f:
        rows = list(csv.DictReader(f))
    tot_e = sum(float(r["exp_lakhs_all"]) for r in rows)
    tot_c = sum(float(r["completed_all"]) for r in rows)
    c4 = [r for r in rows if "Individual" in r["work_category"]][0]
    print(f"\n=== TABLE 13: UNIT COSTS ===\n  All works: {int(tot_c):,} completed, Rs.{tot_e/100:,.1f} Cr | Cat IV: {int(float(c4['completed_all'])):,} completed, Rs.{float(c4['exp_lakhs_all'])/100:,.1f} Cr (Rs.{float(c4['unit_cost_rs_all']):,.0f}/work)")

    # Table 15 / Figure 8: 60:40 District Material-Share Density
    wage = {}
    for fp in sorted(glob.glob(os.path.join(ROOT, "Input Folder Further Analysis", "avg_wage_paid *.csv"))):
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
    print(f"\n=== TABLE 15 / FIG 8: 60:40 MATERIAL SHARE (n={len(dmat)} dist-yrs) ===\n  [0.35,0.40)={lo}, [0.40,0.45)={hi} ({100*(hi-lo)/lo:+.1f}%)")

    # Table 14 (Cross-walk & Top-12 State Unit Costs, FY 2021-24, excl. WB)
    c4_st, ex_st = collections.defaultdict(float), collections.defaultdict(float)
    for b in panel:
        bc, yr = b
        st = meta[bc][1]
        if yr < 2021 or yr > 2024 or "WEST BENGAL" in st or st in ("DN HAVELI AND DD", "LAKSHADWEEP"):
            continue
        c4_st[st] += panel[b]["cat4_comp"]
        ex_st[st] += panel[b]["cat4_exp"] / 100.0
    it_st, inh_st = collections.defaultdict(float), collections.defaultdict(float)
    for fp in sorted(glob.glob(os.path.join(ROOT, "Input Folder Further Analysis", "individual_asset_report *.csv"))):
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
    print(f"\n=== TABLE 14: IDP CAT IV vs IAR (FY 21-24, excl. WB) ===")
    print(f"  IDP Cat IV: {int(tot_c4):,} works, Rs.{tot_ex:,.1f} Cr (UC Rs.{tot_ex*1e7/tot_c4:,.0f})")
    print(f"  IAR Total:  {int(tot_it):,} (Non-H {100*tot_inh/tot_it:.1f}%, IAR/IDP {100*tot_it/tot_c4:.2f}%)")
    for st, w in sorted(c4_st.items(), key=lambda kv: -kv[1])[:12]:
        e = ex_st[st]
        uc = e * 1e7 / w
        nhp = 100.0 * inh_st[st] / it_st[st] if it_st[st] > 0 else 0.0
        print(f"  {st:16s}: {w/1e6:5.2f}M | Rs.{e:8.1f} Cr | UC Rs.{uc:6,.0f} | IAR={int(it_st[st]):7,} ({nhp:4.1f}% NH)")


if __name__ == "__main__":
    main()
