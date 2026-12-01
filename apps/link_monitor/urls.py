from django.urls import path
from . import views

urlpatterns = [
    path('', views.link_list, name='link_list'),
    path('verify/', views.link_test_single, name='link_test_single'),
    path('verify-bulk/', views.link_test_bulk, name='link_test_bulk'),
    path('<int:pk>/', views.link_detail, name='link_detail'),
]
