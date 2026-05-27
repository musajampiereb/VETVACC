import pandas as pd
import os
import json
from math import sqrt

OUT = "reports/live_dashboard/vetvacc_v19_command_center.html"

farms = pd.read_csv("data/model_outputs/farms_clustered_v16.csv")
assign = pd.read_csv("data/model_outputs/hybrid_assignments_v18.csv")
hubs = pd.read_csv("data/model_outputs/optimal_hubs_v17.csv")

df = farms.merge(assign, on="farm_id")

uav = pd.DataFrame([
    {"name": "Kayonza", "lat": -1.88, "lon": 30.52},
    {"name": "Muhanga", "lat": -2.08, "lon": 29.75}
])

def distance(a,b,c,d):
    return sqrt((a-c)**2 + (b-d)**2)

# -------------------------
# PREPARE FARM DATA
# -------------------------
points = []

for _, row in df.iterrows():

    dist_cch = min([
        distance(row["latitude"], row["longitude"], h["latitude"], h["longitude"])
        for _, h in hubs.iterrows()
    ])

    dist_uav = min([
        distance(row["latitude"], row["longitude"], s["lat"], s["lon"])
        for _, s in uav.iterrows()
    ])

    if row["mode"] == "UAV":
        reason = "Closer or more efficient via UAV"
    else:
        reason = "Efficiently covered by CCH"

    points.append({
        "lat": row["latitude"],
        "lon": row["longitude"],
        "mode": row["mode"],
        "farm_id": row["farm_id"],
        "dist_cch": dist_cch,
        "dist_uav": dist_uav,
        "reason": reason
    })

points_json = json.dumps(points)
hubs_json = hubs.to_json(orient="records")
uav_json = uav.to_json(orient="records")

# stats
total = len(df)
uav_count = sum(df["mode"] == "UAV")
cch_count = sum(df["mode"] == "CCH")

# -------------------------
# HTML TEMPLATE
# -------------------------
html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>VetVacc V19 Command Center</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>

<style>
body {{ background:#0f172a; color:white; font-family:sans-serif; }}
.card {{ background:#1e293b; padding:10px; margin:10px; border-radius:8px; }}
#map {{ height:600px; }}
</style>

</head>

<body>

<h1 style="margin-left:10px;">VetVacc Command Center (V19)</h1>

<div class="card">
<b>Total farms:</b> {total} |
<b>CCH:</b> {cch_count} |
<b>UAV:</b> {uav_count}
</div>

<div class="card">
<label><input type="checkbox" checked onclick="toggle('CCH')"> CCH</label>
<label><input type="checkbox" checked onclick="toggle('UAV')"> UAV</label>
</div>

<div id="map"></div>

<div class="card" id="explain_box">
Click a farm to see explanation
</div>

<script>

const farms = {points_json};
const hubs = {hubs_json};
const uav = {uav_json};

const map = L.map('map').setView([-1.9,30],8);

L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png').addTo(map);

let layers = {{
    CCH: [],
    UAV: []
}};

// -------------------------
// FARMS
// -------------------------
farms.forEach(f => {{

    const color = f.mode === "UAV" ? "red" : "blue";

    const marker = L.circleMarker([f.lat, f.lon], {{
        radius: 4,
        color: color
    }}).addTo(map);

    marker.on("click", function() {{
        document.getElementById("explain_box").innerHTML =
        `<b>${{f.farm_id}}</b><br>
        Mode: ${{f.mode}}<br>
        Dist CCH: ${{f.dist_cch.toFixed(2)}}<br>
        Dist UAV: ${{f.dist_uav.toFixed(2)}}<br>
        Reason: ${{f.reason}}`;
    }});

    layers[f.mode].push(marker);

}});

// -------------------------
// HUBS
// -------------------------
hubs.forEach(h => {{
    L.circle([h.latitude, h.longitude], {{
        radius: 20000,
        color: "black"
    }}).addTo(map);
}});

// -------------------------
// UAV STATIONS
// -------------------------
uav.forEach(u => {{
    L.marker([u.lat, u.lon]).addTo(map).bindPopup(u.name);
}});

// -------------------------
// TOGGLE
// -------------------------
function toggle(mode) {{
    layers[mode].forEach(l => {{
        if(map.hasLayer(l)) map.removeLayer(l);
        else map.addLayer(l);
    }});
}}

</script>

</body>
</html>
"""

# -------------------------
# SAVE
# -------------------------
os.makedirs(os.path.dirname(OUT), exist_ok=True)

with open(OUT, "w") as f:
    f.write(html)

print({{"dashboard": OUT}})
