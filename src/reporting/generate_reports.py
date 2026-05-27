from __future__ import annotations
import html
import pandas as pd
from src.engines.common import read_csv, write_csv, p

def _safe_read(path):
    try:
        return read_csv(path)
    except Exception:
        return pd.DataFrame()

def run():
    results = _safe_read("data/model_outputs/cost_effectiveness_results.csv")
    if results.empty:
        results = _safe_read("data/model_outputs/monitoring_decision_results.csv")
    clusters = _safe_read("data/model_inputs/farm_cluster_decision_units.csv")
    potency = _safe_read("data/model_inputs/potency_by_route_product.csv")
    uncertainty = _safe_read("data/model_outputs/uncertainty_reliability_summary.csv")
    district = _safe_read("data/model_outputs/district_monitoring_summary.csv")
    if not results.empty:
        write_csv(results, "reports/tables/monitoring_decision_results.csv")
    if not district.empty:
        write_csv(district, "reports/tables/district_monitoring_summary.csv")
    rank = results.sort_values("priority_score", ascending=False) if (not results.empty and "priority_score" in results.columns) else results
    if not rank.empty:
        write_csv(rank.head(50), "reports/tables/investment_ranking.csv")

    district_options = ''.join(f"<option>{html.escape(str(x))}</option>" for x in sorted(results.get("district_id", pd.Series(dtype=str)).dropna().unique()))
    intervention_options = ''.join(f"<option>{html.escape(str(x))}</option>" for x in sorted(results.get("intervention", pd.Series(dtype=str)).dropna().unique()))
    cols = [c for c in ["district_id","cluster_id","dominant_species","remoteness_class","intervention","monthly_demand_doses","expected_delivered_doses","effective_doses","potency_retained","mean_reliability_under_uncertainty","cost_per_effective_dose","priority_score"] if c in results.columns]
    table_rows = ""
    for _, r in results[cols].iterrows() if not results.empty else []:
        table_rows += "<tr>" + "".join(f"<td>{html.escape(str(r[c]))}</td>" for c in cols) + "</tr>"
    header = "".join(f"<th>{html.escape(c)}</th>" for c in cols) if cols else "<th>No results</th>"

    cards_data = {
        "Farm clusters": int(results.cluster_id.nunique()) if "cluster_id" in results else 0,
        "Pilot districts": int(results.district_id.nunique()) if "district_id" in results else 0,
        "Effective doses/month": round(float(results.effective_doses.sum()), 1) if "effective_doses" in results else 0,
        "Median cost/effective dose": round(float(results.cost_per_effective_dose.median()), 3) if "cost_per_effective_dose" in results else 0,
    }
    cards = ''.join(f"<div class='metric'><span>{k}</span><b>{v}</b></div>" for k,v in cards_data.items())
    district_html = district.to_html(index=False, classes="data", border=0) if not district.empty else "<p>District summary will appear after running make all.</p>"
    rank_html = rank.head(30).to_html(index=False, classes="data", border=0) if not rank.empty else "<p>No ranking outputs yet.</p>"
    potency_html = potency.head(40).to_html(index=False, classes="data", border=0) if not potency.empty else "<p>No potency outputs yet.</p>"
    uncertainty_html = uncertainty.to_html(index=False, classes="data", border=0) if not uncertainty.empty else "<p>No uncertainty outputs yet.</p>"

    html_doc = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>VetVacc Monitoring Decision-Support Dashboard</title>
