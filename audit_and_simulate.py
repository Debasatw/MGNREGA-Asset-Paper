"""
Reproducible econometric estimation, shift-share diagnostics, and calibrated
Monte Carlo simulation for:
"Do Public-Works Assets Reduce Reliance on Workfare? Evidence from MGNREGA
and a Dynamic Model with Administrative Rationing".

Pure Python stdlib (zero third-party dependencies — includes a minimal
snappy/dict Parquet decoder for Labour_Wage_Rate.parquet).
Run from the repository root (works from any working directory):
    python3 audit_and_simulate.py
    python3 audit_and_simulate.py --smm-estimate
    python3 audit_and_simulate.py --smm-days-sensitivity
"""

import collections
import csv
import glob
import math
import os
import random
import statistics
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_STATE = os.path.join(ROOT, "data", "state_year")
EXT = os.path.join(ROOT, "external_data")
OUT = os.path.join(ROOT, "outputs")


def require_file(path, hint=""):
    if not os.path.exists(path):
        msg = f"Required input not found: {path}"
        if hint:
            msg += f"\n  Acquisition / placement: {hint}"
        raise FileNotFoundError(msg)
    return path


# ---------------------------------------------------------------------------
# Minimal pure-Python Parquet reader (Snappy + dictionary encoded PAR1)
# ---------------------------------------------------------------------------
def _snappy_decompress(data):
    i, n = 0, len(data)
    ulen, shift = 0, 0
    while True:
        b = data[i]
        i += 1
        ulen |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
    out = bytearray()
    while i < n:
        tag = data[i]
        i += 1
        t = tag & 0x03
        if t == 0:
            ln = tag >> 2
            if ln < 60:
                ln += 1
            else:
                nb = ln - 59
                ln = int.from_bytes(data[i : i + nb], "little") + 1
                i += nb
            out.extend(data[i : i + ln])
            i += ln
        else:
            if t == 1:
                ln = ((tag >> 2) & 0x07) + 4
                off = ((tag & 0xE0) << 3) | data[i]
                i += 1
            elif t == 2:
                ln = (tag >> 2) + 1
                off = int.from_bytes(data[i : i + 2], "little")
                i += 2
            else:
                ln = (tag >> 2) + 1
                off = int.from_bytes(data[i : i + 4], "little")
                i += 4
            for _ in range(ln):
                out.append(out[-off])
    assert len(out) == ulen
    return bytes(out)


def _rv(b, i):
    v, s = 0, 0
    while True:
        c = b[i]
        i += 1
        v |= (c & 0x7F) << s
        if not (c & 0x80):
            return v, i
        s += 7


def _dz(n):
    return (n >> 1) ^ -(n & 1)


def _parse_page_header(b, pos):
    i, fid, info = pos, 0, {}
    while True:
        byte = b[i]
        i += 1
        if byte == 0:
            break
        d, ft = byte >> 4, byte & 0x0F
        if d:
            fid += d
        else:
            v, i = _rv(b, i)
            fid = _dz(v)
        if ft in (5, 6):
            v, i = _rv(b, i)
            info[fid] = _dz(v)
        elif ft == 12:
            sub, sfid = {}, 0
            while True:
                sb = b[i]
                i += 1
                if sb == 0:
                    break
                sd, sft = sb >> 4, sb & 0x0F
                if sd:
                    sfid += sd
                else:
                    v, i = _rv(b, i)
                    sfid = _dz(v)
                if sft in (5, 6):
                    sv, i = _rv(b, i)
                    sub[sfid] = _dz(sv)
                elif sft == 1:
                    sub[sfid] = True
                elif sft == 2:
                    sub[sfid] = False
                elif sft == 9:
                    lb = b[i]
                    i += 1
                    lsz = lb >> 4
                    if lsz == 15:
                        lsz, i = _rv(b, i)
                    for _ in range(lsz):
                        _, i = _rv(b, i)
                elif sft == 8:
                    ln, i = _rv(b, i)
                    i += ln
                elif sft == 12:
                    dep = 1
                    while dep > 0:
                        nb = b[i]
                        i += 1
                        if nb == 0:
                            dep -= 1
                            continue
                        nt = nb & 0x0F
                        if (nb >> 4) == 0:
                            _, i = _rv(b, i)
                        if nt == 12:
                            dep += 1
                        elif nt in (5, 6, 4):
                            _, i = _rv(b, i)
                        elif nt == 8:
                            ln, i = _rv(b, i)
                            i += ln
                        elif nt == 7:
                            i += 8
            info[fid] = sub
    return info, i


def _rle_decode(b, bw, count):
    out, i, n = [], 0, len(b)
    while len(out) < count and i < n:
        hdr, i = _rv(b, i)
        if hdr & 1 == 0:
            rl = hdr >> 1
            nb = (bw + 7) // 8
            out.extend([int.from_bytes(b[i : i + nb], "little")] * rl)
            i += nb
        else:
            ng = hdr >> 1
            nv = ng * 8
            if bw == 0:
                out.extend([0] * nv)
            else:
                nb = ng * bw
                bits = int.from_bytes(b[i : i + nb], "little")
                i += nb
                mask = (1 << bw) - 1
                for k in range(nv):
                    out.append((bits >> (k * bw)) & mask)
    return out[:count]


def _read_parquet_col(b, pos, dtype):
    h1, p1 = _parse_page_header(b, pos)
    raw1 = _snappy_decompress(b[p1 : p1 + h1[3]])
    nd = h1[7][1]
    if dtype == "str":
        dic, k = [], 0
        for _ in range(nd):
            ln = struct.unpack("<I", raw1[k : k + 4])[0]
            k += 4
            dic.append(raw1[k : k + ln].decode("utf-8"))
            k += ln
    else:
        dic = list(struct.unpack("<" + "d" * nd, raw1))
    h2, p2 = _parse_page_header(b, p1 + h1[3])
    raw2 = _snappy_decompress(b[p2 : p2 + h2[3]])
    nv = h2[5][1]
    dl = struct.unpack("<I", raw2[:4])[0]
    defs = _rle_decode(raw2[4 : 4 + dl], 1, nv)
    idxs = _rle_decode(raw2[5 + dl :], raw2[4 + dl], sum(defs))
    vals, ii = [], 0
    for d in defs:
        if d:
            vals.append(dic[idxs[ii]])
            ii += 1
        else:
            vals.append(None)
    return vals, p2 + h2[3]


