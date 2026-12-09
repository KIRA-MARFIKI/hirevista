# users/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout as auth_logout
from django.http import JsonResponse
from django import forms
import json
import logging
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.utils import timezone
from admins.models import JobPosting, Notification
# pyrefly: ignore [missing-import]
from .models import users_UploadedCV, UserCVAnalysis
# pyrefly: ignore [missing-import]
from .forms import users_CVUploadForm,FeedbackForm
from accounts.models import CustomUser, Company, Role
from admins.models import CompanyContactInfo
from users.tasks import process_cv_task
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.http import JsonResponse
import re
from datetime import date, datetime

logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Helper Utilities
# -----------------------------------------------------------------------------

def _ensure_five_positions(existing_matches, company_id):
    """Pastikan list posisi berisi tepat 5 item.

    Args:
        existing_matches: List JobMatch (Pydantic) atau list[dict]
        company_id: ID perusahaan untuk mengambil lowongan aktif lain sebagai filler

    Returns:
        List[dict] dengan keys: position, percentage sebanyak 5 item.
    """
    # Normalisasi ke list[dict]
    logger.info("[_ensure_five_positions] Mulai pemrosesan: %s match awal", len(existing_matches) if existing_matches else 0)
    normalized = []
    if existing_matches:
        for m in existing_matches:
            if not m:
                continue
            if hasattr(m, "posisi"):
                position = m.posisi
                percentage = int(getattr(m, "kecocokan_persen", 0) or 0)
            else:
                position = m.get("position") or m.get("posisi")
                percentage = int(m.get("percentage", m.get("kecocokan_persen", 0) or 0))
            if position:
                normalized.append({"position": position, "percentage": percentage})

    # Remove duplicate positions, keep highest percentage
    dedup = {}
    for item in normalized:
        pos = item["position"]
        if pos in dedup:
            if item["percentage"] > dedup[pos]["percentage"]:
                dedup[pos] = item
        else:
            dedup[pos] = item
    positions = sorted(dedup.values(), key=lambda x: x["percentage"], reverse=True)
    logger.debug("[_ensure_five_positions] Setelah dedup & sort: %s", positions)

    # Tambahkan filler dari job posting aktif jika masih kurang dari 5
    if len(positions) < 5:
        from admins.models import JobPosting  # local import to menghindari circular
        other_titles = list(
            JobPosting.objects.filter(company_id=company_id, is_active=True)
            .values_list("title", flat=True)
        )
        for title in other_titles:
            if title not in [p["position"] for p in positions]:
                logger.debug("[_ensure_five_positions] Menambah filler dari lowongan aktif: %s", title)
                positions.append({"position": title, "percentage": 0})
            if len(positions) == 5:
                break

    # Masih kurang (misal tidak ada lowongan lain) → placeholder
    while len(positions) < 5:
        placeholder = f"Posisi {len(positions)+1}"
        logger.debug("[_ensure_five_positions] Menambah placeholder: %s", placeholder)
        positions.append({"position": placeholder, "percentage": 0})

    logger.info("[_ensure_five_positions] Hasil akhir: %s", positions[:5])
    return positions[:5]

