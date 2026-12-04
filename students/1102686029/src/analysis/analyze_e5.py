"""E5: MC grounding latency / SLO / accuracy vs BE LLM throughput under different GPU sharing configs."""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = ["AppleGothic", "DejaVu Sans"]; plt.rcParams["axes.unicode_minus"] = False
R = "results/e5"
BE_ALONE = 1024 / 3.807  # tok/s, BE alone at full GPU (smoke run, 6 iterations, 3.80-3.81 s each)
CONF = [("C0_alone", "단독 (MC만)"), ("C1_timeslice", "공유: 분할 없음 (time-slicing)"), ("C2_mps_nolimit", "MPS, 제한 없음"),
        ("C3_mps_be25", "MPS, BE 25%"), ("C4_mps_75_25", "MPS, MC 75% / BE 25%"), ("C5_mps_50_60", "MPS, MC 50% / BE 60%")]
SLOS = [2, 3, 5]

def load(p): return [json.loads(l) for l in open(p)] if os.path.exists(p) else None

def lat(r, depth): return np.array([sum(s["t"] for s in x["steps"]["center"][:depth]) for x in r])

def slo_acc(r, slo):
    ok = 0
    for x in r:
        t = 0; ans = False
        for s in x["steps"]["center"]:
            t += s["t"]
            if t > slo: break
            ans = s["correct"]
        ok += ans
    return ok / len(r)

def be_tput(name, tag):
    """BE tokens/s over iterations fully inside the MC run window"""
    p = f"{R}/{name}_be.csv"
    if not os.path.exists(p): return None
    times = dict()
    for l in open(f"{R}/{name}_mc_times.txt"):
        k, t, e = l.split(); times[(k, t)] = float(e)
    if ("MC_START", tag) not in times: return None
    it = [tuple(map(float, l.split(","))) for l in open(p)]
    a, b = times[("MC_START", tag)], times.get(("MC_END", tag), max(x[1] for x in it))  # run still in progress
    it = [x for x in it if x[0] >= a and x[1] <= b]
    return sum(x[2] for x in it) / sum(x[1] - x[0] for x in it) if it else None

rows, data = [], {}
for name, lab in CONF:
    z = load(f"{R}/{name}_zoom1280.jsonl"); d = load(f"{R}/{name}_down4096.jsonl")
    if not z: continue
    data[name] = (z, d)
    rows.append((name, lab, z, d))
base_z = lat(data["C0_alone"][0], 3).mean() if "C0_alone" in data else None
base_d = lat(data["C0_alone"][1], 1).mean() if "C0_alone" in data and data["C0_alone"][1] else None

out = ["## E5. MC(GUI 그라운딩) + BE(배치 LLM 생성) GPU 공유 — Thor MAXN, 48개 샘플\n",
       f"BE = Qwen2.5-3B-Instruct, 배치 8 × 128토큰 반복. BE 단독 처리량 {BE_ALONE:.0f} tok/s\n",
       "### 확대 탐색 (1,280 × 3단계)\n",
       "| 설정 | MC 평균 지연 | p95 | 단독 대비 | 정확도 | " + " | ".join(f"SLO {s}s 안 정답" for s in SLOS) + " | BE 처리량 (단독 대비) |",
       "|---|---|---|---|---|" + "---|" * len(SLOS) + "---|"]
for name, lab, z, d in rows:
    L = lat(z, 3); bt = be_tput(name, "zoom1280")
    out.append(f"| {lab} | {L.mean():.2f}s | {np.percentile(L, 95):.2f}s | ×{L.mean()/base_z:.2f} | {np.mean([x['steps']['center'][-1]['correct'] for x in z])*100:.0f}% | "
               + " | ".join(f"{slo_acc(z, s)*100:.0f}%" for s in SLOS) + " | "
               + (f"{bt:.0f} tok/s ({bt/BE_ALONE*100:.0f}%)" if bt else "-") + " |")
out += ["\n### 축소 4,096 (한 번에)\n",
        "| 설정 | MC 평균 지연 | p95 | 단독 대비 | 정확도 | " + " | ".join(f"SLO {s}s 안 정답" for s in SLOS) + " | BE 처리량 (단독 대비) |",
        "|---|---|---|---|---|" + "---|" * len(SLOS) + "---|"]
for name, lab, z, d in rows:
    if not d: continue
    L = lat(d, 1); bt = be_tput(name, "down4096")
    out.append(f"| {lab} | {L.mean():.2f}s | {np.percentile(L, 95):.2f}s | ×{L.mean()/base_d:.2f} | {np.mean([x['steps']['center'][0]['correct'] for x in d])*100:.0f}% | "
               + " | ".join(f"{slo_acc(d, s)*100:.0f}%" for s in SLOS) + " | "
               + (f"{bt:.0f} tok/s ({bt/BE_ALONE*100:.0f}%)" if bt else "-") + " |")
md = "\n".join(out); open(f"{R}/summary.md", "w").write(md); print(md)

fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
labs = [lab for _, lab, _, _ in rows]; x = np.arange(len(rows))
zl = [lat(z, 3).mean() for _, _, z, _ in rows]; zp = [np.percentile(lat(z, 3), 95) for _, _, z, _ in rows]
dl = [lat(d, 1).mean() if d else np.nan for _, _, _, d in rows]
ax[0].bar(x - 0.2, zl, 0.4, color="#4C78A8", label="확대 1,280×3 (평균)"); ax[0].scatter(x - 0.2, zp, color="#1f3b5c", marker="_", s=300, label="확대 p95")
ax[0].bar(x + 0.2, dl, 0.4, color="#999", label="축소 4,096 (평균)")
SHORT = {"C0_alone": "C0\n단독", "C1_timeslice": "C1\n분할 없음", "C2_mps_nolimit": "C2\nMPS", "C3_mps_be25": "C3\nMPS\nBE 25%",
         "C4_mps_75_25": "C4\nMPS\nMC75/BE25", "C5_mps_50_60": "C5\nMPS\nMC50/BE60"}
ax[0].set_xticks(x, [SHORT[n] for n, *_ in rows], fontsize=8); ax[0].set_ylabel("MC 샘플당 지연 (s)")
ax[0].set_title("MC(그라운딩) 지연 — BE와 GPU 공유 시"); ax[0].legend(fontsize=8); ax[0].grid(alpha=.3, axis="y")
for name, lab, z, d in rows:
    bt = be_tput(name, "zoom1280") or 0
    s3 = slo_acc(z, 3) * 100
    ax[1].scatter(bt / BE_ALONE * 100, s3, s=70); ax[1].annotate(name.split("_")[0], (bt / BE_ALONE * 100, s3), textcoords="offset points", xytext=(5, 6 if name != "C4_mps_75_25" else -14), fontsize=9)
ax[1].set_xlabel("BE 처리량 (단독 대비 %)"); ax[1].set_ylabel("MC: 3초 안에 맞힌 비율 (%)"); ax[1].set_title("MC 지연 목표 vs BE 처리량 트레이드오프 (확대 탐색)")
ax[1].grid(alpha=.3)
plt.tight_layout(); plt.savefig(f"{R}/e5.png", dpi=150); print("saved")
