from datetime import datetime, timezone
import platform
import time

import psutil


def get_system_telemetry() -> dict:
    """Collect real-time CPU, memory, disk, battery, and network telemetry."""
    cpu_percent = psutil.cpu_percent(interval=0.1)
    cpu_count = psutil.cpu_count(logical=True) or 1
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\" if platform.system() == "Windows" else "/")
    net = psutil.net_io_counters()
    boot_time = psutil.boot_time()
    uptime_seconds = max(0, int(time.time() - boot_time))

    battery_info = None
    battery = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    if battery is not None:
        battery_info = {
            "percent": round(battery.percent, 1),
            "power_plugged": bool(battery.power_plugged),
            "secs_left": battery.secsleft if battery.secsleft >= 0 else None,
        }

    return {
        "operating_system": platform.system(),
        "os_release": platform.release(),
        "python": platform.python_version(),
        "hostname": platform.node(),
        "cpu": {
            "percent": round(cpu_percent, 1),
            "cores": cpu_count,
        },
        "memory": {
            "percent": round(mem.percent, 1),
            "used_gb": round(mem.used / (1024**3), 2),
            "total_gb": round(mem.total / (1024**3), 2),
        },
        "disk": {
            "percent": round(disk.percent, 1),
            "free_gb": round(disk.free / (1024**3), 2),
            "total_gb": round(disk.total / (1024**3), 2),
        },
        "network": {
            "bytes_sent_mb": round(net.bytes_sent / (1024**2), 2),
            "bytes_recv_mb": round(net.bytes_recv / (1024**2), 2),
        },
        "battery": battery_info,
        "uptime_seconds": uptime_seconds,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def get_top_processes(limit: int = 8) -> list[dict]:
    """Return top running processes sorted by memory usage."""
    processes = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
        try:
            info = proc.info
            processes.append(
                {
                    "pid": info["pid"],
                    "name": info["name"] or "unknown",
                    "cpu_percent": round(info.get("cpu_percent") or 0.0, 1),
                    "memory_percent": round(info.get("memory_percent") or 0.0, 2),
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    processes.sort(key=lambda item: item["memory_percent"], reverse=True)
    return processes[: max(1, min(limit, 25))]
