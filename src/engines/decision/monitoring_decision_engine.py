from __future__ import annotations
import pandas as pd
import numpy as np
from src.engines.common import read_csv, write_csv, write_json

def product_demand_for_cluster(row, products):
    species = row.dominant_species
    target_map = {"cattle": ["Cattle"], "poultry": ["Poultry"], "pigs": ["Pigs"]}
    subset = products[products.target_species.isin(target_map.get(species, []))]
    if subset.empty:
        subset = products
    livestock = {"cattle": row.cattle, "pigs": row.pigs, "poultry": row.poultry}.get(species, row.farms)
    return float(max(10, subset.baseline_monthly_demand.mean() * max(row.farms,1) / 25 + livestock*0.015))

def run():
    clusters = read_csv("data/model_inputs/farm_cluster_decision_units.csv")
    interventions = read_csv("data/model_inputs/intervention_scores_by_cluster.csv")
    rec = interventions[interventions.recommended == "Yes"].copy()
    potency = read_csv("data/model_inputs/route_potency_summary.csv")
    uncertainty = read_csv("data/model_inputs/uncertainty_scenarios_by_cluster.csv")
    products = read_csv("data/processed/vaccine_products_clean.csv")
    potency_mean = float(potency.mean_potency_retained.mean()) if len(potency) else 0.88
    rows = []
    for _, r in rec.iterrows():
        c = clusters[clusters.cluster_id == r.cluster_id].iloc[0]
        demand = product_demand_for_cluster(c, products)
        reliab = uncertainty.loc[uncertainty.cluster_id == r.cluster_id, "scenario_reliability"].mean()
        if np.isnan(reliab):
            reliab = float(r.intervention_score)
        timely = min(0.99, max(0.45, 1 - (float(c.mean_travel_time_minutes)/600)))
        admin = 0.90 if c.dominant_species != "poultry" else 0.88
        delivered = demand * reliab
        effective = delivered * potency_mean * timely * admin
        rows.append({
            "cluster_id": r.cluster_id,
            "district_id": r.district_id,
            "remoteness_class": r.remoteness_class,
            "dominant_species": r.dominant_species,
            "intervention": r.intervention,
            "monthly_demand_doses": round(demand, 1),
            "expected_delivered_doses": round(delivered, 1),
            "effective_doses": round(effective, 1),
            "potency_retained": round(potency_mean, 4),
            "timely_arrival_probability": round(timely, 4),
            "administration_success_probability": admin,
            "mean_reliability_under_uncertainty": round(float(reliab), 4),
            "mean_travel_time_minutes": round(float(c.mean_travel_time_minutes), 1),
            "mean_distance_km": round(float(c.mean_distance_km), 1),
            "access_gap_score": round(float(c.access_gap_score), 3),
            "equity_weight": round(float(c.equity_weight), 2),
            "priority_score": round(float(c.equity_weight) * (demand-effective) / max(demand,1) * (1+float(c.access_gap_score)), 4),
            "recommendation_reason": r.reason,
        })
    out = pd.DataFrame(rows)
    write_csv(out, "data/model_outputs/monitoring_decision_results.csv")
    district = out.groupby(["district_id","intervention"], as_index=False).agg(
        clusters=("cluster_id","count"),
        monthly_demand_doses=("monthly_demand_doses","sum"),
        expected_delivered_doses=("expected_delivered_doses","sum"),
        effective_doses=("effective_doses","sum"),
        mean_potency=("potency_retained","mean"),
        mean_reliability=("mean_reliability_under_uncertainty","mean"),
        mean_access_gap=("access_gap_score","mean"),
        mean_priority_score=("priority_score","mean"),
    )
    write_csv(district, "data/model_outputs/district_monitoring_summary.csv")
    write_json({"central_metric":"effective_doses = delivered x potency x timely arrival x administration success"}, "data/model_outputs/decision_engine_metadata.json")
    return out

if __name__ == "__main__":
    run()
