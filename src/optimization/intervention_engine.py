import os
import pandas as pd
import numpy as np

CLUSTERS = "data/model_outputs/clusters_v7.csv"
CCH = "data/model_outputs/optimal_cch_sites_v7.csv"
UAV = "data/model_outputs/uav_reachability_v7.csv"

OUT = "data/model_outputs/intervention_recommendations_v7.csv"

def run():
    for f in [CLUSTERS, CCH, UAV]:
        if not os.path.exists(f):
            raise FileNotFoundError(f)

    df = pd.read_csv(CLUSTERS)

    cch = pd.read_csv(CCH)[["cluster_id"]].copy()
    cch["has_cch"] = 1

    uav = pd.read_csv(UAV)[["cluster_id", "uav_reachable"]].copy()

    df = df.merge(cch, on="cluster_id", how="left")
    df = df.merge(uav, on="cluster_id", how="left")

    df["has_cch"] = df["has_cch"].fillna(0)
    df["uav_reachable"] = df["uav_reachable"].fillna(0)

    conditions = [
        (df["has_cch"] == 1) & (df["uav_reachable"] == 1),
        (df["has_cch"] == 1),
        (df["uav_reachable"] == 1) & (df["avg_remoteness"] > 0.5),
    ]

    choices = [
        "Combined",
        "CCH",
        "UAV"
    ]

    df["recommended_intervention"] = np.select(
        conditions, choices, default="Baseline"
    )

    df["priority_score"] = (
        df["demand"] * 0.4 +
        df["avg_remoteness"] * 40 +
        df["avg_outage_risk"] * 35
    )

    df = df.sort_values("priority_score", ascending=False)

    df.to_csv(OUT, index=False)

    print({
        "module": "intervention_engine",
        "clusters": len(df),
        "output": OUT
    })

if __name__ == "__main__":
    run()
