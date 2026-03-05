import tkinter as tk
from tkinter import ttk

from constants import DEFAULT_PORTS, DEFAULT_THREADS, MAX_THREADS, THEME
from models import ScanConfig


class OptionsDialog(tk.Toplevel):
    def __init__(self, parent, config: ScanConfig):
        super().__init__(parent)
        self.title("Options")
        self.configure(bg=THEME["bg"])
        self.result: ScanConfig | None = None
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)

        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)

        row = 0
        ttk.Label(f, text="Max threads:").grid(row=row, column=0, sticky="w", pady=2)
        self.threads_var = tk.IntVar(value=config.thread_count)
        ttk.Spinbox(f, from_=1, to=MAX_THREADS, textvariable=self.threads_var,
                     width=8).grid(row=row, column=1, sticky="w", pady=2)

        row += 1
        ttk.Label(f, text="Ping timeout (s):").grid(row=row, column=0, sticky="w", pady=2)
        self.ping_var = tk.IntVar(value=config.ping_timeout)
        ttk.Spinbox(f, from_=1, to=10, textvariable=self.ping_var,
                     width=8).grid(row=row, column=1, sticky="w", pady=2)

        row += 1
        ttk.Label(f, text="Port timeout (s):").grid(row=row, column=0, sticky="w", pady=2)
        self.port_timeout_var = tk.DoubleVar(value=config.port_timeout)
        ttk.Spinbox(f, from_=0.1, to=5.0, increment=0.1,
                     textvariable=self.port_timeout_var,
                     width=8).grid(row=row, column=1, sticky="w", pady=2)

        row += 1
        btn_frame = ttk.Frame(f)
        btn_frame.grid(row=row, column=0, columnspan=2, pady=(10, 0))
        ttk.Button(btn_frame, text="OK", command=self._on_ok).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side="left", padx=5)

        self.bind("<Return>", lambda e: self._on_ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.wait_window()

    def _on_ok(self):
        self.result = ScanConfig(
            thread_count=self.threads_var.get(),
            ping_timeout=self.ping_var.get(),
            port_timeout=self.port_timeout_var.get(),
        )
        self.destroy()


class PortDialog(tk.Toplevel):
    def __init__(self, parent, current_ports: list[int]):
        super().__init__(parent)
        self.title("Select Ports")
        self.configure(bg=THEME["bg"])
        self.result: list[int] | None = None
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)

        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)

        ttk.Label(f, text="Ports (comma-separated):").pack(anchor="w")
        self.ports_var = tk.StringVar(value=", ".join(str(p) for p in current_ports))
        self.ports_entry = ttk.Entry(f, textvariable=self.ports_var, width=40)
        self.ports_entry.pack(fill="x", pady=(2, 8))

        preset_frame = ttk.LabelFrame(f, text="Presets", padding=5)
        preset_frame.pack(fill="x", pady=(0, 8))

        ttk.Button(preset_frame, text="Common",
                    command=lambda: self._set_preset("22, 80, 443, 8080, 3389")
                    ).pack(side="left", padx=2)
        ttk.Button(preset_frame, text="Web",
                    command=lambda: self._set_preset("80, 443, 8080, 8443")
                    ).pack(side="left", padx=2)
        ttk.Button(preset_frame, text="All < 1024",
                    command=lambda: self._set_preset(
                        ", ".join(str(p) for p in range(1, 1024)))
                    ).pack(side="left", padx=2)

        range_frame = ttk.LabelFrame(f, text="Add Range", padding=5)
        range_frame.pack(fill="x", pady=(0, 8))

        ttk.Label(range_frame, text="From:").pack(side="left")
        self.from_var = tk.StringVar()
        ttk.Entry(range_frame, textvariable=self.from_var, width=6).pack(side="left", padx=2)
        ttk.Label(range_frame, text="To:").pack(side="left")
        self.to_var = tk.StringVar()
        ttk.Entry(range_frame, textvariable=self.to_var, width=6).pack(side="left", padx=2)
        ttk.Button(range_frame, text="Add", command=self._add_range).pack(side="left", padx=5)

        btn_frame = ttk.Frame(f)
        btn_frame.pack(pady=(5, 0))
        ttk.Button(btn_frame, text="OK", command=self._on_ok).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side="left", padx=5)

        self.bind("<Return>", lambda e: self._on_ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.ports_entry.focus_set()
        self.wait_window()

    def _set_preset(self, text: str):
        self.ports_var.set(text)

    def _add_range(self):
        try:
            start = int(self.from_var.get())
            end = int(self.to_var.get())
            if 1 <= start <= end <= 65535:
                current = self.ports_var.get().strip()
                range_str = ", ".join(str(p) for p in range(start, end + 1))
                if current:
                    self.ports_var.set(current + ", " + range_str)
                else:
                    self.ports_var.set(range_str)
        except ValueError:
            pass

    def _on_ok(self):
        try:
            ports = []
            for part in self.ports_var.get().split(","):
                part = part.strip()
                if part:
                    p = int(part)
                    if 1 <= p <= 65535 and p not in ports:
                        ports.append(p)
            self.result = sorted(ports)
        except ValueError:
            self.result = DEFAULT_PORTS[:]
        self.destroy()
