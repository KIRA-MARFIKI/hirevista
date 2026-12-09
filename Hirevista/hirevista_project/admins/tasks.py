# admins/tasks.py
import logging
from celery import shared_task
from django.db import transaction
import os
from django.core.files.storage import default_storage
from .models import CVUpload, ParsedResume, ResumeEntry
from .utils.ocr_tesseract_only import extract_text
from .utils.nlp_full import parse_resume
from .utils.classifier import predict

logger = logging.getLogger(__name__)
def save_parsing_result(upload_instance, extracted_text, parsed_data):
    """Fungsi helper untuk menyimpan hasil parsing ke database."""
    entry_categories = [
        'education', 'experience', 'certificate', 'organization', 'skill', 'other_information'
    ]
    resume_data = parsed_data.copy()
    entries_to_create = {cat: resume_data.pop(cat, []) for cat in entry_categories}

    parsed_resume, created = ParsedResume.objects.update_or_create(
        upload=upload_instance,
        defaults={
            'role': upload_instance.role or ParsedResume.ProcessingRole.ADMIN,
            'full_name': resume_data.get('full_name', 'Nama tidak terdeteksi'),
            'address': resume_data.get('address', 'Alamat tidak terdeteksi'),
            'linkedin': resume_data.get('linkedin', None) or None,
            'emails': resume_data.get('email', []),
            'phones': resume_data.get('phone', []),
            'extracted_text': extracted_text,
            'raw_parsed_data': parsed_data,
        },
    )

    if not created:
        ResumeEntry.objects.filter(resume=parsed_resume).delete()

    entry_objects = [
        ResumeEntry(resume=parsed_resume, category=cat, content=str(item))
        for cat, items in entries_to_create.items() for item in items if item
    ]
    if entry_objects:
        ResumeEntry.objects.bulk_create(entry_objects)
    
    logger.info(f"Data CV #{upload_instance.id} disimpan ke ParsedResume #{parsed_resume.id}")

@shared_task
def process_cv_task(upload_id):
    """Task Celery untuk memproses CV di latar belakang."""
    logger.info(f"DEBUG: Menerima task untuk CVUpload ID: {upload_id}")
    upload_instance = None
    try:
        upload_instance = CVUpload.objects.get(pk=upload_id)
        upload_instance.status = CVUpload.Status.PROCESSING
        upload_instance.save(update_fields=['status'])
        logger.info(f"DEBUG: Status CV #{upload_id} diubah menjadi PROCESSING.")

        file_content = None
        with default_storage.open(upload_instance.file.name, 'rb') as f:
            file_content = f.read()
        
        if not file_content:
            raise ValueError("Konten file CV kosong atau tidak dapat dibaca.")
        
        logger.info(f"DEBUG: Memulai OCR untuk file (dalam memori) CV #{upload_id}")
        # 1. OCR - Panggil extract_text dengan content bytes
        extracted_text, _ = extract_text(file_content) 
        if not extracted_text or not extracted_text.strip():
            raise ValueError("Teks tidak dapat diekstrak dari file (OCR kosong atau kualitas rendah).")
        logger.info(f"DEBUG: OCR berhasil untuk CV #{upload_id}. Teks awal: {extracted_text[:100]}...")

        # 2. Classifier
        logger.info(f"DEBUG: Memulai klasifikasi CV untuk CV #{upload_id}")
        if not predict.Predict.predict(extracted_text):
            upload_instance.status = CVUpload.Status.REJECTED
            logger.warning(f"DEBUG: CV #{upload_id} ditolak - bukan CV.")
            return
        logger.info(f"DEBUG: Klasifikasi berhasil untuk CV #{upload_id}")

        # 3. NLP Parser
        logger.info(f"DEBUG: Memulai parsing NLP untuk CV #{upload_id}")
        parsed_data = parse_resume(extracted_text)
        if 'error' in parsed_data:
            raise ValueError(f"Gagal parsing NLP: {parsed_data['error']}")
        logger.info(f"DEBUG: Parsing NLP berhasil untuk CV #{upload_id}.")
        
        with transaction.atomic():
            save_parsing_result(upload_instance, extracted_text, parsed_data)
        
        upload_instance.status = CVUpload.Status.COMPLETED
        logger.info(f"DEBUG: Sukses memproses CV #{upload_id}. Status COMPLETED.")

    except CVUpload.DoesNotExist: 
        logger.error(f"ERROR: CVUpload dengan ID {upload_id} tidak ditemukan.") 
    except Exception as e: 
        logger.exception(f"DEBUG: Gagal memproses CV #{upload_id}: {e}")
        if upload_instance:
            upload_instance.status = CVUpload.Status.FAILED 
    finally:
        if upload_instance:
            upload_instance.save(update_fields=['status'])
            logger.info(f"DEBUG: Final save status CV #{upload_id}: {upload_instance.status}.")