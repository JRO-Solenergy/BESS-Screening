import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import seaborn as sns

def get_billing_period(df, start_day = 26):
    df["billing_period"] = ((df.index - pd.Timedelta(days=start_day-1)).to_period("M")+1).to_timestamp()
    return df

def get_billing_period_load_factor(df, site_name):
    df_daily = df.groupby("billing_period")["demand"]
    daily_peak = df_daily.max()
    daily_average = df_daily.mean()
    daily_load_factor = (daily_average/daily_peak).reset_index()
    fig, ax = plt.subplots(nrows=2, ncols=1, sharex=True, figsize=(3.5, 4.5))
    ax[0].set_title(site_name)
    ax[0].scatter(daily_load_factor.billing_period, daily_load_factor.demand)
    ax[1].plot(df["demand"])
    ax[0].set_ylabel("Load Factor")
    ax[1].set_ylabel("Demand")
    plt.xticks(rotation=90)
    plt.savefig(f"plots_load_factor/{site_id}.png", bbox_inches="tight", dpi=200)
    plt.show()
    plt.close()


def get_daily_load_factor(df):
    df_daily = df.groupby(df.index.date)["demand"]
    daily_peak = df_daily.max()
    daily_average = df_daily.mean()
    daily_load_factor = daily_average/daily_peak
    plt.bar(daily_load_factor.index, daily_load_factor)
    plt.xticks(rotation=90)
    plt.ylabel("Daily Load Factor")
    plt.savefig(f"plots_load_factor/{site_id}.png", bbox_inches="tight", dpi=200)
    plt.close()

if __name__ == "__main__":
    site_names = pd.read_csv("site_names.csv")
    for site_id, name in site_names.itertuples(index=False):
        df = pd.read_csv(f"clean_data/{site_id}.csv", parse_dates=["Datetime"], index_col=0)
        # days_to_drop = pd.to_datetime(["2026-04-02", "2026-04-03"])
        df_good_days = df.rolling(window=3).mean()
        # plt.plot(df_good_days)
        # plt.show()
        df_good_days = get_billing_period(df_good_days)
        get_billing_period_load_factor(df_good_days, name)