from __future__ import annotations
import pandas as pd
from src.engines.common import read_csv, write_csv, write_json

def _mean_score(df, district):
    if df.empty:
        return {}
    dcol = "district_id" if "district_id" in df.columns else "district"
    score_cols = [c for c in df.columns if "score" in c.lower()]
    scol = "total_score" if "total_score" in df.columns else score_cols[-1]
    return df.groupby(dcol)[scol].mean().to_dict()

def _reason(intervention):
    return {
        "baseline": "Suitable where travel time and access gaps are low.",
        "cch": "Shared local storage can reduce last-mile cold-chain risk.",
        "uav": "Rapid delivery is useful for remote or time-sensitive clusters.",
        "combined": "Combines local storage and rapid delivery for high-access-gap clusters."
    }[intervention]

def score_interventions(clusters: pd.DataFrame) -> pd.DataFrame:
    try: cch = read_csv("data/synthetic_test_data/annex11_cch_feasibility.csv")
    except Exception: cch = pd.DataFrame()
    try: uav = read_csv("data/synthetic_test_data/annex12_drone_route_feasibility.csv")
    except Exception: uav = pd.DataFrame()
    cch_scores = _mean_score(cch, "district_id")
    uav_scores = _mean_score(uav, "district_id")
    rows = []
    for _, r in clusters.iterrows():
        access = float(r.access_gap_score)
        cch_feas = float(cch_scores.get(r.district_id, 15)) / 25.0
        uav_feas = float(uav_scores.get(r.district_id, 14)) / 25.0
        demand_proxy = max(float(r.cattle)*0.20 + float(r.pigs)*0.15 + float(r.poultry)*0.06, 1.0)
        scores = {
            "baseline": max(0, 0.74 - 0.55*access),
            "cch": max(0, 0.62 + 0.35*cch_feas + 0.25*access - 0.000006*demand_proxy),
            "uav": max(0, 0.52 + 0.45*uav_feas + 0.35*access - 0.000010*demand_proxy),
        }
        scores["combined"] = max(scores["cch"], scores["uav"]) + 0.10 + 0.20*access
        best = max(scores, key=scores.get)
        for intervention, score in scores.items():
            rows.append({
                "cluster_id": r.cluster_id,
                "district_id": r.district_id,
                "remoteness_class": r.remoteness_class,
                "dominant_species": r.dominant_species,
                "intervention": intervention,
                "intervention_score": round(float(score), 4),
                "recommended": "Yes" if intervention == best else "No",
                "reason": _reason(intervention)
            })
    out = pd.DataFrame(rows)
    write_csv(out, "data/model_inputs/intervention_scores_by_cluster.csv")
    write_json({"logic":"Compares baseline, CCH, UAV and combined using access, demand, CCH feasibility and UAV feasibility."}, "data/model_inputs/logistics_engine_metadata.json")
    return out

def run():
    return score_interventions(read_csv("data/model_inputs/farm_cluster_decision_units.csv"))

if __name__ == "__main__":
    run()
