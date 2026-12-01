from django.db.models import Count

def global_stats_context(request):
    """
    Context processor providing core stats across all dashboard templates.
    Safe against non-migrated states.
    """
    context = {
        'nav_active_sessions_count': 0,
        'nav_healthy_proxies_count': 0,
        'nav_online_workers_count': 0,
        'nav_online_gateways_count': 0,
    }

    if not request.user.is_authenticated:
        return context

    try:
        from apps.browser_manager.models import BrowserSession
        context['nav_active_sessions_count'] = BrowserSession.objects.filter(status='RUNNING').count()
    except Exception:
        pass

    try:
        from apps.proxy_manager.models import Proxy
        context['nav_healthy_proxies_count'] = Proxy.objects.filter(is_active=True, is_healthy=True).count()
    except Exception:
        pass

    try:
        from apps.browser_workers.models import BrowserWorker
        context['nav_online_workers_count'] = BrowserWorker.objects.filter(is_active=True, status='ONLINE').count()
    except Exception:
        pass

    try:
        from apps.mobile_gateways.models import MobileGateway
        context['nav_online_gateways_count'] = MobileGateway.objects.filter(status='ONLINE').count()
    except Exception:
        pass

    return context