def create_validation_notification(user, job_posting, error_type, error_message):
    """
    Buat notifikasi untuk user ketika validasi gagal
    """
    if error_type == 'age':
        title = " Syarat Umur Tidak Terpenuhi"
        notification_type = Notification.NotificationType.SYSTEM
        detailed_message = f"""
        Maaf, Anda tidak dapat melamar posisi "{job_posting.title}" di {job_posting.company.company_name}.
        
        Syarat umur: {job_posting.age_requirement}
        Umur Anda: {get_user_age(user)} tahun
        
        Saran: Cari posisi lain yang sesuai dengan umur Anda atau lengkapi profil jika data belum benar.
        """
    elif error_type == 'gender':
        title = " Syarat Gender Tidak Terpenuhi"
        notification_type = Notification.NotificationType.SYSTEM
        detailed_message = f"""
        Maaf, Anda tidak dapat melamar posisi "{job_posting.title}" di {job_posting.company.company_name}.
        
        Syarat gender: {job_posting.gender}
        Gender Anda: {user.gender or 'Belum diisi'}
        
        Saran: Cari posisi lain yang sesuai atau lengkapi profil Anda di menu Settings.
        """
    elif error_type == 'profile':
        title = " Profil Belum Lengkap"
        notification_type = Notification.NotificationType.SYSTEM
        detailed_message = f"""
        Untuk melamar posisi "{job_posting.title}" di {job_posting.company.company_name}, Anda perlu melengkapi profil terlebih dahulu.
        
        Data yang belum lengkap: {error_message.split('.')[0]}
        
        Saran: Lengkapi profil Anda di menu Settings → Account Information.
        """
    else:
        title = " Syarat Lamaran Tidak Terpenuhi"
        notification_type = Notification.NotificationType.SYSTEM
        detailed_message = error_message
    
    # Buat notifikasi
    Notification.objects.create(
        user=user,
        title=title,
        message=detailed_message.strip(),
        notification_type=notification_type
    )

def get_user_age(user):
    """
    Hitung umur user berdasarkan tanggal lahir
    """
    if not user.date_of_birth:
        return None
    
    today = date.today()
    return today.year - user.date_of_birth.year - ((today.month, today.day) < (user.date_of_birth.month, user.date_of_birth.day))

def verify_age_and_gender_requirements(user, job_posting):
    """
    Verifikasi apakah user memenuhi syarat umur dan gender dari job posting
    Returns: (is_valid, error_message)
    """
    errors = []
    
    # Verifikasi Gender
    if job_posting.gender and job_posting.gender != 'Laki-laki & Perempuan':
        if not user.gender:
            errors.append("Profil Anda belum memiliki informasi jenis kelamin. Silakan lengkapi profil terlebih dahulu.")
            create_validation_notification(user, job_posting, 'profile', errors[-1])
        else:
            # Normalize gender terms for comparison
            job_gender = job_posting.gender.lower()
            user_gender = user.gender.lower()
            
            # Map variations to standard terms
            male_terms = ['laki-laki', 'laki laki', 'pria', 'cowok', 'laki']
            female_terms = ['perempuan', 'wanita', 'cewek', 'cewe']
            
            # Check if both are male or both are female regardless of term variation
            is_job_male = any(term in job_gender for term in male_terms)
            is_user_male = any(term in user_gender for term in male_terms)
            is_job_female = any(term in job_gender for term in female_terms)
            is_user_female = any(term in user_gender for term in female_terms)
            
            if (is_job_male and not is_user_male) or (is_job_female and not is_user_female):
                errors.append(f"Lowongan ini khusus untuk {job_posting.gender}, sedangkan jenis kelamin Anda tidak sesuai.")
                create_validation_notification(user, job_posting, 'gender', errors[-1])
    
    # Verifikasi Umur
    if job_posting.age_requirement and job_posting.age_requirement.strip():
        if not user.date_of_birth:
            errors.append("Profil Anda belum memiliki informasi tanggal lahir. Silakan lengkapi profil terlebih dahulu.")
            create_validation_notification(user, job_posting, 'profile', errors[-1])
        else:
            # Hitung umur user
            today = date.today()
            user_age = today.year - user.date_of_birth.year - ((today.month, today.day) < (user.date_of_birth.month, user.date_of_birth.day))
            
            # Parse age requirement (contoh: "20-30 tahun", "minimal 25 tahun", "maksimal 35 tahun")
            age_req = job_posting.age_requirement.lower().strip()
            
            # Pattern untuk range umur (20-30 tahun)
            range_pattern = r'(\d+)\s*-\s*(\d+)'
            range_match = re.search(range_pattern, age_req)
            
            # Pattern untuk minimal umur
            min_pattern = r'minimal\s+(\d+)'
            min_match = re.search(min_pattern, age_req)
            
            # Pattern untuk maksimal umur
            max_pattern = r'maksimal\s+(\d+)'
            max_match = re.search(max_pattern, age_req)
            
            if range_match:
                min_age = int(range_match.group(1))
                max_age = int(range_match.group(2))
                if not (min_age <= user_age <= max_age):
                    errors.append(f"Umur Anda ({user_age} tahun) tidak memenuhi syarat umur untuk posisi ini ({job_posting.age_requirement}).")
                    create_validation_notification(user, job_posting, 'age', errors[-1])
            elif min_match:
                min_age = int(min_match.group(1))
                if user_age < min_age:
                    errors.append(f"Umur Anda ({user_age} tahun) tidak memenuhi syarat umur minimal untuk posisi ini ({job_posting.age_requirement}).")
                    create_validation_notification(user, job_posting, 'age', errors[-1])
            elif max_match:
                max_age = int(max_match.group(1))
                if user_age > max_age:
                    errors.append(f"Umur Anda ({user_age} tahun) melebihi syarat umur maksimal untuk posisi ini ({job_posting.age_requirement}).")
                    create_validation_notification(user, job_posting, 'age', errors[-1])
            else:
                # Coba ekstrak angka tunggal - treat as minimum age
                single_age_pattern = r'^(\d+)$'
                single_match = re.search(single_age_pattern, age_req)
                if single_match:
                    min_age = int(single_match.group(1))
                    if user_age < min_age:
                        errors.append(f"Umur Anda ({user_age} tahun) tidak memenuhi syarat umur minimal untuk posisi ini ({job_posting.age_requirement}).")
                        create_validation_notification(user, job_posting, 'age', errors[-1])
    
    if errors:
        return False, " ".join(errors)
    
    return True, None

