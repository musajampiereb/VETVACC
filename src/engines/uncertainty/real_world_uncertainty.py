from __future__ import annotations
import pandas as pd
import numpy as np
from src.engines.common import read_csv, write_csv, write_json

def simulate(n_iter: int = 300, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    clusters = read_csv("data/model_inputs/farm_cluster_decision_units.csv")
    interventions = read_csv("data/model_inputs/intervention_scores_by_cluster.csv")
    rec = interventions[interventions.recommended == "Yes"].copy()
    rows = []
    for it in range(n_iter):
        demand_multiplier = rng.lognormal(mean=-0.5*0.25**2, sigma=0.25)
        outage_multiplier = rng.lognormal(mean=-0.5*0.35**2, sigma=0.35)
        disruption = rng.binomial(1, 0.15)
        for _, r in rec.iterrows():
            c = clusters.loc[clusters.cluster_id == r.cluster_id].iloc[0]
            disruption_penalty = 0.08 if disruption and c.remoteness_class != "near" else 0.0
            reliability = max(0.35, min(0.99, float(r.intervention_score) - disruption_penalty - 0.06*(outage_multiplier-1)))
            rows.append({
                "iteration": it,
                "cluster_id": r.cluster_id,
                "district_id": r.district_id,
                "intervention": r.intervention,
                "demand_multiplier": round(float(demand_multiplier), 4),
                "outage_multiplier": round(float(outage_multiplier), 4),
                "disruption_event": int(disruption),
                "scenario_reliability": round(float(reliability), 4),
            })
    out = pd.DataFrame(rows)
    write_csv(out, "data/model_inputs/uncertainty_scenarios_by_cluster.csv")
    summary = out.groupby(["district_id","intervention"], as_index=False).agg(
        mean_reliability=("scenario_reliability","mean"),
        p05_reliability=("scenario_reliability", lambda s: s.quantile(0.05)),
        p95_reliability=("scenario_reliability", lambda s: s.quantile(0.95)),
    )
    write_csv(summary, "data/model_outputs/uncertainty_reliability_summary.csv")
    write_json({"iterations": n_iter, "drivers":["demand","outages","disruptions"], "seed": seed}, "data/model_inputs/uncertainty_metadata.json")
    return out

def run():
    return simulate()

if __name__ == "__main__":
    run()
