from django.urls import path
from . import views

urlpatterns = [
    path('', views.worker_list, name='worker_list'),
    path('<int:pk>/', views.worker_detail, name='worker_detail'),
    path('<int:pk>/toggle/', views.worker_toggle_status, name='worker_toggle_status'),
    path('heartbeat/', views.worker_trigger_heartbeat, name='worker_trigger_heartbeat'),
]
