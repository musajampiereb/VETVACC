import os
import pandas as pd
import numpy as np
from sklearn.metrics import pairwise_distances

OUTDIR = "data/model_outputs"
os.makedirs(OUTDIR, exist_ok=True)

FARMS = "data/rwanda_real/farms_real.csv"
FACILITIES = "data/rwanda_real/facilities_real.csv"

OUT_CLUSTERS = f"{OUTDIR}/farms_clustered_v16.csv"
OUT_CANDIDATES = f"{OUTDIR}/cch_candidates_v16.csv"


# -------------------------------------------------------
# Distance matrix (Euclidean for now)
# -------------------------------------------------------
def distance_matrix(df):
    coords = df[["latitude", "longitude"]].values
    return pairwise_distances(coords, metric="euclidean")


# -------------------------------------------------------
# K-Medoids clustering
# -------------------------------------------------------
def k_medoids(df, k, max_iter=50):
    D = distance_matrix(df)
    n = len(df)

    medoids = np.random.choice(n, k, replace=False)

    for _ in range(max_iter):
        clusters = np.argmin(D[:, medoids], axis=1)

        new_medoids = []
        for i in range(k):
            idx = np.where(clusters == i)[0]
            if len(idx) == 0:
                continue

            subD = D[np.ix_(idx, idx)]
            costs = subD.sum(axis=1)
            best = idx[np.argmin(costs)]
            new_medoids.append(best)

        new_medoids = np.array(new_medoids)

        if np.array_equal(medoids, new_medoids):
            break

        medoids = new_medoids

    return clusters, medoids


# -------------------------------------------------------
# Select best agrovet (distance-aware + unique)
# -------------------------------------------------------
def select_best_agrovet(cluster_df, facilities, used_coords):
    agrovets = facilities[facilities["type"] == "agrovet"].copy()

    if agrovets.empty:
        return None, None

    center = cluster_df[["latitude", "longitude"]].mean()

    agrovets["dist"] = (
        (agrovets["latitude"] - center["latitude"])**2 +
        (agrovets["longitude"] - center["longitude"])**2
    )

    agrovets = agrovets.sort_values("dist")

    for _, row in agrovets.iterrows():
        coord = (row["latitude"], row["longitude"])
        if coord not in used_coords:
            return row, coord

    # fallback if all used
    row = agrovets.iloc[0]
    return row, (row["latitude"], row["longitude"])


# -------------------------------------------------------
# MAIN
# -------------------------------------------------------
def run():
    farms = pd.read_csv(FARMS)
    facilities = pd.read_csv(FACILITIES)

    # ---------------------------------------------------
    # EXPAND farms with weight (herd_size)
    # ---------------------------------------------------
    weights = (farms["herd_size"] / 50).clip(lower=1).astype(int)

    expanded_rows = []
    orig_index = []

    for i, row in farms.iterrows():
        for _ in range(weights[i]):
            expanded_rows.append(row)
            orig_index.append(i)

    farms_expanded = pd.DataFrame(expanded_rows).reset_index(drop=True)
    farms_expanded["orig_index"] = orig_index

    # ---------------------------------------------------
    # CLUSTERING
    # ---------------------------------------------------
    k = max(5, int(len(farms) / 60))

    clusters, medoids = k_medoids(farms_expanded, k)
    farms_expanded["cluster_id"] = clusters

    # ---------------------------------------------------
    # MAP BACK TO ORIGINAL FARMS (CORRECT WAY)
    # ---------------------------------------------------
    cluster_map = (
        farms_expanded.groupby("orig_index")["cluster_id"]
        .agg(lambda x: x.value_counts().idxmax())
    )

    farms["cluster_id"] = farms.index.map(cluster_map)

    # ---------------------------------------------------
    # SELECT HUBS
    # ---------------------------------------------------
    candidates = []
    used_coords = set()

    for cid in sorted(farms["cluster_id"].dropna().unique()):
        sub = farms[farms["cluster_id"] == cid]

        agro, coord = select_best_agrovet(sub, facilities, used_coords)

        if agro is not None:
            lat = agro["latitude"]
            lon = agro["longitude"]
            hub_type = "agrovet"
            used_coords.add(coord)
        else:
            center = sub[["latitude", "longitude"]].mean()
            lat = center["latitude"]
            lon = center["longitude"]
            hub_type = "centroid"

        candidates.append({
            "cluster_id": int(cid),
            "hub_type": hub_type,
            "latitude": lat,
            "longitude": lon,
            "farms": len(sub),
            "demand": int(sub["herd_size"].sum())
        })

    candidates = pd.DataFrame(candidates)

    # ---------------------------------------------------
    # SAVE OUTPUTS
    # ---------------------------------------------------
    farms.to_csv(OUT_CLUSTERS, index=False)
    candidates.to_csv(OUT_CANDIDATES, index=False)

    print({
        "module": "cch_optimizer_v16_1",
        "clusters": len(candidates),
        "outputs": [OUT_CLUSTERS, OUT_CANDIDATES]
    })


if __name__ == "__main__":
    run()