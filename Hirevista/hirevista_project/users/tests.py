# test_full_pipeline.py

import os
import sys
import json
import logging
from pathlib import Path

# === SETUP LINGKUNGAN DJANGO ===
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hirevista_project.settings')
import django
django.setup()

# === KONFIGURASI DAN IMPOR MODUL ===
from django.contrib.auth import get_user_model
from admins.models import JobPosting
from users.models import users_UploadedCV, UserCVAnalysis
from admins.utils.ocr_tesseract_only import extract_text
from admins.utils.nlp_full import parse_resume
from users.gen_ai_chain import CVAnalyzer

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# === Variabel Konfigurasi untuk Tes ===
USER_ID_UNTUK_TES = 1
JOB_ID_UNTUK_TES = 2 # Menggunakan Job ID sebagai titik awal konteks
CV_PATH_UNTUK_TES = project_root / 'admins' / 'utils' / 'dataset' / 'cv_belum_jadi(1).pdf'

User = get_user_model()

# === FUNGSI UTAMA UNTUK MENJALANKAN TES ===
def run_analysis_test():
    logging.info("=== MEMULAI TES ANALISIS CV DENGAN GEN AI ===")

    # === LANGKAH 1: SIMULASI PEMILIHAN USER & JOB ===
    logging.info("\n--- LANGKAH 1: Mengambil Konteks User dan Lowongan ---")
    try:
        user = User.objects.get(id=USER_ID_UNTUK_TES)
        # Ambil lowongan pekerjaan spesifik berdasarkan ID
        job = JobPosting.objects.get(id=JOB_ID_UNTUK_TES)
        logging.info(f"✅ User ditemukan: {user.email}")
        logging.info(f"✅ Lowongan dipilih untuk konteks: '{job.title}' (ID: {job.id})")
        logging.info(f"✅ Konteks perusahaan akan diambil dari: '{job.company.company_name}' (Company ID: {job.company.id})")
    except User.DoesNotExist:
        logging.error(f"❌ User dengan ID {USER_ID_UNTUK_TES} tidak ditemukan. Hentikan tes.")
        return
    except JobPosting.DoesNotExist:
        logging.error(f"❌ Lowongan dengan ID {JOB_ID_UNTUK_TES} tidak ditemukan. Hentikan tes.")
        return

    # === LANGKAH 2: SIMULASI UPLOAD CV & EKSTRAKSI TEKS (OCR) ===
    logging.info("\n--- LANGKAH 2: Ekstraksi Teks dari File CV ---")
    if not CV_PATH_UNTUK_TES.exists():
        logging.error(f"❌ File CV tidak ditemukan di: {CV_PATH_UNTUK_TES}")
        return
    
    try:
        extracted_text, engine = extract_text(str(CV_PATH_UNTUK_TES))
        if not extracted_text or not extracted_text.strip():
            logging.error("❌ OCR gagal mengekstrak teks dari CV atau hasilnya kosong.")
            return
        logging.info(f"✅ Teks berhasil diekstrak menggunakan {engine} (Panjang: {len(extracted_text)} karakter).")
    except Exception as e:
        logging.error(f"❌ Terjadi kesalahan saat proses OCR: {e}", exc_info=True)
        return
        
    # === LANGKAH 3: PARSING AWAL DAN ANALISIS GEN AI ===
    logging.info("\n--- LANGKAH 3: Menjalankan Proses Parsing Awal dan Analisis AI ---")
    try:
        initial_parsed_data = parse_resume(extracted_text)
        if 'error' in initial_parsed_data:
            logging.error(f"❌ Gagal pada tahap parsing awal: {initial_parsed_data['error']}")
            return
        logging.info("✅ Parsing awal (Regex + LLM) selesai.")
        
        # Inisialisasi CVAnalyzer dengan company_id yang didapat dari objek 'job'
        analyzer = CVAnalyzer(company_id=job.company.id)
        final_analysis = analyzer.analyze(
            raw_cv_text=extracted_text, 
            initial_parsed_data=initial_parsed_data
        )
        logging.info("✅ Analisis Gen AI untuk review dan enhancement selesai.")
    except Exception as e:
        logging.error(f"❌ Terjadi kesalahan saat proses analisis AI: {e}", exc_info=True)
        return

    # === LANGKAH 4: MENAMPILKAN HASIL ANALISIS ===
    logging.info("\n\n📊======= HASIL ANALISIS LENGKAP =======📊")
    
    logging.info("\n[+] DATA CV YANG DIKOREKSI & DISEMPURNAKAN:")
    logging.info(json.dumps(final_analysis.koreksi_dan_penyempurnaan, indent=2, ensure_ascii=False))

    logging.info("\n[+] KEKUATAN UTAMA:")
    for point in final_analysis.kekuatan_utama:
        logging.info(f"  - {point}")
        
    logging.info("\n[+] AREA PERBAIKAN:")
    for point in final_analysis.area_perbaikan:
        logging.info(f"  - {point}")
        
    logging.info("\n[+] TOP 5 REKOMENDASI POSISI:")
    if final_analysis.top_5_posisi:
        for match in final_analysis.top_5_posisi:
            logging.info(f"  - {match.posisi}: {match.kecocokan_persen}% (Alasan: {match.alasan})")
    else:
        logging.info("  - Tidak ada posisi yang cocok ditemukan.")
    
    logging.info("\n============================================")

    # === LANGKAH 5: SIMULASI PENYIMPANAN KE DATABASE ===
    logging.info("\n--- LANGKAH 5: Menyimpan Hasil ke Database ---")
    try:
        cv_upload = users_UploadedCV.objects.create(
            user=user,
            job_requirement=job, # Langsung gunakan objek 'job' yang sudah diambil
            cv_file=CV_PATH_UNTUK_TES.name,
            raw_text=extracted_text,
            status='completed'
        )
        logging.info(f"✅ Record 'users_UploadedCV' (ID: {cv_upload.id}) berhasil dibuat.")

        analysis_data_to_save = {
            "upload": cv_upload,
            "comments": "Kekuatan Utama:\n" + "\n".join(f"- {item}" for item in final_analysis.kekuatan_utama),
            "suggestions": "Area Perbaikan:\n" + "\n".join(f"- {item}" for item in final_analysis.area_perbaikan),
        }

        for i, match in enumerate(final_analysis.top_5_posisi[:5]):
            analysis_data_to_save[f'top{i+1}_position'] = match.posisi
            analysis_data_to_save[f'top{i+1}_percentage'] = match.kecocokan_persen
        
        analysis_result = UserCVAnalysis.objects.create(**analysis_data_to_save)
        
        logging.info(f"✅ Record 'UserCVAnalysis' (ID: {analysis_result.id}) berhasil dibuat dan terhubung ke Upload ID {cv_upload.id}.")
        logging.info("✅ Tes berhasil. Semua data telah disimpan ke database.")

    except Exception as e:
        logging.error(f"❌ Gagal menyimpan hasil ke database: {e}", exc_info=True)

    logging.info("\n=== TES SELESAI ===")

if __name__ == "__main__":
    run_analysis_test()