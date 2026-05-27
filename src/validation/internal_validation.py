import pandas as pd
from src.utils.io import read_csv, write_csv
def run():
    res=read_csv('data/model_outputs/scenario_results.csv'); write_csv(pd.DataFrame([{'check':'no_negative_effective_doses','passed':bool((res.effective_doses>=0).all())},{'check':'all_scenarios_present','passed':res.scenario_id.nunique()>=4},{'check':'unmet_demand_nonnegative','passed':bool((res.unmet_demand>=0).all())}]),'data/model_outputs/internal_validation_results.csv')
if __name__=='__main__': run()
