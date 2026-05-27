import os
from pathlib import Path
import pandas as pd
import folium
from folium.plugins import Fullscreen, MiniMap, MeasureControl, MarkerCluster

BASE = "data/rwanda_real"
DISTRICTS = f"{BASE}/integrated_rwanda_inputs.csv"
FACILITIES = f"{BASE}/facilities_real.csv"
FARMS = f"{BASE}/farms_real.csv"

OUT = "reports/live_dashboard/vetvacc_v14_live_gis_national_map.html"

def safe_read(path):
    return pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()

def priority_color(score):
    if score >= 80:
        return "red"
    elif score >= 60:
        return "orange"
    elif score >= 40:
        return "blue"
    return "green"

def run():
    districts = safe_read(DISTRICTS)
    facilities = safe_read(FACILITIES)
    farms = safe_read(FARMS)

    m = folium.Map(
        location=[-1.94, 29.88],
        zoom_start=8,
        tiles="CartoDB positron",
        control_scale=True
    )

    Fullscreen().add_to(m)
    MiniMap(toggle_display=True).add_to(m)
    MeasureControl(primary_length_unit="kilometers").add_to(m)

    district_layer = folium.FeatureGroup(name="District intelligence", show=True)
    facility_layer = folium.FeatureGroup(name="Facilities", show=True)
    farm_layer = folium.FeatureGroup(name="Farm points", show=False)

    # District bubbles
    for _, row in districts.iterrows():
        score = float(row.get("annual_vaccine_demand", 0))
        outage = float(row.get("monthly_outage_events", 0))
        radius = max(8, min(28, score / 300))

        # proxy priority score
        priority = min(100, (outage * 5) + (score / 200))
        color = priority_color(priority)

        popup = f"""
        <b>{row['district']}</b><br>
        Province: {row['province']}<br>
        Annual demand: {int(score)}<br>
        Outage events/month: {row.get('monthly_outage_events',0)}<br>
        Mean outage hours: {row.get('mean_outage_hours',0)}<br>
        Priority score: {round(priority,1)}
        """

        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=radius,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.72,
            weight=2,
            popup=folium.Popup(popup, max_width=320),
            tooltip=row["district"]
        ).add_to(district_layer)

    # Facilities
    for _, row in facilities.iterrows():
        icon_color = "blue"
        icon = "building"

        if row["type"] == "agrovet":
            icon_color = "green"
            icon = "plus"
        elif row["type"] == "district_store":
            icon_color = "purple"
            icon = "home"

        folium.Marker(
            location=[row["latitude"], row["longitude"]],
            icon=folium.Icon(color=icon_color, icon=icon, prefix="fa"),
            popup=f"""
            <b>{row['facility_id']}</b><br>
            District: {row['district']}<br>
            Type: {row['type']}
            """
        ).add_to(facility_layer)

    # Farms
    cluster = MarkerCluster(name="Farms").add_to(farm_layer)
    for _, row in farms.iterrows():
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=2,
            color="#333333",
            fill=True,
            fill_opacity=0.45,
            popup=f"""
            <b>{row['farm_id']}</b><br>
            District: {row['district']}<br>
            Species: {row['species']}<br>
            Herd size: {row['herd_size']}
            """
        ).add_to(cluster)

    district_layer.add_to(m)
    facility_layer.add_to(m)
    farm_layer.add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)

    title = """
    <div style="
      position: fixed;
      top: 10px;
      left: 50px;
      z-index: 9999;
      background: white;
      padding: 14px 16px;
      border-radius: 12px;
      box-shadow: 0 3px 10px rgba(0,0,0,0.25);
      max-width: 520px;
      font-family: Arial;">
      <h3 style="margin:0;">VetVacc V14 Live GIS National Map</h3>
      <p style="margin:6px 0 0 0;font-size:13px;">
      National Rwanda map with district intelligence, facilities, and farm layers.
      Bubble size = demand. Color = priority.
      </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(title))

    Path(OUT).parent.mkdir(parents=True, exist_ok=True)
    m.save(OUT)

    print({"dashboard": OUT})

if __name__ == "__main__":
    run()
