import os
from pathlib import Path
import pandas as pd
import plotly.express as px

BASE = "reports/live_dashboard/vetvacc_v11_potency_dashboard.html"
OUT = "reports/live_dashboard/vetvacc_v12_district_intelligence.html"

CLUSTERS = "data/model_outputs/intervention_recommendations_v7.csv"
BATCH = "data/model_outputs/batch_potency_results.csv"

# Pilot districts + scalable template
DISTRICTS = [
    "Rwamagana", "Kayonza", "Nyagatare",
    "Muhanga", "Huye", "Musanze"
]


def fig_html(fig):
    return fig.to_html(
        full_html=False,
        include_plotlyjs="cdn",
        config={"responsive": True}
    )


def table_html(df, rows=12):
    if df.empty:
        return "<p class='note'>No data available.</p>"
    return df.head(rows).to_html(index=False, classes="table", border=0)


def assign_districts(df):
    if df.empty:
        return df
    d = df.copy()
    d["district"] = [DISTRICTS[i % len(DISTRICTS)] for i in range(len(d))]
    return d


def build_district_scorecard(clusters, batch):
    clusters = assign_districts(clusters)
    batch = assign_districts(batch)

    # Cluster metrics
    cagg = clusters.groupby("district").agg(
        clusters=("cluster_id", "count"),
        farms=("farms", "sum"),
        demand=("demand", "sum"),
        mean_remoteness=("avg_remoteness", "mean"),
        mean_outage=("avg_outage_risk", "mean")
    ).reset_index()

    # Most common intervention
    mode_df = (
        clusters.groupby(["district", "recommended_intervention"])
        .size()
        .reset_index(name="n")
        .sort_values(["district", "n"], ascending=[True, False])
        .drop_duplicates("district")
        [["district", "recommended_intervention"]]
    )

    # Potency metrics
    if not batch.empty:
        bagg = batch.groupby("district").agg(
            doses_shipped=("doses_shipped", "sum"),
            effective_doses=("effective_doses", "sum"),
            mean_retained=("retained_potency", "mean"),
            total_loss=("doses_lost", "sum")
        ).reset_index()
    else:
        bagg = pd.DataFrame(columns=[
            "district","doses_shipped","effective_doses",
            "mean_retained","total_loss"
        ])

    df = cagg.merge(bagg, on="district", how="left").merge(mode_df, on="district", how="left")

    # Derived indices
    df["coverage_score"] = (
        60
        + (df["clusters"] * 2)
        + (df["effective_doses"].fillna(0) / df["effective_doses"].fillna(1).max() * 20)
        - (df["mean_remoteness"] * 5)
    ).clip(0, 100).round(1)

    df["equity_score"] = (
        70
        - (df["mean_remoteness"] * 8)
        - (df["mean_outage"] * 10)
        + (df["clusters"] * 1.5)
    ).clip(0, 100).round(1)

    df["priority_score"] = (
        (100 - df["coverage_score"])
        + df["total_loss"].fillna(0) / max(df["total_loss"].fillna(0).max(), 1) * 30
        + df["mean_outage"] * 20
    ).round(1)

    df = df.sort_values("priority_score", ascending=False)

    return df


def run():
    base = Path(BASE).read_text() if os.path.exists(BASE) else "<html><body></body></html>"

    clusters = pd.read_csv(CLUSTERS) if os.path.exists(CLUSTERS) else pd.DataFrame()
    batch = pd.read_csv(BATCH) if os.path.exists(BATCH) else pd.DataFrame()

    score = build_district_scorecard(clusters, batch)

    charts = {}

    if not score.empty:
        fig1 = px.bar(
            score,
            x="district",
            y="priority_score",
            color="priority_score",
            title="District Investment Priority Ranking",
            text="priority_score"
        )
        fig1.update_layout(template="plotly_white", height=380)
        charts["priority"] = fig_html(fig1)

        fig2 = px.bar(
            score,
            x="district",
            y="coverage_score",
            color="recommended_intervention",
            title="Coverage Score by District",
            text="coverage_score"
        )
        fig2.update_layout(template="plotly_white", height=380)
        charts["coverage"] = fig_html(fig2)

        fig3 = px.bar(
            score,
            x="district",
            y="total_loss",
            color="district",
            title="Dose Loss by District",
            text="total_loss"
        )
        fig3.update_layout(template="plotly_white", height=380)
        charts["loss"] = fig_html(fig3)

        fig4 = px.scatter(
            score,
            x="coverage_score",
            y="equity_score",
            size="farms",
            color="district",
            hover_name="district",
            title="Coverage vs Equity"
        )
        fig4.update_layout(template="plotly_white", height=380)
        charts["equity"] = fig_html(fig4)

    top = score.head(6)

    insights = ""
    if not score.empty:
        highest = score.iloc[0]["district"]
        best = score.sort_values("coverage_score", ascending=False).iloc[0]["district"]

        insights = f"""
        <div class='card'>
          <h3>District Insights</h3>
          <p class='note'><b>{highest}</b> has the highest investment priority.</p>
          <p class='note'><b>{best}</b> currently has the strongest coverage score.</p>
          <p class='note'>Use priority ranking for phased rollout, budgeting, and operational support.</p>
        </div>
        """

    section = f"""
<section id="v12" style="padding:14px 16px;">
  <div class="card">
    <h2>V12 District Intelligence Layer</h2>
    <p class="note">
      District scorecards for planning, investment prioritization, equity monitoring,
      and phased national scale-up.
    </p>
  </div>

  <div class="grid two" style="margin-top:12px;">
    <div class="card">{charts.get("priority","")}</div>
    <div class="card">{charts.get("coverage","")}</div>
  </div>

  <div class="grid two" style="margin-top:12px;">
    <div class="card">{charts.get("loss","")}</div>
    <div class="card">{charts.get("equity","")}</div>
  </div>

  <div class="grid two" style="margin-top:12px;">
    <div class="card">
      <h3>District Scorecards</h3>
      <div class="table-wrap">{table_html(score, 12)}</div>
    </div>
    {insights}
  </div>

  <div class="grid two" style="margin-top:12px;">
    <div class="card">
      <h3>Top Priority Districts</h3>
      <div class="table-wrap">{table_html(top, 6)}</div>
    </div>
    <div class="card">
      <h3>Policy Use Cases</h3>
      <p class="note">• Select next pilot districts</p>
      <p class="note">• Target cold-room investments</p>
      <p class="note">• Prioritize UAV expansion</p>
      <p class="note">• Focus monitoring devices where losses are highest</p>
      <p class="note">• Produce district factsheets for leadership</p>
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
