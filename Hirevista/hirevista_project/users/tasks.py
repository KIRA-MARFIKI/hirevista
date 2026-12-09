# users/tasks.py
import logging
import time
from celery import shared_task
from .models import users_UploadedCV, UserCVAnalysis
from admins.models import ParsedResume, CVUpload
from admins.utils.ocr_tesseract_only import extract_text
from admins.utils.classifier.predict import Predict
from admins.utils.nlp_full import parse_resume
from .gen_ai_chain import CVAnalyzer

logger = logging.getLogger(__name__)

@shared_task
def process_cv_task(upload_id: int, source_model: str = 'users_uploaded_cv'):
    """
    Process CV upload for a specific source table without cross-table ID fallback.
    
    ALUR PROSES:
    1. OCR - Extract text from PDF/Image
    2. ML Classification - Verify document is CV
    3. NLP Processing - Parse CV data
    4. Gen AI Chain - Analyze and generate insights
    
    Args:
        upload_id: ID of the users_UploadedCV or CVUpload instance
        source_model: Explicit table selector ('users_uploaded_cv' or 'cv_upload')
    """
    start_time = time.time()
    logger.info(f" MEMULAI PROSES ANALISIS CV - ID: {upload_id} (source={source_model})")
    
    try:
        if source_model == 'cv_upload':
            try:
                cv_upload = CVUpload.objects.get(id=upload_id)
                is_admin_upload = True
                role = cv_upload.role or CVUpload.ProcessingRole.ADMIN
                logger.info(f" CV Admin ditemukan - ID: {upload_id}, Role: {role}")
            except CVUpload.DoesNotExist:
                logger.error(f" CVUpload dengan ID {upload_id} tidak ditemukan di database")
                return
        elif source_model == 'users_uploaded_cv':
            try:
                cv_upload = users_UploadedCV.objects.get(id=upload_id)
                is_admin_upload = False
                role = CVUpload.ProcessingRole.USER
                user_label = (cv_upload.user.email or cv_upload.user.full_name) if cv_upload.user else 'Unknown'
                logger.info(f" CV Pengguna ditemukan - ID: {upload_id}, User: {user_label}")
            except users_UploadedCV.DoesNotExist:
                logger.error(f" users_UploadedCV dengan ID {upload_id} tidak ditemukan di database")
                return
        else:
            logger.error(f" source_model tidak valid: {source_model}")
            return

        # Update status to processing
        cv_upload.status = 'processing' if not is_admin_upload else CVUpload.Status.PROCESSING
        cv_upload.save(update_fields=['status'])
        logger.info(f" Status diubah ke 'processing' untuk CV ID: {upload_id}")

        try:
            cv_file_obj = cv_upload.file if is_admin_upload else cv_upload.cv_file
            if not cv_file_obj:
                raise ValueError("Objek File CV tidak valid atau kosong.")
            cv_file_bytes = cv_file_obj.read()
            file_size = len(cv_file_bytes)
            logger.info(f" File CV berhasil dibaca - Size: {file_size} bytes, Path: {cv_file_obj.name}")
        except FileNotFoundError:
            logger.error(f" File CV tidak ditemukan di penyimpanan untuk ID {upload_id}")
            cv_upload.status = 'failed' if is_admin_upload else 'ditolak'
            cv_upload.save(update_fields=['status'])
            return
        except Exception as e:
            logger.error(f" Gagal membaca file CV untuk ID {upload_id}: {e}", exc_info=True)
            cv_upload.status = 'failed' if is_admin_upload else 'ditolak'
            cv_upload.save(update_fields=['status'])
            return

        # ========== STEP 1: OCR PROCESSING ==========
        logger.info(f" STEP 1: MEMULAI OCR PROCESSING - CV ID: {upload_id}")
        ocr_start_time = time.time()
        
        extracted_text, engine = extract_text(cv_file_bytes)
        ocr_duration = time.time() - ocr_start_time
        
        if not extracted_text or not extracted_text.strip():
            logger.error(f" OCR gagal atau hasilnya kosong untuk CV ID: {upload_id} (Duration: {ocr_duration:.2f}s)")
            cv_upload.status = 'failed' if is_admin_upload else 'ditolak'
            cv_upload.save(update_fields=['status'])
            return

        text_length = len(extracted_text)
        word_count = len(extracted_text.split())
        logger.info(f" OCR BERHASIL - CV ID: {upload_id}")
        logger.info(f"   Engine: {engine}")
        logger.info(f"   Duration: {ocr_duration:.2f}s")
        logger.info(f"   Text Length: {text_length} chars")
        logger.info(f"   Word Count: {word_count} words")

        # Simpan teks hasil ekstraksi (hanya untuk user upload)
        if not is_admin_upload:
            cv_upload.raw_text = extracted_text
            cv_upload.save(update_fields=['raw_text'])

        # ========== STEP 2: ML CLASSIFICATION ==========
        logger.info(f" STEP 2: MEMULAI ML CLASSIFICATION - CV ID: {upload_id}")
        ml_start_time = time.time()
        
        is_cv = Predict.predict(extracted_text)
        ml_duration = time.time() - ml_start_time
        
        logger.info(f" ML CLASSIFICATION HASIL - CV ID: {upload_id}")
        logger.info(f"   Duration: {ml_duration:.2f}s")
        logger.info(f"   Is CV: {is_cv}")
        
        if not is_cv:
            cv_upload.status = CVUpload.Status.REJECTED if is_admin_upload else 'ditolak'
            cv_upload.save(update_fields=['status'])
            logger.warning(f" DOKUMEN DITOLAK - Bukan CV (ID: {upload_id})")
            logger.info(f" Total Process Duration: {time.time() - start_time:.2f}s")
            return
        
        logger.info(f" ML CLASSIFICATION BERHASIL - Dokumen terverifikasi sebagai CV (ID: {upload_id})")

        # ========== STEP 3: NLP PROCESSING ==========
        logger.info(f" STEP 3: MEMULAI NLP PROCESSING - CV ID: {upload_id}")
        nlp_start_time = time.time()
        
        parsed_data = parse_resume(extracted_text)
        nlp_duration = time.time() - nlp_start_time
        
        if 'error' in parsed_data:
            logger.error(f" NLP PARSING GAGAL - CV ID {upload_id}: {parsed_data['error']} (Duration: {nlp_duration:.2f}s)")
            cv_upload.status = 'failed' if is_admin_upload else 'ditolak'
            cv_upload.save(update_fields=['status'])
            return

        # Log parsed data statistics
        logger.info(f" NLP PROCESSING BERHASIL - CV ID: {upload_id}")
        logger.info(f"   Duration: {nlp_duration:.2f}s")
        logger.info(f"   Name: {parsed_data.get('full_name', parsed_data.get('name', 'N/A'))}")
        logger.info(f"   Emails: {len(parsed_data.get('email', parsed_data.get('emails', [])))} found")
        logger.info(f"   Phones: {len(parsed_data.get('phone', parsed_data.get('phones', [])))} found")
        logger.info(f"   Skills: {len(parsed_data.get('skill', parsed_data.get('skills', [])))} found")
        logger.info(f"   Experience: {len(parsed_data.get('experience', []))} entries")
        logger.info(f"   Education: {len(parsed_data.get('education', []))} entries")

        # 4. Simpan hasil parsing ke ParsedResume (hanya untuk admin uploads)
        try:
            if is_admin_upload:
                from admins.models import ResumeEntry
                parsed_resume, created = ParsedResume.objects.update_or_create(
                    upload=cv_upload,
                    defaults={
                        'role': role,
                        'extracted_text': extracted_text,
                        'raw_parsed_data': parsed_data,
                        'full_name': parsed_data.get('full_name', parsed_data.get('name', '')),
                        'emails': parsed_data.get('email', parsed_data.get('emails', [])),
                        'phones': parsed_data.get('phone', parsed_data.get('phones', [])),
                        'address': parsed_data.get('address', ''),
                        'linkedin': parsed_data.get('linkedin', ''),
                    }
                )
                
                # Hapus entry lama jika update untuk menghindari duplikasi
                if not created:
                    ResumeEntry.objects.filter(resume=parsed_resume).delete()
                    
                entry_categories = [
                    'education', 'experience', 'certificate', 'organization', 'skill', 'other_information'
                ]
                entry_objects = []
                for cat in entry_categories:
                    items = parsed_data.get(cat, [])
                    if isinstance(items, list):
                        for item in items:
                            if item:
                                entry_objects.append(ResumeEntry(resume=parsed_resume, category=cat, content=str(item)))
                if entry_objects:
                    ResumeEntry.objects.bulk_create(entry_objects)
                    
                logger.info(f" Data CV #{upload_id} disimpan ke ParsedResume #{parsed_resume.id}")
            
            # 5. Analisis dengan AI (hanya untuk user uploads)
            else:
                logger.info(f" Memulai analisis AI untuk CV ID: {upload_id}")
                company_id = cv_upload.job_requirement.company.id if cv_upload.job_requirement and cv_upload.job_requirement.company else None
                analyzer = CVAnalyzer(company_id=company_id)
                ai_analysis = analyzer.analyze(
                    raw_cv_text=extracted_text,
                    initial_parsed_data=parsed_data
                )
                
                # Simpan hasil analisis AI
                if ai_analysis:
                    from users.views import _ensure_five_positions
                    
                    positions_list = ai_analysis.top_5_posisi
                    positions = _ensure_five_positions(positions_list, company_id)
                    
                    comments_text = "Kekuatan Utama:\n" + "\n".join(f"- {item}" for item in ai_analysis.kekuatan_utama) if ai_analysis.kekuatan_utama else ""
                    suggestions_text = "Area Perbaikan:\n" + "\n".join(f"- {item}" for item in ai_analysis.area_perbaikan) if ai_analysis.area_perbaikan else ""
                    
                    UserCVAnalysis.objects.update_or_create(
                        upload=cv_upload,
                        defaults={
                            'top1_position': positions[0]['position'],
                            'top1_percentage': positions[0]['percentage'],
                            'top2_position': positions[1]['position'],
                            'top2_percentage': positions[1]['percentage'],
                            'top3_position': positions[2]['position'],
                            'top3_percentage': positions[2]['percentage'],
                            'top4_position': positions[3]['position'],
                            'top4_percentage': positions[3]['percentage'],
                            'top5_position': positions[4]['position'],
                            'top5_percentage': positions[4]['percentage'],
                            'comments': comments_text,
                            'suggestions': suggestions_text
                        }
                    )
            
            # Update status upload
            cv_upload.status = CVUpload.Status.COMPLETED if is_admin_upload else 'menunggu'
            cv_upload.save(update_fields=['status'])
            logger.info(f" Proses selesai untuk CV ID: {upload_id}")
            
        except Exception as e:
            logger.error(f" Gagal menyimpan hasil parsing/analisis untuk CV ID {upload_id}: {e}", exc_info=True)
            cv_upload.status = 'failed' if is_admin_upload else 'ditolak'
            cv_upload.save(update_fields=['status'])
            
    except Exception as e:
        logger.error(f" Error tidak terduga saat memproses CV ID {upload_id}: {e}", exc_info=True)
        try:
            cv_upload.status = 'failed' if is_admin_upload else 'ditolak'
            cv_upload.save(update_fields=['status'])
        except:
            pass