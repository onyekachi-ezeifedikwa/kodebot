from django.urls import path
from . import views

urlpatterns = [
    path('', views.workflow_list, name='workflow_list'),
    path('create/', views.workflow_create, name='workflow_create'),
    path('<int:pk>/edit/', views.workflow_edit, name='workflow_edit'),
    path('<int:pk>/run/', views.workflow_run, name='workflow_run'),
    path('jobs/<int:pk>/', views.job_detail, name='job_detail'),
]
