
import numpy as np
import json
import time

from simulation import ContainerBallSimulation
from services import generate_text
from memory import MemoryStore

# 1. OBSERVATION AGENT

class ObservationAgent:

    def __init__(self):
        self.last_observation = None

    def observe(self, sim, verbose=True):

        state = sim.get_container_state().copy()
        score = float(sim.calculate_mixing_index(state))

        ball_types = {
            1: "light",
            2: "normal",
            3: "heavy"
        }

        total_cells = state.size
        distribution = {}

        for weight, name in ball_types.items():
            count = int(np.sum(state == weight))
            percentage = count / total_cells * 100 if total_cells > 0 else 0

            distribution[name] = {
                "count": count,
                "percentage": round(percentage, 2)
            }

        occupied_cells = int(np.count_nonzero(state))
        empty_cells = int(np.sum(state == 0))

        row_sections = np.array_split(np.arange(state.shape[0]), 2)
        column_sections = np.array_split(np.arange(state.shape[1]), 2)

        region_names = [
            "top_left",
            "top_right",
            "bottom_left",
            "bottom_right"
        ]

        regions = {}
        region_scores = []
        region_index = 0

        for row_section in row_sections:
            for column_section in column_sections:

                region_name = region_names[region_index]
                region_index += 1

                region = state[
                    row_section[0]:row_section[-1] + 1,
                    column_section[0]:column_section[-1] + 1
                ]

                region_score = float(sim.calculate_mixing_index(region))

                region_distribution = {}

                for weight, name in ball_types.items():
                    region_distribution[name] = int(
                        np.sum(region == weight)
                    )

                regions[region_name] = {
                    "mixing_score": round(region_score, 5),
                    "distribution": region_distribution,
                    "occupied_cells": int(np.count_nonzero(region))
                }

                region_scores.append(region_score)

        type_coefficients = []

        for weight, name in ball_types.items():

            if distribution[name]["count"] == 0:
                continue

            regional_counts = np.array([
                regions[region_name]["distribution"][name]
                for region_name in region_names
            ], dtype=float)

            mean_count = np.mean(regional_counts)

            if mean_count > 0:
                coefficient = np.std(regional_counts) / mean_count
                type_coefficients.append(float(coefficient))

        if type_coefficients:
            average_cv = float(np.mean(type_coefficients))
            spatial_uniformity = 1.0 / (1.0 + average_cv)
        else:
            average_cv = 0.0
            spatial_uniformity = 1.0

        average_region_score = float(np.mean(region_scores))

        poorly_mixed_regions = [
            region_names[index]
            for index, region_score in enumerate(region_scores)
            if region_score < average_region_score - 1e-9
        ]

        observation = {
            "mixing_score": score,
            "distribution": distribution,
            "occupied_cells": occupied_cells,
            "empty_cells": empty_cells,
            "spatial_uniformity": round(spatial_uniformity, 5),
            "regional_distribution_cv": round(average_cv, 5),
            "regions": regions,
            "average_region_score": round(average_region_score, 5),
            "poorly_mixed_regions": poorly_mixed_regions,
            "state": state.copy()
        }

        self.last_observation = observation

        if verbose:

            print("\n========== OBSERVATION AGENT ==========")
            print("Overall mixing score:", round(score, 5))
            print("Occupied cells:", occupied_cells)
            print("Empty cells:", empty_cells)

            print("\nBall distribution:")

            for name, details in distribution.items():
                print(
                    f"  {name.capitalize()}: "
                    f"{details['count']} balls "
                    f"({details['percentage']}%)"
                )

            print("\nRegional observations:")

            for region_name in region_names:
                print(
                    f"  {region_name}: Mixing score = "
                    f"{regions[region_name]['mixing_score']}"
                )
                print(
                    "    Distribution:",
                    regions[region_name]["distribution"]
                )

            print("\nSpatial uniformity index:", round(spatial_uniformity, 5))
            print("Regional distribution CV:", round(average_cv, 5))
            print("Regions below average local mixing score:", poorly_mixed_regions)
            print("======================================\n")

        return state, score

    def get_last_observation(self):

        if self.last_observation is None:
            raise ValueError("No observation has been recorded yet.")

        return self.last_observation.copy()


# 2. CONTEXT-AWARE PLANNING AGENT

