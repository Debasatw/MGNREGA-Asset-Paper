"""
Dynamic Bellman asset-allocation and buffer-stock savings model for Section 8.5 of:
"Do Public-Works Assets Reduce Reliance on Workfare? Evidence from MGNREGA
and a Dynamic Model with Administrative Rationing".

Pure Python stdlib (zero third-party dependencies).
Solves the infinite-horizon dynamic buffer-stock model via Value Function Iteration (VFI)
with endogenous borrowing-constrained savings b_{t+1} >= 0, Markov income shock z_t,
Markov rationing cap R_t, and an exogenous decaying durable asset grant A_t = (1-delta)^(t-1)*A_0
(construction at t=0 with +15d cap relaxation and zero asset income; gross yield theta*A_0 starting at t=1).
Theoretical objective uses u(c_t) - PHI * d_t^d with d_t^r = min(d_t^d, R_t); because PHI > 0 and
continuation values do not depend on latent d_t^d, d_t^d = d_t^r strictly dominates d_t^d > R_t.
Pass --check-equiv to verify machine-precision equivalence (max|dV| = 0.00e+00).
"""

import math
import os
import random

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "outputs")

# Baseline parameters aligned with SMM (Section 8.2 / Table 11) and Table 14 unit cost
WG = 232.44          # Rs./day
YP_BAR = 16857.0     # Rs./yr baseline private income scale
C_BAR = 5000.0       # Rs./yr subsistence floor
C_STAR = 28560.0     # Rs./yr target consumption (Table 11, sigma=2.0)
SIGMA = 2.0          # CRRA curvature
PHI = WG * ((C_STAR - C_BAR) ** (-SIGMA))
BETA = 0.90          # Discount factor (beta*(1+r) = 0.936 < 1 -> impatient buffer stock)
R_SAV = 0.04         # Annual net return on liquid savings
DELTA = 0.10         # Annual durable asset depreciation rate
UNIT_COST = 39650.0  # Mean Category IV unit cost (Table 14)
THETA_A0 = 8060.0    # Baseline annual yield of one durable asset (Table 10 Panel C)

# Discrete Markov approximations aligned to SMM (rho_z=0.60, sig_z=0.74, r0=10.4%, p11=35.0%)
# 5-state Tauchen grid for z_t (stationary SD = 0.74 / sqrt(1-0.36) = 0.925)
def tauchen(n=5, rho=0.60, sig_eps=0.74, m=2.0):
    sig_y = sig_eps / math.sqrt(1.0 - rho * rho)
    z_max = m * sig_y
    grid = [-z_max + 2.0 * z_max * i / (n - 1) for i in range(n)]
    step = grid[1] - grid[0]

    def norm_cdf(x):
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    P = []
    for i in range(n):
        row = []
        for j in range(n):
            if j == 0:
                row.append(norm_cdf((grid[0] - rho * grid[i] + step / 2.0) / sig_eps))
            elif j == n - 1:
                row.append(1.0 - norm_cdf((grid[-1] - rho * grid[i] - step / 2.0) / sig_eps))
            else:
                hi = norm_cdf((grid[j] - rho * grid[i] + step / 2.0) / sig_eps)
                lo = norm_cdf((grid[j] - rho * grid[i] - step / 2.0) / sig_eps)
                row.append(hi - lo)
        P.append(row)
    return grid, P


def util(c):
    if c <= C_BAR + 10.0:
        return -1e6
    return ((c - C_BAR) ** (1.0 - SIGMA)) / (1.0 - SIGMA)


# Rationing Markov chain calibrated to empirical GP moments:
# stationary P(R_low) = 0.1036, P(low|low) = 0.3500 => P(low|high) = 0.0751
def rat_chain(cap_hi=100.0, cap_lo=50.0, p11=0.3500, r_bar=0.1036):
    p01 = r_bar * (1.0 - p11) / (1.0 - r_bar)
    return [cap_hi, cap_lo], [[1.0 - p01, p01], [1.0 - p11, p11]]


# Savings grid b in [0, 200000] (in Rs., 20 points, finer near zero; <2-3% at upper cap)
B_GRID = [0, 500, 1000, 2000, 3500, 5500, 8000, 11000, 15000, 20000, 26000, 33000, 42000, 54000, 68000, 85000, 105000, 130000, 160000, 200000]


