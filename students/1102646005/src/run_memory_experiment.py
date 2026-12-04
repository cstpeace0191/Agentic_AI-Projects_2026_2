import csv
import shutil
import tempfile
import contextlib
import io
from pathlib import Path
from statistics import mean

from agents import run_multi_agent
from memory import MemoryStore

SOURCE_DB = Path("data/mixing_memory.db")
OUTPUT = Path("memory_on_off_results.csv")
SEEDS = range(42, 62)

if not SOURCE_DB.exists():
    raise SystemExit(f"Database not found: {SOURCE_DB}")

rows = []

for seed in SEEDS:
    for mode in (False, True):
        with tempfile.TemporaryDirectory() as temp_dir:
            experiment_db = Path(temp_dir) / "memory.db"
            shutil.copy2(SOURCE_DB, experiment_db)
            store = MemoryStore(database_path=experiment_db)

            with contextlib.redirect_stdout(io.StringIO()):
                result = run_multi_agent(
                    max_attempts=20,
                    patience=5,
                    seed=seed,
                    light_rows=4,
                    normal_rows=3,
                    heavy_rows=3,
                    memory_store=store,
                    use_memory=mode,
                    update_memory=False
                )

            rows.append({
                "seed": seed,
                "memory": "ON" if mode else "OFF",
                "best_score": result["best_score"],
                "best_objective": result["best_objective"],
                "best_uniformity": result["best_uniformity"],
                "accepted": result["accepted"],
                "rejected": result["rejected"],
                "attempts": result["attempts"],
                "evaluations": result["evaluations"],
                "used_lesson_ids": str(
                    result.get("memory", {}).get("used_lesson_ids", [])
                )
            })

            print(
                f"Seed {seed} | {'ON' if mode else 'OFF'} | "
                f"Objective: {result['best_objective']:.4f} | "
                f"Mixing: {result['best_score']:.4f}"
            )

with OUTPUT.open("w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

off = {r["seed"]: r for r in rows if r["memory"] == "OFF"}
on = {r["seed"]: r for r in rows if r["memory"] == "ON"}

differences = [
    on[s]["best_objective"] - off[s]["best_objective"]
    for s in SEEDS
]

wins = sum(d > 1e-12 for d in differences)
losses = sum(d < -1e-12 for d in differences)
ties = len(differences) - wins - losses

print("\n========== FINAL COMPARISON ==========")
print("Total simulations:", len(rows))
print("Paired seeds:", len(SEEDS))
print("Mean objective WITHOUT memory:", round(
    mean(r["best_objective"] for r in off.values()), 4
))
print("Mean objective WITH memory:", round(
    mean(r["best_objective"] for r in on.values()), 4
))
print("Average objective difference (ON - OFF):", round(
    mean(differences), 4
))
print("Memory wins:", wins)
print("Memory losses:", losses)
print("Ties:", ties)
print("======================================")
print("Results saved to:", OUTPUT)
