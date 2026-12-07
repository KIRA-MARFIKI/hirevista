# Informasi Penting Proyek HireVista

Dokumen ini berisi inventaris komponen inti proyek HireVista yang **wajib dipertahankan** untuk operasional, pengembangan, dan deployment produksi. Seluruh path relatif di bawah mengacu pada root proyek `Hirevista\hirevista_project\` kecuali jika ditulis dengan awalan `Hirevista\` atau `Uploading Project\`.

---

## 1. Arsitektur & Stack Inti

| Komponen | Spesifikasi / Path | Keterangan Teknis |
|---|---|---|
| **Framework Web** | Django `6.0.6` (`manage.py`, `hirevista_project\settings.py`) | Menggunakan DRF (`rest_framework`), `django-allauth` (Google & LinkedIn OAuth2), `django-crispy-forms` + `crispy-bootstrap5`, `django-cors-headers`, `django-filter`, `widget_tweaks`, dan `django-browser-reload`. |
| **Python & Environment Standar** | Python `3.14.6` di `hirevista_project\env\` (`env\Scripts\python.exe`) | Virtual environment aktif yang meminjam site-packages global Python 3.14 (`include-system-site-packages = true` di `env\pyvenv.cfg`) ditambah 23 paket lokal. Wajib menjadi interpreter standar proyek. |
| **Frontend Styling** | Tailwind CSS `4.1.8`, PostCSS `8.5.3`, Autoprefixer `10.4.21` (`package.json`, `theme\static_src\package.json`) | Aset terkompilasi disimpan di `theme\static\` dan dikumpulkan ke `staticfiles\` via `collectstatic`. |
| **Database Utama** | PostgreSQL via `DATABASE_URL` + `dj-database-url` + `psycopg2` `2.9.12` | Dikonfigurasi di `hirevista_project\settings.py:77-83` dengan `conn_max_age=600` dan `ssl_require=True`. Tidak ada fallback SQLite. |
| **Task Queue & Cache** | Celery `5.6.3` (`hirevista_project\celery_app.py`), `django-celery-results` `2.6.0`, `django-celery-beat` `2.9.0` | Broker default `memory://` jika `CELERY_BROKER_URL` tidak diset (`settings.py:169`); result backend memakai `'django-db'` (`settings.py:170`). Cache memakai `RedisCache` jika `REDIS_URL` diset, atau `LocMemCache` (`settings.py:180-193`). |
| **Storage Media & Statis** | `FileSystemStorage` bawaan Django (`MEDIA_ROOT = BASE_DIR / 'media'`, `STATIC_ROOT = BASE_DIR / 'staticfiles'`) | Dikonfigurasi di `settings.py:144-157`. Tidak menggunakan object storage eksternal (`DEFAULT_FILE_STORAGE` / `STORAGES` tidak didefinisikan). File upload CV disimpan ke `media\cvs\` dan `media\resumes\`. |
| **OCR Eksternal** | Tesseract (`pytesseract`) + Poppler (`pdf2image`) + OpenCV (`cv2`) | Diatur di `admins\utils\ocr_tesseract_only.py` (`TESSERACT_LANGUAGES = 'eng+ind'`, path Poppler Windows di L58). |

---

## 2. Aplikasi Django Aktif & Struktur Inti

Terdaftar di `INSTALLED_APPS` (`hirevista_project\settings.py:38, 54-56`):

| App | Path | Fungsi Utama | Model Database (`models.py`) | File Migrasi |
|---|---|---|---|---|
| **accounts** | `accounts\` | Autentikasi kustom, manajemen perusahaan, dan profil pengguna/admin. | `UserManager`, `Company`, `Role`, `Gender`, `CustomUser` (`AUTH_USER_MODEL = 'accounts.CustomUser'`) | 5 migrasi (`0001`–`0005`) |
| **admins** | `admins\` | Portal admin HR: lowongan kerja, unggahan CV pelamar, hasil parsing terstruktur, notifikasi, kontak perusahaan, feedback. | `JobPosting`, `CVUpload` (`FileField`), `ParsedResume` (`JSONField`), `ResumeEntry`, `Notification`, `CompanyContactInfo`, `Feedback` | 12 migrasi (`0001`–`0012`) |
| **users** | `users\` | Portal kandidat: unggah CV untuk analisis AI & pencocokan posisi terhadap `JobPosting`, skor kecocokan, feedback. | `users_UploadedCV` (`FileField`), `UserCVAnalysis` (`JSONField`), `UserFeedback` | 7 migrasi (`0001`–`0007`) |
| **theme** | `theme\` | Aplikasi tema Tailwind CSS (`ThemeConfig`), template base dan aset sumber/statis frontend. | Tidak ada | Tidak ada folder `migrations\` |

**File inti proyek lainnya:**
- `hirevista_project\urls.py`, `wsgi.py`, `asgi.py`, `settings.py`, `celery_app.py`: konfigurasi routing, server WSGI/ASGI, settings, dan Celery.
- `manage.py`: entrypoint CLI Django.
- `requirements.txt`: daftar dependensi Python (perlu dirapikan nanti, lihat `informasi_ngk_penting.md`).
- `docs\erd\` & `docs\.flowchart\`: dokumentasi arsitektur ERD dan alur sistem.

---

## 3. Pipeline AI & Model Produksi

Jalur eksekusi runtime dipanggil oleh `admins\tasks.py`, `admins\views.py`, `users\tasks.py`, dan `users\views.py`:

```text
Unggahan CV (PDF/DOCX/Image)
  │
  ▼ [1] OCR
