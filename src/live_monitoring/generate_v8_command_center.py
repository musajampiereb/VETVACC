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

OUT = "reports/live_dashboard/vetvacc_v8_command_center.html"
MAP_OUT = "reports/live_dashboard/vetvacc_v8_operations_map.html"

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


def table_html(df, cols=None, max_rows=10):
    if df.empty:
        return "<p class='note'>No data available.</p>"
    if cols:
        cols = [c for c in cols if c in df.columns]
        if cols:
            df = df[cols]
    return df.head(max_rows).to_html(index=False, classes="table", border=0)


def build_leaflet_map(farms, clusters, cch, uav):
    m = folium.Map(
        location=[-1.95, 29.95],
        zoom_start=8,
        tiles="CartoDB positron",
        control_scale=True,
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
                color="#777777",
                weight=0.6,
                opacity=0.23,
            ).add_to(farm_cluster_lines)

        folium.CircleMarker(
            [row["latitude"], row["longitude"]],
            radius=2.2,
            color="#111111",
            fill=True,
            fill_opacity=0.45,
            popup=f"Farm: {row.get('farm_id','')}<br>Cluster: {cid}",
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
            fill_opacity=0.68,
            weight=3,
            popup=folium.Popup(popup, max_width=320),
        ).add_to(cluster_layer)

    for _, row in cch.iterrows():
        folium.Marker(
            [row["latitude"], row["longitude"]],
            icon=folium.Icon(color="orange", icon="home", prefix="fa"),
            popup=f"<b>Selected CCH</b><br>Cluster {row['cluster_id']}<br>Score: {round(row.get('score',0),2)}",
        ).add_to(cch_layer)

    for _, row in clusters.iterrows():
        nearest = None
        best_dist = 10**9
        for _, hub in cch.iterrows():
            d = (row["latitude"] - hub["latitude"]) ** 2 + (row["longitude"] - hub["longitude"]) ** 2
            if d < best_dist:
                best_dist = d
                nearest = hub

        if nearest is not None:
            folium.PolyLine(
                [(row["latitude"], row["longitude"]), (nearest["latitude"], nearest["longitude"])],
                color="#ff9900",
                weight=1.6,
                opacity=0.62,
                dash_array="6,6",
            ).add_to(cch_lines_layer)

    for name, coord in {"Zipline Kayonza": KAYONZA, "Zipline Muhanga": MUHANGA}.items():
        folium.Marker(
            coord,
            icon=folium.Icon(color="purple", icon="plane", prefix="fa"),
            popup=f"<b>{name}</b>",
        ).add_to(zipline_layer)

    for _, row in uav.iterrows():
        if int(row.get("uav_reachable", 0)) != 1:
            continue
        origin = KAYONZA if row.get("nearest_station") == "Kayonza" else MUHANGA
        folium.PolyLine(
            [origin, (row["latitude"], row["longitude"])],
            color="purple",
            weight=1.6,
            opacity=0.42,
        ).add_to(uav_layer)

    farm_cluster_lines.add_to(m)
    farm_layer.add_to(m)
    cluster_layer.add_to(m)
    cch_lines_layer.add_to(m)
    cch_layer.add_to(m)
    zipline_layer.add_to(m)
    uav_layer.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)
    os.makedirs("reports/live_dashboard", exist_ok=True)
    m.save(MAP_OUT)


def simple_bar(counts):
    total = max(sum(counts.values()), 1)
    html = ""
    for k, v in counts.items():
        pct = round((v / total) * 100, 1)
        html += f"""
        <div class="bar-row">
          <div class="bar-label">{k}: {v}</div>
          <div class="bar-bg"><div class="bar-fill" style="width:{pct}%"></div></div>
        </div>
        """
    return html


