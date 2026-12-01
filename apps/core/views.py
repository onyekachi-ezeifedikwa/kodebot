from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
import json

from .models import AuditLog, SystemSetting
from apps.browser_manager.models import BrowserSession
from apps.browser_profiles.models import BrowserProfile
from apps.browser_workers.models import BrowserWorker
from apps.browser_workers.services import get_system_telemetry
from apps.proxy_manager.models import Proxy
from apps.proxy_providers.models import ProxyProvider
from apps.mobile_gateways.models import MobileGateway
from apps.automation.models import AutomationJob
from apps.link_monitor.models import LinkVerificationJob
from apps.detection_lab.models import DetectionTestResult

@login_required
def dashboard_overview(request):
    """
    Main responsive Admin Dashboard displaying actual database statistics.
    """
    telemetry = get_system_telemetry()

    active_sessions = BrowserSession.objects.filter(status='RUNNING').count()
    total_profiles = BrowserProfile.objects.count()
    
    online_workers = BrowserWorker.objects.filter(is_active=True, status='ONLINE').count()
    total_workers = BrowserWorker.objects.count()

    running_jobs = AutomationJob.objects.filter(status='RUNNING').count()
    completed_jobs = AutomationJob.objects.filter(status='COMPLETED').count()
    failed_jobs = AutomationJob.objects.filter(status='FAILED').count()

    total_proxies = Proxy.objects.count()
    healthy_proxies = Proxy.objects.filter(is_healthy=True).count()
    offline_proxies = total_proxies - healthy_proxies

    connected_providers = ProxyProvider.objects.filter(is_active=True).count()
    total_gateways = MobileGateway.objects.count()
    online_gateways = MobileGateway.objects.filter(status='ONLINE').count()

    recent_activities = AuditLog.objects.all()[:12]
    recent_sessions = BrowserSession.objects.select_related('profile', 'worker', 'network_route')[:6]

    context = {
        'active_sessions': active_sessions,
        'total_profiles': total_profiles,
        'online_workers': online_workers,
        'total_workers': total_workers,
        'running_jobs': running_jobs,
        'completed_jobs': completed_jobs,
        'failed_jobs': failed_jobs,
        'total_proxies': total_proxies,
        'healthy_proxies': healthy_proxies,
        'offline_proxies': offline_proxies,
        'connected_providers': connected_providers,
        'total_gateways': total_gateways,
        'online_gateways': online_gateways,
        'cpu_percent': telemetry['cpu_percent'],
        'ram_used_mb': telemetry['ram_used_mb'],
        'ram_total_mb': telemetry['ram_total_mb'],
        'ram_percent': round((telemetry['ram_used_mb'] / max(telemetry['ram_total_mb'], 1)) * 100, 1),
        'recent_activities': recent_activities,
        'recent_sessions': recent_sessions,
    }
    return render(request, 'core/dashboard.html', context)

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        u = request.POST.get('username')
        p = request.POST.get('password')
        user = authenticate(request, username=u, password=p)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            return redirect('dashboard')
        else:
            messages.error(request, "Invalid username or password.")

    return render(request, 'core/login.html')

def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('login')

@login_required
def audit_log_list(request):
    module_filter = request.GET.get('module')
    action_filter = request.GET.get('action')

    logs = AuditLog.objects.all()
    if module_filter:
        logs = logs.filter(module=module_filter)
    if action_filter:
        logs = logs.filter(action=action_filter)

    return render(request, 'core/audit_logs.html', {
        'logs': logs[:50],
        'module_filter': module_filter,
        'action_filter': action_filter,
    })

@login_required
def system_settings_view(request):
    if request.method == 'POST':
        for key, val in request.POST.items():
            if key not in ('csrfmiddlewaretoken',):
                SystemSetting.objects.update_or_create(key=key, defaults={'value': val})
        messages.success(request, "System settings updated successfully.")
        return redirect('system_settings')

    settings_list = SystemSetting.objects.all()
    return render(request, 'core/settings.html', {'settings': settings_list})


# ==============================================================================
# SECTION 14: AUTHENTICATED INTERNAL APIS FOR FUTURE INTEGRATIONS
# ==============================================================================

@login_required
def api_live_stats(request):
    """Real-time JSON endpoint for AJAX live dashboard polling."""
    telemetry = get_system_telemetry()
    return JsonResponse({
        'active_sessions': BrowserSession.objects.filter(status='RUNNING').count(),
        'healthy_proxies': Proxy.objects.filter(is_healthy=True).count(),
        'online_workers': BrowserWorker.objects.filter(is_active=True, status='ONLINE').count(),
        'online_gateways': MobileGateway.objects.filter(status='ONLINE').count(),
        'cpu_percent': telemetry['cpu_percent'],
        'ram_used_mb': telemetry['ram_used_mb'],
        'ram_total_mb': telemetry['ram_total_mb'],
        'timestamp': timezone.now().isoformat()
    })

@login_required
def api_worker_availability(request):
    """Endpoint checking available workers and concurrency headrooms."""
    workers = BrowserWorker.objects.filter(is_active=True).values(
        'name', 'status', 'current_concurrency', 'max_concurrency', 'cpu_percent'
    )
    available_capacity = sum(max(0, w['max_concurrency'] - w['current_concurrency']) for w in workers if w['status'] == 'ONLINE')
    return JsonResponse({
        'available_capacity': available_capacity,
        'workers': list(workers)
    })

@login_required
def api_proxy_availability(request):
    """Endpoint checking available proxy gateways."""
    proxies = Proxy.objects.filter(is_active=True, is_healthy=True).values(
        'host', 'port', 'protocol', 'country', 'network_type', 'latency_ms', 'current_concurrency', 'max_concurrency'
    )
    gateways = MobileGateway.objects.filter(is_active=True, status='ONLINE').values(
        'device_name', 'carrier', 'connection_type', 'tunnel_bind_port', 'current_concurrency', 'max_concurrency'
    )
    return JsonResponse({
        'healthy_proxies_count': len(proxies),
        'online_mobile_gateways_count': len(gateways),
        'proxies': list(proxies),
        'mobile_gateways': list(gateways)
    })
