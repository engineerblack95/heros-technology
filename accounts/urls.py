from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('signup/', views.signup_view, name='signup'),
    path('otp-request/', views.otp_request_view, name='otp_request'),
    path('otp-verify/', views.otp_verify_view, name='otp_verify'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.dashboard_view, name='home'),  
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('login/', views.otp_request_view, name='login'), 
    path('otp/resend/', views.otp_resend_view, name='otp_resend'),  # 👈 new route
    path('check-email/', views.check_email_exists, name='check_email'),
]
