
from factory_agent.tools.get_data import get_engine_data_json
from factory_agent.safety.safety_monitor import evaluate_temperature_safety


def check_engine_temperature(engine_id: int) -> dict:
    """
    Retrieve engine sensor readings and evaluate
    statistical temperature anomalies.

    An anomaly generates an inspection recommendation.
    It does not automatically stop the engine.
    """

    if engine_id is None:
        return {
            "decision": "CLARIFICATION_REQUIRED",
            "reason": "Engine ID is required."
        }

    try:
        engine_data = get_engine_data_json(engine_id)

        if not isinstance(engine_data, dict):
            return {
                "decision": "UNKNOWN",
                "reason": "Could not retrieve valid engine sensor data."
            }

        if "error" in engine_data:
            return {
                "decision": "UNKNOWN",
                "reason": str(engine_data["error"])
            }

        result = evaluate_temperature_safety(engine_data)

        return {
            "engine_id": engine_id,
            "decision": result["decision"],
            "reason": result["reason"],
            "temperature_analysis": result["temperature_analysis"]
        }

    except Exception as error:
        return {
            "engine_id": engine_id,
            "decision": "UNKNOWN",
            "reason": f"Temperature analysis failed: {str(error)}"
        }
