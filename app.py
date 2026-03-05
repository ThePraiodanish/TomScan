import ipaddress
import json
import os
import socket
import sys
import tkinter as tk
from tkinter import ttk, messagebox

from constants import (
    COLUMNS, COLOR_LOST, COLOR_LOST_FG, COLOR_NEW, COLOR_NEW_FG,
    COLOR_UNCHANGED, FONT_MONO, FONT_SANS, THEME,
)
from dialogs import OptionsDialog, PortDialog
from models import DiffStatus, HostEntry, ScanConfig
import network
from scanner import ScanEngine


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("TomScan IP-Scanner 1.2")
        self.root.geometry("900x600")
        self.root.minsize(700, 400)

        self.engine = ScanEngine()
        self.config = ScanConfig()
        self._load_config()
        self.all_entries: list[HostEntry] = []
        self._scanning = False
        self._sort_reverse: dict[str, bool] = {}
        self._last_range: tuple[str, str] = ("", "")

        self._setup_theme()
        self._build_menu()
        self._build_toolbar()
        self._build_treeview()
        self._build_statusbar()
        self._detect_local_range()

    # ── Theme ────────────────────────────────────────────────────────

    def _setup_theme(self):
        T = THEME
        style = ttk.Style()
        style.theme_use("clam")
        self.root.configure(bg=T["bg"])

        # -- Base defaults --
        style.configure(".",
            background=T["bg"],
            foreground=T["fg"],
            bordercolor=T["border"],
            darkcolor=T["bg_secondary"],
            lightcolor=T["border"],
            troughcolor=T["bg_secondary"],
            focuscolor=T["accent"],
            selectbackground=T["accent"],
            selectforeground="#000000",
            font=(FONT_SANS, 12))

        # -- Frames --
        style.configure("TFrame", background=T["bg"])

        # -- Labels --
        style.configure("TLabel",
            background=T["bg"],
            foreground=T["fg_secondary"],
            font=(FONT_SANS, 12))

        # -- Buttons (default glass) --
        style.configure("TButton",
            background=T["bg_card"],
            foreground=T["fg"],
            bordercolor=T["border"],
            padding=(12, 6),
            font=(FONT_SANS, 12))
        style.map("TButton",
            background=[("active", T["bg_hover"]),
                        ("disabled", T["bg_secondary"])],
            foreground=[("disabled", T["fg_muted"])],
            bordercolor=[("focus", T["accent"])])

        # -- Accent Button (Start) --
        style.configure("Accent.TButton",
            background=T["accent"],
            foreground="#000000",
            bordercolor=T["accent_dark"],
            font=(FONT_SANS, 12, "bold"))
        style.map("Accent.TButton",
            background=[("active", T["accent_hover"]),
                        ("disabled", T["bg_card"])],
            foreground=[("disabled", T["fg_muted"])],
            bordercolor=[("active", T["accent_hover"])])

        # -- Stop Button --
        style.configure("Stop.TButton",
            background="#1e0a0e",
            foreground=T["error"],
            bordercolor="#4a1520",
            font=(FONT_SANS, 12))
        style.map("Stop.TButton",
            background=[("active", "#2e1520"),
                        ("disabled", T["bg_secondary"])],
            foreground=[("disabled", T["fg_muted"])],
            bordercolor=[("active", "#5a2030"),
                         ("disabled", T["border"])])

        # -- Entry --
        style.configure("TEntry",
            fieldbackground=T["bg_input"],
            foreground=T["fg"],
            bordercolor=T["border"],
            insertcolor=T["fg"],
            padding=6,
            font=(FONT_MONO, 12))
        style.map("TEntry",
            bordercolor=[("focus", T["accent"])],
            lightcolor=[("focus", T["accent"])])

        # -- Treeview --
        style.configure("Treeview",
            background=T["bg_card"],
            foreground=T["fg_secondary"],
            fieldbackground=T["bg_card"],
            bordercolor=T["border"],
            rowheight=28,
            font=(FONT_MONO, 12))
        style.configure("Treeview.Heading",
            background=T["bg_secondary"],
            foreground=T["fg_muted"],
            bordercolor=T["border"],
            relief="flat",
            font=(FONT_SANS, 11, "bold"))
        style.map("Treeview",
            background=[("selected", T["accent"])],
            foreground=[("selected", "#000000")])
        style.map("Treeview.Heading",
            background=[("active", T["bg_hover"])],
            relief=[("active", "flat")])

        # -- Scrollbar --
        style.configure("TScrollbar",
            background=T["bg_hover"],
            troughcolor=T["bg"],
            bordercolor=T["bg"],
            arrowcolor=T["fg_muted"],
            relief="flat")
        style.map("TScrollbar",
            background=[("active", T["fg_muted"])])

        # -- Progressbar --
        style.configure("TProgressbar",
            background=T["accent"],
            troughcolor=T["bg_secondary"],
            bordercolor=T["border"],
            darkcolor=T["accent"],
            lightcolor=T["accent_hover"])

        # -- Checkbutton --
        style.configure("TCheckbutton",
            background=T["bg"],
            foreground=T["fg_secondary"],
            indicatorbackground=T["bg_input"],
            indicatorforeground=T["accent"],
            font=(FONT_SANS, 12))
        style.map("TCheckbutton",
            background=[("active", T["bg"])],
            foreground=[("active", T["fg"])],
            indicatorbackground=[("selected", T["accent"])])

        # -- Spinbox --
        style.configure("TSpinbox",
            fieldbackground=T["bg_input"],
            foreground=T["fg"],
            bordercolor=T["border"],
            arrowcolor=T["fg_muted"],
            insertcolor=T["fg"],
            font=(FONT_MONO, 12))
        style.map("TSpinbox",
            bordercolor=[("focus", T["accent"])],
            arrowcolor=[("active", T["fg"])])

        # -- LabelFrame --
        style.configure("TLabelframe",
            background=T["bg"],
            bordercolor=T["border"])
        style.configure("TLabelframe.Label",
            background=T["bg"],
            foreground=T["fg_muted"],
            font=(FONT_SANS, 11))

    # ── Menu ─────────────────────────────────────────────────────────

    def _build_menu(self):
        T = THEME
        menu_kw = dict(bg=T["bg_card"], fg=T["fg"],
                       activebackground=T["accent"],
                       activeforeground="#000000", borderwidth=0)
        menubar = tk.Menu(self.root, **menu_kw)
        self.root.config(menu=menubar)

        scan_menu = tk.Menu(menubar, tearoff=0, **menu_kw)
        scan_menu.add_command(label="Start Scan", command=self._on_start,
                              accelerator="Ctrl+S")
        scan_menu.add_command(label="Stop Scan", command=self._on_stop)
        scan_menu.add_separator()
        scan_menu.add_command(label="Export CSV...", command=self._export_csv)
        scan_menu.add_command(label="Import CSV...", command=self._import_csv,
                              accelerator="Ctrl+I")
        scan_menu.add_separator()
        scan_menu.add_command(label="Quit", command=self.root.quit,
                              accelerator="Ctrl+Q")
        menubar.add_cascade(label="Scan", menu=scan_menu)

        options_menu = tk.Menu(menubar, tearoff=0, **menu_kw)
        options_menu.add_command(label="Preferences...", command=self._show_options)
        menubar.add_cascade(label="Options", menu=options_menu)

        help_menu = tk.Menu(menubar, tearoff=0, **menu_kw)
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.bind_all("<Control-s>", lambda e: self._on_start())
        self.root.bind_all("<Control-i>", lambda e: self._import_csv())
        self.root.bind_all("<Control-q>", lambda e: self.root.quit())

    # ── Toolbar ──────────────────────────────────────────────────────

    def _build_toolbar(self):
        toolbar = ttk.Frame(self.root)
        toolbar.pack(fill="x", padx=5, pady=5)

        # Row 1: IP range + buttons
        row1 = ttk.Frame(toolbar)
        row1.pack(fill="x")

        ttk.Label(row1, text="Start IP:").pack(side="left")
        self.start_ip_var = tk.StringVar(value="192.168.1.1")
        start_entry = ttk.Entry(row1, textvariable=self.start_ip_var, width=16)
        start_entry.pack(side="left", padx=(2, 10))
        start_entry.bind("<FocusOut>", lambda e: self._sync_subnet())

        ttk.Label(row1, text="End IP:").pack(side="left")
        self.end_ip_var = tk.StringVar(value="192.168.1.255")
        ttk.Entry(row1, textvariable=self.end_ip_var, width=16).pack(
            side="left", padx=(2, 10))

        self.start_btn = ttk.Button(row1, text="▶ Start", command=self._on_start,
                                     style="Accent.TButton")
        self.start_btn.pack(side="left", padx=2)
        self.stop_btn = ttk.Button(row1, text="■ Stop", command=self._on_stop,
                                    style="Stop.TButton", state="disabled")
        self.stop_btn.pack(side="left", padx=2)

        # Row 2: Ports checkbox + filter
        row2 = ttk.Frame(toolbar)
        row2.pack(fill="x", pady=(4, 0))

        self.ports_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row2, text="Ports", variable=self.ports_var,
                         command=self._on_ports_toggle).pack(side="left")

        self.port_select_btn = ttk.Button(row2, text="Select Ports...",
                                           command=self._show_port_dialog,
                                           state="disabled")
        self.port_select_btn.pack(side="left", padx=(2, 20))

        ttk.Label(row2, text="Filter:").pack(side="left")
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self._refresh_treeview())
        ttk.Entry(row2, textvariable=self.filter_var, width=20).pack(
            side="left", padx=2)

        ttk.Button(row2, text="X", width=2,
                    command=lambda: self.filter_var.set("")).pack(side="left")

    # ── Treeview ─────────────────────────────────────────────────────

    def _get_visible_columns(self) -> list[str]:
        cols = ["ip", "ping", "hostname", "mac"]
        if self.ports_var.get():
            cols.append("ports")
        return cols

    def _build_treeview(self):
        self._tree_frame = ttk.Frame(self.root)
        self._tree_frame.pack(fill="both", expand=True, padx=5, pady=5)
        self._create_tree()

    def _create_tree(self):
        # Destroy old tree if it exists
        for w in self._tree_frame.winfo_children():
            w.destroy()

        cols = self._get_visible_columns()
        self.tree = ttk.Treeview(self._tree_frame, columns=cols,
                                  show="headings", selectmode="extended")

        for col_id in cols:
            col_def = COLUMNS[col_id]
            self.tree.heading(
                col_id, text=col_def["label"],
                command=lambda c=col_id: self._sort_by_column(c))
            self.tree.column(col_id, width=col_def["width"],
                              anchor=col_def["anchor"])

        self.tree.tag_configure("new", background=COLOR_NEW,
                                foreground=COLOR_NEW_FG)
        self.tree.tag_configure("lost", background=COLOR_LOST,
                                foreground=COLOR_LOST_FG)
        self.tree.tag_configure("unchanged", background=COLOR_UNCHANGED)
        self.tree.tag_configure("first", background=COLOR_UNCHANGED)

        vsb = ttk.Scrollbar(self._tree_frame, orient="vertical",
                              command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        # Context menu (dark themed)
        T = THEME
        self._ctx_menu = tk.Menu(self.tree, tearoff=0,
            bg=T["bg_card"], fg=T["fg"],
            activebackground=T["accent"], activeforeground="#000000",
            borderwidth=1, relief="flat")
        self._ctx_menu.add_command(label="Copy IP",
                                    command=self._copy_ip)
        self._ctx_menu.add_command(label="Copy Hostname",
                                    command=self._copy_hostname)
        self._ctx_menu.add_command(label="Copy MAC",
                                    command=self._copy_mac)
        self._ctx_menu.add_separator()
        self._ctx_menu.add_command(label="Open in Browser",
                                    command=self._open_in_browser)

        self.tree.bind("<Button-2>", self._show_context_menu)
        self.tree.bind("<Button-3>", self._show_context_menu)

    # ── Status bar ───────────────────────────────────────────────────

    def _build_statusbar(self):
        self._status_frame = ttk.Frame(self.root)
        self._status_frame.pack(fill="x", padx=5, pady=(0, 5))

        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(self._status_frame, textvariable=self.status_var).pack(
            side="left")

        self.progress = ttk.Progressbar(self._status_frame, length=200,
                                          mode="determinate")
        # Hidden until a scan starts
        self.progress.pack(side="right")
        self.progress.pack_forget()

    # ── Scan control ─────────────────────────────────────────────────

    def _on_start(self):
        if self._scanning:
            return

        try:
            ipaddress.IPv4Address(self.start_ip_var.get())
            ipaddress.IPv4Address(self.end_ip_var.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid IP address.")
            return

        start = ipaddress.IPv4Address(self.start_ip_var.get())
        end = ipaddress.IPv4Address(self.end_ip_var.get())
        if start > end:
            messagebox.showerror("Error", "Start IP must be <= End IP.")
            return

        self._scanning = True
        self.all_entries.clear()
        self.tree.delete(*self.tree.get_children())
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.progress["value"] = 0
        self.progress.pack(side="right")

        current_range = (self.start_ip_var.get(), self.end_ip_var.get())
        if current_range != self._last_range:
            self.engine.reset_history()
            self._last_range = current_range

        self.config.start_ip = self.start_ip_var.get()
        self.config.end_ip = self.end_ip_var.get()
        self.config.scan_ports = self.ports_var.get()

        total = int(end) - int(start) + 1
        self.progress["maximum"] = total
        self.status_var.set(f"Scanning {total} addresses...")

        self.engine.start_scan(
            self.config,
            on_host_scanned=self._on_host_scanned,
            on_scan_complete=self._on_scan_complete,
            on_progress=self._on_progress,
            on_hosts_updated=self._on_hosts_updated,
        )

    def _on_stop(self):
        if self._scanning:
            self.engine.cancel_scan()
            self.status_var.set("Scan cancelled.")
            self._scanning = False
            self.start_btn.config(state="normal")
            self.stop_btn.config(state="disabled")
            self.progress.pack_forget()

    # ── Callbacks from scanner (called from scan thread) ─────────────

    def _on_host_scanned(self, entry: HostEntry):
        self.root.after(0, self._add_entry_to_ui, entry)

    def _on_progress(self, current: int, total: int):
        self.root.after(0, self._update_progress, current, total)

    def _on_scan_complete(self):
        self.root.after(0, self._finalize_scan)

    def _on_hosts_updated(self):
        self.root.after(0, self._refresh_treeview)

    # ── UI updates (main thread) ─────────────────────────────────────

    def _add_entry_to_ui(self, entry: HostEntry):
        self.all_entries.append(entry)
        if self._passes_filter(entry):
            self._insert_entry(entry)

    def _insert_entry(self, entry: HostEntry):
        tag = entry.diff_status.value
        values = self._entry_to_row(entry)
        self.tree.insert("", "end", iid=entry.ip, values=values, tags=(tag,))

    def _entry_to_row(self, entry: HostEntry) -> tuple:
        ping_str = f"{entry.ping_ms:.1f}" if entry.ping_ms is not None else ""
        ports_str = ", ".join(str(p) for p in entry.open_ports) if entry.open_ports else ""
        base = (entry.ip, ping_str, entry.hostname, entry.mac)
        if self.ports_var.get():
            return base + (ports_str,)
        return base

    def _update_progress(self, current: int, total: int):
        self.progress["value"] = current
        alive = sum(1 for e in self.all_entries if e.alive)
        self.status_var.set(
            f"Scanning... {current}/{total} | Alive: {alive}")

    def _finalize_scan(self):
        self._scanning = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.progress.pack_forget()

        alive = sum(1 for e in self.all_entries if e.alive)
        new = sum(1 for e in self.all_entries
                  if e.diff_status == DiffStatus.NEW)
        lost = sum(1 for e in self.all_entries
                   if e.diff_status == DiffStatus.LOST)

        parts = [f"Done | Alive: {alive}"]
        if new:
            parts.append(f"New: {new}")
        if lost:
            parts.append(f"Lost: {lost}")
        self.status_var.set(" | ".join(parts))

        # Auto-sort by IP descending
        self._sort_reverse["ip"] = False  # _sort_by_column will toggle to True
        self._sort_by_column("ip")

    # ── Filter ───────────────────────────────────────────────────────

    def _passes_filter(self, entry: HostEntry) -> bool:
        filter_text = self.filter_var.get().lower()
        if not filter_text:
            return True

        searchable = f"{entry.ip} {entry.hostname} {entry.mac}".lower()
        return filter_text in searchable

    def _refresh_treeview(self):
        self.tree.delete(*self.tree.get_children())
        for entry in self.all_entries:
            if self._passes_filter(entry):
                self._insert_entry(entry)

    # ── Sorting ──────────────────────────────────────────────────────

    def _sort_by_column(self, col: str):
        reverse = self._sort_reverse.get(col, False)
        self._sort_reverse[col] = not reverse

        def sort_key(entry: HostEntry):
            if col == "ip":
                return ipaddress.IPv4Address(entry.ip)
            elif col == "ping":
                return entry.ping_ms if entry.ping_ms is not None else float("inf")
            elif col == "hostname":
                return entry.hostname.lower()
            elif col == "mac":
                return entry.mac.lower()
            elif col == "ports":
                return len(entry.open_ports)
            return ""

        self.all_entries.sort(key=sort_key, reverse=reverse)
        self._refresh_treeview()

    # ── Ports toggle ─────────────────────────────────────────────────

    def _on_ports_toggle(self):
        self.port_select_btn.config(
            state="normal" if self.ports_var.get() else "disabled")
        self._create_tree()
        self._refresh_treeview()

    # ── Context menu ─────────────────────────────────────────────────

    def _show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self._ctx_menu.post(event.x_root, event.y_root)

    def _get_selected_entry(self) -> HostEntry | None:
        sel = self.tree.selection()
        if not sel:
            return None
        ip = sel[0]
        for e in self.all_entries:
            if e.ip == ip:
                return e
        return None

    def _copy_ip(self):
        entry = self._get_selected_entry()
        if entry:
            self.root.clipboard_clear()
            self.root.clipboard_append(entry.ip)

    def _copy_hostname(self):
        entry = self._get_selected_entry()
        if entry and entry.hostname:
            self.root.clipboard_clear()
            self.root.clipboard_append(entry.hostname)

    def _copy_mac(self):
        entry = self._get_selected_entry()
        if entry and entry.mac:
            self.root.clipboard_clear()
            self.root.clipboard_append(entry.mac)

    def _open_in_browser(self):
        entry = self._get_selected_entry()
        if entry:
            import webbrowser
            webbrowser.open(f"http://{entry.ip}")

    # ── Config persistence ─────────────────────────────────────────

    @staticmethod
    def _cfg_path() -> str:
        if getattr(sys, "frozen", False):
            base = os.path.dirname(sys.executable)
        else:
            base = os.path.dirname(os.path.abspath(sys.argv[0]))
        return os.path.join(base, "TomScan.cfg")

    def _load_config(self):
        try:
            with open(self._cfg_path(), "r") as f:
                data = json.load(f)
            self.config.thread_count = data.get("thread_count",
                                                 self.config.thread_count)
            self.config.ping_timeout = data.get("ping_timeout",
                                                 self.config.ping_timeout)
            self.config.port_timeout = data.get("port_timeout",
                                                 self.config.port_timeout)
            self.config.selected_ports = data.get("selected_ports",
                                                   self.config.selected_ports)
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            pass

    def _save_config(self):
        data = {
            "thread_count": self.config.thread_count,
            "ping_timeout": self.config.ping_timeout,
            "port_timeout": self.config.port_timeout,
            "selected_ports": self.config.selected_ports,
        }
        try:
            with open(self._cfg_path(), "w") as f:
                json.dump(data, f, indent=2)
        except OSError:
            pass

    # ── Dialogs ──────────────────────────────────────────────────────

    def _show_options(self):
        dlg = OptionsDialog(self.root, self.config)
        if dlg.result:
            self.config.thread_count = dlg.result.thread_count
            self.config.ping_timeout = dlg.result.ping_timeout
            self.config.port_timeout = dlg.result.port_timeout
            self._save_config()

    def _show_port_dialog(self):
        dlg = PortDialog(self.root, self.config.selected_ports)
        if dlg.result is not None:
            self.config.selected_ports = dlg.result
            self._save_config()

    def _show_about(self):
        messagebox.showinfo(
            "About TomScan",
            "TomScan IP-Scanner 1.2\n\n"
            "A simple network scanner with scan diff coloring.\n"
            "New devices: green | Lost devices: red\n\n"
            "Inspired by Angry IP Scanner 2.21\n\n"
            "Freeware by Thomas Gulden, 2026\n"
            "For updates visit:\n"
            "https://github.com/ThePraiodanish/TomScan")

    # ── Export ───────────────────────────────────────────────────────

    def _export_csv(self):
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path:
            return

        import csv
        cols = self._get_visible_columns()
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([COLUMNS[c]["label"] for c in cols])
            for entry in self.all_entries:
                if self._passes_filter(entry):
                    writer.writerow(self._entry_to_row(entry))
        self.status_var.set(f"Exported to {path}")

    # ── Import ──────────────────────────────────────────────────────

    def _import_csv(self):
        if self._scanning:
            return

        from tkinter import filedialog
        path = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path:
            return

        import csv
        imported_entries: list[HostEntry] = []
        try:
            with open(path, "r", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    ip = row.get("IP Address", "").strip()
                    if not ip:
                        continue
                    try:
                        ipaddress.IPv4Address(ip)
                    except ValueError:
                        continue

                    ping_str = row.get("Ping (ms)", "").strip()
                    ping_ms = float(ping_str) if ping_str else None
                    hostname = row.get("Hostname", "").strip()
                    mac = row.get("MAC Address", "").strip()
                    ports_str = row.get("Ports", "").strip()
                    open_ports = []
                    if ports_str:
                        open_ports = [int(p.strip()) for p in ports_str.split(",")
                                      if p.strip().isdigit()]

                    entry = HostEntry(
                        ip=ip, alive=True, ping_ms=ping_ms,
                        hostname=hostname, mac=mac, open_ports=open_ports)
                    imported_entries.append(entry)
        except Exception as e:
            messagebox.showerror("Import Error", f"Could not read CSV:\n{e}")
            return

        if not imported_entries:
            messagebox.showwarning("Import", "No valid entries found in CSV.")
            return

        imported_ips = {e.ip for e in imported_entries}

        if self.all_entries:
            # Current entries exist — treat import as previous scan, diff against it
            current_alive = {e.ip for e in self.all_entries if e.alive}

            for entry in self.all_entries:
                if not entry.alive:
                    continue
                if entry.ip in imported_ips:
                    entry.diff_status = DiffStatus.UNCHANGED
                else:
                    entry.diff_status = DiffStatus.NEW

            # Add lost entries: IPs in import but not in current scan
            for imp in imported_entries:
                if imp.ip not in current_alive:
                    imp.alive = False
                    imp.ping_ms = None
                    imp.diff_status = DiffStatus.LOST
                    self.all_entries.append(imp)

            self.engine.set_baseline(imported_ips)
            self._refresh_treeview()

            alive = sum(1 for e in self.all_entries if e.alive)
            new = sum(1 for e in self.all_entries
                      if e.diff_status == DiffStatus.NEW)
            lost = sum(1 for e in self.all_entries
                       if e.diff_status == DiffStatus.LOST)
            parts = [f"Imported | Alive: {alive}"]
            if new:
                parts.append(f"New: {new}")
            if lost:
                parts.append(f"Lost: {lost}")
            self.status_var.set(" | ".join(parts))
        else:
            # No current scan — show imported entries and set as baseline
            for entry in imported_entries:
                entry.diff_status = DiffStatus.FIRST_SCAN
                self._add_entry_to_ui(entry)

            self.engine.set_baseline(imported_ips)
            self.status_var.set(
                f"Imported {len(imported_entries)} hosts from CSV (baseline set)")

    # ── Auto-detect local subnet ─────────────────────────────────────

    def _detect_local_range(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()

            mask = network.get_interface_netmask(local_ip)
            if mask:
                iface = ipaddress.IPv4Interface(f"{local_ip}/{mask}")
                net = iface.network
                # First usable host to last usable host
                hosts = list(net.hosts())
                if hosts:
                    self.start_ip_var.set(str(hosts[0]))
                    self.end_ip_var.set(str(hosts[-1]))
                    return

            # Fallback: assume /24
            parts = local_ip.split(".")
            self.start_ip_var.set(f"{parts[0]}.{parts[1]}.{parts[2]}.1")
            self.end_ip_var.set(f"{parts[0]}.{parts[1]}.{parts[2]}.254")
        except Exception:
            pass

    def _sync_subnet(self):
        """Copy first three octets from start IP to end IP, keep end's last octet."""
        try:
            start_parts = self.start_ip_var.get().strip().split(".")
            end_parts = self.end_ip_var.get().strip().split(".")
            if len(start_parts) == 4 and len(end_parts) == 4:
                new_end = f"{start_parts[0]}.{start_parts[1]}.{start_parts[2]}.{end_parts[3]}"
                ipaddress.IPv4Address(new_end)
                self.end_ip_var.set(new_end)
        except (ValueError, IndexError):
            pass
