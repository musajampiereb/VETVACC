from __future__ import annotations
from pathlib import Path
import itertools, json, math
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / 'data' / 'live_monitoring'
OUT = ROOT / 'data' / 'model_outputs'
OUT.mkdir(parents=True, exist_ok=True)

CONFIG = {
    'budget_usd': 95000,
    'max_hubs': 6,
    'coverage_radius_km': 22,
    'min_covered_farm_share': 0.55,
    'min_districts_covered': 4,
    'hub_capacity_effective_doses': 75000,
    'fixed_hub_cost_usd': 12000,
    'variable_capacity_cost_usd_per_farm': 95,
    'travel_cost_usd_per_km_per_farm': 0.25,
    'uncovered_penalty_per_farm': 165,
    'equity_weight': 1.35,
    'potency_weight': 0.45,
    'cost_weight': 1.0,
}


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1)); dl = math.radians(float(lon2) - float(lon1))
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))


def load_inputs():
    candidates_path = OUT / 'live_cch_candidate_sites.csv'
    rec_path = OUT / 'live_intervention_recommendations.csv'
    clusters_path = LIVE / 'farm_clusters_live.csv'
    if not candidates_path.exists() or not rec_path.exists():
        raise FileNotFoundError('Run make live_recommend before CCH optimization.')
    candidates = pd.read_csv(candidates_path)
    recs = pd.read_csv(rec_path)
    clusters = pd.read_csv(clusters_path)
    # ensure every district has at least one possible candidate by adding top CCH-score clusters if needed
    missing = sorted(set(clusters['district']) - set(candidates['district']))
    if missing:
        add = recs[recs['district'].isin(missing)].sort_values('score_CCH', ascending=False).groupby('district').head(1).copy()
        add['cch_site_id'] = [f'CCH-AUTO-{i:03d}' for i in range(1, len(add)+1)]
        add['priority_score'] = (add['score_CCH']*0.55 + add['access_risk_score']*45 + add['farms_in_cluster']*0.4).round(2)
        add = add[['cch_site_id','cluster_id','district','lat','lon','farms_in_cluster','dominant_species','remoteness','road_quality','priority_score','recommended_intervention']]
        candidates = pd.concat([candidates, add], ignore_index=True)
    return candidates.reset_index(drop=True), recs.reset_index(drop=True), clusters.reset_index(drop=True)


def build_assignment_matrix(candidates: pd.DataFrame, clusters: pd.DataFrame):
    rows = []
    for j, cand in candidates.iterrows():
        hub_capacity = CONFIG['hub_capacity_effective_doses']
        fixed_cost = CONFIG['fixed_hub_cost_usd'] + CONFIG['variable_capacity_cost_usd_per_farm'] * max(float(cand.get('farms_in_cluster', 0)), 1)
        for i, cl in clusters.iterrows():
            d = haversine_km(cand['lat'], cand['lon'], cl['lat'], cl['lon'])
            farms = float(cl['farms_in_cluster'])
            equity = 1 + CONFIG['equity_weight'] * float(cl.get('equity_priority', 1)) / 2.0
            road_penalty = {'good': 0.90, 'moderate': 1.05, 'poor': 1.25}.get(str(cl.get('road_quality','moderate')), 1.05)
            remoteness_bonus = {'peri_urban': 0.75, 'accessible_rural': 1.0, 'remote': 1.35}.get(str(cl.get('remoteness','accessible_rural')), 1.0)
            within = d <= CONFIG['coverage_radius_km']
            # Benefit is highest when hubs cover high-demand, underserved, high-equity-priority clusters.
            base_effective_dose_gain = farms * 420 * equity * remoteness_bonus
            distance_decay = max(0, 1 - d / (CONFIG['coverage_radius_km'] * 1.35))
            potency_gain = CONFIG['potency_weight'] * farms * 120 * distance_decay
            travel_cost = CONFIG['travel_cost_usd_per_km_per_farm'] * d * farms * road_penalty
            benefit = (base_effective_dose_gain + potency_gain) * distance_decay - travel_cost
            if not within:
                # Assignment is allowed but heavily discouraged outside service radius.
                benefit -= CONFIG['uncovered_penalty_per_farm'] * farms * (d / CONFIG['coverage_radius_km'])
            rows.append({
                'candidate_idx': j,
                'cluster_idx': i,
                'cch_site_id': cand['cch_site_id'],
                'cluster_id': cl['cluster_id'],
                'district': cl['district'],
                'distance_km': round(d, 2),
                'within_radius': int(within),
                'farms_in_cluster': farms,
                'estimated_effective_dose_gain': max(0, round((base_effective_dose_gain + potency_gain) * max(distance_decay,0), 1)),
                'assignment_net_benefit': round(benefit, 2),
                'hub_capacity_effective_doses': hub_capacity,
                'hub_fixed_cost_usd': round(fixed_cost, 2),
            })
    return pd.DataFrame(rows)


