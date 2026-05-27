from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data' / 'live_monitoring'
OUT.mkdir(parents=True, exist_ok=True)

DISTRICTS = {
    'Rwamagana': (-1.9487, 30.4347),
    'Nyagatare': (-1.2976, 30.3276),
    'Bugesera': (-2.1536, 30.1463),
    'Musanze': (-1.4998, 29.6340),
    'Huye': (-2.5967, 29.7394),
    'Rubavu': (-1.6792, 29.2568),
}
PRODUCTS = [
    # Ea in J/mol; half-life days at ref is a simplifying parameter to calibrate potency loss
    ('FMD_Cattle', 'Foot and Mouth Disease', 'Cattle', 80000, 5.0, 277.15, 70, True, 2, 8),
    ('RVF_Cattle', 'Rift Valley Fever', 'Cattle', 76000, 5.0, 277.15, 85, True, 2, 8),
    ('ND_Poultry', 'Newcastle Disease', 'Poultry', 68000, 5.0, 277.15, 55, False, 2, 8),
    ('SE_Pigs', 'Swine Erysipelas', 'Pigs', 72000, 5.0, 277.15, 75, True, 2, 8),
]

def jitter(center, km=12, n=1, rng=None):
    rng = rng or np.random.default_rng(42)
    lat, lon = center
    # Rwanda degree approx; enough for synthetic map
    return lat + rng.normal(0, km/111, n), lon + rng.normal(0, km/(111*np.cos(np.deg2rad(lat))), n)

