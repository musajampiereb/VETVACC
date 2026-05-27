import os
from pathlib import Path
import pandas as pd
import plotly.express as px

BASE = "reports/live_dashboard/vetvacc_v10_executive_simulator.html"
OUT = "reports/live_dashboard/vetvacc_v11_potency_dashboard.html"

BATCH = "data/model_outputs/batch_potency_results.csv"
EDGE = "data/model_outputs/potency_edge_factors.csv"
STOR = "data/model_outputs/potency_storage_factors.csv"
SUMM = "data/model_outputs/scenario_potency_summary.csv"


def fig_html(fig):
    return fig.to_html(
        full_html=False,
        include_plotlyjs="cdn",
        config={"responsive": True}
    )


def table_html(df, rows=10):
    if df.empty:
        return "<p class='note'>No data available.</p>"
    return df.head(rows).to_html(index=False, classes="table", border=0)


def run():
    base = Path(BASE).read_text() if os.path.exists(BASE) else "<html><body></body></html>"

    batch = pd.read_csv(BATCH) if os.path.exists(BATCH) else pd.DataFrame()
    edge = pd.read_csv(EDGE) if os.path.exists(EDGE) else pd.DataFrame()
    stor = pd.read_csv(STOR) if os.path.exists(STOR) else pd.DataFrame()
    summ = pd.read_csv(SUMM) if os.path.exists(SUMM) else pd.DataFrame()

    charts = {}

    if not summ.empty:
        fig1 = px.bar(
            summ, x="scenario", y="effective_doses",
            text="effective_doses",
            title="Effective Doses by Scenario",
            color="scenario"
        )
        fig1.update_layout(template="plotly_white", height=360)
        charts["eff"] = fig_html(fig1)

        fig2 = px.bar(
            summ, x="scenario", y="mean_retained",
            text_auto=".2f",
            title="Mean Retained Potency",
            color="scenario"
        )
        fig2.update_layout(template="plotly_white", height=360, yaxis_range=[0,1])
        charts["pot"] = fig_html(fig2)

        fig3 = px.bar(
            summ, x="scenario", y="total_loss",
            text="total_loss",
            title="Dose Loss by Scenario",
            color="scenario"
        )
        fig3.update_layout(template="plotly_white", height=360)
        charts["loss"] = fig_html(fig3)

    if not edge.empty:
        fig4 = px.histogram(
            edge, x="r_edge", color="scenario",
            nbins=20,
            title="Route Retention Distribution (r_edge)"
        )
        fig4.update_layout(template="plotly_white", height=360)
        charts["edge"] = fig_html(fig4)

    if not stor.empty:
        fig5 = px.histogram(
            stor, x="r_stor", color="scenario",
            nbins=20,
            title="Storage Retention Distribution (r_stor)"
        )
        fig5.update_layout(template="plotly_white", height=360)
        charts["stor"] = fig_html(fig5)

    # Derived tables
    top_loss = batch.sort_values("doses_lost", ascending=False) if "doses_lost" in batch.columns else batch
    vuln = batch.groupby("product").agg(
        shipments=("batch_id","count"),
        doses_shipped=("doses_shipped","sum"),
        effective_doses=("effective_doses","sum"),
        mean_retained=("retained_potency","mean")
    ).reset_index() if not batch.empty else pd.DataFrame()

    insights = ""
    if not summ.empty:
        best = summ.sort_values("effective_doses", ascending=False).iloc[0]["scenario"]
        worst = summ.sort_values("effective_doses", ascending=True).iloc[0]["scenario"]

        insights = f"""
        <div class='card'>
          <h3>Key Insights</h3>
          <p class='note'><b>{best}</b> currently delivers the highest effective doses.</p>
          <p class='note'><b>{worst}</b> has the lowest effective dose performance.</p>
          <p class='note'>If CCH improves results, storage continuity is critical. If UAV improves results, transport delays are a major driver. If Combined leads, both matter.</p>
        </div>
        """

    section = f"""
<section id="v11" style="padding:14px 16px;">
  <div class="card">
    <h2>V11 Potency Intelligence Center</h2>
    <p class="note">
      Advanced biological performance analytics using route retention, storage retention,
      effective doses, and scenario comparison.
    </p>
  </div>

  <div class="grid two" style="margin-top:12px;">
    <div class="card">{charts.get("eff","")}</div>
    <div class="card">{charts.get("pot","")}</div>
  </div>

  <div class="grid two" style="margin-top:12px;">
    <div class="card">{charts.get("loss","")}</div>
    <div class="card">{charts.get("edge","")}</div>
  </div>

  <div class="grid two" style="margin-top:12px;">
    <div class="card">{charts.get("stor","")}</div>
    {insights}
  </div>

  <div class="grid two" style="margin-top:12px;">
    <div class="card">
      <h3>Highest Loss Batches</h3>
      <div class="table-wrap">{table_html(top_loss, 12)}</div>
    </div>

    <div class="card">
      <h3>Most Vulnerable Products</h3>
      <div class="table-wrap">{table_html(vuln, 12)}</div>
    </div>
  </div>
</section>
"""

    if "</body>" in base:
        out_html = base.replace("</body>", section + "\n</body>")
    else:
        out_html = base + section

    Path(OUT).write_text(out_html)
    print({"dashboard": OUT})


if __name__ == "__main__":
    run()
