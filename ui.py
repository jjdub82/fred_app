# ui.py
import tkinter as tk
import ttkbootstrap as tb
from ttkbootstrap.dialogs import Messagebox
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from theming import apply_matplotlib_defaults, AREA_COLOR, US_COLOR
from widgets import MetroPicker, HRCatalog
from analysis import align_pair
from fred_client import search_series, series_observations
from reports import REPORT_CATALOG
from matplotlib.backends.backend_tkagg import NavigationToolbar2Tk

class MainWindow(tb.Window):
    def __init__(self):
        super().__init__(themename="cosmo")
        apply_matplotlib_defaults()

        self.title("FRED Analyzer — Area vs. U.S.")
        self.geometry("1100x760")
        self.minsize(960, 620)

        # App state
        self.results_cache: Dict[str, Dict] = {}
        self.current_chart_key: Optional[str] = None
        self.selected_reports: Dict[str, bool] = {}  # name -> True

        self._build_ui()

    # ---------------- UI ----------------
    def _build_ui(self):
        root = tb.Frame(self, padding=12)
        root.pack(fill=tk.BOTH, expand=True)

        # Top controls (single row)
        top = tb.Frame(root)
        top.pack(side=tk.TOP, fill=tk.X)

        # Report selection button + count
        self.select_reports_btn = tb.Button(top, text="Select Reports…", command=self._open_hr_catalog)
        self.select_reports_btn.grid(row=0, column=0, padx=(0, 10), pady=(0, 6), sticky="w")

        self.report_count_lbl = tb.Label(top, text="0 reports selected", bootstyle="secondary")
        self.report_count_lbl.grid(row=0, column=1, padx=(0, 16), pady=(0, 6), sticky="w")

        # Area controls
        tb.Label(top, text="Area Type").grid(row=0, column=2, sticky="w", padx=(0, 8))
        self.area_type = tb.Combobox(top, values=["State", "Metro"], state="readonly", width=10)
        self.area_type.set("State")
        self.area_type.grid(row=0, column=3, sticky="w", padx=(0, 16))

        tb.Label(top, text="Area").grid(row=0, column=4, sticky="w", padx=(0, 8))
        self.area_name = tb.Entry(top, width=28)
        self.area_name.insert(0, "Ohio")
        self.area_name.grid(row=0, column=5, sticky="w", padx=(0, 12))

        self.pick_metro_btn = tb.Button(top, text="Pick Metro…", command=self._open_metro_picker)
        self.pick_metro_btn.grid(row=0, column=6, padx=(0, 16), sticky="w")

        # Dates
        tb.Label(top, text="Start (YYYY-MM)").grid(row=0, column=7, sticky="w")
        self.start_entry = tb.Entry(top, width=9)
        self.start_entry.insert(0, "2015-01")
        self.start_entry.grid(row=0, column=8, sticky="w", padx=(6, 16))

        tb.Label(top, text="End (YYYY-MM)").grid(row=0, column=9, sticky="w")
        self.end_entry = tb.Entry(top, width=9)
        self.end_entry.insert(0, datetime.today().strftime("%Y-%m"))
        self.end_entry.grid(row=0, column=10, sticky="w", padx=(6, 16))

        # Action buttons
        self.preview_btn = tb.Button(top, text="Preview Analysis", command=self.on_preview)
        self.preview_btn.grid(row=0, column=11, padx=(0, 8))
        self.export_btn = tb.Button(top, text="Export CSV", state=tk.DISABLED, command=self.on_export)
        self.export_btn.grid(row=0, column=12, padx=(0, 8))
        self.save_chart_btn = tb.Button(top, text="Save Chart", state=tk.DISABLED, command=self.on_save_chart)
        self.save_chart_btn.grid(row=0, column=13, padx=(0, 0))

        # Status
        self.status = tb.Label(root, text="Ready.", anchor="w", bootstyle="secondary", padding=8)
        self.status.pack(side=tk.TOP, fill=tk.X, pady=(6, 0))

        # Chart area
        mid = tb.Frame(root, padding=(0, 8, 0, 0))
        mid.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        topbar = tb.Frame(mid)
        topbar.pack(side=tk.TOP, fill=tk.X)
        tb.Label(topbar, text="Chart:").pack(side=tk.LEFT)
        self.chart_selector = tb.Combobox(topbar, values=[], state="readonly", width=48)
        self.chart_selector.pack(side=tk.LEFT, padx=(8, 16))
        self.chart_selector.bind("<<ComboboxSelected>>", lambda e: self.redraw_chart())

        self.fig = Figure(figsize=(7.6, 4.6), dpi=110)
        self.ax = self.fig.add_subplot(111)
        self._init_axes()
        self.canvas = FigureCanvasTkAgg(self.fig, master=mid)
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True, pady=(8, 8))

        toolbar = NavigationToolbar2Tk(self.canvas, mid)
        toolbar.update()
        toolbar.pack(side=tk.BOTTOM, fill=tk.X)

        # Table
        bot = tb.Frame(root, padding=(0, 8, 0, 0))
        bot.pack(side=tk.BOTTOM, fill=tk.BOTH)
        cols = ("report", "as_of", "area_value", "us_value", "mom_area", "mom_us", "yoy_area", "yoy_us", "yoy_diff_pp")
        self.table = tb.Treeview(bot, columns=cols, show="headings", height=12, bootstyle="info")
        headers = {
            "report": "Report", "as_of": "As Of", "area_value": "Area Value", "us_value": "U.S. Value",
            "mom_area": "Area MoM %", "mom_us": "U.S. MoM %", "yoy_area": "Area YoY %",
            "yoy_us": "U.S. YoY %", "yoy_diff_pp": "Area − U.S. YoY (pp)",
        }
        for c in cols:
            self.table.heading(c, text=headers[c])
            self.table.column(
                c,
                width=120 if c != "report" else 260,
                anchor=tk.E if c not in ("report", "as_of") else tk.W
            )
        self.table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb = tb.Scrollbar(bot, orient=tk.VERTICAL, command=self.table.yview)
        self.table.configure(yscroll=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

    # ------------- helpers -------------
    def _init_axes(self):
        self.ax.clear()
        self.ax.grid(True)
        for spine in ("top", "right"):
            self.ax.spines[spine].set_visible(False)
        self.ax.set_title("No data yet.")

    def _set_status(self, txt: str, style: str = "secondary"):
        self.status.configure(text=txt, bootstyle=style)
        self.status.update_idletasks()

    def _date_bounds(self) -> Tuple[str, str]:
        s = self.start_entry.get().strip() + "-01"
        y, m = self.end_entry.get().strip().split("-")
        e = f"{y}-{m}-28"
        return s, e

    def _selected_reports(self) -> List[str]:
        return [k for k, v in self.selected_reports.items() if v]

    def _update_report_count(self):
        n = len(self._selected_reports())
        self.report_count_lbl.configure(text=f"{n} report{'s' if n != 1 else ''} selected")

    # ------------- popups -------------
    def _open_metro_picker(self):
        MetroPicker(self, on_pick=self._set_metro)

    def _set_metro(self, metro_name: str):
        self.area_type.set("Metro")
        self.area_name.delete(0, tk.END)
        self.area_name.insert(0, metro_name)

    def _open_hr_catalog(self):
        # Open the multi-select catalog with current selections
        HRCatalog(
            master=self,
            initial_selected=set(self._selected_reports()),
            on_apply=self._apply_catalog_selection
        )

    def _apply_catalog_selection(self, selected_names: List[str]):
        # Update selected reports set and UI label
        self.selected_reports = {name: True for name in selected_names}
        self._update_report_count()

    # ------------- actions -------------
    def on_preview(self):
        area_name = self.area_name.get().strip()
        reports = self._selected_reports()
        if not area_name:
            Messagebox.show_error("Please choose an Area (or Pick Metro).", "Missing area")
            return
        if not reports:
            Messagebox.show_error("Please select at least one report (Select Reports…).", "No reports selected")
            return

        start_date, end_date = self._date_bounds()
        self._set_status("Searching FRED and loading series…", "info")
        for b in (self.preview_btn, self.export_btn, self.save_chart_btn):
            b.configure(state=tk.DISABLED)
        self.table.delete(*self.table.get_children())
        self._init_axes()
        self.ax.set_title("Loading…")
        self.canvas.draw()

        def worker():
            errors, results = [], {}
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

                area_item = search_series(area_q, must_have, units_like, area_filters)
                if not area_item and fallback in ("state_or_us", "us_only"):
                    st = None
                    if "," in area_name:
                        st = area_name.split(",")[-1].strip()
                    if st and fallback == "state_or_us":
                        alt = search_series(
                            f"{st} {must_have[0] if must_have else ''}".strip(),
                            must_have, units_like, area_filters
                        )
                        area_item = alt or area_item

                us_item = search_series(us_q, us_must, us_units_like, us_filters)
                if not us_item:
                    errors.append(f"Could not resolve U.S. series for '{rkey}'.")
                    continue

                label_area = area_name
                if not area_item:
                    area_item = us_item
                    label_area = f"{area_name} (fallback to U.S.)"

                try:
                    a_df = series_observations(area_item["id"], start_date, end_date)
                    u_df = series_observations(us_item["id"], start_date, end_date)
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
                        "units": a_df.get("units", [None])[0] if "units" in a_df else (area_item.get("units") or us_item.get("units") or ""),
                    },
                    "data": pair
                }
            return results, errors

        def done(payload):
            results, errors = payload
            self.results_cache = results

            # Fill table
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

        import threading
        threading.Thread(target=lambda: self._thread_runner(worker, done), daemon=True).start()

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
        self.ax.set_title(f"{key}\nArea: {meta['area_title']}  |  U.S.: {meta['us_title']}", fontsize=10)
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