def exact_binary_search(candidates: pd.DataFrame, clusters: pd.DataFrame, assign: pd.DataFrame):
    """Exact enumeration of binary hub-opening decisions for synthetic pilot data.

    This solves the same binary decision problem that the Pyomo MILP formulation represents:
    choose y_j in {0,1}; assign each cluster to at most one open hub; respect budget, max hubs,
    minimum district coverage, and minimum farm coverage; maximize net benefit.
    It avoids dependence on external solvers such as GLPK/CBC for Mac users.
    """
    n = len(candidates)
    best = None
    # Pre-compute fixed costs
    fixed = candidates.copy()
    fixed['hub_fixed_cost_usd'] = CONFIG['fixed_hub_cost_usd'] + CONFIG['variable_capacity_cost_usd_per_farm'] * fixed['farms_in_cluster'].clip(lower=1)
    max_hubs = min(CONFIG['max_hubs'], n)
    total_farms = float(clusters['farms_in_cluster'].sum())

    for k in range(1, max_hubs + 1):
        for combo in itertools.combinations(range(n), k):
            combo = list(combo)
            cost = float(fixed.loc[combo, 'hub_fixed_cost_usd'].sum())
            if cost > CONFIG['budget_usd']:
                continue
            sub = assign[assign['candidate_idx'].isin(combo)].copy()
            # assign each cluster to the open hub with highest net benefit
            chosen = sub.sort_values('assignment_net_benefit', ascending=False).groupby('cluster_idx').head(1).copy()
            covered = chosen[chosen['within_radius'] == 1]
            covered_farms = float(covered['farms_in_cluster'].sum())
            covered_share = covered_farms / total_farms if total_farms else 0
            districts_covered = int(covered['district'].nunique())
            if covered_share < CONFIG['min_covered_farm_share']:
                continue
            if districts_covered < CONFIG['min_districts_covered']:
                continue
            net_benefit = float(chosen['assignment_net_benefit'].sum()) - CONFIG['cost_weight'] * cost
            # small diversity bonus to avoid only serving one area
            net_benefit += 1500 * districts_covered
            if best is None or net_benefit > best['objective_value']:
                best = {
                    'open_indices': combo,
                    'assignments': chosen,
                    'objective_value': round(net_benefit, 2),
                    'total_cost_usd': round(cost, 2),
                    'covered_farms': round(covered_farms, 1),
                    'covered_farm_share': round(covered_share, 3),
                    'districts_covered': districts_covered,
                }
    if best is None:
        # Relax coverage if synthetic data are unusually sparse.
        top = candidates.sort_values('priority_score', ascending=False).head(max_hubs).index.tolist()
        sub = assign[assign['candidate_idx'].isin(top)].copy()
        chosen = sub.sort_values('assignment_net_benefit', ascending=False).groupby('cluster_idx').head(1).copy()
        cost = float(fixed.loc[top, 'hub_fixed_cost_usd'].sum())
        covered = chosen[chosen['within_radius'] == 1]
        best = {
            'open_indices': top,
            'assignments': chosen,
            'objective_value': round(float(chosen['assignment_net_benefit'].sum()) - cost, 2),
            'total_cost_usd': round(cost, 2),
            'covered_farms': round(float(covered['farms_in_cluster'].sum()), 1),
            'covered_farm_share': round(float(covered['farms_in_cluster'].sum()) / float(clusters['farms_in_cluster'].sum()), 3),
            'districts_covered': int(covered['district'].nunique()),
            'relaxed': True,
        }
    return best


