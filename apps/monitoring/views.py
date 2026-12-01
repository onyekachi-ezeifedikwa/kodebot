from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import HostSystemMetric, AlertEvent
from apps.browser_workers.services import get_system_telemetry
from apps.browser_manager.models import BrowserSession

@login_required
def monitoring_dashboard(request):
    # Capture fresh host telemetry
    telemetry = get_system_telemetry()
    active_sessions = BrowserSession.objects.filter(status='RUNNING').count()

    # Record point
    HostSystemMetric.objects.create(
        cpu_percent=telemetry['cpu_percent'],
        ram_used_mb=telemetry['ram_used_mb'],
        ram_total_mb=telemetry['ram_total_mb'],
        active_browser_sessions=active_sessions
    )

    metrics = HostSystemMetric.objects.all()[:24]
    alerts = AlertEvent.objects.all()[:15]

    return render(request, 'monitoring/dashboard.html', {
        'current_cpu': telemetry['cpu_percent'],
        'current_ram_used': telemetry['ram_used_mb'],
        'current_ram_total': telemetry['ram_total_mb'],
        'current_ram_percent': round((telemetry['ram_used_mb'] / max(telemetry['ram_total_mb'], 1)) * 100, 1),
        'active_sessions': active_sessions,
        'metrics': metrics,
        'alerts': alerts,
    })

@login_required
def alert_resolve(request, pk):
    alert = get_object_or_404(AlertEvent, pk=pk)
    alert.is_resolved = True
    alert.resolved_at = timezone.now()
    alert.save()
    messages.success(request, f"Alert '{alert.title}' marked as resolved.")
    return redirect('monitoring_dashboard')