def solve_vfi(z_grid, Pz, r_caps, Pr, asset_income=0.0, d_bar=100.0, max_iter=250, tol=1e-6, htm_only=False):
    nz, nr, nb = len(z_grid), len(r_caps), (1 if htm_only else len(B_GRID))
    b_vals = [0.0] if htm_only else B_GRID
    V = [[[util(C_STAR) / (1.0 - BETA) for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
    pol_b = [[[0 for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
    pol_d = [[[0.0 for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
    pol_c = [[[C_STAR for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]

    P_joint = [[[(jz, jr, Pz[iz][jz] * Pr[ir][jr]) for jz in range(nz) for jr in range(nr)] for ir in range(nr)] for iz in range(nz)]

    for _it in range(max_iter):
        EV = [[[0.0 for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
        for iz in range(nz):
            for ir in range(nr):
                pj = P_joint[iz][ir]
                for jb in range(nb):
                    EV[iz][ir][jb] = BETA * sum(w * V[jz][jr][jb] for jz, jr, w in pj)

        V_new = [[[0.0 for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
        max_diff = 0.0
        for iz in range(nz):
            yp = YP_BAR * math.exp(z_grid[iz]) + asset_income
            for ir in range(nr):
                d_max = min(d_bar, r_caps[ir])
                ev_row = EV[iz][ir]
                for ib in range(nb):
                    coh_no_d = (1.0 + R_SAV) * b_vals[ib] + yp
                    best_v = -1e18
                    best_jb, best_d, best_c = 0, 0.0, C_BAR + 100.0
                    for jb in range(nb):
                        b_next = b_vals[jb]
                        d_unc = (C_STAR + b_next - coh_no_d) / WG
                        d_opt = 0.0 if d_unc < 0.0 else (d_max if d_unc > d_max else d_unc)
                        c_opt = coh_no_d + WG * d_opt - b_next
                        val = util(c_opt) - PHI * d_opt + ev_row[jb]
                        if val > best_v:
                            best_v, best_jb, best_d, best_c = val, jb, d_opt, c_opt
                    V_new[iz][ir][ib] = best_v
                    pol_b[iz][ir][ib], pol_d[iz][ir][ib], pol_c[iz][ir][ib] = best_jb, best_d, best_c
                    diff = abs(best_v - V[iz][ir][ib])
                    if diff > max_diff:
                        max_diff = diff
        V = V_new
        # Howard policy evaluation (15 steps) for rapid exact convergence
        for _h in range(15):
            V_ev = [[[0.0 for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
            for iz in range(nz):
                for ir in range(nr):
                    pj = P_joint[iz][ir]
                    for ib in range(nb):
                        jb = pol_b[iz][ir][ib]
                        u_flow = util(pol_c[iz][ir][ib]) - PHI * pol_d[iz][ir][ib]
                        V_ev[iz][ir][ib] = u_flow + BETA * sum(w * V[jz][jr][jb] for jz, jr, w in pj)
            V = V_ev
        if max_diff < tol:
            break
    return V, pol_b, pol_d, pol_c, b_vals


def solve_finite_irf(z_grid, Pz, r_caps, Pr, V_ss, a_path, d_bar=100.0, r_override_t0=None):
    """Backward induction for deterministic decaying durable asset path A_0..A_T ending at V_ss."""
    T = len(a_path)
    nz, nr, nb = len(z_grid), len(r_caps), len(B_GRID)
    V_next = V_ss
    pol_b_t, pol_d_t, pol_c_t = [None] * T, [None] * T, [None] * T
    P_joint = [[[(jz, jr, Pz[iz][jz] * Pr[ir][jr]) for jz in range(nz) for jr in range(nr)] for ir in range(nr)] for iz in range(nz)]

    for t in range(T - 1, -1, -1):
        EV = [[[0.0] * nb for _ in range(nr)] for _ in range(nz)]
        for iz in range(nz):
            for ir in range(nr):
                pj = P_joint[iz][ir]
                for jb in range(nb):
                    EV[iz][ir][jb] = BETA * sum(w * V_next[jz][jr][jb] for jz, jr, w in pj)
        V_cur = [[[0.0] * nb for _ in range(nr)] for _ in range(nz)]
        pb = [[[0] * nb for _ in range(nr)] for _ in range(nz)]
        pd = [[[0.0] * nb for _ in range(nr)] for _ in range(nz)]
        pc = [[[0.0] * nb for _ in range(nr)] for _ in range(nz)]
        ainc = a_path[t]
        for iz in range(nz):
            yp = YP_BAR * math.exp(z_grid[iz]) + ainc
            for ir in range(nr):
                cap = r_caps[ir] + (r_override_t0 if (t == 0 and r_override_t0 is not None) else 0.0)
                d_max = max(0.0, min(d_bar, cap))
                ev_row = EV[iz][ir]
                for ib in range(nb):
                    coh_no_d = (1.0 + R_SAV) * B_GRID[ib] + yp
                    best_v, best_jb, best_d, best_c = -1e18, 0, 0.0, C_BAR + 100.0
                    for jb in range(nb):
                        bn = B_GRID[jb]
                        d_unc = (C_STAR + bn - coh_no_d) / WG
                        d_opt = 0.0 if d_unc < 0.0 else (d_max if d_unc > d_max else d_unc)
                        c_opt = coh_no_d + WG * d_opt - bn
                        val = util(c_opt) - PHI * d_opt + ev_row[jb]
                        if val > best_v:
                            best_v, best_jb, best_d, best_c = val, jb, d_opt, c_opt
                    V_cur[iz][ir][ib] = best_v
                    pb[iz][ir][ib], pd[iz][ir][ib], pc[iz][ir][ib] = best_jb, best_d, best_c
        V_next = V_cur
        pol_b_t[t], pol_d_t[t], pol_c_t[t] = pb, pd, pc
    return pol_b_t, pol_d_t, pol_c_t


def simulate_ss(z_grid, Pz, r_caps, Pr, pol_b, pol_d, pol_c, b_vals, n_hh=8000, t_burn=25, t_keep=10, seed=2026):
    rng = random.Random(seed)
    nz, nr = len(z_grid), len(r_caps)
    # CDFs
    cz = [[sum(Pz[i][:j + 1]) for j in range(nz)] for i in range(nz)]
    cr = [[sum(Pr[i][:j + 1]) for j in range(nr)] for i in range(nr)]

    def draw(cdf):
        u = rng.random()
        for j, p in enumerate(cdf):
            if u <= p:
                return j
        return len(cdf) - 1

    sd = sb = sbind = su0 = srat = szero = s100 = sc = 0.0
    states_end = []
    for _ in range(n_hh):
        iz, ir, ib = nz // 2, 0, 0
        for _t in range(t_burn):
            ib = pol_b[iz][ir][ib]
            iz, ir = draw(cz[iz]), draw(cr[ir])
        for t in range(t_keep):
            d = pol_d[iz][ir][ib]
            c = pol_c[iz][ir][ib]
            jb = pol_b[iz][ir][ib]
            sd += d; sb += b_vals[ib]; sc += c
            if jb == 0:
                sbind += 1.0
            if d <= 1e-9:
                szero += 1.0
            if d >= 99.99:
                s100 += 1.0
            if ir == 1 and d >= r_caps[1] - 1e-6:
                srat += 1.0
            su0 += (max(100.0, c) ** (-0.5)) / (-0.5)
            ib = jb
            iz, ir = draw(cz[iz]), draw(cr[ir])
        states_end.append((iz, ir, ib))
    nt = n_hh * t_keep
    return {
        "d": sd / nt, "b": sb / nt, "c": sc / nt, "bind_b0": 100 * sbind / nt,
        "zero_d": 100 * szero / nt, "s100": 100 * s100 / nt, "rat": 100 * srat / nt,
        "u0": su0 / nt, "states_end": states_end,
    }


def simulate_irf(states0, z_grid, Pz, r_caps, Pr, pol_b_t, pol_d_t, pol_c_t, seed=99):
    rng = random.Random(seed)
    nz, nr = len(z_grid), len(r_caps)
    cz = [[sum(Pz[i][:j + 1]) for j in range(nz)] for i in range(nz)]
    cr = [[sum(Pr[i][:j + 1]) for j in range(nr)] for i in range(nr)]

    def draw(cdf):
        u = rng.random()
        for j, p in enumerate(cdf):
            if u <= p:
                return j
        return len(cdf) - 1

    T = len(pol_d_t)
    d_avg, b_avg, z_avg, c_avg = [0.0] * T, [0.0] * T, [0.0] * T, [0.0] * T
    n = len(states0)
    for iz, ir, ib in states0:
        for t in range(T):
            d = pol_d_t[t][iz][ir][ib]
            d_avg[t] += d
            b_avg[t] += B_GRID[ib]
            c_avg[t] += pol_c_t[t][iz][ir][ib]
            if d <= 1e-9:
                z_avg[t] += 1.0
            ib = pol_b_t[t][iz][ir][ib]
            iz, ir = draw(cz[iz]), draw(cr[ir])
    return [x / n for x in d_avg], [x / n for x in b_avg], [100 * x / n for x in z_avg], [x / n for x in c_avg]


def main():
    z_grid, Pz = tauchen(5, rho=0.60, sig_eps=0.74, m=2.0)
    rc_base, Pr_base = rat_chain(cap_hi=100.0, cap_lo=50.0, p11=0.35, r_bar=0.1036)
    # VB-G RAM G -25% rationing squeeze: low cap falls to 25 days, binding incidence jumps ~27.9%
    rc_sq, Pr_sq = rat_chain(cap_hi=100.0, cap_lo=25.0, p11=0.50, r_bar=0.279)

    print("=== 1. STEADY-STATE: HAND-TO-MOUTH vs. DYNAMIC BUFFER-STOCK SAVINGS ===")
    _, pb_h, pd_h, pc_h, bv_h = solve_vfi(z_grid, Pz, rc_base, Pr_base, htm_only=True)
    sh = simulate_ss(z_grid, Pz, rc_base, Pr_base, pb_h, pd_h, pc_h, bv_h)
    _, pb_h_s, pd_h_s, pc_h_s, _ = solve_vfi(z_grid, Pz, rc_sq, Pr_sq, d_bar=125.0, htm_only=True)
    sh_s = simulate_ss(z_grid, Pz, rc_sq, Pr_sq, pb_h_s, pd_h_s, pc_h_s, bv_h)
    cev_h = 100.0 * ((sh_s["u0"] / sh["u0"]) ** (-2.0) - 1.0)
    print(f"  HTM Baseline   : d={sh['d']:.2f}d | zero_d={sh['zero_d']:.1f}% | rat={sh['rat']:.1f}% | c=Rs.{sh['c']:,.0f}")
    print(f"  HTM VB-G Sq25  : d={sh_s['d']:.2f}d | rat={sh_s['rat']:.1f}% | CRRA CEV={cev_h:+.2f}%")

    V_d, pb_d, pd_d, pc_d, bv_d = solve_vfi(z_grid, Pz, rc_base, Pr_base, htm_only=False)
    sd = simulate_ss(z_grid, Pz, rc_base, Pr_base, pb_d, pd_d, pc_d, bv_d)
    _, pb_d_s, pd_d_s, pc_d_s, _ = solve_vfi(z_grid, Pz, rc_sq, Pr_sq, d_bar=125.0, htm_only=False)
    sd_s = simulate_ss(z_grid, Pz, rc_sq, Pr_sq, pb_d_s, pd_d_s, pc_d_s, bv_d)
    cev_d = 100.0 * ((sd_s["u0"] / sd["u0"]) ** (-2.0) - 1.0)
    print(f"  Dyn Baseline   : d={sd['d']:.2f}d | mean b=Rs.{sd['b']:,.0f} | Pr(b'=0)={sd['bind_b0']:.1f}% | zero_d={sd['zero_d']:.1f}% | rat={sd['rat']:.1f}% | c=Rs.{sd['c']:,.0f}")
    print(f"  Dyn VB-G Sq25  : d={sd_s['d']:.2f}d | mean b=Rs.{sd_s['b']:,.0f} | Pr(b'=0)={sd_s['bind_b0']:.1f}% | rat={sd_s['rat']:.1f}% | CRRA CEV={cev_d:+.2f}%")

    print("\n=== 2. 10-YEAR DYNAMIC IRF: ONE-TIME CAT IV ASSET (Rs.39,650, theta*A0=Rs.8,060/yr, delta=0.10) ===")
    # t=0: construction phase (+15d cap relaxation, A_0=0); t=1..12: decaying stock A_t = (1-delta)^(t-1)
    T = 13
    a_ctrl = [0.0] * T
    a_stock = [0.0] + [THETA_A0 * ((1.0 - DELTA) ** (t - 1)) for t in range(1, T)]
    # Baseline control path (no grant)
    pb_0, pd_0, pc_0 = solve_finite_irf(z_grid, Pz, rc_base, Pr_base, V_d, a_ctrl, r_override_t0=None)
    d0, b0, z0, c0 = simulate_irf(sd["states_end"], z_grid, Pz, rc_base, Pr_base, pb_0, pd_0, pc_0, seed=123)
    # Treatment path: t=0 construction (+15d cap), t>=1 decaying durable asset
    pb_1, pd_1, pc_1 = solve_finite_irf(z_grid, Pz, rc_base, Pr_base, V_d, a_stock, r_override_t0=15.0)
    d1, b1, z1, c1 = simulate_irf(sd["states_end"], z_grid, Pz, rc_base, Pr_base, pb_1, pd_1, pc_1, seed=123)
    # Pure stock path (no t=0 cap relaxation) for comparison
    pb_2, pd_2, pc_2 = solve_finite_irf(z_grid, Pz, rc_base, Pr_base, V_d, a_stock, r_override_t0=None)
    d2, b2, z2, c2 = simulate_irf(sd["states_end"], z_grid, Pz, rc_base, Pr_base, pb_2, pd_2, pc_2, seed=123)

    pv_sav = 0.0
    pv_sav_pure = 0.0
    print("  t |  theta*A_t | d_ctrl |  d_tr | dDiff(d) |  dDiff% | dB(Rs.) | zero_d(ctrl->tr) | PureDiff(d)")
    for t in range(11):
        dd = d1[t] - d0[t]
        dd_p = d2[t] - d0[t]
        if t >= 1:
            pv_sav += ((1.0 + R_SAV) ** (-t)) * WG * (-dd)
            pv_sav_pure += ((1.0 + R_SAV) ** (-t)) * WG * (-dd_p)
        print(f"  {t:2d}| Rs.{a_stock[t]:6,.0f}  | {d0[t]:6.2f} | {d1[t]:5.2f} | {dd:+8.2f} | {100*dd/d0[t]:+6.1f}% | {b1[t]-b0[t]:+7.0f} | {z0[t]:4.1f}% -> {z1[t]:4.1f}%   | {dd_p:+6.2f}d")
    print(f"  10-yr PV fiscal wage savings (w/ t=0 constr.): Rs.{pv_sav:,.0f} ({100*pv_sav/UNIT_COST:.1f}% of Rs.39,650 cost)")
    print(f"  10-yr PV fiscal wage savings (pure stock)    : Rs.{pv_sav_pure:,.0f} ({100*pv_sav_pure/UNIT_COST:.1f}% of Rs.39,650 cost)")

    # Steady-state permanent asset stock (delta=0.10 replaced yearly)
    V_p, pb_p, pd_p, pc_p, _ = solve_vfi(z_grid, Pz, rc_base, Pr_base, asset_income=THETA_A0, htm_only=False)
    sp = simulate_ss(z_grid, Pz, rc_base, Pr_base, pb_p, pd_p, pc_p, bv_d)
    cev_p = 100.0 * ((sp["u0"] / sd["u0"]) ** (-2.0) - 1.0)
    print(f"\n=== 3. PERMANENT ASSET STOCK (Rs.8,060/yr) WITH DYNAMIC SAVINGS ===")
    print(f"  d={sp['d']:.2f}d ({100*(sp['d']-sd['d'])/sd['d']:+.1f}%) | mean b=Rs.{sp['b']:,.0f} | Pr(b'=0)={sp['bind_b0']:.1f}% | zero_d={sp['zero_d']:.1f}% | CRRA CEV={cev_p:+.2f}%")
    print(f"  Annual wage savings: Rs.{WG*(sd['d']-sp['d']):,.0f}/yr vs. maintenance cost delta*39,650 = Rs.{DELTA*UNIT_COST:,.0f}/yr")


def check_latent_equivalence():
    """Verify equivalence between -PHI*d_t^r and maximizing over latent d_t^d in [0, d_bar] with -PHI*d_t^d.
    Tests a finite set of candidate demands (below, at, and above cap) across both unrationed and rationed states;
    analytical dominance (phi > 0, no continuation dependence on d_t^d) guarantees the general result."""
    z_grid, Pz = tauchen(5, rho=0.60, sig_eps=0.74, m=2.0)
    rc, Pr = rat_chain(cap_hi=100.0, cap_lo=50.0, p11=0.35, r_bar=0.1036)
    V_ref, pb_ref, pd_ref, pc_ref, _ = solve_vfi(z_grid, Pz, rc, Pr)
    nz, nr, nb = len(z_grid), len(rc), len(B_GRID)
    V = [[[util(C_STAR) / (1.0 - BETA) for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
    pb = [[[0] * nb for _ in range(nr)] for _ in range(nz)]
    pdd = [[[0.0] * nb for _ in range(nr)] for _ in range(nz)]
    pdr = [[[0.0] * nb for _ in range(nr)] for _ in range(nz)]
    pc = [[[C_STAR] * nb for _ in range(nr)] for _ in range(nz)]
    P_joint = [[[(jz, jr, Pz[iz][jz] * Pr[ir][jr]) for jz in range(nz) for jr in range(nr)] for ir in range(nr)] for iz in range(nz)]
    iters = 0
    for it in range(1, 251):
        iters = it
        EV = [[[BETA * sum(w * V[jz][jr][jb] for jz, jr, w in P_joint[iz][ir]) for jb in range(nb)] for ir in range(nr)] for iz in range(nz)]
        Vn = [[[0.0] * nb for _ in range(nr)] for _ in range(nz)]
        md = 0.0
        for iz in range(nz):
            yp = YP_BAR * math.exp(z_grid[iz])
            for ir in range(nr):
                cap = min(100.0, rc[ir])
                ev = EV[iz][ir]
                for ib in range(nb):
                    coh = (1.0 + R_SAV) * B_GRID[ib] + yp
                    bv, bj, bdd, bdr, bc = -1e18, 0, 0.0, 0.0, C_BAR + 100.0
                    for jb in range(nb):
                        bn = B_GRID[jb]
                        du = (C_STAR + bn - coh) / WG
                        dopt = 0.0 if du < 0.0 else (cap if du > cap else du)
                        # Test demands below cap, at cap, and above cap (in both ir=0 unrationed and ir=1 rationed)
                        for dd in (max(0.0, dopt - 5.0), dopt, cap, min(100.0, cap + 10.0), 100.0):
                            dr = min(dd, cap)
                            co = coh + WG * dr - bn
                            val = util(co) - PHI * dd + ev[jb]
                            if val > bv:
                                bv, bj, bdd, bdr, bc = val, jb, dd, dr, co
                    Vn[iz][ir][ib], pb[iz][ir][ib], pdd[iz][ir][ib], pdr[iz][ir][ib], pc[iz][ir][ib] = bv, bj, bdd, bdr, bc
                    md = max(md, abs(bv - V[iz][ir][ib]))
        V = Vn
        for _h in range(15):
            V = [[[util(pc[iz][ir][ib]) - PHI * pdd[iz][ir][ib] + BETA * sum(w * V[jz][jr][pb[iz][ir][ib]] for jz, jr, w in P_joint[iz][ir])
                   for ib in range(nb)] for ir in range(nr)] for iz in range(nz)]
        if md < 1e-6:
            break
    dV = max(abs(V_ref[i][j][k] - V[i][j][k]) for i in range(nz) for j in range(nr) for k in range(nb))
    dd_r = max(abs(pdd[i][j][k] - pdr[i][j][k]) for i in range(nz) for j in range(nr) for k in range(nb))
    dd = max(abs(pd_ref[i][j][k] - pdr[i][j][k]) for i in range(nz) for j in range(nr) for k in range(nb))
    db = max(abs(pb_ref[i][j][k] - pb[i][j][k]) for i in range(nz) for j in range(nr) for k in range(nb))
    dc = max(abs(pc_ref[i][j][k] - pc[i][j][k]) for i in range(nz) for j in range(nr) for k in range(nb))
    floor_hits = sum(1 for i in range(nz) for j in range(nr) for k in range(nb) if pc[i][j][k] <= C_BAR + 10.0)
    print(f"EQUIVALENCE CHECK (-phi*d^r vs -phi*d^d, iters={iters}, resid={md:.2e}, floor_hits={floor_hits}): max|dV|={dV:.2e}, max|dd-dr|={dd_r:.2e}, max|d_old-d_new|={dd:.2e}, max|db|={db}, max|dc|={dc:.2e}")


def run_sensitivity():
    """Reproduce Online Appendix Table 25 Panels A-B using CRN (n_hh=8,000, seeds 2026 SS / 123 IRF)."""
    global B_GRID
    orig = list(B_GRID)
    def predraw(n, t, seed):
        rng = random.Random(seed)
        return [[(rng.random(), rng.random()) for _ in range(t)] for _ in range(n)]
    sh_ss = predraw(8000, 35, 2026)
    sh_irf = predraw(8000, 13, 123)
    def sim_ss_c(z_g, Pz, rc, Pr, pb, pd, pc, bv):
        nz, nr = len(z_g), len(rc)
        cz = [[sum(Pz[i][:j + 1]) for j in range(nz)] for i in range(nz)]
        cr = [[sum(Pr[i][:j + 1]) for j in range(nr)] for i in range(nr)]
        def idx(cdf, u):
            for j, p in enumerate(cdf):
                if u <= p: return j
            return len(cdf) - 1
        sd = sb = stop = srat = su0 = 0.0; states = []; bm = bv[-1]
        for sh in sh_ss:
            iz, ir, ib = nz // 2, 0, 0
            for t in range(25):
                ib = pb[iz][ir][ib]; iz, ir = idx(cz[iz], sh[t][0]), idx(cr[ir], sh[t][1])
            for t in range(25, 35):
                d, c, jb = pd[iz][ir][ib], pc[iz][ir][ib], pb[iz][ir][ib]
                sd += d; sb += bv[ib]
                if bv[ib] >= bm - 1e-6: stop += 1.0
                if ir == 1 and d >= rc[1] - 1e-6: srat += 1.0
                su0 += (max(100.0, c) ** (-0.5)) / (-0.5)
                ib = jb; iz, ir = idx(cz[iz], sh[t][0]), idx(cr[ir], sh[t][1])
            states.append((iz, ir, ib))
        nt = len(sh_ss) * 10
        return sd / nt, sb / nt, 100 * stop / nt, 100 * srat / nt, su0 / nt, states
    def sim_irf_c(st0, z_g, Pz, rc, Pr, pbt, pdt):
        nz, nr = len(z_g), len(rc)
        cz = [[sum(Pz[i][:j + 1]) for j in range(nz)] for i in range(nz)]
        cr = [[sum(Pr[i][:j + 1]) for j in range(nr)] for i in range(nr)]
        def idx(cdf, u):
            for j, p in enumerate(cdf):
                if u <= p: return j
            return len(cdf) - 1
        T = len(pdt); da = [0.0] * T; n = len(st0)
        for h, (iz, ir, ib) in enumerate(st0):
            sh = sh_irf[h]
            for t in range(T):
                da[t] += pdt[t][iz][ir][ib]; ib = pbt[t][iz][ir][ib]
                iz, ir = idx(cz[iz], sh[t][0]), idx(cr[ir], sh[t][1])
        return [x / n for x in da]
    def ev(lbl, bg, cap_lo=50.0, r_bar=0.1036, p11=0.35):
        B_GRID = bg
        zg, Pz = tauchen(5, rho=0.60, sig_eps=0.74, m=2.0)
        rc, Pr = rat_chain(100.0, cap_lo, p11, r_bar)
        rcs, Prs = rat_chain(100.0, 25.0, 0.50, 0.279)
        Vd, pbd, pdd, pcd, bv = solve_vfi(zg, Pz, rc, Pr)
        _, pbs, pds, pcs, _ = solve_vfi(zg, Pz, rcs, Prs, d_bar=125.0)
        d, b, top, rat, u0, st = sim_ss_c(zg, Pz, rc, Pr, pbd, pdd, pcd, bv)
        _, _, _, _, u0s, _ = sim_ss_c(zg, Pz, rcs, Prs, pbs, pds, pcs, bv)
        cev = 100.0 * ((u0s / u0) ** (-2.0) - 1.0)
        ast = [0.0] + [THETA_A0 * ((1.0 - DELTA) ** (t - 1)) for t in range(1, 13)]
        pb0, pd0, _ = solve_finite_irf(zg, Pz, rc, Pr, Vd, [0.0] * 13)
        pb1, pd1, _ = solve_finite_irf(zg, Pz, rc, Pr, Vd, ast, r_override_t0=15.0)
        d0, d1 = sim_irf_c(st, zg, Pz, rc, Pr, pb0, pd0), sim_irf_c(st, zg, Pz, rc, Pr, pb1, pd1)
        pv = sum(((1.0 + R_SAV) ** (-t)) * WG * (d0[t] - d1[t]) for t in range(1, 11))  # excludes t=0 construction
        print(f"  {lbl:24s} | d={d:5.2f} | b={b:7,.0f} | top={top:4.1f}% | rat={rat:4.1f}% | CEV={cev:+5.2f}% | t1={d1[1]-d0[1]:+6.2f} | PV={pv:7,.0f} ({100*pv/UNIT_COST:4.1f}%)")
    print("=== ONLINE APPENDIX TABLE 25 PANELS A-B (CRN n_hh=8,000, seeds 2026/123; PV excludes t=0) ===")
    ev("Table 13 B_GRID (N=20)", orig)
    for n, bm in ((20, 200000.0), (40, 200000.0), (80, 200000.0), (40, 300000.0), (40, 400000.0)):
        ev(f"Power N={n}, bmax={int(bm/1000)}k", [bm * ((i / (n - 1)) ** 2) for i in range(n)])
    for lbl, kw in [("cap_lo=35d", dict(cap_lo=35.0)), ("cap_lo=50d (base)", dict(cap_lo=50.0)), ("cap_lo=65d", dict(cap_lo=65.0)), ("r_bar=5.0%", dict(r_bar=0.05)), ("r_bar=15.0%", dict(r_bar=0.15)), ("p11=0.20", dict(p11=0.20)), ("p11=0.50", dict(p11=0.50))]:
        ev(lbl, orig, **kw)
    B_GRID = orig


def solve_vfi_diag(z_grid, Pz, r_caps, Pr, asset_income=0.0, d_bar=100.0, max_iter=250, tol=1e-8, htm_only=False, beta=None):
    """Same solver as solve_vfi(), returning (V, pol_b, pol_d, pol_c, b_vals, iters, final_bellman_resid, converged, floor_hits).
    Evaluates the fresh Bellman operator residual max|T(V) - V| AFTER Howard steps inside the loop and stops ONLY when residual < tol."""
    b_disc = BETA if beta is None else beta
    nz, nr, nb = len(z_grid), len(r_caps), (1 if htm_only else len(B_GRID))
    b_vals = [0.0] if htm_only else B_GRID
    V = [[[util(C_STAR) / (1.0 - b_disc) for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
    pol_b = [[[0 for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
    pol_d = [[[0.0 for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
    pol_c = [[[C_STAR for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
    P_joint = [[[(jz, jr, Pz[iz][jz] * Pr[ir][jr]) for jz in range(nz) for jr in range(nr)] for ir in range(nr)] for iz in range(nz)]

    def _bellman_resid(V_cur):
        EV_f = [[[b_disc * sum(w * V_cur[jz][jr][jb] for jz, jr, w in P_joint[iz][ir]) for jb in range(nb)] for ir in range(nr)] for iz in range(nz)]
        mr = 0.0
        for iz in range(nz):
            yp = YP_BAR * math.exp(z_grid[iz]) + asset_income
            for ir in range(nr):
                d_max = min(d_bar, r_caps[ir])
                ev_row = EV_f[iz][ir]
                for ib in range(nb):
                    coh_no_d = (1.0 + R_SAV) * b_vals[ib] + yp
                    bv = -1e18
                    for jb in range(nb):
                        bn = b_vals[jb]
                        d_unc = (C_STAR + bn - coh_no_d) / WG
                        d_opt = 0.0 if d_unc < 0.0 else (d_max if d_unc > d_max else d_unc)
                        val = util(coh_no_d + WG * d_opt - bn) - PHI * d_opt + ev_row[jb]
                        if val > bv:
                            bv = val
                    mr = max(mr, abs(bv - V_cur[iz][ir][ib]))
        return mr

    iters, final_resid = 0, float("inf")
    for it in range(1, max_iter + 1):
        iters = it
        EV = [[[b_disc * sum(w * V[jz][jr][jb] for jz, jr, w in P_joint[iz][ir]) for jb in range(nb)] for ir in range(nr)] for iz in range(nz)]
        V_new = [[[0.0 for _ in range(nb)] for _ in range(nr)] for _ in range(nz)]
        for iz in range(nz):
            yp = YP_BAR * math.exp(z_grid[iz]) + asset_income
            for ir in range(nr):
                d_max = min(d_bar, r_caps[ir])
                ev_row = EV[iz][ir]
                for ib in range(nb):
                    coh_no_d = (1.0 + R_SAV) * b_vals[ib] + yp
                    best_v, best_jb, best_d, best_c = -1e18, 0, 0.0, C_BAR + 100.0
                    for jb in range(nb):
                        bn = b_vals[jb]
                        d_unc = (C_STAR + bn - coh_no_d) / WG
                        d_opt = 0.0 if d_unc < 0.0 else (d_max if d_unc > d_max else d_unc)
                        c_opt = coh_no_d + WG * d_opt - bn
                        val = util(c_opt) - PHI * d_opt + ev_row[jb]
                        if val > best_v:
                            best_v, best_jb, best_d, best_c = val, jb, d_opt, c_opt
                    V_new[iz][ir][ib] = best_v
                    pol_b[iz][ir][ib], pol_d[iz][ir][ib], pol_c[iz][ir][ib] = best_jb, best_d, best_c
        V = V_new
        for _h in range(15):
            V = [[[util(pol_c[iz][ir][ib]) - PHI * pol_d[iz][ir][ib] + b_disc * sum(w * V[jz][jr][pol_b[iz][ir][ib]] for jz, jr, w in P_joint[iz][ir])
                   for ib in range(nb)] for ir in range(nr)] for iz in range(nz)]
        final_resid = _bellman_resid(V)
        if final_resid < tol:
            break
    floor_hits = sum(1 for iz in range(nz) for ir in range(nr) for ib in range(nb) if pol_c[iz][ir][ib] <= C_BAR + 10.0)
    return V, pol_b, pol_d, pol_c, b_vals, iters, final_resid, final_resid < tol, floor_hits


def run_table13_sensitivity():
    """Reproduce Table 13 Panel A beta and delta sensitivity rows (n_hh=8,000, seeds 2026/123)."""
    global BETA, DELTA
    import json
    orig_b, orig_d = BETA, DELTA
    zg, Pz = tauchen(5, rho=0.60, sig_eps=0.74, m=2.0)
    rc_base, Pr_base = rat_chain(100.0, 50.0, 0.35, 0.1036)
    rc_sq, Pr_sq = rat_chain(100.0, 25.0, 0.50, 0.279)
    print("=== TABLE 13 PANEL A SENSITIVITY (beta in {0.85,0.90,0.92}, delta in {0.05,0.10,0.15}) ===")
    out = []
    for lbl, b_val, d_val in [
        ("Dynamic Base (b=0.90, d=0.10)", 0.90, 0.10),
        ("Impatient    (b=0.85, d=0.10)", 0.85, 0.10),
        ("Patient      (b=0.92, d=0.10)", 0.92, 0.10),
        ("Low Depr.    (b=0.90, d=0.05)", 0.90, 0.05),
        ("High Depr.   (b=0.90, d=0.15)", 0.90, 0.15),
    ]:
        BETA, DELTA = b_val, d_val
        Vd, pbd, pdd, pcd, bvd, it, res, conv, fhit = solve_vfi_diag(zg, Pz, rc_base, Pr_base, beta=b_val)
        sd = simulate_ss(zg, Pz, rc_base, Pr_base, pbd, pdd, pcd, bvd)
        _, pbs, pds, pcs, _, it_s, res_s, conv_s, fhit_s = solve_vfi_diag(zg, Pz, rc_sq, Pr_sq, d_bar=125.0, beta=b_val)
        ss = simulate_ss(zg, Pz, rc_sq, Pr_sq, pbs, pds, pcs, bvd)
        cev = 100.0 * ((ss["u0"] / sd["u0"]) ** (-2.0) - 1.0)
        ast = [0.0] + [THETA_A0 * ((1.0 - d_val) ** (t - 1)) for t in range(1, 13)]
        pb0, pd0, pc0 = solve_finite_irf(zg, Pz, rc_base, Pr_base, Vd, [0.0] * 13)
        pb1, pd1, pc1 = solve_finite_irf(zg, Pz, rc_base, Pr_base, Vd, ast, r_override_t0=15.0)
        d0, _, _, _ = simulate_irf(sd["states_end"], zg, Pz, rc_base, Pr_base, pb0, pd0, pc0, seed=123)
        d1, _, _, _ = simulate_irf(sd["states_end"], zg, Pz, rc_base, Pr_base, pb1, pd1, pc1, seed=123)
        pv = sum(((1.0 + R_SAV) ** (-t)) * WG * (d0[t] - d1[t]) for t in range(1, 11))  # excludes t=0
        top = 100.0 * sum(1 for _, _, ib in sd["states_end"] if bvd[ib] >= bvd[-1] - 1e-6) / len(sd["states_end"])
        print(f"  {lbl}: d={sd['d']:.2f} | b={sd['b']:,.0f} | b'=0:{sd['bind_b0']:.1f}% | CEV={cev:+.2f}% | t1={d1[1]-d0[1]:+.2f} | PV={pv:,.0f} ({100*pv/UNIT_COST:.1f}%) | it={it}/{it_s} res={res:.1e}/{res_s:.1e} conv={conv and conv_s} hits={fhit+fhit_s}")
        out.append({"label": lbl, "beta": b_val, "delta": d_val, "d": sd["d"], "b": sd["b"], "bind_b0": sd["bind_b0"], "cev": cev, "t1_dd": d1[1] - d0[1], "pv": pv, "pv_pct": 100 * pv / UNIT_COST, "iters": it, "resid": res, "converged": conv, "squeeze_iters": it_s, "squeeze_resid": res_s, "squeeze_converged": conv_s, "floor_hits": fhit + fhit_s, "top_end": top})
    BETA, DELTA = orig_b, orig_d
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "bellman_table13_results.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(f"  Saved {os.path.join(OUT, 'bellman_table13_results.json')}")


if __name__ == "__main__":
    import sys
    if "--check-equiv" in sys.argv:
        check_latent_equivalence()
    elif "--sensitivity" in sys.argv:
        run_sensitivity()
    elif "--table13-sensitivity" in sys.argv:
        run_table13_sensitivity()
    else:
        main()
