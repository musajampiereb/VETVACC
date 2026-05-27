import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

FARMS = "data/model_outputs/farms_clustered_v7.csv"
REC = "data/model_outputs/intervention_recommendations_v7.csv"
CCH = "data/model_outputs/optimal_cch_sites_v7.csv"

OUT = "reports/live_dashboard/vetvacc_v7_dashboard.html"

KAYONZA = (-1.88, 30.52)
MUHANGA = (-2.08, 29.76)

def run():
    farms = pd.read_csv(FARMS)
    rec = pd.read_csv(REC)
    cch = pd.read_csv(CCH)

    fig = go.Figure()

    # Farms
    fig.add_trace(go.Scattermapbox(
        lat=farms["latitude"],
        lon=farms["longitude"],
        mode="markers",
        marker=dict(size=5, opacity=0.5),
        name="Farms"
    ))

    # Clusters
    colors = {
        "Baseline":"gray",
        "CCH":"blue",
        "UAV":"green",
        "Combined":"red"
    }

    for label, sub in rec.groupby("recommended_intervention"):
        fig.add_trace(go.Scattermapbox(
            lat=sub["latitude"],
            lon=sub["longitude"],
            mode="markers",
            marker=dict(
                size=12,
                color=colors.get(label, "black"),
                opacity=0.85
            ),
            text=sub["cluster_id"],
            name=label
        ))

    # CCH hubs
    fig.add_trace(go.Scattermapbox(
        lat=cch["latitude"],
        lon=cch["longitude"],
        mode="markers",
        marker=dict(size=16, symbol="square", color="orange"),
        name="Selected CCH"
    ))

    # Zipline stations
    fig.add_trace(go.Scattermapbox(
        lat=[KAYONZA[0], MUHANGA[0]],
        lon=[KAYONZA[1], MUHANGA[1]],
        mode="markers+text",
        marker=dict(size=18, symbol="star", color="purple"),
        text=["Kayonza","Muhanga"],
        textposition="top right",
        name="Zipline Stations"
    ))

    fig.update_layout(
        mapbox_style="open-street-map",
        mapbox_zoom=7,
        mapbox_center={"lat": -1.95, "lon": 29.95},
        margin=dict(l=0,r=0,t=40,b=0),
        title="VetVacc V7 Dashboard"
    )

    counts = rec["recommended_intervention"].value_counts()

    summary = "<h2>VetVacc V7 Summary</h2>"
    summary += "<ul>"
    for k,v in counts.items():
        summary += f"<li>{k}: {v}</li>"
    summary += "</ul>"

    html = f"""
    <html>
    <head>
    <meta name='viewport' content='width=device-width, initial-scale=1'>
    <style>
    body{{margin:0;font-family:Arial}}
    .wrap{{display:grid;grid-template-columns:2fr 1fr;gap:10px;padding:10px}}
    .card{{padding:10px;border:1px solid #ddd;border-radius:8px}}
    @media(max-width:1000px){{.wrap{{grid-template-columns:1fr;}}}}
    </style>
    </head>
    <body>
    <div class='wrap'>
      <div class='card'>{fig.to_html(full_html=False, include_plotlyjs='cdn')}</div>
      <div class='card'>{summary}</div>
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