def load_market_wages(path):
    with open(path, "rb") as f:
        b = f.read()
    yrs, p2 = _read_parquet_col(b, 4, "str")
    sts, p3 = _read_parquet_col(b, p2, "str")
    vls, _ = _read_parquet_col(b, p3, "dbl")
    ren = {"ANDAMAN & NICOBAR ISLANDS": "ANDAMAN AND NICOBAR", "JAMMU & KASHMIR": "JAMMU AND KASHMIR"}
    return {(ren.get(s.strip().upper(), s.strip().upper()), int(y)): v for y, s, v in zip(yrs, sts, vls) if v is not None}


# ---------------------------------------------------------------------------
# Excel reader and linear algebra
# ---------------------------------------------------------------------------
def read_xlsx_sheet(path, sheet_name=None, sheet_idx=0):
    with zipfile.ZipFile(path) as z:
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            for si in root.findall(".//s:si", ns):
                strings.append("".join(t.text or "" for t in si.findall(".//s:t", ns)))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rm = {r.attrib["Id"]: r.attrib["Target"] for r in rels}
        shs = wb.findall(".//s:sheet", ns)
        if sheet_name:
            rid = [sh.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"] for sh in shs if sh.attrib["name"] == sheet_name][0]
        else:
            rid = shs[sheet_idx].attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
        root = ET.fromstring(z.read("xl/" + rm[rid].lstrip("/")))
        return [
            [
                "" if c.find("s:v", ns) is None else (strings[int(c.find("s:v", ns).text)] if c.attrib.get("t") == "s" else c.find("s:v", ns).text)
                for c in r.findall("s:c", ns)
            ]
            for r in root.findall(".//s:row", ns)
        ]


def transpose(M):
    return [list(r) for r in zip(*M)]


def matmul(A, B):
    n, k, m = len(A), len(A[0]), len(B[0])
    return [[sum(A[i][p] * B[p][j] for p in range(k)) for j in range(m)] for i in range(n)]


def invert(M):
    n = len(M)
    A = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(M)]
    max_diag = max((abs(M[i][i]) for i in range(n)), default=1.0) or 1.0
    min_piv = float("inf")
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(A[r][col]))
        A[col], A[piv] = A[piv], A[col]
        d = A[col][col]
        if abs(d) < 1e-12 * max_diag:
            raise ValueError(f"Singular or ill-conditioned matrix at column {col} (pivot={d:.3e}, max_diag={max_diag:.3e}).")
        min_piv = min(min_piv, abs(d))
        A[col] = [x / d for x in A[col]]
        for r in range(n):
            if r != col:
                f = A[r][col]
                A[r] = [A[r][j] - f * A[col][j] for j in range(2 * n)]
    if max_diag / max(min_piv, 1e-30) > 1e10:
        raise ValueError(f"Ill-conditioned matrix (pivot ratio={max_diag / min_piv:.2e} > 1e10).")
    return [row[n:] for row in A]


def ols_cluster(y, X, clusters, weights=None, df_abs=0):
    n, k = len(y), len(X[0])
    if weights is not None:
        sw = [math.sqrt(w) for w in weights]
        yw = [y[i] * sw[i] for i in range(n)]
        Xw = [[X[i][j] * sw[i] for j in range(k)] for i in range(n)]
    else:
        yw, Xw = y, X
    Xt = transpose(Xw)
    Xi = invert(matmul(Xt, Xw))
    beta = [r[0] for r in matmul(Xi, [[sum(Xt[i][r] * yw[r] for r in range(n))] for i in range(k)])]
    res = [yw[r] - sum(Xw[r][j] * beta[j] for j in range(k)) for r in range(n)]
    groups = {}
    for i, g in enumerate(clusters):
        groups.setdefault(g, []).append(i)
    G = len(groups)
    meat = [[0.0] * k for _ in range(k)]
    for idxs in groups.values():
        s = [sum(Xw[i][j] * res[i] for i in idxs) for j in range(k)]
        for a in range(k):
            for b in range(k):
                meat[a][b] += s[a] * s[b]
    V = matmul(matmul(Xi, meat), Xi)
    adj = (G / (G - 1)) * ((n - 1) / max(1, n - df_abs - k))
    se_adj = [math.sqrt(max(0.0, V[j][j]) * adj) for j in range(k)]
    tss = sum((yw[i] - sum(yw) / n) ** 2 for i in range(n))
    rss = sum(e * e for e in res)
    return beta, se_adj, 1.0 - rss / tss if tss > 0 else 0.0


def twoway_demean(vals, keys):
    sts = sorted({s for s, _ in keys})
    yrs = sorted({y for _, y in keys})
    gm = sum(vals) / len(vals)
    sm = {s: statistics.mean([vals[i] for i, (si, _) in enumerate(keys) if si == s]) for s in sts}
    ym = {y: statistics.mean([vals[i] for i, (_, yi) in enumerate(keys) if yi == y]) for y in yrs}
    return [vals[i] - sm[keys[i][0]] - ym[keys[i][1]] + gm for i in range(len(vals))]


def twoway_demean_trends(vals, keys, max_iter=100, tol=1e-10, return_diag=False):
    v = vals[:]
    sts = sorted({s for s, _ in keys})
    yrs = sorted({y for _, y in keys})
    ymid = sum(yrs) / len(yrs)
    tv = [y - ymid for _, y in keys]
    iters, resid = 0, float("inf")
    for it in range(1, max_iter + 1):
        iters = it
        v_prev = v[:]
        ym = {y: statistics.mean([v[i] for i, (_, yi) in enumerate(keys) if yi == y]) for y in yrs}
        v = [v[i] - ym[keys[i][1]] for i in range(len(v))]
        for s in sts:
            ix = [i for i, (si, _) in enumerate(keys) if si == s]
            mv = sum(v[i] for i in ix) / len(ix)
            mt = sum(tv[i] for i in ix) / len(ix)
            den = sum((tv[i] - mt) ** 2 for i in ix)
            sl = sum((tv[i] - mt) * (v[i] - mv) for i in ix) / den if den > 0 else 0.0
            for i in ix:
                v[i] = (v[i] - mv) - sl * (tv[i] - mt)
        resid = max(abs(v[i] - v_prev[i]) for i in range(len(v)))
        if resid < tol:
            break
    if return_diag:
        return v, iters, resid, resid < tol
    return v


