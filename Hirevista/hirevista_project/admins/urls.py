# admins/urls.py
from django.urls import path
from . import views

app_name = 'admins'
urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('list/', views.list_dashboard_admins, name='list_dashboard_admins'),

    # --- User Management ---
    path('users/list/', views.admin_user_list, name='admin_user_list'),
    path('users/<int:user_id>/', views.admin_user_detail, name='admin_user_detail'),
    path('users/<int:user_id>/download-cv/', views.download_cv, name='download_cv'),
    path('users/<int:user_id>/send-analysis/', views.send_analysis, name='send_analysis'),

    # --- Job Postings ---
    path('jobs/', views.job_list, name='jobs_list'),
    path('jobs/create/', views.job_create, name='job_create'),
    path('jobs/edit/<int:job_id>/', views.job_edit, name='job_edit'),
    path('jobs/delete/<int:job_id>/', views.job_delete, name='job_delete'),
    path('jobs/toggle-status/<int:job_id>/', views.job_toggle_status, name='job_toggle_status'),
    path('jobs/<int:job_id>/detail/', views.job_detail, name='job_detail'),

    # --- CV Management (Admin Upload) ---
    path('cv/upload/', views.cv_upload, name='cv_upload'),
    path('cv/admin-upload/', views.admin_upload_cv, name='admin_upload_cv'),
    path('cv/list/', views.cv_list, name='cv_list'),
    path('cv/delete/<int:upload_id>/', views.cv_delete, name='cv_delete'),
    path('cv/status/<int:upload_id>/', views.cv_status_api, name='cv_status_api'),

    # --- User CV Actions ---
    path('dashboard/view/<int:cv_id>/', views.view_detail, name='view_detail'),
    path('dashboard/respond/<int:cv_id>/', views.respond_cv, name='respond_cv'),
    path('dashboard/reject/<int:cv_id>/', views.reject_cv, name='reject_cv'),
    path('dashboard/delete_user_cv/<int:cv_id>/', views.delete_user_cv, name='delete_user_cv'),

    # --- Notifications ---
    path('notifications/', views.notification_list, name='notification_list'),
    path('notifications/mark-read/<int:notification_id>/', views.notification_mark_read, name='notification_mark_read'),
    path('notifications/mark-all-read/', views.notification_mark_all_read, name='notification_mark_all_read'),

    # --- Profile & Settings ---
    path('edit-profile/', views.edit_profile, name='edit_profile'),

    # --- Feedback ---
    path('api/feedback/', views.submit_feedback, name='submit_feedback'),

    # --- Bulk Actions ---
    path('bulk/approve/', views.bulk_approve, name='bulk_approve'),
    path('bulk/reject/', views.bulk_reject, name='bulk_reject'),
    path('bulk/delete/', views.bulk_delete, name='bulk_delete'),
]