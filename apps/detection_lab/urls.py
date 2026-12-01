from django.urls import path
from . import views

urlpatterns = [
    path('', views.detection_dashboard, name='detection_dashboard'),
    path('scenarios/create/', views.scenario_create, name='scenario_create'),
    path('evaluate/', views.run_evaluation, name='run_evaluation'),
    path('results/<int:pk>/', views.detection_result_detail, name='detection_result_detail'),
]
