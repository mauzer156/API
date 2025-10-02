from django.urls import path
from . import views

urlpatterns = [
    path('start_session/', views.StartSessionView.as_view(), name='start_session'),
    path('session_status/', views.SessionStatusView.as_view(), name='session_status'),
    path('send_message/', views.SendMessageView.as_view(), name='send_message'),
    path('logout/', views.LogoutView.as_view(), name='logout'),
    path('emergency_stop/', views.EmergencyStopView.as_view(), name='emergency_stop'),
    path('resume_emergency/', views.ResumeEmergencyView.as_view(), name='resume_emergency'),
]