class PlanningAgent:

    MIXING_WEIGHT = 0.7
    UNIFORMITY_WEIGHT = 0.3

    def __init__(self):

        self.actions = [1, 2, 3, 4]

        self.action_counts = {
            action: 0 for action in self.actions
        }

        self.action_improvements = {
            action: 0 for action in self.actions
        }

        self.selected_action_counts = {
            action: 0 for action in self.actions
        }

        self.action_history = {
            action: [] for action in self.actions
        }

        self.last_planning_reason = ""
        self.last_observation = None
        self.adk_selections = 0
        self.adk_fallbacks = 0
        self.recalled_lessons = []
        self.similar_experiences = []
        self.used_lesson_ids = set()

    def calculate_objective_score(self, mixing_score, uniformity):

        return (
            self.MIXING_WEIGHT * mixing_score
            + self.UNIFORMITY_WEIGHT * uniformity
        )

    def get_action_success_rate(self, action):

        history = self.action_history[action]

        if not history:
            return 0.0

        return sum(history) / len(history)

    def get_preferred_action_order(self, observation):

        cv = observation["regional_distribution_cv"]

        if cv >= 0.50:

            base_order = [3, 2, 1]

            reason = (
                "High regional variation. "
                "Testing stronger shake actions first."
            )

        elif cv <= 0.20:

            base_order = [1, 2, 3]

            reason = (
                "Relatively uniform regional distribution. "
                "Testing smaller shake actions first."
            )

        else:

            base_order = [2, 1, 3]

            reason = (
                "Moderate regional variation. "
                "Testing medium shake actions first."
            )

        original_ranks = {
            action: index
            for index, action in enumerate(base_order)
        }

        order = sorted(
            base_order,
            key=lambda action: (
                -self.get_action_success_rate(action),
                original_ranks[action]
            )
        )

        if order != base_order:
            reason += " Recent action outcomes adjusted the order."

        self.last_planning_reason = reason

        return order

    def evaluate_actions(
        self,
        sim,
        current_state,
        observation,
        safety
    ):

        candidates = []
        self.last_observation = observation

        common_random_state = np.random.get_state()

        action_order = self.get_preferred_action_order(observation)

        evaluator = EvaluationAgent()

        print("\nPlanning Agent:")

        print(
            "Observed regional CV:",
            observation["regional_distribution_cv"]
        )

        print(
            "Observed spatial uniformity:",
            observation["spatial_uniformity"]
        )

        print(
            "Preferred action evaluation order:",
            action_order
        )

        print("Planning reason:", self.last_planning_reason)
        print("\nCandidate action evaluation:")

        for action in action_order + [4]:

            valid, message = safety.validate_action(
                action,
                current_state
            )

            if not valid:
                print(f"Action {action} rejected: {message}")
                continue

            sim.container_state = np.flipud(current_state.copy())

            np.random.set_state(common_random_state)

            sim.shake(action)

            candidate_state = sim.get_container_state().copy()

            valid, message = safety.validate_candidate_state(
                candidate_state,
                current_state
            )

            if not valid:
                print(f"Action {action} rejected: {message}")
                continue

            mixing_score = float(
                sim.calculate_mixing_index(candidate_state)
            )

            if not np.isfinite(mixing_score):
                print(f"Action {action} rejected: invalid mixing score.")
                continue

            metrics = evaluator.calculate_spatial_metrics(
                candidate_state
            )

            uniformity = metrics["spatial_uniformity"]

            objective_score = self.calculate_objective_score(
                mixing_score,
                uniformity
            )

            candidate_random_state = np.random.get_state()

            candidates.append({
                "action": action,
                "state": candidate_state.copy(),
                "score": mixing_score,
                "regional_cv": metrics["regional_distribution_cv"],
                "spatial_uniformity": uniformity,
                "objective_score": objective_score,
                "random_state_after": candidate_random_state
            })

            self.action_counts[action] += 1

            print(
                f"Action {action}: "
                f"Mixing={mixing_score:.4f}, "
                f"Uniformity={uniformity:.4f}, "
                f"Combined objective={objective_score:.4f}"
            )

        if not candidates:
            raise RuntimeError(
                "Safety Agent rejected all candidate actions."
            )

        return candidates

    def choose_best_action(self, candidates, current_score, feedback=None):

        observation = self.last_observation or {}

        current_objective = (
            self.MIXING_WEIGHT * float(current_score)
            + self.UNIFORMITY_WEIGHT
            * float(observation["spatial_uniformity"])
        )

        if feedback and feedback.get("type") == "set_action":
            requested_action = int(feedback["action"])

            selected = next(
                (
                    item for item in candidates
                    if int(item["action"]) == requested_action
                ),
                None
            )

            if selected is None:
                self.last_planning_reason = (
                    f"Human requested action {requested_action}, "
                    "but it was not a valid candidate. Normal planning used."
                )
            else:
                self.last_planning_reason = (
                    f"Human feedback override: action {requested_action} "
                    "was selected. Safety checks passed."
                )
                np.random.set_state(selected["random_state_after"])
                self.selected_action_counts[requested_action] += 1
                return selected

        adk_referenced_lesson_ids = set()
        fallback_influencing_lesson_ids = set()
        memory_influencing_lesson_ids = set()
        adk_used = False

        try:
            if __import__("os").getenv("USE_GEMINI", "0").strip().lower() not in {"1", "true", "yes"}:
                raise RuntimeError("Gemini disabled; using local planner.")
            from adk_system import choose_action_with_adk

            action, reason, referenced_lesson_ids = choose_action_with_adk(
                candidates,
                observation,
                self.action_history,
                current_objective,
                lessons=self.recalled_lessons,
                similar_experiences=self.similar_experiences
            )

            self.adk_selections += 1
            adk_used = True
            adk_referenced_lesson_ids = set(referenced_lesson_ids or [])

            if action == "STOP":
                self.last_planning_reason = (
                    "ADK Planning Agent selected STOP: " + reason
                )
                print("\\nADK Planning Agent selected: STOP")
                print("ADK reasoning:", reason)
                return None

            selected = next(
                item for item in candidates
                if item["action"] == action
            )

            print("\\nADK Planning Agent selected:", action)
            print("ADK reasoning:", reason)

        except Exception as error:
            self.adk_fallbacks += 1

            print("\\nADK unavailable:", error)
            print("Using objective-based selection.")

            lesson_by_action = {
                int(lesson["action"]): lesson
                for lesson in self.recalled_lessons
            }

            best_objective = max(
                item["objective_score"] for item in candidates
            )

            objective_ties = [
                item for item in candidates
                if abs(item["objective_score"] - best_objective) <= 1e-9
            ]

            selected = max(
                objective_ties,
                key=lambda item: (
                    lesson_by_action.get(
                        int(item["action"]), {}
                    ).get("mean_delta", 0.0),
                    item["score"],
                    self.get_action_success_rate(item["action"])
                )
            )

            lesson_scores = [
                (
                    float(
                        lesson_by_action.get(int(item["action"]), {})
                        .get("mean_delta", 0.0)
                    ),
                    int(item["action"])
                )
                for item in objective_ties
            ]

            highest_lesson_score = max(
                (score for score, action in lesson_scores),
                default=0.0
            )

            lesson_winners = [
                action for score, action in lesson_scores
                if abs(score - highest_lesson_score) <= 1e-12
            ]

            if (
                len(objective_ties) > 1
                and len(lesson_winners) == 1
                and highest_lesson_score > 0
                and lesson_winners[0] == int(selected["action"])
            ):
                selected_lesson = lesson_by_action.get(
                    int(selected["action"])
                )
                if selected_lesson and selected_lesson.get("lesson_id") is not None:
                    fallback_influencing_lesson_ids.add(
                        int(selected_lesson["lesson_id"])
                    )

            self.last_planning_reason = "ADK fallback used."

        # Apply bounded, evidence-based memory guidance to near-best actions.
        # Memory cannot override a candidate that is more than 0.005
        # below the best objective score.
        original_selected_action = int(selected["action"])
        best_objective_score = max(
            float(item["objective_score"]) for item in candidates
        )

        lesson_by_action = {
            int(lesson["action"]): lesson
            for lesson in self.recalled_lessons
            if lesson.get("action") is not None
        }

        memory_candidates = [
            item for item in candidates
            if best_objective_score - float(item["objective_score"]) <= 0.005
            and float(
                lesson_by_action.get(int(item["action"]), {}).get(
                    "mean_delta", 0.0
                )
            ) > 0.0
        ]

        if memory_candidates:
            memory_choice = max(
                memory_candidates,
                key=lambda item: (
                    float(
                        lesson_by_action[int(item["action"])].get(
                            "mean_delta", 0.0
                        )
                    ),
                    float(item["objective_score"])
                )
            )

            selected = memory_choice
            selected_lesson = lesson_by_action[int(selected["action"])]
            lesson_id = selected_lesson.get("lesson_id")

            if lesson_id is not None:
                memory_influencing_lesson_ids.add(int(lesson_id))

            if int(selected["action"]) != original_selected_action:
                self.last_planning_reason += (
                    " Memory changed the initial selection to action "
                    f"{int(selected['action'])} using positive historical "
                    "evidence; the candidate was within 0.005 of the best "
                    "objective score."
                )
            else:
                self.last_planning_reason += (
                    " Historical memory evidence supported the selected "
                    f"action {int(selected['action'])}; its candidate was "
                    "within 0.005 of the best objective score."
                )

        best_available = max(
            candidates,
            key=lambda item: item["objective_score"]
        )

        if (
            best_available["objective_score"] <= current_objective
            and not (feedback and feedback.get("type") == "improve")
        ):
            self.last_planning_reason = (
                "STOP: No candidate improves the current objective. "
                "The best known state will be preserved."
            )

            print("\\nPlanning Agent selected: STOP")
            print(self.last_planning_reason)
            return None

        if selected["objective_score"] <= current_objective:
            selected = best_available
            self.last_planning_reason += (
                " ADK selected a non-improving candidate, so the planner "
                "used the best available improving candidate instead."
            )
            print(
                "ADK candidate was not improving. "
                "Using the best improving candidate:",
                selected["action"]
            )

        final_action = int(selected["action"])

        final_lesson_actions = {
            int(lesson["lesson_id"]): int(lesson["action"])
            for lesson in self.recalled_lessons
            if lesson.get("lesson_id") is not None
        }

        for lesson_id in memory_influencing_lesson_ids:
            if final_lesson_actions.get(lesson_id) == final_action:
                self.used_lesson_ids.add(lesson_id)
                self.last_planning_reason += (
                    f" Memory guidance influenced final action "
                    f"{final_action} using recalled lesson {lesson_id}."
                )

        if adk_used:
            lesson_ids_by_action = {
                int(lesson["lesson_id"]): int(lesson["action"])
                for lesson in self.recalled_lessons
                if lesson.get("lesson_id") is not None
            }

            for lesson_id in adk_referenced_lesson_ids:
                try:
                    lesson_id = int(lesson_id)
                except (TypeError, ValueError):
                    continue

                if lesson_ids_by_action.get(lesson_id) == final_action:
                    self.used_lesson_ids.add(lesson_id)
                    self.last_planning_reason += (
                        f" ADK reported using recalled lesson {lesson_id} "
                        f"for action {final_action}."
                    )
        else:
            lesson_actions = {
                int(lesson["lesson_id"]): int(lesson["action"])
                for lesson in self.recalled_lessons
                if lesson.get("lesson_id") is not None
            }

            for lesson_id in fallback_influencing_lesson_ids:
                if lesson_actions.get(lesson_id) == final_action:
                    self.used_lesson_ids.add(lesson_id)
                    self.last_planning_reason += (
                        f" Recalled lesson {lesson_id} influenced the "
                        f"fallback tie-break for action {final_action}."
                    )

        np.random.set_state(selected["random_state_after"])
        self.selected_action_counts[selected["action"]] += 1

        return selected

    def record_outcome(self, action, improved):

        history = self.action_history[action]

        history.append(bool(improved))

        if len(history) > 5:
            history.pop(0)

        if improved:
            self.action_improvements[action] += 1

