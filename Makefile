.PHONY: all etl geospatial gis_equity logistics potency uncertainty cost_effectiveness adapted_model validate report manuscript live_data live_monitor live_recommend live_dashboard live test clean
all: etl geospatial adapted_model validate report manuscript live
etl:
	PYTHONPATH=. python src/etl/01_etl_data_cleaning.py --use-synthetic
geospatial:
	PYTHONPATH=. python src/geospatial/geoprocess.py
gis_equity:
	PYTHONPATH=. python -m src.engines.gis_equity.access_equity
logistics:
	PYTHONPATH=. python -m src.engines.logistics.intervention_selector
potency:
	PYTHONPATH=. python -m src.engines.potency.arrhenius
uncertainty:
	PYTHONPATH=. python -m src.engines.uncertainty.real_world_uncertainty
cost_effectiveness:
	PYTHONPATH=. python -m src.engines.cost_effectiveness.costs
adapted_model: gis_equity logistics potency uncertainty
	PYTHONPATH=. python -m src.engines.decision.monitoring_decision_engine
	PYTHONPATH=. python -m src.engines.cost_effectiveness.costs
validate:
	PYTHONPATH=. python src/validation/internal_validation.py
report:
	PYTHONPATH=. python src/reporting/generate_reports.py
manuscript:
	PYTHONPATH=. python scripts/render_manuscript.py
live_data:
	PYTHONPATH=. python -m src.live_monitoring.generate_live_synthetic_data
live_monitor:
	PYTHONPATH=. python -m src.live_monitoring.monitoring_engine
live_recommend:
	PYTHONPATH=. python -m src.live_monitoring.recommendation_engine
live_cch_opt:
	PYTHONPATH=. python -m src.live_monitoring.cch_placement_milp
live_dashboard:
	PYTHONPATH=. python -m src.live_monitoring.generate_live_dashboard
live: live_data live_monitor live_recommend live_cch_opt live_dashboard
test:
	PYTHONPATH=. pytest tests/
clean:
	rm -f data/processed/*.csv data/model_inputs/*.csv data/model_outputs/*.csv reports/tables/*.csv reports/dashboards/*.html reports/live_dashboard/*.html data/live_monitoring/*.csv
