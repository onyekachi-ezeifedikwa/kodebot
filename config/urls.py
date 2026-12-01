"""
Root URL Configuration for Browser Farm Management Platform.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Core app handles auth, dashboard, audit logs, settings, and internal authenticated APIs
    path('', include('apps.core.urls')),
    
    # Modular apps
    path('profiles/', include('apps.browser_profiles.urls')),
    path('sessions/', include('apps.browser_manager.urls')),
    path('workers/', include('apps.browser_workers.urls')),
    path('automation/', include('apps.automation.urls')),
    path('proxies/', include('apps.proxy_manager.urls')),
    path('providers/', include('apps.proxy_providers.urls')),
    path('gateways/', include('apps.mobile_gateways.urls')),
    path('network/', include('apps.network_manager.urls')),
    path('links/', include('apps.link_monitor.urls')),
    path('detection/', include('apps.detection_lab.urls')),
    path('monitoring/', include('apps.monitoring.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
