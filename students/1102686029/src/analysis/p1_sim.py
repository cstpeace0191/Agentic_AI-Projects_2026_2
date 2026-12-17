"""P1 (offline, trace-driven): SLO- and resource-aware GUI grounding policies, replayed on measured logs.

Every sample was actually run under every config (E2/E3/E4/E5 logs: per-step point, correctness, latency, energy),
so a policy that picks a config per request can be replayed exactly (no new GPU runs).

Policies
  fixed-down4096 / fixed-zoom3 : always the same config
  anytime-zoom                 : center zoom-in (1280 tok/call); at the deadline return the deepest finished step
  P1-oblivious                 : profile-based choice using the SM-100% profile everywhere (ignores current resources)
  P1-aware                     : profile-based choice using the profile of the CURRENT resource condition
                                 (max calibration accuracy s.t. calibration p95 latency <= SLO; zoom configs keep anytime fallback)
  P1-aware + early-exit        : as P1-aware, and zoom stops after step 2 if steps 1 and 2 point to the same place
2-fold cross-validation: profiles/thresholds are built on one half of the samples and evaluated on the other.
"""
import csv, json, os
from collections import defaultdict
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from plot_font import use_korean_font; use_korean_font()
OUT = "results/p1"; os.makedirs(OUT, exist_ok=True)
SLOS = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0, 8.0]

# ---------------- energy from E4 power logs
P = []
for f in ["results/e4/power.csv", "results/e4/power_b.csv"]:
    if os.path.exists(f):
        P += [(float(r["epoch"]), (float(r["gpu_mW"]) + float(r["cpu_soc_mW"])) / 1000) for r in csv.DictReader(open(f))]
P.sort(); P = np.array(P)
def energy(ep):
    if ep is None or not len(P): return np.nan
    e0, e1 = ep; m = (P[:, 0] >= e0) & (P[:, 0] <= e1)
    ts = np.concatenate([[e0], P[m, 0], [e1]])
    return float(np.trapezoid(np.interp(ts, P[:, 0], P[:, 1]), ts))

def load(p): return {json.loads(l)["id"]: json.loads(l) for l in open(p)} if os.path.exists(p) else {}

# ---------------- build per-condition tables:  cond -> id -> config -> list of steps [(t, correct, E, point)]
def steps_of(rec, depth):
    return [(s["t"], s["correct"], energy(s.get("epoch")), s["point"]) for s in rec["steps"]["center"][:depth]]

COND = {}
def add_cond(name, zoom1280, down4096, zoom2048=None, native=None):
    z1, d4, z2, nat = load(zoom1280), load(down4096), load(zoom2048) if zoom2048 else {}, load(native) if native else {}
    ids = [i for i in z1 if i in d4]
    tab = {}
    for i in ids:
        c = {"down1280": steps_of(z1[i], 1), "zoom1280×2": steps_of(z1[i], 2), "zoom1280×3": steps_of(z1[i], 3),
             "down4096": steps_of(d4[i], 1)}
        if i in z2:
            c.update({"down2048": steps_of(z2[i], 1), "zoom2048×2": steps_of(z2[i], 2), "zoom2048×3": steps_of(z2[i], 3)})
        if i in nat:
            c["native"] = [(nat[i]["t_total"], nat[i]["correct"], np.nan, None)]
        tab[i] = c
    COND[name] = tab

add_cond("SM 100%", "results/e4/sm100_zoom1280.jsonl", "results/e4/sm100_down4096.jsonl", "results/e4/sm100_zoom2048.jsonl", "results/sweep/native.jsonl")
add_cond("SM 100% (96)", "results/e4/sm100n96_zoom1280.jsonl", "results/e4/sm100n96_down4096.jsonl")
add_cond("SM 50%", "results/e4/sm50_zoom1280.jsonl", "results/e4/sm50_down4096.jsonl")
add_cond("SM 25%", "results/e4/sm25_zoom1280.jsonl", "results/e4/sm25_down4096.jsonl")
for c, lab in [("C0_alone", "단독(48)"), ("C2_mps_nolimit", "BE 간섭: MPS 제한 없음"), ("C3_mps_be25", "BE 간섭: MPS BE 25%"),
               ("C1_timeslice", "BE 간섭: 분할 없음")]:
    add_cond(lab, f"results/e5/{c}_zoom1280.jsonl", f"results/e5/{c}_down4096.jsonl")

