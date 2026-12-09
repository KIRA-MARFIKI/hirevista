# admins/views.py
import logging
import json
import os
import mimetypes
import re
from datetime import datetime, timedelta
from urllib.parse import quote

from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse, HttpResponse, HttpResponseRedirect, Http404
from django.urls import reverse
from django.db.models import Q, Case, When, Value, IntegerField, F, FloatField, Count, BooleanField, Sum, Avg
from django.db.models.functions import Cast
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.utils import timezone
from django.core.cache import cache
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.core.serializers.json import DjangoJSONEncoder
from django.core.serializers import serialize

from .models import (
    JobPosting, CVUpload, ParsedResume, ResumeEntry, 
    Notification, CompanyContactInfo, Feedback
)
from users.models import UserCVAnalysis, users_UploadedCV
from accounts.models import Company, CustomUser, Role
from .forms import (
    JobPostingForm, CVUploadForm, CompanyContactInfoForm,
    UserProfileForm, CompanyCoreInfoForm, FeedbackForm, AdminCVUploadForm
)
from .tasks import process_cv_task as process_cv_upload
from .utils.ocr_tesseract_only import extract_text_from_pdf, extract_text_from_docx
from .utils.nlp_full import parse_resume
from .utils.classifier.predict import predict_is_cv

logger = logging.getLogger(__name__)

def get_job_icon(job_title):
    """
    Get appropriate icon for job title
    
    Args:
        job_title (str): The job title to get icon for
        
    Returns:
        str: Boxicons class name
    """
    if not job_title:
        return 'bx-briefcase'
        
    job_title_lower = job_title.lower()
    icon_mapping = {
        'backend': 'bx-server',
        'server': 'bx-server',
        'frontend': 'bx-code-alt',
        'ui': 'bx-code-alt',
        'ux': 'bx-code-alt',
        'marketing': 'bx-laptop',
        'digital': 'bx-laptop',
        'admin': 'bx-user-check',
        'administrasi': 'bx-user-check',
        'ai': 'bx-brain',
        'artificial': 'bx-brain',
        'machine learning': 'bx-brain',
        'sales': 'bx-trending-up',
        'penjualan': 'bx-trending-up',
        'akuntan': 'bx-calculator',
        'accounting': 'bx-calculator',
        'finance': 'bx-calculator',
        'manager': 'bx-user-plus',
        'supervisor': 'bx-user-plus',
        'lead': 'bx-user-plus',
        'developer': 'bx-code-block',
        'programmer': 'bx-code-block',
        'designer': 'bx-palette',
        'design': 'bx-palette',
        'analyst': 'bx-bar-chart-alt-2',
        'data': 'bx-bar-chart-alt-2'
    }
    
    for keyword, icon in icon_mapping.items():
        if keyword in job_title_lower:
            return icon
    return 'bx-briefcase'

def get_user_cvs_queryset(user):
    """
    Get base queryset for CVs based on user permissions
    
    Args:
        user: The current user
        
    Returns:
        QuerySet: Filtered CVs queryset
    """
    if user.is_super_admin:
        return users_UploadedCV.objects.all()
    elif getattr(user, 'company_id', None):
        return users_UploadedCV.objects.filter(job_requirement__company=user.company)
    return users_UploadedCV.objects.none()


def _get_scoped_cv_uploads(user):
    """Return CVUpload queryset scoped to the user's company (or all for super_admin)."""
    if user.is_super_admin:
        return CVUpload.objects.all()
    elif getattr(user, 'company_id', None):
        return CVUpload.objects.filter(user__company=user.company)
    return CVUpload.objects.none()


def _get_scoped_parsed_resumes(user):
    """Return ParsedResume queryset scoped to the user's company (or all for super_admin)."""
    if user.is_super_admin:
        return ParsedResume.objects.all()
    elif getattr(user, 'company_id', None):
        return ParsedResume.objects.filter(upload__user__company=user.company)
    return ParsedResume.objects.none()


def _invalidate_dashboard_cache(user, company=None):
    """Clear dashboard cache for the acting user and affected company/super admins."""
    user_ids = {user.id}
    target_company = company or getattr(user, 'company', None)
    if target_company is not None:
        user_ids.update(
            CustomUser.objects.filter(
                company=target_company,
                role__in=[Role.COMPANY_ADMIN, Role.SUPER_ADMIN],
            ).values_list('id', flat=True)
        )
    user_ids.update(
        CustomUser.objects.filter(role=Role.SUPER_ADMIN).values_list('id', flat=True)
    )
    for uid in user_ids:
        cache.delete(f'dashboard_{uid}')

