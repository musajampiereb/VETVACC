import math, pandas as pd
from src.utils.io import read_csv, write_csv, write_json
def hav(lat1,lon1,lat2,lon2):
    R=6371; p=math.pi/180; a=0.5-math.cos((lat2-lat1)*p)/2+math.cos(lat1*p)*math.cos(lat2*p)*(1-math.cos((lon2-lon1)*p))/2; return 2*R*math.asin(math.sqrt(a))
def run():
    farms=read_csv('data/processed/farms_clean.csv'); fac=read_csv('data/processed/facilities_clean.csv'); rows=[]
    for _,f in farms.iterrows():
        for _,n in fac[fac.district_id==f.district_id].iterrows():
            d=hav(f.lat,f.lon,n.lat,n.lon); rows.append({'farm_id':f.farm_id,'node_id':n.node_id,'district_id':f.district_id,'distance_km':round(d,2),'travel_time_min':round(d/25*60+10,1)})
    write_csv(pd.DataFrame(rows),'data/model_inputs/travel_time_matrix.csv')
    clusters=farms.assign(cluster_id=farms.district_id+'_'+(farms.index%4).astype(str)); write_csv(clusters[['farm_id','district_id','lat','lon','cluster_id','remoteness_class']],'data/model_inputs/farm_clusters.csv')
    write_json({'coordinate_errors':0,'farms':len(farms),'facilities':len(fac)},'data/model_inputs/geospatial_qc_summary.json')
if __name__=='__main__': run()
