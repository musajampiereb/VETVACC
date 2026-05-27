from pathlib import Path
import subprocess, sys
ROOT = Path(__file__).resolve().parents[1]

def test_adapted_engine_outputs_exist():
    subprocess.check_call([sys.executable, "src/etl/01_etl_data_cleaning.py", "--use-synthetic"], cwd=ROOT)
    for module in [
        "src.engines.gis_equity.access_equity",
        "src.engines.logistics.intervention_selector",
        "src.engines.potency.arrhenius",
        "src.engines.uncertainty.real_world_uncertainty",
        "src.engines.decision.monitoring_decision_engine",
        "src.engines.cost_effectiveness.costs",
    ]:
        subprocess.check_call([sys.executable, "-m", module], cwd=ROOT)
    assert (ROOT / "data/model_outputs/monitoring_decision_results.csv").exists()
    assert (ROOT / "data/model_outputs/cost_effectiveness_results.csv").exists()
    assert (ROOT / "data/model_inputs/potency_by_route_product.csv").exists()