# 3. SAFETY AGENT

class SafetyAgent:

    def get_ball_counts(self, state):

        return {
            1: int(np.sum(state == 1)),
            2: int(np.sum(state == 2)),
            3: int(np.sum(state == 3))
        }

    def validate_state(self, state, expected_shape=None):

        if not isinstance(state, np.ndarray):
            return False, "State is not a NumPy array."

        if state.ndim != 2:
            return False, "State must be a two-dimensional matrix."

        if expected_shape is not None:
            if state.shape != expected_shape:
                return False, "Matrix dimensions have changed."

        if not np.issubdtype(state.dtype, np.number):
            return False, "State contains non-numeric values."

        if not np.all(np.isfinite(state)):
            return False, "State contains non-finite values."

        if not np.all(np.isin(state, [0, 1, 2, 3])):
            return False, "State contains an invalid ball value."

        return True, "State is valid."

    def validate_action(self, action, current_state=None):

        if (
            isinstance(action, bool)
            or not isinstance(action, (int, np.integer))
            or action not in [1, 2, 3, 4]
        ):
            return False, "Action must be 1, 2, 3, or 4 shakes."

        if current_state is not None:

            valid, message = self.validate_state(current_state)

            if not valid:
                return False, message

        return True, "Action is valid."

    def validate_candidate_state(
        self,
        candidate_state,
        original_state
    ):

        valid, message = self.validate_state(
            candidate_state,
            expected_shape=original_state.shape
        )

        if not valid:
            return False, message

        if (
            self.get_ball_counts(candidate_state)
            != self.get_ball_counts(original_state)
        ):
            return False, (
                "The number of balls changed during simulation."
            )

        return True, "Candidate state passed safety checks."