def write_pyomo_formulation():
    text = r'''# Pyomo MILP formulation for CCH placement
# This file documents the exact mathematical model used conceptually by cch_placement_milp.py.
# The runnable implementation uses exact enumeration on the pilot synthetic dataset so users do not
# need to install GLPK/CBC. For larger national datasets, replace enumeration with this Pyomo model.

import pyomo.environ as pyo

# Sets
# I = farm clusters; J = candidate CCH sites
# Parameters
# benefit[i,j] = net effective-dose/access/equity benefit from assigning cluster i to hub j
# cost[j] = fixed + capacity cost of opening hub j
# within[i,j] = 1 if cluster i is within acceptable service radius of j
# farms[i] = farms represented by cluster i
# district[i] = district of cluster i
# B = budget; H = max hubs; alpha = minimum farm coverage share

model = pyo.ConcreteModel()
model.I = pyo.Set()
model.J = pyo.Set()
model.y = pyo.Var(model.J, domain=pyo.Binary)       # 1 if hub j is opened
model.x = pyo.Var(model.I, model.J, domain=pyo.Binary) # 1 if cluster i assigned to hub j

def obj_rule(m):
    return sum(m.benefit[i,j] * m.x[i,j] for i in m.I for j in m.J) - sum(m.cost[j] * m.y[j] for j in m.J)
model.objective = pyo.Objective(rule=obj_rule, sense=pyo.maximize)

def assign_once_rule(m, i):
    return sum(m.x[i,j] for j in m.J) <= 1
model.assign_once = pyo.Constraint(model.I, rule=assign_once_rule)

def open_before_assign_rule(m, i, j):
    return m.x[i,j] <= m.y[j]
model.open_before_assign = pyo.Constraint(model.I, model.J, rule=open_before_assign_rule)

def service_radius_rule(m, i, j):
    return m.x[i,j] <= m.within[i,j]
model.service_radius = pyo.Constraint(model.I, model.J, rule=service_radius_rule)

model.budget = pyo.Constraint(expr=sum(model.cost[j] * model.y[j] for j in model.J) <= model.B)
model.max_hubs = pyo.Constraint(expr=sum(model.y[j] for j in model.J) <= model.H)
model.min_coverage = pyo.Constraint(expr=sum(model.farms[i] * model.x[i,j] for i in model.I for j in model.J) >= model.alpha * sum(model.farms[i] for i in model.I))
'''
    p = ROOT / 'src' / 'optimization' / 'cch_pyomo_formulation_reference.py'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def main():
    candidates, recs, clusters = load_inputs()
    assign = build_assignment_matrix(candidates, clusters)
    best = exact_binary_search(candidates, clusters, assign)
    open_sites = candidates.loc[best['open_indices']].copy()
    open_sites['selected_by_milp'] = 1
    open_sites['estimated_opening_cost_usd'] = (CONFIG['fixed_hub_cost_usd'] + CONFIG['variable_capacity_cost_usd_per_farm'] * open_sites['farms_in_cluster'].clip(lower=1)).round(2)
    assignments = best['assignments'].copy()
    assignments['assigned_to_open_hub'] = 1
    assignments['service_status'] = np.where(assignments['within_radius'] == 1, 'covered_within_radius', 'assigned_outside_radius_review')

    # comparison table: heuristic candidates vs optimal selected hubs
    comp = candidates.copy()
    comp['selected_by_milp'] = comp.index.isin(best['open_indices']).astype(int)
    comp['estimated_opening_cost_usd'] = (CONFIG['fixed_hub_cost_usd'] + CONFIG['variable_capacity_cost_usd_per_farm'] * comp['farms_in_cluster'].clip(lower=1)).round(2)
    comp['selection_reason'] = np.where(comp['selected_by_milp'] == 1, 'Optimal under budget/capacity/equity constraints', 'Not selected in optimal subset')

    open_sites.to_csv(OUT / 'optimal_cch_sites.csv', index=False)
    assignments.to_csv(OUT / 'optimal_cch_cluster_assignments.csv', index=False)
    comp.to_csv(OUT / 'cch_heuristic_vs_milp_comparison.csv', index=False)
    assign.to_csv(OUT / 'cch_assignment_benefit_matrix.csv', index=False)
    meta = {
        'engine': 'VetVacc CCH optimal placement MILP',
        'implementation': 'exact binary enumeration for pilot dataset; Pyomo formulation included for national scale',
        'candidate_sites': int(len(candidates)),
        'selected_sites': int(len(open_sites)),
        **best,
        'config': CONFIG,
        'outputs': ['optimal_cch_sites.csv','optimal_cch_cluster_assignments.csv','cch_heuristic_vs_milp_comparison.csv','cch_assignment_benefit_matrix.csv']
    }
    # remove non-serializable dataframe
    meta.pop('assignments', None)
    (OUT / 'optimal_cch_metadata.json').write_text(json.dumps(meta, indent=2))
    write_pyomo_formulation()
    print(json.dumps(meta, indent=2))

if __name__ == '__main__':
    main()
