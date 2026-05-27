import os
import pandas as pd

INPUT = "data/model_outputs/clusters_v7.csv"
OUT = "data/model_outputs/optimal_cch_sites_v7.csv"

MAX_HUBS = 6

def run():
    if not os.path.exists(INPUT):
        raise FileNotFoundError(INPUT)

    df = pd.read_csv(INPUT)

    # Opening cost (lower if agrovet exists)
    df["open_cost"] = 100
    df.loc[df["agrovet_present"] == 1, "open_cost"] = 60

    # Benefit score
    df["benefit"] = (
        df["demand"] * 0.5 +
        df["avg_remoteness"] * 40 +
        df["avg_outage_risk"] * 35 +
        df["agrovet_present"] * 60
    )

    # Benefit per cost
    df["score"] = df["benefit"] / df["open_cost"]

    selected = df.sort_values("score", ascending=False).head(MAX_HUBS).copy()
    selected["selected_cch"] = 1

    selected.to_csv(OUT, index=False)

    print({
        "module": "cch_milp_proxy",
        "candidate_clusters": len(df),
        "selected_hubs": len(selected),
        "output": OUT
    })

if __name__ == "__main__":
    run()
