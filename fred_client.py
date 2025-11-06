# fred_client.py
from typing import Dict, List, Optional, Tuple
import requests
import pandas as pd

from config import FRED_API_KEY, FRED_BASE

HARD_CODED_MSAS = [
    "New York-Newark-Jersey City, NY-NJ-PA",
    "Los Angeles-Long Beach-Anaheim, CA",
    "Chicago-Naperville-Elgin, IL-IN-WI",
    "Dallas-Fort Worth-Arlington, TX",
    "Houston-The Woodlands-Sugar Land, TX",
    "Washington-Arlington-Alexandria, DC-VA-MD-WV",
    "Philadelphia-Camden-Wilmington, PA-NJ-DE-MD",
    "Miami-Fort Lauderdale-Pompano Beach, FL",
    "Atlanta-Sandy Springs-Alpharetta, GA",
    "Boston-Cambridge-Newton, MA-NH",
    "San Francisco-Oakland-Berkeley, CA",
    "Phoenix-Mesa-Chandler, AZ",
    "Riverside-San Bernardino-Ontario, CA",
    "Detroit-Warren-Dearborn, MI",
    "Seattle-Tacoma-Bellevue, WA",
    "Minneapolis-St. Paul-Bloomington, MN-WI",
    "San Diego-Chula Vista-Carlsbad, CA",
    "Tampa-St. Petersburg-Clearwater, FL",
    "Denver-Aurora-Lakewood, CO",
    "Cleveland-Elyria, OH",
    "Columbus, OH",
    "Cincinnati, OH-KY-IN",
    "Charlotte-Concord-Gastonia, NC-SC",
    "Indianapolis-Carmel-Anderson, IN",
    "Pittsburgh, PA",
]

def fred_get(endpoint: str, params: Dict) -> Dict:
    p = dict(api_key=FRED_API_KEY, file_type="json")
    p.update(params or {})
    url = f"{FRED_BASE}/{endpoint}"
    r = requests.get(url, params=p, timeout=20)
    r.raise_for_status()
    return r.json()

def series_observations(series_id: str, start_date: str, end_date: str) -> pd.DataFrame:
    j = fred_get("series/observations", {
        "series_id": series_id,
        "observation_start": start_date,
        "observation_end": end_date
    })
    obs = j.get("observations", [])
    df = pd.DataFrame(obs)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"].replace(".", None), errors="coerce")
    df["series_id"] = series_id
    return df[["date", "value", "series_id"]]

def _score(item: Dict, must_have: List[str], units_like: Optional[str]) -> float:
    title = item.get("title", "")
    units = (item.get("units", "") or "").lower()
    freq = (item.get("frequency_short") or "").upper()
    score = 0.0
    for token in must_have or []:
        if token.lower() in title.lower():
            score += 3.0
    if units_like and units_like.lower() in units:
        score += 2.0
    if "seasonally adjusted" in title.lower():
        score += 1.2
    if "metropolitan statistical area" in title.lower() or "msa" in title.lower():
        score += 0.6
    if freq == "M":
        score += 0.5
    try:
        score += min(float(item.get("popularity", 0)) / 100.0, 1.0)
    except Exception:
        pass
    return score

def search_series(search_text: str,
                  must_have: List[str],
                  units_like: Optional[str],
                  extra_filters: Optional[Dict] = None,
                  limit: int = 50) -> Optional[Dict]:
    params = {
        "search_text": search_text,
        "limit": str(limit),
        "order_by": "popularity",
        "sort_order": "desc",
    }
    if extra_filters:
        params.update(extra_filters)
    try:
        j = fred_get("series/search", params)
        items = j.get("seriess", [])
        if not items:
            return None
        best = None
        best_score = -1e9
        for it in items:
            s = _score(it, must_have, units_like)
            if s > best_score:
                best = it
                best_score = s
        return best
    except Exception:
        return None

def search_msas(limit: int = 400) -> List[str]:
    """Robust metro discovery via multiple queries; safe fallback list."""
    queries = [
        "unemployment rate seasonally adjusted metropolitan statistical area",
        "All Employees Total Nonfarm metropolitan statistical area seasonally adjusted",
        "Consumer Price Index all items metropolitan area seasonally adjusted",
    ]
    results = set()
    try:
        for q in queries:
            j = fred_get("series/search", {
                "search_text": q,
                "order_by": "popularity",
                "sort_order": "desc",
                "limit": str(limit // len(queries))
            })
            for it in j.get("seriess", []):
                title = it.get("title", "")
                low = title.lower()
                if " in " in low:
                    seg = title.split(" in ", 1)[1]
                    seg = seg.split("(")[0].strip()
                    if seg and "," in seg:
                        results.add(seg)
        return sorted(results) if results else HARD_CODED_MSAS.copy()
    except Exception:
        return HARD_CODED_MSAS.copy()