# ---------------- execution model
def run(steps, slo, early_exit_tau=None):
    """execute steps sequentially until deadline; return (correct_within_slo, latency, energy)"""
    t = 0.0; e = 0.0; ans = False
    for k, (dt, ok, E, pt) in enumerate(steps):
        if t + dt > slo:  # aborted at deadline
            frac = (slo - t) / dt; e += (E * frac if E == E else 0); t = slo
            return ans, t, e
        t += dt; e += (E if E == E else 0); ans = ok
        if early_exit_tau is not None and k == 1 and steps[0][3] and pt:
            if np.hypot(steps[0][3][0] - pt[0], steps[0][3][1] - pt[1]) < early_exit_tau:
                return ans, t, e
    return ans, t, e

def is_zoom(cfg): return cfg.startswith("zoom")
def profile(tab, ids):
    """per config: accuracy (unbounded) and p95 latency on calibration ids"""
    prof = {}
    for cfg in next(iter(tab.values())).keys():
        L = [sum(s[0] for s in tab[i][cfg]) for i in ids if cfg in tab[i]]
        A = [tab[i][cfg][-1][1] for i in ids if cfg in tab[i]]
        if L: prof[cfg] = (np.mean(A), np.percentile(L, 95), np.mean(L))
    return prof

def choose(prof, slo):
    ok = [(a, -m, c) for c, (a, p95, m) in prof.items() if p95 <= slo]
    if ok: return max(ok)[2]
    # nothing meets the SLO for sure: prefer a zoom config (anytime fallback gives a partial answer)
    return "zoom1280×3" if "zoom1280×3" in prof else min(prof, key=lambda c: prof[c][1])

def choose_sim(tab, ids, slo, allowed=None):
    """pick the config with the highest SLO-attainment on the calibration ids (replaying the anytime execution);
    ties -> lower mean energy/latency"""
    best = None
    for cfg in next(iter(tab.values())).keys():
        if allowed is not None and cfg not in allowed: continue
        r = [run(tab[i][cfg], slo) for i in ids if cfg in tab[i]]
        key = (np.mean([x[0] for x in r]), -np.mean([x[1] for x in r]))
        if best is None or key > best[0]: best = (key, cfg)
    return best[1]

def best_tau(tab, ids):
    best = (-1, None)
    for tau in [0.005, 0.01, 0.02, 0.04, 0.08]:
        acc = np.mean([run(tab[i]["zoom1280×3"], 1e9, tau)[0] for i in ids])
        lat = np.mean([run(tab[i]["zoom1280×3"], 1e9, tau)[1] for i in ids])
        score = acc - 0.01 * lat  # prefer accuracy, tie-break on latency
        if score > best[0]: best = (score, tau)
    return best[1]

def evaluate(cond, ref_cond="SM 100%"):
    tab = COND[cond]; ids = sorted(tab); folds = [ids[0::2], ids[1::2]]
    res = defaultdict(lambda: defaultdict(list))  # policy -> slo -> list of (ok, lat, E)
    for f in range(2):
        cal, test = folds[f], folds[1 - f]
        prof_aware = profile(tab, cal)
        rtab = COND[ref_cond]; rids = sorted(rtab); prof_obl = profile(rtab, rids[f::2])
        prof_obl = {c: v for c, v in prof_obl.items() if c in prof_aware}
        tau = best_tau(tab, cal)
        for slo in SLOS:
            c_aw, c_ob = choose_sim(tab, cal, slo), choose_sim(rtab, rids[f::2], slo, allowed=set(prof_aware))
            for i in test:
                T = tab[i]
                res["고정: 축소 4,096"][slo].append(run(T["down4096"], slo))
                res["고정: 확대 1,280×3"][slo].append(run(T["zoom1280×3"], slo))
                res["anytime 확대"][slo].append(run(T["zoom1280×3"], slo))
                res["P1 (자원 무시)"][slo].append(run(T[c_ob], slo))
                res["P1 (자원 인지)"][slo].append(run(T[c_aw], slo))
                res["P1 + 조기 종료"][slo].append(run(T[c_aw], slo, tau if is_zoom(c_aw) else None))
            res["_choice_aware"][slo].append(c_aw); res["_choice_obl"][slo].append(c_ob)
    return res

# fixed-zoom without anytime = only counts if all 3 steps finish -> emulate by requiring full latency
def strict(steps, slo):
    L = sum(s[0] for s in steps); return (steps[-1][1] if L <= slo else False, min(L, slo), 0)

