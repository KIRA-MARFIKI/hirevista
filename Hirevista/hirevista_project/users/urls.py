# users/urls.py
from django.urls import path
from . import views

app_name = 'users'
urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('dashboard/', views.dashboard, name='dashboard_alt'),  # Tambahan untuk /users/dashboard/
    path('uploadcv/', views.uploadcv, name='uploadcv'),
    path('uploadcv/', views.uploadcv, name='uploadcv_page'),  # Alias untuk kompatibilitas
    path('hasil-analisis/', views.hasil_analisis, name='hasil_analisis'),
    path('hasil-analisis/<int:upload_id>/', views.hasil_analisis_detail, name='hasil_analisis_detail'),
    path('change-password/', views.change_password, name='change_password'),
    path('logout/', views.logout_view, name='logout'),
    
    # API endpoints untuk modal job selection
    path('api/jobs/', views.api_jobs_list, name='api_jobs_list'),
    path('api/validate-job/<int:job_id>/', views.api_validate_job, name='api_validate_job'),
    
    # Notification endpoints
    path('mark-notification-as-read/', views.mark_notification_read, name='mark_notification_read'),
    path('mark-all-notifications-as-read/', views.mark_all_notifications_read, name='mark_all_notifications_read'),
    
    # API endpoints untuk profile validation
    path('api/validate-profile/', views.validate_general_profile, name='validate_general_profile'),
    path('submit-feedback/', views.submit_feedback, name='submit_feedback'),
    path('process-analysis/', views.process_analysis_ajax, name='process_analysis_ajax'),
]