# 4. EVALUATION AGENT

class EvaluationAgent:

    MIXING_WEIGHT = 0.7
    UNIFORMITY_WEIGHT = 0.3

    def calculate_spatial_metrics(self, state):

        row_sections = np.array_split(
            np.arange(state.shape[0]), 2
        )

        column_sections = np.array_split(
            np.arange(state.shape[1]), 2
        )

        regional_distributions = {
            1: [],
            2: [],
            3: []
        }

        for row_section in row_sections:

            for column_section in column_sections:

                region = state[
                    row_section[0]:row_section[-1] + 1,
                    column_section[0]:column_section[-1] + 1
                ]

                for weight in [1, 2, 3]:

                    regional_distributions[weight].append(
                        int(np.sum(region == weight))
                    )

        coefficients = []

        for weight in [1, 2, 3]:

            counts = np.array(
                regional_distributions[weight],
                dtype=float
            )

            mean_count = np.mean(counts)

            if mean_count > 0:
                cv = np.std(counts) / mean_count
                coefficients.append(float(cv))

        if coefficients:

            regional_cv = float(np.mean(coefficients))
            uniformity = 1.0 / (1.0 + regional_cv)

        else:

            regional_cv = 0.0
            uniformity = 1.0

        return {
            "regional_distribution_cv": regional_cv,
            "spatial_uniformity": uniformity
        }

    def calculate_objective_score(self, mixing_score, uniformity):

        return (
            self.MIXING_WEIGHT * mixing_score
            + self.UNIFORMITY_WEIGHT * uniformity
        )

    def evaluate(
        self,
        candidate_state,
        current_state,
        candidate_score,
        current_score,
        safety_valid
    ):

        candidate_metrics = self.calculate_spatial_metrics(
            candidate_state
        )

        current_metrics = self.calculate_spatial_metrics(
            current_state
        )

        candidate_uniformity = candidate_metrics["spatial_uniformity"]
        current_uniformity = current_metrics["spatial_uniformity"]

        candidate_objective = self.calculate_objective_score(
            candidate_score,
            candidate_uniformity
        )

        current_objective = self.calculate_objective_score(
            current_score,
            current_uniformity
        )

        score_change = candidate_score - current_score

        objective_change = candidate_objective - current_objective

        cv_change = (
            candidate_metrics["regional_distribution_cv"]
            - current_metrics["regional_distribution_cv"]
        )

        uniformity_change = (
            candidate_uniformity - current_uniformity
        )

        if not safety_valid:

            accepted = False

            decision_reason = (
                "Rejected because safety validation failed."
            )

        elif objective_change > 1e-9:

            accepted = True

            if score_change > 1e-9 and uniformity_change > 1e-9:

                decision_reason = (
                    "Accepted: both mixing and spatial uniformity improved."
                )

            elif score_change > 1e-9:

                decision_reason = (
                    "Accepted: combined objective improved despite "
                    "a spatial uniformity trade-off."
                )

            elif uniformity_change > 1e-9:

                decision_reason = (
                    "Accepted: spatial uniformity improved enough "
                    "to increase the combined objective."
                )

            else:

                decision_reason = (
                    "Accepted: combined objective improved."
                )

        else:

            accepted = False

            decision_reason = (
                "Rejected because the combined objective did not improve."
            )

        return {
            "accepted": accepted,
            "candidate_score": float(candidate_score),
            "current_score": float(current_score),
            "score_change": float(score_change),
            "candidate_cv": candidate_metrics[
                "regional_distribution_cv"
            ],
            "current_cv": current_metrics[
                "regional_distribution_cv"
            ],
            "cv_change": float(cv_change),
            "candidate_uniformity": candidate_uniformity,
            "current_uniformity": current_uniformity,
            "uniformity_change": float(uniformity_change),
            "candidate_objective": float(candidate_objective),
            "current_objective": float(current_objective),
            "objective_change": float(objective_change),
            "decision_reason": decision_reason
        }

# 5. INITIALIZE THE BALL ARRANGEMENT

def initialize_simulation(
    light_rows=4,
    normal_rows=3,
    heavy_rows=3
):

    sim = ContainerBallSimulation()

    if (
        light_rows == 4
        and normal_rows == 3
        and heavy_rows == 3
    ):

        sim.add_balls(2, 1)
        sim.add_balls(3, 2)
        sim.add_balls(2, 1)
        sim.add_balls(3, 3)

    else:

        if light_rows > 0:
            sim.add_balls(light_rows, 1)

        if normal_rows > 0:
            sim.add_balls(normal_rows, 2)

        if heavy_rows > 0:
            sim.add_balls(heavy_rows, 3)

    return sim


# 6. MULTI-AGENT OPTIMIZATION

