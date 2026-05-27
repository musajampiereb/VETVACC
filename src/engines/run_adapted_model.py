from __future__ import annotations
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
def call(label, module):
    print(f"\n=== {label} ===")
    subprocess.check_call([sys.executable, "-m", module], cwd=ROOT)
def main():
    call("GIS and equity engine", "src.engines.gis_equity.access_equity")
    call("Logistics intervention selector", "src.engines.logistics.intervention_selector")
    call("Potency and Arrhenius engine", "src.engines.potency.arrhenius")
    call("Uncertainty engine", "src.engines.uncertainty.real_world_uncertainty")
    call("Monitoring decision engine", "src.engines.decision.monitoring_decision_engine")
    call("Cost-effectiveness engine", "src.engines.cost_effectiveness.costs")
    call("Interactive reporting", "src.reporting.generate_reports")
if __name__ == "__main__":
    main()