@login_required
def dashboard(request):
    """
    Admin dashboard view showing CV statistics and recent uploads
    """
    cache_key = f'dashboard_{request.user.id}'
    cached_data = cache.get(cache_key)
    
    if cached_data and not request.GET.get('refresh'):
        return render(request, 'admins/dashboard_admins.html', cached_data)
    
    all_cvs_qs = get_user_cvs_queryset(request.user)
    
    # Get job categories with counts
    job_categories = []
    if hasattr(request.user, 'company'):
        job_titles_with_counts = all_cvs_qs.values('job_requirement__title').annotate(
            count=Count('id')
        ).filter(count__gt=0).order_by('-count')[:8]
        
        job_categories = [
            {
                'title': job_data['job_requirement__title'],
                'count': job_data['count'],
                'icon': get_job_icon(job_data['job_requirement__title'])
            }
            for job_data in job_titles_with_counts
        ]
    
    # Annotate CVs with priority and relevance
    annotated_cvs = all_cvs_qs.select_related(
        'user', 'job_requirement', 'job_requirement__company', 'analysis'
    ).annotate(
        priority_order=Case(
            When(analysis__top1_position__in=[job['title'] for job in job_categories], then=Value(1)),
            When(
                Q(analysis__top2_position__in=[job['title'] for job in job_categories]) |
                Q(analysis__top3_position__in=[job['title'] for job in job_categories]) |
                Q(analysis__top4_position__in=[job['title'] for job in job_categories]) |
                Q(analysis__top5_position__in=[job['title'] for job in job_categories]),
                then=Value(2)
            ),
            default=Value(3),
            output_field=IntegerField()
        ),
        relevant_score=Case(
            When(priority_order=1, then=F('analysis__top1_percentage')),
            When(Q(priority_order=2) & Q(analysis__top2_position__in=[job['title'] for job in job_categories]), 
                 then=F('analysis__top2_percentage')),
            When(Q(priority_order=2) & Q(analysis__top3_position__in=[job['title'] for job in job_categories]), 
                 then=F('analysis__top3_percentage')),
            When(Q(priority_order=2) & Q(analysis__top4_position__in=[job['title'] for job in job_categories]), 
                 then=F('analysis__top4_percentage')),
            When(Q(priority_order=2) & Q(analysis__top5_position__in=[job['title'] for job in job_categories]), 
                 then=F('analysis__top5_percentage')),
            default=F('analysis__top1_percentage'),
            output_field=FloatField()
        )
    ).order_by('priority_order', '-relevant_score', '-uploaded_at')
    
    # Get statistics
    total_cv_count = all_cvs_qs.count()
    seven_days_ago = timezone.now() - timedelta(days=7)
    
    stats = all_cvs_qs.aggregate(
        new_cvs=Count('id', filter=Q(uploaded_at__gte=seven_days_ago)),
        approved=Count('id', filter=Q(status='diterima')),
        rejected=Count('id', filter=Q(status='ditolak'))
    )
    
    approved_percentage = round((stats['approved'] / total_cv_count) * 100) if total_cv_count > 0 else 0
    rejected_percentage = round((stats['rejected'] / total_cv_count) * 100) if total_cv_count > 0 else 0
    
    # Serialize recent CVs and filter options as plain Python types (safe for LocMemCache & RedisCache)
    recent_users_list = [
        {
            'id': cv.id,
            'user_name': (cv.user.full_name or cv.user.email) if cv.user else 'Anonim',
            'user_email': cv.user.email if cv.user else '',
            'job_title': cv.job_requirement.title if cv.job_requirement else '',
            'status': cv.status,
            'relevant_score': float(cv.relevant_score) if cv.relevant_score is not None else 0.0,
            'uploaded_at': cv.uploaded_at.isoformat() if cv.uploaded_at else None,
        }
        for cv in annotated_cvs[:10]
    ]
    filter_options_list = list(
        UserCVAnalysis.objects.filter(upload__in=all_cvs_qs)
        .values_list('top1_position', flat=True)
        .distinct()
        .order_by('top1_position')
    )

    context = {
        'active_tab': 'dashboard',
        'total_cvs': int(total_cv_count),
        'new_cvs': int(stats['new_cvs'] or 0),
        'responded_approved': int(stats['approved'] or 0),
        'responded_rejected': int(stats['rejected'] or 0),
        'approved_percentage': int(approved_percentage),
        'rejected_percentage': int(rejected_percentage),
        'recent_users': recent_users_list,
        'filter_options': filter_options_list,
        'job_categories': job_categories,
        'title': 'Dashboard Admin',
    }
    
    # Cache for 5 minutes
    cache.set(cache_key, context, 300)
    return render(request, 'admins/dashboard_admins.html', context)

