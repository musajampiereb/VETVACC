from pathlib import Path
import subprocess, sys
def test_synthetic_data_exists(): assert Path('data/synthetic_test_data/annex04_farm_listing.csv').exists()
def test_etl_runs():
    subprocess.check_call([sys.executable,'src/etl/01_etl_data_cleaning.py','--use-synthetic']); assert Path('data/processed/farms_clean.csv').exists()
def test_scenarios_run(): subprocess.check_call([sys.executable,'src/scenarios/06_scenarios.py'])
