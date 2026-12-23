import pandas as pd
import matplotlib.pyplot as plt

def main():
    df = pd.read_csv("clean_data/54.csv", parse_dates=True, index_col=0)
    df = df.loc["2026-10-20":"2026-10-22"]
    df["copy"] = df["demand"]
    max = df["demand"].max()-500
    df["copy"] = df["copy"].clip(upper=max)
    df["daily_peak"] = df.groupby(df.index.date)["demand"].transform("max")-500
    df["daily_copy"] = df["demand"].clip(upper=df["daily_peak"])
    plt.plot(df["demand"])
    plt.plot(df["copy"])
    plt.fill_between(df.index, df["demand"], df["copy"], color="C0", alpha=0.5)
    plt.axhline(y=max, color="C0", linestyle="--")
    plt.xticks(rotation=90)
    plt.savefig(f"sample_peak.png", bbox_inches="tight", dpi=200)
    plt.close()
    plt.plot(df["demand"])
    plt.plot(df["daily_copy"])
    plt.fill_between(df.index, df["demand"], df["daily_copy"], color="C0", alpha=0.5)
    plt.plot(df["daily_peak"], color="C0", linestyle="--")
    plt.xticks(rotation=90)
    plt.savefig(f"sample_peak_daily.png", bbox_inches="tight", dpi=200)
    plt.close()

if __name__ == "__main__":
    main()