@login_required
def list_dashboard_admins(request):
    """
    Admin view for listing and filtering CVs with optimized queries and performance
    """
    # Get filter parameters
    selected_job = request.GET.get('filter', 'all')
    selected_filter = request.GET.get('type', 'all')
    
    # Base queryset with related data and prefetching
    cvs_qs = get_user_cvs_queryset(request.user)
    # Order by user and percentage to easily find the best CV for each user/job
    cvs = cvs_qs.select_related('user', 'analysis', 'job_requirement').order_by('user_id', 'job_requirement_id', '-analysis__top1_percentage')

    # Apply job position filter
    if selected_job and selected_job != 'all':
        cvs = cvs.filter(job_requirement__title__icontains=selected_job)

    # --- Filter for the highest-scoring CV per user per position ---
    best_cvs = {}
    for cv in cvs:
        # A unique key for each user and job position combination
        user_job_key = (cv.user.id, cv.job_requirement.id if cv.job_requirement else None)
        # Since the query is ordered by percentage descending, the first one we see is the best.
        if user_job_key not in best_cvs:
            best_cvs[user_job_key] = cv

    # Now, process only the best (unique) CVs
    unique_cvs = list(best_cvs.values())

    processed_cvs = []
    cocok_count = 0
    kurang_cocok_count = 0
    waiting_count = 0
    accepted_count = 0
    rejected_count = 0

    for cv in unique_cvs:
        # Get user's name with proper fallback handling
        user = cv.user
        full_name = ""
        
        # Try to get full name from user fields
        if hasattr(user, 'full_name') and user.full_name:
            full_name = user.full_name.strip()
        elif hasattr(user, 'first_name') and hasattr(user, 'last_name'):
            first_name = user.first_name.strip() if user.first_name else ""
            last_name = user.last_name.strip() if user.last_name else ""
            full_name = f"{first_name} {last_name}".strip()
        
        # If still no name, use email username
        if not full_name or full_name == "None None" or full_name.lower() == "none none":
            email_username = user.email.split('@')[0] if user.email else "Unknown User"
            full_name = email_username.replace('.', ' ').replace('_', ' ').title()

        # Increment status counters
        if cv.status == 'menunggu':
            waiting_count += 1
        elif cv.status == 'diterima':
            accepted_count += 1
        elif cv.status == 'ditolak':
            rejected_count += 1
            
        # Get job match threshold
        job_match_threshold = cv.job_requirement.match_threshold if cv.job_requirement else 75
            
        cv_data = {
            'cv': cv,
            'name': full_name,
            'email': cv.user.email,
            'job_requirement': cv.job_requirement,
            'job_match_threshold': job_match_threshold,
            'uploaded_at': cv.uploaded_at,
            'status': cv.status,
            'analysis': cv.analysis if hasattr(cv, 'analysis') else None,
            'positions': [],
            'is_match': False,
            'match_percentage': 0,
            'selected_job_found': False,
            'selected_job_percentage': 0
        }
        
        if cv_data['analysis']:
            analysis = cv_data['analysis']
            # Get all positions and percentages
            for i in range(1, 6):
                position = getattr(analysis, f'top{i}_position', None)
                percentage = getattr(analysis, f'top{i}_percentage', 0)
                
                if position and percentage > 0:
                    # Check if this position matches the selected job
                    is_selected_job = (selected_job != 'all' and 
                                     selected_job.lower() in str(position).lower())
                    meets_threshold = percentage >= job_match_threshold
                    
                    cv_data['positions'].append({
                        'position': position,
                        'percentage': percentage,
                        'is_selected_job': is_selected_job,
                        'meets_threshold': meets_threshold
                    })
                    
                    # Check if this position matches the selected job
                    if selected_job != 'all' and selected_job.lower() in str(position).lower():
                        cv_data['selected_job_found'] = True
                        cv_data['selected_job_percentage'] = percentage
                        # Check if it meets the job's match threshold
                        if percentage >= job_match_threshold:
                            cv_data['is_match'] = True
                            cv_data['match_percentage'] = percentage
            
            # If specific job selected but not found in recommendations, mark as not match
            if selected_job != 'all' and not cv_data['selected_job_found']:
                cv_data['is_match'] = False
            # If no specific job selected, use general threshold
            elif selected_job == 'all':
                # Check if any position meets the threshold
                for pos in cv_data['positions']:
                    if pos['percentage'] >= job_match_threshold:
                        cv_data['is_match'] = True
                        cv_data['match_percentage'] = max(cv_data['match_percentage'], pos['percentage'])
                        break
            
            # Update counts
            if cv_data['is_match']:
                cocok_count += 1
            else:
                kurang_cocok_count += 1
        else:
            kurang_cocok_count += 1
        
        processed_cvs.append(cv_data)
    
    # Apply filters and sort by match percentage (highest first)
    # Put unmatched CVs at the end, sorted by percentage
    if selected_filter == 'cocok':
        filtered_cvs = [cv for cv in processed_cvs if cv['is_match']]
    elif selected_filter == 'kurang' or selected_filter == 'kurang_cocok':
        filtered_cvs = [cv for cv in processed_cvs if not cv['is_match']]
    else:
        filtered_cvs = processed_cvs
    
    # Sort by is_match (True first) and then by match_percentage (descending)
    filtered_cvs.sort(key=lambda x: (not x['is_match'], -x['match_percentage']))
    
    # Get job categories for filter dropdown
    job_categories = JobPosting.objects.values_list('title', flat=True).distinct()
    
    # Count responded CVs (completed or rejected)
    responded_count = users_UploadedCV.objects.filter(
        status__in=['completed', 'rejected']
    ).count()
    
    # Prepare context
    context = {
        'cvs': filtered_cvs,
        'total_cvs': len(processed_cvs),
        'cocok_count': cocok_count,
        'kurang_cocok_count': kurang_cocok_count,
        'waiting_count': waiting_count,
        'accepted_count': accepted_count,
        'rejected_count': rejected_count,
        # Keep raw value for query params and hidden inputs
        'selected_job': selected_job,
        'selected_filter': selected_filter,
        # Provide display-friendly title for the header
        'selected_job_title': ('Semua Posisi' if (not selected_job or selected_job == 'all') else selected_job),
        'job_categories': job_categories,
    }
    
    # Pagination
    paginator = Paginator(filtered_cvs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context.update({
        'cvs': page_obj,
        'page_obj': page_obj,
        'is_paginated': paginator.num_pages > 1,
        'total_applicants': len(processed_cvs),
        'cocok_count': cocok_count,
        'kurang_cocok_count': kurang_cocok_count,
    })
    
    return render(request, 'admins/list_dashboard_admins.html', context)

@login_required
def job_list(request):
    user = request.user
    search_query = request.GET.get('search', '')
    
    if user.is_super_admin:
        queryset = JobPosting.objects.all()
    else:
        queryset = JobPosting.objects.filter(company=user.company)

    if search_query:
        queryset = queryset.filter(
            Q(title__icontains=search_query) |
            Q(department__icontains=search_query) |
            Q(location__icontains=search_query)
        )
    
    context = {
        'active_tab': 'jobs',
        'jobs': queryset.order_by('-created_at'),
        'search_query': search_query
    }
    return render(request, 'admins/jobs.html', context)

@login_required
def job_create(request):
    if request.method != 'POST':
        form = JobPostingForm(user=request.user)
        context = {'active_tab': 'jobs', 'form': form}
        return render(request, 'admins/form_add_jobs.html', context)

    post_data = request.POST.copy()
    company = request.user.company if hasattr(request.user, 'company') else None

    if not company:
        messages.error(request, "Anda tidak terasosiasi dengan perusahaan manapun.")
        form = JobPostingForm(user=request.user)
        return render(request, 'admins/form_add_jobs.html', {'active_tab': 'jobs', 'form': form})

    gender_from_form = post_data.get('gender')
    gender_for_db = 'Laki-laki & Perempuan' if gender_from_form == 'Laki_perempuan' else gender_from_form

    data_for_form = {
        'company': company.id,
        'title': post_data.get('posisi'),
        'department': post_data.get('devisi_perusahaan'),
        'salary': re.sub(r'[^0-9]', '', post_data.get('gaji_nominal', '')),
        'salary_type': post_data.get('gaji_jenis'),
        'job_type': post_data.get('pekerjaan'),
        'experience_level': post_data.get('pengalaman'),
        'gender': gender_for_db,
        'education_level': post_data.get('pendidikan'),
        'age_requirement': post_data.get('umur'),
        'location': post_data.get('lokasi'),
        'requirements': post_data.get('syarat'),
        'description': post_data.get('deskripsi'),
        'is_active': True,
        'active_duration': int(post_data.get('active_duration', 30)),
        'match_threshold': int(post_data.get('match_threshold', 0)),
    }

    form = JobPostingForm(data_for_form, user=request.user)

    if form.is_valid():
        job = form.save(commit=False)
        job.created_by = request.user
        job.save()
        messages.success(request, 'Lowongan pekerjaan berhasil ditambahkan.')
        return redirect('admins:jobs_list')
    else:
        error_message = "Terdapat kesalahan pada isian form. Mohon periksa kembali. "
        for field, errors in form.errors.items():
            error_message += f"({field}: {', '.join(errors)})"
            break
        logger.error(f"Job form validation failed: {form.errors.as_json()}")
        messages.error(request, error_message)
        
        context = {'active_tab': 'jobs', 'form': form}
        return render(request, 'admins/form_add_jobs.html', context)

@login_required
def job_edit(request, job_id):
    job = get_object_or_404(JobPosting, pk=job_id)
    
    if not request.user.is_super_admin and job.company != request.user.company:
        messages.error(request, 'Anda tidak memiliki izin untuk mengedit lowongan ini.')
        return redirect('admins:jobs_list')

    if request.method == 'POST':
        post_data = request.POST.copy()
        
        gender_from_form = post_data.get('gender')
        gender_for_db = 'Laki-laki & Perempuan' if gender_from_form == 'Laki_perempuan' else gender_from_form

        data_for_form = {
            'company': job.company.id,
            'title': post_data.get('posisi'),
            'department': post_data.get('devisi_perusahaan'),
            'salary': re.sub(r'[^0-9]', '', post_data.get('gaji_nominal', '')),
            'salary_type': post_data.get('gaji_jenis'),
            'job_type': post_data.get('pekerjaan'),
            'experience_level': post_data.get('pengalaman'),
            'gender': gender_for_db,
            'education_level': post_data.get('pendidikan'),
            'age_requirement': post_data.get('umur'),
            'location': post_data.get('lokasi'),
            'requirements': post_data.get('syarat'),
            'description': post_data.get('deskripsi'),
            'is_active': post_data.get('is_active') == 'on',
            'active_duration': int(post_data.get('active_duration', 30)),
            'match_threshold': int(post_data.get('match_threshold', 0)),
        }

        form = JobPostingForm(data_for_form, instance=job, user=request.user)
        
        if form.is_valid():
            form.save()
            messages.success(request, 'Lowongan pekerjaan berhasil diperbarui.')
            return redirect('admins:jobs_list')
        else:
            error_message = "Terdapat kesalahan pada isian form. Mohon periksa kembali. "
            for field, errors in form.errors.items():
                error_message += f"({field}: {', '.join(errors)})"
                break
            logger.error(f"Job form edit validation failed: {form.errors.as_json()}")
            messages.error(request, error_message)
            
            context = {'active_tab': 'jobs', 'form': form, 'job': job}
            return render(request, 'admins/form_edit_jobs.html', context)

    form = JobPostingForm(instance=job, user=request.user)
    context = {'active_tab': 'jobs', 'form': form, 'job': job}
    return render(request, 'admins/form_edit_jobs.html', context)

@login_required
@require_POST
def job_toggle_status(request, job_id):
    """Toggle job active/inactive status"""
    if request.user.is_super_admin:
        job = get_object_or_404(JobPosting, id=job_id)
    elif request.user.company_id:
        job = get_object_or_404(JobPosting, id=job_id, company=request.user.company)
    else:
        raise Http404("Lowongan tidak ditemukan.")
    
    # Toggle the status
    job.is_active = not job.is_active
    job.save()
    
    status_text = "diaktifkan" if job.is_active else "dinonaktifkan"
    messages.success(request, f'Lowongan "{job.title}" berhasil {status_text}!')
    
    return redirect('admins:jobs_list')

@login_required
@require_POST
def job_delete(request, job_id):
    job = get_object_or_404(JobPosting, pk=job_id)

    if not request.user.is_super_admin and job.company != request.user.company:
        messages.error(request, 'Anda tidak memiliki izin untuk menghapus lowongan ini.')
        return redirect('admins:jobs_list')

    try:
        job.delete()
        messages.success(request, 'Lowongan pekerjaan berhasil dihapus.')
    except Exception as e:
        logger.error(f"Gagal menghapus lowongan #{job_id}: {e}")
        messages.error(request, f"Gagal menghapus lowongan: {e}")
        
    return redirect('admins:jobs_list')

@login_required
def cv_upload(request):
    if request.method == 'POST':
        form = CVUploadForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            upload_instance = form.save(commit=False)
            upload_instance.user = request.user
            upload_instance.status = CVUpload.Status.PENDING
            upload_instance.save()
            process_cv_upload.delay(upload_instance.id)
            messages.success(request, f"Sukses! Contoh CV '{upload_instance.file.name.split('/')[-1]}' telah diterima dan sedang diproses.")
            return redirect('admins:cv_list')
        else:
            messages.error(request, "Form tidak valid. Periksa kembali file dan input Anda.")
    else:
        form = CVUploadForm(user=request.user)
    
    context = {'form': form}
    return render(request, 'admins/upload_cv.html', context)

@login_required
def admin_upload_cv(request):
    if request.method == 'POST':
        form = AdminCVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                # Create the CV upload with role=ADMIN
                cv_upload = CVUpload(
                    user=request.user,
                    file=form.cleaned_data['file'],
                    status=CVUpload.Status.PROCESSING,
                    role=CVUpload.ProcessingRole.ADMIN  # Set role to ADMIN for admin uploads
                )
                cv_upload.save()
                
                # Start the background task using admins.tasks.process_cv_task (queries CVUpload only)
                process_cv_upload.delay(cv_upload.id)
                
                messages.success(request, 'CV berhasil diunggah dan sedang diproses.')
                return redirect('admins:cv_list')
                
            except Exception as e:
                messages.error(request, f'Terjadi kesalahan saat mengunggah CV: {str(e)}')
                logger.error(f'Error in admin_upload_cv: {str(e)}', exc_info=True)
    else:
        form = AdminCVUploadForm()
    
    return render(request, 'admins/upload_cv.html', {'form': form})

@login_required
def cv_list(request):
    resumes = _get_scoped_parsed_resumes(request.user).select_related('upload').order_by('-created_at')
    
    other_uploads = _get_scoped_cv_uploads(request.user).exclude(
        id__in=resumes.values_list('upload_id', flat=True)
    ).order_by('-uploaded_at')

    context = {
        'resumes': resumes,
        'other_uploads': other_uploads
    }
    return render(request, 'admins/view_cv.html', context)

@login_required
@require_POST
def cv_delete(request, upload_id):
    upload = get_object_or_404(_get_scoped_cv_uploads(request.user), pk=upload_id)
    target_company = upload.user.company if upload.user else None

    upload.file.delete(save=False)
    upload.delete()
    
    # Clear dashboard cache after deleting CV
    _invalidate_dashboard_cache(request.user, target_company)
    
    messages.success(request, 'Contoh CV berhasil dihapus.')
    return redirect('admins:cv_list')

@login_required
def cv_status_api(request, upload_id):
    upload = get_object_or_404(_get_scoped_cv_uploads(request.user), pk=upload_id)
    try:
        data = {'status': upload.get_status_display(), 'status_code': upload.status}

        if upload.status == CVUpload.Status.COMPLETED:
            parsed_resume = ParsedResume.objects.get(upload=upload)
            data.update({
                'full_name': parsed_resume.full_name,
                'details_url': '#'
            })
        elif upload.status == CVUpload.Status.FAILED:
            data['error_message'] = "Proses analisis gagal."

        return JsonResponse(data)
    except Exception as e:
        return JsonResponse({'status': 'Error', 'error_message': str(e)}, status=500)

@login_required
def notification_list(request):
    notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    context = {
        'active_tab': 'notifications',
        'notifications': notifications
    }
    return render(request, 'admins/notifications.html', context)

@require_POST
@login_required
def notification_mark_read(request, notification_id):
    notification = get_object_or_404(Notification, pk=notification_id, user=request.user)
    notification.is_read = True
    notification.save()
    return JsonResponse({'status': 'success'})

@require_POST
@login_required
def notification_mark_all_read(request):
    updated_count = Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'status': 'success', 'updated_count': updated_count})

