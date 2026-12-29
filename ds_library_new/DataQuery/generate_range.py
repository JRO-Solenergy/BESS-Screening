from calendar import month

import pandas as pd
from generate_consumption_sites_list import get_csv
import matplotlib.pyplot as plt

def get_excess_energy(df, peak_column, pcs_size):
    dt = 5/60
    return (df["demand"] - (df[peak_column] - pcs_size).clip(lower=0)).clip(lower=0).groupby(df.index.date).sum() * dt

def get_bess_sizes(df, pcs_size):
    df = df.pivot(index="Datetime", columns="meter_id", values="kw_tot")
    df["demand"] = df.sum(axis=1, min_count=1).clip(lower=0).rolling(3).mean()
    df["billing_period"] = (df.index - pd.Timedelta(days=25)).to_period("M")
    df["billing_period_peak"] = df.groupby("billing_period")["demand"].transform("max")
    df["billing_period_mean"] = df.groupby("billing_period")["demand"].transform("mean")
    df["load_factor"] = df["billing_period_mean"]/df["billing_period_peak"].where(df["billing_period_peak"]>0)
    df["daily_peak"] = df.groupby(df.index.date)["demand"].transform("max")
    charge_capacity = get_excess_energy(df, "billing_period_peak", pcs_size).max()
    charge_capacity_daily = get_excess_energy(df, "daily_peak", pcs_size).max()
    lower = max(charge_capacity, pcs_size * 2)
    upper = max(min(charge_capacity_daily, 5000), lower)
    return lower, upper

import numpy as np

if __name__ == '__main__':
    sites = pd.read_csv("consumption_sites.csv")
    for site_id in sites.SiteId:
        if site_id<=2:
            continue
        df = pd.read_csv(f"demand_data/{site_id}.csv", parse_dates=["Datetime"])
        if df["Datetime"].nunique() < 288 * 7:  # less than ~1 week of 5-min data
            print(f"skipping site {site_id}: {len(df)} rows")
            continue
        resolution = 105
        pcs_sizes = np.arange(resolution, 600, resolution)
        output_dict = {
            "pcs_size": [],
            "min": [],
            "max": []
        }
        for pcs_size in pcs_sizes:
            min_value, max_value = get_bess_sizes(df, pcs_size)
            output_dict["pcs_size"].append(pcs_size)
            output_dict["min"].append(min_value)
            output_dict["max"].append(max_value)
        pd.DataFrame(output_dict).to_csv(f"parameters/{site_id}.csv", index=False)