from django.urls import path
from . import views

urlpatterns = [
    path('', views.monitoring_dashboard, name='monitoring_dashboard'),
    path('alerts/<int:pk>/resolve/', views.alert_resolve, name='alert_resolve'),
]