@login_required
def edit_profile(request):
    user = request.user
    company = user.company
    user_form = UserProfileForm(instance=user)
    company_core_form, company_contact_form, company_contact_info_instance = None, None, None

    if company:
        company_core_form = CompanyCoreInfoForm(instance=company)
        try:
            company_contact_info_instance = company.contact_info
        except CompanyContactInfo.DoesNotExist:
            pass
        company_contact_form = CompanyContactInfoForm(instance=company_contact_info_instance)

    if request.method == 'POST':
        user_form = UserProfileForm(request.POST, instance=user)
        is_user_form_valid = user_form.is_valid()
        is_company_core_form_valid, is_company_contact_form_valid = True, True

        if company:
            company_core_form = CompanyCoreInfoForm(request.POST, instance=company)
            is_company_core_form_valid = company_core_form.is_valid()
            company_contact_form = CompanyContactInfoForm(request.POST, instance=company_contact_info_instance)
            is_company_contact_form_valid = company_contact_form.is_valid()

        if is_user_form_valid and is_company_core_form_valid and is_company_contact_form_valid:
            user_form.save()
            password = request.POST.get('password')
            if password:
                user.set_password(password)
                update_session_auth_hash(request, user)
            user.save()

            if company and is_company_core_form_valid:
                company_core_form.save()
            if company and is_company_contact_form_valid:
                if not company_contact_info_instance:
                    new_contact_info = company_contact_form.save(commit=False)
                    new_contact_info.company = company
                    new_contact_info.save()
                else:
                    company_contact_form.save()

            messages.success(request, "Profil berhasil diperbarui.")
            return redirect('admins:edit_profile')
        else:
            combined_errors = {}
            if user_form.errors: combined_errors.update(user_form.errors.get_json_data())
            if company_core_form and company_core_form.errors: combined_errors.update(company_core_form.errors.get_json_data())
            if company_contact_form and company_contact_form.errors: combined_errors.update(company_contact_form.errors.get_json_data())
            
            error_message_display = "Terdapat kesalahan pada form. Mohon periksa kembali. "
            for field, errors in combined_errors.items():
                for error_detail in errors:
                    error_message_display += f"({field}: {error_detail['message']})"
                    break
                break
            messages.error(request, error_message_display)

    context = {
        'user_form': user_form,
        'company_core_form': company_core_form,
        'company_contact_form': company_contact_form,
        'company': company,
        'active_tab': 'profile',
        'title': 'Edit Profil'
    }
    return render(request, 'admins/edit_profile.html', context)

