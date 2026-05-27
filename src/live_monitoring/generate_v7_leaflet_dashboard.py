import os
import pandas as pd
import folium
from folium.plugins import MarkerCluster, Fullscreen, MeasureControl, MiniMap

FARMS = "data/model_outputs/farms_clustered_v7.csv"
CLUSTERS = "data/model_outputs/intervention_recommendations_v7.csv"
CCH = "data/model_outputs/optimal_cch_sites_v7.csv"
UAV = "data/model_outputs/uav_reachability_v7.csv"

OUT = "reports/live_dashboard/vetvacc_v7_leaflet_dashboard.html"

KAYONZA = (-1.88, 30.52)
MUHANGA = (-2.08, 29.76)

COLORS = {
    "Baseline": "gray",
    "CCH": "blue",
    "UAV": "green",
    "Combined": "red",
}

def run():
    farms = pd.read_csv(FARMS)
    clusters = pd.read_csv(CLUSTERS)
    cch = pd.read_csv(CCH)
    uav = pd.read_csv(UAV)

    m = folium.Map(
        location=[-1.95, 29.95],
        zoom_start=8,
        tiles="CartoDB positron",
        control_scale=True
    )

    Fullscreen().add_to(m)
    MeasureControl(primary_length_unit="kilometers").add_to(m)
    MiniMap(toggle_display=True).add_to(m)

    farm_layer = folium.FeatureGroup(name="Individual farms", show=True)
    farm_cluster_lines = folium.FeatureGroup(name="Farm-to-cluster lines", show=True)
    cluster_layer = folium.FeatureGroup(name="Service clusters", show=True)
    cch_layer = folium.FeatureGroup(name="Selected CCH sites", show=True)
    cch_lines_layer = folium.FeatureGroup(name="Cluster-to-CCH assignment lines", show=True)
    zipline_layer = folium.FeatureGroup(name="Zipline stations", show=True)
    uav_layer = folium.FeatureGroup(name="Zipline UAV reachability lines", show=False)

    cluster_lookup = clusters.set_index("cluster_id")[["latitude", "longitude", "recommended_intervention"]].to_dict("index")

    # Farms + lines to cluster centre
    for _, row in farms.iterrows():
        cid = row["cluster_id"]
        if cid in cluster_lookup:
            clat = cluster_lookup[cid]["latitude"]
            clon = cluster_lookup[cid]["longitude"]

            folium.PolyLine(
                locations=[(row["latitude"], row["longitude"]), (clat, clon)],
                color="#999999",
                weight=0.6,
                opacity=0.25
            ).add_to(farm_cluster_lines)

        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=2.5,
            color="#333333",
            fill=True,
            fill_opacity=0.45,
            popup=f"Farm: {row.get('farm_id','')}, Cluster: {cid}"
        ).add_to(farm_layer)

    # Cluster circles
    max_demand = max(clusters["demand"].max(), 1)
    for _, row in clusters.iterrows():
        intervention = row["recommended_intervention"]
        color = COLORS.get(intervention, "black")
        radius = 8 + 24 * (row["demand"] / max_demand)

        popup = f"""
        <b>Cluster {row['cluster_id']}</b><br>
        Intervention: <b>{intervention}</b><br>
        Farms: {row['farms']}<br>
        Demand: {round(row['demand'], 0)}<br>
        Agrovet present: {row['agrovet_present']}<br>
        Avg remoteness: {round(row['avg_remoteness'], 2)}<br>
        Avg outage risk: {round(row['avg_outage_risk'], 2)}
        """

        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=radius,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.65,
            weight=3,
            popup=folium.Popup(popup, max_width=300)
        ).add_to(cluster_layer)

    # CCH markers
    cch_lookup = cch.set_index("cluster_id")[["latitude", "longitude"]].to_dict("index")

    for _, row in cch.iterrows():
        folium.Marker(
            location=[row["latitude"], row["longitude"]],
            icon=folium.Icon(color="orange", icon="home", prefix="fa"),
            popup=f"<b>Selected CCH</b><br>Cluster {row['cluster_id']}<br>Score: {round(row.get('score',0),2)}"
        ).add_to(cch_layer)

    # Lines from every cluster to nearest selected CCH
    # This shows which CCH each cluster would likely use
    for _, row in clusters.iterrows():
        nearest = None
        best_dist = 10**9

        for _, hub in cch.iterrows():
            d = (row["latitude"] - hub["latitude"])**2 + (row["longitude"] - hub["longitude"])**2
            if d < best_dist:
                best_dist = d
                nearest = hub

        if nearest is not None:
            folium.PolyLine(
                locations=[(row["latitude"], row["longitude"]), (nearest["latitude"], nearest["longitude"])],
                color="#ff9900",
                weight=1.5,
                opacity=0.55,
                dash_array="6,6"
            ).add_to(cch_lines_layer)

    # Zipline stations
    for name, coord in {"Zipline Kayonza": KAYONZA, "Zipline Muhanga": MUHANGA}.items():
        folium.Marker(
            location=coord,
            icon=folium.Icon(color="purple", icon="plane", prefix="fa"),
            popup=f"<b>{name}</b>"
        ).add_to(zipline_layer)

    # UAV lines from station to reachable clusters
    for _, row in uav.iterrows():
        if int(row["uav_reachable"]) != 1:
            continue

        origin = KAYONZA if row["nearest_station"] == "Kayonza" else MUHANGA

        folium.PolyLine(
            locations=[origin, (row["latitude"], row["longitude"])],
            color="purple",
            weight=1.8,
            opacity=0.45
        ).add_to(uav_layer)

    farm_cluster_lines.add_to(m)
    farm_layer.add_to(m)
    cluster_layer.add_to(m)
    cch_lines_layer.add_to(m)
    cch_layer.add_to(m)
    zipline_layer.add_to(m)
    uav_layer.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)

    title_html = """
    <div style="
      position: fixed;
      top: 10px;
      left: 50px;
      z-index: 9999;
      background: white;
      padding: 12px 16px;
      border-radius: 10px;
      box-shadow: 0 2px 8px rgba(0,0,0,0.25);
      font-family: Arial;
      max-width: 520px;">
      <h3 style="margin:0;">VetVacc V7 GIS Dashboard</h3>
      <p style="margin:4px 0 0 0; font-size:13px;">
      Farms, clusters, CCH assignment lines, and Zipline reachability.
      Use the layer control to turn lines on/off.
      </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(title_html))

    os.makedirs("reports/live_dashboard", exist_ok=True)
    m.save(OUT)
    print({"dashboard": OUT})

if __name__ == "__main__":
    run()
