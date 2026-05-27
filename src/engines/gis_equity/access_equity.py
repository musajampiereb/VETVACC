from __future__ import annotations
import pandas as pd
import numpy as np
from src.engines.common import read_csv, write_csv, write_json, norm01

def build_farm_clusters() -> pd.DataFrame:
    farms = read_csv("data/processed/farms_clean.csv")
    farms["remoteness_class"] = pd.cut(
        farms["travel_time_minutes"].astype(float),
        bins=[-1, 45, 90, 100000],
        labels=["near","intermediate","remote"],
    ).astype(str)
    farms["dominant_species"] = np.select(
        [farms.cattle_count >= farms[["pig_count","poultry_count"]].max(axis=1),
         farms.poultry_count >= farms[["cattle_count","pig_count"]].max(axis=1)],
        ["cattle","poultry"],
        default="pigs"
    )
    clusters = farms.groupby(["district_id","remoteness_class","dominant_species"], as_index=False).agg(
        farms=("farm_id","count"),
        mean_lat=("lat","mean"),
        mean_lon=("lon","mean"),
        mean_distance_km=("distance_to_vaccine_source_km","mean"),
        mean_travel_time_minutes=("travel_time_minutes","mean"),
        cattle=("cattle_count","sum"),
        pigs=("pig_count","sum"),
        poultry=("poultry_count","sum"),
        refrigerator_access_rate=("farm_refrigerator", lambda s: (s.astype(str).str.lower()=="yes").mean()),
        cold_box_access_rate=("cold_box", lambda s: (s.astype(str).str.lower()=="yes").mean()),
        regular_vet_contact_rate=("regular_vet_contact", lambda s: (s.astype(str).str.lower()=="yes").mean()),
    )
    clusters["cluster_id"] = clusters.apply(lambda r: f"CL_{r.district_id}_{r.remoteness_class[:3].upper()}_{r.dominant_species[:3].upper()}", axis=1)
    clusters["access_gap_score"] = (
        0.45 * norm01(clusters.mean_travel_time_minutes) +
        0.25 * norm01(clusters.mean_distance_km) +
        0.15 * (1 - clusters.cold_box_access_rate) +
        0.15 * (1 - clusters.regular_vet_contact_rate)
    ).round(3)
    clusters["equity_weight"] = np.where(clusters.remoteness_class == "remote", 1.35, np.where(clusters.remoteness_class == "intermediate", 1.15, 1.0))
    clusters["underserved"] = np.where(clusters.access_gap_score >= 0.55, "Yes", "No")
    clusters = clusters[["cluster_id"] + [c for c in clusters.columns if c != "cluster_id"]]
    write_csv(clusters, "data/model_inputs/farm_cluster_decision_units.csv")
    write_json({"decision_unit":"district x remoteness class x dominant species","n_clusters": int(len(clusters))}, "data/model_inputs/gis_equity_metadata.json")
    return clusters

def run():
    return build_farm_clusters()

if __name__ == "__main__":
    run()
