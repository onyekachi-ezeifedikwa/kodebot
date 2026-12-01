from django.urls import path
from . import views

urlpatterns = [
    path('', views.session_list, name='session_list'),
    path('launch/', views.session_launch, name='session_launch'),
    path('<int:pk>/', views.session_detail, name='session_detail'),
    path('<int:pk>/navigate/', views.session_navigate, name='session_navigate'),
    path('<int:pk>/pause/', views.session_pause, name='session_pause'),
    path('<int:pk>/resume/', views.session_resume, name='session_resume'),
    path('<int:pk>/restart/', views.session_restart, name='session_restart'),
    path('<int:pk>/terminate/', views.session_terminate, name='session_terminate'),
    path('<int:pk>/screenshot/', views.session_screenshot, name='session_screenshot'),
]
