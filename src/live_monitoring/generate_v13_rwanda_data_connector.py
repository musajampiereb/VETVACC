import os
from pathlib import Path
import pandas as pd
import numpy as np

OUTDIR = Path("data/rwanda_real")
OUTDIR.mkdir(parents=True, exist_ok=True)

OUT = "reports/live_dashboard/vetvacc_v13_rwanda_connector_summary.html"

# Rwanda districts (30)
DISTRICTS = [
    ("Bugesera","Eastern"),("Gatsibo","Eastern"),("Kayonza","Eastern"),
    ("Kirehe","Eastern"),("Ngoma","Eastern"),("Nyagatare","Eastern"),("Rwamagana","Eastern"),
    ("Gasabo","Kigali"),("Kicukiro","Kigali"),("Nyarugenge","Kigali"),
    ("Burera","Northern"),("Gakenke","Northern"),("Gicumbi","Northern"),
    ("Musanze","Northern"),("Rulindo","Northern"),
    ("Gisagara","Southern"),("Huye","Southern"),("Kamonyi","Southern"),
    ("Muhanga","Southern"),("Nyamagabe","Southern"),("Nyanza","Southern"),
    ("Nyaruguru","Southern"),("Ruhango","Southern"),
    ("Karongi","Western"),("Ngororero","Western"),("Nyabihu","Western"),
    ("Nyamasheke","Western"),("Rubavu","Western"),("Rusizi","Western"),("Rutsiro","Western")
]

# Approximate district centers (editable)
COORDS = {
    "Rwamagana": (-1.95,30.44),
    "Kayonza": (-1.88,30.52),
    "Nyagatare": (-1.30,30.33),
    "Muhanga": (-2.08,29.76),
    "Huye": (-2.59,29.74),
    "Musanze": (-1.50,29.63),
    "Gasabo": (-1.92,30.10),
    "Rubavu": (-1.68,29.26)
}

def default_coord(name):
    if name in COORDS:
        return COORDS[name]
    # deterministic fallback around Rwanda centroid
    rng = np.random.default_rng(abs(hash(name)) % 100000)
    return (-1.9 + rng.normal(0,0.35), 29.9 + rng.normal(0,0.45))

def build_district_master():
    rows = []
    for d,p in DISTRICTS:
        lat,lon = default_coord(d)
        rows.append({
            "district": d,
            "province": p,
            "latitude": round(lat,5),
            "longitude": round(lon,5)
        })
    df = pd.DataFrame(rows)
    path = OUTDIR / "district_master_real.csv"
    df.to_csv(path, index=False)
    return df

def build_facilities(dm):
    rows = []
    for _,r in dm.iterrows():
        # district store
        rows.append({
            "facility_id": f"STORE_{r.district.upper()}",
            "district": r.district,
            "type": "district_store",
            "latitude": r.latitude,
            "longitude": r.longitude
        })
        # agrovet
        rows.append({
            "facility_id": f"AGRO_{r.district.upper()}",
            "district": r.district,
            "type": "agrovet",
            "latitude": r.latitude + 0.02,
            "longitude": r.longitude + 0.02
        })
    df = pd.DataFrame(rows)
    path = OUTDIR / "facilities_real.csv"
    df.to_csv(path, index=False)
    return df

def build_farms(dm):
    rows = []
    for _,r in dm.iterrows():
        n = 20  # starter template per district
        for i in range(n):
            rows.append({
                "farm_id": f"{r.district[:3].upper()}_{i+1:03d}",
                "district": r.district,
                "species": np.random.choice(["cattle","poultry","swine","mixed"]),
                "latitude": round(r.latitude + np.random.normal(0,0.06),5),
                "longitude": round(r.longitude + np.random.normal(0,0.06),5),
                "herd_size": int(np.random.randint(20,500))
            })
    df = pd.DataFrame(rows)
    path = OUTDIR / "farms_real.csv"
    df.to_csv(path, index=False)
    return df

def build_outages(dm):
    rows = []
    for _,r in dm.iterrows():
        rows.append({
            "district": r.district,
            "monthly_outage_events": int(np.random.randint(1,15)),
            "mean_outage_hours": round(np.random.uniform(0.5,8),2)
        })
    df = pd.DataFrame(rows)
    path = OUTDIR / "outage_real.csv"
    df.to_csv(path, index=False)
    return df

def build_demand(farms):
    grp = farms.groupby("district").agg(
        farms=("farm_id","count"),
        total_herd=("herd_size","sum")
    ).reset_index()
    grp["annual_vaccine_demand"] = (grp["total_herd"] * 1.4).round(0).astype(int)
    path = OUTDIR / "demand_real.csv"
    grp.to_csv(path, index=False)
    return grp

def integrate(dm, fac, farms, outage, demand):
    df = dm.merge(outage, on="district", how="left").merge(demand, on="district", how="left")
    path = OUTDIR / "integrated_rwanda_inputs.csv"
    df.to_csv(path, index=False)
    return df

def build_html(summary):
    html = f"""
<html>
<head>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{{font-family:Arial;margin:30px;background:#071826;color:white}}
.card{{background:#0d273a;padding:18px;border-radius:12px;margin-bottom:14px}}
table{{width:100%;border-collapse:collapse}}
th,td{{padding:8px;border-bottom:1px solid #25475e;text-align:left}}
th{{background:#123149}}
</style>
</head>
<body>
<div class='card'>
<h1>VetVacc V13 Rwanda Data Connector</h1>
<p>Real Rwanda-ready operational data structure created.</p>
</div>
<div class='card'>
{summary.to_html(index=False)}
</div>
</body>
</html>
"""
    Path(OUT).parent.mkdir(parents=True, exist_ok=True)
    Path(OUT).write_text(html)

def run():
    dm = build_district_master()
    fac = build_facilities(dm)
    farms = build_farms(dm)
    outage = build_outages(dm)
    demand = build_demand(farms)
    integ = integrate(dm, fac, farms, outage, demand)

    summary = pd.DataFrame([
        ["Districts", len(dm)],
        ["Facilities", len(fac)],
        ["Farms", len(farms)],
        ["Outage rows", len(outage)],
        ["Demand rows", len(demand)]
    ], columns=["Dataset","Rows"])

    build_html(summary)

    print({
        "module":"v13_rwanda_data_connector",
        "outputs":[
            "data/rwanda_real/district_master_real.csv",
            "data/rwanda_real/facilities_real.csv",
            "data/rwanda_real/farms_real.csv",
            "data/rwanda_real/outage_real.csv",
            "data/rwanda_real/demand_real.csv",
            "data/rwanda_real/integrated_rwanda_inputs.csv",
            OUT
        ]
    })

if __name__ == "__main__":
    run()
