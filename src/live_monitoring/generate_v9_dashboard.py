import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

SUMMARY = "data/live_monitoring/live_effective_dose_summary.csv"
BATCH = "data/live_monitoring/live_batch_potency_status.csv"
RISK = "data/live_monitoring/live_facility_risk_summary.csv"

V8_FILE = "reports/live_dashboard/vetvacc_v8_command_center.html"
OUT = "reports/live_dashboard/vetvacc_v9_command_center.html"


def fig_html(fig):
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"responsive": True})


def load_data():
    summary = pd.read_csv(SUMMARY) if os.path.exists(SUMMARY) else pd.DataFrame()
    batch = pd.read_csv(BATCH) if os.path.exists(BATCH) else pd.DataFrame()
    risk = pd.read_csv(RISK) if os.path.exists(RISK) else pd.DataFrame()
    return summary, batch, risk


def build_charts(summary, batch, risk):
    charts = {}

    # 1 Effective doses by scenario
    if not summary.empty:
        fig1 = px.bar(
            summary,
            x="scenario",
            y="effective_doses",
            text="effective_doses",
            title="Effective Doses by Scenario"
        )
        fig1.update_layout(template="plotly_white", height=360)
        charts["effective"] = fig_html(fig1)

        # 2 Retained potency
        fig2 = px.bar(
            summary,
            x="scenario",
            y="retained_potency_mean",
            text_auto=".2f",
            title="Mean Retained Potency by Scenario"
        )
        fig2.update_layout(template="plotly_white", height=360, yaxis_range=[0,1])
        charts["potency"] = fig_html(fig2)

        # 3 Waterfall-like loss chart
        summary["loss_pct"] = (
            (summary["doses_lost"] / summary["doses_shipped"]).fillna(0) * 100
        )
        fig3 = px.bar(
            summary,
            x="scenario",
            y="doses_lost",
            text="doses_lost",
            title="Dose Loss by Scenario"
        )
        fig3.update_layout(template="plotly_white", height=360)
        charts["loss"] = fig_html(fig3)

    # 4 Temperature distribution
    if not batch.empty and "avg_temp_c" in batch.columns:
        fig4 = px.histogram(
            batch,
            x="avg_temp_c",
            nbins=20,
            title="Average Batch Temperature Distribution"
        )
        fig4.update_layout(template="plotly_white", height=360)
        charts["temp"] = fig_html(fig4)

    # 5 Facility risk
    if not risk.empty:
        cols = risk.columns.tolist()
        num_cols = [c for c in cols if c != cols[0]]
        if num_cols:
            metric = num_cols[0]
            top = risk.sort_values(metric, ascending=False).head(10)
            fig5 = px.bar(
                top,
                x=cols[0],
                y=metric,
                title=f"Highest-Risk Facilities ({metric})"
            )
            fig5.update_layout(template="plotly_white", height=360)
            charts["risk"] = fig_html(fig5)

    return charts


def insight_cards(summary):
    if summary.empty:
        return "<p>No summary data available.</p>"

    best = summary.sort_values("effective_doses", ascending=False).iloc[0]
    worst = summary.sort_values("effective_doses", ascending=True).iloc[0]

    txt = f"""
    <div class='insight'>
      <h3>Best performing scenario</h3>
      <p><b>{best['scenario']}</b> delivered the highest effective doses.</p>
    </div>

    <div class='insight'>
      <h3>Lowest performing scenario</h3>
      <p><b>{worst['scenario']}</b> delivered the lowest effective doses.</p>
    </div>

    <div class='insight'>
      <h3>Operational interpretation</h3>
      <p>
      If Combined performs best, it suggests stronger storage continuity plus faster delivery.
      If UAV performs best, transport time may be the key bottleneck.
      If CCH performs best, storage gaps may dominate losses.
      </p>
    </div>
    """
    return txt


def run():
    summary, batch, risk = load_data()
    charts = build_charts(summary, batch, risk)

    # Load V8 page if available
    base = ""
    if os.path.exists(V8_FILE):
        base = Path(V8_FILE).read_text()

    # New section HTML
    section = f"""
    <section id="v9" style="padding:14px 16px;">
      <div class="card">
        <h2>V9 Potency Intelligence</h2>
        <p class="note">
        Advanced analytics for biologically effective doses, potency retention, thermal stress and risk prioritization.
        </p>
      </div>

      <div class="grid two" style="margin-top:12px;">
        <div class="card">{charts.get("effective","")}</div>
        <div class="card">{charts.get("potency","")}</div>
      </div>

      <div class="grid two" style="margin-top:12px;">
        <div class="card">{charts.get("loss","")}</div>
        <div class="card">{charts.get("temp","")}</div>
      </div>

      <div class="grid two" style="margin-top:12px;">
        <div class="card">{charts.get("risk","")}</div>
        <div class="card">{insight_cards(summary)}</div>
      </div>
    </section>
    """

    if "</main>" in base:
        out_html = base.replace("</main>", section + "\n</main>")
    else:
        out_html = f"<html><body>{section}</body></html>"

    Path(OUT).write_text(out_html)
    print({"dashboard": OUT})


if __name__ == "__main__":
    run()
