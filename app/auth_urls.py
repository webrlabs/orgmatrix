from django.urls import path, include
from django.contrib.auth import views as auth_views
from app.views.user import register, profile_view

urlpatterns = [
    path('login/', auth_views.LoginView.as_view(template_name='app/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),
    path('register/', register, name='register'),
    path('profile/', profile_view, name='profile'), # Add profile view URL
    
    # Password change views
    path('password_change/', 
         auth_views.PasswordChangeView.as_view(template_name='app/password_change_form.html'), 
         name='password_change'),
    path('password_change/done/', 
         auth_views.PasswordChangeDoneView.as_view(template_name='app/password_change_done.html'), 
         name='password_change_done'),
         
    # Password reset views
    path('password_reset/', 
         auth_views.PasswordResetView.as_view(template_name='app/password_reset_form.html', 
                                               email_template_name='app/password_reset_email.html',
                                               subject_template_name='app/password_reset_subject.txt'), 
         name='password_reset'),
    path('password_reset/done/', 
         auth_views.PasswordResetDoneView.as_view(template_name='app/password_reset_done.html'), 
         name='password_reset_done'),
    path('reset/<uidb64>/<token>/', 
         auth_views.PasswordResetConfirmView.as_view(template_name='app/password_reset_confirm.html'), 
         name='password_reset_confirm'),
    path('reset/done/', 
         auth_views.PasswordResetCompleteView.as_view(template_name='app/password_reset_complete.html'), 
         name='password_reset_complete'),
]