def run_all():
    mw_path = require_file(os.path.join(DATA_STATE, "Labour_Wage_Rate.parquet"), "Committed under data/state_year/.")
    mw = load_market_wages(mw_path)
    dmd, asset, wage, reg = {}, {}, {}, {}
    dmd_files = sorted(glob.glob(os.path.join(DATA_STATE, "*_demand_offer.csv")))
    if not dmd_files:
        raise FileNotFoundError(f"Missing *_demand_offer.csv in {DATA_STATE} (committed under data/state_year/).")
    for f in dmd_files:
        with open(f, "r", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh)
            next(rd)
            for r in rd:
                st = r[1].strip().upper()
                if st in ("DN HAVELI AND DD", "LAKSHADWEEP", "TOTAL", ""):
                    continue
                dmd[(st, int(float(r[24])))] = (float(r[13]), float(r[18]))
                reg[(st, int(float(r[24])))] = float(r[3])
    asset_files = sorted(glob.glob(os.path.join(DATA_STATE, "individual_asset_report *.csv")))
    if not asset_files:
        raise FileNotFoundError(f"Missing individual_asset_report *.csv in {DATA_STATE}.")
    for f in asset_files:
        with open(f, "r", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh)
            next(rd)
            for r in rd:
                st = r[1].strip().upper()
                if st in ("DN HAVELI AND DD", "LAKSHADWEEP", "TOTAL", ""):
                    continue
                tot, hous, live = float(r[6]), float(r[4]), float(r[5])
                asset[(st, int(float(r[7])))] = {"nh": tot - hous, "live": live}
    wage_files = sorted(glob.glob(os.path.join(DATA_STATE, "avg_wage_paid *.csv")))
    if not wage_files:
        raise FileNotFoundError(f"Missing avg_wage_paid *.csv in {DATA_STATE}.")
    for f in wage_files:
        with open(f, "r", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh)
            next(rd)
            for r in rd:
                st = r[1].strip().upper()
                if st in ("DN HAVELI AND DD", "LAKSHADWEEP", "TOTAL", ""):
                    continue
                wage[(st, int(float(r[16])))] = float(r[15])
    ymap = {"2020-21": 2021, "2021-22": 2022, "2022-23": 2023, "2023-24": 2024}
    ur, lfpr = {}, {}
    plfs = require_file(os.path.join(DATA_STATE, "Unemployment and Labour Participation data statewise.xlsx"), "Committed under data/state_year/.")
    for r in read_xlsx_sheet(plfs, "Unemployment")[1:]:
        if len(r) >= 11 and r[2].strip().upper() != "ALL INDIA":
            yr = ymap.get(r[0].strip())
            try:
                if yr:
                    ur[(r[2].strip().upper(), yr)] = float(r[10])
            except ValueError:
                pass
    for r in read_xlsx_sheet(plfs, "LFPR")[1:]:
        if len(r) >= 11 and r[2].strip().upper() != "ALL INDIA":
            yr = ymap.get(r[0].strip())
            try:
                if yr:
                    lfpr[(r[2].strip().upper(), yr)] = float(r[10])
            except ValueError:
                pass

    states32 = sorted({s for s, _ in dmd})
    states31 = [s for s in states32 if s != "WEST BENGAL"]
    states30 = [s for s in states31 if s != "LADAKH"]
    print("=== PRIMARY PANEL ESTIMATES (Table 4, Full Controls: UR + W_g + W_p) ===")
    for lbl, sl, is_log, trends, add_lf in [
        ("(1) 32-st Levels", states32, False, False, False),
        ("(2) 32-st Log-Log", states32, True, False, False),
        ("(3) 31-st Levels", states31, False, False, False),
        ("(5) 31-st Log-Log", states31, True, False, False),
        ("(7) 31-st Log-Log + Trends", states31, True, True, False),
        ("(8) 31-st Log-Log + Trends + LFPR", states31, True, True, True),
        ("    30-st Excl. Ladakh + Trends", states30, True, True, False),
    ]:
        keys = [(s, y) for s in sl for y in (2021, 2022, 2023, 2024)]
        dm = twoway_demean_trends if trends else twoway_demean
        y = dm([math.log(dmd[k][0]) if is_log else dmd[k][0] for k in keys], keys)
        x = dm([math.log(1 + asset[k]["nh"]) if is_log else asset[k]["nh"] for k in keys], keys)
        u = dm([ur[k] for k in keys], keys)
        w1 = dm([wage[k] for k in keys], keys)
        w2 = dm([mw[k] for k in keys], keys)
        cols = [x, u, w1, w2]
        if add_lf:
            cols.append(dm([lfpr[k] for k in keys], keys))
        X = [[cols[j][i] for j in range(len(cols))] for i in range(len(y))]
        b, se, r2 = ols_cluster(y, X, [k[0] for k in keys])
        print(f"  {lbl:34s} N={len(keys):3d}: b={b[0]:+.4f} (SE {se[0]:.4f}, t={b[0]/se[0]:+.2f}), Wg={b[2]:+.4f} (t={b[2]/se[2]:+.2f}), R2w={r2:.3f}")


def run_simulation(asset_boost=0.0, wg=217.35, R_base=50.0, num_hh=1000, num_t=100, seed=42):
    rng = random.Random(seed)
    states = [0.8, 1.0, 1.2]
    P = [[0.70, 0.25, 0.05], [0.15, 0.70, 0.15], [0.05, 0.25, 0.70]]
    wp_base, l, c_bar, sigma = 330.0, 20.0, 1500.0, 1.5
    phi = 217.35 * ((40.0 * 217.35 - c_bar) ** (-sigma))
    c_target = c_bar + (wg / phi) ** (1.0 / sigma)
    dmds, reals, binds, ys = [], [], [], []
    for _ in range(num_hh):
        idx = 1
        for _t in range(num_t):
            s = states[idx]
            q = min(0.95, 0.30 + 0.25 * (s - 0.8) / 0.4)
            R = max(20.0, min(100.0, R_base - 0.15 * (wg - 217.35) + 10.0 * (s - 1.0)))
            Yp = (wp_base * s * l if rng.random() < q else 0.0) + asset_boost * s
            d_dmd = max(0.0, min(100.0, (c_target - Yp) / wg))
            d_real = min(d_dmd, R)
            dmds.append(d_dmd)
            reals.append(d_real)
            binds.append(1 if d_dmd > R + 1e-9 else 0)
            ys.append(Yp + wg * d_real)
            u = rng.random()
            idx = 0 if u < P[idx][0] else (1 if u < P[idx][0] + P[idx][1] else 2)
    return statistics.mean(dmds), statistics.mean(reals), 100 * statistics.mean(binds), statistics.mean(ys)


