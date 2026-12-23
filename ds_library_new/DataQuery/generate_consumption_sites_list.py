import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

def get_csv(filename):
    return [int(file.stem) for file in Path(filename).glob("*.csv")]

if __name__ == "__main__":
    demand_list = get_csv("demand_data")
    generation_list = get_csv("generation_data")
    sites = pd.read_csv("sites.csv")
    df = sites[(sites["SiteId"].isin(demand_list)) & (sites["Table_Type"] == "consumption")][["SiteId", "Name", "TableName", "project_name"]]
    df.to_csv("consumption_sites.csv", index=False)
