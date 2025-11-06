# fred_app_clean.py
import threading
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import requests
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import ttkbootstrap as tb
from ttkbootstrap.constants import *
from ttkbootstrap.dialogs import Messagebox
import tkinter as tk

# -----------------------------
# CONFIG
# -----------------------------
FRED_API_KEY = "e935a1e42e22ab72d87c190f6ec0a0ed"
FRED_BASE = "https://api.stlouisfed.org/fred"

# Thermo Fisher–style palette
TFS_RED   = "#DA291C"   # area line
TFS_BLUE  = "#005B94"   # US line
TFS_CHAR  = "#2F2F2F"   # axis/labels
TFS_SILV  = "#B5B5B5"   # light grid

matplotlib.rcParams.update({
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.edgecolor": TFS_CHAR,
    "text.color": TFS_CHAR,
    "axes.labelcolor": TFS_CHAR,
    "xtick.color": TFS_CHAR,
    "ytick.color": TFS_CHAR,
    "grid.color": TFS_SILV,
    "grid.alpha": 0.25,
    "figure.autolayout": False,
})

AREA_COLOR = TFS_RED
US_COLOR   = TFS_BLUE

# ---------------------------------------------------------
# Report catalog
# ---------------------------------------------------------
REPORT_CATALOG = {
    "Unemployment Rate (SA, %)": {
        "area_search": {
            "search_text_tpl": "{area} unemployment rate seasonally adjusted metropolitan statistical area",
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
    "Total Nonfarm Employment (SA, Thous)": {
        "area_search": {
            "search_text_tpl": "{area} all employees total nonfarm seasonally adjusted",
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
    "Manufacturing Employment (SA, Thous)": {
        "area_search": {
            "search_text_tpl": "{area} all employees manufacturing seasonally adjusted",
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
    # JOLTS (metro rarely available; fallback to state or U.S.)
    "JOLTS: Job Openings (SA, Thous)": {
        "area_search": {
            "search_text_tpl": "{area} job openings jolts seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Job Openings"],
            "units_like": "Thousands",
            "fallback": "state_or_us",
        },
        "us_search": {
            "search_text": "Job Openings: Total Nonfarm United States seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Job Openings"],
            "units_like": "Thousands",
        }
    },
    # Housing — FHFA or Case-Shiller
    "Home Prices (Index)": {
        "area_search": {
            "search_text_tpl": "{area} home price index seasonally adjusted",
            "filters": {},
            "must_have": ["Home Price Index"],
            "units_like": "Index",
        },
        "us_search": {
            "search_text": "United States home price index seasonally adjusted",
            "filters": {},
            "must_have": ["Home Price Index"],
            "units_like": "Index",
        }
    },
    # New construction — Building Permits
    "Building Permits: Total Units (NSA)": {
        "area_search": {
            "search_text_tpl": "{area} building permits total units",
            "filters": {},
            "must_have": ["Building Permits"],
            "units_like": "Units",
        },
        "us_search": {
            "search_text": "New Private Housing Units Authorized by Building Permits for the United States",
            "filters": {},
            "must_have": ["Building Permits"],
            "units_like": "Units",
        }
    },
}

# ----- Robust metro discovery with fallback -----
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

# ---------------- FRED helpers ----------------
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
    title = item.get("title", "")
    units = (item.get("units", "") or "").lower()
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
    if (item.get("frequency_short") or "").upper() == "M":
        score += 0.5
    try:
        score += min(float(item.get("popularity", 0)) / 100.0, 1.0)
    except Exception:
        pass
    return score

def fred_series_search(search_text: str,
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
        best, best_score = None, -1e9
        for it in items:
            s = _score_series_result(it, must_have, units_like)
            if s > best_score:
                best, best_score = it, s
        return best
    except Exception:
        return None

def fred_search_msas(limit: int = 400) -> List[str]:
    """Union of several metro-oriented queries; falls back to a curated list."""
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

# -------------- Analysis helpers --------------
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

# -------------- GUI --------------
class FredApp(tb.Window):
    def __init__(self):
        super().__init__(themename="cosmo")
        self.title("FRED Analyzer — Area vs. U.S.")
        self.geometry("1180x780")
        self.minsize(980, 640)

        self.results_cache: Dict[str, Dict] = {}
        self.current_chart_key: Optional[str] = None
        self._all_metros: List[str] = []

        self._build_ui()

    def _build_ui(self):
        # Top controls
        top = tb.Frame(self, padding=12)
        top.pack(side=TOP, fill=X)

        tb.Label(top, text="Area Type").grid(row=0, column=0, sticky=W, padx=(0,8))
        self.area_type = tb.Combobox(top, values=["State", "Metro"], state="readonly", width=10)
        self.area_type.set("State")
        self.area_type.grid(row=1, column=0, sticky=W, padx=(0,16))

        tb.Label(top, text="Area").grid(row=0, column=1, sticky=W, padx=(0,8))
        self.area_name = tb.Entry(top, width=32)
        self.area_name.insert(0, "Ohio")
        self.area_name.grid(row=1, column=1, sticky=W, padx=(0,8))

        self.pick_metro_btn = tb.Button(top, text="Pick Metro…", bootstyle=INFO, command=self._open_metro_picker)
        self.pick_metro_btn.grid(row=1, column=2, padx=(0,16))

        tb.Label(top, text="Start (YYYY-MM)").grid(row=0, column=3, sticky=W)
        self.start_entry = tb.Entry(top, width=10)
        self.start_entry.insert(0, "2015-01")
        self.start_entry.grid(row=1, column=3, sticky=W, padx=(0,16))

        tb.Label(top, text="End (YYYY-MM)").grid(row=0, column=4, sticky=W)
        self.end_entry = tb.Entry(top, width=10)
        self.end_entry.insert(0, datetime.today().strftime("%Y-%m"))
        self.end_entry.grid(row=1, column=4, sticky=W, padx=(0,16))

        tb.Label(top, text="Report Groups").grid(row=0, column=5, sticky=W)
        self.reports_box = tk.Listbox(top, height=6, selectmode=tk.MULTIPLE, exportselection=False)
        for k in REPORT_CATALOG.keys():
            self.reports_box.insert(tk.END, k)
        self.reports_box.grid(row=1, column=5, sticky=W, padx=(0,16))

        self.preview_btn = tb.Button(top, text="Preview Analysis", bootstyle=PRIMARY, command=self.on_preview)
        self.preview_btn.grid(row=1, column=6, padx=(0,8))

        self.export_btn = tb.Button(top, text="Export CSV", bootstyle=SECONDARY, command=self.on_export, state=DISABLED)
        self.export_btn.grid(row=1, column=7, padx=(0,8))

        self.save_chart_btn = tb.Button(top, text="Save Chart", bootstyle=SUCCESS, command=self.on_save_chart, state=DISABLED)
        self.save_chart_btn.grid(row=1, column=8, padx=(0,0))

        # Status
        self.status = tb.Label(self, text="Ready.", anchor=W, bootstyle="secondary", padding=8)
        self.status.pack(side=TOP, fill=X, pady=(4,0))

        # Middle: chart selector + canvas
        mid = tb.Frame(self, padding=12)
        mid.pack(side=TOP, fill=BOTH, expand=YES)

        topbar = tb.Frame(mid)
        topbar.pack(side=TOP, fill=X)
        tb.Label(topbar, text="Chart:").pack(side=LEFT)
        self.chart_selector = tb.Combobox(topbar, values=[], state="readonly", width=48)
        self.chart_selector.pack(side=LEFT, padx=(8,16))
        self.chart_selector.bind("<<ComboboxSelected>>", lambda e: self.redraw_chart())

        self.fig = Figure(figsize=(7.6, 4.6), dpi=110)
        self.ax = self.fig.add_subplot(111)
        self._init_axes()
        self.canvas = FigureCanvasTkAgg(self.fig, master=mid)
        self.canvas_widget = self.canvas.get_tk_widget()
        self.canvas_widget.pack(side=TOP, fill=BOTH, expand=YES, pady=(8,8))

        # Bottom: results table
        bot = tb.Frame(self, padding=12)
        bot.pack(side=BOTTOM, fill=BOTH)

        cols = ("report", "as_of", "area_value", "us_value", "mom_area", "mom_us", "yoy_area", "yoy_us", "yoy_diff_pp")
        self.table = tb.Treeview(bot, columns=cols, show="headings", height=12, bootstyle="info")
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
            self.table.column(c, width=120 if c != "report" else 260, anchor=tk.E if c not in ("report", "as_of") else tk.W)
        self.table.pack(side=LEFT, fill=BOTH, expand=YES)

        sb = tb.Scrollbar(bot, orient=tk.VERTICAL, command=self.table.yview)
        self.table.configure(yscroll=sb.set)
        sb.pack(side=RIGHT, fill=tk.Y)

    # ---------- UI helpers ----------
    def _init_axes(self):
        self.ax.clear()
        self.ax.grid(True)
        for spine in ["top", "right"]:
            self.ax.spines[spine].set_visible(False)
        self.ax.set_title("No data yet.")

    def _set_status(self, txt: str, style: str = "secondary"):
        self.status.configure(text=txt, bootstyle=style)
        self.status.update_idletasks()

    def _date_bounds(self) -> Tuple[str, str]:
        s = self.start_entry.get().strip() + "-01"
        e_year, e_month = self.end_entry.get().strip().split("-")
        e = f"{e_year}-{e_month}-28"
        return s, e

    def _selected_reports(self) -> List[str]:
        idxs = self.reports_box.curselection()
        return [self.reports_box.get(i) for i in idxs] if idxs else []

    # ---------- Metro picker ----------
    def _open_metro_picker(self):
        dlg = tk.Toplevel(self)
        dlg.title("Pick a Metro")
        dlg.geometry("520x520")
        dlg.grab_set()

        wrap = tb.Frame(dlg, padding=10)
        wrap.pack(fill=tk.BOTH, expand=True)

        tb.Label(wrap, text="Search metros (auto-populated):").pack(anchor=tk.W)
        q_entry = tb.Entry(wrap)
        q_entry.pack(fill=tk.X, pady=(4,8))

        lb = tk.Listbox(wrap, height=18, selectmode=tk.SINGLE, exportselection=False)
        lb.pack(fill=tk.BOTH, expand=True)

        btn_row = tb.Frame(wrap)
        btn_row.pack(fill=tk.X, pady=(8,0))
        load_btn = tb.Button(btn_row, text="Reload", bootstyle=INFO)
        ok_btn   = tb.Button(btn_row, text="Use Selected", bootstyle=PRIMARY)
        load_btn.pack(side=tk.LEFT)
        ok_btn.pack(side=tk.RIGHT)

        def refresh_list(items: List[str]):
            lb.delete(0, tk.END)
            for m in items:
                lb.insert(tk.END, m)
            if lb.size() > 0:
                lb.selection_clear(0, tk.END)
                lb.selection_set(0)
                lb.activate(0)

        def do_load():
            load_btn.configure(state=tk.DISABLED, text="Loading…")
            def work():
                return fred_search_msas(400)
            def done(msas):
                self._all_metros = msas or HARD_CODED_MSAS.copy()
                refresh_list(self._all_metros)
                load_btn.configure(state=tk.NORMAL, text="Reload")
            threading.Thread(target=lambda: self._thread_runner(work, done), daemon=True).start()

        def on_filter(_=None):
            q = (q_entry.get() or "").lower().strip()
            base = self._all_metros if self._all_metros else HARD_CODED_MSAS
            filtered = [m for m in base if q in m.lower()]
            refresh_list(filtered)

        def use_selected(_event=None):
            sel = lb.curselection()
            if sel:
                val = lb.get(sel[0])
            elif lb.size() > 0:
                val = lb.get(0)
            else:
                return
            self.area_type.set("Metro")
            self.area_name.delete(0, tk.END)
            self.area_name.insert(0, val)
            dlg.destroy()

        lb.bind("<Double-Button-1>", use_selected)
        lb.bind("<Return>", use_selected)
        q_entry.bind("<KeyRelease>", on_filter)
        ok_btn.configure(command=use_selected)
        load_btn.configure(command=do_load)

        do_load()

    # ---------- Actions ----------
    def on_preview(self):
        area_name = self.area_name.get().strip()
        reports = self._selected_reports()
        if not area_name:
            Messagebox.show_error("Please choose an Area (or Pick Metro).", "Missing area")
            return
        if not reports:
            Messagebox.show_error("Please select at least one Report Group.", "No reports selected")
            return

        start_date, end_date = self._date_bounds()
        self._set_status("Searching FRED and loading series…", "info")
        self.preview_btn.configure(state=tk.DISABLED)
        self.export_btn.configure(state=tk.DISABLED)
        self.save_chart_btn.configure(state=tk.DISABLED)
        self.table.delete(*self.table.get_children())
        self._init_axes()
        self.ax.set_title("Loading…")
        self.canvas.draw()

        def work():
            errors = []
            results = {}
            for rkey in reports:
                meta = REPORT_CATALOG[rkey]

                area_q = meta["area_search"]["search_text_tpl"].format(area=area_name)
                area_filters = meta["area_search"].get("filters", {})
                must_have = meta["area_search"].get("must_have", [])
                units_like = meta["area_search"].get("units_like")
                fallback = meta["area_search"].get("fallback")

                us_q = meta["us_search"]["search_text"]
                us_filters = meta["us_search"].get("filters", {})
                us_must = meta["us_search"].get("must_have", [])
                us_units_like = meta["us_search"].get("units_like")

                area_item = fred_series_search(area_q, must_have, units_like, area_filters)
                if not area_item and fallback == "state_or_us":
                    st = None
                    if "," in area_name:
                        st = area_name.split(",")[-1].strip()
                    if st:
                        area_item = fred_series_search(
                            f"{st} job openings jolts seasonally adjusted",
                            ["Job Openings"], "Thousands",
                            {"observation_frequency": "M"}
                        )
                us_item = fred_series_search(us_q, us_must, us_units_like, us_filters)

                if not us_item:
                    errors.append(f"Could not resolve U.S. series for '{rkey}'.")
                    continue

                label_area = area_name
                if not area_item:
                    area_item = us_item
                    label_area = f"{area_name} (fallback to U.S.)"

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
                        "area_title": f"{label_area}: {area_item['title']}",
                        "us_series_id": us_item["id"],
                        "us_title": us_item["title"],
                        "units": area_item.get("units") or us_item.get("units") or "",
                    },
                    "data": pair
                }
            return results, errors

        def done(payload):
            results, errors = payload
            self.results_cache = results

            # Table summary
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
                self.table.insert("", tk.END, values=row)

            # Chart selector
            keys = list(results.keys())
            self.chart_selector.configure(values=keys)
            if keys:
                self.chart_selector.set(keys[0])
                self.current_chart_key = keys[0]
                self.redraw_chart()
                self.export_btn.configure(state=tk.NORMAL)
                self.save_chart_btn.configure(state=tk.NORMAL)
                self._set_status(f"Loaded {len(keys)} report(s).", "success")
            else:
                self._init_axes()
                self.ax.set_title("No results.")
                self.canvas.draw()
                self._set_status("No results.", "danger")

            if errors:
                Messagebox.show_warning("\n".join(errors), "Some items could not be loaded")

            self.preview_btn.configure(state=tk.NORMAL)

        threading.Thread(target=lambda: self._thread_runner(work, done), daemon=True).start()

    def _thread_runner(self, worker_fn, callback):
        try:
            res = worker_fn()
        except Exception as ex:
            self._set_status(f"Error: {ex}", "danger")
            self.preview_btn.configure(state=tk.NORMAL)
            return
        self.after(0, lambda: callback(res))

    def redraw_chart(self):
        key = self.chart_selector.get()
        if not key or key not in self.results_cache:
            return
        pack = self.results_cache[key]
        df = pack["data"].copy()

        self._init_axes()
        self.ax.plot(df["date"], df["area_value"], label="Area", linewidth=1.6, color=AREA_COLOR)
        self.ax.plot(df["date"], df["us_value"],   label="U.S.",  linewidth=1.6, color=US_COLOR)
        meta = pack["meta"]
        ttl = f"{key}\nArea: {meta['area_title']}  |  U.S.: {meta['us_title']}"
        self.ax.set_title(ttl, fontsize=10)
        self.ax.set_xlabel("Date", fontsize=9)
        self.ax.set_ylabel(meta.get("units", ""), fontsize=9)
        self.ax.legend(loc="best", frameon=False, fontsize=8)
        self.canvas.draw()

    def on_export(self):
        if not self.results_cache:
            Messagebox.show_info("Nothing to export yet.", "Export")
            return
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
        self.fig.savefig(fname, bbox_inches="tight", dpi=160)
        Messagebox.show_info(f"Saved chart: {fname}", "Saved")

# -------------
# Entrypoint
# -------------
if __name__ == "__main__":
    app = FredApp()
    app.mainloop()
