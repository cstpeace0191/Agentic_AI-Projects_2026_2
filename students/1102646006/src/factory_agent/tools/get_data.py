
import pandas as pd
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

file_path = os.path.join(BASE_DIR, "data", "test_FD001.txt")

columns = [
    'engine', 'cycle', 'mach', 'altitude', 'temperature',
    'Fan inlet temperature (°R)',
    'LPC outlet temperature (°R)',
    'HPC outlet temperature (°R)',
    'LPT outlet temperature (°R)',
    'Fan inlet pressure (psia)',
    'bypass-duct pressure (psia)',
    'HPC outlet pressure (psia)',
    'Physical fan speed (rpm)',
    'Physical core speed (rpm)',
    'Engine pressure ratio (P50/P2)',
    'HPC outlet Static pressure (psia)',
    'Ratio of fuel flow to Ps30 (pps/psia)',
    'Corrected fan speed (rpm)',
    'Corrected core speed (rpm)',
    'Bypass Ratio',
    'Burner fuel-air ratio',
    'Bleed Enthalpy',
    'Required fan speed (rpm)',
    'Required fan conversion speed (rpm)',
    'High-pressure turbines Cool air flow (lbm/s)',
    'Low-pressure turbines Cool air flow (lbm/s)'
]

df = pd.read_csv(
    file_path,
    sep=r"\s+",
    names=columns,
    index_col=['engine', 'cycle'],
    engine='python'
)


def get_engine_data_json(engine_id: int) -> dict:
    """Return the latest sensor readings for a given engine."""

    try:
        engine_data = df.loc[engine_id]
        last_cycle_data = engine_data.tail(1)

        last_cycle_data.index = pd.MultiIndex.from_tuples(
            [(engine_id, last_cycle_data.index[0])],
            names=['engine', 'cycle']
        )

        return last_cycle_data.reset_index().to_dict('records')[0]

    except KeyError:
        return {"error": f"Engine {engine_id} not found."}