def is_admin(user):
    return user.is_authenticated and user.is_staff

def _get_scoped_users_queryset(user):
    """Return CustomUser queryset scoped to super_admin (all) or company_admin (company members & applicants)."""
    if user.is_super_admin:
        return CustomUser.objects.all()
    elif getattr(user, 'company_id', None):
        return CustomUser.objects.filter(
            Q(company=user.company) | Q(users_uploaded_cvs__job_requirement__company=user.company)
        ).distinct()
    return CustomUser.objects.none()


def _get_scoped_jobs_queryset(user):
    """Return JobPosting queryset scoped to super_admin (all) or company_admin (own company)."""
    if user.is_super_admin:
        return JobPosting.objects.all()
    elif getattr(user, 'company_id', None):
        return JobPosting.objects.filter(company=user.company)
    return JobPosting.objects.none()


@login_required
def admin_user_detail(request, user_id):
    selected_user = get_object_or_404(_get_scoped_users_queryset(request.user), pk=user_id)
    user_cvs = get_user_cvs_queryset(request.user).filter(user=selected_user).select_related(
        'job_requirement', 'job_requirement__company', 'analysis'
    ).order_by('-uploaded_at')
    
    context = {
        'selected_user': selected_user,
        'user_cvs': user_cvs,
        'title': f'Detail Pengguna - {selected_user.full_name or selected_user.email}'
    }
    return render(request, 'admins/admins_users_detail.html', context)

