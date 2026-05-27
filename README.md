# VetVacc V6 Live Monitoring Platform

**VetVacc V6** adapts the veterinary vaccine cold-chain model into an operational monitoring and decision-support platform for Rwanda.

It supports:

1. **Real Rwanda data integration template** for six pilot districts: Rwamagana, Nyagatare, Bugesera, Musanze, Huye, and Rubavu.
2. **Live monitoring dashboard** where vaccine batches are scanned at intake and handover points, linked to temperature logger readings, and assessed for potency status.
3. **Advanced UAV module** that compares baseline, Community Cooling Hub (CCH), UAV, and combined CCH+UAV delivery options for farm clusters.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=$PWD
```

## Run planning + live monitoring together

```bash
make all
```

## Run only the V6 Zipline live monitoring workflow

```bash
make live
```

This executes:

```bash
make live_data
make live_monitor
make live_recommend
make live_dashboard
```

## Open the live dashboard

```bash
open reports/live_dashboard/vetvacc_v6_zipline_gis_dashboard.html
```

## Main V6 data files

Synthetic live-monitoring files are in:

```text
data/live_monitoring/
```

Key files:

- `vaccine_batches_live.csv` — imported vaccine batches and lots
- `scan_events_live.csv` — intake, dispatch, transfer, and handover scans
- `temperature_stream_live.csv` — temperature logger readings linked to batches and routes
- `facilities_live.csv` — central store, district stores, agrovets, veterinary clinics
- `farm_clusters_live.csv` — farm cluster decision units
- `farms_live.csv` — farm-level GIS points
- `uav_assets_live.csv` — UAV base, payload, range, and cold payload capacity
- `disruptions_live.csv` — outages, road disruptions, heavy rain, equipment failure

## Main V6 outputs

```text
data/model_outputs/live_batch_potency_status.csv
data/model_outputs/live_facility_risk_summary.csv
data/model_outputs/live_intervention_recommendations.csv
data/model_outputs/live_cch_candidate_sites.csv
data/model_outputs/live_route_recommendations.csv
data/model_outputs/live_alerts.csv
reports/live_dashboard/vetvacc_v6_zipline_gis_dashboard.html
```

## Interpretation

The model estimates:

```text
effective doses remaining = remaining physical doses × retained potency
```

Retained potency is estimated from temperature exposure using Arrhenius-style degradation logic. Any batch falling below its minimum potency threshold, or experiencing freeze-risk events where relevant, is flagged for quarantine/review.

## Replacing synthetic data with real data

Replace the CSVs in `data/live_monitoring/` with real system exports using the same column names. The raw Annex 1–14 folders remain placeholders for primary study data collection instruments.

## V6 upgrade: optimal CCH placement MILP

This package includes an optimization-based Community Cooling Hub placement engine:

```bash
export PYTHONPATH=$PWD
make live
```

The live workflow now runs:

1. synthetic operational data generation;
2. live potency monitoring;
3. baseline/CCH/UAV/combined recommendation engine;
4. optimal CCH placement model;
5. live dashboard generation.

Key outputs are written to:

```text
data/model_outputs/optimal_cch_sites.csv
data/model_outputs/optimal_cch_cluster_assignments.csv
reports/live_dashboard/vetvacc_v6_zipline_gis_dashboard.html
```

For details, see:

```text
docs/optimal_cch_placement_milp.md
```