def run_gp_analysis():
    path = os.path.join(EXT, "exp_dmd_gp_new.csv")
    if not os.path.exists(path):
        print("  [Skipped] external_data/exp_dmd_gp_new.csv not found (not redistributed in GitHub repo; see external_data/README.md).")
        return
    rows = []
    with open(path, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append((
                r["state_name"].strip().upper(),
                r["district_name"].strip().upper(),
                r["block_name"].strip().upper(),
                float(r["exp_2024"]),
                float(r["dmd_2021"]), float(r["dmd_2022"]), float(r["dmd_2023"]), float(r["dmd_2024"]),
                float(r["offer_2021"]), float(r["offer_2022"]), float(r["offer_2023"]), float(r["offer_2024"]),
            ))
    n_gp = len(rows)
    cnt_yr = collections.Counter()
    trans_all = [[0, 0], [0, 0]]
    trans_by = {y: [[0, 0], [0, 0]] for y in (2021, 2022, 2023)}
    blk_e, blk_d = collections.defaultdict(float), collections.defaultdict(float)
    dst_e, dst_d = collections.defaultdict(float), collections.defaultdict(float)
    st_e, st_d = collections.defaultdict(float), collections.defaultdict(float)
    gp_v = []
    for x in rows:
        st, di, bl, e24 = x[0], x[1], x[2], x[3]
        R = [1 if x[4 + k] > x[8 + k] else 0 for k in range(4)]
        cnt_yr[sum(R)] += 1
        for k in range(3):
            trans_all[R[k]][R[k + 1]] += 1
            trans_by[2021 + k][R[k]][R[k + 1]] += 1
        d24 = x[7]
        if d24 > 0:
            gp_v.append(e24 / d24)
        blk_e[(st, di, bl)] += e24; blk_d[(st, di, bl)] += d24
        dst_e[(st, di)] += e24; dst_d[(st, di)] += d24
        st_e[st] += e24; st_d[st] += d24

    print("\n=== GP PANEL ANALYSIS (Tables 6-8, N=255,517 GPs / 1,022,068 GP-years) ===")
    print("  Rationing freq (0..4 yrs):", [f"{k}:{cnt_yr[k]} ({100*cnt_yr[k]/n_gp:.2f}%)" for k in range(5)])
    for lbl, T in [("Pooled", trans_all)] + [(f"{y}->{y+1}", trans_by[y]) for y in (2021, 2022, 2023)]:
        p01 = 100 * T[0][1] / (T[0][0] + T[0][1])
        p11 = 100 * T[1][1] / (T[1][0] + T[1][1])
        print(f"  Markov {lbl:10s}: P(1|0)={p01:.2f}%, P(1|1)={p11:.2f}%, ratio={p11/p01:.2f}x")

    def _fe_1var(groups, xa, ya, sta):
        gn, gx, gy = collections.Counter(), collections.defaultdict(float), collections.defaultdict(float)
        for g, x, y in zip(groups, xa, ya):
            gn[g] += 1; gx[g] += x; gy[g] += y
        num = den = 0.0
        for g, x, y in zip(groups, xa, ya):
            dx, dy = x - gx[g] / gn[g], y - gy[g] / gn[g]
            num += dx * dy; den += dx * dx
        b = num / den
        sc = collections.defaultdict(float)
        for g, x, y, s in zip(groups, xa, ya, sta):
            dx, dy = x - gx[g] / gn[g], y - gy[g] / gn[g]
            sc[s] += dx * (dy - b * dx)
        G, n, ng = len(sc), len(ya), len(gn)
        se = math.sqrt(sum(v * v for v in sc.values()) / (den * den) * (G / (G - 1)) * ((n - 1) / max(1, n - ng - 1)))
        return b, se, b / se

    def _fe_2var(groups, x1a, x2a, ya, sta):
        gn = collections.Counter()
        gx1, gx2, gy = collections.defaultdict(float), collections.defaultdict(float), collections.defaultdict(float)
        for g, x1, x2, y in zip(groups, x1a, x2a, ya):
            gn[g] += 1; gx1[g] += x1; gx2[g] += x2; gy[g] += y
        s11 = s12 = s22 = s1y = s2y = 0.0
        for g, x1, x2, y in zip(groups, x1a, x2a, ya):
            c = gn[g]
            d1, d2, dy = x1 - gx1[g] / c, x2 - gx2[g] / c, y - gy[g] / c
            s11 += d1 * d1; s12 += d1 * d2; s22 += d2 * d2; s1y += d1 * dy; s2y += d2 * dy
        det = s11 * s22 - s12 * s12
        i11, i12, i22 = s22 / det, -s12 / det, s11 / det
        b1, b2 = i11 * s1y + i12 * s2y, i12 * s1y + i22 * s2y
        sc1, sc2 = collections.defaultdict(float), collections.defaultdict(float)
        for g, x1, x2, y, s in zip(groups, x1a, x2a, ya, sta):
            c = gn[g]
            d1, d2, dy = x1 - gx1[g] / c, x2 - gx2[g] / c, y - gy[g] / c
            e = dy - b1 * d1 - b2 * d2
            sc1[s] += d1 * e; sc2[s] += d2 * e
        G, n, ng = len(sc1), len(ya), len(gn)
        adj = (G / (G - 1)) * ((n - 1) / max(1, n - ng - 2))
        m11 = sum(sc1[s] * sc1[s] for s in sc1)
        m12 = sum(sc1[s] * sc2[s] for s in sc1)
        m22 = sum(sc2[s] * sc2[s] for s in sc1)
        se1 = math.sqrt(max(0.0, (i11 * i11 * m11 + 2 * i11 * i12 * m12 + i12 * i12 * m22) * adj))
        se2 = math.sqrt(max(0.0, (i12 * i12 * m11 + 2 * i12 * i22 * m12 + i22 * i22 * m22) * adj))
        return (b1, se1, b1 / se1), (b2, se2, b2 / se2)

    sy_g, by_g, st_a, R_a, gs_a, dy_a, ld_a = [], [], [], [], [], [], []
    for x in rows:
        for k in range(3):
            d0, o0, d1 = x[4 + k], x[8 + k], x[4 + k + 1]
            sy_g.append((x[0], k)); by_g.append((x[0], x[1], x[2], k)); st_a.append(x[0])
            R_a.append(1.0 if d0 > o0 else 0.0)
            gs_a.append((d0 - o0) / d0 if (d0 > o0 and d0 > 0) else 0.0)
            dy_a.append(math.log(1.0 + d1) - math.log(1.0 + d0))
            ld_a.append(math.log(1.0 + d0))
    b, se, t = _fe_1var(sy_g, R_a, dy_a, st_a)
    print(f"  Discouraged SY FE | R_t-1:         b={b:+.5f} (SE {se:.5f}, t={t:+.2f})")
    (b1, s1, t1), (b2, s2, t2) = _fe_2var(sy_g, R_a, ld_a, dy_a, st_a)
    print(f"  Discouraged SY FE | R_t-1+ln(d0):  b={b1:+.5f} (SE {s1:.5f}, t={t1:+.2f}), ln(d0)={b2:+.4f} (t={t2:+.2f})")
    (b1, s1, t1), (b2, s2, t2) = _fe_2var(by_g, R_a, ld_a, dy_a, st_a)
    print(f"  Discouraged BY FE | R_t-1+ln(d0):  b={b1:+.5f} (SE {s1:.5f}, t={t1:+.2f}), ln(d0)={b2:+.4f} (t={t2:+.2f})")

    for lbl, vals in [
        ("GP", gp_v),
        ("Block", [blk_e[k] / blk_d[k] for k in blk_e if blk_d[k] > 0]),
        ("District", [dst_e[k] / dst_d[k] for k in dst_e if dst_d[k] > 0]),
        ("State", [st_e[k] / st_d[k] for k in st_e if st_d[k] > 0]),
    ]:
        sv = sorted(vals)
        n = len(sv)
        m = sum(sv) / n
        sd = math.sqrt(sum((v - m) ** 2 for v in sv) / (n - 1))
        p10 = sv[int(0.10 * (n - 1))]
        p90 = sv[int(0.90 * (n - 1))]
        print(f"  Dispersion FY24 {lbl:8s}: n={n:6d}, mean={m:.4f}, CV={sd/m:.2f}, p90/p10={p90/p10:.2f}, max={sv[-1]:.2f}")


def run_smm_verification():
    m_data = [45.553, 0.06564, 0.10358, 0.06701, 0.35004, -0.0505]
    se_data = [1.484, 0.01124, 0.02811, 0.01498, 0.12148, 0.0899]
    w_diag = [1.0 / (s * s) for s in se_data]
    theta = (28.6013, 0.7405, 107.5115, 0.5861, 2.3917)
    wg0, yp_bar, c_bar, rho_z, sig_r, alpha_w = 232.44, 16857.0, 5000.0, 0.60, 20.0, 0.15
    n_sim, t_burn, t_pan = 15000, 10, 4
    rng = random.Random(2026)
    z_eps = [[rng.gauss(0.0, 1.0) for _ in range(t_burn + t_pan)] for _ in range(n_sim)]
    r_eps = [[rng.gauss(0.0, 1.0) for _ in range(t_burn + t_pan)] for _ in range(n_sim)]

    def _eval(asset_boost=0.0, d_bar=100.0, mu_r_scale=1.0, no_rat=False, wg=wg0):
        c_star_k, sig_z, mu_r, rho_r, sigma = theta
        c_star = c_star_k * 1000.0
        phi = wg0 * ((c_star - c_bar) ** (-sigma))
        c_tgt = c_bar + (wg / phi) ** (1.0 / sigma)
        sz0 = sig_z / math.sqrt(1.0 - rho_z * rho_z)
        sr0 = sig_r / math.sqrt(1.0 - rho_r * rho_r)
        cap_eff = mu_r * mu_r_scale - alpha_w * (wg - wg0)
        sd = s100 = sr = su0 = 0.0
        n0 = n01 = n1 = n11 = 0
        for i in range(n_sim):
            ze, re = z_eps[i], r_eps[i]
            z, eta = sz0 * ze[0], sr0 * re[0]
            for t in range(1, t_burn):
                z = rho_z * z + sig_z * ze[t]
                eta = rho_r * eta + sig_r * re[t]
            pr = None
            for t in range(t_burn, t_burn + t_pan):
                z = rho_z * z + sig_z * ze[t]
                eta = rho_r * eta + sig_r * re[t]
                yp = yp_bar * math.exp(z) + asset_boost
                ds = max(0.0, min(d_bar, (c_tgt - yp) / wg))
                if no_rat:
                    dr, rat = ds, 0
                else:
                    cap = max(0.0, min(d_bar, cap_eff + eta))
                    dr, rat = (cap, 1) if ds > cap + 1e-12 else (ds, 0)
                c = yp + wg * dr
                su0 += (max(100.0, c) ** (-0.5)) / (-0.5)
                sd += dr; sr += rat
                if dr >= 99.999:
                    s100 += 1
                if pr is not None:
                    if pr == 0:
                        n0 += 1; n01 += rat
                    else:
                        n1 += 1; n11 += rat
                pr = rat
        nt = n_sim * t_pan
        return sd / nt, s100 / nt, sr / nt, n01 / max(1, n0), n11 / max(1, n1), su0 / nt

    d0, s100, r0, p01, p11, u0_base = _eval()
    dp, _, rp, _, _, _ = _eval(wg=wg0 + 10.0)
    ms = [d0, s100, r0, p01, p11, (dp - d0) / 10.0]
    j_stat = sum(w_diag[j] * (ms[j] - m_data[j]) ** 2 for j in range(6))
    print("\n=== FIXED-PARAMETER SMM FIT VERIFICATION (Tables 9-10; hard-coded theta, pass --smm-estimate to optimize) ===")
    print(f"  theta_hat = {theta}, J = {j_stat:.4f} (df=1, p={math.erfc(math.sqrt(j_stat / 2)):.3f})")
    print(f"  Sim moments = {[round(v, 4) for v in ms]}, untargeted dR/dw = {(rp - r0) / 10.0:+.5f}")
    for lbl, kw in [
        ("No rationing (R=100)", dict(no_rat=True)),
        ("Asset yield Rs. 8,060/yr", dict(asset_boost=8060.0)),
        ("VB-G RAM G d=125 (same mu_R)", dict(d_bar=125.0)),
        ("VB-G RAM G d=125, -15% mu_R", dict(d_bar=125.0, mu_r_scale=0.85)),
        ("VB-G RAM G d=125, -25% mu_R", dict(d_bar=125.0, mu_r_scale=0.75)),
    ]:
        dr, _, rr, _, _, u0 = _eval(**kw)
        cev0 = 100.0 * (((u0 / u0_base) ** (-2.0)) - 1.0)
        print(f"  {lbl:30s}: d^r={dr:5.2f} ({100*(dr/d0-1):+5.1f}%), rat={100*rr:4.1f}%, CRRA(1.5) CEV={cev0:+5.2f}%")


def run_wcr_check():
    mw = load_market_wages(require_file(os.path.join(DATA_STATE, "Labour_Wage_Rate.parquet"), "Committed under data/state_year/."))
    dmd, asset, wage = {}, {}, {}
    for f in sorted(glob.glob(os.path.join(DATA_STATE, "*_demand_offer.csv"))):
        with open(f, "r", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh); next(rd)
            for r in rd:
                st = r[1].strip().upper()
                if st in ("DN HAVELI AND DD", "LAKSHADWEEP", "TOTAL", "", "WEST BENGAL"): continue
                dmd[(st, int(float(r[24])))] = float(r[13])
    for f in sorted(glob.glob(os.path.join(DATA_STATE, "individual_asset_report *.csv"))):
        with open(f, "r", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh); next(rd)
            for r in rd:
                st = r[1].strip().upper()
                if st in ("DN HAVELI AND DD", "LAKSHADWEEP", "TOTAL", "", "WEST BENGAL"): continue
                asset[(st, int(float(r[7])))] = float(r[6]) - float(r[4])
    for f in sorted(glob.glob(os.path.join(DATA_STATE, "avg_wage_paid *.csv"))):
        with open(f, "r", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh); next(rd)
            for r in rd:
                st = r[1].strip().upper()
                if st in ("DN HAVELI AND DD", "LAKSHADWEEP", "TOTAL", "", "WEST BENGAL"): continue
                wage[(st, int(float(r[16])))] = float(r[15])
    ymap = {"2020-21": 2021, "2021-22": 2022, "2022-23": 2023, "2023-24": 2024}
    ur = {}
    for r in read_xlsx_sheet(require_file(os.path.join(DATA_STATE, "Unemployment and Labour Participation data statewise.xlsx"), "Committed under data/state_year/."), "Unemployment")[1:]:
        if len(r) >= 11 and r[2].strip().upper() != "ALL INDIA":
            yr = ymap.get(r[0].strip())
            try:
                if yr: ur[(r[2].strip().upper(), yr)] = float(r[10])
            except ValueError: pass
    states31 = sorted({s for s, _ in dmd})
    keys = [(s, y) for s in states31 for y in (2021, 2022, 2023, 2024)]
    y = twoway_demean_trends([math.log(dmd[k]) for k in keys], keys)
    cols = [twoway_demean_trends([math.log(1 + asset[k]) for k in keys], keys),
            twoway_demean_trends([ur[k] for k in keys], keys),
            twoway_demean_trends([wage[k] for k in keys], keys),
            twoway_demean_trends([mw[k] for k in keys], keys)]
    X = [[cols[j][i] for j in range(4)] for i in range(len(y))]
    clusters = [k[0] for k in keys]
    n, k, G = len(y), 4, len(states31)
    T_yrs = len({yr for _, yr in keys})
    # Exact rank of absorbed state FE + year FE + state linear trends = 2G + T - 2 (for balanced G x T)
    df_abs = 2 * G + T_yrs - 2
    gidx = {g: [i for i, c in enumerate(clusters) if c == g] for g in states31}
    bu, seu_leg, _ = ols_cluster(y, X, clusters, df_abs=0)
    _, seu_ex, _ = ols_cluster(y, X, clusters, df_abs=df_abs)
    Xi = invert(matmul(transpose(X), X))
    adj_leg = (G / (G - 1)) * ((n - 1) / (n - k))
    adj_ex = (G / (G - 1)) * ((n - 1) / max(1, n - df_abs - k))
    print(f"\n=== WILD CLUSTER BOOTSTRAP (Table 4 Col. 7, B=9,999, Webb 6-pt, df_abs={df_abs}, resid_df={n - df_abs - k}) ===")
    for lbl, j_test in [("NH assets", 0), ("Rural UR", 1), ("MGNREGA wage", 2)]:
        t_leg = bu[j_test] / seu_leg[j_test]
        t_ex = bu[j_test] / seu_ex[j_test]
        keep = [j for j in range(k) if j != j_test]
        Xr = [[X[i][j] for j in keep] for i in range(n)]
        br, _, _ = ols_cluster(y, Xr, clusters, df_abs=df_abs)
        er = [y[i] - sum(Xr[i][p] * br[p] for p in range(k - 1)) for i in range(n)]
        xeg = [[sum(X[i][a] * er[i] for i in gidx[g]) for a in range(k)] for g in states31]
        xxg = [[[sum(X[i][a] * X[i][b] for i in gidx[g]) for b in range(k)] for a in range(k)] for g in states31]
        bg = [[sum(Xi[a][b] * xeg[gi][b] for b in range(k)) for a in range(k)] for gi in range(G)]
        rj = Xi[j_test]
        rng = random.Random(2026)
        webb = [-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)]
        cnt = 0
        for _ in range(9999):
            ws = [rng.choice(webb) for _ in range(G)]
            bs = [sum(ws[gi] * bg[gi][a] for gi in range(G)) for a in range(k)]
            vs = 0.0
            for gi in range(G):
                w, xe, xx = ws[gi], xeg[gi], xxg[gi]
                val = sum(rj[a] * (w * xe[a] - sum(xx[a][c] * bs[c] for c in range(k))) for a in range(k))
                vs += val * val
            if abs(bs[j_test] / math.sqrt(max(1e-30, vs * adj_ex))) >= abs(t_ex):
                cnt += 1
        print(f"  {lbl:14s}: b={bu[j_test]:+.4f} | SE_exact={seu_ex[j_test]:.4f} (t={t_ex:+.2f}) | SE_leg={seu_leg[j_test]:.4f} (t={t_leg:+.2f}) | p_Webb={(cnt + 1) / 10000:.4f}")


