import pandas as pd, json
from src.utils.io import write_csv, write_json, p
def run():
    df=pd.DataFrame([('baseline','Current system',0,0,1.0),('cch','Community cooling hubs',1,0,1.18),('uav','Drone-supported delivery',0,1,1.12),('combined','CCH plus UAV',1,1,1.35)],columns=['scenario_id','description','cch_enabled','uav_enabled','effective_dose_multiplier'])
    write_csv(df,'data/model_inputs/scenario_registry.csv'); outdir=p('data/model_inputs/scenario_inputs'); outdir.mkdir(parents=True,exist_ok=True)
    for _,r in df.iterrows(): (outdir/f'{r.scenario_id}.json').write_text(json.dumps(r.to_dict(),indent=2))
    write_json({'scenarios':df.scenario_id.tolist()},'data/model_inputs/scenario_metadata.json')
if __name__=='__main__': run()