@login_required
def view_detail(request, cv_id):
    scoped_cvs = get_user_cvs_queryset(request.user)
    analysis = get_object_or_404(
        UserCVAnalysis.objects.select_related('upload', 'upload__user', 'upload__job_requirement'),
        upload__in=scoped_cvs,
        upload__id=cv_id,
    )
    user = analysis.upload.user
    cv_upload = analysis.upload

    # Ambil nama file dan ekstensi dengan handling yang lebih baik
    file_name = cv_upload.cv_file.name if cv_upload.cv_file else ''
    file_extension = ''
    
    if file_name and '.' in file_name:
        file_extension = file_name.split('.')[-1].lower()
    
    # Debug: log file info
    logger.info(f"CV File: {file_name}, Extension: {file_extension}, URL: {cv_upload.cv_file.url if cv_upload.cv_file else 'None'}")

    all_positions = []
    for i in range(1, 6):
        pos_val = getattr(analysis, f'top{i}_position', None)
        pct_val = getattr(analysis, f'top{i}_percentage', None)
        if pos_val and pct_val is not None:
            all_positions.append({'posisi': pos_val, 'percentage': round(pct_val)})

    if all_positions:
        all_positions.sort(key=lambda item: item['percentage'], reverse=True)

    best_position = all_positions[0] if all_positions else None
    alternative_positions = all_positions[1:] if len(all_positions) > 1 else []
    
    colors = ['#4338ca', '#6d28d9', '#7c3aed', '#a78bfa', '#c4b5fd']
    legend_items = []
    for i, item in enumerate(all_positions):
        legend_items.append({
            'label': item['posisi'],
            'percentage': item['percentage'],
            'color': colors[i % len(colors)]
        })

    comments = analysis.comments.splitlines() if analysis.comments else []
    suggestions = analysis.suggestions.splitlines() if analysis.suggestions else []

    context = {
        'title': f'Analisis CV - {(user.full_name or user.email) if user else "Anonim"}',
        'analysis': analysis,
        'user': user,
        'cv_upload': cv_upload,
        'file_extension': file_extension,
        'file_name': file_name,
        'legend_items': legend_items,
        'top_positions': all_positions,
        'best_position': best_position,
        'alternative_positions': alternative_positions,
        'comments': [line.lstrip('- ') for line in comments if line.strip()],
        'suggestions': [line.lstrip('- ') for line in suggestions if line.strip()],
        'last_updated': analysis.analyzed_at,
    }
    
    return render(request, 'admins/detail.html', context)

@login_required
@require_POST
def respond_cv(request, cv_id):
    cv = get_object_or_404(
        get_user_cvs_queryset(request.user).select_related('user', 'job_requirement', 'job_requirement__company'),
        pk=cv_id,
    )

    if cv.status != 'menunggu':
        messages.error(request, 'CV ini sudah direspons sebelumnya dan tidak dapat diubah lagi.')
        return redirect('admins:list_dashboard_admins')

    cv.status = 'diterima'
    cv.save(update_fields=['status'])

    if cv.user:
        job_title = cv.job_requirement.title if cv.job_requirement else 'posisi yang dilamar'
        company_name = (
            cv.job_requirement.company.company_name
            if cv.job_requirement and cv.job_requirement.company
            else 'perusahaan'
        )
        try:
            Notification.objects.create(
                user=cv.user,
                title="CV Anda Diterima",
                message=f"Selamat! CV Anda untuk posisi {job_title} telah diterima oleh {company_name}.",
                notification_type=Notification.NotificationType.APPROVAL,
            )
            logger.info(f"CV {cv.id} approved by admin {request.user.email} for user {cv.user.email}")
        except Exception as e:
            logger.error(f"Failed to create approval notification for CV {cv.id}: {e}")

    target_company = cv.job_requirement.company if cv.job_requirement else None
    _invalidate_dashboard_cache(request.user, target_company)

    candidate_label = (cv.user.full_name or cv.user.email) if cv.user else f"CV #{cv.id}"
    messages.success(request, f"CV untuk {candidate_label} telah disetujui dan notifikasi telah dikirim.")
    return redirect('admins:list_dashboard_admins')