def _nelder_mead(fn, x0, steps, max_iter=120, tol=1e-4, x_tol=1e-2, return_diag=False):
    n = len(x0)
    scales = [max(abs(s), 1e-8) for s in steps]
    simplex = [list(x0)]
    for i in range(n):
        pt = list(x0); pt[i] += steps[i]; simplex.append(pt)
    fvals = [fn(p) for p in simplex]
    f_spread, x_diam = float("inf"), float("inf")
    for it in range(1, max_iter + 1):
        order = sorted(range(n + 1), key=lambda i: fvals[i])
        simplex = [simplex[i] for i in order]
        fvals = [fvals[i] for i in order]
        f_spread = max(abs(fvals[i] - fvals[0]) for i in range(1, n + 1))
        x_diam = max(abs(simplex[i][j] - simplex[0][j]) / scales[j] for i in range(1, n + 1) for j in range(n))
        if f_spread < tol and x_diam < x_tol:
            if return_diag:
                return simplex[0], fvals[0], it, True, "CONVERGED", f_spread, x_diam
            return simplex[0], fvals[0], it
        cent = [sum(simplex[i][j] for i in range(n)) / n for j in range(n)]
        xr = [cent[j] + (cent[j] - simplex[n][j]) for j in range(n)]
        fr = fn(xr)
        if fvals[0] <= fr < fvals[n - 1]:
            simplex[n], fvals[n] = xr, fr
        elif fr < fvals[0]:
            xe = [cent[j] + 2.0 * (xr[j] - cent[j]) for j in range(n)]
            fe = fn(xe)
            if fe < fr:
                simplex[n], fvals[n] = xe, fe
            else:
                simplex[n], fvals[n] = xr, fr
        else:
            xc = [cent[j] + 0.5 * (simplex[n][j] - cent[j]) for j in range(n)]
            fc = fn(xc)
            if fc < fvals[n]:
                simplex[n], fvals[n] = xc, fc
            else:
                for i in range(1, n + 1):
                    simplex[i] = [simplex[0][j] + 0.5 * (simplex[i][j] - simplex[0][j]) for j in range(n)]
                    fvals[i] = fn(simplex[i])
    reason = "MAX_ITER_REACHED"
    order = sorted(range(n + 1), key=lambda i: fvals[i])
    simplex = [simplex[i] for i in order]
    fvals = [fvals[i] for i in order]
    f_spread = max(abs(fvals[i] - fvals[0]) for i in range(1, n + 1))
    x_diam = max(abs(simplex[i][j] - simplex[0][j]) / scales[j] for i in range(1, n + 1) for j in range(n))
    if return_diag:
        return simplex[0], fvals[0], max_iter, False, reason, f_spread, x_diam
    return simplex[0], fvals[0], max_iter


