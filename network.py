import platform
import re
import socket
import struct
import subprocess
from typing import Optional

_SYSTEM = platform.system().lower()
_SUBPROCESS_KWARGS = {}
if _SYSTEM == "windows":
    _SUBPROCESS_KWARGS["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    # Windows console commands (ping, arp) output in the OEM codepage (e.g.
    # cp850), NOT the ANSI codepage (cp1252) that text=True uses.  Using the
    # wrong codepage causes UnicodeDecodeError on non-ASCII chars such as
    # umlauts in German locale output, silently breaking every ping.
    _SUBPROCESS_KWARGS["encoding"] = "oem"


def ping_host(ip: str, timeout: int = 1) -> tuple[bool, Optional[float]]:
    if _SYSTEM == "windows":
        cmd = ["ping", "-n", "1", "-w", str(timeout * 1000), ip]
    elif _SYSTEM == "darwin":
        cmd = ["ping", "-c", "1", "-W", str(timeout * 1000), ip]
    else:
        cmd = ["ping", "-c", "1", "-W", str(timeout), ip]

    try:
        text_kw = {} if _SYSTEM == "windows" else {"text": True}
        result = subprocess.run(
            cmd, capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=timeout + 2, **text_kw, **_SUBPROCESS_KWARGS
        )
        # Locale-independent: match "=<digits> ms" or "<digits> ms" before
        # the unit, regardless of the keyword (time, Zeit, temps, …).
        match = re.search(r"[=<]\s*(\d+\.?\d*)\s*ms", result.stdout, re.IGNORECASE)
        if match:
            return True, float(match.group(1))
        if result.returncode == 0:
            return True, None
        return False, None
    except (subprocess.TimeoutExpired, Exception):
        return False, None


def resolve_hostname(ip: str) -> str:
    # Try reverse DNS first
    try:
        name = socket.gethostbyaddr(ip)[0]
        if name:
            return name
    except (socket.herror, socket.gaierror, OSError):
        pass

    # Fallback: NetBIOS name query (UDP port 137)
    return _netbios_name_query(ip)


def _netbios_name_query(ip: str, timeout: float = 1.0) -> str:
    """Query NetBIOS name via UDP port 137. Works cross-platform."""
    # Build a NetBIOS NBSTAT request
    # Transaction ID (2 bytes) + Flags (2) + Questions (2) + Answers (2)
    # + Authority (2) + Additional (2) + Query name + Type + Class
    tid = 0x0102
    header = struct.pack(">HHHHHH", tid, 0x0000, 1, 0, 0, 0)
    # Encode "*" (wildcard) as NetBIOS name: 0x20 length + encoded + 0x00 suffix
    # "*" = 0x2A -> encoded as "CKAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    name = b"\x20CKAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA\x00"
    query = header + name + struct.pack(">HH", 0x0021, 0x0001)  # NBSTAT, IN

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        sock.sendto(query, (ip, 137))
        data, _ = sock.recvfrom(1024)
        sock.close()

        if len(data) < 57:
            return ""

        # Parse response: skip header (12 bytes) + name (34 bytes) + type/class (4 bytes)
        # + TTL (4 bytes) + data length (2 bytes) + number of names (1 byte)
        offset = 12 + 34 + 4 + 4 + 2
        num_names = data[offset]
        offset += 1

        # Each entry: 15 bytes name + 1 byte suffix + 2 bytes flags
        for _ in range(num_names):
            if len(data) < offset + 18:
                break
            raw_name = data[offset:offset + 15].decode("ascii", errors="ignore").strip()
            suffix = data[offset + 15]
            flags = struct.unpack(">H", data[offset + 16:offset + 18])[0]
            offset += 18
            # suffix 0x00 = workstation, bit 0x8000 = group name
            if suffix == 0x00 and not (flags & 0x8000):
                return raw_name

    except (socket.timeout, OSError):
        pass
    return ""


def _normalize_mac(mac: str) -> str:
    """Normalize MAC to aa:bb:cc:dd:ee:ff format (pad single-digit octets)."""
    parts = mac.split(":")
    if len(parts) == 6:
        return ":".join(p.zfill(2) for p in parts)
    return mac


def bulk_arp_lookup() -> dict[str, str]:
    """Parse the entire ARP table once. Returns {ip: mac} dict."""
    try:
        text_kw = {} if _SYSTEM == "windows" else {"text": True}
        cmd = ["arp", "-a"] if _SYSTEM == "windows" else ["arp", "-an"]
        result = subprocess.run(
            cmd, capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=10, **text_kw, **_SUBPROCESS_KWARGS
        )
    except Exception:
        return {}

    arp_map = {}
    for line in result.stdout.splitlines():
        if _SYSTEM == "windows":
            match = re.search(
                r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-f]{2}(?:-[0-9a-f]{2}){5})",
                line, re.IGNORECASE
            )
            if match:
                ip = match.group(1)
                mac = match.group(2).replace("-", ":").lower()
                if mac != "ff:ff:ff:ff:ff:ff":
                    arp_map[ip] = _normalize_mac(mac)
        else:
            match = re.search(
                r"\((\d+\.\d+\.\d+\.\d+)\)\s+at\s+([0-9a-f:]+)",
                line, re.IGNORECASE
            )
            if match:
                ip = match.group(1)
                mac = match.group(2).lower()
                if mac not in ("(incomplete)", "ff:ff:ff:ff:ff:ff", "<incomplete>"):
                    arp_map[ip] = _normalize_mac(mac)
    return arp_map


def get_interface_netmask(local_ip: str) -> Optional[str]:
    """Return the subnet mask for the interface that owns *local_ip*."""
    try:
        if _SYSTEM == "windows":
            text_kw = {}
            result = subprocess.run(
                ["netsh", "interface", "ip", "show", "addresses"],
                capture_output=True, stdin=subprocess.DEVNULL,
                timeout=5, **_SUBPROCESS_KWARGS, **text_kw)
            # Look for the block containing our IP, then grab its mask
            for block in re.split(r"\r?\n\r?\n", result.stdout):
                if local_ip in block:
                    m = re.search(r"(?:Subnet|Mask)[^\d]*([\d.]+)", block,
                                  re.IGNORECASE)
                    if m:
                        return m.group(1)
        else:
            text_kw = {"text": True}
            result = subprocess.run(
                ["ifconfig"], capture_output=True,
                stdin=subprocess.DEVNULL, timeout=5, **text_kw)
            # macOS / Linux: find "inet <local_ip> ... netmask 0xff..."
            for block in re.split(r"\r?\n(?=\S)", result.stdout):
                if f"inet {local_ip} " not in block and \
                   f"inet {local_ip}\t" not in block:
                    continue
                # macOS uses hex: netmask 0xffffff00
                m = re.search(r"netmask\s+(0x[0-9a-fA-F]+)", block)
                if m:
                    mask_int = int(m.group(1), 16)
                    return socket.inet_ntoa(struct.pack(">I", mask_int))
                # Linux uses dotted: netmask 255.255.255.0
                m = re.search(r"netmask\s+([\d.]+)", block)
                if m:
                    return m.group(1)
    except Exception:
        pass
    return None


def scan_ports(ip: str, ports: list[int], timeout: float = 0.5) -> list[int]:
    open_ports = []
    for port in ports:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            if sock.connect_ex((ip, port)) == 0:
                open_ports.append(port)
        except (socket.timeout, OSError):
            pass
        finally:
            sock.close()
    return open_ports
