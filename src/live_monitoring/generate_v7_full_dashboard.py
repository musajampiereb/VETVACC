import os
import pandas as pd
import folium
from folium.plugins import Fullscreen, MeasureControl, MiniMap

FARMS = "data/model_outputs/farms_clustered_v7.csv"
CLUSTERS = "data/model_outputs/intervention_recommendations_v7.csv"
CCH = "data/model_outputs/optimal_cch_sites_v7.csv"
UAV = "data/model_outputs/uav_reachability_v7.csv"

ALERTS = "data/live_monitoring/live_alerts.csv"
BATCHES = "data/live_monitoring/live_batch_potency_status.csv"
FACILITY_RISK = "data/live_monitoring/live_facility_risk_summary.csv"

OUT = "reports/live_dashboard/vetvacc_v7_full_dashboard.html"

KAYONZA = (-1.88, 30.52)
MUHANGA = (-2.08, 29.76)

COLORS = {
    "Baseline": "gray",
    "CCH": "blue",
    "UAV": "green",
    "Combined": "red",
}

def read_optional(path):
    return pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()

def build_map(farms, clusters, cch, uav):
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
    cch_lines_layer = folium.FeatureGroup(name="Cluster-to-CCH lines", show=True)
    zipline_layer = folium.FeatureGroup(name="Zipline stations", show=True)
    uav_layer = folium.FeatureGroup(name="Zipline UAV routes", show=False)

    cluster_lookup = clusters.set_index("cluster_id")[["latitude", "longitude"]].to_dict("index")

    for _, row in farms.iterrows():
        cid = row["cluster_id"]
        if cid in cluster_lookup:
            clat = cluster_lookup[cid]["latitude"]
            clon = cluster_lookup[cid]["longitude"]
            folium.PolyLine(
                [(row["latitude"], row["longitude"]), (clat, clon)],
                color="#999999",
                weight=0.6,
                opacity=0.25
            ).add_to(farm_cluster_lines)

        folium.CircleMarker(
            [row["latitude"], row["longitude"]],
            radius=2.5,
            color="#333333",
            fill=True,
            fill_opacity=0.45,
            popup=f"Farm: {row.get('farm_id','')}<br>Cluster: {cid}"
        ).add_to(farm_layer)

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
        Remoteness: {round(row['avg_remoteness'], 2)}<br>
        Outage risk: {round(row['avg_outage_risk'], 2)}
        """

        folium.CircleMarker(
            [row["latitude"], row["longitude"]],
            radius=radius,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.65,
            weight=3,
            popup=folium.Popup(popup, max_width=320)
        ).add_to(cluster_layer)

    for _, row in cch.iterrows():
        folium.Marker(
            [row["latitude"], row["longitude"]],
            icon=folium.Icon(color="orange", icon="home", prefix="fa"),
            popup=f"<b>Selected CCH</b><br>Cluster {row['cluster_id']}<br>Score: {round(row.get('score',0),2)}"
        ).add_to(cch_layer)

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
                [(row["latitude"], row["longitude"]), (nearest["latitude"], nearest["longitude"])],
                color="#ff9900",
                weight=1.5,
                opacity=0.55,
                dash_array="6,6"
            ).add_to(cch_lines_layer)

    for name, coord in {"Zipline Kayonza": KAYONZA, "Zipline Muhanga": MUHANGA}.items():
        folium.Marker(
            coord,
            icon=folium.Icon(color="purple", icon="plane", prefix="fa"),
            popup=f"<b>{name}</b>"
        ).add_to(zipline_layer)

    for _, row in uav.iterrows():
        if int(row["uav_reachable"]) != 1:
            continue
        origin = KAYONZA if row["nearest_station"] == "Kayonza" else MUHANGA
        folium.PolyLine(
            [origin, (row["latitude"], row["longitude"])],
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

    map_path = "reports/live_dashboard/vetvacc_v7_embedded_map.html"
    os.makedirs("reports/live_dashboard", exist_ok=True)
    m.save(map_path)
    return map_path

def table_html(df, max_rows=10):
    if df.empty:
        return "<p class='muted'>No data available.</p>"
    return df.head(max_rows).to_html(index=False, classes="table", border=0)

def run():
    farms = pd.read_csv(FARMS)
    clusters = pd.read_csv(CLUSTERS)
    cch = pd.read_csv(CCH)
    uav = pd.read_csv(UAV)

    alerts = read_optional(ALERTS)
    batches = read_optional(BATCHES)
    facility_risk = read_optional(FACILITY_RISK)

    map_path = build_map(farms, clusters, cch, uav)

    intervention_counts = clusters["recommended_intervention"].value_counts().to_dict()
    total_farms = len(farms)
    total_clusters = len(clusters)
    selected_cch = len(cch)
    uav_reachable = int(uav["uav_reachable"].sum())
    total_alerts = len(alerts)
    high_priority = int((clusters["priority_score"] >= clusters["priority_score"].quantile(0.75)).sum()) if "priority_score" in clusters.columns else 0

    top_clusters = clusters.sort_values("priority_score", ascending=False).head(8) if "priority_score" in clusters.columns else clusters.head(8)
    top_cch = cch.head(8)
    top_uav = uav.sort_values("uav_priority", ascending=False).head(8) if "uav_priority" in uav.columns else uav.head(8)

    html = f"""
    <html>
    <head>
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <style>
        body {{
          margin: 0;
          font-family: Arial, sans-serif;
          background: #f4f7fb;
          color: #1f2937;
          overflow-x: hidden;
        }}
        .header {{
          background: linear-gradient(90deg, #0f2742, #17466f);
          color: white;
          padding: 18px 24px;
        }}
        .header h1 {{ margin: 0; font-size: 26px; }}
        .header p {{ margin: 6px 0 0 0; color: #cbd5e1; }}
        .kpis {{
          display: grid;
          grid-template-columns: repeat(6, minmax(130px, 1fr));
          gap: 12px;
          padding: 14px;
        }}
        .kpi {{
          background: white;
          border-radius: 14px;
          padding: 14px;
          box-shadow: 0 4px 14px rgba(0,0,0,0.08);
          border-left: 5px solid #1f77b4;
        }}
        .kpi b {{
          display: block;
          font-size: 24px;
          color: #0f2742;
        }}
        .kpi span {{
          color: #64748b;
          font-size: 13px;
        }}
        .layout {{
          display: grid;
          grid-template-columns: minmax(0, 2.8fr) minmax(360px, 1fr);
          gap: 14px;
          padding: 14px;
          box-sizing: border-box;
          max-width: 100vw;
        }}
        .card {{
          background: white;
          border-radius: 14px;
          box-shadow: 0 4px 14px rgba(0,0,0,0.08);
          padding: 14px;
          min-width: 0;
          overflow: hidden;
        }}
        iframe {{
          width: 100%;
          height: 760px;
          border: none;
          border-radius: 10px;
        }}
        .section-grid {{
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 14px;
          padding: 0 14px 14px 14px;
        }}
        .table-wrap {{
          overflow-x: auto;
          max-width: 100%;
        }}
        .table {{
          width: 100%;
          border-collapse: collapse;
          font-size: 13px;
        }}
        .table th {{
          background: #eef6ff;
          text-align: left;
          padding: 8px;
        }}
        .table td {{
          border-bottom: 1px solid #e5e7eb;
          padding: 8px;
        }}
        .badge {{
          display: inline-block;
          padding: 4px 8px;
          border-radius: 999px;
          background: #eef6ff;
          margin: 3px;
          font-size: 13px;
        }}
        .muted {{ color: #64748b; }}
        @media(max-width: 1200px) {{
          .layout, .section-grid {{ grid-template-columns: 1fr; }}
          .kpis {{ grid-template-columns: repeat(2, 1fr); }}
          iframe {{ height: 620px; }}
        }}
      </style>
    </head>

    <body>
      <div class="header">
        <h1>VetVacc V7 Full Monitoring Dashboard</h1>
        <p>Farm clusters, agrovet-prioritised CCH placement, Zipline reachability, live alerts, and intervention recommendations.</p>
      </div>

      <div class="kpis">
        <div class="kpi"><b>{total_farms}</b><span>Farms monitored</span></div>
        <div class="kpi"><b>{total_clusters}</b><span>Service clusters</span></div>
        <div class="kpi"><b>{selected_cch}</b><span>Selected CCH sites</span></div>
        <div class="kpi"><b>{uav_reachable}</b><span>UAV-reachable clusters</span></div>
        <div class="kpi"><b>{total_alerts}</b><span>Live alerts</span></div>
        <div class="kpi"><b>{high_priority}</b><span>High-priority clusters</span></div>
      </div>

      <div class="layout">
        <div class="card">
          <iframe src="vetvacc_v7_embedded_map.html"></iframe>
        </div>

        <div class="card">
          <h2>Intervention Summary</h2>
          <p class="muted">Recommended service mode by cluster.</p>
          <p>
            <span class="badge">Baseline: {intervention_counts.get("Baseline",0)}</span>
            <span class="badge">CCH: {intervention_counts.get("CCH",0)}</span>
            <span class="badge">UAV: {intervention_counts.get("UAV",0)}</span>
            <span class="badge">Combined: {intervention_counts.get("Combined",0)}</span>
          </p>

          <h3>How to read the map</h3>
          <p>
          Small grey points are farms. Grey lines connect farms to their assigned cluster centre.
          Large coloured circles are clusters. Orange icons are selected CCH sites.
          Dashed orange lines show cluster-to-CCH allocation. Purple icons are Zipline stations.
          Purple lines show UAV reachability and can be switched on/off in the map layer control.
          </p>

          <h3>Zipline Stations</h3>
          <ul>
            <li>Kayonza station: approximate coordinate used</li>
            <li>Muhanga station: approximate coordinate used</li>
          </ul>
        </div>
      </div>

      <div class="section-grid">
        <div class="card">
          <h2>Top Priority Clusters</h2>
          <div class="table-wrap">{table_html(top_clusters[["cluster_id","recommended_intervention","farms","demand","avg_remoteness","avg_outage_risk","agrovet_present","priority_score"] if "priority_score" in top_clusters.columns else top_clusters.columns], 8)}</div>
        </div>

        <div class="card">
          <h2>Selected CCH Sites</h2>
          <div class="table-wrap">{table_html(top_cch, 8)}</div>
        </div>

        <div class="card">
          <h2>UAV Reachability</h2>
          <div class="table-wrap">{table_html(top_uav, 8)}</div>
        </div>

        <div class="card">
          <h2>Live Alerts</h2>
          <div class="table-wrap">{table_html(alerts, 10)}</div>
        </div>

        <div class="card">
          <h2>Batch Potency Status</h2>
          <div class="table-wrap">{table_html(batches, 10)}</div>
        </div>

        <div class="card">
          <h2>Facility Risk Summary</h2>
          <div class="table-wrap">{table_html(facility_risk, 10)}</div>
        </div>
      </div>
    </body>
    </html>
    """

    os.makedirs("reports/live_dashboard", exist_ok=True)
    with open(OUT, "w") as f:
        f.write(html)

    print({"dashboard": OUT})

if __name__ == "__main__":
    run()
