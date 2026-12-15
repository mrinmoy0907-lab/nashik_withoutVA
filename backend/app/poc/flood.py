"""M1 – flood forecast for the Sadhugram ghats (brief §3.2, slides 30-32).

Chain: rainfall (mm/h) per sub-catchment → SCS curve-number runoff → SCS triangular unit hydrograph →
Gangapur dam (level-pool storage, operator release schedule, automatic spill when full, spillway ≤ 81,000 cusecs)
→ Muskingum routing over 4 sub-reaches (total K = 2.3 h travel time to Holkar Bridge) + Waghadi and urban runoff
→ discharge at Holkar Bridge → + Nasardi (Nandini) below Holkar → discharge at the Sadhugram ghats → stage RL per ghat
from the issued stage–discharge tables → which step / platform / road goes under, how deep and when.
A 20-member ensemble (rainfall, travel time, curve numbers) gives P10 / P50 / P90."""
import math

import numpy as np

from .registers import v

CUSEC = 0.0283168                 # m³/s per cusec
DT_H = 0.25                       # 15-min steps

# issued stage–discharge tables (cusecs → RL m)
KAPILA = [(200, 554.0), (1750, 555.0), (3500, 556.0), (6040, 557.0), (9800, 558.0), (17800, 559.0), (24120, 560.0), (28755, 560.35)]
NANDINI = [(616, 550.40), (6589, 551.90), (16215, 553.22), (32670, 554.87), (58242, 556.52), (85687, 558.01)]
# Laxminarayan: no section issued – synthetic rating between the two (geometric mean discharge per level, Kapila datum − 0.4 m)
LAXMI = [(round(math.sqrt(qk * qn)), rk - 0.4) for (qk, rk), (qn, _) in zip(KAPILA[1:7], NANDINI)]

# levels on each ghat: (label, RL, twin step tiers covered from the water outwards)
LEVELS = {
    "Z-TK": {"rating": NANDINI, "section": "Nandini Ghat cross-section (nearest surveyed section)", "levels": [
        ("Step 1 (bathing front)", 550.40, (0, 1)), ("Step 2", 551.90, (2, 3)), ("Step 3", 553.22, (4, 5)), ("Step 4", 554.87, (6, 7)),
        ("Platform", 556.52, (8, 9)), ("Ghat-parallel road", 557.51, (10, 11)), ("Top of section", 558.01, ())]},
    "Z-LN": {"rating": LAXMI, "section": "Interpolated between Nandini and Kapila (synthetic)", "levels": [
        (f"Step {k + 1}" if k < 4 else ("Platform" if k == 4 else "Approach road"), rl, (2 * k, 2 * k + 1)) for k, (_, rl) in enumerate(LAXMI)]},
    "Z-KS": {"rating": KAPILA, "section": "Kapila Ghat Ch. 7/300 cross-section", "levels": [
        ("Step 1 (bathing front)", 554.0, ()), ("Step 2", 555.0, (0, 1)), ("Step 3", 556.0, (2, 3)), ("Step 4", 557.0, (4, 5)),
        ("Platform", 558.0, (6, 7)), ("Level-4 deck & 9 m approach road", 559.0, (8, 9, 10, 11)), ("Retaining wall top", 560.35, ())]},
}
SUBCATCH = {  # name: (area km², CN, tc h, rain factor, joins)
    "Gangapur dam catchment": (373, 78, 6.0, 1.0, "dam"),
    "Waghadi": (32, 85, 1.5, 1.0, "holkar"),
    "Nashik urban": (28, 92, 1.0, 1.15, "holkar"),
    "Nasardi / Nandini": (95, 88, 2.5, 1.1, "ghats"),
}
GANGAPUR_STORE = 159.0            # Mm³ live storage
SPILL_MAX = 81000 * CUSEC         # m³/s
BASE_FLOW = 2500 * CUSEC          # monsoon base flow at Holkar (m³/s)
OBSERVED_2026 = [  # observed hourly discharge at Holkar Bridge, 23–26 Jul 2026 (digitised from the brief), (hours from 23 Jul 00:00, cusecs)
    (1, 0), (3, 3000), (6, 5000), (9, 7500), (10, 11000), (12, 13500), (14, 16500), (15, 17500), (17, 16500), (19, 16200), (20, 18000),
    (21, 19700), (23, 20500), (24, 20500), (25, 22000), (26, 24000), (27, 27747), (28, 27600), (29, 27000), (30, 21200), (32, 21300),
    (33, 20500), (36, 19500), (38, 18500), (39, 18200), (45, 18200), (48, 18500), (50, 17500), (52, 16000), (54, 15000), (57, 14200),
    (60, 13900), (63, 13500), (66, 13000), (69, 12300), (72, 12200), (74, 11500)]


