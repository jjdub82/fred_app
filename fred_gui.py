# fred_gui.py
import io
import sys
import json
import math
import time
import queue
import threading
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import requests
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import tkinter as tk 
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.dialogs import Messagebox

# -----------------------------
# CONFIG: put your FRED API key
# -----------------------------
FRED_API_KEY = "e935a1e42e22ab72d87c190f6ec0a0ed"
FRED_BASE = "https://api.stlouisfed.org/fred"

# ---------------------------------------------------------
# Report catalog: human-friendly items → search instructions
# Each entry defines how we search for the area & the nation.
# ---------------------------------------------------------
REPORT_CATALOG = {
    # Broad unemployment rate (BLS LAUS series via FRED) - available for states & many metros
    "Unemployment Rate (SA, %)": {
        "area_search": {
            "search_text_tpl": "{area} unemployment rate seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Unemployment Rate"],
            "units_like": "%",
        },
        "us_search": {
            "search_text": "United States unemployment rate seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Unemployment Rate"],
            "units_like": "%",
        }
    },

    # Total nonfarm employment (CES State/Area via FRED) - widespread availability
    "Total Nonfarm Employment (SA, Thous)": {
        "area_search": {
            "search_text_tpl": "{area} total nonfarm employment seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["All Employees", "Total Nonfarm"],
            "units_like": "Thousands",
        },
        "us_search": {
            "search_text": "All Employees Total Nonfarm United States seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["All Employees", "Total Nonfarm"],
            "units_like": "Thousands",
        }
    },

    # Manufacturing employment (CES State/Area) - available in most states & many metros
    "Manufacturing Employment (SA, Thous)": {
        "area_search": {
            "search_text_tpl": "{area} manufacturing employment seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["All Employees", "Manufacturing"],
            "units_like": "Thousands",
        },
        "us_search": {
            "search_text": "All Employees Manufacturing United States seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["All Employees", "Manufacturing"],
            "units_like": "Thousands",
        }
    },

    # CPI (All items) — many metros are available; where not, the app will warn and skip gracefully
    "CPI: All Items (SA, 1982-84=100)": {
        "area_search": {
            "search_text_tpl": "{area} consumer price index all items seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Consumer Price Index", "All Items"],
            "units_like": "Index",
        },
        "us_search": {
            "search_text": "Consumer Price Index for All Urban Consumers: All Items in U.S. City Average seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Consumer Price Index", "All Items"],
            "units_like": "Index",
        }
    },
}

