# analysis.py
import pandas as pd

def align_pair(area_df: pd.DataFrame, us_df: pd.DataFrame) -> pd.DataFrame:
    a = area_df.rename(columns={"value": "area_value"})[["date", "area_value"]]
    u = us_df.rename(columns={"value": "us_value"})[["date", "us_value"]]
    out = pd.merge(a, u, on="date", how="outer").sort_values("date")
    out["area_mom_pct"] = out["area_value"].pct_change(1) * 100.0
    out["us_mom_pct"]   = out["us_value"].pct_change(1) * 100.0
    out["area_yoy_pct"] = out["area_value"].pct_change(12) * 100.0
    out["us_yoy_pct"]   = out["us_value"].pct_change(12) * 100.0
    out["mom_diff_pp"]  = out["area_mom_pct"] - out["us_mom_pct"]
    out["yoy_diff_pp"]  = out["area_yoy_pct"] - out["us_yoy_pct"]
    return out
