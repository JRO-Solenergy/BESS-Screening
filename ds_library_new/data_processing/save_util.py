import pandas as pd
from datetime import datetime
from pathlib import Path
from sqlalchemy import select, and_

def save_df(df: pd.DataFrame, df_name: str, folder: Path = None):
    if folder is None:
        folder = Path.cwd() / "saved_data"

    folder.mkdir(parents=True, exist_ok=True)
    df.to_csv(folder / f"{df_name}.csv", index=False)

def load_csv(df_name: str, folder: Path = None):
    if folder is None:
        folder = Path.cwd() / "saved_data"
    return pd.read_csv(folder / f"{df_name}.csv")