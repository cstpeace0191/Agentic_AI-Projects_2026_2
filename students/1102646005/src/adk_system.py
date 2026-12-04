
import time
import asyncio
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env", override=True)

APP_NAME = "mixing_optimization"
USER_ID = "mixing_user"
DEFAULT_MODEL = "gemini-3.1-flash-lite"

GEMINI_QUOTA_EXHAUSTED = False


def get_model_name():
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip()


def extract_json(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("ADK returned an empty response.")

    text = text.strip()

    try:
        result = json.loads(text)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    fenced_match = re.search(
        r"```(?:json)?\s*(\{.*?\})\s*```",
        text,
        re.DOTALL | re.IGNORECASE
    )

    if fenced_match:
        result = json.loads(fenced_match.group(1))
        if isinstance(result, dict):
            return result

    start = text.find("{")

    if start == -1:
        raise ValueError("No JSON object found in ADK response.")

    decoder = json.JSONDecoder()
    result, _ = decoder.raw_decode(text[start:])

    if not isinstance(result, dict):
        raise ValueError("ADK response must contain a JSON object.")

    return result


async def run_agent(agent, prompt):
    from google.adk.runners import Runner
    from google.adk.sessions import DatabaseSessionService
    from google.genai import types

    database_path = Path(
        os.getenv("ADK_SESSION_DB", "data/adk_sessions.db")
    )

    database_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    database_url = (
        "sqlite+aiosqlite:///"
        + str(database_path.resolve())
    )

    session_id = f"{agent.name}_{time.time_ns()}"

    session_service = DatabaseSessionService(
        db_url=database_url
    )

    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service
    )

    try:
        session = await session_service.get_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            session_id=session_id
        )

        if session is None:
            session = await session_service.create_session(
                app_name=APP_NAME,
                user_id=USER_ID,
                session_id=session_id
            )

        message = types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=prompt)
            ]
        )

        all_response_parts = []
        final_response_parts = []

        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=session.id,
            new_message=message
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        all_response_parts.append(part.text)

                        if event.is_final_response():
                            final_response_parts.append(part.text)

        response_parts = (
            final_response_parts
            if final_response_parts
            else all_response_parts
        )

        if not response_parts:
            raise RuntimeError("ADK returned an empty response.")

        return "\n".join(response_parts)

    finally:
        close_method = getattr(session_service, "close", None)

        if close_method is not None:
            result = close_method()

            if asyncio.iscoroutine(result):
                await result


def run_agent_sync(agent, prompt):
    global GEMINI_QUOTA_EXHAUSTED

    if GEMINI_QUOTA_EXHAUSTED:
        raise RuntimeError(
            "Gemini quota previously exhausted. Using local fallback."
        )

    try:
        asyncio.get_running_loop()

    except RuntimeError:
        for attempt in range(2):
            try:
                return asyncio.run(
                    asyncio.wait_for(
                        run_agent(agent, prompt),
                        timeout=45
                    )
                )

            except TimeoutError as error:
                print(
                    "Gemini request timed out after 45 seconds."
                )
                raise RuntimeError(
                    "Gemini response timeout. Using local fallback."
                ) from error

            except Exception as error:
                error_text = str(error).upper()

                if "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:
                    GEMINI_QUOTA_EXHAUSTED = True
                    print("Gemini quota exhausted. Disabling further Gemini requests.")
                    raise RuntimeError(
                        "Gemini quota exhausted. Using local fallback."
                    ) from error

                temporary_error = (
                    "503" in error_text
                    or "UNAVAILABLE" in error_text
                )

                if temporary_error and attempt == 0:
                    print("Gemini temporarily unavailable. Retrying once...")
                    time.sleep(3)
                    continue

                print(
                    f"ADK unavailable: "
                    f"{type(error).__name__}: {error}"
                )
                raise

    raise RuntimeError(
        "Cannot start ADK inside an active event loop."
    )


def interpret_with_adk(prompt):
    from google.adk.agents import Agent

    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError(
            "GOOGLE_API_KEY is missing from the environment."
        )

    agent = Agent(
        name="instruction_agent",
        model=get_model_name(),
        description=(
            "Understands ball mixing simulation instructions."
        ),
        instruction=(
            "You are the Instruction Agent in an industrial "
            "digital twin simulation. Extract the requested "
            "simulation settings from the user's instruction. "
            "Return only one valid JSON object. Do not use "
            "markdown or add explanations outside the JSON."
        )
    )

    response = run_agent_sync(agent, prompt)
    settings = extract_json(response)

    return json.dumps(settings, ensure_ascii=False)


