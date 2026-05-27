from pathlib import Path
import csv
ROOT = Path(__file__).resolve().parents[1]

def test_live_demo_dashboard_exists():
    assert (ROOT/'reports/live_dashboard/vetvacc_v4_live_monitoring_dashboard.html').exists()

def test_live_batch_status_has_rows():
    p = ROOT/'data/model_outputs/live_batch_potency_status.csv'
    assert p.exists()
    with open(p, newline='') as f:
        rows=list(csv.DictReader(f))
    assert len(rows) > 0
    assert {'batch_id','potency_retained','potency_status','effective_doses_remaining'}.issubset(rows[0])

def test_cch_candidates_exist():
    p = ROOT/'data/model_outputs/live_cch_candidate_sites.csv'
    assert p.exists()
    with open(p, newline='') as f:
        rows=list(csv.DictReader(f))
    assert len(rows) > 0