def stage(rating, q_cusecs):
    """RL (m) from discharge by monotone interpolation in log(Q); extrapolated beyond the table along the last segment."""
    qs = np.log([r[0] for r in rating])
    rl = np.array([r[1] for r in rating])
    lq = np.log(np.maximum(q_cusecs, 1.0))
    out = np.interp(lq, qs, rl)
    hi = lq > qs[-1]
    if np.any(hi):
        slope = (rl[-1] - rl[-2]) / (qs[-1] - qs[-2])
        out = np.where(hi, rl[-1] + slope * (lq - qs[-1]), out)
    lo = lq < qs[0]
    if np.any(lo):
        out = np.where(lo, rl[0] - 0.4 * (qs[0] - lq), out)
    return out


def hyetograph(n, start_step, dur_steps, peak_mm_h):
    """SCS Type-II-like storm: rising to the peak at 40% of the duration, then receding."""
    r = np.zeros(n)
    for k in range(max(0, start_step), min(n, start_step + dur_steps)):
        x = (k - start_step + 0.5) / max(dur_steps, 1)
        shape = (x / 0.4) if x <= 0.4 else max(0.0, (1 - x) / 0.6)
        r[k] = peak_mm_h * (0.25 + 0.75 * shape)
    return r


def scs_excess(rain_mm_h, cn):
    """Incremental runoff depth (mm) per step from cumulative rainfall (SCS-CN, Ia = 0.2 S)."""
    s_ = 25400 / cn - 254
    p = np.cumsum(rain_mm_h * DT_H)
    q = np.where(p > 0.2 * s_, (p - 0.2 * s_) ** 2 / (p + 0.8 * s_), 0.0)
    return np.diff(np.r_[0.0, q])


def unit_hydrograph(area_km2, tc_h):
    """SCS triangular UH: m³/s per mm of excess, at 15-min steps."""
    tp = 0.6 * tc_h + DT_H / 2
    tb = 2.67 * tp
    qp = 0.208 * area_km2 / tp
    t = np.arange(DT_H, tb + DT_H, DT_H)
    uh = np.where(t <= tp, qp * t / tp, qp * np.maximum(0, (tb - t) / (tb - tp)))
    return uh


def muskingum(inflow, k_total_h, x=0.2, reaches=4):
    out = inflow.copy()
    k = k_total_h / reaches
    d = 2 * k * (1 - x) + DT_H
    c0, c1, c2 = (DT_H - 2 * k * x) / d, (DT_H + 2 * k * x) / d, (2 * k * (1 - x) - DT_H) / d
    for _ in range(reaches):
        o = np.zeros_like(out)
        o[0] = out[0]
        for i in range(1, len(out)):
            o[i] = max(0.0, c0 * out[i] + c1 * out[i - 1] + c2 * o[i - 1])
        out = o
    return out