def local_instruction_fallback(user_instruction):
    text = user_instruction.lower()

    settings = {
        "valid": True,
        "objective": "maximize_mixing",
        "light_rows": 4,
        "normal_rows": 3,
        "heavy_rows": 3,
        "max_attempts": 20,
        "patience": 5,
        "message": "Settings extracted using local fallback."
    }

    patterns = {
        "light_rows": (
            r"\b(\d+)\s*(?:light|lightweight)"
            r"\s*(?:balls?|rows?)?\b"
        ),
        "normal_rows": (
            r"\b(\d+)\s*(?:normal|medium)"
            r"\s*(?:balls?|rows?)?\b"
        ),
        "heavy_rows": (
            r"\b(\d+)\s*(?:heavy|heavier)"
            r"\s*(?:balls?|rows?)?\b"
        )
    }

    found_allocation = False

    for key, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            settings[key] = int(match.group(1))
            found_allocation = True

    match = re.search(
        r"(?:(?:no\s+more\s+than|at\s+most|up\s+to)\s+(\d+)\s+(?:optimization\s+)?attempts?|(?:maximum|max)\s*(?:of\s*)?(\d+)\s*(?:optimization\s+)?attempts?|(\d+)\s*(?:maximum|max)\s*attempts?|(?:max(?:imum)?\s*)?attempts?\s*[:=]?\s*(\d+)|(?:use|run|perform)\s+(\d+)\s+(?:optimization\s+)?attempts?)",
        text,
        re.IGNORECASE
    )

    if match:
        settings["max_attempts"] = int(next(g for g in match.groups() if g is not None))

    match = re.search(
        r"patience\s*(?:of\s*)?[:=]?\s*(\d+)",
        text,
        re.IGNORECASE
    )

    if match:
        settings["patience"] = int(match.group(1))

    total = (
        settings["light_rows"]
        + settings["normal_rows"]
        + settings["heavy_rows"]
    )

    if (
        not 1 <= total <= 10
        or any(
            not 0 <= settings[key] <= 10
            for key in patterns
        )
        or not 1 <= settings["max_attempts"] <= 100
        or not 1 <= settings["patience"] <= 20
    ):
        settings["valid"] = False
        settings["message"] = (
            "The requested settings are outside the allowed limits."
        )

    elif found_allocation:
        settings["message"] = (
            "Simulation settings extracted locally."
        )

    return json.dumps(settings, ensure_ascii=False)


