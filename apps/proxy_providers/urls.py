from django.urls import path
from . import views

urlpatterns = [
    path('', views.provider_list, name='provider_list'),
    path('create/', views.provider_create, name='provider_create'),
    path('<int:pk>/edit/', views.provider_edit, name='provider_edit'),
    path('<int:pk>/sync/', views.provider_sync, name='provider_sync'),
    path('<int:pk>/toggle/', views.provider_toggle, name='provider_toggle'),
]