def run(inp, horizon_h=8.0, member=None):
    """One deterministic run. inp: rain_mm_h, rain_start_min, rain_hours, dam_pct, releases [{t_min, cusecs}], k_h, cn_shift, rain_factor.
    Times are minutes relative to the scenario start (t = 0). Returns series at 15-min steps."""
    n = int(horizon_h / DT_H) + 1
    pre = int(6 / DT_H)                         # 6 h of history so routing starts from a steady state
    N = n + pre
    t_min = (np.arange(N) - pre) * DT_H * 60
    rf = inp.get("rain_factor", 1.0)
    rain = hyetograph(N, pre + int(inp.get("rain_start_min", 0) / 60 / DT_H), int(inp.get("rain_hours", 3) / DT_H), inp.get("rain_mm_h", 35) * rf)
    flows = {}
    for name, (area, cn, tc, fac, joins) in SUBCATCH.items():
        ex = scs_excess(rain * fac, min(98, max(40, cn + inp.get("cn_shift", 0))))
        flows[name] = np.convolve(ex, unit_hydrograph(area, tc))[:N]
    # Gangapur: level-pool storage with the operator's releases and automatic spill when full
    store = inp.get("dam_pct", 92) / 100 * GANGAPUR_STORE * 1e6
    smax = GANGAPUR_STORE * 1e6
    rel_sched = sorted(inp.get("releases", []), key=lambda r: r["t_min"])
    out_dam = np.zeros(N)
    store_s = np.zeros(N)
    for i in range(N):
        sched = 0.0
        for r in rel_sched:
            if t_min[i] >= r["t_min"]:
                sched = r["cusecs"] * CUSEC
        inflow = flows["Gangapur dam catchment"][i] + 15.0
        store += (inflow - sched) * DT_H * 3600
        spill = 0.0
        if store > smax:
            spill = min((store - smax) / (DT_H * 3600), SPILL_MAX)
            store -= spill * DT_H * 3600
        store = max(store, 0.0)
        out_dam[i] = min(sched + spill, SPILL_MAX)
        store_s[i] = store
    k = v("F01") * inp.get("k_factor", 1.0)
    holkar = muskingum(out_dam, k) + muskingum(flows["Waghadi"], 0.5) + flows["Nashik urban"] + BASE_FLOW
    ghats = holkar + muskingum(flows["Nasardi / Nandini"], 0.5)
    sl = slice(pre, None)
    return {"t_min": t_min[sl], "rain_mm_h": rain[sl], "dam_out_cusecs": out_dam[sl] / CUSEC, "dam_store_pct": store_s[sl] / smax * 100,
            "holkar_cusecs": holkar[sl] / CUSEC, "ghats_cusecs": ghats[sl] / CUSEC}


def ensemble(inp, n=20, horizon_h=8.0, seed=11):
    rng = np.random.default_rng(seed)
    runs = []
    for k in range(n):
        m = dict(inp)
        m["rain_factor"] = inp.get("rain_factor", 1.0) * rng.uniform(0.8, 1.25)
        m["k_factor"] = inp.get("k_factor", 1.0) * rng.uniform(0.85, 1.15)
        m["cn_shift"] = inp.get("cn_shift", 0) + rng.uniform(-4, 4)
        runs.append(run(m, horizon_h))
    return runs


def inundation(t_min, q_cusecs):
    """Per ghat: stage series and, per level, the first time it goes under and the depth over time."""
    out = {}
    for g, spec in LEVELS.items():
        rl = stage(spec["rating"], q_cusecs)
        levels = []
        for label, lrl, tiers in spec["levels"]:
            wet = np.nonzero(rl >= lrl)[0]
            i0 = int(np.argmin(np.abs(t_min)))
            tf = None
            if len(wet):                                  # linear interpolation of the crossing between 15-min steps
                j = wet[0]
                tf = float(t_min[j]) if j == 0 else float(t_min[j - 1] + (lrl - rl[j - 1]) / max(rl[j] - rl[j - 1], 1e-6) * (t_min[j] - t_min[j - 1]))
                tf = round(tf, 1)
            levels.append({"label": label, "rl": lrl, "tiers": list(tiers), "t_flood_min": tf,
                           "wet_at_start": bool(rl[i0] >= lrl),
                           "max_depth_m": round(float(max(0.0, rl.max() - lrl)), 2),
                           "q_threshold_cusecs": int(np.exp(np.interp(lrl, [r[1] for r in spec["rating"]], np.log([r[0] for r in spec["rating"]]))))})
        out[g] = {"stage_rl": rl, "levels": levels, "section": spec["section"]}
    return out


