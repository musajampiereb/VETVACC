from __future__ import annotations
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.offline import plot

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / 'data' / 'live_monitoring'
OUT = ROOT / 'data' / 'model_outputs'
DASH = ROOT / 'reports' / 'live_dashboard'
DASH.mkdir(parents=True, exist_ok=True)
DASH_FILE = DASH / 'vetvacc_v6_zipline_gis_dashboard.html'

THEME = {
    'bg': '#071826', 'panel': '#0d273a', 'panel2': '#123149', 'text': '#f5fbff',
    'muted': '#9fb6c8', 'line': '#25475e', 'green': '#37d45a', 'blue': '#4aa8ff',
    'purple': '#b55cff', 'red': '#ff4545', 'yellow': '#ffdc3d'
}

def load(name):
    p = OUT / name
    if not p.exists():
        raise FileNotFoundError(f'Missing {p}; run make live first.')
    return pd.read_csv(p)

def div(fig):
    fig.update_layout(paper_bgcolor=THEME['panel'], plot_bgcolor=THEME['panel'], font=dict(color=THEME['text']))
    return plot(fig, output_type='div', include_plotlyjs=False, config={'responsive': True, 'displaylogo': False})

def main():
    batches = load('live_batch_potency_status.csv')
    recs = load('live_intervention_recommendations.csv')
    alerts = load('live_alerts.csv') if (OUT/'live_alerts.csv').exists() else pd.DataFrame()
    optimal_cch = load('optimal_cch_sites.csv') if (OUT/'optimal_cch_sites.csv').exists() else load('live_cch_candidate_sites.csv')
    cch_assignments = load('optimal_cch_cluster_assignments.csv') if (OUT/'optimal_cch_cluster_assignments.csv').exists() else pd.DataFrame()
    routes = load('live_route_recommendations.csv')
    farm_points = load('farm_level_map_points.csv') if (OUT/'farm_level_map_points.csv').exists() else pd.read_csv(LIVE/'farms_live.csv')
    clusters = pd.read_csv(LIVE/'farm_clusters_live.csv')
    stations = pd.read_csv(LIVE/'zipline_stations_live.csv')
    reach = load('zipline_cluster_reachability.csv') if (OUT/'zipline_cluster_reachability.csv').exists() else pd.DataFrame()

    # Key performance indicators
    kpi_farms = len(farm_points)
    kpi_clusters = len(recs)
    kpi_uav = int(recs['uav_possible'].sum()) if 'uav_possible' in recs.columns else 0
    kpi_eff = int(batches['effective_doses_remaining'].sum()) if 'effective_doses_remaining' in batches.columns else 0
    kpi_alerts = len(alerts)
    kpi_opt_cch = len(optimal_cch)

    # Cluster reachability class for map: Kayonza only, Muhanga only, both, not reachable.
    cluster_class = []
    for _, row in recs.iterrows():
        cl = row['cluster_id']
        r = reach[(reach['cluster_id']==cl) & (reach['reachable']==True)] if not reach.empty else pd.DataFrame()
        stations_reached = set(r['station_id'].tolist()) if not r.empty else set()
        if stations_reached == {'ZIP-KAYONZA'}:
            klass = 'Reachable from Kayonza'
        elif stations_reached == {'ZIP-MUHANGA'}:
            klass = 'Reachable from Muhanga'
        elif {'ZIP-KAYONZA','ZIP-MUHANGA'}.issubset(stations_reached):
            klass = 'Reachable from both'
        else:
            klass = 'Not UAV reachable'
        cluster_class.append(klass)
    recs = recs.copy()
    recs['uav_reachability_group'] = cluster_class

    # Main GIS map: individual farms as small points; clusters as large circles/squares; Zipline stations as hexagons; CCH as squares; UAV routes as dashed lines.
    map_fig = go.Figure()
    # Farm points
    if {'lat','lon'}.issubset(farm_points.columns):
        farm_color = farm_points.get('recommended_intervention', pd.Series(['farm']*len(farm_points))).map({
            'baseline':'#9fb6c8','CCH':'#25c94a','UAV':'#4aa8ff','combined_CCH_UAV':'#b55cff'
        }).fillna('#9fb6c8')
        map_fig.add_trace(go.Scattermapbox(
            lat=farm_points['lat'], lon=farm_points['lon'], mode='markers', name='Specific farms',
            marker=dict(size=6, color=farm_color, opacity=0.82),
            text=farm_points.get('farm_id', pd.Series(['farm']*len(farm_points))),
            hovertemplate='Farm: %{text}<br>Lat: %{lat:.4f}<br>Lon: %{lon:.4f}<extra></extra>'
        ))
    # Clusters by reachability class; circles for single-station, squares for both, red circles for not reachable.
    color_map = {'Reachable from Kayonza':'#37d45a','Reachable from Muhanga':'#4aa8ff','Reachable from both':'#b55cff','Not UAV reachable':'#ff4545'}
    symbol_map = {'Reachable from Kayonza':'circle','Reachable from Muhanga':'circle','Reachable from both':'square','Not UAV reachable':'circle'}
    for klass, g in recs.groupby('uav_reachability_group'):
        map_fig.add_trace(go.Scattermapbox(
            lat=g['lat'], lon=g['lon'], mode='markers', name=klass,
            marker=dict(size=24, color=color_map.get(klass,'white'), symbol=symbol_map.get(klass,'circle'), opacity=0.55),
            text=g['cluster_id'],
            customdata=g[['district','farms_in_cluster','recommended_intervention','best_zipline_station']].values,
            hovertemplate='Cluster: %{text}<br>District: %{customdata[0]}<br>Farms: %{customdata[1]}<br>Recommendation: %{customdata[2]}<br>Best station: %{customdata[3]}<extra></extra>'
        ))
    # Optimal CCH sites as green squares
    if {'lat','lon'}.issubset(optimal_cch.columns) and not optimal_cch.empty:
        map_fig.add_trace(go.Scattermapbox(
            lat=optimal_cch['lat'], lon=optimal_cch['lon'], mode='markers+text', name='Optimal CCH site (MILP)',
            marker=dict(size=19, color='#25c94a', symbol='square', opacity=0.95),
            text=optimal_cch.get('cch_site_id', optimal_cch.get('cluster_id')), textposition='top right',
            hovertemplate='Optimal CCH: %{text}<br>Lat: %{lat:.4f}<br>Lon: %{lon:.4f}<extra></extra>'
        ))
    # Zipline stations
    map_fig.add_trace(go.Scattermapbox(
        lat=stations['lat'], lon=stations['lon'], mode='markers+text', name='Zipline station',
        marker=dict(size=23, color='#ffdc3d', symbol='circle', opacity=1), text=stations['station_name'], textposition='bottom right',
        hovertemplate='%{text}<br>Approx. station coordinate<br>Lat: %{lat:.4f}<br>Lon: %{lon:.4f}<extra></extra>'
    ))
    # UAV routes from fixed stations to reachable clusters
    for _, r in routes[(routes['route_type']=='uav') & (routes.get('reachable', True)==True)].head(80).iterrows():
        st = stations[stations['station_id']==r['origin_node_id']]
        cl = clusters[clusters['cluster_id']==r['destination_cluster_id']]
        if st.empty or cl.empty:
            continue
        map_fig.add_trace(go.Scattermapbox(
            lat=[st.iloc[0]['lat'], cl.iloc[0]['lat']], lon=[st.iloc[0]['lon'], cl.iloc[0]['lon']], mode='lines',
            line=dict(width=2, color='#ffdc3d'), name='UAV route', showlegend=False,
            hovertemplate=f"{r['origin_name']} → {r['destination_cluster_id']}<br>{r['distance_km']} km; {r['estimated_minutes']} min<extra></extra>"
        ))
    map_fig.update_layout(
        mapbox_style='open-street-map', mapbox=dict(center=dict(lat=-1.95,lon=30.05), zoom=7), height=640, autosize=True,
        title='Rwanda pilot districts: farm points, cluster decision units, Zipline reachability, optimal CCH sites and UAV routes',
        margin=dict(l=0,r=0,t=45,b=0), legend=dict(bgcolor='rgba(7,24,38,0.65)')
    )

    # Other figures
    reach_counts = recs['uav_reachability_group'].value_counts().rename_axis('reachability').reset_index(name='clusters')
    fig_reach = px.pie(reach_counts, names='reachability', values='clusters', hole=0.55, title='UAV reachability summary by cluster')
    fig_reach.update_traces(marker=dict(colors=[color_map.get(x,'#999') for x in reach_counts['reachability']]))
    fig_district = px.bar(
        recs.assign(uav_reachable_pct=lambda d: d['uav_possible'].astype(int)*100).groupby('district', as_index=False)['uav_possible'].mean().assign(reachable_pct=lambda d: d['uav_possible']*100).sort_values('reachable_pct'),
        x='reachable_pct', y='district', orientation='h', title='UAV-reachable clusters by district (%)', range_x=[0,100]
    )
    fig_cch = px.bar(optimal_cch.sort_values('priority_score', ascending=False).head(15), x='cch_site_id', y='priority_score', color='district', title='Optimal CCH sites selected by MILP')
    fig_status = px.bar(batches.groupby(['product_id','potency_status'], as_index=False)['remaining_doses'].sum(), x='product_id', y='remaining_doses', color='potency_status', title='Live batch potency status')
    fig_uav = px.scatter(recs, x='estimated_ground_travel_minutes', y='estimated_time_saved_minutes', color='uav_reachability_group', size='farms_in_cluster', hover_name='cluster_id', title='UAV value: ground travel time vs time saved')

    alerts_html = '<p>No active alerts.</p>' if alerts.empty else alerts.head(25).to_html(index=False, classes='table')
    cch_table = optimal_cch.sort_values('priority_score', ascending=False).head(20).to_html(index=False, classes='table')
    rec_table = recs.sort_values(['district','access_risk_score'], ascending=[True,False]).head(60).to_html(index=False, classes='table')
    farm_table = farm_points.head(80).to_html(index=False, classes='table')

    html = f"""
<!doctype html>
<html>
<head>
<meta charset='utf-8'>
<title>VetVacc V6.1 – Responsive Optimal CCH Placement & UAV Delivery</title>
<script src='https://cdn.plot.ly/plotly-2.30.0.min.js'></script>
<style>
:root {{ --bg:{THEME['bg']}; --panel:{THEME['panel']}; --panel2:{THEME['panel2']}; --text:{THEME['text']}; --muted:{THEME['muted']}; --line:{THEME['line']}; }}
* {{ box-sizing:border-box; min-width:0; }}
html, body {{ margin:0; width:100%; max-width:100%; overflow-x:hidden; font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif; background:var(--bg); color:var(--text); }}
.layout {{ display:grid; grid-template-columns:minmax(190px,230px) minmax(0,1fr); min-height:100vh; width:100%; max-width:100vw; overflow-x:hidden; }}
aside {{ background:#061320; border-right:1px solid var(--line); padding:16px 12px; position:sticky; top:0; height:100vh; overflow-y:auto; }}
.logo {{ font-weight:800; font-size:21px; margin-bottom:18px; }}
.nav a {{ display:block; color:var(--text); text-decoration:none; padding:10px 10px; border-radius:9px; margin:4px 0; font-size:14px; }} .nav a:hover,.nav a.active {{ background:#123f64; }}
main {{ padding:0; max-width:100%; overflow-x:hidden; }}
header {{ padding:14px 18px; border-bottom:1px solid var(--line); background:#071b2a; display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }}
h1 {{ margin:0; font-size:clamp(20px,2.1vw,28px); line-height:1.15; }} .subtitle {{ color:var(--muted); margin-top:5px; font-size:clamp(12px,1.2vw,15px); }} .live {{ background:#16a34a; color:white; padding:8px 13px; border-radius:999px; font-weight:800; white-space:nowrap; }}
section {{ padding:14px 16px; max-width:100%; overflow-x:hidden; }}
.grid {{ display:grid; gap:12px; width:100%; max-width:100%; }} .kpis {{ grid-template-columns:repeat(auto-fit,minmax(135px,1fr)); }} .two {{ grid-template-columns:minmax(0,1.25fr) minmax(280px,.75fr); }} .three {{ grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); }}
.card {{ background:linear-gradient(180deg,var(--panel2),var(--panel)); border:1px solid var(--line); border-radius:12px; padding:14px; box-shadow:0 10px 30px rgba(0,0,0,.23); max-width:100%; overflow:hidden; }}
.card .plotly-graph-div {{ width:100% !important; max-width:100% !important; }}
.js-plotly-plot, .plot-container, .svg-container {{ max-width:100% !important; }}
.kpi {{ font-size:clamp(23px,2.4vw,31px); font-weight:850; }} .label {{ color:var(--muted); font-size:13px; margin-top:5px; }}
.table {{ border-collapse:collapse; width:100%; min-width:720px; font-size:12px; }} .table th,.table td {{ border-bottom:1px solid var(--line); padding:7px; text-align:left; white-space:nowrap; }} .table th {{ color:#d6e9f8; background:#0b2133; }}
#alerts .card, #exports .card, #cch .card {{ overflow-x:auto; }}
.note {{ color:var(--muted); line-height:1.45; }} .legend-dot {{ display:inline-block; width:12px; height:12px; border-radius:50%; margin-right:6px; }}
@media (max-width:1200px) {{ .two {{ grid-template-columns:1fr; }} .layout {{ grid-template-columns:200px minmax(0,1fr); }} }}
@media (max-width:760px) {{ .layout {{ display:block; }} aside {{ position:relative; height:auto; }} .nav {{ display:grid; grid-template-columns:repeat(2,1fr); gap:4px; }} section {{ padding:10px; }} header {{ padding:12px; }} .card {{ padding:10px; }} }}
</style>
</head>
<body>
<div class='layout'>
<aside>
<div class='logo'>💉 VetVacc V6</div>
<div class='nav'>
<a class='active' href='#overview'>Overview</a><a href='#map'>Clusters & Farms</a><a href='#uav'>UAV Coverage</a><a href='#cch'>CCH Optimization</a><a href='#potency'>Potency</a><a href='#alerts'>Alerts</a><a href='#exports'>Data & Exports</a>
</div>
<div class='card' style='margin-top:18px'><strong>Fixed UAV stations</strong><p class='note'>Kayonza and Muhanga Zipline stations are modelled using approximate coordinates. Replace with exact GPS when available.</p></div>
</aside>
<main>
<header><div><h1>VetVacc V6.1 – Responsive Optimal CCH Placement & UAV Delivery</h1><div class='subtitle'>Live Monitoring • MILP CCH Optimization • Farm-Level Maps • Zipline Kayonza & Muhanga Stations</div></div><div><span class='live'>LIVE</span></div></header>
<section id='overview'>
<div class='grid kpis'>
<div class='card'><div class='kpi'>{kpi_farms:,}</div><div class='label'>Specific farm points</div></div>
<div class='card'><div class='kpi'>{kpi_clusters:,}</div><div class='label'>Farm clusters</div></div>
<div class='card'><div class='kpi'>{kpi_uav:,}</div><div class='label'>UAV-reachable clusters</div></div>
<div class='card'><div class='kpi'>{kpi_opt_cch:,}</div><div class='label'>Optimal CCH sites</div></div>
<div class='card'><div class='kpi'>{kpi_eff:,}</div><div class='label'>Effective doses remaining</div></div>
<div class='card'><div class='kpi'>{kpi_alerts:,}</div><div class='label'>Active alerts</div></div>
</div>
</section>
<section id='map'><div class='card'>{div(map_fig)}</div></section>
<section id='uav'><div class='grid two'><div class='card'>{div(fig_reach)}</div><div class='card'>{div(fig_district)}</div></div><div class='card' style='margin-top:14px'>{div(fig_uav)}</div></section>
<section id='cch'><div class='card'>{div(fig_cch)}</div><div class='card' style='margin-top:14px'><h2>Optimal CCH Sites (MILP)</h2>{cch_table}</div></section>
<section id='potency'><div class='card'>{div(fig_status)}</div></section>
<section id='alerts'><div class='card'><h2>Operational Alerts</h2>{alerts_html}</div></section>
<section id='exports'><div class='grid two'><div class='card'><h2>Cluster Recommendations</h2>{rec_table}</div><div class='card'><h2>Farm Map Points</h2>{farm_table}</div></div></section>
</main></div>
</body></html>
"""
    DASH_FILE.write_text(html, encoding='utf-8')
    # Backward-compatible copy for older instructions.
    (DASH/'vetvacc_v4_live_monitoring_dashboard.html').write_text(html, encoding='utf-8')
    for fname in ['farm_level_map_points.csv','zipline_cluster_reachability.csv','live_intervention_recommendations.csv','optimal_cch_sites.csv','optimal_cch_cluster_assignments.csv','live_route_recommendations.csv','live_alerts.csv']:
        src = OUT/fname
        if src.exists():
            (DASH/fname).write_text(src.read_text())
    print(f'Wrote {DASH_FILE}')

if __name__ == '__main__':
    main()