def _build_smm_evaluator(n_sim=8000, t_burn=10, t_pan=4, seed=2026):
    m_data = [45.553, 0.06564, 0.10358, 0.06701, 0.35004, -0.0505]
    se_data = [1.484, 0.01124, 0.02811, 0.01498, 0.12148, 0.0899]
    w_diag = [1.0 / (s * s) for s in se_data]
    wg0, c_bar, rho_z, sig_r, alpha_w = 232.44, 5000.0, 0.60, 20.0, 0.15
    rng = random.Random(seed)
    z_eps = [[rng.gauss(0.0, 1.0) for _ in range(t_burn + t_pan)] for _ in range(n_sim)]
    r_eps = [[rng.gauss(0.0, 1.0) for _ in range(t_burn + t_pan)] for _ in range(n_sim)]

    def eval_m(theta, yp_bar, sigma_fixed=None, asset_boost=0.0, d_bar=100.0, mu_r_scale=1.0, wg=wg0):
        if sigma_fixed is None:
            c_star_k, sig_z, mu_r, rho_r, sigma = theta
        else:
            c_star_k, sig_z, mu_r, rho_r = theta
            sigma = sigma_fixed
        if c_star_k <= 6.0 or sig_z <= 0.05 or sig_z >= 2.5 or mu_r <= 20.0 or mu_r >= 220.0 or rho_r <= -0.2 or rho_r >= 0.98 or sigma <= 0.5 or sigma >= 6.0:
            return 1e9, None
        c_star = c_star_k * 1000.0
        phi = wg0 * ((c_star - c_bar) ** (-sigma))
        c_tgt = c_bar + (wg / phi) ** (1.0 / sigma)
        sz0 = sig_z / math.sqrt(1.0 - rho_z * rho_z)
        sr0 = sig_r / math.sqrt(1.0 - rho_r * rho_r)
        cap_eff = mu_r * mu_r_scale - alpha_w * (wg - wg0)
        sd = s100 = sr = su0 = 0.0
        n0 = n01 = n1 = n11 = 0
        for i in range(n_sim):
            ze, re = z_eps[i], r_eps[i]
            z, eta = sz0 * ze[0], sr0 * re[0]
            for t in range(1, t_burn):
                z = rho_z * z + sig_z * ze[t]
                eta = rho_r * eta + sig_r * re[t]
            pr = None
            for t in range(t_burn, t_burn + t_pan):
                z = rho_z * z + sig_z * ze[t]
                eta = rho_r * eta + sig_r * re[t]
                yp = yp_bar * math.exp(z) + asset_boost
                ds = max(0.0, min(d_bar, (c_tgt - yp) / wg))
                cap = max(0.0, min(d_bar, cap_eff + eta))
                dr, rat = (cap, 1) if ds > cap + 1e-12 else (ds, 0)
                c = yp + wg * dr
                su0 += (max(100.0, c) ** (-0.5)) / (-0.5)
                sd += dr; sr += rat
                if dr >= 99.999:
                    s100 += 1
                if pr is not None:
                    if pr == 0:
                        n0 += 1; n01 += rat
                    else:
                        n1 += 1; n11 += rat
                pr = rat
        nt = n_sim * t_pan
        return 0.0, (sd / nt, s100 / nt, sr / nt, n01 / max(1, n0), n11 / max(1, n1), su0 / nt)

    def obj(theta, yp_bar, sigma_fixed=None):
        pen, m0 = eval_m(theta, yp_bar, sigma_fixed=sigma_fixed)
        if pen > 0:
            return pen
        _, mp = eval_m(theta, yp_bar, sigma_fixed=sigma_fixed, wg=wg0 + 10.0)
        ms = [m0[0], m0[1], m0[2], m0[3], m0[4], (mp[0] - m0[0]) / 10.0]
        return sum(w_diag[j] * (ms[j] - m_data[j]) ** 2 for j in range(6))

    return eval_m, obj


