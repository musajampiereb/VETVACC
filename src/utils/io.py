from pathlib import Path
import pandas as pd, json
ROOT=Path(__file__).resolve().parents[2]
def p(*parts): return ROOT.joinpath(*parts)
def read_csv(rel): return pd.read_csv(p(rel))
def write_csv(df, rel):
    out=p(rel); out.parent.mkdir(parents=True, exist_ok=True); df.to_csv(out,index=False); return out
def write_json(obj, rel):
    out=p(rel); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(obj,indent=2)); return out