# -----------------------
# Helper: tidy date utils
# -----------------------
def _as_date(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d")

def _safe_float(x):
    try:
        return float(x)
    except Exception:
        return math.nan

# ----------------------------------------
# FRED API: thin wrapper + smart searching
# ----------------------------------------
def fred_get(endpoint: str, params: Dict) -> Dict:
    p = dict(api_key=FRED_API_KEY, file_type="json")
    p.update(params or {})
    url = f"{FRED_BASE}/{endpoint}"
    r = requests.get(url, params=p, timeout=20)
    r.raise_for_status()
    return r.json()

def fred_series_observations(series_id: str, start_date: str, end_date: str) -> pd.DataFrame:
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

def _score_series_result(item: Dict, must_have: List[str], units_like: Optional[str]) -> float:
    """Heuristic scoring to pick the 'best' matching series from FRED search results."""
    title = item.get("title", "")
    units = (item.get("units", "") or "").lower()
    score = 0.0
    # Title keyword hits
    for token in must_have or []:
        if token.lower() in title.lower():
            score += 3.0
    # Units match heuristic
    if units_like:
        if units_like.lower() in units:
            score += 2.0
    # Prefer seasonally adjusted
    if "seasonally adjusted" in title.lower():
        score += 1.0
    # Prefer monthly
    if (item.get("frequency_short") or "").upper() == "M":
        score += 0.5
    return score

def fred_series_search(search_text: str,
                       must_have: List[str],
                       units_like: Optional[str],
                       extra_filters: Optional[Dict] = None,
                       limit: int = 50) -> Optional[Dict]:
    """
    Search FRED for the most relevant series given free text plus heuristics.
    Returns the winning JSON item (with series_id, title, units, etc.) or None.
    """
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
        # Score & select best
        best = None
        best_score = -1e9
        for it in items:
            s = _score_series_result(it, must_have, units_like)
            if s > best_score:
                best = it
                best_score = s
        return best
    except Exception:
        return None

# -------------------------------------------------
# Analysis: compute MoM/YoY + align area vs. nation
# -------------------------------------------------
def compute_changes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Assumes monthly frequency. Adds MoM % and YoY % change columns.
    """
    df = df.sort_values("date").copy()
    df["mom_pct"] = df["value"].pct_change(periods=1) * 100.0
    df["yoy_pct"] = df["value"].pct_change(periods=12) * 100.0
    return df

def align_pair(area_df: pd.DataFrame, us_df: pd.DataFrame) -> pd.DataFrame:
    """
    Outer-join area & US series by date and provide comparison columns.
    """
    a = area_df.rename(columns={"value": "area_value"})[["date", "area_value"]]
    u = us_df.rename(columns={"value": "us_value"})[["date", "us_value"]]
    out = pd.merge(a, u, on="date", how="outer").sort_values("date")
    # growth rates
    out["area_mom_pct"] = out["area_value"].pct_change(1) * 100.0
    out["us_mom_pct"]   = out["us_value"].pct_change(1) * 100.0
    out["area_yoy_pct"] = out["area_value"].pct_change(12) * 100.0
    out["us_yoy_pct"]   = out["us_value"].pct_change(12) * 100.0
    # diffs
    out["mom_diff_pp"] = out["area_mom_pct"] - out["us_mom_pct"]
    out["yoy_diff_pp"] = out["area_yoy_pct"] - out["us_yoy_pct"]
    return out

# --------------------------------
# GUI Application (ttkbootstrap)
# --------------------------------
class FredApp(tb.Window):
    def __init__(self):
        super().__init__(themename="cosmo")
        self.title("FRED Analyzer — Area vs. U.S.")
        self.geometry("1180x780")
        self.minsize(980, 640)

        # State
        self.current_chart_key: Optional[str] = None
        self.results_cache: Dict[str, Dict] = {}   # report_key -> dict(meta, df_pair, area_series, us_series)
        self._build_ui()

    def _build_ui(self):
        # --------------- Controls frame ---------------
        top = tb.Frame(self, padding=12)
        top.pack(side=TOP, fill=X)

        # Area inputs
        tb.Label(top, text="Area Type").grid(row=0, column=0, sticky=W, padx=(0,8))
        self.area_type = tb.Combobox(top, values=["State", "Metro"], state="readonly", width=10)
        self.area_type.set("State")
        self.area_type.grid(row=1, column=0, sticky=W, padx=(0,16))

        tb.Label(top, text="Area Name (e.g., Ohio or Cleveland, OH)").grid(row=0, column=1, sticky=W, padx=(0,8))
        self.area_name = tb.Entry(top, width=32)
        self.area_name.insert(0, "Ohio")
        self.area_name.grid(row=1, column=1, sticky=W, padx=(0,16))

        # Date range
        tb.Label(top, text="Start (YYYY-MM)").grid(row=0, column=2, sticky=W)
        self.start_entry = tb.Entry(top, width=10)
        self.start_entry.insert(0, "2015-01")
        self.start_entry.grid(row=1, column=2, sticky=W, padx=(0,16))

        tb.Label(top, text="End (YYYY-MM)").grid(row=0, column=3, sticky=W)
        self.end_entry = tb.Entry(top, width=10)
        self.end_entry.insert(0, datetime.today().strftime("%Y-%m"))
        self.end_entry.grid(row=1, column=3, sticky=W, padx=(0,16))

        # Reports list
        tb.Label(top, text="Report Groups").grid(row=0, column=4, sticky=W)
        self.reports_box = tk.Listbox(top, height=6, selectmode=tk.MULTIPLE, exportselection=False)
        for k in REPORT_CATALOG.keys():
            self.reports_box.insert(END, k)
        self.reports_box.grid(row=1, column=4, sticky=W, padx=(0,16))

        # Buttons
        btns = tb.Frame(top)
        btns.grid(row=1, column=5, sticky=E)

        self.preview_btn = tb.Button(btns, text="Preview Analysis", bootstyle=PRIMARY, command=self.on_preview)
        self.preview_btn.grid(row=0, column=0, padx=(0,8))

        self.export_btn = tb.Button(btns, text="Export CSV", bootstyle=SECONDARY, command=self.on_export, state=DISABLED)
        self.export_btn.grid(row=0, column=1, padx=(0,8))

        self.save_chart_btn = tb.Button(btns, text="Save Chart", bootstyle=SUCCESS, command=self.on_save_chart, state=DISABLED)
        self.save_chart_btn.grid(row=0, column=2)

        # --------------- Status ---------------
        self.status = tb.Label(self, text="Ready.", anchor=W, bootstyle="secondary", padding=8)
        self.status.pack(side=TOP, fill=X, pady=(4,0))

        # --------------- Middle: Chart selector + canvas ---------------
        mid = tb.Frame(self, padding=12)
        mid.pack(side=TOP, fill=BOTH, expand=YES)

        # Chart selector
        topbar = tb.Frame(mid)
        topbar.pack(side=TOP, fill=X)
        tb.Label(topbar, text="Chart:").pack(side=LEFT)
        self.chart_selector = tb.Combobox(topbar, values=[], state="readonly", width=42)
        self.chart_selector.pack(side=LEFT, padx=(8,16))
        self.chart_selector.bind("<<ComboboxSelected>>", lambda e: self.redraw_chart())

        # Figure canvas
        self.fig = Figure(figsize=(7.6, 4.6), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.ax.set_title("No data yet.")
        self.ax.grid(True, alpha=0.3)
        self.canvas = FigureCanvasTkAgg(self.fig, master=mid)
        self.canvas_widget = self.canvas.get_tk_widget()
        self.canvas_widget.pack(side=TOP, fill=BOTH, expand=YES, pady=(8,8))

        # --------------- Bottom Table ---------------
        bot = tb.Frame(self, padding=12)
        bot.pack(side=BOTTOM, fill=BOTH)

        cols = ("report", "as_of", "area_value", "us_value", "mom_area", "mom_us", "yoy_area", "yoy_us", "yoy_diff_pp")
        self.table = tb.Treeview(bot, columns=cols, show="headings", height=10, bootstyle="info")
        headings = {
            "report": "Report",
            "as_of": "As Of",
            "area_value": "Area Value",
            "us_value": "U.S. Value",
            "mom_area": "Area MoM %",
            "mom_us": "U.S. MoM %",
            "yoy_area": "Area YoY %",
            "yoy_us": "U.S. YoY %",
            "yoy_diff_pp": "Area − U.S. YoY (pp)",
        }
        for c in cols:
            self.table.heading(c, text=headings[c])
            self.table.column(c, width=120 if c != "report" else 260, anchor=E if c not in ("report", "as_of") else W)
        self.table.pack(side=LEFT, fill=BOTH, expand=YES)

        sb = tb.Scrollbar(bot, orient=VERTICAL, command=self.table.yview)
        self.table.configure(yscroll=sb.set)
        sb.pack(side=RIGHT, fill=Y)

    # -------------------------
    # UI Helpers
    # -------------------------
    def _set_status(self, txt: str, style: str = "secondary"):
        self.status.configure(text=txt, bootstyle=style)
        self.status.update_idletasks()

    def _selected_reports(self) -> List[str]:
        idxs = self.reports_box.curselection()
        if not idxs:
            return []
        return [self.reports_box.get(i) for i in idxs]

    def _date_bounds(self) -> Tuple[str, str]:
        s = self.start_entry.get().strip() + "-01"
        e_year, e_month = self.end_entry.get().strip().split("-")
        # end as last day rough: just pass YYYY-MM-28+ should be fine; FRED clips
        e = f"{e_year}-{e_month}-28"
        return s, e

    # -------------------------
    # Actions
    # -------------------------
    def on_preview(self):
        area_type = self.area_type.get().strip()
        area_name = self.area_name.get().strip()
        reports = self._selected_reports()
        if not area_name:
            Messagebox.show_error("Please enter an Area Name (e.g., 'Ohio' or 'Cleveland, OH').", "Missing area")
            return
        if not reports:
            Messagebox.show_error("Please select at least one Report Group.", "No reports selected")
            return

        start_date, end_date = self._date_bounds()
        self._set_status("Searching FRED and loading series…", "info")
        self.preview_btn.configure(state=DISABLED)
        self.export_btn.configure(state=DISABLED)
        self.save_chart_btn.configure(state=DISABLED)
        self.table.delete(*self.table.get_children())
        self.ax.clear()
        self.ax.set_title("Loading…")
        self.ax.grid(True, alpha=0.3)
        self.canvas.draw()

        # Run in a thread to keep UI responsive
        def work():
            errors = []
            results = {}
            for rkey in reports:
                meta = REPORT_CATALOG[rkey]
                area_q = meta["area_search"]["search_text_tpl"].format(area=area_name)
                area_filters = meta["area_search"].get("filters", {})
                must_have = meta["area_search"].get("must_have", [])
                units_like = meta["area_search"].get("units_like")

                us_q = meta["us_search"]["search_text"]
                us_filters = meta["us_search"].get("filters", {})
                us_must_have = meta["us_search"].get("must_have", [])
                us_units_like = meta["us_search"].get("units_like")

                area_item = fred_series_search(area_q, must_have, units_like, area_filters)
                us_item = fred_series_search(us_q, us_must_have, us_units_like, us_filters)

                if not area_item or not us_item:
                    errors.append(f"Could not resolve series for '{rkey}'. "
                                  f"{'Area not found.' if not area_item else ''} {'U.S. not found.' if not us_item else ''}")
                    continue

                try:
                    a_df = fred_series_observations(area_item["id"], start_date, end_date)
                    u_df = fred_series_observations(us_item["id"], start_date, end_date)
                except Exception as ex:
                    errors.append(f"Download error for '{rkey}': {ex}")
                    continue

                if a_df.empty or u_df.empty:
                    errors.append(f"No data for '{rkey}' (Area or U.S.).")
                    continue

                pair = align_pair(a_df, u_df)
                results[rkey] = {
                    "meta": {
                        "area_series_id": area_item["id"],
                        "area_title": area_item["title"],
                        "us_series_id": us_item["id"],
                        "us_title": us_item["title"],
                        "units": area_item.get("units") or us_item.get("units") or "",
                    },
                    "data": pair
                }

            return results, errors

        def done(res):
            results, errors = res
            self.results_cache = results

            # Populate table summary
            for rkey, pack in results.items():
                df = pack["data"].dropna(subset=["area_value", "us_value"])
                if df.empty:
                    continue
                last = df.iloc[-1]
                row = (
                    rkey,
                    last["date"].strftime("%Y-%m-%d"),
                    f"{last['area_value']:.3f}",
                    f"{last['us_value']:.3f}",
                    f"{last['area_mom_pct']:.2f}" if pd.notna(last["area_mom_pct"]) else "",
                    f"{last['us_mom_pct']:.2f}" if pd.notna(last["us_mom_pct"]) else "",
                    f"{last['area_yoy_pct']:.2f}" if pd.notna(last["area_yoy_pct"]) else "",
                    f"{last['us_yoy_pct']:.2f}" if pd.notna(last["us_yoy_pct"]) else "",
                    f"{last['yoy_diff_pp']:.2f}" if pd.notna(last["yoy_diff_pp"]) else "",
                )
                self.table.insert("", END, values=row)

            # Chart selector
            keys = list(results.keys())
            self.chart_selector.configure(values=keys)
            if keys:
                self.chart_selector.set(keys[0])
                self.current_chart_key = keys[0]
                self.redraw_chart()
                self.export_btn.configure(state=NORMAL)
                self.save_chart_btn.configure(state=NORMAL)
                self._set_status(f"Loaded {len(keys)} report(s).", "success")
            else:
                self.ax.clear()
                self.ax.set_title("No results.")
                self.ax.grid(True, alpha=0.3)
                self.canvas.draw()
                self._set_status("No results.", "danger")

            if errors:
                Messagebox.show_warning("\n".join(errors), "Some items could not be loaded")

            self.preview_btn.configure(state=NORMAL)

        threading.Thread(target=lambda: self._thread_runner(work, done), daemon=True).start()

    def _thread_runner(self, worker_fn, callback):
        try:
            res = worker_fn()
        except Exception as ex:
            self._set_status(f"Error: {ex}", "danger")
            self.preview_btn.configure(state=NORMAL)
            return
        self.after(0, lambda: callback(res))

    def redraw_chart(self):
        key = self.chart_selector.get()
        if not key or key not in self.results_cache:
            return
        pack = self.results_cache[key]
        df = pack["data"].copy()

        self.ax.clear()
        self.ax.grid(True, alpha=0.3)
        # Plot both series
        self.ax.plot(df["date"], df["area_value"], label="Area")
        self.ax.plot(df["date"], df["us_value"], label="U.S.")
        meta = pack["meta"]
        ttl = f"{key}\nArea: {meta['area_title']}  |  U.S.: {meta['us_title']}"
        self.ax.set_title(ttl, fontsize=11)
        self.ax.set_xlabel("Date")
        self.ax.set_ylabel(meta.get("units", ""))
        self.ax.legend(loc="best")
        self.canvas.draw()

    def on_export(self):
        if not self.results_cache:
            Messagebox.show_info("Nothing to export yet.", "Export")
            return
        # Build long tidy CSV
        frames = []
        for rkey, pack in self.results_cache.items():
            df = pack["data"].copy()
            df.insert(1, "report", rkey)
            frames.append(df)
        out = pd.concat(frames, ignore_index=True)
        fname = f"fred_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        out.to_csv(fname, index=False)
        Messagebox.show_info(f"Saved: {fname}", "Export complete")

    def on_save_chart(self):
        key = self.chart_selector.get()
        if not key:
            Messagebox.show_info("No chart selected.", "Save chart")
            return
        fname = f"fred_chart_{key.replace(' ', '_').replace(':','')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        self.fig.savefig(fname, bbox_inches="tight", dpi=150)
        Messagebox.show_info(f"Saved chart: {fname}", "Saved")

# -------------
# Entrypoint
# -------------
if __name__ == "__main__":
    app = FredApp()
    app.mainloop()
