import numpy as np
from src.utils.io import read_csv, write_csv
def run():
    log=read_csv('data/synthetic_test_data/logger_data.csv'); log['excursion']=((log.temperature_c<2)|(log.temperature_c>8)).astype(int)
    out=log.groupby('edge_id').agg(mean_temp=('temperature_c','mean'),excursion_hours=('excursion','sum'),n=('excursion','size')).reset_index(); out['exposure_score']=out.excursion_hours/out.n; out['r_edge']=np.exp(-1.2*out.exposure_score).round(3); write_csv(out,'data/model_inputs/route_reliability.csv')
    stor=read_csv('data/processed/facilities_clean.csv')[['node_id','district_id','has_cold_storage','backup_power','temperature_monitoring_device']]; stor['r_stor']=stor.apply(lambda r: round(0.55+0.25*r.has_cold_storage+0.1*(r.backup_power=='Yes')+0.1*(r.temperature_monitoring_device!='None'),3),axis=1); write_csv(stor,'data/model_inputs/storage_reliability.csv')
if __name__=='__main__': run()
