from __future__ import annotations
from pathlib import Path
import json, math
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / 'data' / 'live_monitoring'
OUT = ROOT / 'data' / 'model_outputs'
OUT.mkdir(parents=True, exist_ok=True)

UAV_CONFIG = {
    'fixed_stations_only': True,
    'stations': ['ZIP-KAYONZA','ZIP-MUHANGA'],
    # Synthetic/assumption default. Replace with validated Zipline operational limits.
    'service_radius_km_one_way': 85,
    'cruise_speed_kmh': 95,
    'launch_handling_minutes': 10,
    'recovery_handling_minutes': 8,
    'minimum_time_saved_minutes': 30,
    'cold_payload_capacity_doses': 650,
}

def haversine_km(lat1, lon1, lat2, lon2):
    R=6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2-lat1); dl = math.radians(lon2-lon1)
    a=math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(a))

def ground_travel_minutes(cluster, nearest_facility_distance_km):
    road_factor = {'good':0.85,'moderate':1.15,'poor':1.55}.get(cluster['road_quality'],1.2)
    remote_factor = {'peri_urban':0.85,'accessible_rural':1.1,'remote':1.6}.get(cluster['remoteness'],1.1)
    return nearest_facility_distance_km * 4.0 * road_factor * remote_factor

def estimate_uav_options(cluster, stations, uavs, ground_minutes):
    rows=[]
    for _, st in stations.iterrows():
        d = haversine_km(cluster['lat'], cluster['lon'], st['lat'], st['lon'])
        station_uavs = uavs[(uavs['station_id']==st['station_id']) & (uavs['availability']=='active')]
        if station_uavs.empty:
            continue
        max_radius = float(station_uavs['range_km'].max())
        capacity = float(station_uavs['cold_payload_capacity_doses'].sum())
        daily_flights = int(station_uavs.get('max_flights_per_day', pd.Series([0])).sum())
        flight_minutes = (d / UAV_CONFIG['cruise_speed_kmh']) * 60 + UAV_CONFIG['launch_handling_minutes'] + UAV_CONFIG['recovery_handling_minutes']
        time_saved = ground_minutes - flight_minutes
        reachable = (d <= max_radius) and (time_saved >= UAV_CONFIG['minimum_time_saved_minutes'])
        rows.append({
            'station_id': st['station_id'], 'station_name': st['station_name'], 'station_lat': st['lat'], 'station_lon': st['lon'],
            'distance_km': round(d,2), 'estimated_uav_minutes': round(flight_minutes,1), 'estimated_time_saved_minutes': round(time_saved,1),
            'reachable': bool(reachable), 'available_daily_flights': daily_flights, 'cold_payload_capacity_doses': int(capacity),
            'reachability_class': 'reachable' if reachable else ('range_limited' if d > max_radius else 'low_time_benefit')
        })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(['reachable','estimated_time_saved_minutes'], ascending=[False,False])

def score_cluster(cluster, nearest_facility, uav_possible, best_station, ground_minutes):
    access_risk = min(1.0, ground_minutes/180.0)
    equity_priority = float(cluster['equity_priority'])/2.0
    demand = float(cluster['farms_in_cluster'])
    baseline_score = 100 - 45*access_risk - 25*equity_priority
    cch_score = 55 + 20*min(demand/40,1) + 18*equity_priority - 0.12*ground_minutes
    station_bonus = 0 if not best_station else min(16, max(0, best_station.get('estimated_time_saved_minutes',0)/8))
    uav_score = 35 + 35*access_risk + 20*equity_priority + station_bonus + (15 if uav_possible else -35)
    combined_score = 50 + 22*access_risk + 22*equity_priority + 10*min(demand/40,1) + (8 if uav_possible else -20)
    scores = {'baseline':baseline_score, 'CCH':cch_score, 'UAV':uav_score, 'combined_CCH_UAV':combined_score}
    rec = max(scores, key=scores.get)
    return rec, scores, access_risk

