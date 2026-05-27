import os
import pandas as pd
import numpy as np
from scipy.spatial.distance import cdist
from pulp import *

OUTDIR = "data/model_outputs"
os.makedirs(OUTDIR, exist_ok=True)

FARMS = "data/model_outputs/farms_clustered_v16.csv"
HUBS = "data/model_outputs/optimal_hubs_v17.csv"

OUT_ASSIGN = f"{OUTDIR}/hybrid_assignments_v18.csv"

# UAV stations (Zipline)
UAV_STATIONS = pd.DataFrame([
    {"name": "Kayonza", "lat": -1.88, "lon": 30.52},
    {"name": "Muhanga", "lat": -2.08, "lon": 29.75}
])

# PARAMETERS
MAX_HUB_CAPACITY = 35000
UAV_DISTANCE_LIMIT = 1.2
UAV_COST_FACTOR = 1.3  # drones more expensive than ground


def run():
    farms = pd.read_csv(FARMS)
    hubs = pd.read_csv(HUBS)

    farm_coords = farms[["latitude", "longitude"]].values
    hub_coords = hubs[["latitude", "longitude"]].values
    uav_coords = UAV_STATIONS[["lat", "lon"]].values

    # distances
    dist_hub = cdist(farm_coords, hub_coords)
    dist_uav = cdist(farm_coords, uav_coords)

    n_farms = len(farms)
    n_hubs = len(hubs)
    n_uav = len(UAV_STATIONS)

    model = LpProblem("Hybrid_CCH_UAV", LpMinimize)

    # decision variables
    x = LpVariable.dicts("assign_hub", (range(n_farms), range(n_hubs)), 0, 1, LpBinary)
    z = LpVariable.dicts("assign_uav", (range(n_farms), range(n_uav)), 0, 1, LpBinary)

    # OBJECTIVE
    model += lpSum(
        farms.loc[i, "herd_size"] * (
            lpSum(dist_hub[i][j] * x[i][j] for j in range(n_hubs)) +
            lpSum(dist_uav[i][k] * UAV_COST_FACTOR * z[i][k] for k in range(n_uav))
        )
        for i in range(n_farms)
    )

    # each farm must be assigned to either hub or UAV
    for i in range(n_farms):
        model += (
            lpSum(x[i][j] for j in range(n_hubs)) +
            lpSum(z[i][k] for k in range(n_uav))
        ) == 1

    # hub capacity constraint
    for j in range(n_hubs):
        model += lpSum(
            farms.loc[i, "herd_size"] * x[i][j]
            for i in range(n_farms)
        ) <= MAX_HUB_CAPACITY

    # UAV distance constraint
    for i in range(n_farms):
        for k in range(n_uav):
            if dist_uav[i][k] > UAV_DISTANCE_LIMIT:
                model += z[i][k] == 0

    model.solve()

    # OUTPUT
    results = []
    for i in range(n_farms):
        for j in range(n_hubs):
            if x[i][j].value() == 1:
                results.append({
                    "farm_id": farms.loc[i, "farm_id"],
                    "mode": "CCH",
                    "target": j
                })

        for k in range(n_uav):
            if z[i][k].value() == 1:
                results.append({
                    "farm_id": farms.loc[i, "farm_id"],
                    "mode": "UAV",
                    "target": UAV_STATIONS.loc[k, "name"]
                })

    results = pd.DataFrame(results)
    results.to_csv(OUT_ASSIGN, index=False)

    print({
        "module": "cch_uav_optimizer_v18",
        "assignments": len(results),
        "output": OUT_ASSIGN
    })


if __name__ == "__main__":
    run()