admins\utils\ocr_tesseract_only.py (extract_text)
  │
  ▼ [2] Klasifikasi CV vs Non-CV (Scikit-Learn + Joblib)
admins\utils\classifier\predict.py (Predict)
  ├── Model wajib : admins\utils\classifier\model.pkl (165,8 KB)
  └── Vectorizer  : admins\utils\classifier\vectorizer.pkl (428,8 KB)
  │
  ▼ [3] Ekstraksi Entitas & Parsing CV (spaCy NER + Regex + Groq LLM fallback)
admins\utils\nlp_full.py (parse_resume) & admins\utils\extractors.py (CVExtractor)
  └── Model wajib : service\models\output_model\model-best\ (~2,39 GB; spaCy >=3.8.7,<3.9.0)
  │
  ▼ [4] Analisis & Pencocokan Posisi (LangChain)
users\gen_ai_chain.py (CVAnalyzer -> Gemini / Groq / HuggingFace Inference)
```

**Catatan teknis jalur model:**
- `admins\utils\nlp_full.py:60` mengunci `MODEL_PATH` ke `service\models\output_model\model-best`.
- `admins\utils\extractors.py:48` membaca `SPACY_MODEL_PATH` dengan default `service/models/output_model/model-best`.
- Hanya `service\models\output_model\model-best\` beserta `admins\utils\classifier\model.pkl` dan `vectorizer.pkl` yang **wajib ada** agar pipeline runtime berjalan penuh.

---

## 4. Konfigurasi Environment Wajib (`.env`)

File aktif berada di `hirevista_project\.env` (diload oleh `settings.py:12` dan skrip HF). Berikut daftar **nama key** yang dibaca langsung oleh sistem produksi dan skrip deployment (seluruh nilai disensor):

| Nama Key `.env` | Dibaca Oleh | Fungsi |
|---|---|---|
| `SECRET_KEY` | `settings.py:17` | Kunci kriptografi Django. |
| `DEBUG` | `settings.py:20` | Mode debug Django (`True`/`False`). |
| `ALLOWED_HOSTS` | `settings.py:22` | Daftar host yang diizinkan (dipisah koma). |
| `DATABASE_URL` | `settings.py:79` | Connection string PostgreSQL utama (`dj_database_url`). |
| `GEMINI_API_KEY` | `settings.py:206`, `nlp_full.py:520`, `gen_ai_chain.py:41-50` | Kunci API Google Gemini untuk analisis/LLM. |
| `GROQ_API_KEY` | `nlp_full.py:499`, `gen_ai_chain.py:101-108` | Kunci API Groq LLM untuk parsing CV dan fallback analisis. |
| `HUGGINGFACE_API_KEY` | `gen_ai_chain.py:134-140`, `upload_model_hf.py:20`, `download_model_hf.py:20` | Token akses Hugging Face (Inference API & upload/download model private). |
| `HF_REPO_ID` | `upload_model_hf.py:21`, `download_model_hf.py:21` | ID repo model private Hugging Face (`username/repo-name`). *(Belum terisi di `.env` saat audit).* |
| `NER_pp_ey1`, `NER_pp_ey2`, `NER_pp_ey3` | `settings.py:235-237` | Kunci layanan NER pada konfigurasi settings. |

**Key opsional di `settings.py` (aktif hanya jika infrastruktur terkait dipakai):**
- `CELERY_BROKER_URL` (`settings.py:169`, default `memory://`)
- `REDIS_URL` (`settings.py:180`, mengaktifkan Redis cache)
- `NPM_BIN_PATH` (`settings.py:164`, default path `npm.cmd` Windows)
- `SPACY_MODEL_PATH` (`extractors.py:48`, override path model spaCy jika tidak memakai default `model-best`)

---

## 5. Skrip Pendukung Deployment & Upload

| File | Path Relatif | Fungsi |
|---|---|---|
| **Upload Model HF** | `service\upload_model_hf.py` | Membaca `HUGGINGFACE_API_KEY` dan `HF_REPO_ID` dari `.env`, otomatis memanggil `create_repo(..., repo_type="model", private=True, exist_ok=True)`, lalu mengunggah `service\models\output_model\model-best` ke Hugging Face Hub. |
| **Download Model HF** | `service\download_model_hf.py` | Membaca `HUGGINGFACE_API_KEY` dan `HF_REPO_ID` dari `.env`, mengunduh snapshot model ke `service\models\output_model\model-best`, dan memverifikasi keberadaan `config.cfg` serta `meta.json`. |
| **Template Environment** | `.env.example` | Template daftar key `.env` tanpa nilai rahasia untuk setup server baru / developer baru. |
| **Aturan Abai Git** | `Uploading Project\.gitignore` | Mengecualikan folder environment (`env/`, `.venv/`), `node_modules/`, `__pycache__/`, `staticfiles/`, `media/`, `service/models/`, `*.log`, `.env` (kecuali `.env.example`), dan `*.sqlite3`. |