def run():
    farms = pd.read_csv(FARMS)
    clusters = pd.read_csv(CLUSTERS)
    cch = pd.read_csv(CCH)
    uav = pd.read_csv(UAV)

    alerts = read_optional(ALERTS)
    batches = read_optional(BATCHES)
    facility_risk = read_optional(FACILITY_RISK)

    build_leaflet_map(farms, clusters, cch, uav)

    intervention_counts = clusters["recommended_intervention"].value_counts().to_dict()

    total_farms = len(farms)
    total_clusters = len(clusters)
    selected_cch = len(cch)
    uav_reachable = int(uav["uav_reachable"].sum()) if "uav_reachable" in uav.columns else 0
    total_alerts = len(alerts)

    if not batches.empty and "effective_doses_remaining" in batches.columns:
        effective_doses = int(batches["effective_doses_remaining"].sum())
    elif not batches.empty and "remaining_potency" in batches.columns:
        effective_doses = int(batches["remaining_potency"].sum())
    else:
        effective_doses = "NA"

    high_priority = (
        int((clusters["priority_score"] >= clusters["priority_score"].quantile(0.75)).sum())
        if "priority_score" in clusters.columns
        else 0
    )

    top_clusters = clusters.sort_values("priority_score", ascending=False) if "priority_score" in clusters.columns else clusters
    top_cch = cch.sort_values("score", ascending=False) if "score" in cch.columns else cch
    top_uav = uav.sort_values("uav_priority", ascending=False) if "uav_priority" in uav.columns else uav

    html = f"""
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>VetVacc V8 Command Center</title>
<style>
:root {{
  --bg:#071826;
  --panel:#0d273a;
  --panel2:#123149;
  --text:#f5fbff;
  --muted:#9fb6c8;
  --line:#25475e;
  --accent:#4aa8ff;
  --green:#25c94a;
  --orange:#ff9900;
  --purple:#b55cff;
  --red:#ff4545;
}}
* {{ box-sizing:border-box; min-width:0; }}
html, body {{
  margin:0; width:100%; max-width:100%; overflow-x:hidden;
  font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif;
  background:var(--bg); color:var(--text);
}}
.layout {{
  display:grid;
  grid-template-columns:minmax(190px,230px) minmax(0,1fr);
  min-height:100vh; width:100%; max-width:100vw;
}}
aside {{
  background:#061320; border-right:1px solid var(--line);
  padding:16px 12px; position:sticky; top:0;
  height:100vh; overflow-y:auto;
}}
.logo {{ font-weight:850; font-size:21px; margin-bottom:18px; }}
.nav a {{
  display:block; color:var(--text); text-decoration:none;
  padding:10px 10px; border-radius:9px; margin:4px 0; font-size:14px;
}}
.nav a:hover,.nav a.active {{ background:#123f64; }}
main {{ padding:0; max-width:100%; overflow-x:hidden; }}
header {{
  padding:14px 18px; border-bottom:1px solid var(--line);
  background:#071b2a; display:flex; justify-content:space-between;
  align-items:center; gap:12px; flex-wrap:wrap;
}}
h1 {{ margin:0; font-size:clamp(20px,2.1vw,29px); line-height:1.15; }}
.subtitle {{ color:var(--muted); margin-top:5px; font-size:clamp(12px,1.2vw,15px); }}
.live {{ background:var(--green); color:white; padding:8px 13px; border-radius:999px; font-weight:800; white-space:nowrap; }}
section {{ padding:14px 16px; max-width:100%; overflow-x:hidden; }}
.grid {{ display:grid; gap:12px; width:100%; max-width:100%; }}
.kpis {{ grid-template-columns:repeat(auto-fit,minmax(135px,1fr)); }}
.two {{ grid-template-columns:minmax(0,1.6fr) minmax(320px,.7fr); }}
.three {{ grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); }}
.card {{
  background:linear-gradient(180deg,var(--panel2),var(--panel));
  border:1px solid var(--line); border-radius:12px; padding:14px;
  box-shadow:0 10px 30px rgba(0,0,0,.23);
  max-width:100%; overflow:hidden;
}}
.kpi {{ font-size:clamp(23px,2.4vw,31px); font-weight:850; }}
.label {{ color:var(--muted); font-size:13px; margin-top:5px; }}
iframe {{ width:100%; height:720px; border:0; border-radius:10px; background:white; }}
.table-wrap {{ overflow-x:auto; max-width:100%; }}
.table {{ border-collapse:collapse; width:100%; min-width:720px; font-size:12px; }}
.table th,.table td {{ border-bottom:1px solid var(--line); padding:7px; text-align:left; white-space:nowrap; }}
.table th {{ color:#d6e9f8; background:#0b2133; }}
.note {{ color:var(--muted); line-height:1.45; }}
.badge {{ display:inline-block; padding:5px 8px; border-radius:999px; background:#0b2133; border:1px solid var(--line); margin:4px; font-size:13px; }}
.bar-row {{ margin:10px 0; }}
.bar-label {{ font-size:13px; color:#d6e9f8; margin-bottom:4px; }}
.bar-bg {{ height:10px; background:#061320; border-radius:999px; overflow:hidden; border:1px solid var(--line); }}
.bar-fill {{ height:100%; background:linear-gradient(90deg,var(--accent),var(--green)); }}
.legend-dot {{ display:inline-block; width:12px; height:12px; border-radius:50%; margin-right:6px; }}
.export a {{ color:#9bd3ff; display:block; margin:6px 0; text-decoration:none; }}
.export a:hover {{ text-decoration:underline; }}
@media (max-width:1200px) {{ .two {{ grid-template-columns:1fr; }} .layout {{ grid-template-columns:200px minmax(0,1fr); }} }}
@media (max-width:760px) {{
  .layout {{ display:block; }}
  aside {{ position:relative; height:auto; }}
  .nav {{ display:grid; grid-template-columns:repeat(2,1fr); gap:4px; }}
  section {{ padding:10px; }}
  header {{ padding:12px; }}
  .card {{ padding:10px; }}
  iframe {{ height:600px; }}
}}
</style>
</head>

<body>
<div class="layout">
<aside>
  <div class="logo">💉 VetVacc V8</div>
  <div class="nav">
    <a class="active" href="#overview">Overview</a>
    <a href="#map">Operations Map</a>
    <a href="#interventions">Interventions</a>
    <a href="#uav">UAV Coverage</a>
    <a href="#cch">CCH Optimization</a>
    <a href="#potency">Potency</a>
    <a href="#alerts">Alerts</a>
    <a href="#exports">Data & Exports</a>
  </div>
  <div class="card" style="margin-top:18px">
    <strong>Fixed UAV stations</strong>
    <p class="note">Kayonza and Muhanga Zipline stations are modelled using approximate coordinates. Replace with exact GPS when available.</p>
  </div>
</aside>

<main>
<header>
  <div>
    <h1>VetVacc V8 Command Center</h1>
    <div class="subtitle">Live Monitoring • Farm Clusters • CCH Optimization • Zipline UAV Reachability • Potency & Alerts</div>
  </div>
  <div><span class="live">LIVE</span></div>
</header>

<section id="overview">
  <div class="grid kpis">
    <div class="card"><div class="kpi">{total_farms}</div><div class="label">Specific farm points</div></div>
    <div class="card"><div class="kpi">{total_clusters}</div><div class="label">Service clusters</div></div>
    <div class="card"><div class="kpi">{uav_reachable}</div><div class="label">UAV-reachable clusters</div></div>
    <div class="card"><div class="kpi">{selected_cch}</div><div class="label">Optimal CCH sites</div></div>
    <div class="card"><div class="kpi">{effective_doses}</div><div class="label">Effective doses remaining</div></div>
    <div class="card"><div class="kpi">{total_alerts}</div><div class="label">Active alerts</div></div>
  </div>
</section>

<section id="map">
  <div class="grid two">
    <div class="card">
      <iframe src="vetvacc_v8_operations_map.html"></iframe>
    </div>
    <div class="card">
      <h2>Map guide</h2>
      <p class="note">This keeps the improved V7 Leaflet map and restores the V6.1 command-center structure.</p>
      <p><span class="legend-dot" style="background:#333"></span>Farms</p>
      <p><span class="legend-dot" style="background:gray"></span>Baseline clusters</p>
      <p><span class="legend-dot" style="background:blue"></span>CCH clusters</p>
      <p><span class="legend-dot" style="background:green"></span>UAV clusters</p>
      <p><span class="legend-dot" style="background:red"></span>Combined CCH + UAV</p>
      <p><span class="legend-dot" style="background:orange"></span>Selected CCH sites and cluster-to-CCH assignment lines</p>
      <p><span class="legend-dot" style="background:purple"></span>Zipline stations and UAV reachability routes</p>
    </div>
  </div>
</section>

<section id="interventions">
  <div class="grid three">
    <div class="card">
      <h2>Intervention recommendations</h2>
      {simple_bar(intervention_counts)}
    </div>
    <div class="card">
      <h2>High-priority clusters</h2>
      <div class="kpi">{high_priority}</div>
      <p class="note">Clusters in the top 25% of priority score.</p>
    </div>
    <div class="card">
      <h2>Decision logic</h2>
      <p class="note">The model recommends baseline, CCH, UAV, or combined delivery using demand, remoteness, outage risk, CCH selection, agrovet presence, and Zipline reachability.</p>
    </div>
  </div>
</section>

<section id="cch">
  <div class="grid two">
    <div class="card">
      <h2>Optimal CCH sites</h2>
      <div class="table-wrap">{table_html(top_cch, max_rows=10)}</div>
    </div>
    <div class="card">
      <h2>Top priority clusters</h2>
      <div class="table-wrap">{table_html(top_clusters, cols=["cluster_id","recommended_intervention","farms","demand","avg_remoteness","avg_outage_risk","agrovet_present","priority_score"], max_rows=10)}</div>
    </div>
  </div>
</section>

<section id="uav">
  <div class="grid two">
    <div class="card">
      <h2>UAV reachability</h2>
      <div class="table-wrap">{table_html(top_uav, max_rows=12)}</div>
    </div>
    <div class="card">
      <h2>Zipline operations</h2>
      <p class="badge">Kayonza station</p>
      <p class="badge">Muhanga station</p>
      <p class="note">UAV lines can be toggled in the map layer control. The model assigns clusters to the nearest feasible station.</p>
    </div>
  </div>
</section>

<section id="potency">
  <div class="grid two">
    <div class="card">
      <h2>Batch potency status</h2>
      <div class="table-wrap">{table_html(batches, max_rows=12)}</div>
    </div>
    <div class="card">
      <h2>Facility risk summary</h2>
      <div class="table-wrap">{table_html(facility_risk, max_rows=12)}</div>
    </div>
  </div>
</section>

<section id="alerts">
  <div class="card">
    <h2>Live alerts</h2>
    <div class="table-wrap">{table_html(alerts, max_rows=20)}</div>
  </div>
</section>

<section id="exports">
  <div class="grid three">
    <div class="card export">
      <h2>Model outputs</h2>
      <a href="../../data/model_outputs/farms_clustered_v7.csv">Download farms clustered V7</a>
      <a href="../../data/model_outputs/clusters_v7.csv">Download clusters V7</a>
      <a href="../../data/model_outputs/intervention_recommendations_v7.csv">Download intervention recommendations</a>
      <a href="../../data/model_outputs/optimal_cch_sites_v7.csv">Download optimal CCH sites</a>
      <a href="../../data/model_outputs/uav_reachability_v7.csv">Download UAV reachability</a>
    </div>
    <div class="card export">
      <h2>Live monitoring data</h2>
      <a href="../../data/live_monitoring/live_alerts.csv">Download live alerts</a>
      <a href="../../data/live_monitoring/live_batch_potency_status.csv">Download batch potency status</a>
      <a href="../../data/live_monitoring/live_facility_risk_summary.csv">Download facility risk summary</a>
    </div>
    <div class="card">
      <h2>Next upgrade</h2>
      <p class="note">Recommended next module: Arrhenius potency engine using vaccine-specific stability parameters, time-temperature logs, and effective-dose calculation.</p>
    </div>
  </div>
</section>

</main>
</div>
</body>
</html>
"""

    os.makedirs("reports/live_dashboard", exist_ok=True)
    with open(OUT, "w") as f:
        f.write(html)

    print({"dashboard": OUT, "map": MAP_OUT})


if __name__ == "__main__":
    run()