def _smm_jacobian_se(eval_m, theta, yp, w_diag, sigma_fixed=None, wg0=232.44):
    k = len(theta)
    steps = [0.5, 0.02, 1.5, 0.03] + ([0.1] if sigma_fixed is None else [])
    def mvec(th):
        pen, m0 = eval_m(th, yp, sigma_fixed=sigma_fixed)
        if pen > 0:
            raise ValueError("Theta stepped outside feasible domain in Jacobian.")
        _, mp = eval_m(th, yp, sigma_fixed=sigma_fixed, wg=wg0 + 10.0)
        return [m0[0], m0[1], m0[2], m0[3], m0[4], (mp[0] - m0[0]) / 10.0]
    G = [[0.0] * k for _ in range(6)]
    for j in range(k):
        tp = list(theta); tp[j] += steps[j]
        tm = list(theta); tm[j] -= steps[j]
        mp_v, mm_v = mvec(tp), mvec(tm)
        for i in range(6):
            G[i][j] = (mp_v[i] - mm_v[i]) / (2.0 * steps[j])
    GtWG = [[sum(G[i][a] * w_diag[i] * G[i][b] for i in range(6)) for b in range(k)] for a in range(k)]
    cov = invert(GtWG)
    return [math.sqrt(max(0.0, cov[j][j])) for j in range(k)], mvec(theta)


