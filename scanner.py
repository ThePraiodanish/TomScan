import ipaddress
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import network
from models import DiffStatus, HostEntry, ScanConfig


class ScanEngine:
    def __init__(self):
        self._previous_alive: set[str] = set()
        self._is_first_scan: bool = True
        self._cancel_event = threading.Event()
        self._executor: ThreadPoolExecutor | None = None
        self._scan_thread: threading.Thread | None = None

    @property
    def is_first_scan(self) -> bool:
        return self._is_first_scan

    def reset_history(self):
        self._previous_alive.clear()
        self._is_first_scan = True

    def set_baseline(self, alive_ips: set[str]):
        """Set imported scan data as the previous-scan baseline for diffing."""
        self._previous_alive = alive_ips
        self._is_first_scan = False

    def start_scan(self, config: ScanConfig,
                   on_host_scanned, on_scan_complete, on_progress,
                   on_hosts_updated=None):
        self._cancel_event.clear()
        self._scan_thread = threading.Thread(
            target=self._run_scan,
            args=(config, on_host_scanned, on_scan_complete, on_progress,
                  on_hosts_updated),
            daemon=True,
        )
        self._scan_thread.start()

    def cancel_scan(self):
        self._cancel_event.set()
        if self._executor:
            self._executor.shutdown(wait=False, cancel_futures=True)

    def _run_scan(self, config, on_host_scanned, on_scan_complete,
                  on_progress, on_hosts_updated):
        ips = self._generate_ip_range(config.start_ip, config.end_ip)
        total = len(ips)
        current_alive: set[str] = set()
        alive_entries: list[HostEntry] = []
        completed = 0

        # Phase 1: Ping + hostname — report each host as it completes
        self._executor = ThreadPoolExecutor(max_workers=config.thread_count)
        futures = {}
        for ip in ips:
            if self._cancel_event.is_set():
                break
            futures[self._executor.submit(self._ping_and_resolve, ip, config)] = ip

        for future in as_completed(futures):
            if self._cancel_event.is_set():
                break
            try:
                entry = future.result()
            except Exception:
                entry = HostEntry(ip=futures[future])

            # Compute diff status immediately
            if entry.alive:
                current_alive.add(entry.ip)
                alive_entries.append(entry)
                if self._is_first_scan:
                    entry.diff_status = DiffStatus.FIRST_SCAN
                elif entry.ip not in self._previous_alive:
                    entry.diff_status = DiffStatus.NEW
                else:
                    entry.diff_status = DiffStatus.UNCHANGED
                on_host_scanned(entry)

            completed += 1
            on_progress(completed, total)

        self._executor.shutdown(wait=True)

        if self._cancel_event.is_set():
            on_scan_complete()
            return

        # Generate lost entries
        if not self._is_first_scan:
            lost_ips = self._previous_alive - current_alive
            for ip in sorted(lost_ips, key=lambda x: ipaddress.IPv4Address(x)):
                entry = HostEntry(ip=ip, alive=False, diff_status=DiffStatus.LOST)
                on_host_scanned(entry)

        # Phase 2: Bulk ARP lookup for MAC addresses
        arp_map = network.bulk_arp_lookup()
        for entry in alive_entries:
            entry.mac = arp_map.get(entry.ip, "")
        if on_hosts_updated:
            on_hosts_updated()

        # Phase 3: Optional port scanning
        if config.scan_ports and config.selected_ports:
            self._executor = ThreadPoolExecutor(max_workers=config.thread_count)
            port_futures = {}
            for entry in alive_entries:
                if self._cancel_event.is_set():
                    break
                port_futures[self._executor.submit(
                    network.scan_ports, entry.ip,
                    config.selected_ports, config.port_timeout
                )] = entry

            for future in as_completed(port_futures):
                if self._cancel_event.is_set():
                    break
                entry = port_futures[future]
                try:
                    entry.open_ports = future.result()
                except Exception:
                    pass

            self._executor.shutdown(wait=True)
            if on_hosts_updated:
                on_hosts_updated()

        if self._cancel_event.is_set():
            on_scan_complete()
            return

        # Update baseline
        self._previous_alive = current_alive
        self._is_first_scan = False
        on_scan_complete()

    @staticmethod
    def _ping_and_resolve(ip: str, config: ScanConfig) -> HostEntry:
        entry = HostEntry(ip=ip)
        alive, ping_ms = network.ping_host(ip, config.ping_timeout)
        entry.alive = alive
        entry.ping_ms = ping_ms
        if alive:
            entry.hostname = network.resolve_hostname(ip)
        return entry

    @staticmethod
    def _generate_ip_range(start: str, end: str) -> list[str]:
        start_addr = ipaddress.IPv4Address(start)
        end_addr = ipaddress.IPv4Address(end)
        return [
            str(start_addr + i)
            for i in range(int(end_addr) - int(start_addr) + 1)
        ]
