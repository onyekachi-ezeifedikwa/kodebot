from django.urls import path
from . import views

urlpatterns = [
    path('', views.proxy_list, name='proxy_list'),
    path('create/', views.proxy_create, name='proxy_create'),
    path('<int:pk>/edit/', views.proxy_edit, name='proxy_edit'),
    path('<int:pk>/delete/', views.proxy_delete, name='proxy_delete'),
    path('<int:pk>/test/', views.proxy_test, name='proxy_test'),
    path('import-csv/', views.proxy_import_csv, name='proxy_import_csv'),
    path('export-csv/', views.proxy_export_csv, name='proxy_export_csv'),
    path('groups/', views.group_list, name='group_list'),
]
