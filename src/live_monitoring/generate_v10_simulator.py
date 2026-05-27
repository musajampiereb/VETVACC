from pathlib import Path

OUT = "reports/live_dashboard/vetvacc_v10_executive_simulator.html"

html = """
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VetVacc V10 Executive Simulator</title>
<style>
body{
  margin:0;padding:24px;
  font-family:Arial,sans-serif;
  background:#071826;color:#f5fbff;
}
.wrap{
  display:grid;
  grid-template-columns:1fr 1fr;
  gap:16px;
}
.card{
  background:#0d273a;
  border:1px solid #25475e;
  border-radius:12px;
  padding:18px;
}
h1,h2,h3{margin-top:0}
label{display:block;margin-top:12px;font-size:14px}
input[type=range]{width:100%}
.kpis{
  display:grid;
  grid-template-columns:1fr 1fr;
  gap:12px;
  margin-top:14px;
}
.kpi{
  background:#123149;
  border-radius:10px;
  padding:14px;
}
.kpi .v{
  font-size:28px;
  font-weight:800;
}
.note{color:#b8cfdf;line-height:1.45}
button{
  margin-top:16px;
  padding:10px 14px;
  border:none;border-radius:8px;
  background:#4aa8ff;color:white;
  font-weight:700;cursor:pointer;
}
@media(max-width:900px){
  .wrap{grid-template-columns:1fr}
}
</style>
</head>
<body>

<h1>VetVacc V10 Executive Simulator</h1>
<p class="note">Adjust assumptions and test policy scenarios instantly.</p>

<div class="wrap">
  <div class="card">
    <h2>Controls</h2>

    <label>CCH hubs: <span id="cchVal">6</span></label>
    <input id="cch" type="range" min="0" max="20" value="6">

    <label>UAV range (km): <span id="uavVal">80</span></label>
    <input id="uav" type="range" min="20" max="150" value="80">

    <label>Outage severity (%): <span id="outVal">20</span></label>
    <input id="outage" type="range" min="0" max="60" value="20">

    <label>Demand growth (%): <span id="demVal">0</span></label>
    <input id="demand" type="range" min="-20" max="80" value="0">

    <label>Temperature stress (%): <span id="tempVal">0</span></label>
    <input id="temp" type="range" min="0" max="80" value="0">

    <label>Budget level: <span id="budVal">100</span></label>
    <input id="budget" type="range" min="20" max="200" value="100">

    <button onclick="simulate()">Run Simulation</button>
  </div>

  <div class="card">
    <h2>Results</h2>

    <div class="kpis">
      <div class="kpi"><div class="v" id="eff">13090</div><div>Effective doses</div></div>
      <div class="kpi"><div class="v" id="cov">78</div><div>Coverage score</div></div>
      <div class="kpi"><div class="v" id="eq">72</div><div>Equity score</div></div>
      <div class="kpi"><div class="v" id="cost">100</div><div>Cost index</div></div>
    </div>

    <div class="card" style="margin-top:14px;background:#123149">
      <h3>Recommendation</h3>
      <p id="rec">Combined model recommended under current assumptions.</p>
    </div>
  </div>
</div>

<script>
function gv(id){
  return parseFloat(document.getElementById(id).value);
}

function simulate(){
  const cch = gv("cch");
  const uav = gv("uav");
  const outage = gv("outage");
  const demand = gv("demand");
  const temp = gv("temp");
  const budget = gv("budget");

  document.getElementById("cchVal").textContent = cch;
  document.getElementById("uavVal").textContent = uav;
  document.getElementById("outVal").textContent = outage;
  document.getElementById("demVal").textContent = demand;
  document.getElementById("tempVal").textContent = temp;
  document.getElementById("budVal").textContent = budget;

  let eff = 13090;
  eff *= (1 + cch*0.015);
  eff *= (1 + (uav-80)*0.003);
  eff *= (1 - outage*0.006);
  eff *= (1 + demand*0.002);
  eff *= (1 - temp*0.004);
  eff *= (budget/100);
  eff = Math.max(0, Math.round(eff));

  let cov = Math.min(100, Math.round(55 + cch*1.5 + uav/8 - outage*0.4));
  let eq  = Math.min(100, Math.round(50 + cch*1.8 + uav/12 - outage*0.3));
  let cost = Math.round(40 + cch*4 + uav*0.4 + budget*0.3);

  let rec = "Baseline";
  if(cch >= 4 && uav >= 70) rec = "Combined";
  else if(cch >= 4) rec = "CCH";
  else if(uav >= 70) rec = "UAV";

  document.getElementById("eff").textContent = eff;
  document.getElementById("cov").textContent = cov;
  document.getElementById("eq").textContent = eq;
  document.getElementById("cost").textContent = cost;
  document.getElementById("rec").textContent = rec + " model recommended under current assumptions.";
}

document.querySelectorAll("input").forEach(el=>{
  el.addEventListener("input", simulate);
});

window.onload = simulate;
</script>

</body>
</html>
"""

Path(OUT).write_text(html)
print({"dashboard": OUT})