from django.urls import path
from . import views

urlpatterns = [
    path('', views.network_overview, name='network_overview'),
    path('routes/<int:pk>/toggle/', views.route_toggle, name='route_toggle'),
]
