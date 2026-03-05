from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class DiffStatus(Enum):
    FIRST_SCAN = "first"
    NEW = "new"
    LOST = "lost"
    UNCHANGED = "unchanged"


@dataclass
class HostEntry:
    ip: str
    alive: bool = False
    ping_ms: Optional[float] = None
    hostname: str = ""
    mac: str = ""
    open_ports: list[int] = field(default_factory=list)
    diff_status: DiffStatus = DiffStatus.FIRST_SCAN


@dataclass
class ScanConfig:
    start_ip: str = ""
    end_ip: str = ""
    thread_count: int = 256
    ping_timeout: int = 1
    port_timeout: float = 0.5
    scan_ports: bool = False
    selected_ports: list[int] = field(default_factory=lambda: [22, 80, 443])
    show_alive_only: bool = False
