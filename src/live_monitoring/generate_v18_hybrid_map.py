import folium
import pandas as pd
import os

OUT = "reports/live_dashboard/vetvacc_v18_hybrid_map.html"

farms = pd.read_csv("data/model_outputs/farms_clustered_v16.csv")
assign = pd.read_csv("data/model_outputs/hybrid_assignments_v18.csv")
hubs = pd.read_csv("data/model_outputs/optimal_hubs_v17.csv")

# UAV stations
uav = pd.DataFrame([
    {"name": "Kayonza", "lat": -1.88, "lon": 30.52},
    {"name": "Muhanga", "lat": -2.08, "lon": 29.75}
])

# merge
df = farms.merge(assign, on="farm_id")

# base map
m = folium.Map(location=[-1.9, 30.0], zoom_start=8, tiles="cartodbpositron")

# ------------------------------
# HUBS
# ------------------------------
for _, row in hubs.iterrows():
    size = row["demand"] / 2000
    folium.CircleMarker(
        location=[row["latitude"], row["longitude"]],
        radius=size,
        color="black",
        fill=True,
        fill_opacity=0.7,
        popup=f"Hub {row['cluster_id']}<br>Demand: {row['demand']}"
    ).add_to(m)

# ------------------------------
# UAV STATIONS
# ------------------------------
for _, row in uav.iterrows():
    folium.Marker(
        location=[row["lat"], row["lon"]],
        icon=folium.Icon(color="red", icon="plane"),
        popup=row["name"]
    ).add_to(m)

# ------------------------------
# FARMS + CONNECTIONS
# ------------------------------
for _, row in df.iterrows():

    if row["mode"] == "CCH":
        color = "blue"
        hub = hubs.iloc[int(row["target"])]

        folium.PolyLine(
            locations=[
                [row["latitude"], row["longitude"]],
                [hub["latitude"], hub["longitude"]]
            ],
            color="blue",
            weight=1,
            opacity=0.4
        ).add_to(m)

    else:
        color = "red"
        station = uav[uav["name"] == row["target"]].iloc[0]

        folium.PolyLine(
            locations=[
                [row["latitude"], row["longitude"]],
                [station["lat"], station["lon"]]
            ],
            color="red",
            weight=1,
            opacity=0.6,
            dash_array="5,5"
        ).add_to(m)

    folium.CircleMarker(
        location=[row["latitude"], row["longitude"]],
        radius=2,
        color=color,
        fill=True,
        fill_opacity=0.7
    ).add_to(m)

# save
os.makedirs(os.path.dirname(OUT), exist_ok=True)
m.save(OUT)

print({"map": OUT})