def _chi2_sf(x, df):
    if x <= 0:
        return 1.0
    if df == 1:
        return math.erfc(math.sqrt(x / 2.0))
    if df == 2:
        return math.exp(-x / 2.0)
    return float("nan")


def run_smm_estimate():
    import json
    print("\n=== TABLE 9 FULL SMM OPTIMIZATION (Nelder-Mead, S=15,000, seed=2026) ===")
    m_data = [45.553, 0.06564, 0.10358, 0.06701, 0.35004, -0.0505]
    se_data = [1.484, 0.01124, 0.02811, 0.01498, 0.12148, 0.0899]
    w_diag = [1.0 / (s * s) for s in se_data]
    eval_m, obj = _build_smm_evaluator(n_sim=15000, seed=2026)
    yp = 16857.0
    runs = [
        ("5-param Start A", [28.0, 0.70, 105.0, 0.55, 2.0], [3.0, 0.15, 8.0, 0.12, 0.6], None, 1),
        ("5-param Start B", [35.0, 0.45, 95.0, 0.30, 3.5], [3.0, 0.15, 8.0, 0.12, 0.6], None, 1),
        ("4-param (sigma=2.0)", [28.0, 0.70, 105.0, 0.55], [3.0, 0.15, 8.0, 0.12], 2.0, 2),
    ]
    summary = {
        "n_sim": 15000,
        "seed": 2026,
        "timing": "ex-post static-state KKT rule (current z_it observed before choosing d_it^d)",
        "weighting_matrix_type": "diagonal_inverse_variance_approximation (cross-moment covariance omitted; G=31)",
        "empirical_moments": m_data,
        "empirical_se": se_data,
        "w_diag": w_diag,
        "runs": [],
    }
    for lbl, x0, steps, sf, df in runs:
        th, J, it, conv, status, f_sp, x_dm = _nelder_mead(lambda t: obj(t, yp, sigma_fixed=sf), x0, steps, max_iter=150, tol=1e-4, x_tol=1e-2, return_diag=True)
        ses, ms = _smm_jacobian_se(eval_m, th, yp, w_diag, sigma_fixed=sf)
        pval = _chi2_sf(J, df)
        print(f"  {lbl:20s}: {status} (iters={it}, f_spread={f_sp:.2e}, x_diam={x_dm:.2e}), J={J:.4f} (df={df}, p={pval:.3f})")
        pnames = ["c*_k", "sig_z", "mu_R", "rho_R"] + (["sigma"] if sf is None else [])
        for nm, val, se in zip(pnames, th, ses):
            print(f"    {nm:8s} = {val:8.4f} (SE {se:.4f})")
        zscores = [(ms[i] - m_data[i]) / se_data[i] for i in range(6)]
        print(f"    Moments sim : {[round(v, 4) for v in ms]}")
        print(f"    z-scores    : {[round(z, 2) for z in zscores]}")
        summary["runs"].append({"label": lbl, "status": status, "converged": conv, "iters": it, "f_spread": f_sp, "x_diam": x_dm, "J": J, "df": df, "p": pval, "theta": th, "se": ses, "sim_moments": ms, "z_scores": zscores})
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "smm_estimation_results.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print(f"  Saved {os.path.join(OUT, 'smm_estimation_results.json')}")


def run_smm_days_sensitivity():
    print("\n=== ONLINE APPENDIX TABLE 25 PANEL C: PRIVATE-EMPLOYMENT DAYS SENSITIVITY (sigma=2.0, S=8,000, seed=2026) ===")
    wp0 = 421.42
    eval_m, obj = _build_smm_evaluator(n_sim=8000, seed=2026)
    for days in (25, 40, 60, 80):
        yp = days * wp0
        x0 = [yp / 1000.0 + 12.0, 0.74, 107.5, 0.59]
        th, J, it = _nelder_mead(lambda t: obj(t, yp, sigma_fixed=2.0), x0, [3.0, 0.15, 8.0, 0.12], max_iter=100)
        _, m0 = eval_m(th, yp, sigma_fixed=2.0)
        _, m_sq = eval_m(th, yp, sigma_fixed=2.0, d_bar=125.0, mu_r_scale=0.75)
        cev_sq = 100.0 * (((m_sq[5] / m0[5]) ** (-2.0)) - 1.0)
        target_d = m0[0] * (1.0 - 0.4505)
        lo, hi = 0.0, 40000.0
        for _ in range(25):
            mid = 0.5 * (lo + hi)
            _, mm = eval_m(th, yp, sigma_fixed=2.0, asset_boost=mid)
            if mm[0] > target_d:
                lo = mid
            else:
                hi = mid
        print(f"  days={days:2d} (Yp={yp:6,.0f}) | c*={th[0]:5.2f}k | sig_z={th[1]:.3f} | mu_R={th[2]:5.1f} | rho_R={th[3]:.2f} | J={J:.3f} (it={it:3d}) | A_req={0.5*(lo+hi):6,.0f} | Sq25 d={m_sq[0]:5.2f} CEV={cev_sq:+5.2f}%")


if __name__ == "__main__":
    if "--smm-estimate" in sys.argv:
        run_smm_estimate()
    elif "--smm-days-sensitivity" in sys.argv:
        run_smm_days_sensitivity()
    else:
        run_all()
        run_wcr_check()
        print("\n=== MONTE CARLO SIMULATION (Table 3, N=100,000) ===")
        for label, kw in [
            ("Baseline (R=50, A=0)", dict(R_base=50.0, asset_boost=0.0)),
            ("Moderate rationing (R=35)", dict(R_base=35.0, asset_boost=0.0)),
            ("Asset yield 3,500", dict(R_base=50.0, asset_boost=3500.0)),
            ("Higher wage (wg=300)", dict(R_base=50.0, wg=300.0)),
        ]:
            d, r, b, y = run_simulation(**kw)
            print(f"  {label:28s}: d*={d:5.2f}, d^r*={r:5.2f}, bind={b:4.1f}%, Y={y:7.1f}")
        run_gp_analysis()
        run_smm_verification()
