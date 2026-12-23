import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
"""
(29)Aguila - remove huge data jumps - no generation yet
Regulus - remove jumps
Fresh Foods - 7-15-2026
Lima - 1-17-2026
Trinoma - 6-25-2025
(56)Feedmill - 10-24-2025 - no generation yet
Alabang - 10-2-2025
(61)Engkanto - 2-10-2026
"""
def clean_data(df):
    df["Datetime"] = pd.to_datetime(df["Datetime"]).dt.floor("5min")
    return df.pivot_table(index="Datetime", columns="meter_id", values="kw_tot", aggfunc="mean").sum(axis=1)
"""
Aguila - 500
Regulus - 500
Feedmill - 2200
"""
site_start = {
    29: "2023-02-21",
    30:"2022-04-07",
    36:"2026-07-15",
    37:"2026-02-01",
    54:"2025-06-25",
    56:"2025-09-12",
    58:"2025-10-02",
    61:"2025-12-02"
}

if __name__ == "__main__":
    sites = pd.read_csv("site_names.csv")
    for site_id, name in sites.itertuples(index=False):
        df = pd.read_csv(f"demand_data/{site_id}.csv")
        df = clean_data(df)
        df = df.rename("demand")
        if site_id in [29, 56]:
            generation_df = pd.read_csv(f"generation_data/{site_id}.csv")
            generation_df = clean_data(generation_df)
            df = pd.concat([df, generation_df.rename("generation")], axis=1, join="inner")
            df = df.demand-df.generation
            df = df.rename("demand")
        df[df>5000] = np.nan
        df = df.loc[site_start[site_id]:]
        df.to_csv(f"clean_data/{site_id}.csv")
        # plt.title(name)
        # plt.plot(df)
        # plt.xticks(rotation=90)
        # plt.ylabel("Demand (kW)")
        # plt.show()