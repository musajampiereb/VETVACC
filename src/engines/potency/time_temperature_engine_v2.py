import os
import math
import json
import numpy as np
import pandas as pd

# =========================================================
# VetVacc Temperature–Quality (Potency) Module V2
# =========================================================
# Outputs:
# data/model_outputs/potency_edge_factors.csv
# data/model_outputs/potency_storage_factors.csv
# data/model_outputs/batch_potency_results.csv
# data/model_outputs/scenario_potency_summary.csv
# =========================================================

OUTDIR = "data/model_outputs"
LOGDIR = "data/live_monitoring"

EDGE_OUT = f"{OUTDIR}/potency_edge_factors.csv"
STOR_OUT = f"{OUTDIR}/potency_storage_factors.csv"
BATCH_OUT = f"{OUTDIR}/batch_potency_results.csv"
SUM_OUT = f"{OUTDIR}/scenario_potency_summary.csv"

# ---------------------------------------------------------
# Product hierarchy (editable)
# ---------------------------------------------------------
PRODUCT_LIBRARY = {
    "RVF_live": {
        "class": "live_attenuated",
        "t_low": 2,
        "t_high": 8,
        "freeze_sensitive": True,
        "Ea": 55000,
        "k": 0.0012
    },
    "FMD_inactivated": {
        "class": "freeze_sensitive_inactivated",
        "t_low": 2,
        "t_high": 8,
        "freeze_sensitive": True,
        "Ea": 42000,
        "k": 0.0008
    },
    "ND_thermostable": {
        "class": "thermostable",
        "t_low": 2,
        "t_high": 25,
        "freeze_sensitive": False,
        "Ea": 25000,
        "k": 0.0003
    },
    "GENERIC": {
        "class": "generic",
        "t_low": 2,
        "t_high": 8,
        "freeze_sensitive": True,
        "Ea": 40000,
        "k": 0.0009
    }
}

R = 8.314
TREF = 278.15  # 5C Kelvin


# ---------------------------------------------------------
# Utilities
# ---------------------------------------------------------
def ensure_dirs():
    os.makedirs(OUTDIR, exist_ok=True)
    os.makedirs(LOGDIR, exist_ok=True)


def logistic(x):
    return 1 / (1 + math.exp(-x))


def choose_params(product):
    return PRODUCT_LIBRARY.get(product, PRODUCT_LIBRARY["GENERIC"])


# ---------------------------------------------------------
# Synthetic data generator if no inputs exist
# ---------------------------------------------------------
def create_synthetic_inputs():
    batch_file = f"{LOGDIR}/shipment_batches.csv"
    temp_file = f"{LOGDIR}/shipment_temperature_logs.csv"

    if not os.path.exists(batch_file):
        n = 40
        df = pd.DataFrame({
            "batch_id": [f"B{i:03d}" for i in range(1, n+1)],
            "scenario": np.random.choice(
                ["Baseline", "CCH", "UAV", "Combined"], n
            ),
            "product": np.random.choice(
                ["RVF_live", "FMD_inactivated", "ND_thermostable"], n
            ),
            "from_node": np.random.choice(
                ["Central", "District_A", "District_B", "CCH_1", "CCH_2"], n
            ),
            "to_node": np.random.choice(
                ["FarmCluster_1", "FarmCluster_2", "FarmCluster_3", "FarmCluster_4"], n
            ),
            "doses_shipped": np.random.randint(200, 1200, n),
            "transport_hours": np.random.randint(2, 16, n),
            "storage_days": np.random.randint(0, 10, n),
            "monitoring_coverage": np.random.choice([0,1], n, p=[0.3,0.7])
        })
        df.to_csv(batch_file, index=False)

    if not os.path.exists(temp_file):
        batches = pd.read_csv(batch_file)
        rows = []

        for _, r in batches.iterrows():
            total_h = int(r["transport_hours"] + r["storage_days"] * 24)

            base = np.random.normal(5, 1.4, total_h)

            if r["scenario"] == "Baseline":
                base += np.random.choice([0,2,5], total_h, p=[0.7,0.2,0.1])
            elif r["scenario"] == "CCH":
                base += np.random.choice([0,1], total_h, p=[0.9,0.1])
            elif r["scenario"] == "UAV":
                base += np.random.choice([0,1.5], total_h, p=[0.85,0.15])
            else:
                base += np.random.choice([0,0.5], total_h, p=[0.95,0.05])

            # random freezing excursion
            if np.random.rand() < 0.12:
                idx = np.random.randint(0, total_h)
                base[idx:min(idx+3, total_h)] = -1.5

            for t in range(total_h):
                rows.append({
                    "batch_id": r["batch_id"],
                    "hour": t,
                    "temp_c": round(float(base[t]),2)
                })

        pd.DataFrame(rows).to_csv(temp_file, index=False)

    return batch_file, temp_file


