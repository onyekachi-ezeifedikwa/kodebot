from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_overview, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('audit-logs/', views.audit_log_list, name='audit_logs'),
    path('settings/', views.system_settings_view, name='system_settings'),

    # Authenticated Internal APIs (Section 14)
    path('api/stats/', views.api_live_stats, name='api_live_stats'),
    path('api/workers/availability/', views.api_worker_availability, name='api_worker_availability'),
    path('api/proxies/availability/', views.api_proxy_availability, name='api_proxy_availability'),
]
