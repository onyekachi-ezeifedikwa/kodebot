from celery import shared_task
from .services import record_worker_heartbeat
from apps.browser_manager.models import BrowserSession

@shared_task
def send_worker_heartbeat_task(worker_name: str = 'celery-worker-1'):
    """Periodic worker telemetry heartbeat task."""
    active_sessions = BrowserSession.objects.filter(status='RUNNING').count()
    worker = record_worker_heartbeat(worker_name, active_sessions=active_sessions)
    return {'worker': worker.name, 'status': worker.status, 'cpu': worker.cpu_percent}
