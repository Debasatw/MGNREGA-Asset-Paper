"""
Reproducible summary pipeline for external datasets in:
"Do Public-Works Assets Reduce Reliance on Workfare? Evidence from MGNREGA
and a Dynamic Model with Administrative Rationing".

Pure Python stdlib (zero third-party dependencies).
Implements:
  1. Table 12 Panel A (PLFS 2022-23 & 2023-24 rural unit-level microdata moments;
     n=111,640 households, official MoSPI multipliers).
  2. Mission Antyodaya Village Housing Report (2020) national/block totals
     (kutcha houses, PMAY houses, and Permanent Waitlist households).

Note: PWL_2020 balance checks, housing-control regressions, 2SLS/AR diagnostics,
and the 11-year event study are NOT run by this script (see README.md; the
11-year event study runs inside `replicate_block_panel.py --robustness` when
`village-housing-report.csv` is placed under `external_data/`).

Run from repository root (works from any working directory):
    python3 replicate_plfs_and_housing.py
Requires separately downloaded files under external_data/ (see external_data/README.md).
"""

import collections
import csv
import math
import os
import statistics

ROOT = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.join(ROOT, "external_data")
OUT = os.path.join(ROOT, "outputs")


def fnum(v):
    v = (v or "").strip()
    try:
        return float(v) if v else 0.0
    except ValueError:
        return 0.0


def wgt(r, mk, nk, ck):
    m, nss, nsc = fnum(r[mk]), fnum(r[nk]), fnum(r[ck])
    return (m / 100.0) if (nss == nsc) else (m / 200.0)


def wstats(pairs):
    tw = sum(w for _, w in pairs)
    mu = sum(v * w for v, w in pairs) / tw
    sd = math.sqrt(sum(w * (v - mu) ** 2 for v, w in pairs) / tw)
    ps = sorted(pairs, key=lambda x: x[0])

    def q(p):
        cum, thr = 0.0, p * tw
        for v, w in ps:
            cum += w
            if cum >= thr:
                return v
        return ps[-1][0]

    return mu, sd, q(0.50)