@login_required
def uploadcv(request):
    job_id = request.GET.get('job_id')
    job_obj = None
    initial_data = {}

    if job_id:
        job_obj = get_object_or_404(JobPosting, id=job_id, is_active=True)
        initial_data['job_requirement'] = job_obj
        
        # Validasi umur dan gender SEBELUM menampilkan form upload
        is_valid, error_message = verify_age_and_gender_requirements(request.user, job_obj)
        if not is_valid:
            messages.error(request, error_message)
            return redirect('users:dashboard')

    if request.method == 'POST':
        form = users_CVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            cv_upload = form.save(commit=False)
            cv_upload.user = request.user
            
            # Verifikasi ulang untuk keamanan
            if cv_upload.job_requirement:
                is_valid, error_message = verify_age_and_gender_requirements(request.user, cv_upload.job_requirement)
                if not is_valid:
                    messages.error(request, error_message)
                    return redirect('users:dashboard')
            
            # Non-JS POST fallback: hindari redirect GET ke endpoint @require_POST (HTTP 405)
            messages.info(
                request,
                'Silakan aktifkan JavaScript dan gunakan tombol Analisis pada halaman unggah CV untuk memproses CV Anda.',
            )
            target_url = reverse('users:uploadcv')
            if cv_upload.job_requirement_id:
                target_url += f'?job_id={cv_upload.job_requirement_id}'
            return redirect(target_url)
        else:
            messages.error(request, 'Form tidak valid. Pastikan semua field terisi dengan benar.')
    else:
        form = users_CVUploadForm(initial=initial_data)
        if job_obj:
            form.fields['job_requirement'].widget = forms.HiddenInput()

    context = {'form': form, 'job_obj': job_obj}
    return render(request, 'users/users_uploadcv.html', context)


