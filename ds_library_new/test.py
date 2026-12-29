import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

BESS_RESOLUTION = 261

def ceil_to_resolution(value):
    return np.ceil(value / BESS_RESOLUTION) * BESS_RESOLUTION

if __name__ == '__main__':
    df = pd.read_csv("DataQuery/demand_data/54.csv")
    sizes = pd.read_csv("DataQuery/parameters/54.csv")
    for pcs_size, bess_min, bess_max in zip(sizes["pcs_size"], sizes["min"], sizes["max"]):
        bess_sizes = np.arange(
            ceil_to_resolution(bess_min),
            ceil_to_resolution(bess_max) + BESS_RESOLUTION,
            BESS_RESOLUTION
        )
        for bess_size in bess_sizes:
            print(pcs_size, bess_size)
