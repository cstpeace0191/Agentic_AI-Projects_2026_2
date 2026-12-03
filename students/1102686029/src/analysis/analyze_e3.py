"""E3 analysis: crop search (quad/center, depth 1..3) vs downscale (E2 sweep) on the same 198 samples."""
import json, os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = ["AppleGothic", "DejaVu Sans"]; plt.rcParams["axes.unicode_minus"] = False

E3, SW = "results/e3", "results/sweep"
def load(p): return [json.loads(l) for l in open(p)]
sweep = {k: load(f"{SW}/{k}.jsonl") for k in ["cap1280", "cap2048", "cap4096", "native"] if os.path.exists(f"{SW}/{k}.jsonl")}
zoom = {c: load(f"{E3}/zoom_cap{c}.jsonl") for c in [1280, 2048] if os.path.exists(f"{E3}/zoom_cap{c}.jsonl")}

rows = []  # label, acc, mean latency, mean total image tokens
for k, lab in [("cap1280", "축소 1,280"), ("cap2048", "축소 2,048"), ("cap4096", "축소 4,096"), ("native", "원본")]:
    if k in sweep:
        r = sweep[k]
        rows.append(("downscale", lab, np.mean([x["correct"] for x in r]), np.mean([x["t_total"] for x in r]), np.mean([x["n_image_tokens"] for x in r])))
detail = []
for c, r in zoom.items():
    for st in ["quad", "center"]:
        for d in range(3):
            acc = np.mean([x["steps"][st][min(d, len(x["steps"][st]) - 1)]["correct"] for x in r])
            lat = np.mean([sum(s["t"] for s in x["steps"][st][: d + 1]) for x in r])
            tok = np.mean([sum(s["tok"] for s in x["steps"][st][: d + 1]) for x in r])
            if d > 0:
                rows.append((st, f"{st} {c} d{d+1}", acc, lat, tok))
            if d > 0:
                gtin = np.mean([x["steps"][st][d]["gt_in_view"] for x in r if len(x["steps"][st]) > d])
                # correct at step1 but lost after zoom / wrong at step1 but fixed by zoom
                lost = sum(x["steps"][st][0]["correct"] and not x["steps"][st][min(d, len(x["steps"][st]) - 1)]["correct"] for x in r)
                gain = sum((not x["steps"][st][0]["correct"]) and x["steps"][st][min(d, len(x["steps"][st]) - 1)]["correct"] for x in r)
                detail.append((st, c, d + 1, gtin, gain, lost))

out = ["## E3. 같은 모델, 축소(downscale) vs 확대 탐색(crop) — 198개 동일 샘플, Thor MAXN\n",
       "| 방식 | 정확도 | 샘플당 지연 | 사용한 이미지 토큰 합 |", "|---|---|---|---|"]
for kind, lab, acc, lat, tok in rows:
    out.append(f"| {lab} | **{acc*100:.1f}%** | {lat:.2f}s | {tok:,.0f} |")
out += ["\n### 확대 단계별 진단\n", "| 전략 | 토큰 상한 | 깊이 | 정답이 잘라낸 영역 안에 남은 비율 | 확대로 새로 맞힘 | 확대하다 놓침 |", "|---|---|---|---|---|---|"]
for st, c, d, gtin, gain, lost in detail:
    out.append(f"| {st} | {c} | {d} | {gtin*100:.0f}% | +{gain} | -{lost} |")
# per-group best
if zoom:
    c = max(zoom); r = zoom[c]
    groups = sorted({x["group"] for x in r})
    out += [f"\n### 분야별 정확도 (%) — 축소 4,096 vs center {c} d3\n", "| 분야 | 축소 4,096 | center d3 | quad d3 |", "|---|---|---|---|"]
    s4 = {x["id"]: x["correct"] for x in sweep.get("cap4096", [])}
    for g in groups:
        sel = [x for x in r if x["group"] == g]
        out.append(f"| {g} | {np.mean([s4.get(x['id'], 0) for x in sel])*100:.0f} | "
                   f"{np.mean([x['steps']['center'][-1]['correct'] for x in sel])*100:.0f} | {np.mean([x['steps']['quad'][-1]['correct'] for x in sel])*100:.0f} |")
md = "\n".join(out); open(f"{E3}/summary.md", "w").write(md); print(md)

fig, ax = plt.subplots(figsize=(7.5, 4.8))
ds = [r for r in rows if r[0] == "downscale"]
ax.plot([r[3] for r in ds], [r[2] * 100 for r in ds], "s-", color="#888", label="축소 (해상도 상한)")
for r in ds: ax.annotate(r[1].replace("축소 ", ""), (r[3], r[2] * 100), textcoords="offset points", xytext=(5, -12), fontsize=8, color="#555")
col = {("quad", 1280): "#F58518", ("quad", 2048): "#E45756", ("center", 1280): "#54A24B", ("center", 2048): "#4C78A8"}
for c, r in zoom.items():
    for st in ["quad", "center"]:
        xs, ys = [], []
        for d in range(3):
            xs.append(np.mean([sum(s["t"] for s in x["steps"][st][: d + 1]) for x in r]))
            ys.append(np.mean([x["steps"][st][min(d, len(x["steps"][st]) - 1)]["correct"] for x in r]) * 100)
        ax.plot(xs, ys, "o-", color=col[(st, c)], label=f"확대 {st} (호출당 {c}토큰, 깊이 1→3)")
ax.set_xlabel("샘플당 평균 지연 (s)"); ax.set_ylabel("정확도 (%)"); ax.set_title("E3: 축소 vs 확대 탐색 (Thor MAXN, Qwen2.5-VL-3B)")
ax.grid(alpha=.3); ax.legend(fontsize=8)
plt.tight_layout(); plt.savefig(f"{E3}/e3.png", dpi=150); print("saved")
