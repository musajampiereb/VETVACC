import os
import math
import numpy as np
import pandas as pd

TEMP_LOG = "data/live_monitoring/live_temperature_readings.csv"
BATCH_FILE = "data/live_monitoring/live_batch_potency_status.csv"
ALERTS_FILE = "data/live_monitoring/live_alerts.csv"

OUT_BATCH = "data/live_monitoring/live_batch_potency_status.csv"
OUT_SUMMARY = "data/live_monitoring/live_effective_dose_summary.csv"

# -------------------------------------------------------------------
# Assumptions (editable)
# -------------------------------------------------------------------
REFERENCE_TEMP_C = 5.0          # ideal cold chain reference
BASE_HALF_LIFE_DAYS = 180.0     # synthetic generic stability assumption
ACTIVATION_FACTOR = 0.08        # controls acceleration with heat
FREEZE_PENALTY = 0.15           # immediate penalty if frozen
DEFAULT_AVAILABILITY = 0.95     # handling / admin factor
ALERT_LOSS = 0.03               # per severe alert
# -------------------------------------------------------------------


def ensure_inputs():
    """
    If files do not exist, create realistic synthetic examples.
    """
    os.makedirs("data/live_monitoring", exist_ok=True)

    if not os.path.exists(BATCH_FILE):
        n = 20
        df = pd.DataFrame({
            "batch_id": [f"B{i+1:03d}" for i in range(n)],
            "facility_id": np.random.choice([f"F{j:03d}" for j in range(1,11)], n),
            "scenario": np.random.choice(["Baseline","CCH","UAV","Combined"], n),
            "doses_shipped": np.random.randint(200, 1200, n),
            "days_in_chain": np.random.randint(1, 12, n),
        })
        df.to_csv(BATCH_FILE, index=False)

    if not os.path.exists(TEMP_LOG):
        batches = pd.read_csv(BATCH_FILE)
        rows = []
        for _, r in batches.iterrows():
            hours = int(r["days_in_chain"]) * 24
            base = np.random.normal(5, 1.5, hours)

            # Scenario effects
            if r["scenario"] == "Baseline":
                base += np.random.choice([0,2,4], hours, p=[0.7,0.2,0.1])
            elif r["scenario"] == "CCH":
                base += np.random.choice([0,1], hours, p=[0.9,0.1])
            elif r["scenario"] == "UAV":
                base += np.random.choice([0,1.5], hours, p=[0.85,0.15])
            else:  # Combined
                base += np.random.choice([0,0.5], hours, p=[0.95,0.05])

            # occasional freezing excursions
            if np.random.rand() < 0.1:
                idx = np.random.randint(0, hours)
                base[idx:min(idx+2, hours)] = -2

            for h in range(hours):
                rows.append({
                    "batch_id": r["batch_id"],
                    "hour": h,
                    "temp_c": round(float(base[h]),2)
                })

        pd.DataFrame(rows).to_csv(TEMP_LOG, index=False)

    if not os.path.exists(ALERTS_FILE):
        pd.DataFrame({
            "batch_id": np.random.choice([f"B{i+1:03d}" for i in range(20)], 8),
            "severity": np.random.choice(["medium","high"], 8)
        }).to_csv(ALERTS_FILE, index=False)


def thermal_rate(temp_c):
    """
    Simple Arrhenius-like acceleration:
    degradation speeds up exponentially above reference temperature.
    """
    delta = temp_c - REFERENCE_TEMP_C
    return math.exp(ACTIVATION_FACTOR * delta)


def retained_potency_from_log(temps, total_days):
    """
    Convert temperature series into retained potency (0-1).
    """
    if len(temps) == 0:
        return 1.0

    rates = np.array([thermal_rate(t) for t in temps])
    stress = rates.mean()

    # convert to equivalent aging
    effective_days = total_days * stress

    # exponential decay using half-life
    potency = 0.5 ** (effective_days / BASE_HALF_LIFE_DAYS)

    # freeze penalty
    if (np.array(temps) < 0).any():
        potency *= (1 - FREEZE_PENALTY)

    return max(0, min(1, potency))


def run():
    ensure_inputs()

    batches = pd.read_csv(BATCH_FILE)
    logs = pd.read_csv(TEMP_LOG)
    alerts = pd.read_csv(ALERTS_FILE)

    outputs = []

    for _, row in batches.iterrows():
        bid = row["batch_id"]
        sub = logs[logs["batch_id"] == bid]

        temps = sub["temp_c"].tolist()
        total_days = row["days_in_chain"]

        retained = retained_potency_from_log(temps, total_days)

        severe_alerts = len(alerts[(alerts["batch_id"] == bid) & (alerts["severity"] == "high")])

        availability = DEFAULT_AVAILABILITY * max(0.7, 1 - severe_alerts * ALERT_LOSS)

        effective = row["doses_shipped"] * retained * availability
        loss = row["doses_shipped"] - effective

        outputs.append({
            **row.to_dict(),
            "avg_temp_c": round(np.mean(temps),2) if temps else np.nan,
            "max_temp_c": round(np.max(temps),2) if temps else np.nan,
            "retained_potency": round(retained,4),
            "availability_factor": round(availability,4),
            "effective_doses_remaining": int(round(effective)),
            "doses_lost_equivalent": int(round(loss))
        })

    out = pd.DataFrame(outputs)
    out.to_csv(OUT_BATCH, index=False)

    summary = out.groupby("scenario").agg(
        batches=("batch_id","count"),
        doses_shipped=("doses_shipped","sum"),
        effective_doses=("effective_doses_remaining","sum"),
        retained_potency_mean=("retained_potency","mean"),
        doses_lost=("doses_lost_equivalent","sum")
    ).reset_index()

    summary.to_csv(OUT_SUMMARY, index=False)

    print({
        "engine": "true_effective_dose_engine",
        "batches": len(out),
        "total_effective_doses": int(out["effective_doses_remaining"].sum()),
        "outputs": [OUT_BATCH, OUT_SUMMARY]
    })


if __name__ == "__main__":
    run()