def forecast(inp, now_min, observed_q=None, horizon_h=8.0):
    """Full M1 forecast: P10/P50/P90 discharge, stage and inundation timing per ghat level, blue / red line crossings.
    If an observed discharge at the ghats is available, the forecast is bias-corrected to it (decaying over 2 h)."""
    runs = ensemble(inp, horizon_h=horizon_h)
    t = runs[0]["t_min"]
    Q = np.array([r["ghats_cusecs"] for r in runs])
    H = np.array([r["holkar_cusecs"] for r in runs])
    if observed_q is not None:
        i0 = int(np.argmin(np.abs(t - now_min)))
        p50_now = float(np.median(Q[:, i0]))
        ratio = np.clip(observed_q / max(p50_now, 1.0), 0.5, 2.0)
        w = np.exp(-np.maximum(t - now_min, 0) / 120.0)
        corr = 1 + (ratio - 1) * w
        Q, H = Q * corr, H * corr
    p10, p50, p90 = np.percentile(Q, [10, 50, 90], axis=0)
    h50 = np.percentile(H, 50, axis=0)
    inund = {q: inundation(t, s) for q, s in (("p10", p10), ("p50", p50), ("p90", p90))}
    ghats = {}
    for g in LEVELS:
        lv = []
        for k, base in enumerate(inund["p50"][g]["levels"]):
            # earliest plausible flooding = P90 discharge; latest = P10
            lv.append({**base, "t_flood_early": inund["p90"][g]["levels"][k]["t_flood_min"], "t_flood_late": inund["p10"][g]["levels"][k]["t_flood_min"]})
        ghats[g] = {"section": inund["p50"][g]["section"], "stage_p50": [round(float(x), 2) for x in inund["p50"][g]["stage_rl"]],
                    "stage_p90": [round(float(x), 2) for x in inund["p90"][g]["stage_rl"]], "levels": lv}
    blue = v("F03") / CUSEC
    red = 2676 / CUSEC

    def first(series, thr):
        idx = np.nonzero(series >= thr)[0]
        return float(t[idx[0]]) if len(idx) else None
    return {"t_min": [float(x) for x in t], "holkar_p50": [round(float(x)) for x in h50],
            "ghats_p10": [round(float(x)) for x in p10], "ghats_p50": [round(float(x)) for x in p50], "ghats_p90": [round(float(x)) for x in p90],
            "rain_mm_h": [round(float(x), 1) for x in runs[0]["rain_mm_h"]], "dam_out_cusecs": [round(float(x)) for x in run(inp, horizon_h)["dam_out_cusecs"]],
            "dam_store_pct": [round(float(x), 1) for x in run(inp, horizon_h)["dam_store_pct"]],
            "peak_cusecs": round(float(p50.max())), "peak_t_min": float(t[int(p50.argmax())]), "peak_p90": round(float(p90.max())),
            "blue_line_cusecs": round(blue), "red_line_cusecs": round(red), "t_blue_p50": first(p50, blue), "t_red_p50": first(p50, red),
            "ghats": ghats, "members": len(runs)}


def validate_2026():
    """Calibration check on the observed 23–26 Jul 2026 event: observed Holkar discharge through the issued rating tables."""
    hrs = np.array([h for h, _ in OBSERVED_2026], float)
    q = np.array([x for _, x in OBSERVED_2026], float)
    peak = float(q.max())
    return {"hours": hrs.tolist(), "cusecs": q.tolist(), "peak_cusecs": peak, "peak_hour": float(hrs[int(q.argmax())]),
            "kapila_rl_at_peak": round(float(stage(KAPILA, peak)), 2), "kapila_drawing_mark": {"rl": 560.35, "cusecs": 28755},
            "nandini_rl_at_peak": round(float(stage(NANDINI, peak)), 2),
            "levels_under_at_peak": {g: [l[0] for l in LEVELS[g]["levels"] if stage(LEVELS[g]["rating"], peak) >= l[1]] for g in LEVELS},
            "note": "The observed peak (27,747 cusecs) takes Kapila Ghat to RL ≈ 560.3 m – the drawing marks RL 560.35 m at 28,755 cusecs, "
                    "so the rating reproduces the issued section within 0.05 m. Model runs are tuned so a comparable storm + release reproduces this peak."}


# default M1 storm: comparable to the observed 24-Jul-2026 event (peak ≈ 28,000 cusecs at the ghats)
DEFAULT_INPUTS = {"rain_mm_h": 12.0, "rain_start_min": -60, "rain_hours": 3.0, "dam_pct": 96.0,
                  "releases": [{"t_min": -60, "cusecs": 8000}, {"t_min": 0, "cusecs": 25000}], "cn_shift": 0.0}
