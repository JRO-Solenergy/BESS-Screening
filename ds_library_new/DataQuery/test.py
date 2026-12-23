import pandas as pd
import matplotlib.pyplot as plt

if __name__ == '__main__':
    df = pd.read_csv("7.csv")
    plt.plot(df["pcs_size"], df["min"])
    plt.plot(df["pcs_size"], df["max"])
    plt.show()