@login_required
@require_POST
def reject_cv(request, cv_id):
    cv = get_object_or_404(
        get_user_cvs_queryset(request.user).select_related('user', 'job_requirement', 'job_requirement__company'),
        pk=cv_id,
    )

    if cv.status != 'menunggu':
        messages.error(request, 'CV ini sudah direspons sebelumnya dan tidak dapat diubah lagi.')
        return redirect('admins:list_dashboard_admins')

    # Update status CV
    cv.status = 'ditolak'
    cv.save(update_fields=['status'])

    # Buat notifikasi untuk user
    if cv.user:
        job_title = cv.job_requirement.title if cv.job_requirement else 'posisi yang dilamar'
        company_name = (
            cv.job_requirement.company.company_name
            if cv.job_requirement and cv.job_requirement.company
            else 'perusahaan'
        )
        try:
            Notification.objects.create(
                user=cv.user,
                title="CV Anda Ditolak",
                message=f"Sayang sekali, CV Anda untuk posisi {job_title} telah ditolak oleh {company_name}.",
                notification_type=Notification.NotificationType.REJECTION,
            )
            logger.info(f"CV {cv.id} rejected by admin {request.user.email} for user {cv.user.email}")
        except Exception as e:
            logger.error(f"Failed to create rejection notification for CV {cv.id}: {e}")

    target_company = cv.job_requirement.company if cv.job_requirement else None
    _invalidate_dashboard_cache(request.user, target_company)

    candidate_label = (cv.user.full_name or cv.user.email) if cv.user else f"CV #{cv.id}"
    messages.warning(request, f"CV untuk {candidate_label} telah ditolak dan notifikasi telah dikirim.")
    return redirect('admins:list_dashboard_admins')

@login_required
@require_POST
def delete_user_cv(request, cv_id):
    cv = get_object_or_404(
        get_user_cvs_queryset(request.user).select_related('user', 'job_requirement', 'job_requirement__company'),
        pk=cv_id,
    )
    candidate_label = (cv.user.full_name or cv.user.email) if cv.user else f"CV #{cv.id}"
    target_company = cv.job_requirement.company if cv.job_requirement else None
    cv.delete()
    
    # Clear dashboard cache after deleting CV
    _invalidate_dashboard_cache(request.user, target_company)
    
    messages.error(request, f"CV dari {candidate_label} telah dihapus.")
    return redirect('admins:dashboard')

@login_required
def download_cv(request, user_id):
    target_user = get_object_or_404(CustomUser, pk=user_id)
    scoped_cvs = get_user_cvs_queryset(request.user).filter(user=target_user)
    if not request.user.is_super_admin:
        same_company = bool(request.user.company_id and target_user.company_id == request.user.company_id)
        if not same_company and not scoped_cvs.exists():
            raise Http404("CV tidak ditemukan.")
    try:
        latest_cv = scoped_cvs.latest('uploaded_at')
        file_path = latest_cv.cv_file.path
        if os.path.exists(file_path):
            mime_type, _ = mimetypes.guess_type(file_path)
            with open(file_path, 'rb') as fh:
                response = HttpResponse(fh.read(), content_type=mime_type)
                response['Content-Disposition'] = f'attachment; filename={os.path.basename(file_path)}'
                return response
        raise Http404
    except users_UploadedCV.DoesNotExist:
        messages.error(request, "User ini tidak memiliki CV untuk diunduh.")
        return redirect('admins:admin_user_detail', user_id=user_id)

@login_required
def admin_user_list(request):
    all_users = _get_scoped_users_queryset(request.user).select_related('company').order_by('-created_at')
    context = {'users': all_users, 'title': 'Daftar Pengguna'}
    return render(request, 'admins/admin_user_list.html', context)

@login_required
def job_detail(request, job_id):
    job = get_object_or_404(_get_scoped_jobs_queryset(request.user).select_related('company', 'created_by'), pk=job_id)
    context = {'job': job, 'title': f'Detail Lowongan - {job.title}'}
    return render(request, 'admins/job_detail.html', context)
    
@login_required
def send_analysis(request, user_id):
    user = get_object_or_404(CustomUser, pk=user_id)
    messages.success(request, f"Email analisis (simulasi) telah dikirim ke {user.email}.")
    return redirect('admins:dashboard')

@require_POST
@login_required
def submit_feedback(request):
    if request.method == 'POST':
        form = FeedbackForm(request.POST)
        if form.is_valid():
            feedback = form.save(commit=False)
            if request.user.is_authenticated:
                feedback.user = request.user
            feedback.save()
            return JsonResponse({'success': True, 'message': 'Terima kasih atas masukan Anda!'})
        else:
            return JsonResponse({'success': False, 'errors': form.errors}, status=400)
    return JsonResponse({'success': False, 'message': 'Metode tidak diizinkan'}, status=405)