@require_POST
@login_required
def process_analysis_ajax(request):
    form = users_CVUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        return JsonResponse({
            'success': False, 
            'error': 'Form tidak valid. Pastikan semua field terisi dan format file benar.', 
            'redirect_url': reverse('users:uploadcv')
        }, status=400)

    try:
        cv_upload = form.save(commit=False)
        cv_upload.user = request.user
        
        # Verifikasi syarat umur dan gender
        job_obj = cv_upload.job_requirement
        is_valid, error_message = verify_age_and_gender_requirements(request.user, job_obj)
        if not is_valid:
            return JsonResponse({
                'success': False, 
                'error': error_message, 
                'redirect_url': reverse('users:uploadcv') + f'?job_id={job_obj.id}'
            }, status=400)
        
        # Verifikasi apakah file yang diupload adalah CV sebelum menyimpan ke database
        try:
            from admins.utils.ocr_tesseract_only import extract_text
            from admins.utils.classifier.predict import Predict
            from admins.utils.nlp_full import parse_resume
            # pyrefly: ignore [missing-import]
            from .gen_ai_chain import CVAnalyzer
            
            # Extract text dari file yang diupload
            cv_file_bytes = cv_upload.cv_file.read()
            cv_upload.cv_file.seek(0)  # Reset file pointer
            
            extracted_text, engine = extract_text(cv_file_bytes)
            if not extracted_text or not extracted_text.strip():
                # Jika OCR gagal, redirect ke dashboard tanpa menyimpan
                return JsonResponse({
                    'success': False,
                    'error': 'Gagal membaca teks dari file yang Anda upload. Pastikan file dalam format yang didukung (PDF, DOC, DOCX, atau gambar).',
                    'redirect_url': reverse('users:dashboard')
                }, status=400)
            
            # Klasifikasi apakah dokumen adalah CV
            is_cv = Predict.predict(extracted_text)
            if not is_cv:
                # Jika bukan CV, redirect ke dashboard tanpa menyimpan ke database
                return JsonResponse({
                    'success': False,
                    'error': 'File yang Anda upload terdeteksi bukan CV. Silakan upload file CV yang valid.',
                    'redirect_url': reverse('users:dashboard')
                }, status=400)
            
            # Jika lolos verifikasi, simpan ke database dan lanjutkan proses analisis langsung
            cv_upload.status = 'processing'
            cv_upload.raw_text = extracted_text
            cv_upload.save()
            
            # PROSES ANALISIS LANGSUNG (SINKRON) - TIDAK MENGGUNAKAN CELERY
            logger.info(f"Memulai parsing NLP untuk CV #{cv_upload.id}")
            initial_parsed_data = parse_resume(extracted_text)
            if 'error' in initial_parsed_data:
                logger.error(f"Gagal pada tahap parsing awal untuk CVUpload ID: {cv_upload.id}: {initial_parsed_data['error']}")
                cv_upload.delete()  # Hapus dari database jika gagal
                return JsonResponse({
                    'success': False,
                    'error': f'Gagal pada tahap parsing awal: {initial_parsed_data["error"]}',
                    'redirect_url': reverse('users:dashboard')
                }, status=500)
            
            logger.info(f"Parsing awal berhasil untuk CVUpload ID: {cv_upload.id}.")
            
            # Analisis menggunakan AI (dengan fallback ke data spaCy saja)
            company_id = cv_upload.job_requirement.company.id if cv_upload.job_requirement and cv_upload.job_requirement.company else None
            if not company_id:
                logger.error(f"Lowongan/perusahaan tidak terhubung untuk CVUpload ID: {cv_upload.id}")
                cv_upload.delete()  # Hapus dari database jika gagal
                return JsonResponse({
                    'success': False,
                    'error': 'Tidak bisa melanjutkan analisis, lowongan/perusahaan tidak terhubung.',
                    'redirect_url': reverse('users:dashboard')
                }, status=500)
            
            # Coba inisialisasi dan gunakan AI, jika gagal gunakan data spaCy saja
            try:
                analyzer = CVAnalyzer(company_id=company_id)
                final_analysis = analyzer.analyze(
                    raw_cv_text=extracted_text,
                    initial_parsed_data=initial_parsed_data
                )
                
                if "error" in final_analysis.koreksi_dan_penyempurnaan:
                    raise RuntimeError(f"AI analysis error: {final_analysis.koreksi_dan_penyempurnaan.get('error', 'Unknown error')}")
                
                logger.info(f"Analisis Gen AI berhasil untuk CVUpload ID: {cv_upload.id}.")
                
                # Simpan hasil analisis – pastikan selalu ada 5 posisi
                positions = _ensure_five_positions(final_analysis.top_5_posisi, company_id)
                
                analysis_data_to_save = {
                    "comments": "Kekuatan Utama:\n" + "\n".join(f"- {item}" for item in final_analysis.kekuatan_utama),
                    "suggestions": "Area Perbaikan:\n" + "\n".join(f"- {item}" for item in final_analysis.area_perbaikan),
                }
                
                for i, pos in enumerate(positions):
                    analysis_data_to_save[f'top{i+1}_position'] = pos["position"]
                    analysis_data_to_save[f'top{i+1}_percentage'] = pos["percentage"]
                
            except (RuntimeError, Exception) as e:
                logger.warning(f"AI analysis tidak tersedia untuk CVUpload ID: {cv_upload.id}. Menggunakan data spaCy saja. Error: {e}")
                
                # Gunakan data spaCys yang sudah diparsing tanpa AI enhancement
                # Buat posisi default berdasarkan job posting perusahaan
                from admins.models import JobPosting
                company_jobs = JobPosting.objects.filter(company_id=company_id, is_active=True).values_list('title', flat=True)[:5]
                
                if not company_jobs:
                    company_jobs = ["Posisi 1", "Posisi 2", "Posisi 3", "Posisi 4", "Posisi 5"]
                
                positions = [{"position": job, "percentage": 0} for job in company_jobs]
                while len(positions) < 5:
                    positions.append({"position": f"Posisi {len(positions)+1}", "percentage": 0})
                
                analysis_data_to_save = {
                    "comments": "Kekuatan Utama:\nData CV berhasil diproses menggunakan model spaCy (tanpa AI enhancement).",
                    "suggestions": "Area Perbaikan:\nUntuk analisis yang lebih mendalam, silakan coba lagi nanti ketika layanan AI tersedia.",
                }
                
                for i, pos in enumerate(positions):
                    analysis_data_to_save[f'top{i+1}_position'] = pos["position"]
                    analysis_data_to_save[f'top{i+1}_percentage'] = pos["percentage"]

            UserCVAnalysis.objects.update_or_create(upload=cv_upload, defaults=analysis_data_to_save)
            logger.info(f"Hasil analisis berhasil disimpan untuk CVUpload ID: {cv_upload.id}.")
            
            # Update status menjadi completed karena analisis sudah selesai
            cv_upload.status = 'menunggu'
            cv_upload.save(update_fields=['status'])
            logger.info(f"Sukses memproses CV #{cv_upload.id}. Analisis AI selesai, status diubah menjadi 'menunggu'.")
            
            result_url = reverse('users:hasil_analisis_detail', kwargs={'upload_id': cv_upload.id})
            return JsonResponse({'success': True, 'redirect_url': result_url})
            
        except Exception as e:
            logger.error(f"Error saat verifikasi dan analisis CV untuk user {request.user.email}: {e}", exc_info=True)
            if 'cv_upload' in locals() and cv_upload and hasattr(cv_upload, 'id') and cv_upload.id:
                cv_upload.delete()  # Hapus dari database jika gagal
            return JsonResponse({
                'success': False,
                'error': 'Terjadi kesalahan saat memverifikasi dan menganalisis file CV. Silakan coba lagi.',
                'redirect_url': reverse('users:dashboard')
            }, status=500)

    except Exception as e:
        logger.error(f"Kesalahan pada proses unggah CV untuk user {request.user.email}: {e}", exc_info=True)
        dashboard_url = reverse('users:dashboard')
        return JsonResponse({'success': False, 'error': 'Terjadi kesalahan sistem saat mengunggah CV. Silakan coba lagi.', 'redirect_url': dashboard_url})

