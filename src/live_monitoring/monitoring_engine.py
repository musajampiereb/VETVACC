from __future__ import annotations
from pathlib import Path
import json
import math
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / 'data' / 'live_monitoring'
OUT = ROOT / 'data' / 'model_outputs'
OUT.mkdir(parents=True, exist_ok=True)
R = 8.314462618  # J/mol/K

def read_csv(name: str) -> pd.DataFrame:
    p = LIVE / name
    if not p.exists():
        raise FileNotFoundError(f'Missing {p}. Run make live_data first.')
    return pd.read_csv(p)

def arrhenius_relative_rate(temp_c: float, ea_j_mol: float, ref_temp_k: float) -> float:
    """Relative degradation rate versus reference temperature using Arrhenius relationship."""
    t_k = temp_c + 273.15
    # k(T) / k(Tref) = exp[-Ea/R * (1/T - 1/Tref)]
    return float(math.exp((-ea_j_mol / R) * ((1.0 / t_k) - (1.0 / ref_temp_k))))

def potency_from_stream(temp_df: pd.DataFrame, prod: dict) -> dict:
    if temp_df.empty:
        return {'potency_retained': 1.0, 'thermal_equivalent_days': 0.0, 'hours_out_of_range': 0.0, 'freeze_events': 0, 'heat_events': 0}
    x = temp_df.sort_values('timestamp').copy()
    x['timestamp'] = pd.to_datetime(x['timestamp'])
    x['dt_hours'] = x['timestamp'].diff().dt.total_seconds().div(3600).fillna(2.0).clip(lower=0.25, upper=24)
    min_t, max_t = prod['min_temp_c'], prod['max_temp_c']
    x['out_of_range'] = (x['temperature_c'] < min_t) | (x['temperature_c'] > max_t)
    x['freeze_event'] = x['temperature_c'] < 0
    x['heat_event'] = x['temperature_c'] > max_t
    rel = [arrhenius_relative_rate(t, prod['activation_energy_j_mol'], prod['reference_temp_k']) for t in x['temperature_c']]
    x['relative_rate'] = rel
    equiv_days = float((x['relative_rate'] * x['dt_hours']).sum() / 24.0)
    half_life = float(prod['half_life_days_at_ref'])
    # exponential decay calibrated to product half-life at reference temperature
    potency = float(np.exp(-np.log(2) * equiv_days / max(half_life, 0.01)))
    if bool(prod.get('freeze_sensitive', False)) and x['freeze_event'].any():
        potency *= 0.75  # conservative penalty; real products should use product-specific freeze damage rule
    return {
        'potency_retained': max(0.0, min(1.0, potency)),
        'thermal_equivalent_days': equiv_days,
        'hours_out_of_range': float((x['out_of_range'] * x['dt_hours']).sum()),
        'freeze_events': int(x['freeze_event'].sum()),
        'heat_events': int(x['heat_event'].sum()),
    }

def main():
    batches = read_csv('vaccine_batches_live.csv')
    products = read_csv('vaccine_products_live.csv').set_index('product_id')
    scans = read_csv('scan_events_live.csv')
    temps = read_csv('temperature_stream_live.csv')
    facilities = read_csv('facilities_live.csv')
    disruptions = read_csv('disruptions_live.csv') if (LIVE/'disruptions_live.csv').exists() else pd.DataFrame()

    records = []
    for _, b in batches.iterrows():
        prod = products.loc[b['product_id']].to_dict()
        tdf = temps[temps['batch_id'] == b['batch_id']]
        summary = potency_from_stream(tdf, prod)
        last_scan = scans[scans['batch_id'] == b['batch_id']].sort_values('timestamp').tail(1)
        current_node = last_scan['to_node_id'].iloc[0] if not last_scan.empty else b.get('current_node_id','unknown')
        fac = facilities[facilities['node_id'] == current_node]
        district = fac['district'].iloc[0] if not fac.empty else 'unknown'
        threshold = float(prod.get('minimum_potency_threshold', 0.80))
        if summary['potency_retained'] < threshold or summary['freeze_events'] > 0:
            status = 'quarantine_review'
            action = 'Hold batch, review temperature trace, verify VVM/label and decide discard or restricted use.'
        elif summary['hours_out_of_range'] > 8:
            status = 'warning'
            action = 'Use first if approved, intensify monitoring, avoid further long transport.'
        else:
            status = 'potent'
            action = 'Continue standard cold-chain handling.'
        records.append({
            'batch_id': b['batch_id'], 'product_id': b['product_id'], 'lot_number': b['lot_number'],
            'current_node_id': current_node, 'current_district': district, 'remaining_doses': int(b['remaining_doses']),
            **summary, 'minimum_threshold': threshold, 'potency_status': status, 'recommended_action': action,
            'effective_doses_remaining': int(round(int(b['remaining_doses']) * summary['potency_retained']))
        })
    batch_status = pd.DataFrame(records)
    batch_status.to_csv(OUT/'live_batch_potency_status.csv', index=False)

    # facility-level risk summary
    fac_risk = batch_status.groupby(['current_node_id','current_district'], as_index=False).agg(
        batches=('batch_id','count'), remaining_doses=('remaining_doses','sum'), effective_doses_remaining=('effective_doses_remaining','sum'),
        mean_potency=('potency_retained','mean'), quarantine_batches=('potency_status', lambda s: int((s=='quarantine_review').sum())),
        warning_batches=('potency_status', lambda s: int((s=='warning').sum()))
    )
    fac_risk = fac_risk.merge(facilities, left_on='current_node_id', right_on='node_id', how='left')
    fac_risk.to_csv(OUT/'live_facility_risk_summary.csv', index=False)

    alerts = []
    for _, r in batch_status.iterrows():
        if r['potency_status'] != 'potent':
            alerts.append({'alert_type':'batch_potency', 'severity':'high' if r['potency_status']=='quarantine_review' else 'medium',
                           'entity_id':r['batch_id'], 'district':r['current_district'], 'message':f"{r['product_id']} batch {r['batch_id']} status: {r['potency_status']} ({r['potency_retained']:.1%} retained)",
                           'recommended_action':r['recommended_action']})
    if not disruptions.empty:
        for _, d in disruptions.tail(20).iterrows():
            alerts.append({'alert_type':'disruption','severity':d['severity'],'entity_id':d['disruption_id'],'district':d['district'],
                           'message':f"{d['type']} for {d['duration_hours']}h", 'recommended_action':'Check affected routes/facilities and consider CCH/UAV contingency.'})
    pd.DataFrame(alerts).to_csv(OUT/'live_alerts.csv', index=False)

    metadata = {'engine':'VetVacc V6 live monitoring','batches':int(len(batches)), 'temperature_readings':int(len(temps)),
                'alerts':int(len(alerts)), 'outputs':['live_batch_potency_status.csv','live_facility_risk_summary.csv','live_alerts.csv']}
    (OUT/'live_monitoring_metadata.json').write_text(json.dumps(metadata, indent=2))
    print(json.dumps(metadata, indent=2))

if __name__ == '__main__':
    main()
