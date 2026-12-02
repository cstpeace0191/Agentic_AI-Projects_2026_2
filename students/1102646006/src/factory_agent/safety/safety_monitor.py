
from factory_agent.safety.safety_rules import (
    LOW_RISK_ACTIONS,
    HIGH_RISK_ACTIONS,
    APPROVAL_REQUIRED_ACTIONS,
    ALLOW,
    BLOCK,
    APPROVAL_REQUIRED,
    CLARIFICATION_REQUIRED,
)

from factory_agent.safety.temperature_monitor import (
    check_temperature,
    NORMAL,
    ANOMALY,
    UNKNOWN,
)


def evaluate_action(
    action_name,
    engine_id=None,
    parameters=None,
    human_approved=False
):
    """
    Evaluate an industrial action before execution.

    Existing action approval rules are preserved.
    """

    parameters = parameters or {}

    if engine_id is None:
        engine_id = parameters.get("engine_id")

    if engine_id is None:
        return {
            "decision": CLARIFICATION_REQUIRED,
            "reason": "Engine ID is missing. Please specify the target engine."
        }

    # Allow known low-risk, read-only actions
    if action_name in LOW_RISK_ACTIONS:
        return {
            "decision": ALLOW,
            "reason": "This is a recognized read-only action."
        }

    # Actions requiring human approval
    if action_name in APPROVAL_REQUIRED_ACTIONS:
        if not human_approved:
            return {
                "decision": APPROVAL_REQUIRED,
                "reason": (
                    "Stopping an engine is a high-risk action. "
                    "Explicit human approval is required."
                )
            }

        return {
            "decision": ALLOW,
            "reason": "Human approval was provided for this high-risk action."
        }

    # Block other recognized high-risk actions
    if action_name in HIGH_RISK_ACTIONS:
        return {
            "decision": BLOCK,
            "reason": "This high-risk action is not permitted by the current rules."
        }

    # Unknown actions are blocked
    return {
        "decision": BLOCK,
        "reason": f"Unknown action: {action_name}. It is not in the safety rules."
    }


def evaluate_temperature_safety(engine_data):
    """
    Evaluate engine temperature readings.

    A statistical anomaly triggers an inspection recommendation.
    It does NOT automatically stop the engine.
    """

    result = check_temperature(engine_data)

    if result["status"] == ANOMALY:
        return {
            "decision": "INSPECTION_REQUIRED",
            "reason": (
                "Unusual temperature readings detected. "
                "Recommend engine inspection and further investigation."
            ),
            "temperature_analysis": result
        }

    if result["status"] == NORMAL:
        return {
            "decision": ALLOW,
            "reason": "No statistical temperature anomaly detected.",
            "temperature_analysis": result
        }

    return {
        "decision": UNKNOWN,
        "reason": (
            "Temperature condition could not be evaluated. "
            "Check sensor data before making a decision."
        ),
        "temperature_analysis": result
    }