def main(seed: int = 2026):
    rng = np.random.default_rng(seed)
    today = datetime(2026, 4, 25, 8, 0)

    districts = []
    for i,(d,(lat,lon)) in enumerate(DISTRICTS.items(),1):
        districts.append({'district_id': f'D{i:02d}', 'district': d, 'lat': lat, 'lon': lon,
                          'pilot_priority': 'primary' if d=='Rwamagana' else 'comparison',
                          'terrain': {'Musanze':'highland','Rubavu':'lake/highland','Nyagatare':'lowland','Bugesera':'lowland','Huye':'mixed','Rwamagana':'mixed'}[d]})
    pd.DataFrame(districts).to_csv(OUT/'rwanda_pilot_districts.csv', index=False)

    farms=[]
    farm_clusters=[]
    farm_id=1
    cluster_id=1
    for d,(lat,lon) in DISTRICTS.items():
        for c in range(8):
            clat, clon = jitter((lat,lon), km=rng.uniform(4,20), n=1, rng=rng)
            species = rng.choice(['Cattle','Poultry','Pigs','Mixed'], p=[0.38,0.27,0.18,0.17])
            remoteness = rng.choice(['peri_urban','accessible_rural','remote'], p=[0.25,0.5,0.25])
            road = rng.choice(['good','moderate','poor'], p=[0.35,0.45,0.20])
            farm_clusters.append({'cluster_id': f'CL{cluster_id:03d}', 'district': d, 'lat': float(clat[0]), 'lon': float(clon[0]),
                                  'dominant_species': species, 'remoteness': remoteness, 'road_quality': road,
                                  'farms_in_cluster': int(rng.integers(8,45)), 'equity_priority': int(remoteness=='remote') + int(road=='poor')})
            for k in range(int(rng.integers(5,16))):
                flat, flon = jitter((float(clat[0]), float(clon[0])), km=rng.uniform(0.5,4), n=1, rng=rng)
                cattle = int(max(0, rng.poisson(8 if species in ['Cattle','Mixed'] else 1)))
                pigs = int(max(0, rng.poisson(5 if species in ['Pigs','Mixed'] else 1)))
                poultry = int(max(0, rng.poisson(140 if species in ['Poultry','Mixed'] else 15)))
                farms.append({'farm_id': f'F{farm_id:05d}', 'cluster_id': f'CL{cluster_id:03d}', 'district': d,
                              'lat': float(flat[0]), 'lon': float(flon[0]), 'cattle': cattle, 'pigs': pigs, 'poultry': poultry,
                              'farm_type': rng.choice(['Subsistence','Semi-commercial','Commercial'], p=[0.55,0.35,0.10]),
                              'electricity_access': rng.choice(['Always','Sometimes','No'], p=[0.30,0.45,0.25]),
                              'nearest_vaccine_source_minutes': int(rng.integers(15,180))})
                farm_id += 1
            cluster_id += 1
    pd.DataFrame(farms).to_csv(OUT/'farms_live.csv', index=False)
    pd.DataFrame(farm_clusters).to_csv(OUT/'farm_clusters_live.csv', index=False)

    facilities=[]
    node_counter=1
    # Central store in Kigali
    facilities.append({'node_id':'N000','facility_name':'Central Veterinary Vaccine Store - Kigali','district':'Kigali','type':'central_store','lat':-1.9441,'lon':30.0619,'storage_capacity_doses':180000,'has_refrigerator':1,'has_cold_room':1,'has_backup_power':1,'temperature_monitoring':'continuous_logger','power_reliability':'high'})
    for d,(lat,lon) in DISTRICTS.items():
        for typ in ['district_store','agrovet','veterinary_clinic']:
            n = 1 if typ=='district_store' else 3
            for _ in range(n):
                xlat,xlon = jitter((lat,lon), km=rng.uniform(1,14), n=1, rng=rng)
                facilities.append({'node_id':f'N{node_counter:03d}','facility_name':f'{d} {typ.replace("_"," ").title()} {node_counter}','district':d,'type':typ,
                                   'lat':float(xlat[0]),'lon':float(xlon[0]),'storage_capacity_doses':int(rng.integers(4000,35000)),
                                   'has_refrigerator':int(rng.random()>0.08),'has_cold_room':int(typ=='district_store' and rng.random()>0.45),
                                   'has_backup_power':int(rng.random()>0.45),'temperature_monitoring':rng.choice(['none','thermometer','manual_log','continuous_logger'], p=[0.08,0.25,0.42,0.25]),
                                   'power_reliability':rng.choice(['high','medium','low'], p=[0.3,0.5,0.2])})
                node_counter += 1
    pd.DataFrame(facilities).to_csv(OUT/'facilities_live.csv', index=False)

    products=[]
    for row in PRODUCTS:
        products.append({'product_id':row[0],'product_name':row[1],'target_species':row[2],'activation_energy_j_mol':row[3],
                         'reference_temp_c':row[4],'reference_temp_k':row[5],'half_life_days_at_ref':row[6],
                         'freeze_sensitive':row[7],'min_temp_c':row[8],'max_temp_c':row[9], 'minimum_potency_threshold':0.80})
    pd.DataFrame(products).to_csv(OUT/'vaccine_products_live.csv', index=False)

    batches=[]
    scans=[]
    temps=[]
    batch_counter=1
    prod_ids=[p[0] for p in PRODUCTS]
    for prod in prod_ids:
        for b in range(5):
            bid=f'B{batch_counter:05d}'
            arrival = today - timedelta(days=int(rng.integers(1,28)))
            qty = int(rng.integers(2000,12000))
            batches.append({'batch_id':bid,'product_id':prod,'lot_number':f'LOT-{prod}-{batch_counter:03d}','imported_doses':qty,'remaining_doses':qty-int(rng.integers(0,qty//5+1)),
                            'manufacturer':rng.choice(['RegionalVetBio','GlobalVet','RAB-Partner','PrivateImporter']),'arrival_time':arrival.isoformat(),
                            'expiry_date':(arrival+timedelta(days=int(rng.integers(120,540)))).date().isoformat(),'current_node_id':'N000','batch_status':'in_cold_chain'})
            # scans: intake then randomly through nodes
            scans.append({'scan_id':f'SCN{len(scans)+1:06d}','timestamp':arrival.isoformat(),'batch_id':bid,'event_type':'central_intake','from_node_id':'import','to_node_id':'N000','quantity_doses':qty,'operator':'central_store_user','scanner_id':'QR-INTAKE-01','notes':'Imported batch scanned into central cold chain'})
            route_nodes = rng.choice([f'N{i:03d}' for i in range(1,node_counter)], size=int(rng.integers(1,4)), replace=False)
            current='N000'
            qty_remaining=qty
            t=arrival+timedelta(hours=int(rng.integers(8,72)))
            for node in route_nodes:
                q=int(qty_remaining*rng.uniform(0.35,0.85))
                scans.append({'scan_id':f'SCN{len(scans)+1:06d}','timestamp':t.isoformat(),'batch_id':bid,'event_type':'dispatch_or_transfer','from_node_id':current,'to_node_id':node,'quantity_doses':q,'operator':'logistics_team','scanner_id':rng.choice(['QR-MOBILE-01','QR-MOBILE-02','QR-STORE-01']),'notes':'Handover scan'})
                # temperature stream every 2h between route transfers + storage
                hours=int(rng.integers(10,80))
                base = rng.normal(5.5,1.0)
                if rng.random()<0.35: base += rng.uniform(4,10) # excursion risk
                for h in range(0,hours,2):
                    temp = base + rng.normal(0,1.2)
                    # occasional freezing or heat spike
                    if rng.random()<0.02: temp = rng.choice([-1.0, 14.0, 18.0])
                    temps.append({'reading_id':f'TMP{len(temps)+1:07d}','timestamp':(t+timedelta(hours=h)).isoformat(),'batch_id':bid,'node_id':node,'route_segment':f'{current}->{node}','temperature_c':round(float(temp),2),'logger_id':f'LOG-{rng.integers(1,12):02d}','source':'synthetic_logger'})
                current=node; qty_remaining-=q; t += timedelta(hours=hours)
            batch_counter+=1
    pd.DataFrame(batches).to_csv(OUT/'vaccine_batches_live.csv', index=False)
    pd.DataFrame(scans).to_csv(OUT/'scan_events_live.csv', index=False)
    pd.DataFrame(temps).to_csv(OUT/'temperature_stream_live.csv', index=False)

    # Fixed real-world UAV launch infrastructure: approximate Zipline station coordinates.
    # These are intentionally model parameters and can be replaced by exact coordinates later.
    zipline_stations = pd.DataFrame([
        {'station_id':'ZIP-KAYONZA','station_name':'Zipline Kayonza Station','district':'Kayonza','lat':-1.9048,'lon':30.4643,
         'operator':'Zipline','status':'active','assumption':'approximate coordinate; replace with exact GPS when available'},
        {'station_id':'ZIP-MUHANGA','station_name':'Zipline Muhanga Station','district':'Muhanga','lat':-2.0075,'lon':29.7741,
         'operator':'Zipline','status':'active','assumption':'approximate coordinate; replace with exact GPS when available'},
    ])
    zipline_stations.to_csv(OUT/'zipline_stations_live.csv', index=False)

    # UAV operational assumptions are simplified synthetic defaults for veterinary vaccine modelling.
    uavs = pd.DataFrame([
        {'uav_id':'UAV-KAY-01','station_id':'ZIP-KAYONZA','payload_kg':3.0,'range_km':85,'cold_payload_capacity_doses':650,'availability':'active','max_flights_per_day':30},
        {'uav_id':'UAV-KAY-02','station_id':'ZIP-KAYONZA','payload_kg':3.0,'range_km':85,'cold_payload_capacity_doses':650,'availability':'active','max_flights_per_day':30},
        {'uav_id':'UAV-MUH-01','station_id':'ZIP-MUHANGA','payload_kg':3.0,'range_km':85,'cold_payload_capacity_doses':650,'availability':'active','max_flights_per_day':30},
        {'uav_id':'UAV-MUH-02','station_id':'ZIP-MUHANGA','payload_kg':3.0,'range_km':85,'cold_payload_capacity_doses':650,'availability':'active','max_flights_per_day':30},
    ])
    uavs.to_csv(OUT/'uav_assets_live.csv', index=False)

    # disruptions and outages
    disruptions=[]
    for d in DISTRICTS:
        for day in range(21):
            if rng.random() < 0.25:
                disruptions.append({'disruption_id':f'DIS{len(disruptions)+1:05d}','district':d,'start_time':(today+timedelta(days=day)).isoformat(),
                                    'duration_hours':int(rng.integers(2,24)),'type':rng.choice(['power_outage','road_closure','heavy_rain','equipment_failure'], p=[0.45,0.2,0.25,0.1]),
                                    'severity':rng.choice(['low','medium','high'], p=[0.3,0.45,0.25])})
    pd.DataFrame(disruptions).to_csv(OUT/'disruptions_live.csv', index=False)

    print(f'Generated V6 live synthetic data in {OUT}')

if __name__ == '__main__':
    main()