@login_required
def hasil_analisis(request):
    """
    Menampilkan daftar semua hasil analisis CV user
    """
    analyses = UserCVAnalysis.objects.filter(
        upload__user=request.user
    ).select_related(
        'upload__job_requirement__company'
    ).order_by('-upload__uploaded_at')
    
    context = {
        'analyses': analyses,
    }
    return render(request, 'users/hasil_analisis_users.html', context)

@login_required
def hasil_analisis_detail(request, upload_id):
    """Detail hasil analisis CV"""
    cv_upload = get_object_or_404(users_UploadedCV, id=upload_id, user=request.user)
    
    try:
        analysis = UserCVAnalysis.objects.get(upload=cv_upload)
    except UserCVAnalysis.DoesNotExist:
        analysis = None
    
    # Get company contact info if available
    company_contact = None
    if cv_upload.job_requirement and cv_upload.job_requirement.company:
        try:
            company_contact = CompanyContactInfo.objects.get(company=cv_upload.job_requirement.company)
        except CompanyContactInfo.DoesNotExist:
            company_contact = None
    
    # Prepare data for template hasil_analisis_users.html
    best_position = None
    alternative_positions = []
    comments = []
    suggestions = []
    company_informations = []
    
    if analysis:
        # Prepare position data
        positions = []
        for i in range(1, 6):  # top1 to top5
            pos_field = f'top{i}_position'
            pct_field = f'top{i}_percentage'
            
            if hasattr(analysis, pos_field) and getattr(analysis, pos_field):
                position_data = {
                    'posisi': getattr(analysis, pos_field),
                    'percentage': getattr(analysis, pct_field, 0)
                }
                positions.append(position_data)
        
        if positions:
            # Sort positions by percentage in descending order to get the actual best position
            positions.sort(key=lambda x: x['percentage'], reverse=True)
            best_position = positions[0]  # First position after sorting is the best
            alternative_positions = positions[1:]  # Rest are alternatives
        
        # Prepare comments (kekuatan utama)
        if analysis.comments:
            # Split comments by lines and clean up
            comment_lines = analysis.comments.split('\n')
            for line in comment_lines:
                line = line.strip()
                if line and not line.startswith('Kekuatan Utama:'):
                    # Remove bullet points and clean
                    clean_line = line.lstrip('- ').strip()
                    if clean_line:
                        comments.append(clean_line)
        
        # Prepare suggestions (area perbaikan)
        if analysis.suggestions:
            # Split suggestions by lines and clean up
            suggestion_lines = analysis.suggestions.split('\n')
            for line in suggestion_lines:
                line = line.strip()
                if line and not line.startswith('Area Perbaikan:'):
                    # Remove bullet points and clean
                    clean_line = line.lstrip('- ').strip()
                    if clean_line:
                        suggestions.append(clean_line)
    
    # Prepare company information using actual CompanyContactInfo fields
    company_email = None
    if cv_upload.job_requirement and cv_upload.job_requirement.company:
        company_email = (
            CustomUser.objects.filter(
                company=cv_upload.job_requirement.company,
                role=Role.COMPANY_ADMIN,
            )
            .values_list('email', flat=True)
            .first()
        )

    if company_contact:
        if company_contact.website_url:
            company_informations.append(f"Website: {company_contact.website_url}")
        if company_email:
            company_informations.append(f"Email: {company_email}")
        if company_contact.contact_phone:
            company_informations.append(f"Telepon: {company_contact.contact_phone}")
        if company_contact.whatsapp_number:
            company_informations.append(f"WhatsApp: {company_contact.whatsapp_number}")
    
    if cv_upload.job_requirement and cv_upload.job_requirement.company:
        company_informations.append(f"Perusahaan: {cv_upload.job_requirement.company.company_name}")
        if cv_upload.job_requirement.company.description:
            company_informations.append(f"Deskripsi: {cv_upload.job_requirement.company.description}")
    
    context = {
        'cv_upload': cv_upload,
        'analysis': analysis,
        'company_contact': company_contact,
        'company_email': company_email,
        'best_position': best_position,
        'alternative_positions': alternative_positions,
        'comments': comments,
        'suggestions': suggestions,
        'company_informations': company_informations,
        'user': request.user,
    }
    return render(request, 'users/hasil_analisis_users.html', context)

