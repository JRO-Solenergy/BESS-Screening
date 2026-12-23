import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

def get_billing_period(df, start_day = 26):
    df["billing_period"] = ((df.index - pd.Timedelta(days=start_day-1)).to_period("M")+1).to_timestamp()
    return df

def get_billing_period_load_factor(df):
    df_daily = df.groupby("billing_period")["demand"]
    daily_peak = df_daily.max()
    daily_average = df_daily.mean()
    daily_load_factor = daily_average/daily_peak
    plt.scatter(daily_load_factor.index, daily_load_factor)
    plt.xticks(rotation=90)
    plt.ylabel("Billing Period Load Factor")
    plt.show()


def get_billing_peak(df):
    df_monthly = df.groupby("billing_period")["demand"]
    df["billing_peak"] = df_monthly.transform("max")
    return df

def get_daily_peak(df):
    df_daily = df.groupby(df.index.date)["demand"]
    df["daily_peak"] = df_daily.transform("max")
    return df

def get_perfect_peak_shaved_energy(df, pcs_size, dt=5/60):
    peak_kw = (df["demand"]-df["billing_peak"] + pcs_size).clip(lower=0)
    return peak_kw.groupby(peak_kw.index.date).sum()*dt

def get_daily_peak_shaved_energy(df, pcs_size, dt=5/60):
    peak_kw = (df["demand"]-df["daily_peak"] + pcs_size).clip(lower=0)
    return peak_kw.groupby(peak_kw.index.date).sum()*dt

def main():
    site_names = pd.read_csv("site_names.csv")
    for site_id, site_name in site_names.itertuples(index=False):
        df = pd.read_csv(f"clean_data/{site_id}.csv", parse_dates=True, index_col=0)
        df = get_billing_period(df)
        df = get_billing_peak(df)
        df = get_daily_peak(df)
        frames = []
        for pcs_size in range(20, 200, 20):
            frames.append(pd.DataFrame({
                "perfect_energy": get_perfect_peak_shaved_energy(df, pcs_size),
                "daily_energy": get_daily_peak_shaved_energy(df, pcs_size),
                "pcs_size":pcs_size
            }))
        daily = pd.concat(frames)
        bounds = daily.groupby("pcs_size")[["perfect_energy", "daily_energy"]].max()
        plt.figure(figsize=(3.5, 2.5))
        plt.plot(bounds.index, bounds.perfect_energy, c="C0",marker="o", markersize=3)
        plt.plot(bounds.index, bounds.daily_energy, c="C0",marker="o", markersize=3)
        plt.fill_between(bounds.index, bounds.perfect_energy, bounds.daily_energy, color="C0", alpha=0.3)
        plt.title(site_name)
        plt.xlabel("Peak Shave Amount (kw)")
        plt.ylabel("Energy (kw)")
        plt.savefig(f"plots/{site_id}.png", bbox_inches="tight", dpi=200)
        plt.close()
if __name__ == "__main__":
    main()