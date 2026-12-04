
import pandas as pd
import os

# Get the factory_agent folder path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Load RUL dataset
file_path = os.path.join(BASE_DIR, "data", "RUL_FD001.txt")

df = pd.read_csv(
    file_path,
    names=['RUL'],
    engine='python'
)

df.index += 1


def predict_engine_rul(engine_id: int) -> int:
    """Get the prediction of the remaining useful life (RUL - cycles of the engine until failure).

    Args:
        engine_id (int): The ID of the engine to get RUL.

    Returns:
        An integer with the number of remaining cycles until failure.
    """

    return int(df.loc[engine_id, 'RUL'])
