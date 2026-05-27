import os
import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

INPUT_FILE = "data/live_monitoring/farms_live.csv"
OUT_FARMS = "data/model_outputs/farms_clustered_v7.csv"
OUT_CLUSTERS = "data/model_outputs/clusters_v7.csv"


def create_missing_columns(df):
    n = len(df)

    if "farm_id" not in df.columns:
        df["farm_id"] = [f"F{i+1:04d}" for i in range(n)]

    if "demand" not in df.columns:
        df["demand"] = np.random.randint(50, 500, n)

    if "travel_time" not in df.columns:
        df["travel_time"] = np.random.randint(10, 180, n)

    if "remoteness" not in df.columns:
        df["remoteness"] = np.random.uniform(0, 1, n)

    if "outage_risk" not in df.columns:
        df["outage_risk"] = np.random.uniform(0, 1, n)

    if "agrovet_present" not in df.columns:
        df["agrovet_present"] = (np.random.rand(n) < 0.25).astype(int)

    return df


def add_coordinates(df):
    cols = {c.lower(): c for c in df.columns}

    if "latitude" not in df.columns:
        for cand in ["lat", "latitude"]:
            if cand in cols:
                df["latitude"] = df[cols[cand]]
                break

    if "longitude" not in df.columns:
        for cand in ["lon", "lng", "long", "longitude"]:
            if cand in cols:
                df["longitude"] = df[cols[cand]]
                break

    if "latitude" not in df.columns or "longitude" not in df.columns:
        raise ValueError("No usable coordinate columns found in farms_live.csv")

    return df


def run():
    if not os.path.exists(INPUT_FILE):
        raise FileNotFoundError(INPUT_FILE)

    df = pd.read_csv(INPUT_FILE)
    df = add_coordinates(df)
    df = create_missing_columns(df)

    features = df[
        [
            "latitude",
            "longitude",
            "demand",
            "travel_time",
            "remoteness",
            "outage_risk",
            "agrovet_present",
        ]
    ].copy()

    features["demand"] *= 2
    features["travel_time"] *= 2
    features["agrovet_present"] *= 1.5
    features["outage_risk"] *= 1.3

    X = StandardScaler().fit_transform(features)

    n_clusters = min(20, max(5, len(df) // 15))
    km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    df["cluster_id"] = km.fit_predict(X)

    clusters = (
        df.groupby("cluster_id")
        .agg(
            latitude=("latitude", "mean"),
            longitude=("longitude", "mean"),
            farms=("farm_id", "count"),
            demand=("demand", "sum"),
            avg_travel_time=("travel_time", "mean"),
            avg_remoteness=("remoteness", "mean"),
            avg_outage_risk=("outage_risk", "mean"),
            agrovet_present=("agrovet_present", "max"),
        )
        .reset_index()
    )

    clusters["cch_priority"] = (
        clusters["demand"] * 0.4
        + clusters["farms"] * 5
        + clusters["avg_remoteness"] * 50
        + clusters["avg_outage_risk"] * 40
        + clusters["agrovet_present"] * 80
    )

    os.makedirs("data/model_outputs", exist_ok=True)
    df.to_csv(OUT_FARMS, index=False)
    clusters.to_csv(OUT_CLUSTERS, index=False)

    print({
        "module": "advanced_clustering",
        "farms": len(df),
        "clusters": len(clusters),
        "outputs": [OUT_FARMS, OUT_CLUSTERS],
    })


if __name__ == "__main__":
    run()