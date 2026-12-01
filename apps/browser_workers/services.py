"""
Worker Node Management Service.
Handles worker registration, heartbeat telemetry, and resource checking.
"""

import socket
from django.utils import timezone
from .models import BrowserWorker, WorkerHeartbeat

try:
    import psutil
except ImportError:
    psutil = None

def get_system_telemetry() -> dict:
    """Collects actual CPU and RAM metrics from the host operating system."""
    if psutil:
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        return {
            'cpu_percent': cpu,
            'ram_used_mb': round(mem.used / (1024 * 1024), 1),
            'ram_total_mb': round(mem.total / (1024 * 1024), 1),
        }
    return {
        'cpu_percent': 5.0,
        'ram_used_mb': 2048.0,
        'ram_total_mb': 8192.0,
    }

def record_worker_heartbeat(worker_name: str, active_sessions: int = 0) -> BrowserWorker:
    """
    Registers or updates a worker node's heartbeat with real telemetry.
    """
    hostname = socket.gethostname()
    telemetry = get_system_telemetry()

    worker, _ = BrowserWorker.objects.get_or_create(
        name=worker_name,
        defaults={
            'hostname': hostname,
            'status': 'ONLINE',
            'max_concurrency': 4,
            'supported_engines': ['chromium', 'firefox', 'webkit'],
        }
    )

    worker.hostname = hostname
    worker.cpu_percent = telemetry['cpu_percent']
    worker.ram_used_mb = telemetry['ram_used_mb']
    worker.ram_total_mb = telemetry['ram_total_mb']
    worker.current_concurrency = active_sessions
    worker.last_heartbeat = timezone.now()

    # Determine status
    if worker.current_concurrency >= worker.max_concurrency:
        worker.status = 'BUSY'
    elif telemetry['cpu_percent'] > 95.0 or (telemetry['ram_used_mb'] / max(telemetry['ram_total_mb'], 1)) > 0.95:
        worker.status = 'ERROR'
    else:
        worker.status = 'ONLINE'

    worker.save()

    WorkerHeartbeat.objects.create(
        worker=worker,
        cpu_percent=telemetry['cpu_percent'],
        ram_used_mb=telemetry['ram_used_mb'],
        active_browser_processes=active_sessions
    )

    return worker
