import platform

DEFAULT_THREADS = 256
DEFAULT_PING_TIMEOUT = 1       # seconds
DEFAULT_PORT_TIMEOUT = 0.5     # seconds
DEFAULT_PORTS = [22, 80, 443, 8080, 3389]
MAX_THREADS = 256

COLUMNS = {
    "ip":       {"label": "IP Address",  "width": 140, "anchor": "w"},
    "ping":     {"label": "Ping (ms)",   "width": 70,  "anchor": "center"},
    "hostname": {"label": "Hostname",    "width": 220, "anchor": "w"},
    "mac":      {"label": "MAC Address", "width": 160, "anchor": "w"},
    "ports":    {"label": "Ports",       "width": 200, "anchor": "w"},
}

# ── Dark Theme (Glassmorphism-inspired) ──────────────────────────

THEME = {
    # Backgrounds
    "bg":           "#0a0a12",
    "bg_secondary": "#0f0f1a",
    "bg_card":      "#14141e",
    "bg_hover":     "#1c1c2a",
    "bg_input":     "#101018",
    # Text
    "fg":           "#f0f0f5",
    "fg_secondary": "#a0a0b0",
    "fg_muted":     "#555565",
    # Accent
    "accent":       "#00d4aa",
    "accent_hover": "#00eebb",
    "accent_dark":  "#009980",
    "orange":       "#ff6b35",
    # Status
    "success":      "#00d4aa",
    "warning":      "#ffb800",
    "error":        "#ff4757",
    # Borders
    "border":       "#252530",
    "border_light": "#353545",
}

# Scan-diff row colors (dark theme – vibrant)
COLOR_NEW       = "#0a3328"
COLOR_NEW_FG    = "#00d4aa"
COLOR_LOST      = "#3a0f18"
COLOR_LOST_FG   = "#ff4757"
COLOR_UNCHANGED = THEME["bg_card"]

# Platform-aware fonts
_SYS = platform.system()
FONT_SANS = ("Helvetica Neue" if _SYS == "Darwin"
             else "Segoe UI" if _SYS == "Windows"
             else "Helvetica")
FONT_MONO = ("Menlo" if _SYS == "Darwin"
             else "Consolas" if _SYS == "Windows"
             else "monospace")
