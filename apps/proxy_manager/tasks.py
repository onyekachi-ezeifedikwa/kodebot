from celery import shared_task
from .models import Proxy
from .services import test_proxy_connectivity

@shared_task(bind=True, max_retries=2)
def check_all_proxies_health(self):
    """Background Celery task to probe all active proxies."""
    proxies = Proxy.objects.filter(is_active=True)
    checked = 0
    for p in proxies:
        test_proxy_connectivity(p)
        checked += 1
    return {'checked': checked}
