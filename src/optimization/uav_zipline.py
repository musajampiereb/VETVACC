import os
import pandas as pd
import numpy as np

INPUT = "data/model_outputs/clusters_v7.csv"
OUT = "data/model_outputs/uav_reachability_v7.csv"

# Approximate coordinates
KAYONZA = (-1.88, 30.52)
MUHANGA = (-2.08, 29.76)

MAX_RANGE_KM = 80

def haversine(lat1, lon1, lat2, lon2):
    R = 6371
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dl = np.radians(lon2 - lon1)

    a = np.sin(dphi/2)**2 + np.cos(p1)*np.cos(p2)*np.sin(dl/2)**2
    return 2 * R * np.arcsin(np.sqrt(a))

def run():
    if not os.path.exists(INPUT):
        raise FileNotFoundError(INPUT)

    df = pd.read_csv(INPUT)

    d_k = haversine(df["latitude"], df["longitude"], KAYONZA[0], KAYONZA[1])
    d_m = haversine(df["latitude"], df["longitude"], MUHANGA[0], MUHANGA[1])

    df["dist_kayonza_km"] = d_k
    df["dist_muhanga_km"] = d_m

    df["nearest_station"] = np.where(d_k <= d_m, "Kayonza", "Muhanga")
    df["nearest_distance_km"] = np.minimum(d_k, d_m)

    df["uav_reachable"] = (df["nearest_distance_km"] <= MAX_RANGE_KM).astype(int)

    df["uav_priority"] = (
        df["uav_reachable"] * (
            df["avg_remoteness"] * 40 +
            df["avg_outage_risk"] * 35 +
            df["demand"] * 0.3
        )
    )

    df.to_csv(OUT, index=False)

    print({
        "module": "uav_zipline",
        "clusters": len(df),
        "reachable": int(df["uav_reachable"].sum()),
        "output": OUT
    })

if __name__ == "__main__":
    run()
