from django.urls import path
from . import views

urlpatterns = [
    path('', views.gateway_list, name='gateway_list'),
    path('create/', views.gateway_create, name='gateway_create'),
    path('<int:pk>/', views.gateway_detail, name='gateway_detail'),
    path('<int:pk>/edit/', views.gateway_edit, name='gateway_edit'),
    path('<int:pk>/probe/', views.gateway_probe, name='gateway_probe'),
    path('<int:pk>/script/', views.gateway_script_download, name='gateway_script_download'),
]
