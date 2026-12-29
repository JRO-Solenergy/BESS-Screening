import pandas as pd
import matplotlib.pyplot as plt

if __name__ == '__main__':
    sites = pd.read_csv("consumption_sites.csv")
    for site_id, name, project_name in zip(sites.SiteId, sites.Name, sites.project_name):
        if site_id<=2:
            continue
        df = pd.read_csv(f"demand_data/{site_id}.csv", parse_dates=["Datetime"])
        if df.empty:
            print(f"skipping site {site_id}: no data")
            continue
        df["Datetime"] = df["Datetime"].dt.floor("5min")
        df = df.pivot_table(index="Datetime", columns="meter_id", values="kw_tot", aggfunc="mean").sum(axis=1)
        plt.title(f"site {name}, {project_name}")
        plt.plot(df)
        plt.show()