def main():
    clusters = pd.read_csv(LIVE/'farm_clusters_live.csv')
    facilities = pd.read_csv(LIVE/'facilities_live.csv')
    uavs = pd.read_csv(LIVE/'uav_assets_live.csv')
    stations = pd.read_csv(LIVE/'zipline_stations_live.csv')
    farms = pd.read_csv(LIVE/'farms_live.csv')

    recs=[]; routes=[]; uav_reach=[]
    for _,cl in clusters.iterrows():
        fs = facilities[facilities['district'].isin([cl['district'],'Kigali'])].copy()
        fs['distance_km'] = fs.apply(lambda r: haversine_km(cl['lat'],cl['lon'],r['lat'],r['lon']), axis=1)
        nearest = fs.sort_values('distance_km').iloc[0].to_dict()
        ground_minutes = ground_travel_minutes(cl, nearest['distance_km'])

        opts = estimate_uav_options(cl, stations, uavs, ground_minutes)
        for _, opt in opts.iterrows():
            uav_reach.append({'cluster_id':cl['cluster_id'],'district':cl['district'],'lat':cl['lat'],'lon':cl['lon'],
                              'farms_in_cluster':cl['farms_in_cluster'], **opt.to_dict()})
        best_opt = opts.iloc[0].to_dict() if not opts.empty else None
        possible = bool(best_opt and best_opt['reachable'])
        best_station_id = best_opt['station_id'] if best_opt else None
        best_station_name = best_opt['station_name'] if best_opt else None
        best_dist = best_opt['distance_km'] if best_opt else None
        uav_minutes = best_opt['estimated_uav_minutes'] if best_opt else None
        time_saved = best_opt['estimated_time_saved_minutes'] if best_opt else None
        reach_class = best_opt['reachability_class'] if best_opt else 'no_station'

        rec,scores,access_risk = score_cluster(cl, nearest, possible, best_opt, ground_minutes)
        recs.append({'cluster_id':cl['cluster_id'],'district':cl['district'],'lat':cl['lat'],'lon':cl['lon'],'dominant_species':cl['dominant_species'],
                     'farms_in_cluster':cl['farms_in_cluster'],'remoteness':cl['remoteness'],'road_quality':cl['road_quality'],
                     'nearest_node_id':nearest['node_id'],'nearest_facility':nearest['facility_name'],'distance_to_nearest_km':round(nearest['distance_km'],2),
                     'estimated_ground_travel_minutes':round(ground_minutes,1),'access_risk_score':round(access_risk,3),
                     'uav_possible':possible,'best_zipline_station_id':best_station_id,'best_zipline_station':best_station_name,
                     'uav_distance_km':best_dist,'estimated_uav_minutes':uav_minutes,'estimated_time_saved_minutes':time_saved,
                     'uav_reachability_class':reach_class,
                     'recommended_intervention':rec, **{f'score_{k}':round(v,2) for k,v in scores.items()}})
        routes.append({'route_id':f"R-{nearest['node_id']}-{cl['cluster_id']}",'origin_node_id':nearest['node_id'],'origin_name':nearest['facility_name'],'destination_cluster_id':cl['cluster_id'],
                       'route_type':'ground','distance_km':round(nearest['distance_km'],2),'estimated_minutes':round(ground_minutes,1),'active_in_baseline':1})
        if best_opt is not None:
            routes.append({'route_id':f"UAV-{best_station_id}-{cl['cluster_id']}",'origin_node_id':best_station_id,'origin_name':best_station_name,'destination_cluster_id':cl['cluster_id'],
                           'route_type':'uav','distance_km':best_dist,'estimated_minutes':uav_minutes,'time_saved_minutes':time_saved,
                           'active_in_baseline':0,'reachable':possible,'reachability_class':reach_class})

    recdf=pd.DataFrame(recs)
    recdf.to_csv(OUT/'live_intervention_recommendations.csv', index=False)
    pd.DataFrame(routes).to_csv(OUT/'live_route_recommendations.csv', index=False)
    pd.DataFrame(uav_reach).to_csv(OUT/'zipline_cluster_reachability.csv', index=False)
    # Farm-level reachability joins farm points to cluster recommendations for farm maps.
    farm_map = farms.merge(recdf[['cluster_id','recommended_intervention','uav_possible','best_zipline_station','uav_reachability_class','access_risk_score']], on='cluster_id', how='left')
    farm_map.to_csv(OUT/'farm_level_map_points.csv', index=False)

    cchdf = recdf[recdf['recommended_intervention'].isin(['CCH','combined_CCH_UAV'])].copy()
    if cchdf.empty:
        cchdf = recdf.sort_values('score_CCH', ascending=False).head(6).copy()
    cchdf['cch_site_id'] = [f'CCH-{i:03d}' for i in range(1,len(cchdf)+1)]
    cchdf['priority_score'] = (cchdf['score_CCH']*0.55 + cchdf['access_risk_score']*45 + cchdf['farms_in_cluster']*0.4).round(2)
    cchdf[['cch_site_id','cluster_id','district','lat','lon','farms_in_cluster','dominant_species','remoteness','road_quality','priority_score','recommended_intervention','uav_possible','best_zipline_station']].to_csv(OUT/'live_cch_candidate_sites.csv', index=False)
    meta={'engine':'VetVacc V6 recommendation engine','recommendations':int(len(recdf)), 'cch_sites':int(len(cchdf)), 'routes':int(len(routes)),
          'uav_stations':'fixed Zipline stations only: Kayonza and Muhanga, approximate coordinates',
          'uav_reachable_clusters':int(recdf['uav_possible'].sum()), 'purpose':'Operational intervention recommendation for baseline/CCH/UAV/combined'}
    (OUT/'live_recommendation_metadata.json').write_text(json.dumps(meta,indent=2))
    print(json.dumps(meta,indent=2))

if __name__ == '__main__':
    main()
