import os
import pandas as pd
import numpy as np
from scipy.spatial.distance import cdist
from pulp import LpMinimize, LpProblem, LpVariable, lpSum, LpBinary

OUTDIR = "data/model_outputs"
os.makedirs(OUTDIR, exist_ok=True)

FARMS = "data/model_outputs/farms_clustered_v16.csv"
CANDIDATES = "data/model_outputs/cch_candidates_v16.csv"

OUT_ASSIGN = f"{OUTDIR}/farm_to_hub_v17.csv"
OUT_HUBS = f"{OUTDIR}/optimal_hubs_v17.csv"


# -------------------------------------------------------
# PARAMETERS
# -------------------------------------------------------
MAX_HUBS = 10                 # limit number of hubs
MAX_CAPACITY = 35000        # max demand per hub
MAX_DISTANCE = 1.0          # approx ~50km (euclidean for now)


# -------------------------------------------------------
# LOAD DATA
# -------------------------------------------------------
def run():
    farms = pd.read_csv(FARMS)
    hubs = pd.read_csv(CANDIDATES)

    farm_coords = farms[["latitude", "longitude"]].values
    hub_coords = hubs[["latitude", "longitude"]].values

    distances = cdist(farm_coords, hub_coords, metric="euclidean")

    n_farms = len(farms)
    n_hubs = len(hubs)

    # ---------------------------------------------------
    # MODEL
    # ---------------------------------------------------
    model = LpProblem("CCH_Optimization", LpMinimize)

    # decision variables
    x = LpVariable.dicts("assign", (range(n_farms), range(n_hubs)), 0, 1, LpBinary)
    y = LpVariable.dicts("open", range(n_hubs), 0, 1, LpBinary)

    # ---------------------------------------------------
    # OBJECTIVE
    # minimize demand-weighted distance
    # ---------------------------------------------------
    model += lpSum(
        farms.loc[i, "herd_size"] * distances[i][j] * x[i][j]
        for i in range(n_farms)
        for j in range(n_hubs)
    )

    # ---------------------------------------------------
    # CONSTRAINTS
    # ---------------------------------------------------

    # each farm assigned to one hub
    for i in range(n_farms):
        model += lpSum(x[i][j] for j in range(n_hubs)) == 1

    # assignment only if hub is open
    for i in range(n_farms):
        for j in range(n_hubs):
            model += x[i][j] <= y[j]

    # hub capacity constraint
    for j in range(n_hubs):
        model += lpSum(
            farms.loc[i, "herd_size"] * x[i][j]
            for i in range(n_farms)
        ) <= MAX_CAPACITY

    # limit number of hubs
    model += lpSum(y[j] for j in range(n_hubs)) <= MAX_HUBS

    # max distance constraint
    for i in range(n_farms):
        for j in range(n_hubs):
            if distances[i][j] > MAX_DISTANCE:
                model += x[i][j] == 0

    # ---------------------------------------------------
    # SOLVE
    # ---------------------------------------------------
    model.solve()

    # ---------------------------------------------------
    # OUTPUT
    # ---------------------------------------------------
    assignments = []
    for i in range(n_farms):
        for j in range(n_hubs):
            if x[i][j].value() == 1:
                assignments.append({
                    "farm_id": farms.loc[i, "farm_id"],
                    "hub_id": j,
                    "distance": distances[i][j]
                })

    assignments = pd.DataFrame(assignments)

    selected_hubs = []
    for j in range(n_hubs):
        if y[j].value() == 1:
            selected_hubs.append(hubs.loc[j])

    selected_hubs = pd.DataFrame(selected_hubs)

    assignments.to_csv(OUT_ASSIGN, index=False)
    selected_hubs.to_csv(OUT_HUBS, index=False)

    print({
        "module": "cch_optimizer_v17",
        "selected_hubs": len(selected_hubs),
        "assignments": len(assignments),
        "outputs": [OUT_ASSIGN, OUT_HUBS]
    })


if __name__ == "__main__":
    run()
