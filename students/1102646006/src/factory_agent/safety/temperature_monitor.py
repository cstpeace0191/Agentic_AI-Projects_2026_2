
import math


NORMAL = "NORMAL"
ANOMALY = "ANOMALY"
UNKNOWN = "UNKNOWN"

# Provisional statistical baseline from the available FD001 test dataset.
# These are NOT validated industrial safety limits.
SENSOR_BASELINES = {
    "LPC outlet temperature (°R)": {
        "mean": 642.475,
        "std": 0.401
    },
    "HPC outlet temperature (°R)": {
        "mean": 1588.099,
        "std": 5.003
    },
    "LPT outlet temperature (°R)": {
        "mean": 1404.735,
        "std": 6.688
    }
}


def check_temperature(engine_data: dict, threshold: float = 3.0) -> dict:
    """
    Detect statistically unusual temperature readings.

    A reading is flagged when its absolute z-score exceeds
    the selected threshold.

    This is exploratory anomaly detection, NOT a certified
    overheating or industrial safety assessment.
    """

    if not isinstance(engine_data, dict):
        return {
            "status": UNKNOWN,
            "reason": "Invalid engine data format."
        }

    if "error" in engine_data:
        return {
            "status": UNKNOWN,
            "reason": str(engine_data["error"])
        }

    if threshold <= 0:
        return {
            "status": UNKNOWN,
            "reason": "Threshold must be greater than zero."
        }

    results = {}
    anomalies = []

    for sensor, baseline in SENSOR_BASELINES.items():

        value = engine_data.get(sensor)

        if value is None:
            return {
                "status": UNKNOWN,
                "reason": f"Missing sensor reading: {sensor}"
            }

        try:
            value = float(value)
        except (TypeError, ValueError):
            return {
                "status": UNKNOWN,
                "reason": f"Invalid sensor reading: {sensor}"
            }

        if not math.isfinite(value):
            return {
                "status": UNKNOWN,
                "reason": f"Non-finite sensor reading: {sensor}"
            }

        mean = baseline["mean"]
        std = baseline["std"]

        if std <= 0:
            return {
                "status": UNKNOWN,
                "reason": f"Invalid baseline standard deviation: {sensor}"
            }

        z_score = (value - mean) / std

        sensor_status = (
            ANOMALY if abs(z_score) > threshold else NORMAL
        )

        results[sensor] = {
            "reading": round(value, 3),
            "baseline_mean": mean,
            "baseline_std": std,
            "z_score": round(z_score, 3),
            "status": sensor_status
        }

        if sensor_status == ANOMALY:
            anomalies.append(sensor)

    overall_status = ANOMALY if anomalies else NORMAL

    return {
        "status": overall_status,
        "method": "Statistical z-score",
        "threshold": threshold,
        "anomalies": anomalies,
        "sensor_results": results,
        "warning": (
            "Statistical anomalies are not confirmed overheating "
            "or proof of unsafe engine conditions. Baselines require "
            "validation before operational safety use."
        )
    }