def run_plfs_summary():
    for yr, sub in [
        ("2022-23", os.path.join(EXT, "plfs_microdata", "2022_23", "Data_in_CSV")),
        ("2023-24", os.path.join(EXT, "plfs_microdata", "2023_24", "CSV_data_PLFS_2023_2024")),
    ]:
        if not (os.path.exists(os.path.join(sub, "hhv1.csv")) and os.path.exists(os.path.join(sub, "perv1.csv"))):
            print(f"[Skipped] PLFS {yr} microdata not found under {sub} (download from microdata.gov.in; see external_data/README.md).")
            continue
        hh_map, all_pc, cas_pc = {}, [], []
        with open(os.path.join(sub, "hhv1.csv"), encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if r["b1q3_hhv1"].strip() != "1":
                    continue
                w = wgt(r, "mult_hhv1", "nss_hhv1", "nsc_hhv1")
                cons = fnum(r["b3q5pt6_hhv1"]) * 12.0
                hsz = max(1.0, fnum(r["b3q1_hhv1"]))
                ht = r["b3q2_hhv1"].strip()
                k = (r["qtr_hhv1"].strip(), r["b1q1_hhv1"].strip(), r["b1q13_hhv1"].strip(), r["b1q14_hhv1"].strip(), r["b1q15_hhv1"].strip())
                hh_map[k] = (cons, hsz, ht, w)
                if cons > 0:
                    all_pc.append((cons / hsz, w))
                    if ht in ("4", "5"):
                        cas_pc.append((cons / hsz, w))
        mgn_hhs, w42, w51, w42_8h, w51_8h, wk_pos = set(), [], [], [], [], []
        wk_zero_w = wk_tot_w = 0.0
        with open(os.path.join(sub, "perv1.csv"), encoding="utf-8-sig") as f:
            rd = csv.DictReader(f)
            hdr = rd.fieldnames
            dcols = [
                (
                    [c for c in hdr if c.startswith(f"b6q4_3pt{d}") and "act2" not in c][0],
                    [c for c in hdr if c.startswith(f"b6q6_3pt{d}") and "act2" not in c][0],
                    [c for c in hdr if c.startswith(f"b6q9_3pt{d}") and "act2" not in c][0],
                    [c for c in hdr if c.startswith(f"b6q4_act2_3pt{d}")][0],
                    [c for c in hdr if c.startswith(f"b6q6_act2_3pt{d}")][0],
                    [c for c in hdr if c.startswith(f"b6q9_act2_3pt{d}")][0],
                )
                for d in range(1, 8)
            ]
            for r in rd:
                if r["b1q3_perv1"].strip() != "1":
                    continue
                w = wgt(r, "mult_perv1", "NSS_perv1", "NSC_perv1")
                saw, wke = False, 0.0
                for s1, h1, e1, s2, h2, e2 in dcols:
                    for sc, hc, ec in ((s1, h1, e1), (s2, h2, e2)):
                        code, hr, en = r[sc].strip(), fnum(r[hc]), fnum(r[ec])
                        if code == "42":
                            saw = True
                            if en > 0:
                                w42.append((en, w)); wke += en
                                if hr > 0:
                                    w42_8h.append((en * 8.0 / hr, w))
                        elif code == "41" and en > 0:
                            wke += en
                        elif code == "51" and en > 0:
                            w51.append((en, w)); wke += en
                            if hr > 0:
                                w51_8h.append((en * 8.0 / hr, w))
                if saw:
                    mgn_hhs.add((r["qtr_perv1"].strip(), r["b1q1_perv1"].strip(), r["b1q13_perv1"].strip(), r["b1q14_perv1"].strip(), r["b1q15_perv1"].strip()))
                if r["b5pt1q3_perv1"].strip() in ("41", "42", "51") and fnum(r["b4q6_perv1"]) >= 15:
                    wk_tot_w += w
                    if wke > 0:
                        wk_pos.append((wke, w))
                    else:
                        wk_zero_w += w
        mgn_pc = [(hh_map[k][0] / hh_map[k][1], hh_map[k][3]) for k in mgn_hhs if k in hh_map and hh_map[k][0] > 0]
        print(f"=== PLFS {yr} (n={len(hh_map):,} rural HHs) ===")
        for lbl, arr in [("All rural pc", all_pc), ("Casual HH pc", cas_pc), ("MGNREGA HH pc", mgn_pc)]:
            mu, _, p50 = wstats(arr)
            _, lsd, _ = wstats([(math.log(v), w) for v, w in arr])
            print(f"  {lbl:15s}: mean=Rs.{mu:,.0f}, p50=Rs.{p50:,.0f}, SD(ln)={lsd:.3f}")
        print(f"  Raw wage: MGNREGA=Rs.{wstats(w42)[0]:.0f}, Priv=Rs.{wstats(w51)[0]:.0f} | 8h-eq: MGNREGA=Rs.{wstats(w42_8h)[0]:.0f}, Priv=Rs.{wstats(w51_8h)[0]:.0f}")
        print(f"  Wkly cas earn (>0): mean=Rs.{wstats(wk_pos)[0]:,.0f}, SD(ln)={wstats([(math.log(v), w) for v, w in wk_pos])[1]:.3f}, zero={100*wk_zero_w/wk_tot_w:.1f}%")


def run_housing_summary():
    vh = collections.defaultdict(lambda: [0.0] * 3)
    p = os.path.join(EXT, "mission_antyodaya_housing_2020", "village-housing-report.csv")
    if not os.path.exists(p):
        print(f"[Skipped] Mission Antyodaya Village Housing Report not found at {p} (download from indiadataportal.com; see external_data/README.md).")
        return
    with open(p, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            bc = r["block_code"].strip()
            if bc:
                vh[bc][0] += fnum(r["hh_kutcha_wall_roof"])
                vh[bc][1] += fnum(r["pmay_house"])
                vh[bc][2] += fnum(r["pmay_permanent_wait_list"])
    print(f"\n=== MA VILLAGE HOUSING (2020): {len(vh):,} blocks ===")
    print(f"  Kutcha={sum(v[0] for v in vh.values()):,.0f} | PMAY Houses={sum(v[1] for v in vh.values()):,.0f} | PMAY PWL={sum(v[2] for v in vh.values()):,.0f}")


if __name__ == "__main__":
    run_plfs_summary()
    run_housing_summary()
