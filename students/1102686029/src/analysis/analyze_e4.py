"""E4: energy (INA rails sampled on host) + SM limiting (MPS) for downscale vs center zoom-in search."""
import csv, json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = ["AppleGothic", "DejaVu Sans"]; plt.rcParams["axes.unicode_minus"] = False
R = "results/e4"

# ---- power log
P = []
for f in ["power.csv", "power_b.csv"]:
    p = os.path.join(R, f)
    if os.path.exists(p):
        P += [(float(r["epoch"]), float(r["gpu_mW"]), float(r["cpu_soc_mW"])) for r in csv.DictReader(open(p))]
P.sort(); P = np.array(P); T = P[:, 0]
status = open(os.path.join(R, "STATUS")).read().split("\n")
idle_end = float([l for l in status if l.startswith("IDLE_END")][0].split()[1])
idle = P[(T < idle_end) & (T > idle_end - 18)]
IDLE_GPU, IDLE_CPU = idle[:, 1].mean() / 1000, idle[:, 2].mean() / 1000  # W

def energy(e0, e1):
    """J on GPU and CPU_SOC rails over [e0,e1] (trapezoid over samples, endpoints interpolated)"""
    m = (T >= e0) & (T <= e1)
    ts = np.concatenate([[e0], T[m], [e1]])
    g = np.interp(ts, T, P[:, 1]) / 1000; c = np.interp(ts, T, P[:, 2]) / 1000
    return np.trapezoid(g, ts), np.trapezoid(c, ts)

def load(name):
    p = os.path.join(R, name + ".jsonl")
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else None

def stats(runs, depth):
    """accuracy / latency / energy if we stop at `depth` (1 = plain downscale)"""
    acc, lat, eg, ec = [], [], [], []
    for x in runs:
        st = x["steps"]["center"][:depth]
        acc.append(st[-1]["correct"]); lat.append(sum(s["t"] for s in st))
        g = c = 0
        for s in st:
            a, b = energy(*s["epoch"]); g += a; c += b
        eg.append(g); ec.append(c)
    acc, lat, eg, ec = map(np.array, (acc, lat, eg, ec))
    dyn = eg + ec - (IDLE_GPU + IDLE_CPU) * lat
    return dict(n=len(runs), acc=acc.mean(), lat=lat.mean(), p_gpu=eg.sum() / lat.sum(), e=(eg + ec).mean(),
                e_dyn=dyn.mean(), j_per_correct=(eg + ec).sum() / max(1, acc.sum()), lat_arr=lat, acc_arr=acc)

def slo_acc(runs, slo):
    """anytime zoom: answer = deepest step finished within the SLO; nothing finished -> miss"""
    ok = 0
    for x in runs:
        t = 0; ans = False
        for s in x["steps"]["center"]:
            t += s["t"]
            if t > slo: break
            ans = s["correct"]
        ok += ans
    return ok / len(runs)

out = [f"## E4. 에너지·SM 제한 (Thor MAXN, Qwen2.5-VL-3B)\n",
       f"유휴 전력: GPU {IDLE_GPU:.1f} W, CPU·SOC·MEM {IDLE_CPU:.1f} W. 에너지 = VDD_GPU + VDD_CPU_SOC_MSS 레일 적분 (INA3221, 20 ms 샘플링)\n",
       "### A. 방식별 에너지 (SM 100%, 198개)\n",
       "| 방식 | 정확도 | 지연 | GPU 평균 전력 | 샘플당 에너지 | (유휴 제외) | **정답 1개당 에너지** |", "|---|---|---|---|---|---|---|"]
A = {}
d4 = load("sm100_down4096"); z1 = load("sm100_zoom1280"); z2 = load("sm100_zoom2048")
rowsA = []
if z1: rowsA += [("축소 1,280", z1, 1), ("확대 1,280 ×2단계", z1, 2), ("확대 1,280 ×3단계", z1, 3)]
if z2: rowsA += [("축소 2,048", z2, 1), ("확대 2,048 ×3단계", z2, 3)]
if d4: rowsA += [("축소 4,096", d4, 1)]
for lab, r, d in rowsA:
    s = stats(r, d); A[lab] = s
    out.append(f"| {lab} | {s['acc']*100:.1f}% | {s['lat']:.2f}s | {s['p_gpu']:.1f} W | {s['e']:.1f} J | {s['e_dyn']:.1f} J | **{s['j_per_correct']:.0f} J** |")

out += ["\n### B. SM 제한 (MPS, 같은 96개)\n",
        "| SM | 방식 | 정확도 | 지연 | GPU 평균 전력 | 샘플당 에너지 | 정답 1개당 에너지 |", "|---|---|---|---|---|---|---|"]