# ---------------------------------------------------------
# Exposure score model
# ---------------------------------------------------------
def exposure_score(temps, p):
    above = sum(max(0, x - p["t_high"]) for x in temps)
    below = sum(max(0, p["t_low"] - x) for x in temps)
    freeze = int(any(np.array(temps) < 0))

    a1, a2, a3 = 0.08, 0.06, 2.0
    beta0, beta1 = 4.5, 1.0

    E = a1*above + a2*below + a3*freeze
    r = logistic(beta0 - beta1*E)
    return E, max(0, min(1, r))


# ---------------------------------------------------------
# Arrhenius equivalent aging model
# ---------------------------------------------------------
def arrhenius_retention(temps, p):
    A = 0.0
    for tc in temps:
        Tk = tc + 273.15
        A += math.exp((-p["Ea"]/R) * ((1/Tk) - (1/TREF)))

    r = math.exp(-p["k"] * A)

    if p["freeze_sensitive"] and any(np.array(temps) < 0):
        r *= 0.5

    return max(0, min(1, r))


# ---------------------------------------------------------
# Monitoring confidence bonus
# ---------------------------------------------------------
def confidence_adjust(r, monitoring):
    if monitoring == 1:
        return min(1.0, r * 1.01)
    return r


# ---------------------------------------------------------
# Main engine
# ---------------------------------------------------------
def run():
    ensure_dirs()
    batch_file, temp_file = create_synthetic_inputs()

    batches = pd.read_csv(batch_file)
    logs = pd.read_csv(temp_file)

    edge_rows = []
    stor_rows = []
    batch_rows = []

    for _, row in batches.iterrows():
        bid = row["batch_id"]
        p = choose_params(row["product"])

        sub = logs[logs["batch_id"] == bid].copy()
        temps = sub["temp_c"].tolist()

        # split route vs storage
        route_h = int(row["transport_hours"])
        route_temps = temps[:route_h]
        stor_temps = temps[route_h:]

        # Route retention
        E_edge, r_edge1 = exposure_score(route_temps, p)
        r_edge2 = arrhenius_retention(route_temps, p)
        r_edge = (r_edge1 + r_edge2) / 2

        # Storage retention
        E_stor, r_stor1 = exposure_score(stor_temps, p)
        r_stor2 = arrhenius_retention(stor_temps, p)
        r_stor = (r_stor1 + r_stor2) / 2

        r_edge = confidence_adjust(r_edge, row["monitoring_coverage"])
        r_stor = confidence_adjust(r_stor, row["monitoring_coverage"])

        availability = 0.97 if row["scenario"] in ["CCH","Combined"] else 0.93
        if row["scenario"] == "UAV":
            availability = 0.95

        retained = r_edge * r_stor
        effective = row["doses_shipped"] * retained * availability

        edge_rows.append({
            "batch_id": bid,
            "scenario": row["scenario"],
            "product": row["product"],
            "from_node": row["from_node"],
            "to_node": row["to_node"],
            "r_edge": round(r_edge,4),
            "exposure_score_edge": round(E_edge,2)
        })

        stor_rows.append({
            "batch_id": bid,
            "scenario": row["scenario"],
            "product": row["product"],
            "node": row["to_node"],
            "r_stor": round(r_stor,4),
            "exposure_score_stor": round(E_stor,2)
        })

        batch_rows.append({
            **row.to_dict(),
            "avg_temp_c": round(np.mean(temps),2),
            "max_temp_c": round(np.max(temps),2),
            "r_edge": round(r_edge,4),
            "r_stor": round(r_stor,4),
            "retained_potency": round(retained,4),
            "availability_factor": availability,
            "effective_doses": int(round(effective)),
            "doses_lost": int(round(row["doses_shipped"] - effective))
        })

    edge_df = pd.DataFrame(edge_rows)
    stor_df = pd.DataFrame(stor_rows)
    batch_df = pd.DataFrame(batch_rows)

    summary = batch_df.groupby("scenario").agg(
        shipments=("batch_id","count"),
        doses_shipped=("doses_shipped","sum"),
        effective_doses=("effective_doses","sum"),
        mean_retained=("retained_potency","mean"),
        total_loss=("doses_lost","sum")
    ).reset_index()

    edge_df.to_csv(EDGE_OUT, index=False)
    stor_df.to_csv(STOR_OUT, index=False)
    batch_df.to_csv(BATCH_OUT, index=False)
    summary.to_csv(SUM_OUT, index=False)

    print(json.dumps({
        "module": "time_temperature_engine_v2",
        "batches": len(batch_df),
        "outputs": [
            EDGE_OUT, STOR_OUT, BATCH_OUT, SUM_OUT
        ]
    }, indent=2))


if __name__ == "__main__":
    run()