def choose_action_with_adk(
    candidates,
    observation,
    action_history,
    current_objective,
    lessons=None,
    similar_experiences=None
):
    from google.adk.agents import Agent

    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError(
            "GOOGLE_API_KEY is missing from the environment."
        )

    if not candidates:
        return (
            "STOP",
            "No candidate actions are available.",
            []
        )

    candidate_data = [
        {
            "action": int(item["action"]),
            "mixing_score": round(
                float(item["score"]), 5
            ),
            "spatial_uniformity": round(
                float(item["spatial_uniformity"]), 5
            ),
            "regional_cv": round(
                float(item["regional_cv"]), 5
            ),
            "combined_objective": round(
                float(item["objective_score"]), 5
            )
        }
        for item in candidates
    ]

    improving_candidates = [
        item
        for item in candidate_data
        if item["combined_objective"] > current_objective
    ]

    if not improving_candidates:
        return (
            "STOP",
            "No candidate improves the current objective.",
            []
        )

    available_lesson_ids = [
        str(lesson["lesson_id"])
        for lesson in (lessons or [])
        if lesson.get("lesson_id") is not None
    ]

    context = {
        "current_mixing_score": observation.get(
            "mixing_score"
        ),
        "current_spatial_uniformity": observation.get(
            "spatial_uniformity"
        ),
        "current_regional_distribution_cv": observation.get(
            "regional_distribution_cv"
        ),
        "poorly_mixed_regions": observation.get(
            "poorly_mixed_regions", []
        ),
        "previous_action_outcomes": action_history[-5:] if isinstance(action_history, list) else action_history,
        "current_combined_objective": round(
            float(current_objective), 5
        ),
        "candidate_results": candidate_data,
        "evidence_based_lessons": (lessons or [])[:3],
        "similar_past_experiments": [
            {
                "run_id": item.get("run_id"),
                "ball_counts": item.get("ball_counts"),
                "initial_score": item.get("initial_score"),
                "best_score": item.get("best_score"),
                "accepted": item.get("accepted"),
                "rejected": item.get("rejected"),
                "attempts": item.get("attempts"),
                "initial_regional_cv": item.get("initial_regional_cv"),
                "final_regional_cv": item.get("final_regional_cv"),
                "initial_spatial_uniformity": item.get("initial_spatial_uniformity"),
                "final_spatial_uniformity": item.get("final_spatial_uniformity"),
                "similarity_distance": item.get("similarity_distance"),
                "previous_actions": [
                    {
                        key: step.get(key)
                        for key in (
                            "selected_action", "result",
                            "objective_before", "objective_after",
                            "score_before", "score_after"
                        )
                        if key in step
                    }
                    for step in (
                        item.get("previous_results", {}).get(
                            "round_diagnostics", []
                        )[:3]
                    )
                    if isinstance(step, dict)
                ]
            }
            for item in (similar_experiences or [])[:2]
        ]
    }

    prompt = f"""
You are planning the next action for a ball-mixing digital twin.

Your task is to choose one available action based on the measured
simulation results and evidence from previous experiments.

The combined objective is:

70% mixing score + 30% spatial uniformity.

Rules:

1. Choose only an action listed in candidate_results.
2. Choose an action only if its combined_objective is strictly
   greater than current_combined_objective.
3. If no action improves the objective, return STOP.
4. Consider regional variation and poorly mixed regions.
5. Consider previous action outcomes.
6. Consider evidence_based_lessons when available.
7. Consider similar_past_experiments when available.
8. Give more attention to similar experiments with higher final scores
   and successful accepted actions.
9. Use their previous actions and results to guide planning, but
   evaluate every proposed action using current candidate results.
10. Do not blindly copy a previous experiment's strategy.
11. Never invent statistics or candidate results.
12. Include only lesson IDs that you actually used when reasoning.
11. Never invent lesson IDs. If no lesson influenced your decision,
    return an empty list.

Return only valid JSON in this format:

{{"action": 2, "reason": "Short explanation",
"referenced_lesson_ids": ["lesson_id"]}}

Or:

{{"action": "STOP", "reason": "Short explanation",
"referenced_lesson_ids": []}}

Available lesson IDs:

{json.dumps(available_lesson_ids, ensure_ascii=False)}

Simulation information:

{json.dumps(context, separators=(",", ":"), ensure_ascii=False)}
"""

    agent = Agent(
        name="planning_agent",
        model=get_model_name(),
        description=(
            "Selects actions for the ball mixing optimizer."
        ),
        instruction=(
            "You are the Planning Agent. Analyze simulation "
            "observations, candidate evaluations, experiment "
            "history, and evidence-based lessons. Select only "
            "an available action that improves the current "
            "combined objective. Otherwise return STOP. "
            "Return only valid JSON with action, reason, "
            "and referenced_lesson_ids."
        )
    )

    response = run_agent_sync(agent, prompt)
    decision = extract_json(response)

    action = decision.get("action")
    reason = str(
        decision.get(
            "reason",
            "ADK selected the candidate."
        )
    )

    reported_lesson_ids = decision.get(
        "referenced_lesson_ids", []
    )

    if not isinstance(reported_lesson_ids, list):
        reported_lesson_ids = []

    validated_lesson_ids = [
        str(lesson_id)
        for lesson_id in reported_lesson_ids
        if str(lesson_id) in available_lesson_ids
    ]

    if isinstance(action, str) and action.upper() == "STOP":
        return (
            "STOP",
            reason,
            validated_lesson_ids
        )

    if isinstance(action, bool) or not isinstance(action, int):
        raise ValueError(
            "Planning Agent returned an invalid action."
        )

    available_actions = [
        int(item["action"])
        for item in candidates
    ]

    if action not in available_actions:
        raise ValueError(
            "Planning Agent selected an unavailable action."
        )

    selected_candidate = next(
        item
        for item in candidate_data
        if item["action"] == action
    )

    if (
        selected_candidate["combined_objective"]
        <= current_objective
    ):
        raise ValueError(
            "Planning Agent selected an action that does "
            "not improve the current objective."
        )

    return action, reason, validated_lesson_ids
