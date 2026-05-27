from __future__ import annotations
from pathlib import Path
import json
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[2]

def p(rel: str | Path) -> Path:
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    return path

def read_csv(rel: str | Path) -> pd.DataFrame:
    return pd.read_csv(p(rel))

def write_csv(df: pd.DataFrame, rel: str | Path) -> None:
    out = p(rel)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)

def write_json(obj, rel: str | Path) -> None:
    out = p(rel)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(obj, indent=2), encoding="utf-8")

def norm01(series: pd.Series, invert: bool = False) -> pd.Series:
    s = pd.to_numeric(series, errors="coerce")
    s = s.fillna(s.median())
    mn, mx = float(s.min()), float(s.max())
    if abs(mx - mn) < 1e-9:
        out = pd.Series(0.5, index=s.index)
    else:
        out = (s - mn) / (mx - mn)
    return 1 - out if invert else out