@login_required
def check_analysis_status(request, upload_id):
    """AJAX endpoint untuk mengecek status analisis"""
    cv_upload = get_object_or_404(users_UploadedCV, id=upload_id, user=request.user)
    
    return JsonResponse({
        'status': cv_upload.status,
        'has_analysis': UserCVAnalysis.objects.filter(upload=cv_upload).exists()
    })

@login_required
def validate_general_profile(request):
    """
    API endpoint untuk validasi profil user sebelum upload CV umum
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    user = request.user
    errors = []
    
    # Cek kelengkapan profil
    if not user.gender:
        errors.append("Profil Anda belum memiliki informasi jenis kelamin.")
    
    if not user.date_of_birth:
        errors.append("Profil Anda belum memiliki informasi tanggal lahir.")
    
    if errors:
        message = "Silakan lengkapi profil terlebih dahulu: " + " ".join(errors)
        return JsonResponse({
            'valid': False,
            'message': message
        })
    
    return JsonResponse({
        'valid': True,
        'message': 'Profil lengkap, silakan lanjutkan upload CV'
    })

@login_required
def api_validate_job(request, job_id):
    """
    API endpoint untuk validasi umur dan gender untuk job tertentu
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        job = get_object_or_404(JobPosting, id=job_id, is_active=True)
        
        # Validasi syarat umur dan gender
        is_valid, error_message = verify_age_and_gender_requirements(request.user, job)
        
        if is_valid:
            return JsonResponse({
                'valid': True,
                'message': 'Anda memenuhi semua syarat untuk posisi ini',
                'redirect_url': reverse('users:uploadcv') + f'?job_id={job_id}'
            })
        else:
            return JsonResponse({
                'valid': False,
                'message': error_message
            })
    
    except Exception as e:
        logger.error(f"Error in api_validate_job: {str(e)}")
        return JsonResponse({
            'valid': False,
            'message': 'Terjadi kesalahan saat validasi'
        }, status=500)

