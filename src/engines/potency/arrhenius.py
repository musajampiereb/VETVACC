from __future__ import annotations
import math
import pandas as pd
from src.engines.common import read_csv, write_csv, write_json

R = 8.314462618
K0 = 273.15

def arrhenius_rate(k_ref: float, ea_j_mol: float, temp_c: float, tref_c: float) -> float:
    T = temp_c + K0
    Tref = tref_c + K0
    return float(k_ref * math.exp((-ea_j_mol / R) * ((1.0 / T) - (1.0 / Tref))))

def retained_potency(exposures: pd.DataFrame, stability: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, exp in exposures.iterrows():
        for _, vac in stability.iterrows():
            hours = float(exp.get("duration_hours", 1.0))
            temp_c = float(exp.get("mean_temperature_c", 5.0))
            k = arrhenius_rate(float(vac.reference_degradation_rate_per_hour), float(vac.activation_energy_j_mol), temp_c, float(vac.reference_temperature_c))
            potency = math.exp(-k * hours)
            freeze_penalty = 0.0
            heat_penalty = 0.0
            if str(vac.freeze_sensitive).lower() == "yes" and temp_c < float(vac.storage_min_c):
                freeze_penalty = min(0.45, 0.10 * (float(vac.storage_min_c) - temp_c))
            if str(vac.heat_sensitive).lower() == "yes" and temp_c > float(vac.storage_max_c):
                heat_penalty = min(0.60, 0.04 * (temp_c - float(vac.storage_max_c)))
            adjusted = max(0.0, min(1.0, potency * (1 - freeze_penalty) * (1 - heat_penalty)))
            rows.append({
                "route_id": exp.route_id,
                "origin_node_id": exp.origin_node_id,
                "destination_cluster_id": exp.destination_cluster_id,
                "product_id": vac.product_id,
                "mean_temperature_c": round(temp_c, 2),
                "duration_hours": round(hours, 2),
                "arrhenius_rate_per_hour": round(k, 8),
                "freeze_penalty": round(freeze_penalty, 4),
                "heat_penalty": round(heat_penalty, 4),
                "potency_retained": round(adjusted, 4),
            })
    return pd.DataFrame(rows)

def run():
    stability = read_csv("data/synthetic_test_data/vaccine_stability_parameters.csv")
    routes = read_csv("data/synthetic_test_data/routes.csv")
    try:
        logger = read_csv("data/synthetic_test_data/logger_data.csv")
    except Exception:
        logger = pd.DataFrame()
    if not logger.empty and "route_id" in logger.columns:
        exposures = logger.copy()
        for col in ["origin_node_id","destination_cluster_id"]:
            if col not in exposures.columns and col in routes.columns:
                exposures = exposures.merge(routes[["route_id",col]], on="route_id", how="left")
    else:
        exposures = routes.copy()
    if "mean_temperature_c" not in exposures.columns:
        if "temperature_c" in exposures.columns:
            exposures["mean_temperature_c"] = exposures["temperature_c"]
        else:
            exposures["mean_temperature_c"] = 5 + exposures.get("travel_time_minutes", 60).astype(float) / 120.0 * 3
    if "duration_hours" not in exposures.columns:
        if "duration_minutes" in exposures.columns:
            exposures["duration_hours"] = exposures.duration_minutes.astype(float) / 60
        else:
            exposures["duration_hours"] = exposures.get("travel_time_minutes", 60).astype(float) / 60
    for col in ["route_id","origin_node_id","destination_cluster_id"]:
        if col not in exposures.columns:
            exposures[col] = "UNKNOWN"
    potency = retained_potency(exposures[["route_id","origin_node_id","destination_cluster_id","mean_temperature_c","duration_hours"]].drop_duplicates(), stability)
    summary = potency.groupby(["route_id","origin_node_id","destination_cluster_id"], as_index=False).agg(
        mean_potency_retained=("potency_retained","mean"),
        min_potency_retained=("potency_retained","min"),
        max_arrhenius_rate=("arrhenius_rate_per_hour","max")
    )
    write_csv(potency, "data/model_inputs/potency_by_route_product.csv")
    write_csv(summary, "data/model_inputs/route_potency_summary.csv")
    write_json({"method":"Arrhenius potency model with heat/freezing penalties"}, "data/model_inputs/potency_model_metadata.json")
    return potency

if __name__ == "__main__":
    run()
