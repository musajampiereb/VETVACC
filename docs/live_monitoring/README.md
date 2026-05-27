# VetVacc V4 Live Monitoring Mode

Version 4 extends VetVacc from a planning model into an operational monitoring platform.

It supports three requested upgrades:

1. **Real Rwanda data integration template**: six pilot districts are represented with Rwanda-like coordinates, farm clusters, facilities, products, routes, and disruption patterns. The structure can be replaced with real administrative boundaries, farm survey exports, OSM travel times, RAB/MINAGRI cold-chain records, and actual logger data.
2. **Live monitoring dashboard**: imported vaccine batches are scanned into the system, handover events are tracked, temperature logger streams are linked to batches/nodes/routes, and potency status is recalculated.
3. **Advanced UAV module**: UAV assets are modelled with base node, payload, cold payload dose capacity, range, and route feasibility. The recommendation engine compares baseline, CCH, UAV, and combined CCH+UAV options by farm cluster.

## Operational workflow

```bash
make live_data       # generate realistic synthetic live monitoring data
make live_monitor    # compute batch potency, effective doses, and alerts
make live_recommend  # recommend baseline/CCH/UAV/combined by farm cluster
make live_dashboard  # generate interactive HTML dashboard
```

Open:

```bash
open reports/live_dashboard/vetvacc_v4_live_monitoring_dashboard.html
```

## Real-data replacement

Replace CSVs under `data/live_monitoring/` with real exports using the same schemas:

- `vaccine_batches_live.csv`
- `scan_events_live.csv`
- `temperature_stream_live.csv`
- `facilities_live.csv`
- `farm_clusters_live.csv`
- `farms_live.csv`
- `uav_assets_live.csv`
- `disruptions_live.csv`

## Batch potency logic

The potency engine estimates retained potency from temperature exposure using a relative Arrhenius degradation rate:

`k(T)/k(Tref) = exp[-Ea/R * (1/T - 1/Tref)]`

The synthetic default is calibrated using half-life at reference temperature. Real vaccine product stability parameters should replace defaults once available.
