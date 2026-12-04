
import csv
import os
import statistics
import sys


# ==================================================
# FINAL PROJECT VALIDATION
# ==================================================

CSV_FILE = "agent_consistency_results.csv"
GRAPH_FILE = "agent_consistency_graph.png"

EXPECTED_SEEDS = [11, 22, 33, 44, 55]
INITIAL_SCORE = 0.07


print("\n" + "=" * 60)
print("           FINAL PROJECT VALIDATION")
print("=" * 60)


# ==================================================
# 1. CHECK REQUIRED FILES
# ==================================================

print("\n1. FILE CHECK")
print("-" * 60)

files_ok = True

for filename in [CSV_FILE, GRAPH_FILE]:

    if os.path.exists(filename):
        print(f"PASS: {filename} exists.")
    else:
        print(f"FAIL: {filename} is missing.")
        files_ok = False


if not files_ok:
    print("\nValidation stopped. Required files are missing.")
    sys.exit(1)


# ==================================================
# 2. LOAD EXPERIMENTAL RESULTS
# ==================================================

print("\n2. EXPERIMENT RESULTS")
print("-" * 60)

results = []

with open(CSV_FILE, "r", newline="", encoding="utf-8") as file:

    reader = csv.DictReader(file)

    required_columns = ["seed", "best_score", "test_status"]

    if not reader.fieldnames:
        raise ValueError("The CSV file has no column headers.")

    missing = [
        column for column in required_columns
        if column not in reader.fieldnames
    ]

    if missing:
        raise ValueError(
            f"Missing required CSV columns: {missing}"
        )

    for row in reader:

        if row["test_status"].strip().upper() == "PASSED":

            results.append({
                "seed": int(row["seed"]),
                "best_score": float(row["best_score"])
            })


if len(results) != 5:
    print(f"FAIL: Expected 5 successful runs, found {len(results)}.")
    sys.exit(1)


# ==================================================
# 3. CHECK RANDOM SEEDS
# ==================================================

actual_seeds = sorted(item["seed"] for item in results)

if actual_seeds != sorted(EXPECTED_SEEDS):
    print("FAIL: Random seed list does not match expected seeds.")
    sys.exit(1)

print("PASS: All five expected random seeds are present.")


# ==================================================
# 4. CALCULATE FINAL STATISTICS
# ==================================================

scores = [item["best_score"] for item in results]

average_score = statistics.mean(scores)
minimum_score = min(scores)
maximum_score = max(scores)
standard_deviation = statistics.stdev(scores)

print("\nIndividual Results:")

for item in sorted(results, key=lambda x: x["seed"]):

    print(
        f"Seed {item['seed']}: "
        f"Best score = {item['best_score']:.5f}"
    )


# ==================================================
# 5. CHECK OPTIMIZATION
# ==================================================

improved_runs = sum(
    score > INITIAL_SCORE for score in scores
)

print("\nOptimization Check:")
print(f"Initial score: {INITIAL_SCORE:.5f}")
print(f"Average best score: {average_score:.5f}")
print(f"Improved runs: {improved_runs}/5")

optimization_ok = improved_runs == 5

if optimization_ok:
    print("PASS: All five runs improved the initial score.")
else:
    print("FAIL: One or more runs did not improve the initial score.")


# ==================================================
# 6. FINAL REPORT
# ==================================================

print("\n" + "=" * 60)
print("               FINAL RESULTS")
print("=" * 60)

print(f"Successful test runs: {len(results)}/5")
print(f"Average best score: {average_score:.5f}")
print(f"Minimum best score: {minimum_score:.5f}")
print(f"Maximum best score: {maximum_score:.5f}")
print(f"Standard deviation: {standard_deviation:.5f}")

print("\nFinal Validation Checks:")

checks = {
    "Five successful consistency tests": len(results) == 5,
    "Expected random seeds present": actual_seeds == sorted(EXPECTED_SEEDS),
    "All runs improved initial score": optimization_ok,
    "Consistency graph exists": os.path.exists(GRAPH_FILE),
    "Results CSV exists": os.path.exists(CSV_FILE)
}

for name, passed in checks.items():

    status = "PASS" if passed else "FAIL"
    print(f"{status}: {name}")


# ==================================================
# 7. FINAL STATUS
# ==================================================

all_passed = all(checks.values())

print("\n" + "=" * 60)

if all_passed:
    print("       FINAL PROJECT VALIDATION: PASSED")
    print("       IMPLEMENTATION AND TESTING COMPLETE")
else:
    print("       FINAL PROJECT VALIDATION: FAILED")
    print("       CHECK THE FAILED ITEMS ABOVE")

print("=" * 60)