def _cv_meets_match_threshold(cv, selected_job='all'):
    """Return True if a users_UploadedCV's analysis meets its job match_threshold."""
    analysis = getattr(cv, 'analysis', None)
    if not analysis:
        return False
    threshold = cv.job_requirement.match_threshold if cv.job_requirement else 75
    for i in range(1, 6):
        position = getattr(analysis, f'top{i}_position', None)
        percentage = getattr(analysis, f'top{i}_percentage', None) or 0
        if not position or percentage <= 0:
            continue
        if selected_job and selected_job != 'all':
            if selected_job.lower() in str(position).lower() and percentage >= threshold:
                return True
        else:
            if percentage >= threshold:
                return True
    return False


def _get_filtered_cvs(request):
    """Helper function to get company-scoped, filtered CVs based on request parameters."""
    selected_job = request.POST.get('filter', request.GET.get('filter', 'all'))
    selected_filter = request.POST.get('type', request.GET.get('type', 'all'))

    cvs = get_user_cvs_queryset(request.user).select_related(
        'user', 'job_requirement', 'job_requirement__company', 'analysis'
    )

    if selected_job and selected_job != 'all':
        cvs = cvs.filter(job_requirement__title__icontains=selected_job)

    if selected_filter in ('cocok', 'kurang', 'kurang_cocok'):
        want_match = selected_filter == 'cocok'
        matching_ids = [
            cv.id for cv in cvs if _cv_meets_match_threshold(cv, selected_job) == want_match
        ]
        cvs = cvs.filter(id__in=matching_ids)

    return cvs

@login_required
@require_POST
def bulk_approve(request):
    try:
        cvs_qs = _get_filtered_cvs(request).filter(status='menunggu')
        cvs_list = list(cvs_qs)
        cv_ids = [cv.id for cv in cvs_list]
        updated = users_UploadedCV.objects.filter(id__in=cv_ids, status='menunggu').update(status='diterima')

        notifications = []
        affected_companies = set()
        for cv in cvs_list:
            if cv.job_requirement and cv.job_requirement.company:
                affected_companies.add(cv.job_requirement.company)
            if cv.user:
                job_title = cv.job_requirement.title if cv.job_requirement else 'posisi yang dilamar'
                company_name = (
                    cv.job_requirement.company.company_name
                    if cv.job_requirement and cv.job_requirement.company
                    else 'perusahaan'
                )
                notifications.append(
                    Notification(
                        user=cv.user,
                        title="CV Anda Diterima",
                        message=f"Selamat! CV Anda untuk posisi {job_title} telah diterima oleh {company_name}.",
                        notification_type=Notification.NotificationType.APPROVAL,
                    )
                )
        if notifications:
            Notification.objects.bulk_create(notifications)

        if affected_companies:
            for comp in affected_companies:
                _invalidate_dashboard_cache(request.user, comp)
        else:
            _invalidate_dashboard_cache(request.user)

        messages.success(request, f'Berhasil menyetujui {updated} CV')
    except Exception as e:
        logger.error(f"Error in bulk_approve: {str(e)}")
        messages.error(request, 'Terjadi kesalahan saat menyetujui CV')
    return redirect('admins:list_dashboard_admins')

@login_required
@require_POST
def bulk_reject(request):
    try:
        cvs_qs = _get_filtered_cvs(request).filter(status='menunggu')
        cvs_list = list(cvs_qs)
        cv_ids = [cv.id for cv in cvs_list]
        updated = users_UploadedCV.objects.filter(id__in=cv_ids, status='menunggu').update(status='ditolak')

        notifications = []
        affected_companies = set()
        for cv in cvs_list:
            if cv.job_requirement and cv.job_requirement.company:
                affected_companies.add(cv.job_requirement.company)
            if cv.user:
                job_title = cv.job_requirement.title if cv.job_requirement else 'posisi yang dilamar'
                company_name = (
                    cv.job_requirement.company.company_name
                    if cv.job_requirement and cv.job_requirement.company
                    else 'perusahaan'
                )
                notifications.append(
                    Notification(
                        user=cv.user,
                        title="CV Anda Ditolak",
                        message=f"Sayang sekali, CV Anda untuk posisi {job_title} telah ditolak oleh {company_name}.",
                        notification_type=Notification.NotificationType.REJECTION,
                    )
                )
        if notifications:
            Notification.objects.bulk_create(notifications)

        if affected_companies:
            for comp in affected_companies:
                _invalidate_dashboard_cache(request.user, comp)
        else:
            _invalidate_dashboard_cache(request.user)

        messages.success(request, f'Berhasil menolak {updated} CV')
    except Exception as e:
        logger.error(f"Error in bulk_reject: {str(e)}")
        messages.error(request, 'Terjadi kesalahan saat menolak CV')
    return redirect('admins:list_dashboard_admins')

@login_required
@require_POST
def bulk_delete(request):
    try:
        # Only delete CVs that have been responded to (diterima or ditolak)
        cvs = _get_filtered_cvs(request).filter(status__in=['diterima', 'ditolak'])
        affected_companies = {
            cv.job_requirement.company
            for cv in cvs
            if cv.job_requirement and cv.job_requirement.company
        }
        count = cvs.count()
        cvs.delete()

        if affected_companies:
            for comp in affected_companies:
                _invalidate_dashboard_cache(request.user, comp)
        else:
            _invalidate_dashboard_cache(request.user)

        messages.success(request, f'Berhasil menghapus {count} CV yang sudah direspon')
    except Exception as e:
        logger.error(f"Error in bulk_delete: {str(e)}")
        messages.error(request, 'Terjadi kesalahan saat menghapus CV')
    return redirect('admins:list_dashboard_admins')