def run_multi_agent(
    max_attempts=20,
    patience=5,
    seed=42,
    on_progress=None,
    light_rows=4,
    normal_rows=3,
    heavy_rows=3,
    memory_store=None,
    use_memory=True,
    update_memory=True,
    feedback_provider=None
):

    if (
        isinstance(max_attempts, bool)
        or not isinstance(max_attempts, int)
        or not 1 <= max_attempts <= 100
    ):
        raise ValueError(
            "Maximum attempts must be between 1 and 100."
        )

    if (
        isinstance(patience, bool)
        or not isinstance(patience, int)
        or not 1 <= patience <= 20
    ):
        raise ValueError(
            "Patience must be between 1 and 20."
        )

    row_settings = {
        "light_rows": light_rows,
        "normal_rows": normal_rows,
        "heavy_rows": heavy_rows
    }

    for name, value in row_settings.items():

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 0 <= value <= 10
        ):
            raise ValueError(
                f"{name} must be an integer between 0 and 10."
            )

    total_rows = light_rows + normal_rows + heavy_rows

    if total_rows == 0 or total_rows > 10:
        raise ValueError(
            "The total number of ball rows must be between 1 and 10."
        )

    np.random.seed(seed)

    sim = initialize_simulation(
        light_rows=light_rows,
        normal_rows=normal_rows,
        heavy_rows=heavy_rows
    )

    observation = ObservationAgent()
    planner = PlanningAgent()

    if memory_store is None:
        memory_store = MemoryStore()

    layout_id = (
        "interleaved_4_3_3"
        if (light_rows, normal_rows, heavy_rows) == (4, 3, 3)
        else "block_by_weight"
    )

    def report(data):
        if on_progress:
            on_progress(data)

    def report_agent(agent, status, message, duration_ms=None):
        event = {
            "agent": agent,
            "status": status,
            "message": message
        }
        if duration_ms is not None:
            event["duration_ms"] = round(duration_ms, 2)
        report({"agent_event": event})

    if memory_store is not None and use_memory:

        memory_started = time.perf_counter()
        report_agent("Memory", "running", "Recalling lessons and previous experiment history.")

        planner.recalled_lessons = memory_store.recall_lessons(
            light_rows, normal_rows, heavy_rows, layout_id=layout_id
        )
        planner.similar_experiences = (
            memory_store.retrieve_similar_experiences(
                light_rows=light_rows,
                normal_rows=normal_rows,
                heavy_rows=heavy_rows,
                limit=5
            )
        )
        retrieved_action_history = (
            memory_store.retrieve_similar_action_history(
                light_rows=light_rows,
                normal_rows=normal_rows,
                heavy_rows=heavy_rows,
                limit=5,
                history_limit=5
            )
        )

        planner.action_history = {
            action: retrieved_action_history.get(action, [])
            for action in planner.actions
        }

        report_agent(
            "Memory", "completed",
            f"Recalled {len(planner.recalled_lessons)} lessons and "
            f"{len(planner.similar_experiences)} similar past experiments.",
            (time.perf_counter() - memory_started) * 1000
        )

        print("\n========== MEMORY AGENT ==========")
        print("Retrieved action history from similar experiments:")
        print(planner.action_history)
        print("Recalled evidence-based lessons:", planner.recalled_lessons)
        print("Similar past experiments:")
        for experience in planner.similar_experiences:
            print({
                "run_id": experience["run_id"],
                "best_score": experience["best_score"],
                "accepted": experience["accepted"],
                "similarity_distance": experience["similarity_distance"]
            })
        print("==================================")

    safety = SafetyAgent()
    evaluator = EvaluationAgent()

    observation_started = time.perf_counter()
    report_agent("Observation", "running", "Recording the initial simulation state.")

    current_state, current_score = observation.observe(sim)

    report_agent(
        "Observation", "completed", "Initial state and mixing score recorded.",
        (time.perf_counter() - observation_started) * 1000
    )

    safety_started = time.perf_counter()
    report_agent("Safety", "running", "Checking initial ball distribution and state.")

    valid, message = safety.validate_state(current_state)

    report_agent(
        "Safety", "completed" if valid else "failed",
        message if not valid else "Initial state passed safety validation.",
        (time.perf_counter() - safety_started) * 1000
    )

    if not valid:
        raise RuntimeError(
            "Initial simulation state failed safety checks: " + message
        )

    initial_state = current_state.copy()
    initial_counts = safety.get_ball_counts(current_state)
    initial_score = current_score

    initial_metrics = evaluator.calculate_spatial_metrics(
        current_state
    )

    initial_objective = evaluator.calculate_objective_score(
        initial_score,
        initial_metrics["spatial_uniformity"]
    )

    best_score = current_score
    best_objective = initial_objective
    best_state = current_state.copy()

    accepted = 0
    rejected = 0
    no_improvement = 0
    attempts_used = 0

    round_diagnostics = []


    report({
        "stage": "started",
        "round": 0,
        "message": (
            "Observation Agent recorded the initial state. "
            "Safety Agent verified the initial ball distribution."
        ),
        "score": current_score,
        "state": current_state.copy()
    })

    print("\n========== MULTI-AGENT OPTIMIZATION ==========")

    print("Light rows:", light_rows)
    print("Normal rows:", normal_rows)
    print("Heavy rows:", heavy_rows)
    print("Initial mixing score:", round(initial_score, 4))
    print("Initial combined objective:", round(initial_objective, 4))
    print("Maximum attempts:", max_attempts)
    print("Mixing weight:", planner.MIXING_WEIGHT)
    print("Uniformity weight:", planner.UNIFORMITY_WEIGHT)
    print("Candidate evaluation: controlled random state")
    print("Initial ball counts:", initial_counts)

    for attempt in range(1, max_attempts + 1):

        attempts_used = attempt

        print("\n" + "=" * 45)
        print(f"OPTIMIZATION ROUND {attempt}")
        print("=" * 45)

        if attempt > 1:

            sim.container_state = np.flipud(current_state.copy())

            observation_started = time.perf_counter()
            report_agent("Observation", "running", f"Observing simulation before round {attempt}.")

            current_state, current_score = observation.observe(
                sim,
                verbose=False
            )

            report_agent(
                "Observation", "completed", f"Round {attempt} observation recorded.",
                (time.perf_counter() - observation_started) * 1000
            )

        current_observation = observation.get_last_observation()

        score_before = current_score
        state_before = current_state.copy()

        planning_started = time.perf_counter()
        report_agent("Planning", "running", f"Evaluating actions and selecting a plan for round {attempt}.")

        candidates = planner.evaluate_actions(
            sim,
            current_state,
            current_observation,
            safety
        )

        feedback = feedback_provider() if feedback_provider else None

        if not (
            feedback
            and feedback.get("type") == "set_action"
            and int(feedback.get("action", 0)) == 4
        ):
            candidates = [
                item for item in candidates
                if int(item["action"]) != 4
            ]

        if feedback and feedback.get("type") == "avoid_action":
            avoided_action = int(feedback["action"])
            candidates = [
                item for item in candidates
                if int(item["action"]) != avoided_action
            ]
            planner.last_planning_reason = (
                f"Human feedback: action {avoided_action} excluded "
                "from this decision round."
            )

        if not candidates:
            best_candidate = None
        else:
            best_candidate = planner.choose_best_action(
                candidates,
                current_score,
                feedback=feedback
            )

        report_agent(
            "Planning", "completed",
            f"Planning completed for round {attempt}.",
            (time.perf_counter() - planning_started) * 1000
        )

        if best_candidate is None:

            valid, safety_message = safety.validate_candidate_state(
                current_state,
                initial_state
            )

            if not valid:
                raise RuntimeError(
                    "Safety Agent rejected the preserved state: "
                    + safety_message
                )

            candidate_evaluations = [
                {
                    "action": int(item["action"]),
                    "score": float(item["score"]),
                    "regional_cv": float(item["regional_cv"]),
                    "spatial_uniformity": float(item["spatial_uniformity"]),
                    "objective_score": float(item["objective_score"])
                }
                for item in candidates
            ]

            current_objective = (
                planner.MIXING_WEIGHT * current_score
                + planner.UNIFORMITY_WEIGHT
                * current_observation["spatial_uniformity"]
            )

            stop_reason = (
                "No available action improves the current objective. "
                "The current best arrangement was preserved."
            )

            stop_evaluation = {
                "current_score": float(current_score),
                "candidate_score": float(current_score),
                "current_uniformity": float(
                    current_observation["spatial_uniformity"]
                ),
                "candidate_uniformity": float(
                    current_observation["spatial_uniformity"]
                ),
                "current_objective": float(current_objective),
                "candidate_objective": float(current_objective),
                "objective_change": 0.0,
                "accepted": False,
                "decision_reason": stop_reason
            }

            stop_diagnostics = {
                "round": int(attempt),
                "candidate_evaluations": candidate_evaluations,
                "selected_action": "STOP",
                "planning_reason": planner.last_planning_reason,
                "observation_cv": float(
                    current_observation["regional_distribution_cv"]
                ),
                "observation_uniformity": float(
                    current_observation["spatial_uniformity"]
                ),
                "evaluation": stop_evaluation,
                "memory_history": {
                    str(action): [bool(value) for value in history]
                    for action, history in planner.action_history.items()
                },
                "safety_validated": True,
                "stopped": True
            }

            round_diagnostics.append(stop_diagnostics)
            attempts_used = attempt - 1

            report_agent(
                "Safety",
                "completed",
                "Preserved state passed safety validation."
            )

            report_agent(
                "Evaluation",
                "completed",
                "STOP decision recorded. No candidate improved the current objective."
            )

            report({
                "stage": "stopped",
                "round": attempt,
                "stopped": True,
                "message": (
                    "Planning Agent selected STOP. "
                    + stop_reason
                    + " Safety Agent validated the preserved state."
                ),
                "diagnostics": stop_diagnostics,
                "score": current_score,
                "state": current_state.copy()
            })

            break

        chosen_action = best_candidate["action"]
        candidate_state = best_candidate["state"]
        candidate_score = best_candidate["score"]
        candidate_objective = best_candidate["objective_score"]

        safety_started = time.perf_counter()
        report_agent("Safety", "running", f"Validating selected action and candidate state in round {attempt}.")

        valid_action, action_message = safety.validate_action(
            chosen_action,
            current_state
        )

        valid_state, state_message = safety.validate_candidate_state(
            candidate_state,
            current_state
        )

        safety_valid = valid_action and valid_state

        report_agent(
            "Safety", "completed" if safety_valid else "failed",
            "Candidate passed safety checks." if safety_valid else action_message + " " + state_message,
            (time.perf_counter() - safety_started) * 1000
        )

        if not safety_valid:
            raise RuntimeError(
                "Safety Agent rejected selected candidate: "
                + action_message + " " + state_message
            )

        print("\nSafety Agent: Action validated.")
        print("Safety Agent: Candidate state validated.")
        print("Safety Agent: Ball counts preserved.")

        evaluation_started = time.perf_counter()
        report_agent("Evaluation", "running", f"Comparing candidate and current objective in round {attempt}.")

        evaluation = evaluator.evaluate(
            candidate_state=candidate_state,
            current_state=current_state,
            candidate_score=candidate_score,
            current_score=current_score,
            safety_valid=safety_valid
        )

        improved = evaluation["accepted"]

        report_agent(
            "Evaluation", "completed",
            f"Round {attempt}: {'accepted' if improved else 'rejected'} — {evaluation['decision_reason']}",
            (time.perf_counter() - evaluation_started) * 1000
        )

        planner.record_outcome(
            chosen_action,
            improved
        )

        if improved:

            current_state = candidate_state.copy()
            current_score = candidate_score

            accepted += 1
            no_improvement = 0

            if evaluation["candidate_objective"] > best_objective:

                best_objective = evaluation["candidate_objective"]
                best_score = candidate_score
                best_state = candidate_state.copy()

            result = "ACCEPTED"

        else:

            rejected += 1
            no_improvement += 1

            result = "REJECTED"

        valid, message = safety.validate_candidate_state(
            current_state,
            initial_state
        )

        if not valid:
            raise RuntimeError(
                "Committed state failed safety validation: " + message
            )

        candidate_evaluations = []

        for item in candidates:

            candidate_evaluations.append({
                "action": int(item["action"]),
                "score": float(item["score"]),
                "regional_cv": float(item["regional_cv"]),
                "spatial_uniformity": float(item["spatial_uniformity"]),
                "objective_score": float(item["objective_score"])
            })

        round_diagnostics.append({
            "round": attempt,
            "score_before": score_before,
            "candidate_scores": {
                item["action"]: item["score"]
                for item in candidates
            },
            "candidate_evaluations": candidate_evaluations,
            "selected_action": chosen_action,
            "selected_score": candidate_score,
            "selected_objective": candidate_objective,
            "score_after": current_score,
            "result": result,
            "observation_cv": current_observation[
                "regional_distribution_cv"
            ],
            "observation_uniformity": current_observation[
                "spatial_uniformity"
            ],
            "evaluation": evaluation,
            "planning_reason": planner.last_planning_reason
        })

        print("\nEvaluation Agent:")

        print(
            "Mixing score:",
            f"{evaluation['current_score']:.5f}",
            "->",
            f"{evaluation['candidate_score']:.5f}"
        )

        print(
            "Spatial uniformity:",
            f"{evaluation['current_uniformity']:.5f}",
            "->",
            f"{evaluation['candidate_uniformity']:.5f}"
        )

        print(
            "Combined objective:",
            f"{evaluation['current_objective']:.5f}",
            "->",
            f"{evaluation['candidate_objective']:.5f}"
        )

        print(
            "Combined objective change:",
            f"{evaluation['objective_change']:+.5f}"
        )

        print("Decision:", result)
        print("Reason:", evaluation["decision_reason"])

        print(
            "Recent success rate for selected action:",
            round(
                planner.get_action_success_rate(chosen_action),
                3
            )
        )

        message = (
            f"Planning Agent selected {chosen_action} shake(s). "
            f"Safety validation passed. "
            f"Evaluation Agent: {result}. "
            f"Reason: {evaluation['decision_reason']}"
        )

        report({
            "stage": "decision",
            "round": attempt,
            "action": chosen_action,
            "candidate_score": candidate_score,
            "score": current_score,
            "result": result,
            "accepted": accepted,
            "rejected": rejected,
            "message": message,
            "state": current_state.copy(),
            "diagnostics": {
                "round": int(attempt),
                "candidate_evaluations": candidate_evaluations,
                "selected_action": int(chosen_action),
                "planning_reason": str(planner.last_planning_reason),
                "observation_cv": float(current_observation["regional_distribution_cv"]),
                "observation_uniformity": float(current_observation["spatial_uniformity"]),
                "evaluation": {
                    "current_score": float(evaluation["current_score"]),
                    "candidate_score": float(evaluation["candidate_score"]),
                    "current_uniformity": float(evaluation["current_uniformity"]),
                    "candidate_uniformity": float(evaluation["candidate_uniformity"]),
                    "current_objective": float(evaluation["current_objective"]),
                    "candidate_objective": float(evaluation["candidate_objective"]),
                    "objective_change": float(evaluation["objective_change"]),
                    "accepted": bool(evaluation["accepted"]),
                    "decision_reason": str(evaluation["decision_reason"])
                },
                "memory_history": {
                    str(action): [bool(value) for value in history]
                    for action, history in planner.action_history.items()
                },
                "safety_validated": True
            }
        })

        if no_improvement >= patience:

            print(
                "\nEarly stopping: no improvement "
                "during the patience limit."
            )

            break

    sim.container_state = np.flipud(best_state.copy())

    valid, message = safety.validate_candidate_state(
        best_state,
        initial_state
    )

    if not valid:
        raise RuntimeError(
            "Final state failed safety validation: " + message
        )

    final_counts = safety.get_ball_counts(best_state)

    best_metrics = evaluator.calculate_spatial_metrics(best_state)

    results = {
        "initial_score": initial_score,
        "best_score": best_score,
        "initial_objective": initial_objective,
        "best_objective": best_objective,
        "initial_uniformity": initial_metrics["spatial_uniformity"],
        "best_uniformity": best_metrics["spatial_uniformity"],
        "mixing_weight": planner.MIXING_WEIGHT,
        "uniformity_weight": planner.UNIFORMITY_WEIGHT,
        "accepted": accepted,
        "rejected": rejected,
        "attempts": attempts_used,
        "evaluations": sum(planner.action_counts.values()),
        "light_rows": light_rows,
        "normal_rows": normal_rows,
        "heavy_rows": heavy_rows,
        "total_rows": total_rows,
        "final_state": best_state.copy(),
        "action_counts": planner.action_counts.copy(),
        "action_improvements": planner.action_improvements.copy(),
        "selected_action_counts": planner.selected_action_counts.copy(),
        "action_history": {
            action: history.copy()
            for action, history in planner.action_history.items()
        },
        "round_diagnostics": round_diagnostics,
        "safety_validation": "passed",
        "initial_ball_counts": initial_counts,
        "final_ball_counts": final_counts
    }

    if memory_store is not None:

        memory_started = time.perf_counter()
        report_agent("Memory", "running", "Saving experiment results and updating lesson evidence.")

        run_id = memory_store.save_run(
            light_rows=light_rows,
            normal_rows=normal_rows,
            heavy_rows=heavy_rows,
            results=results,
            layout_id=layout_id
        )
        if update_memory:
            memory_store.record_lesson_uses(
                run_id, planner.used_lesson_ids
            )
            updated_lessons = memory_store.curate_lessons(
                light_rows, normal_rows, heavy_rows, layout_id=layout_id
            )
        else:
            updated_lessons = []
        results["memory"] = {
            "recalled_lessons": planner.recalled_lessons,
            "used_lesson_ids": sorted(planner.used_lesson_ids),
            "updated_lessons": updated_lessons
        }

        report_agent(
            "Memory", "completed",
            "Experiment results saved and lesson evidence updated.",
            (time.perf_counter() - memory_started) * 1000
        )
        print("\nMemory Agent: Experiment and lesson evidence saved.")

    print("\n========== ACTION STATISTICS ==========")

    for action in planner.actions:

        print(f"\nAction: {action} shake(s)")
        print("Evaluated:", planner.action_counts[action])
        print("Selected:", planner.selected_action_counts[action])
        print("Produced improvement:", planner.action_improvements[action])
        print("Recent outcomes:", planner.action_history[action])

    print("\n========== FINAL RESULTS ==========")

    print("Initial mixing score:", round(initial_score, 4))
    print("Best mixing score:", round(best_score, 4))
    print("Initial combined objective:", round(initial_objective, 4))
    print("Best combined objective:", round(best_objective, 4))
    print("Initial spatial uniformity:", round(initial_metrics["spatial_uniformity"], 4))
    print("Best spatial uniformity:", round(best_metrics["spatial_uniformity"], 4))
    print("Accepted rounds:", accepted)
    print("Rejected rounds:", rejected)
    print("Decision rounds:", attempts_used)
    print("Total simulation evaluations:", results["evaluations"])
    print("Safety validation: PASSED")
    print("Initial ball counts:", initial_counts)
    print("Final ball counts:", final_counts)
    print("===================================\n")

    report({
        "stage": "completed",
        "round": attempts_used,
        "message": "Multi-agent optimization completed.",
        "score": best_score,
        "state": best_state.copy(),
        "results": {
            key: value
            for key, value in results.items()
            if key not in (
                "final_state",
                "round_diagnostics",
                "action_history"
            )
        }
    })

    return results