def dashboard(request):
    """Dashboard untuk menampilkan job postings yang aktif - dapat diakses tanpa login"""
    job_postings = JobPosting.objects.filter(is_active=True).order_by('-created_at')
    
    # Jika user sudah login, ambil history untuk modal
    user_history = None
    if request.user.is_authenticated:
        user_history = UserCVAnalysis.objects.filter(
            upload__user=request.user
        ).select_related('upload__job_requirement__company').order_by('-upload__uploaded_at')[:10]
    
    context = {
        'jobs': job_postings,
        'user_history': user_history,
    }
    return render(request, 'users/dashboard_users.html', context)

@login_required
def dashboard_authenticated(request):
    """Dashboard khusus untuk user yang sudah login (jika diperlukan fitur khusus)"""
    # Get user's CV analysis history
    cv_analyses = users_UploadedCV.objects.filter(user=request.user).order_by('-uploaded_at')
    
    return render(request, 'users/dashboard_users.html', {
        'cv_analyses': cv_analyses,
        'jobs': JobPosting.objects.filter(is_active=True).order_by('-created_at')[:6]  # Tambahkan jobs untuk template
    })

@login_required
def uploadcv_page(request, job_id=None):
    """Halaman upload CV"""
    job_obj = None
    if job_id:
        job_obj = get_object_or_404(JobPosting, id=job_id, is_active=True)
    
    form = users_CVUploadForm()
    if job_obj:
        form.fields['job_requirement'].initial = job_obj
        form.fields['job_requirement'].widget = forms.HiddenInput()
    
    context = {
        'form': form,
        'job_obj': job_obj,
    }
    return render(request, 'users/users_uploadcv.html', context)

def logout_view(request):
    """Logout user"""
    auth_logout(request)
    messages.success(request, 'Anda telah berhasil logout.')
    return redirect('accounts:login')