ALL = {}
md = ["## P1 시뮬레이션 — 측정 로그 재생 (2-fold 교차검증, 지표 = 지연 목표 안에 맞힌 비율)\n",
      "정책: 고정 축소 4,096 / 고정 확대 3단계(끝나야 인정) / anytime 확대 / P1(프로파일 기반 설정 선택: 자원 무시·자원 인지) / P1 + 일관성 조기 종료\n"]
for cond in COND:
    if not COND[cond]: continue
    r = evaluate(cond); ALL[cond] = r
    tab = COND[cond]; ids = sorted(tab)
    md.append(f"\n### {cond} (n={len(ids)})\n")
    md.append("| 정책 | " + " | ".join(f"{s:g}s" for s in SLOS) + " |"); md.append("|---|" + "---|" * len(SLOS))
    # strict fixed zoom
    md.append("| 고정: 확대 1,280×3 (끝나야 인정) | " + " | ".join(f"{np.mean([strict(tab[i]['zoom1280×3'], s)[0] for i in ids])*100:.0f}%" for s in SLOS) + " |")
    for pol in ["고정: 축소 4,096", "anytime 확대", "P1 (자원 무시)", "P1 (자원 인지)", "P1 + 조기 종료"]:
        md.append(f"| {pol} | " + " | ".join(f"{np.mean([x[0] for x in r[pol][s]])*100:.0f}%" for s in SLOS) + " |")
    def most_common(xs):                      # deterministic: on a tie between folds, show both choices
        top = max(xs.count(x) for x in xs)
        return "/".join(sorted({x for x in xs if xs.count(x) == top}))
    ch = " · ".join(f"{s:g}s→{most_common(r['_choice_aware'][s])}" for s in SLOS)
    md.append(f"\nP1(자원 인지)이 고른 설정: {ch}")

# energy / latency summary at a representative SLO
md.append("\n### 정답 1개당 에너지·평균 지연 (SLO 3s, SM 100% / 50% / 25%)\n")
md.append("| 조건 | 정책 | 정답률 | 평균 지연 | 정답 1개당 에너지 |"); md.append("|---|---|---|---|---|")
for cond in ["SM 100%", "SM 50%", "SM 25%"]:
    for pol in ["고정: 축소 4,096", "anytime 확대", "P1 (자원 인지)", "P1 + 조기 종료"]:
        x = ALL[cond][pol][3.0]; ok = sum(a for a, _, _ in x)
        md.append(f"| {cond} | {pol} | {ok/len(x)*100:.0f}% | {np.mean([b for _, b, _ in x]):.2f}s | "
                  + (f"{sum(c for _, _, c in x)/max(ok,1):.0f} J" if ok else "–") + " |")
text = "\n".join(md); open(f"{OUT}/summary.md", "w").write(text); print(text)

# ---------------- figure
show = [("SM 100%", "SM 100% (20 SM)"), ("SM 50%", "SM 50% (10 SM)"), ("SM 25%", "SM 25% (4 SM)")]
cols = {"고정: 축소 4,096": ("#999", "s--"), "anytime 확대": ("#72B7B2", "^-"), "P1 (자원 무시)": ("#F58518", "x:"),
        "P1 (자원 인지)": ("#4C78A8", "o-"), "P1 + 조기 종료": ("#54A24B", "D-")}
fig, ax = plt.subplots(1, len(show), figsize=(15, 4.6), sharey=True)
for a, (cond, title) in zip(ax, show):
    r = ALL[cond]
    for pol, (c, mk) in cols.items():
        a.plot(SLOS, [np.mean([x[0] for x in r[pol][s]]) * 100 for s in SLOS], mk, color=c, label=pol, ms=5)
    a.set_title(f"{title} (n={len(COND[cond])})"); a.set_xlabel("지연 목표 SLO (s)"); a.grid(alpha=.3); a.set_xscale("log")
    a.set_xticks(SLOS, [f"{s:g}" for s in SLOS])
ax[0].set_ylabel("지연 목표 안에 맞힌 비율 (%)"); ax[0].legend(fontsize=8)
plt.suptitle("P1: 지연 목표·자원 상태에 맞춰 해상도/탐색 깊이를 고르는 정책 (측정 로그 재생, 2-fold 교차검증)")
plt.tight_layout(); plt.savefig(f"{OUT}/p1.png", dpi=150); print("saved")