<style>
body{{font-family:Arial, sans-serif; margin:0; background:#f4f7fb; color:#182233}}
header{{background:#0b3d62; color:white; padding:24px 32px}}
main{{padding:24px 32px}}
.card{{background:white; border-radius:18px; padding:20px; margin:16px 0; box-shadow:0 3px 18px rgba(0,0,0,.08)}}
.metrics{{display:grid; grid-template-columns:repeat(4,1fr); gap:14px}}
.metric{{background:#eef5fb; border-radius:14px; padding:16px}}
.metric span{{display:block; color:#536475; font-size:13px}}
.metric b{{font-size:24px}}
button{{border:0; background:#dceaf7; padding:10px 14px; border-radius:10px; margin-right:6px; cursor:pointer}}
button:hover{{background:#bdd9ef}}
select{{padding:8px; border-radius:8px; margin:6px}}
table{{border-collapse:collapse; width:100%; font-size:13px}}
th,td{{border-bottom:1px solid #e4e8ee; text-align:left; padding:8px}}
th{{background:#f0f4f8; position:sticky; top:0}}
.pane{{display:none}}
.pane.active{{display:block}}
.small{{color:#607080; font-size:13px}}
.badge{{display:inline-block; background:#e7f7e9; padding:4px 8px; border-radius:10px; margin:2px}}
</style>
<script>
function tab(id){{document.querySelectorAll('.pane').forEach(x=>x.classList.remove('active'));document.getElementById(id).classList.add('active')}}
function filterTable(){{
  let d=document.getElementById('districtFilter').value;
  let i=document.getElementById('interventionFilter').value;
  document.querySelectorAll('#mainTable tbody tr').forEach(tr=>{{
    let district=tr.children[0]?.innerText || '';
    let all=Array.from(tr.children).map(td=>td.innerText).join('|');
    tr.style.display=((d==='All'||district===d)&&(i==='All'||all.includes(i)))?'':'none';
  }})
}}
</script>
</head>
<body>
<header>
<h1>VetVacc Monitoring and Decision-Support Dashboard</h1>
<p>Central store to farm vaccine delivery model integrating logistics, Arrhenius potency, GIS equity, uncertainty, and cost-effectiveness.</p>
</header>
<main>
<div class="metrics">{cards}</div>
<div class="card">
<button onclick="tab('gov')">Government Planning</button>
<button onclick="tab('invest')">Investor / Donor</button>
<button onclick="tab('sci')">Scientific / Technical</button>
<button onclick="tab('monitor')">Monitoring Table</button>
</div>
<section id="gov" class="pane active card">
<h2>Government Planning View</h2>
<p>Recommended interventions are selected at farm-cluster level. The model compares baseline, CCH, UAV and combined approaches.</p>
<p><span class="badge">Access gaps</span><span class="badge">Equity weights</span><span class="badge">District prioritisation</span></p>
{district_html}
</section>
<section id="invest" class="pane card">
<h2>Investor / Donor View</h2>
<p>Ranking focuses on effective doses, cost per effective dose, and priority score.</p>
{rank_html}
<p><a href="../tables/investment_ranking.csv">Download investment ranking CSV</a></p>
</section>
<section id="sci" class="pane card">
<h2>Scientific / Technical View</h2>
<h3>Temperature potency model</h3>
<p class="small">Potency uses Arrhenius degradation with vaccine-specific activation energy, reference degradation rate and temperature exposure; freeze and heat penalties are explicit.</p>
{potency_html}
<h3>Uncertainty summary</h3>
{uncertainty_html}
</section>
<section id="monitor" class="pane card">
<h2>Monitoring Decision Table</h2>
<label>District</label><select id="districtFilter" onchange="filterTable()"><option>All</option>{district_options}</select>
<label>Intervention</label><select id="interventionFilter" onchange="filterTable()"><option>All</option>{intervention_options}</select>
<table id="mainTable"><thead><tr>{header}</tr></thead><tbody>{table_rows}</tbody></table>
<p><a href="../tables/monitoring_decision_results.csv">Download full monitoring table</a></p>
</section>
</main>
</body></html>"""
    p("reports/dashboards/vetvacc_monitoring_dashboard.html").write_text(html_doc, encoding="utf-8")
    p("reports/dashboards/vetvacc_dashboard.html").write_text(html_doc, encoding="utf-8")
    if not results.empty and "district_id" in results:
        for d, g in results.groupby("district_id"):
            factsheet = f"""<html><head><meta charset='utf-8'><title>{d} VetVacc factsheet</title>
<style>body{{font-family:Arial;margin:24px}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:8px}}</style></head>
<body><h1>{d} VetVacc Monitoring Factsheet</h1>
<p>This factsheet summarizes recommended delivery interventions, effective doses, potency, uncertainty and costs for farm clusters in {d}.</p>
{g.to_html(index=False, border=0)}
</body></html>"""
            p(f"reports/district_factsheets/{d}_factsheet.html").write_text(factsheet, encoding="utf-8")

if __name__ == "__main__":
    run()