B = {}
for pct, tag in [(100, "sm100n96"), (50, "sm50"), (25, "sm25")]:
    for lab, name, d in [("축소 4,096", "down4096", 1), ("확대 1,280 ×3", "zoom1280", 3)]:
        r = load(f"{tag}_{name}")
        if not r: continue
        s = stats(r, d); B[(pct, lab)] = s; B[(pct, lab, "runs")] = r
        out.append(f"| {pct}% | {lab} | {s['acc']*100:.1f}% | {s['lat']:.2f}s | {s['p_gpu']:.1f} W | {s['e']:.1f} J | {s['j_per_correct']:.0f} J |")

out += ["\n### C. 지연 목표(SLO) 안의 정확도 — 확대 탐색을 '시간 되는 데까지만' 하는 anytime 정책 (96개)\n",
        "| SM | 방식 | SLO 1.5 s | 2 s | 3 s | 5 s |", "|---|---|---|---|---|---|"]
for pct, tag in [(100, "sm100n96"), (50, "sm50"), (25, "sm25")]:
    d = load(f"{tag}_down4096"); z = load(f"{tag}_zoom1280")
    if d:
        out.append(f"| {pct}% | 축소 4,096 | " + " | ".join(f"{slo_acc(d, t)*100:.0f}%" for t in [1.5, 2, 3, 5]) + " |")
    if z:
        out.append(f"| {pct}% | 확대 1,280 (anytime) | " + " | ".join(f"{slo_acc(z, t)*100:.0f}%" for t in [1.5, 2, 3, 5]) + " |")
md = "\n".join(out); open(os.path.join(R, "summary.md"), "w").write(md); print(md)

# ---- figure
fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
for lab, s_ in A.items():
    c = "#888" if lab.startswith("축소") else "#4C78A8"
    ax[0].scatter(s_["e"], s_["acc"] * 100, s=60, color=c); ax[0].annotate(lab, (s_["e"], s_["acc"] * 100), textcoords="offset points", xytext=(5, 4), fontsize=8)
ax[0].set_xlabel("샘플당 에너지 (J, GPU+CPU·SOC 레일)"); ax[0].set_ylabel("정확도 (%)"); ax[0].set_title("A. 정확도–에너지 (SM 100%, 198개)"); ax[0].grid(alpha=.3)
sms = [100, 50, 25]
for lab, mk, col in [("축소 4,096", "s--", "#888"), ("확대 1,280 ×3", "o-", "#4C78A8")]:
    ys = [B[(p_, lab)]["lat"] for p_ in sms]
    ax[1].plot(["100%\n(20 SM)", "50%\n(10 SM)", "25%\n(4 SM)"], ys, mk, color=col, label=f"{lab} (정확도 ≈{np.mean([B[(p_, lab)]['acc'] for p_ in sms])*100:.0f}%)")
    for i, y in enumerate(ys): ax[1].annotate(f"{y:.1f}s", (i, y), textcoords="offset points", xytext=(6, -4), fontsize=8, color=col)
ax[1].set_ylabel("샘플당 평균 지연 (s)"); ax[1].set_xlabel("MPS SM 할당"); ax[1].set_title("B. SM을 줄이면 (같은 96개, 정확도는 그대로)"); ax[1].legend(fontsize=8); ax[1].grid(alpha=.3)
slos = [1.5, 2, 3, 5]; w = 0.13
for j, (p_, tag) in enumerate([(100, "sm100n96"), (50, "sm50"), (25, "sm25")]):
    for k, (name, col) in enumerate([("down4096", "#888"), ("zoom1280", "#4C78A8")]):
        r = load(f"{tag}_{name}")
        ys = [slo_acc(r, t) * 100 for t in slos]
        ax[2].bar(np.arange(4) + (j * 2 + k - 2.5) * w, ys, w, color=col, alpha=[1, .65, .35][j],
                  label=f"SM {p_}% {'축소 4,096' if k == 0 else '확대 anytime'}")
ax[2].set_xticks(range(4), [f"{t}s" for t in slos]); ax[2].set_xlabel("지연 목표 (SLO)"); ax[2].set_ylabel("목표 안에 맞힌 비율 (%)")
ax[2].set_title("C. 지연 목표 안의 정확도"); ax[2].legend(fontsize=7, ncol=2); ax[2].grid(alpha=.3, axis="y")
plt.tight_layout(); plt.savefig(os.path.join(R, "e4.png"), dpi=150); print("saved")
