
"""Persistent experiment memory for the digital twin simulation."""

import json
import sqlite3
from pathlib import Path
from datetime import datetime


def _to_json(value):
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"Cannot convert {type(value).__name__} to JSON")


def _find_number(data, possible_names):
    if not isinstance(data, dict):
        return None

    for name in possible_names:
        value = data.get(name)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)

    for value in data.values():
        if isinstance(value, dict):
            found = _find_number(value, possible_names)
            if found is not None:
                return found

    return None


class MemoryStore:
    def __init__(self, database_path="data/mixing_memory.db"):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    light_rows INTEGER NOT NULL,
                    normal_rows INTEGER NOT NULL,
                    heavy_rows INTEGER NOT NULL,
                    initial_score REAL NOT NULL,
                    best_score REAL NOT NULL,
                    accepted INTEGER NOT NULL,
                    rejected INTEGER NOT NULL,
                    attempts INTEGER NOT NULL
                )
            """)

            columns = {
                row[1]
                for row in connection.execute("PRAGMA table_info(runs)")
            }

            if "run_key" not in columns:
                connection.execute(
                    "ALTER TABLE runs ADD COLUMN run_key TEXT"
                )

            if "layout_id" not in columns:
                connection.execute("""
                    ALTER TABLE runs
                    ADD COLUMN layout_id TEXT NOT NULL DEFAULT 'default'
                """)

            connection.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_runs_run_key
                ON runs(run_key)
                WHERE run_key IS NOT NULL
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS action_outcomes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    action INTEGER NOT NULL,
                    improved INTEGER NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES runs(id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS experiment_memory (
                    run_id INTEGER PRIMARY KEY,
                    initial_regional_cv REAL,
                    final_regional_cv REAL,
                    initial_spatial_uniformity REAL,
                    final_spatial_uniformity REAL,
                    results_json TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES runs(id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS candidate_outcomes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    round_number INTEGER,
                    action INTEGER NOT NULL,
                    score REAL,
                    regional_cv REAL,
                    spatial_uniformity REAL,
                    selected INTEGER NOT NULL DEFAULT 0,
                    accepted INTEGER,
                    FOREIGN KEY(run_id) REFERENCES runs(id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS lessons (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    config_key TEXT NOT NULL,
                    situation TEXT NOT NULL,
                    action INTEGER NOT NULL,
                    n_trials INTEGER NOT NULL DEFAULT 0,
                    n_improved INTEGER NOT NULL DEFAULT 0,
                    mean_delta REAL NOT NULL DEFAULT 0,
                    lesson_text TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'candidate',
                    updated_at TEXT NOT NULL,
                    UNIQUE(config_key, action)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS lesson_uses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lesson_id INTEGER NOT NULL,
                    run_id INTEGER NOT NULL,
                    score_delta REAL,
                    used_at TEXT NOT NULL,
                    FOREIGN KEY(lesson_id) REFERENCES lessons(id),
                    FOREIGN KEY(run_id) REFERENCES runs(id),
                    UNIQUE(lesson_id, run_id)
                )
            """)

    def load_action_history(
        self,
        light_rows,
        normal_rows,
        heavy_rows,
        limit=5
    ):
        history = {1: [], 2: [], 3: []}

        with self._connect() as connection:
            rows = connection.execute("""
                SELECT ao.action, ao.improved
                FROM action_outcomes ao
                JOIN runs r ON r.id = ao.run_id
                WHERE r.light_rows = ?
                  AND r.normal_rows = ?
                  AND r.heavy_rows = ?
                ORDER BY ao.id DESC
            """, (
                light_rows,
                normal_rows,
                heavy_rows
            )).fetchall()

        for action, improved in rows:
            if action in history and len(history[action]) < limit:
                history[action].append(bool(improved))

        for action in history:
            history[action].reverse()

        return history

    def _save_candidate_outcomes(self, connection, run_id, results):
        diagnostics = results.get("round_diagnostics", [])

        if not isinstance(diagnostics, list):
            return

        for round_index, diagnostic in enumerate(diagnostics, start=1):
            if not isinstance(diagnostic, dict):
                continue

            candidates = (
                diagnostic.get("candidate_evaluations")
                or diagnostic.get("candidate_actions")
                or diagnostic.get("evaluations")
                or []
            )

            if not isinstance(candidates, list):
                continue

            selected_action = diagnostic.get("selected_action")
            accepted = diagnostic.get("result") == "ACCEPTED"

            for candidate in candidates:
                if not isinstance(candidate, dict):
                    continue

                action = (
                    candidate.get("action")
                    or candidate.get("shake_times")
                    or candidate.get("shakes")
                )

                if action not in (1, 2, 3):
                    continue

                score = _find_number(
                    candidate,
                    ["score", "mixing_score"]
                )

                regional_cv = _find_number(
                    candidate,
                    ["regional_cv"]
                )

                uniformity = _find_number(
                    candidate,
                    ["spatial_uniformity", "uniformity"]
                )

                connection.execute("""
                    INSERT INTO candidate_outcomes (
                        run_id,
                        round_number,
                        action,
                        score,
                        regional_cv,
                        spatial_uniformity,
                        selected,
                        accepted
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    run_id,
                    round_index,
                    int(action),
                    score,
                    regional_cv,
                    uniformity,
                    int(action == selected_action),
                    int(accepted) if action == selected_action else None
                ))

    def save_run(
        self,
        light_rows,
        normal_rows,
        heavy_rows,
        results,
        run_key=None,
        layout_id="default"
    ):
        initial_score = float(results["initial_score"])
        best_score = float(results["best_score"])

        results_json = json.dumps(
            results,
            default=_to_json,
            ensure_ascii=False
        )

        initial_regional_cv = _find_number(
            results,
            ["initial_regional_cv", "regional_cv_initial"]
        )

        final_regional_cv = _find_number(
            results,
            ["final_regional_cv", "best_regional_cv", "regional_cv_final"]
        )

        initial_uniformity = _find_number(
            results,
            ["initial_spatial_uniformity", "initial_uniformity"]
        )

        final_uniformity = _find_number(
            results,
            [
                "final_spatial_uniformity",
                "best_spatial_uniformity",
                "final_uniformity"
            ]
        )

        with self._connect() as connection:
            if run_key is not None:
                existing = connection.execute(
                    "SELECT id FROM runs WHERE run_key = ?",
                    (str(run_key),)
                ).fetchone()

                if existing:
                    return int(existing[0])

            cursor = connection.execute("""
                INSERT INTO runs (
                    created_at,
                    light_rows,
                    normal_rows,
                    heavy_rows,
                    initial_score,
                    best_score,
                    accepted,
                    rejected,
                    attempts,
                    run_key,
                    layout_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                datetime.now().isoformat(timespec="seconds"),
                int(light_rows),
                int(normal_rows),
                int(heavy_rows),
                initial_score,
                best_score,
                int(results["accepted"]),
                int(results["rejected"]),
                int(results["attempts"]),
                str(run_key) if run_key is not None else None,
                str(layout_id)
            ))

            run_id = cursor.lastrowid

            connection.execute("""
                INSERT INTO experiment_memory (
                    run_id,
                    initial_regional_cv,
                    final_regional_cv,
                    initial_spatial_uniformity,
                    final_spatial_uniformity,
                    results_json
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                run_id,
                initial_regional_cv,
                final_regional_cv,
                initial_uniformity,
                final_uniformity,
                results_json
            ))

            outcomes = []

            for item in results.get("round_diagnostics", []):
                if not isinstance(item, dict):
                    continue

                action = item.get("selected_action")

                if action not in (1, 2, 3):
                    continue

                improved = int(item.get("result") == "ACCEPTED")
                outcomes.append((run_id, int(action), improved))

            connection.executemany("""
                INSERT INTO action_outcomes (
                    run_id,
                    action,
                    improved
                )
                VALUES (?, ?, ?)
            """, outcomes)

            self._save_candidate_outcomes(
                connection,
                run_id,
                results
            )

        return run_id

    def retrieve_similar_experiences(
        self,
        light_rows,
        normal_rows,
        heavy_rows,
        initial_score=None,
        initial_regional_cv=None,
        initial_spatial_uniformity=None,
        limit=5
    ):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT
                    r.id,
                    r.created_at,
                    r.light_rows,
                    r.normal_rows,
                    r.heavy_rows,
                    r.initial_score,
                    r.best_score,
                    r.accepted,
                    r.rejected,
                    r.attempts,
                    em.initial_regional_cv,
                    em.final_regional_cv,
                    em.initial_spatial_uniformity,
                    em.final_spatial_uniformity,
                    em.results_json
                FROM runs r
                LEFT JOIN experiment_memory em ON em.run_id = r.id
            """).fetchall()

        requested_total = max(
            int(light_rows) + int(normal_rows) + int(heavy_rows),
            1
        )

        matches = []

        for row in rows:
            (
                run_id,
                created_at,
                old_light,
                old_normal,
                old_heavy,
                old_initial,
                old_best,
                accepted,
                rejected,
                attempts,
                old_initial_cv,
                old_final_cv,
                old_initial_uniformity,
                old_final_uniformity,
                results_json
            ) = row

            old_total = max(
                old_light + old_normal + old_heavy,
                1
            )

            distance = (
                abs(
                    light_rows / requested_total
                    - old_light / old_total
                )
                + abs(
                    normal_rows / requested_total
                    - old_normal / old_total
                )
                + abs(
                    heavy_rows / requested_total
                    - old_heavy / old_total
                )
            ) / 2

            if initial_score is not None:
                distance += abs(
                    float(initial_score) - old_initial
                )

            if (
                initial_regional_cv is not None
                and old_initial_cv is not None
            ):
                distance += abs(
                    float(initial_regional_cv) - old_initial_cv
                )

            if (
                initial_spatial_uniformity is not None
                and old_initial_uniformity is not None
            ):
                distance += abs(
                    float(initial_spatial_uniformity)
                    - old_initial_uniformity
                )

            try:
                saved_results = (
                    json.loads(results_json)
                    if results_json
                    else {}
                )
            except (TypeError, json.JSONDecodeError):
                saved_results = {}

            matches.append({
                "run_id": run_id,
                "created_at": created_at,
                "ball_counts": {
                    "light": old_light,
                    "normal": old_normal,
                    "heavy": old_heavy
                },
                "initial_score": old_initial,
                "best_score": old_best,
                "accepted": accepted,
                "rejected": rejected,
                "attempts": attempts,
                "initial_regional_cv": old_initial_cv,
                "final_regional_cv": old_final_cv,
                "initial_spatial_uniformity": old_initial_uniformity,
                "final_spatial_uniformity": old_final_uniformity,
                "similarity_distance": round(distance, 6),
                "previous_results": saved_results
            })

        matches.sort(
            key=lambda item: item["similarity_distance"]
        )

        return matches[:max(int(limit), 1)]

    def retrieve_similar_action_history(
        self,
        light_rows,
        normal_rows,
        heavy_rows,
        limit=5,
        history_limit=5
    ):
        experiences = self.retrieve_similar_experiences(
            light_rows=light_rows,
            normal_rows=normal_rows,
            heavy_rows=heavy_rows,
            limit=limit
        )

        history = {1: [], 2: [], 3: []}

        run_ids = [
            item["run_id"]
            for item in experiences
        ]

        if not run_ids:
            return history

        placeholders = ",".join("?" for _ in run_ids)

        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT action, improved
                FROM action_outcomes
                WHERE run_id IN ({placeholders})
                ORDER BY id DESC
                """,
                run_ids
            ).fetchall()

        for action, improved in rows:
            if (
                action in history
                and len(history[action]) < history_limit
            ):
                history[action].append(bool(improved))

        for action in history:
            history[action].reverse()

        return history

    def recent_runs(self, limit=10):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT
                    created_at,
                    light_rows,
                    normal_rows,
                    heavy_rows,
                    initial_score,
                    best_score,
                    accepted,
                    rejected,
                    attempts
                FROM runs
                ORDER BY id DESC
                LIMIT ?
            """, (int(limit),)).fetchall()

        return [
            {
                "created_at": row[0],
                "light_rows": row[1],
                "normal_rows": row[2],
                "heavy_rows": row[3],
                "initial_score": row[4],
                "best_score": row[5],
                "accepted": row[6],
                "rejected": row[7],
                "attempts": row[8]
            }
            for row in rows
        ]

    def recall_lessons(
        self,
        light_rows,
        normal_rows,
        heavy_rows,
        limit=5,
        min_trials=1,
        layout_id="default"
    ):
        config_key = (
            f"{int(light_rows)}-{int(normal_rows)}-{int(heavy_rows)}:{layout_id}"
        )

        with self._connect() as connection:
            rows = connection.execute("""
                SELECT
                    id,
                    action,
                    n_trials,
                    n_improved,
                    mean_delta,
                    lesson_text,
                    status
                FROM lessons
                WHERE config_key = ?
                  AND status IN ('active', 'candidate')
                  AND n_trials >= ?
                ORDER BY
                    CASE WHEN status = 'active' THEN 0 ELSE 1 END,
                    n_trials DESC,
                    n_improved * 1.0 / NULLIF(n_trials, 0) DESC,
                    mean_delta DESC
                LIMIT ?
            """, (
                config_key,
                int(min_trials),
                int(limit)
            )).fetchall()

        return [
            {
                "lesson_id": row[0],
                "action": row[1],
                "n_trials": row[2],
                "n_improved": row[3],
                "mean_delta": row[4],
                "lesson_text": row[5],
                "status": row[6]
            }
            for row in rows
        ]

    def curate_lessons(
        self,
        light_rows,
        normal_rows,
        heavy_rows,
        min_trials=5,
        layout_id="default"
    ):
        config_key = (
            f"{int(light_rows)}-{int(normal_rows)}-{int(heavy_rows)}:{layout_id}"
        )

        run_action_deltas = {}

        with self._connect() as connection:
            rows = connection.execute("""
                SELECT r.id, em.results_json
                FROM runs r
                JOIN experiment_memory em ON em.run_id = r.id
                WHERE r.light_rows = ?
                  AND r.normal_rows = ?
                  AND r.heavy_rows = ?
                  AND r.layout_id = ?
            """, (
                int(light_rows),
                int(normal_rows),
                int(heavy_rows),
                str(layout_id)
            )).fetchall()

            for run_id, results_json in rows:
                try:
                    results = json.loads(results_json)
                except (TypeError, json.JSONDecodeError):
                    continue

                diagnostics = results.get(
                    "round_diagnostics",
                    []
                )

                if not isinstance(diagnostics, list):
                    continue

                per_run_actions = {}

                for diagnostic in diagnostics:
                    if not isinstance(diagnostic, dict):
                        continue

                    candidates = diagnostic.get(
                        "candidate_evaluations",
                        []
                    )

                    if not isinstance(candidates, list):
                        continue

                    evaluation = diagnostic.get("evaluation", {})
                    baseline = None

                    if isinstance(evaluation, dict):
                        value = evaluation.get("current_objective")

                        if (
                            isinstance(value, (int, float))
                            and not isinstance(value, bool)
                        ):
                            baseline = float(value)

                    if baseline is None:
                        score_before = diagnostic.get("score_before")
                        uniformity_before = diagnostic.get(
                            "observation_uniformity"
                        )

                        if (
                            isinstance(score_before, (int, float))
                            and isinstance(
                                uniformity_before,
                                (int, float)
                            )
                        ):
                            baseline = (
                                0.7 * float(score_before)
                                + 0.3 * float(uniformity_before)
                            )

                    if baseline is None:
                        continue

                    for candidate in candidates:
                        if not isinstance(candidate, dict):
                            continue

                        action = candidate.get("action")
                        objective = candidate.get("objective_score")

                        if action not in (1, 2, 3):
                            continue

                        if (
                            not isinstance(objective, (int, float))
                            or isinstance(objective, bool)
                        ):
                            continue

                        delta = float(objective) - baseline

                        per_run_actions.setdefault(
                            int(action),
                            []
                        ).append(delta)

                for action, deltas in per_run_actions.items():
                    run_action_deltas.setdefault(
                        action,
                        []
                    ).append(
                        sum(deltas) / len(deltas)
                    )

            for action in (1, 2, 3):
                deltas = run_action_deltas.get(action, [])

                n_trials = len(deltas)

                n_improved = sum(
                    1 for delta in deltas if delta > 0
                )

                mean_delta = (
                    sum(deltas) / n_trials
                    if n_trials
                    else 0.0
                )

                status = (
                    "active"
                    if n_trials >= int(min_trials)
                    else "candidate"
                )

                improvement_rate = (
                    n_improved / n_trials * 100
                    if n_trials
                    else 0.0
                )

                lesson_text = (
                    f"For configuration {config_key}, action "
                    f"{action} shake(s) improved the combined objective "
                    f"in {n_improved} of {n_trials} independent runs "
                    f"({improvement_rate:.1f}%). Mean action-specific "
                    f"objective change: {mean_delta:+.4f}. "
                    f"Evidence status: {status}."
                )

                connection.execute("""
                    INSERT INTO lessons (
                        config_key,
                        situation,
                        action,
                        n_trials,
                        n_improved,
                        mean_delta,
                        lesson_text,
                        status,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(config_key, action)
                    DO UPDATE SET
                        n_trials = excluded.n_trials,
                        n_improved = excluded.n_improved,
                        mean_delta = excluded.mean_delta,
                        lesson_text = excluded.lesson_text,
                        status = excluded.status,
                        updated_at = excluded.updated_at
                """, (
                    config_key,
                    "exact ball-count configuration",
                    action,
                    n_trials,
                    n_improved,
                    mean_delta,
                    lesson_text,
                    status,
                    datetime.now().isoformat(timespec="seconds")
                ))

        return self.recall_lessons(
            light_rows,
            normal_rows,
            heavy_rows,
            min_trials=1,
            layout_id=layout_id
        )

    def record_lesson_uses(
        self,
        run_id,
        lesson_ids,
        score_delta=None
    ):
        if not run_id or not lesson_ids:
            return

        with self._connect() as connection:
            for lesson_id in sorted({
                int(value) for value in lesson_ids
            }):
                connection.execute("""
                    INSERT OR IGNORE INTO lesson_uses (
                        lesson_id,
                        run_id,
                        score_delta,
                        used_at
                    )
                    VALUES (?, ?, ?, ?)
                """, (
                    lesson_id,
                    int(run_id),
                    score_delta,
                    datetime.now().isoformat(timespec="seconds")
                ))