# 7. INSTRUCTION AGENT

DEFAULT_SETTINGS = {
    "objective": "maximize_mixing",
    "light_rows": 4,
    "normal_rows": 3,
    "heavy_rows": 3,
    "max_attempts": 20,
    "patience": 5
}


def interpret_instruction(user_instruction: str) -> dict:

    if (
        not isinstance(user_instruction, str)
        or not user_instruction.strip()
    ):
        raise ValueError("Please enter a valid instruction.")

    prompt = f"""
You are the instruction agent for a ball-mixing simulation.

Extract the user's requested settings and return ONLY valid JSON.

Return these fields:
valid, objective, light_rows, normal_rows, heavy_rows,
max_attempts, patience, message.

Supported objective: maximize_mixing.

The objective combines 70% mixing score and 30% spatial
uniformity. If the user asks to maximize spatial uniformity,
explain that it is included in this combined objective.
Do not claim that a separate spatial-uniformity objective exists.

IMPORTANT:
The simulation uses rows. Each row creates 10 balls.

Users may describe their allocation using either "rows" or "balls".

For example:
"2 light balls, 7 normal balls, 1 heavy ball"
means:
light_rows=2, normal_rows=7, heavy_rows=1.

"2 light rows, 7 normal rows, 1 heavy row"
means exactly the same.

Interpret the three numbers as row allocations.
Do not multiply or divide them.

Each row value must be an integer from 0 to 10.
The total must be between 1 and 10.

If no allocation is specified, use:
light_rows=4, normal_rows=3, heavy_rows=3.

Other defaults:
max_attempts=20
patience=5

max_attempts must be an integer from 1 to 100.
patience must be an integer from 1 to 20.

Do not invent settings.
If the instruction is invalid, return valid=false and explain why.

User instruction:
{user_instruction}
"""

    from adk_system import (
        interpret_with_adk,
        local_instruction_fallback
    )

    try:
        if __import__("os").getenv("USE_GEMINI", "0").strip().lower() not in {"1", "true", "yes"}:
            raise RuntimeError("Gemini disabled; using local instruction agent.")
        raw = interpret_with_adk(prompt)
    except Exception as error:
        print("ADK Instruction Agent unavailable:", error)
        print("Using local instruction fallback.")
        raw = local_instruction_fallback(user_instruction)

    try:
        settings = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise ValueError(
            "The LLM returned invalid JSON. Please try again."
        )

    if (
        not isinstance(settings, dict)
        or settings.get("valid") is not True
    ):
        message = (
            settings.get("message", "Instruction is not valid.")
            if isinstance(settings, dict)
            else "Instruction is not valid."
        )
        raise ValueError(message)

    if settings.get("objective", "maximize_mixing") != "maximize_mixing":
        raise ValueError("Only maximize_mixing is supported.")

    validated = {
        "objective": "maximize_mixing"
    }

    limits = {
        "light_rows": (0, 10, 4),
        "normal_rows": (0, 10, 3),
        "heavy_rows": (0, 10, 3),
        "max_attempts": (1, 100, 20),
        "patience": (1, 20, 5)
    }

    for key, (minimum, maximum, default) in limits.items():

        value = settings.get(key, default)

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not minimum <= value <= maximum
        ):
            raise ValueError(
                f"{key} must be an integer from "
                f"{minimum} to {maximum}."
            )

        validated[key] = value

    total = (
        validated["light_rows"]
        + validated["normal_rows"]
        + validated["heavy_rows"]
    )

    if not 1 <= total <= 10:
        raise ValueError(
            "The total number of rows must be between 1 and 10."
        )

    validated["message"] = str(
        settings.get("message", "Instruction understood.")
    )

    return validated

# 8. SUMMARIZATION AGENT

class SummarizationAgent:

    def summarize(self, results):

        initial = float(results["initial_score"])
        best = float(results["best_score"])

        return {
            "initial_score": initial,
            "best_score": best,
            "score_change": best - initial,
            "initial_objective": results.get("initial_objective"),
            "best_objective": results.get("best_objective"),
            "initial_uniformity": results.get("initial_uniformity"),
            "best_uniformity": results.get("best_uniformity"),
            "accepted": results["accepted"],
            "rejected": results["rejected"],
            "attempts": results["attempts"],
            "evaluations": results["evaluations"],
            "safety_validation": results["safety_validation"],
            "ball_counts_preserved": (
                results["initial_ball_counts"]
                == results["final_ball_counts"]
            )
        }

# 9. STANDALONE EXECUTION

if __name__ == "__main__":

    run_multi_agent(
        light_rows=4,
        normal_rows=3,
        heavy_rows=3,
        max_attempts=20,
        patience=5
    )
