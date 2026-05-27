import argparse, pandas as pd
from src.utils.io import read_csv, write_csv, write_json
from src.utils.validators import require_columns
def clean(use_synthetic=True):
    base='data/synthetic_test_data'
    farms=read_csv(f'{base}/annex04_farm_listing.csv'); facilities=read_csv(f'{base}/annex05_vendor_listing.csv'); routes=read_csv(f'{base}/routes.csv'); products=read_csv(f'{base}/vaccine_products.csv')
    require_columns(farms,['farm_id','district_id','lat','lon','cattle_count','pig_count','poultry_count'],'farms')
    farms=farms.drop_duplicates('farm_id').copy(); facilities=facilities.drop_duplicates('node_id').copy()
    farms['total_livestock_units']=farms['cattle_count']+farms['pig_count']+farms['poultry_count']/20
    farms['remoteness_class']=pd.cut(farms['travel_time_minutes'],[0,45,90,10000],labels=['near','moderate','remote'])
    facilities['has_cold_storage']=(facilities['cold_storage_equipment']!='None').astype(int)
    write_csv(farms,'data/processed/farms_clean.csv'); write_csv(facilities,'data/processed/facilities_clean.csv'); write_csv(routes,'data/processed/routes_clean.csv'); write_csv(products,'data/processed/vaccine_products_clean.csv')
    write_csv(farms[['farm_id','district_id']].merge(facilities[['node_id','district_id']],on='district_id',how='left'),'data/processed/linkage_keys.csv')
    write_json({'farms':len(farms),'facilities':len(facilities),'routes':len(routes),'products':len(products),'status':'ok'},'data/processed/etl_qc_summary.json')
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--use-synthetic',action='store_true'); clean(ap.parse_args().use_synthetic)
