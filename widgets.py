# widgets.py
import csv
import tkinter as tk
import ttkbootstrap as tb
from ttkbootstrap.dialogs import Messagebox
from datetime import datetime
from typing import List, Set

from fred_client import search_msas
from reports import HR_REPORTS, REPORT_CATALOG


class MetroPicker(tk.Toplevel):
    """Popup to pick a Metro (MSA) with filter and reload."""
    def __init__(self, master, on_pick):
        super().__init__(master)
        self.title("Pick a Metro")
        self.geometry("520x520")
        self.grab_set()
        self._on_pick = on_pick
        self._all_metros: List[str] = []

        wrap = tb.Frame(self, padding=10)
        wrap.pack(fill=tk.BOTH, expand=True)

        tb.Label(wrap, text="Search metros (auto-populated):").pack(anchor=tk.W)
        self.q_entry = tb.Entry(wrap)
        self.q_entry.pack(fill=tk.X, pady=(4, 8))

        self.lb = tk.Listbox(wrap, height=18, selectmode=tk.SINGLE, exportselection=False)
        self.lb.pack(fill=tk.BOTH, expand=True)

        btn_row = tb.Frame(wrap)
        btn_row.pack(fill=tk.X, pady=(8, 0))
        self.load_btn = tb.Button(btn_row, text="Reload")
        self.ok_btn = tb.Button(btn_row, text="Use Selected", bootstyle="primary")
        self.load_btn.pack(side=tk.LEFT)
        self.ok_btn.pack(side=tk.RIGHT)

        self.q_entry.bind("<KeyRelease>", self._on_filter)
        self.lb.bind("<Double-Button-1>", self._use_selected)
        self.lb.bind("<Return>", self._use_selected)
        self.load_btn.configure(command=self._do_load)
        self.ok_btn.configure(command=self._use_selected)

        self._do_load()

    def _refresh_list(self, items: List[str]):
        self.lb.delete(0, tk.END)
        for m in items:
            self.lb.insert(tk.END, m)
        if self.lb.size() > 0:
            self.lb.selection_clear(0, tk.END)
            self.lb.selection_set(0)
            self.lb.activate(0)

    def _do_load(self):
        self.load_btn.configure(state=tk.DISABLED, text="Loading…")
        try:
            msas = search_msas(400)
        except Exception:
            msas = []
        self._all_metros = msas or []
        self._refresh_list(self._all_metros)
        self.load_btn.configure(state=tk.NORMAL, text="Reload")

    def _on_filter(self, _=None):
        q = (self.q_entry.get() or "").lower().strip()
        base = self._all_metros or []
        filt = [m for m in base if q in m.lower()]
        self._refresh_list(filt)

    def _use_selected(self, _=None):
        sel = self.lb.curselection()
        if sel:
            val = self.lb.get(sel[0])
        elif self.lb.size() > 0:
            val = self.lb.get(0)
        else:
            return
        self._on_pick(val)
        self.destroy()


class HRCatalog(tk.Toplevel):
    """
    Multi-select HR Report Catalog.
    - Checkbox for each report (wrapped label)
    - Filter box
    - Select All / Clear All / Export CSV / Apply Selection
    Calls on_apply(selected_names: List[str]) when you click Apply.
    """
    def __init__(self, master, initial_selected: Set[str], on_apply):
        super().__init__(master)
        self.title("HR Report Catalog")
        self.geometry("980x600")
        self.grab_set()

        self.on_apply = on_apply
        # Limit choices to reports wired for querying:
        self.report_names = list(REPORT_CATALOG.keys())

        # Top bar
        topbar = tb.Frame(self, padding=10)
        topbar.pack(fill=tk.X)
        tb.Label(topbar, text="Filter:").pack(side=tk.LEFT)
        self.q_entry = tb.Entry(topbar, width=36)
        self.q_entry.pack(side=tk.LEFT, padx=(6, 12))

        tb.Button(topbar, text="Select All", command=self._select_all).pack(side=tk.LEFT, padx=(0, 6))
        tb.Button(topbar, text="Clear All", command=self._clear_all).pack(side=tk.LEFT, padx=(0, 6))
        tb.Button(topbar, text="Export CSV", command=self._export_csv).pack(side=tk.LEFT, padx=(0, 6))
        tb.Button(topbar, text="Apply Selection", bootstyle="primary", command=self._apply).pack(side=tk.RIGHT)

        # Scrollable list with checkboxes + wrapped labels
        wrap = tb.Frame(self, padding=(10, 0, 10, 10))
        wrap.pack(fill=tk.BOTH, expand=True)

        container = tb.Frame(wrap)
        container.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(container, highlightthickness=0)
        self.vsb = tb.Scrollbar(container, orient=tk.VERTICAL, command=self.canvas.yview)
        self.rows = tb.Frame(self.canvas)

        def _on_cfg(_):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.rows.bind("<Configure>", _on_cfg)

        self.canvas.create_window((0, 0), window=self.rows, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.vars = {}  # name -> tk.BooleanVar
        self._build_rows(self.report_names, initial_selected, wrap_px=740)

        self.q_entry.bind("<KeyRelease>", self._on_filter)

    def _build_rows(self, names: List[str], initial_selected: Set[str], wrap_px: int):
        # Clear existing
        for c in self.rows.winfo_children():
            c.destroy()
        self.vars.clear()

        for name in names:
            var = tk.BooleanVar(value=(name in initial_selected))
            self.vars[name] = var

            row = tb.Frame(self.rows, padding=(0, 2))
            row.pack(fill=tk.X, anchor="w")

            cb = tb.Checkbutton(row, variable=var, bootstyle="round-toggle", takefocus=0)
            cb.pack(side=tk.LEFT, anchor="w")

            # wrapped label (ttk Checkbutton doesn't support wraplength)
            lbl = tk.Label(row, text=name, justify="left", wraplength=wrap_px, anchor="w")
            lbl.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 0))

    def _on_filter(self, _=None):
        q = (self.q_entry.get() or "").lower().strip()
        base = self.report_names
        names = [n for n in base if q in n.lower()] if q else base
        current_selected = {n for n, v in self.vars.items() if v.get()}
        self._build_rows(names, current_selected, wrap_px=740)

    def _select_all(self):
        for v in self.vars.values():
            v.set(True)

    def _clear_all(self):
        for v in self.vars.values():
            v.set(False)

    def _export_csv(self):
        fname = f"hr_report_catalog_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        headers = ["Report", "How to Find It", "What It Measures", "Why Useful", "Geographies", "Pairs"]
        # Lookup from descriptive HR_REPORTS for extra columns
        by_name = {r["name"]: r for r in HR_REPORTS}
        with open(fname, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(headers)
            for name in self.report_names:
                r = by_name.get(name, {})
                w.writerow([
                    name,
                    r.get("how", ""),
                    r.get("what", ""),
                    r.get("why", ""),
                    r.get("geographies", ""),
                    r.get("pairs", "")
                ])
        Messagebox.show_info(f"Saved: {fname}", "Export complete")

    def _apply(self):
        selected = [n for n, v in self.vars.items() if v.get()]
        if not selected:
            if not Messagebox.okcancel("No reports selected. Apply anyway?", "Apply Selection"):
                return
        self.on_apply(selected)
        self.destroy()