@login_required
@require_POST
def submit_feedback(request):
    """Submit user feedback"""
    form = FeedbackForm(request.POST)
    if form.is_valid():
        feedback = form.save(commit=False)
        feedback.user = request.user
        feedback.save()
        messages.success(request, 'Terima kasih atas feedback Anda!')
        return JsonResponse({'success': True})
    else:
        return JsonResponse({'success': False, 'errors': form.errors})

@login_required
def change_password(request):
    """Change user password (supports AJAX JSON responses and standard redirects)."""
    is_ajax = (
        request.headers.get('x-requested-with') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('accept', '')
    )

    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Important!
            success_msg = 'Password Anda berhasil diubah!'
            if is_ajax:
                return JsonResponse({'success': True, 'message': success_msg})
            messages.success(request, success_msg)
            return redirect('users:dashboard')
        else:
            first_error = 'Silakan perbaiki kesalahan pada form password.'
            for field_errors in form.errors.values():
                if field_errors:
                    first_error = str(field_errors[0])
                    break
            if is_ajax:
                return JsonResponse(
                    {
                        'success': False,
                        'message': first_error,
                        'error': first_error,
                        'errors': form.errors.get_json_data(),
                    },
                    status=400,
                )
            messages.error(request, first_error)
            return redirect('users:dashboard')

    if is_ajax:
        return JsonResponse(
            {'success': False, 'message': 'Method not allowed', 'error': 'Method not allowed'},
            status=405,
        )
    return redirect('users:dashboard')

@login_required
@require_POST
def mark_notification_read(request):
    """Mark a single notification as read"""
    try:
        notification_id = request.POST.get('notification_id')
        if not notification_id:
            return JsonResponse({
                'success': False,
                'error': 'ID notifikasi tidak ditemukan'
            }, status=400)
            
        notification = get_object_or_404(Notification, id=notification_id, user=request.user)
        notification.is_read = True
        notification.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Notifikasi berhasil ditandai sebagai sudah dibaca'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
@require_POST  
def mark_all_notifications_read(request):
    """Mark all notifications as read for the current user"""
    try:
        updated_count = Notification.objects.filter(
            user=request.user, 
            is_read=False
        ).update(is_read=True)
        
        return JsonResponse({
            'success': True,
            'message': f'{updated_count} notifikasi berhasil ditandai sebagai sudah dibaca'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
def api_jobs_list(request):
    """
    API endpoint untuk mendapatkan daftar job postings yang aktif
    Digunakan untuk modal job selection di frontend
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        # Ambil semua job posting yang aktif
        jobs = JobPosting.objects.filter(is_active=True).select_related('company').order_by('-created_at')
        
        # Serialize data untuk JSON response
        jobs_data = []
        for job in jobs:
            salary_range = (
                f"Rp {job.salary:,} / {job.get_salary_type_display()}"
                if job.salary is not None
                else "Negosiasi"
            )
            company_logo_attr = getattr(job.company, 'logo', None)
            company_logo_url = company_logo_attr.url if company_logo_attr else None
            jobs_data.append({
                'id': job.id,
                'title': job.title,
                'company': job.company.company_name,
                'company_name': job.company.company_name,
                'location': job.location,
                'description': job.description[:200] + '...' if len(job.description) > 200 else job.description,
                'experience_level': job.get_experience_level_display(),
                'job_type': job.get_job_type_display(),
                'gender': job.gender,
                'gender_requirement': job.gender,
                'age_requirement': job.age_requirement,
                'salary': job.salary,
                'salary_range': salary_range,
                'created_at': job.created_at.strftime('%d %B %Y'),
                'company_logo': company_logo_url,
            })
        
        return JsonResponse({
            'success': True,
            'jobs': jobs_data
        })
    
    except Exception as e:
        logger.error(f"Error in api_jobs_list: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': 'Terjadi kesalahan saat mengambil data lowongan'
        }, status=500)