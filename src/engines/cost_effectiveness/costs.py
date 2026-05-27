from __future__ import annotations
import pandas as pd
import numpy as np
from src.engines.common import read_csv, write_csv, write_json

DEFAULT_COSTS = {
    "baseline_fixed": 0.0,
    "cch_fixed": 450.0,
    "uav_fixed": 650.0,
    "combined_fixed": 950.0,
    "baseline_per_dose": 0.08,
    "cch_per_dose": 0.12,
    "uav_per_dose": 0.22,
    "combined_per_dose": 0.25,
    "per_km": 0.35,
}

def intervention_cost(intervention: str, doses: float, mean_distance_km: float) -> float:
    i = intervention.lower()
    fixed = DEFAULT_COSTS.get(f"{i}_fixed", 0)
    per_dose = DEFAULT_COSTS.get(f"{i}_per_dose", 0.12)
    distance_factor = 0.45 if i in {"uav","combined"} else 1.0
    return fixed + per_dose*doses + DEFAULT_COSTS["per_km"]*mean_distance_km*distance_factor

def run():
    results = read_csv("data/model_outputs/monitoring_decision_results.csv")
    rows = []
    for _, r in results.iterrows():
        eff = float(r.effective_doses)
        delivered = float(r.expected_delivered_doses)
        cost = intervention_cost(str(r.intervention), delivered, float(r.mean_distance_km))
        row = r.to_dict()
        row["total_cost_usd"] = round(cost, 2)
        row["cost_per_effective_dose"] = round(cost/max(eff,1), 4)
        rows.append(row)
    out = pd.DataFrame(rows)
    write_csv(out, "data/model_outputs/cost_effectiveness_results.csv")
    write_json(DEFAULT_COSTS, "data/model_outputs/cost_assumptions_used.json")
    return out

if __name__ == "__main__":
    run()
