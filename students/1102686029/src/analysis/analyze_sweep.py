"""Analyze E1/E2 resolution sweep (results/sweep/*.jsonl) -> summary.md + figures."""
import json, os, sys
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = sys.argv[1] if len(sys.argv) > 1 else "results/sweep"
CONDS = [("cap1280", "1,280"), ("cap2048", "2,048"), ("cap4096", "4,096"), ("native", "원본")]
plt.rcParams["font.family"] = ["AppleGothic", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

runs = {}
for k, _ in CONDS:
    p = os.path.join(D, f"{k}.jsonl")
    if os.path.exists(p):
        runs[k] = [json.loads(l) for l in open(p)]
conds = [(k, lab) for k, lab in CONDS if k in runs]

def m(x): return float(np.mean(x))
def pct(x, q): return float(np.percentile(x, q))

out = []
out.append("## 1. 해상도별 요약 (Thor MAXN, Qwen2.5-VL-3B, 같은 198개 샘플)\n")
out.append("| 상한 | n | 정확도 | 이미지 토큰(평균) | 비전 | prefill(비전 포함) | decode | 합계 평균 | 합계 p95 | 비전/전체 | 최대 메모리 |")
out.append("|---|---|---|---|---|---|---|---|---|---|---|")
summ = {}
for k, lab in conds:
    r = runs[k]
    acc = m([x["correct"] for x in r])
    s = dict(acc=acc, tok=m([x["n_image_tokens"] for x in r]), vis=m([x["t_vision"] for x in r]),
             pre=m([x["t_prefill"] for x in r]), dec=m([x["t_decode"] for x in r]),
             tot=m([x["t_total"] for x in r]), p95=pct([x["t_total"] for x in r], 95),
             mem=max(x["peak_mem_gb"] or 0 for x in r))
    summ[k] = s
    out.append(f"| {lab} | {len(r)} | **{acc*100:.1f}%** ({sum(x['correct'] for x in r)}) | {s['tok']:,.0f} | {s['vis']:.2f}s | "
               f"{s['pre']:.2f}s | {s['dec']:.2f}s | {s['tot']:.2f}s | {s['p95']:.2f}s | {s['vis']/s['tot']*100:.0f}% | {s['mem']:.1f}GB |")

groups = sorted({x["group"] for r in runs.values() for x in r})
out.append("\n## 2. 분야별 정확도 (%)\n")
out.append("| 분야 | " + " | ".join(l for _, l in conds) + " |")
out.append("|---|" + "---|" * len(conds))
for g in groups:
    out.append(f"| {g} | " + " | ".join(f"{m([x['correct'] for x in runs[k] if x['group']==g])*100:.0f}" for k, _ in conds) + " |")
for ui in ["text", "icon"]:
    out.append(f"| (ui={ui}) | " + " | ".join(f"{m([x['correct'] for x in runs[k] if x['ui_type']==ui])*100:.0f}" for k, _ in conds) + " |")

# target size bins: bbox width in model-input pixels at native
out.append("\n## 3. 정답 대상 크기별 정확도 (원본 기준 bbox 면적 비율)\n")
ref = runs[conds[0][0]]
def area(x):
    x1, y1, x2, y2 = x.get("bbox", [0, 0, 0, 0]) if "bbox" in x else (0, 0, 0, 0)
    return None
# bbox not stored in jsonl -> recover from annotations if available
ann_dir = sys.argv[2] if len(sys.argv) > 2 else None
if ann_dir and os.path.isdir(ann_dir):
    bb = {}
    for f in os.listdir(ann_dir):
        if f.endswith(".json"):
            for s in json.load(open(os.path.join(ann_dir, f))):
                W, H = s["img_size"]; x1, y1, x2, y2 = s["bbox"]
                bb[s["id"]] = (x2 - x1) * (y2 - y1) / (W * H) * 100
    bins = [(0, 0.01), (0.01, 0.03), (0.03, 0.1), (0.1, 100)]
    out.append("| 면적 비율 | n | " + " | ".join(l for _, l in conds) + " |")
    out.append("|---|---|" + "---|" * len(conds))
    for lo, hi in bins:
        row = []
        for k, _ in conds:
            sel = [x["correct"] for x in runs[k] if lo <= bb.get(x["id"], -1) < hi]
            row.append(f"{m(sel)*100:.0f}" if sel else "-")
        n = sum(1 for x in ref if lo <= bb.get(x["id"], -1) < hi)
        out.append(f"| {lo}–{hi}% | {n} | " + " | ".join(row) + " |")

# overlap
out.append("\n## 4. 조건 간 정답 겹침\n")
ids = [x["id"] for x in ref]
C = {k: {x["id"]: x["correct"] for x in runs[k]} for k, _ in conds}
anyc = sum(any(C[k].get(i, False) for k, _ in conds) for i in ids)
out.append(f"- 어느 한 해상도에서라도 맞힌 샘플: {anyc}/{len(ids)} ({anyc/len(ids)*100:.1f}%) ← 해상도를 샘플마다 잘 고르면 얻을 수 있는 상한(oracle)")
for k, lab in conds:
    only = sum(C[k].get(i, False) and not any(C[j].get(i, False) for j, _ in conds if j != k) for i in ids)
    out.append(f"- {lab}에서만 맞힌 샘플: {only}")
# oracle cheapest
cost = {k: {x["id"]: x["t_total"] for x in runs[k]} for k, _ in conds}
ot = []
for i in ids:
    ok = [cost[k][i] for k, _ in conds if C[k].get(i)]
    ot.append(min(ok) if ok else min(cost[k][i] for k, _ in conds))
out.append(f"- oracle(맞히는 가장 싼 해상도 선택) 평균 지연: {m(ot):.2f}s")

md = "\n".join(out)
open(os.path.join(D, "summary.md"), "w").write(md)
print(md)

# figures
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
labs = [l for _, l in conds]
v = [summ[k]["vis"] for k, _ in conds]
p = [summ[k]["pre"] - summ[k]["vis"] for k, _ in conds]
d = [summ[k]["dec"] for k, _ in conds]
x = np.arange(len(labs))
ax[0].bar(x, v, label="비전 인코더", color="#4C78A8")
ax[0].bar(x, p, bottom=v, label="LLM prefill", color="#F58518")
ax[0].bar(x, d, bottom=np.array(v) + p, label="decode", color="#54A24B")
ax[0].set_xticks(x, labs); ax[0].set_xlabel("이미지 토큰 상한"); ax[0].set_ylabel("평균 지연 (s)")
ax[0].set_title("단계별 지연 분해 (Thor MAXN)"); ax[0].legend()
ax[1].plot([summ[k]["tot"] for k, _ in conds], [summ[k]["acc"] * 100 for k, _ in conds], "o-", color="#4C78A8")
for k, lab in conds:
    ax[1].annotate(lab, (summ[k]["tot"], summ[k]["acc"] * 100), textcoords="offset points", xytext=(5, 5))
ax[1].set_xlabel("샘플당 평균 지연 (s)"); ax[1].set_ylabel("정확도 (%)"); ax[1].set_title("정확도–지연 트레이드오프")
ax[1].grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(D, "sweep.png"), dpi=150)

fig, ax = plt.subplots(figsize=(6, 4))
for k, lab in conds:
    r = runs[k]
    ax.scatter([x["n_image_tokens"] for x in r], [x["t_vision"] for x in r], s=8, label=lab)
ax.set_xlabel("이미지 토큰 수"); ax.set_ylabel("비전 인코더 시간 (s)"); ax.set_title("비전 인코더 비용 vs 토큰 수"); ax.legend(); ax.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(D, "vision_scaling.png"), dpi=150)
print("figures saved")
