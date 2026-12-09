# HireVista — Informasi Penting, Arsitektur & Laporan Audit Teknis

* **Path Proyek:** `D:\mubdi\Tentang _2024-2025\Project AI Web\Uploading Project\Hirevista\hirevista_project`
* **Tanggal Pembaruan:** 2026-12-08
* **Python Standar:** `hirevista_project\env\Scripts\python.exe` (Python `3.14.6`, Django `6.0.6`)
* **Keamanan:** Seluruh nilai rahasia (API key, password, token, connection string) telah disensor penuh.

---

## 1. Struktur Proyek & Konfigurasi Inti

### 1.1 Struktur Direktori Bersih (`hirevista_project/`)
*(Mengecualikan isi internal `env/`, `node_modules/`, `admins/utils/dataset/`, `service/models/output_model/model-best/`, `staticfiles/`, dan `__pycache__/`)*

```text
hirevista_project/
├── .env                                 # Variabel lingkungan lokal aktif (diabaikan Git, dilindungi)
├── manage.py
├── package.json / package-lock.json     # Tailwind 4.1.8, PostCSS 8.5.3, Autoprefixer 10.4.21
├── requirements.txt                     # 133 baris (termasuk dependensi transitif & tidak terpakai)
├── env/                                 # Virtualenv Python 3.14.6 aktif (include-system-site-packages = true)
├── node_modules/                        # Dependensi npm root
├── media/resumes/                       # Direktori media lokal
├── staticfiles/                         # Output collectstatic
├── hirevista_project/                   # Paket konfigurasi inti Django
│   ├── __init__.py                      # Mengekspor celery_app
│   ├── asgi.py / wsgi.py                # Entrypoint ASGI/WSGI standar
│   ├── celery_app.py                    # Celery('hirevista_project'), namespace='CELERY'
│   ├── settings.py                      # Konfigurasi utama Django (280 baris)
│   └── urls.py                          # Root URLconf
├── accounts/                            # Autentikasi kustom & registrasi perusahaan
│   ├── admin.py, apps.py, forms.py, models.py, tests.py, urls.py, views.py
│   ├── migrations/ (0001..0005)
│   └── templates/
│       ├── base_accounts.html
│       └── accounts/ (admins_form.html, login.html, signup.html)
├── admins/                              # Panel HR/Recruiter + utilitas OCR/ML/NLP
│   ├── apps.py, context_processors.py, custom_admin.py, forms.py
│   ├── middleware.py, mixins.py, models.py, tasks.py, urls.py, views.py
│   ├── management/commands/cleanup_old_cvs.py
│   ├── migrations/ (0001..0012)
│   ├── templatetags/custom_filters.py
│   ├── templates/
│   │   ├── base_admins.html
│   │   └── admins/ (dashboard_admins.html, detail.html, edit_profile.html, form_add_jobs.html,
│   │                form_edit_jobs.html, jobs.html, list_dashboard_admins.html, notifications.html,
│   │                upload_cv.html, view_cv.html, partials/cv_row.html)
│   └── utils/
│       ├── extractors.py                # CVExtractor (spaCy NER + regex)
│       ├── nlp_full.py                  # Parser utama NLP/LLM (1.407 baris)
│       ├── ocr_tesseract_only.py        # OpenCV + Poppler + Tesseract OCR
│       ├── prepare_cv_ats_creative_from_pdf.py / train_classifier.py
│       ├── classifier/ (predict.py, model.pkl, vectorizer.pkl)
│       ├── dataset/                     # 15.339 file dataset training/test
│       └── test_data/test_case_1.json, test_results/
├── users/                               # Portal kandidat + analyzer LangChain GenAI
│   ├── apps.py, context_processors.py, forms.py, gen_ai_chain.py
│   ├── models.py, tasks.py, tests.py, urls.py, views.py
│   ├── migrations/ (0001..0007)
│   └── templates/
│       ├── base_users.html
│       └── users/ (dashboard_users.html, hasil_analisis_gagal.html,
│                   hasil_analisis_users.html, users_uploadcv.html)
├── service/                             # Artefak model & skrip sinkronisasi Hugging Face Hub
│   ├── download_model_hf.py / upload_model_hf.py
│   ├── test_model_spacy.py / test_ner.py / eval_data/ / test_results/
│   └── models/
│       ├── 1ner_{train,dev}.{jsonl,spacy}, config.cfg, convert_spacy.py, evaluate_model.py,
│       │   train_ner_model.py, training.log, jsonl_data/, vectors/
│       └── output_model/ (model-best/, evaluation_results.json, training_metrics.json)
├── theme/                               # Aplikasi tema Tailwind CSS
│   ├── apps.py
│   ├── static/css/dist/styles.css, static/img/{bg1..2,cv1..6}.jpg
│   ├── static_src/ (package.json, postcss.config.js, tailwind.config.js, src/styles.css, node_modules/)
│   └── templates/ (base.html, theme/base.html, theme/dashboard.html)
└── docs/                                # Dokumentasi arsitektur & audit
    ├── informasi_penting.md, informasi_ngk_penting.md
    ├── .flowchart/, .vscode/tasks.json, erd/
```

### 1.2 Ringkasan Konfigurasi Inti (`hirevista_project/settings.py`)
* **`INSTALLED_APPS` (`settings.py:26-57`):**
  * Django Core: `admin`, `auth`, `contenttypes`, `sessions`, `messages`, `staticfiles`, `humanize`.
  * Third-Party: `widget_tweaks`, `theme`, `django_browser_reload`, `django_celery_results`, `crispy_forms`, `crispy_bootstrap5`, `allauth`, `allauth.account`, `allauth.socialaccount`, `allauth.socialaccount.providers.google`, `allauth.socialaccount.providers.linkedin_oauth2`, `django_celery_beat`, `rest_framework`, `django_filters`, `corsheaders` *(catatan: `CorsMiddleware` tidak dipasang di `MIDDLEWARE` dan `allauth.urls` tidak di-mount di `urls.py`)*.
  * Local Apps: `accounts`, `admins`, `users`.
* **`MIDDLEWARE` (`settings.py:59-70`):** `SecurityMiddleware`, `SessionMiddleware`, `CommonMiddleware`, `CsrfViewMiddleware`, `AuthenticationMiddleware`, `MessageMiddleware`, `allauth.account.middleware.AccountMiddleware`, `XFrameOptionsMiddleware`, `django_browser_reload.middleware.BrowserReloadMiddleware`, `admins.middleware.RoleBasedSessionMiddleware`.
* **Auth (`settings.py:116-132`):**
  * `AUTH_USER_MODEL = 'accounts.CustomUser'` (login berbasis email, `username = None`).
  * `AUTHENTICATION_BACKENDS`: **Tidak didefinisikan eksplisit** (default hanya `ModelBackend`).
  * `LOGIN_URL = 'accounts:login'`, `LOGIN_REDIRECT_URL = 'users:dashboard'`, `LOGOUT_REDIRECT_URL = 'accounts:login'`.
* **Database (`settings.py:77-92`):**
  * `DATABASES['default'] = dj_database_url.config(default=os.getenv('DATABASE_URL'), conn_max_age=600, ssl_require=True)`.
  * **Tidak ada fallback SQLite atau PostgreSQL lokal**; jika `DATABASE_URL` kosong/tidak terjangkau, semua operasi DB gagal.
  * `TURSO_DATABASE_URL` & `TURSO_AUTH_TOKEN` (`settings.py:91-92`) bersifat legacy/tidak terpakai.
* **Static & Media (`settings.py:144-157`):**
  * `STATIC_URL = '/static/'`, `STATICFILES_DIRS = [BASE_DIR / 'static', BASE_DIR / 'theme' / 'static']` (`hirevista_project\static` tidak ada → peringatan `staticfiles.W004`).
  * `STATIC_ROOT = BASE_DIR / 'staticfiles'`.
  * `MEDIA_URL = '/media/'`, `MEDIA_ROOT = BASE_DIR / 'media'` (`FileSystemStorage` bawaan; `STORAGES` / `DEFAULT_FILE_STORAGE` tidak di-override).
* **Celery & Cache (`settings.py:169-193`, `celery_app.py:1-14`, `hirevista_project/__init__.py:1-3`):**
  * `CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'memory://')`
  * `CELERY_RESULT_BACKEND = 'django-db'`
  * `CELERY_TASK_ALWAYS_EAGER`: **Tidak diset** (default `False`).
  * `CACHES`: `RedisCache` jika `REDIS_URL` diset; selain itu `LocMemCache`.
* **Path OS & Aset Hardcoded:**
  * Poppler: `POPPLER_PATH = r'C:\poppler-24.08.0\Library\bin'` (`admins/utils/ocr_tesseract_only.py:58`).
  * NPM: `NPM_BIN_PATH = os.getenv('NPM_BIN_PATH', "C:/Program Files/nodejs/npm.cmd")` (`settings.py:164`).
  * Model spaCy NER: `BASE_DIR/service/models/output_model/model-best` (`admins/utils/nlp_full.py:60`, `admins/utils/extractors.py:48`).
  * Classifier pickles: `admins/utils/classifier/vectorizer.pkl` dan `model.pkl` (`admins/utils/classifier/predict.py:11-17`).
  * File log: `os.path.join(BASE_DIR, 'users', 'x_test_user_run.log')` (`settings.py:262`).
  * Tesseract: mengandalkan `PATH` sistem (`tesseract_cmd` tidak di-set eksplisit).

### 1.3 Audit Key `.env` (Nilai Disensor Penuh)
*(Skema `DATABASE_URL` yang terdeteksi: `postgresql`)*

| Nama Key | Dipakai Di (`File:Baris`) | Status di `.env` | Wajib untuk Localhost? |
|---|---|---|---|
| `SECRET_KEY` | `settings.py:17` | `[SET]` | Opsional (ada fallback default dev) |
| `DEBUG` | `settings.py:20` | `[SET]` | Opsional (default `'True'`) |
| `ALLOWED_HOSTS` | `settings.py:22` | `[SET]` | Opsional (default `'127.0.0.1,localhost'`) |
| `DATABASE_URL` | `settings.py:79` | `[SET]` (`scheme=postgresql`) | **WAJIB** (tidak ada fallback SQLite) |
| `GEMINI_API_KEY` | `settings.py:206`, `nlp_full.py:520`, `gen_ai_chain.py:41-50` | `[SET]` | Disarankan (LLM fallback & analisis) |
| `GROQ_API_KEY` | `nlp_full.py:499`, `gen_ai_chain.py:101-108` | `[SET]` | Disarankan (LLM utama `nlp_full.py` & fallback `gen_ai_chain.py`) |
| `HUGGINGFACE_API_KEY` | `gen_ai_chain.py:134-140`, `service/{up,down}load_model_hf.py:20` | `[SET]` | Hanya untuk HF Inference & sync model HF |
| `HF_REPO_ID` | `service/{up,down}load_model_hf.py:21` | `[SET]` | Hanya untuk upload/download model HF |
| `NER_pp_ey1`..`3` | `settings.py:235-237` (tidak dibaca modul lain) | `[SET]` | **TIDAK** (dead settings) |
| `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN` | `settings.py:91-92` (tidak dibaca modul lain) | `[SET]` | **TIDAK** (legacy/tidak terpakai) |
| `CELERY_BROKER_URL` | `settings.py:169` | `[MISSING]` (dikomentari) | **WAJIB** jika ingin menjalankan upload CV Admin via Celery worker |
| `REDIS_URL` | `settings.py:180,184` | `[MISSING]` (dikomentari) | Tidak (fallback ke `LocMemCache`) |
| `SPACY_MODEL_PATH` | `extractors.py:48`, `nlp_full.py:151` | `[MISSING]` | Tidak (default `service/models/output_model/model-best`) |
| `NPM_BIN_PATH` | `settings.py:164` | `[MISSING]` | Tidak (default `C:/Program Files/nodejs/npm.cmd`) |
| `BACKUP_*_GEMINI_API_KEY`, `GEMINI_API_KEY_1..7`, `TOGETHER_*` (22 key) | `settings.py:207-232` | `[MISSING]` | **TIDAK** (tidak dipakai di kode runtime) |

---

## 2. Skema Database & Model Django

### 2.1 Inventaris Model per App

#### `accounts/models.py`
* **`UserManager(BaseUserManager)`** (`L5-30`): Override `_create_user`, `create_user`, `create_superuser` (set `role='super_admin'`, menggunakan `email` sebagai identifier).
* **`Company`** (`L32-44`): `company_name` (`CharField(255, unique=True)`), `description`, `address`, `created_at`, `updated_at`. *(Tidak memiliki field `logo`.)*
* **`Role(TextChoices)`** (`L46-49`): `super_admin`, `company_admin`, `user`.
* **`Gender(TextChoices)`** (`L51-53`): `pria`, `wanita`.
* **`CustomUser(AbstractUser, PermissionsMixin)`** (`L55-120`):
  * Menghapus `username = None`, `first_name = None`, `last_name = None`; `USERNAME_FIELD = 'email'`, `REQUIRED_FIELDS = ['full_name']`.
  * Field: `full_name`, `email` (`unique=True`), `gender`, `date_of_birth`, `role` (default `Role.USER`), `address`, `company` (`FK -> Company`, `SET_NULL`, `related_name='users'`), `created_at`, `updated_at`.
  * Properti: `is_super_admin`, `is_company_admin`, `is_regular_user`. Permission kustom: `can_manage_company`.

#### `admins/models.py`
* **`JobPosting`** (`L18-135`):
  * Relasi: `company` (`FK -> accounts.Company`, `CASCADE`, `related_name='job_postings'`), `created_by` (`FK -> AUTH_USER_MODEL`, `SET_NULL`).
  * Field utama: `title`, `department`, `salary` (`PositiveIntegerField`), `salary_type` (`hari`/`minggu`/`bulan`), `job_type` (`fulltime`/`remote`), `experience_level`, `gender` (`Perempuan`/`Laki-laki`/`Laki-laki & Perempuan`), `education_level`, `age_requirement`, `location`, `requirements`, `description`, `active_duration` (1–365, default 30), `expires_at`, `match_threshold` (0–100, default 0), `is_active` (`db_index=True`). *(Tidak memiliki field `salary_range`.)*
  * `save()` menghitung `expires_at` otomatis. Properti: `is_expired`, `days_remaining`, `status_display`.
* **`CVUpload`** (`L139-180`): Tabel upload CV sisi Admin.
  * Relasi: `user` (`FK -> AUTH_USER_MODEL`, `SET_NULL`, `related_name='cv_uploads'`).
  * Field: `file` (`FileField`, `upload_to` → `media/resumes/cv_<uid>_<hex>.<ext>`, `FileExtensionValidator(['pdf', 'docx', 'doc'])`), `status` (`pending`/`processing`/`completed`/`failed`/`rejected`/`accepted`), `role` (`admin`/`user`), `uploaded_at`.
* **`ParsedResume`** (`L183-262`):
  * Relasi: `upload` (`OneToOneField -> CVUpload`, `CASCADE`, `related_name='parsed_resume'`).
  * Field: `role`, `full_name`, `address`, `linkedin` (`URLField`), `emails` (`JSONField`), `phones` (`JSONField`), `extracted_text`, `raw_parsed_data` (`JSONField`), `is_enhanced`.
  * Method: `create_from_parsed_data()`, `enhance_with_ai()`.
* **`ResumeEntry`** (`L265-293`):
  * Relasi: `resume` (`FK -> ParsedResume`, `CASCADE`, `related_name='entries'`).
  * Field: `category` (`education`/`experience`/`certificate`/`organization`/`skill`/`other_information`), `content` (`TextField`).
* **`Notification`** (`L296-327`):
  * Relasi: `user` (`FK -> AUTH_USER_MODEL`, `CASCADE`, `related_name='notifications'`).
  * Field: `title`, `message`, `notification_type` (`system`, `cv_upload`, `job_match`, `approval`, `rejection`, `cv_uploaded`, `cv_processed`, `application`), `is_read`, `created_at`.
* **`CompanyContactInfo`** (`L330-367`):
  * Relasi: `company` (`OneToOneField -> accounts.Company`, `CASCADE`, `related_name='contact_info'`).
  * Field: `website_url`, `contact_phone`, `whatsapp_number`, timestamps. *(Field `contact_email` dihapus pada migrasi `0012`.)*
* **`Feedback`** (`L370-391`): Feedback admin (`user` FK `CASCADE`, `rating` 1–5, `feedback`).

#### `users/models.py`
* **`users_UploadedCV`** (`L10-49`): Tabel upload CV sisi Kandidat (terpisah dari `admins.CVUpload`).
  * Relasi: `user` (`FK -> AUTH_USER_MODEL`, `CASCADE`, `null=True`, `related_name='users_uploaded_cvs'`), `job_requirement` (`FK -> admins.JobPosting`, `CASCADE`, `null=True`).
  * Field: `cv_file` (`FileField`, `upload_to='cvs/<filename>'`, tanpa extension validator), `uploaded_at`, `raw_text`, `status` (`STATUS_CHOICES`: `menunggu`/`diterima`/`ditolak`).
* **`UserCVAnalysis`** (`L51-82`):
  * Relasi: `upload` (`OneToOneField -> users_UploadedCV`, `CASCADE`, `related_name='analysis'`).
  * Field: `top1_position`/`top1_percentage` s.d. `top5_position`/`top5_percentage`, `top_kemungkinan_position`/`top_kemungkinan_percentage`, `comments`, `suggestions`, `analyzed_at`.
* **`UserFeedback`** (`L84-112`): Feedback kandidat (`user` FK `SET_NULL`, `rating` 1–5, `feedback_text`, `created_at`).

#### `theme/`
* Tidak memiliki model maupun folder `migrations/`.

### 2.2 Status Sinkronisasi Migrasi
* File migrasi: `accounts` (`0001`–`0005`), `admins` (`0001`–`0012`), `users` (`0001`–`0007`).
* Hasil verifikasi read-only `.\env\Scripts\python.exe -B manage.py makemigrations --check --dry-run`: **`No changes detected` (`EXIT_CODE=0`)** — seluruh model sinkron dengan file migrasi yang ada.

---

## 3. URL Routing, Views/APIs & Arsitektur Frontend

### 3.1 Pemetaan Lengkap URL & Views

#### Root (`hirevista_project/urls.py`)
| URL Pattern | View / Target (`File:Baris`) | HTTP Methods | Auth / Role | Tujuan & Template / Response |
|---|---|---|---|---|
| `/` | `root_view` (`urls.py:11`) | GET | Publik (paksa logout jika login!) | Logout sesi aktif lalu redirect ke `/dashboard/` (`root-dashboard`) |
| `/dashboard/` | `users.views.dashboard` (`users/views.py:631`) | GET | Publik (Admin dialihkan middleware) | Job board publik + modal riwayat → `users/dashboard_users.html` |
| `/admin/` | `admins.custom_admin.admin_site` (`admins/custom_admin.py:62`) | GET/POST | `is_superuser` (bug `role=='SUPER_ADMIN'`) | Custom Django Admin (hanya mendaftarkan `CustomUser`) |
| `/admin-panel/login/` | `accounts.views.login_view` (`accounts/views.py:12`) | GET/POST | Anonim | Halaman login → `accounts/login.html` |
| `/admin-panel/logout/` | `accounts.views.logout_view` (`accounts/views.py:85`) | GET/POST | Semua *(diblokir untuk user biasa oleh middleware!)* | Logout lalu redirect `accounts:login` |
| `/__reload__/` | `django_browser_reload.urls` | GET | Dev | Browser live reload |

#### Accounts (`accounts/urls.py`, prefix `/accounts/`)
| URL Pattern | View (`accounts/views.py`) | HTTP Methods | Auth / Role | Tujuan & Template / Response |
|---|---|---|---|---|
| `/accounts/login/` | `login_view` (`L12`) | GET/POST | Anonim | Login email/password → redirect sesuai role (`admins:dashboard` / `users:dashboard`) |
| `/accounts/signup/` | `signup_view` (`L30`) | GET/POST | Anonim | Registrasi kandidat (`Role.USER`) → `accounts/signup.html` |
| `/accounts/logout/` | `auth_views.LogoutView` (`urls.py:10`) | **POST only** (Django 6) | Semua | Logout → redirect `accounts:login` |
| `/accounts/admins_form/` | `admins_form` (`L51`) | GET/POST | Anonim | Registrasi Company Admin + pembuatan `Company` → `accounts/admins_form.html` |

#### Users (`users/urls.py`, prefix `/users/`)
| URL Pattern | View (`users/views.py`) | HTTP Methods | Auth / Role | Tujuan & Template / Response |
|---|---|---|---|---|
| `/users/` & `/users/dashboard/` | `dashboard` (`L631`) | GET | Publik | Daftar lowongan aktif & riwayat analisis → `users/dashboard_users.html` |
| `/users/uploadcv/` *(didefinisikan ganda)* | `uploadcv` (`L241`) | GET/POST | `@login_required` | Validasi umur/gender; render `users/users_uploadcv.html` (POST redirect GET ke view POST-only!) |
| `/users/process-analysis/` | `process_analysis_ajax` (`L285`) | POST (`@require_POST`) | `@login_required` | **Sinkron**: OCR → ML Classifier → spaCy/LLM NLP → LangChain GenAI → JSON `{success, redirect_url}` |
| `/users/hasil-analisis/` | `hasil_analisis` (`L445`) | GET | `@login_required` | Daftar `UserCVAnalysis` milik user → `users/hasil_analisis_users.html` |
| `/users/hasil-analisis/<int:upload_id>/` | `hasil_analisis_detail` (`L461`) | GET | `@login_required` (pemilik) | Detail Top-5 skor + grafik Plotly → `users/hasil_analisis_users.html` |
| `/users/change-password/` | `change_password` (`L698`) | GET/POST | `@login_required` | Ubah password → redirect atau render template **hilang** `users/change_password.html` |
| `/users/logout/` | `logout_view` (`L677`) | GET/POST | Publik | Logout → redirect `accounts:login` |
| `/users/api/jobs/` | `api_jobs_list` (`L764`) | GET | `@login_required` | JSON daftar lowongan aktif (**crash `AttributeError`** pada `salary_range`/`logo`) |
| `/users/api/validate-job/<int:job_id>/` | `api_validate_job` (`L599`) | GET | `@login_required` | JSON validasi syarat umur/gender untuk job |
| `/users/api/validate-profile/` | `validate_general_profile` (`L569`) | GET | `@login_required` | JSON validasi kelengkapan profil (`gender`, `date_of_birth`) |
| `/users/mark-notification-as-read/` | `mark_notification_read` (`L719`) | POST | `@login_required` | Tandai 1 notifikasi dibaca → JSON |
| `/users/mark-all-notifications-as-read/` | `mark_all_notifications_read` (`L745`) | POST | `@login_required` | Tandai semua notifikasi dibaca → JSON |
| `/users/submit-feedback/` | `submit_feedback` (`L685`) | POST | `@login_required` | Simpan `UserFeedback` → JSON |

*(Catatan: `check_analysis_status`, `dashboard_authenticated`, dan `uploadcv_page` ada di `users/views.py` tetapi tidak di-route di `users/urls.py`.)*

#### Admins (`admins/urls.py`, prefix `/admin-panel/`)
*(Pembatasan role hanya ditegakkan oleh `RoleBasedSessionMiddleware` pada prefix `/admin-panel/`; seluruh view hanya memakai `@login_required`)*

| URL Pattern | View (`admins/views.py`) | HTTP Methods | Tujuan & Template / Response |
|---|---|---|---|
| `/admin-panel/` | `dashboard` (`L109`) | GET | KPI (cache 5m), top 8 kategori job, CV terbaru terurut prioritas → `admins/dashboard_admins.html` |
| `/admin-panel/list/` | `list_dashboard_admins` (`L202`) | GET | Deduplikasi CV terbaik per user/job, filter `cocok`/`kurang`, paginasi → `admins/list_dashboard_admins.html` |
| `/admin-panel/users/list/` | `admin_user_list` (`L949`) | GET | Daftar semua user → **template hilang** `admins/admin_user_list.html` |
| `/admin-panel/users/<int:user_id>/` | `admin_user_detail` (`L810`) | GET | Detail user → **template hilang** `admins/admins_users_detail.html` |
| `/admin-panel/users/<int:user_id>/download-cv/` | `download_cv` (`L932`) | GET | Download CV terbaru user (`NameError` pada `Http404` jika file hilang) |
| `/admin-panel/users/<int:user_id>/send-analysis/` | `send_analysis` (`L961`) | GET | Stub: hanya pesan simulasi email → redirect |
| `/admin-panel/jobs/` | `job_list` (`L388`) | GET | Daftar lowongan perusahaan + pencarian → `admins/jobs.html` |
| `/admin-panel/jobs/create/` | `job_create` (`L412`) | GET/POST | Tambah lowongan (mapping field manual) → `admins/form_add_jobs.html` |
| `/admin-panel/jobs/edit/<int:job_id>/` | `job_edit` (`L468`) | GET/POST | Edit lowongan → `admins/form_edit_jobs.html` |
| `/admin-panel/jobs/delete/<int:job_id>/` | `job_delete` (`L538`) | POST | Hapus lowongan → redirect `admins:jobs_list` |
| `/admin-panel/jobs/toggle-status/<int:job_id>/` | `job_toggle_status` (`L523`) | POST | Toggle `is_active` (error 404 untuk `super_admin` tanpa company) |
| `/admin-panel/jobs/<int:job_id>/detail/` | `job_detail` (`L955`) | GET | Detail lowongan → **template hilang** `admins/job_detail.html` |
| `/admin-panel/cv/upload/` | `cv_upload` (`L555`) | GET/POST | Simpan `CVUpload`, panggil `admins.tasks.process_cv_task.delay()` → `admins/upload_cv.html` |
| `/admin-panel/cv/admin-upload/` | `admin_upload_cv` (`L575`) | GET/POST | Simpan `CVUpload(role=ADMIN)`, panggil `users.tasks.process_cv_task.delay()` → `admins/upload_cv.html` |
| `/admin-panel/cv/list/` | `cv_list` (`L605`) | GET | Daftar semua `ParsedResume` & `CVUpload` (tanpa filter perusahaan!) → `admins/view_cv.html` |
| `/admin-panel/cv/delete/<int:upload_id>/` | `cv_delete` (`L619`) | GET/POST | Hapus `CVUpload` & file (menerima GET!) |
| `/admin-panel/cv/status/<int:upload_id>/` | `cv_status_api` (`L637`) | GET | JSON status `CVUpload` (tidak dipanggil template mana pun) |
| `/admin-panel/dashboard/view/<int:cv_id>/` | `view_detail` (`L822`) | GET | Detail `UserCVAnalysis` kandidat + grafik Plotly → `admins/detail.html` |
| `/admin-panel/dashboard/respond/<int:cv_id>/` | `respond_cv` (`L881`) | GET/POST | **Stub belum selesai**: hanya ambil CV lalu redirect tanpa ubah status! |
| `/admin-panel/dashboard/reject/<int:cv_id>/` | `reject_cv` (`L886`) | GET/POST | Ubah status `'ditolak'` + buat `Notification` (menerima GET, tanpa cek tenant!) |
| `/admin-panel/dashboard/delete_user_cv/<int:cv_id>/` | `delete_user_cv` (`L919`) | GET/POST | Hapus `users_UploadedCV` (menerima GET, tanpa cek tenant!) |
| `/admin-panel/notifications/` | `notification_list` (`L714`) | GET | Daftar notifikasi admin → `admins/notifications.html` |
| `/admin-panel/notifications/mark-read/<int:notification_id>/` | `notification_mark_read` (`L724`) | POST | JSON tandai 1 notifikasi dibaca |
| `/admin-panel/notifications/mark-all-read/` | `notification_mark_all_read` (`L732`) | POST | JSON tandai semua dibaca |
| `/admin-panel/edit-profile/` | `edit_profile` (`L737`) | GET/POST | Edit multi-form (`CustomUser`, `Company`, `CompanyContactInfo`) → `admins/edit_profile.html` |
| `/admin-panel/api/feedback/` | `submit_feedback` (`L968`) | POST | Simpan `Feedback` admin → JSON |
| `/admin-panel/bulk/{approve,reject,delete}/` | `bulk_approve`, `bulk_reject`, `bulk_delete` (`L1003-1038`) | POST | Aksi massal menggunakan `_get_filtered_cvs()` yang memiliki bug filter |

### 3.2 Arsitektur Frontend
* **Template & CSS:** Server-rendered Django templates (`base_accounts.html`, `base_admins.html`, `base_users.html`). Meskipun `theme/static_src/` memiliki pipeline build Tailwind v4 / PostCSS menuju `theme/static/css/dist/styles.css`, **tidak ada satu pun template yang memuat `styles.css`**. Seluruh base template memuat **Tailwind Play CDN** (`https://cdn.tailwindcss.com`), **Alpine.js v3**, **Boxicons**, **SweetAlert2**, dan **Plotly.js** dari CDN eksternal.
* **AJAX & Interaktivitas (Tanpa HTMX, Tanpa Polling Nyata):**
  * Upload CV kandidat (`users/templates/users/users_uploadcv.html:207-270`) memakai `FormData` + `fetch(form.action, {method: 'POST'})` ke `/users/process-analysis/` dengan **progress bar simulasi di sisi klien** (`setInterval` tiap 500 ms hingga 99%) sambil menunggu satu respons HTTP sinkron `{success, redirect_url}`.
  * Upload CV admin (`admins/templates/admins/upload_cv.html:194-225`) mensimulasikan loading 5 detik lalu memanggil `form.submit()`.
  * Modal dashboard kandidat, ubah password, feedback, dan notifikasi memakai `fetch`/`XMLHttpRequest` vanilla (beberapa memiliki bug URL/format respons — lihat Bagian 7).

---

## 4. Logika Bisnis Inti & Pipeline AI/ML

### 4.1 Tahap 1 — Ingesti File & OCR (`admins/utils/ocr_tesseract_only.py`)
* Entrypoint: `extract_text(file_or_bytes)` (`L70-86`) → `extract_binary_data(data)` (`L48-68`).
* Deteksi MIME via `filetype.guess(data)` (`L49`):
  * `image/*`: `PIL.Image` → `enhance_image_quality()` (`L18-29`: OpenCV grayscale → CLAHE → `fastNlMeansDenoising` → sharpening kernel 3×3 → adaptive Gaussian threshold) → `pytesseract.image_to_string(processed, config='--oem 3 --psm 6 -l eng+ind')` (`L16-17, 55`).
  * `application/pdf`: Konversi PDF ke gambar 300 DPI via `pdf2image.convert_from_bytes(..., poppler_path=r'C:\poppler-24.08.0\Library\bin')` (`L58-59`), lalu enhancement OpenCV + Tesseract per halaman.
  * **Kesenjangan `.doc`/`.docx`:** Format selain image/PDF melempar `ValueError("Unsupported file type for OCR")` (`L68`), ditangkap `extract_text()` dan mengembalikan `("", "manual")`. `extract_text_from_docx()` (`L97-106`) juga hanya memanggil `extract_text()` sehingga selalu gagal.
* `post_ocr_correction(text)` (`L30-47`): Merapikan spasi, **menghapus semua karakter non-ASCII** (`[^ -~]+`) dan **menghapus tanda `+`** (`L34-35`, merusak format nomor `+62`), lalu memperbaiki 3 pola typo.

### 4.2 Tahap 2 — Klasifikasi CV vs Non-CV (`admins/utils/classifier/predict.py`)
* Lazy-load via `Predict._load_model()` (`L56-63`) dengan `joblib.load()` pada `admins/utils/classifier/vectorizer.pkl` (`418,8 KB`) dan `model.pkl` (`161,9 KB`) (`L16-17`).
* Alur `Predict.predict(text)` (`L92-111`):
  1. Menghitung kecocokan regex `CV_KEYWORDS` (56 kata kunci, `L19-37`) vs `NON_CV_KEYWORDS` (24 kata kunci, `L39-47`).
  2. Tolak langsung (`False`) jika `non_cv_matches >= 5` dan `cv_matches < 3` (`L101-102`).
  3. Terima langsung (`True`) jika `cv_matches >= 3` dan `cv_matches > non_cv_matches` (`L105-106`).
  4. Selain itu mengembalikan `is_resume_ml(text, threshold=0.5) or is_resume_rule(text, min_keywords=2)` (`L109`), di mana `is_resume_ml` mengecek `_clf.predict_proba(_vect.transform([text]))[0][1] >= 0.5`.

### 4.3 Tahap 3 — Parsing CV Terstruktur: LLM + spaCy NER (`admins/utils/nlp_full.py` & `extractors.py`)
* **Pemuatan model spaCy di level modul:**
  * `nlp_full.py:60` mengunci `MODEL_PATH = BASE_DIR/service/models/output_model/model-best` (`~2,39 GB`, pipeline `['tok2vec', 'ner']`, 10 label: `ADDRESS`, `CERTIFICATE`, `EDUCATION`, `EMAIL`, `EXPERIENCE`, `FULL_NAME`, `LINKEDIN`, `ORGANIZATION`, `PHONE`, `SKILL`).
  * **Dimuat DUA KALI saat import:** di `nlp_full.py:73` (fallback `disable=[...]` di `L81`) dan dimuat ulang menimpa variabel sama di `nlp_full.py:534`.
* **Alur runtime `parse_resume(file_path, use_llm=True)` (`nlp_full.py:1257-1407`):**
  1. **Utama (LLM Groq):** `_try_llm_provider('groq', text)` (`L676-714`) → `POST https://api.groq.com/openai/v1/chat/completions`, model `llama-3.3-70b-versatile`, `temperature=0.0`, JSON object mode, menggunakan `GROQ_API_KEY` (`L499`) dan skema Pydantic `Resume.model_json_schema()` (`L626-660`).
  2. **Fallback LLM Gemini:** Jika Groq gagal, `_try_llm_provider('gemini', text)` (`L716-744`) menggunakan SDK `google.generativeai` (deprecated) dengan `gemini-1.5-pro` dan `GEMINI_API_KEY` (`L520`).
  3. Pembersihan (`_clean_and_validate_final_data`, `L965-1055`) & validasi Pydantic `Resume` (`L547-558`).
  4. **Fallback lokal spaCy NER:** Jika LLM gagal/tidak valid, menjalankan `CVExtractor(model_path, nlp_model)` (`admins/utils/extractors.py:20-430`) memakai `model-best` + regex/keyword fallback.
  5. **Fallback terakhir:** `_fallback_manual_parse(text)` (`nlp_full.py:1057-1191`, murni regex).
* **Rotasi API key:** `NER_pp_ey1..3` tidak pernah dibaca di mana pun; `GROQ_API_KEYS` (`L501`) dan `GEMINI_API_KEYS` (`L520`) masing-masing maksimal hanya memuat 1 key.

### 4.4 Tahap 4 — Pencocokan Lowongan & Analisis Strategis (`users/gen_ai_chain.py`)
* Kelas `CVAnalyzer(company_id)` (`L31-652`) menghasilkan Pydantic `AnalisisCV` (`koreksi_dan_penyempurnaan`, `kekuatan_utama`, `area_perbaikan`, `top_5_posisi: List[JobMatch]`).
* **Inisialisasi provider (`_initialize_llms`, `L37-168`):** Dipanggil di `__init__()` dan menjalankan `model.invoke("Test connection")` secara **sinkron ke hingga 8 konfigurasi**:
  1. `ChatGoogleGenerativeAI` (`GEMINI_API_KEY`): `gemini-1.5-pro`, `gemini-1.5-flash`, `gemini-pro`.
  2. `ChatOpenAI` ke `https://api.groq.com/openai/v1` (`GROQ_API_KEY`): `llama-3.3-70b-versatile`, `mixtral-8x7b-32768`, `gemma2-9b-it`.
  3. `ChatOpenAI` ke `https://api-inference.huggingface.co/v1` (`HUGGINGFACE_API_KEY`): `mistralai/Mistral-7B-Instruct-v0.3`, `meta-llama/Llama-3.2-3B-Instruct`.
* **Eksekusi (`analyze`, `L523-652`):**
  1. `_analyze_competitively()` (`L458-521`) mencari provider `'gemini'` + `'together'` → selalu mengembalikan `None` karena TogetherAI tidak pernah diinisialisasi.
  2. Fallback sekuensial (`L565-622`) memakai `ChatPromptTemplate | provider["model"] | JsonOutputParser()`, berhenti setelah 2 root provider berbeda berhasil, lalu menggabungkan hasil (`_merge_analyses`, `L353-456`) dan menormalisasi persentase unik (`_normalize_percentages`, `L284-342`).
  3. Jika seluruh LLM gagal, `users/views.py:394-416` melakukan fallback dengan menyimpan skor `0%` untuk hingga 5 lowongan aktif perusahaan.

### 4.5 Eksekusi Sinkron vs Asinkron
* **Upload Kandidat (`/users/process-analysis/`):** Berjalan **100% SINKRON** di dalam HTTP POST request (`users/views.py:285-442`, tidak menggunakan Celery).
* **Upload Admin (`/admin-panel/cv/upload/` & `/admin-panel/cv/admin-upload/`):** Memanggil `.delay()` ke `admins.tasks.process_cv_task` (`admins/views.py:563`) dan `users.tasks.process_cv_task` (`admins/views.py:591`). Dengan default broker `memory://` dan `CELERY_TASK_ALWAYS_EAGER` tidak diset, task tidak pernah diterima worker Celery eksternal.

### 4.6 Skrip Pendukung Deployment & Upload Model
* `service/upload_model_hf.py`: Membaca `HUGGINGFACE_API_KEY` & `HF_REPO_ID` dari `.env`, otomatis memanggil `create_repo(..., repo_type="model", private=True, exist_ok=True)`, lalu mengunggah `service/models/output_model/model-best`.
* `service/download_model_hf.py`: Mengunduh snapshot model dari private repo HF ke `service/models/output_model/model-best` dan memverifikasi `config.cfg` & `meta.json`.
* `Uploading Project/.gitignore`: Mengabaikan `env/`, `.venv/`, `node_modules/`, `__pycache__/`, `staticfiles/`, `media/`, `service/models/`, `*.log`, `.env`, dan `*.sqlite3`.

---

## 5. Alur Kerja End-to-End & Flowchart

### 5.1 Alur Pengguna per Role
1. **Guest:** Mengakses `/` → otomatis logout & dialihkan ke `/dashboard/` → melihat lowongan aktif → klik melamar/upload → diarahkan login (`/accounts/login/`) atau daftar (`/accounts/signup/` atau `/accounts/admins_form/`).
2. **Kandidat (`Role.USER`):** Login → `/users/` → memilih lowongan → validasi profil (umur & gender) → `/users/uploadcv/?job_id=<id>` → upload PDF via AJAX POST `/users/process-analysis/` → OCR → Classifier → NLP Parse → LangChain `CVAnalyzer` → simpan `users_UploadedCV(status='menunggu')` + `UserCVAnalysis` → redirect `/users/hasil-analisis/<upload_id>/` (Top-5 posisi, grafik Plotly, kekuatan/saran, kontak perusahaan).
3. **Company Admin (`Role.COMPANY_ADMIN`):** Daftar perusahaan + akun → login → `/admin-panel/` (KPI & CV prioritas) → kelola lowongan (`/admin-panel/jobs/`) → tinjau kandidat deduplikasi (`/admin-panel/list/`) → buka detail (`/admin-panel/dashboard/view/<cv_id>/`) → setujui/tolak/hapus CV → unggah sampel CV (`/admin-panel/cv/upload/`) & edit profil perusahaan (`/admin-panel/edit-profile/`).
4. **Super Admin (`Role.SUPER_ADMIN` / `is_superuser`):** Akses lintas perusahaan pada panel admin + akses `/admin/` untuk manajemen `CustomUser`.

### 5.2 Diagram 1 — Arsitektur Sistem & Aliran Data

```mermaid
flowchart TD
    B["Browser (Django Templates + Tailwind CDN + Alpine.js + Plotly)"]
    MW["RoleBasedSessionMiddleware + Django URL Router"]
    AV["accounts/views.py (Auth & Signup)"]
    UV["users/views.py (Candidate Portal & Sync AJAX)"]
    ADV["admins/views.py (Recruiter Panel & Admin CV Upload)"]
    DB[("PostgreSQL via DATABASE_URL + dj-database-url")]
    FS[("Local Media Storage (media/cvs, media/resumes)")]
    CEL["Celery Broker (memory:// default - BROKEN across processes!)"]
    W["Celery Worker (admins.tasks / users.tasks)"]
    OCR["OCR Pipeline (Poppler pdftoppm + OpenCV + Tesseract eng+ind)"]
    CLF["ML Classifier (joblib: vectorizer.pkl + model.pkl + regex)"]
    NLP["NLP Parser (Groq Llama 3.3 -> Gemini 1.5 Pro -> spaCy model-best -> Regex)"]
    LLM["LangChain CVAnalyzer (Gemini / Groq / HF Inference -> Top-5 Job Match)"]

    B --> MW
    MW --> AV
    MW --> UV
    MW --> ADV
    AV --> DB
    UV -->|"Sync POST /users/process-analysis/"| OCR
    UV --> FS
    ADV -->|"POST /admin-panel/cv/* (.delay)"| CEL
    ADV --> FS
    ADV --> DB
    CEL -.->|"Lost in memory:// unless Redis + Worker or ALWAYS_EAGER"| W
    W --> OCR
    OCR --> CLF
    CLF -->|"Is CV = True"| NLP
    NLP -->|"User Flow"| LLM
    NLP -->|"Admin Flow (ParsedResume + ResumeEntry)"| DB
    LLM -->|"UserCVAnalysis (Top-5 + Strengths/Tips)"| DB
    DB --> B
```

### 5.3 Diagram 2 — Alur Bisnis End-to-End

```mermaid
flowchart TD
    Start["User visits / (Root)"] --> LogoutReset["root_view logs out active session -> /dashboard/"]
    LogoutReset --> AuthCheck{"Authenticated?"}
    AuthCheck -->|"No (Guest)"| BrowseJobs["Browse Active Jobs on /dashboard/"]
    BrowseJobs --> Login["Login / Signup (/accounts/login, /signup, /admins_form)"]
    Login --> RoleSplit{"User Role?"}
    AuthCheck -->|"Yes"| RoleSplit

    RoleSplit -->|"Role.USER (Candidate)"| UserDash["Candidate Dashboard (/users/)"]
    UserDash --> JobSelect["Select Job & Validate Profile (Age & Gender)"]
    JobSelect -->|"Validation Fails"| ValNotify["Create Notification + Show Error"]
    JobSelect -->|"Valid"| UploadCV["Upload CV (/users/uploadcv -> AJAX /users/process-analysis/)"]
    UploadCV --> OCRStep["Extract Text (Poppler + Tesseract OCR)"]
    OCRStep -->|"Empty / Unsupported (.doc/.docx)"| Reject400["Return HTTP 400 (Not Saved)"]
    OCRStep -->|"Text Extracted"| ClfStep["Predict.predict (ML + Rules)"]
    ClfStep -->|"Not a CV"| Reject400
    ClfStep -->|"Valid CV"| SaveUpload["Save users_UploadedCV (status='processing')"]
    SaveUpload --> ParseStep["parse_resume (Groq -> Gemini -> spaCy model-best -> Regex)"]
    ParseStep -->|"Error"| DeleteUpload["Delete Upload + Return HTTP 500"]
    ParseStep -->|"Parsed JSON"| GenAIStep["CVAnalyzer.analyze (LangChain LLM Matching)"]
    GenAIStep -->|"LLM Succeeds"| SaveAnalysis["Save UserCVAnalysis (Top-5 % + Comments/Tips)"]
    GenAIStep -->|"All LLMs Fail"| FallbackSave["Fallback: Save 0% Scores + spaCy-Only Message"]
    SaveAnalysis --> SetWaiting["Set status='menunggu' -> Redirect /users/hasil-analisis/id/"]
    FallbackSave --> SetWaiting

    RoleSplit -->|"COMPANY_ADMIN / SUPER_ADMIN"| AdminDash["Admin Dashboard (/admin-panel/)"]
    AdminDash --> ManageJobs["Manage JobPostings (/admin-panel/jobs/)"]
    AdminDash --> ReviewCVs["Applicant List (/admin-panel/list/)"]
    ReviewCVs --> ViewDetail["Inspect CV Analysis (/admin-panel/dashboard/view/id/)"]
    ViewDetail --> Decision{"Admin Action"}
    Decision -->|"Reject (single)"| RejectCV["Set status='ditolak' + Create User Notification"]
    Decision -->|"Approve (single)"| ApproveStub["respond_cv (BUG: Stub only redirects!)"]
    Decision -->|"Bulk Approve/Reject"| BulkAct["Update status (BUG: broken 'cocok' filter)"]
```

---

## 6. Runbook Localhost & Kesiapan Mesin Saat Ini

### 6.1 Output Aktual `manage.py check`
Dijalankan dari `hirevista_project\` menggunakan `.\env\Scripts\python.exe -B -u manage.py check` (durasi `1m47s`, exit code `0`, potongan key disensor):

```text
admins\utils\nlp_full.py:14: FutureWarning:
All support for the `google.generativeai` package has ended. ...
INFO - Successfully loaded NER model from .../service/models/output_model/model-best
INFO - Pipeline components: ['tok2vec', 'ner']
INFO - NER model labels: ('ADDRESS', 'CERTIFICATE', 'EDUCATION', 'EMAIL', 'EXPERIENCE', 'FULL_NAME', 'LINKEDIN', 'ORGANIZATION', 'PHONE', 'SKILL')
INFO - Loaded 1 Gemini API keys:
INFO -    1. GEMINI_API_KEY: [REDACTED]
INFO - Model spaCy berhasil dimuat dari: .../service/models/output_model/model-best
System check identified some issues:

WARNINGS:
?: (staticfiles.W004) The directory 'D:\mubdi\Tentang _2024-2025\Project AI Web\Uploading Project\Hirevista\hirevista_project\static' in the STATICFILES_DIRS setting does not exist.

System check identified 1 issue (0 silenced).
CHECK_EXIT=0
```

### 6.2 Matriks Kesiapan Mesin Lokal
| Dependensi / Layanan | Ekspektasi Kode | Status Mesin Saat Ini | Status |
|---|---|---|---|
| **Python Venv** | `hirevista_project\env\Scripts\python.exe` | Python `3.14.6`, Django `6.0.6`, `psycopg2` `2.9.12`, `spacy` `3.8.13` | **READY** |
| **Model spaCy NER** | `service\models\output_model\model-best` | Ada (`config.cfg`, `meta.json`, `vocab\vectors` ~2,29 GB) | **READY** |
| **Classifier Pickles** | `admins\utils\classifier\{model,vectorizer}.pkl` | Ada (`161,9 KB`, `418,8 KB`) | **READY** |
| **Poppler (`pdftoppm`)** | `C:\poppler-24.08.0\Library\bin\pdftoppm.exe` | Ada (`pdftoppm version 24.08.0`, ada di PATH) | **READY** |
| **Tesseract OCR** | `tesseract` di PATH + tessdata `eng` & `ind` | Binary ada (`v5.5.0.20241111`), **hanya `eng` & `osd` — `ind.traineddata` HILANG!** | **BROKEN FOR OCR** |
| **Redis / Memurai** | `CELERY_BROKER_URL` / `REDIS_URL` (Redis 6.0+) | `C:\Redis\redis-server.exe` crash (`Illegal System DLL Relocation`); Memurai tidak ada; port `6379` tutup | **NOT READY** |
| **Node.js / npm** | `C:\Program Files\nodejs\npm.cmd` | `node v24.18.0`, `npm 11.16.0` terpasang | **READY** |
| **PostgreSQL / SQLite** | `DATABASE_URL` (`postgresql`, `ssl_require=True`) | PostgreSQL lokal tidak terpasang (port `5432` tutup); `sqlite3` CLI tidak ada (Python `sqlite3 3.50.4` bawaan) | **BUTUH `DATABASE_URL` VALID** |

### 6.3 Urutan Menjalankan di Localhost
**Prasyarat sebelum start:**
1. Pastikan `DATABASE_URL` di `hirevista_project\.env` menunjuk ke PostgreSQL aktif & valid (atau sesuaikan `settings.py` untuk fallback SQLite/Postgres lokal saat dev).
2. Pasang file `ind.traineddata` ke `C:\Program Files\Tesseract-OCR\tessdata\` (atau ubah `TESSERACT_LANGUAGES` menjadi `'eng'`).
3. *(Opsional untuk upload CV Admin via Celery)* Pasang Redis 6+ / Memurai / Docker Redis di `127.0.0.1:6379` lalu set `CELERY_BROKER_URL=redis://127.0.0.1:6379/0` di `.env` — atau aktifkan `CELERY_TASK_ALWAYS_EAGER = True` di `settings.py` untuk mode single-process lokal.

**Terminal 1 — Migrasi DB & Django Dev Server (PowerShell):**
```powershell
cd "D:\mubdi\Tentang _2024-2025\Project AI Web\Uploading Project\Hirevista\hirevista_project"
.\env\Scripts\python.exe manage.py migrate
.\env\Scripts\python.exe manage.py createsuperuser
.\env\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --noreload
```
*(Disarankan memakai `--noreload` saat debugging karena `nlp_full.py` memuat model 2,39 GB dua kali per proses; tanpa `--noreload`, autoreloader memuatnya 4 kali.)*

**Terminal 2 — Celery Worker (hanya setelah broker Redis aktif):**
```powershell
cd "D:\mubdi\Tentang _2024-2025\Project AI Web\Uploading Project\Hirevista\hirevista_project"
.\env\Scripts\python.exe -m celery -A hirevista_project worker -l info -P solo
```

**Terminal 3 — Tailwind Watcher (hanya jika template dimigrasi dari CDN ke `styles.css` lokal):**
```powershell
cd "D:\mubdi\Tentang _2024-2025\Project AI Web\Uploading Project\Hirevista\hirevista_project\theme\static_src"
npm run dev
```

---

## 7. Diagnosis Komprehensif: Blocker, Bug, Miskonfigurasi & Gap

### CRITICAL (Menghambat Startup Localhost / Alur Utama)
| Severity | File:Baris | Deskripsi Masalah | Penyebab |
|---|---|---|---|
| **CRITICAL** | `hirevista_project/settings.py:77-83` + `.env:19` | Tidak ada fallback DB lokal; koneksi remote Supabase sebelumnya ditolak (`FATAL: (ENOTFOUND) tenant/user ... not found`) | `dj_database_url.config(..., ssl_require=True)` mewajibkan PostgreSQL remote valid; PostgreSQL lokal tidak terpasang di mesin ini. |
| **CRITICAL** | `admins/utils/ocr_tesseract_only.py:16-17,55,64` | **Semua OCR gagal di mesin ini** (mengembalikan teks kosong `""`, semua upload CV ditolak) | Kode memaksa `-l eng+ind`, padahal `C:\Program Files\Tesseract-OCR\tessdata\` hanya memiliki `eng` dan `osd` (`ind.traineddata` tidak ada). |
| **CRITICAL** | `hirevista_project/settings.py:169` + `admins/views.py:563,591` | Task Celery upload CV Admin hilang tanpa pernah diproses | `CELERY_BROKER_URL` default `'memory://'` dan `CELERY_TASK_ALWAYS_EAGER` tidak diset; worker terpisah tidak dapat membaca antrean memori proses Django, dan `C:\Redis\redis-server.exe` rusak (`Illegal System DLL Relocation`). |
| **CRITICAL** | `admins/utils/nlp_full.py:73, 534` | Model spaCy 2,39 GB dimuat **2× setiap import** (4× saat `runserver` autoreload) | `spacy.load(MODEL_PATH)` dipanggil di top-level L73 lalu diulang lagi di L534, memicu delay ~2 menit dan konsumsi RAM berlipat ganda. |

### HIGH (Merusak Fitur Inti, Pipeline AI, atau Keamanan)
| Severity | File:Baris | Deskripsi Masalah | Penyebab |
|---|---|---|---|
| **HIGH** | `users/templates/users/dashboard_users.html:383,443,462` | Modal pemilihan lowongan & validasi profil kandidat selalu **HTTP 404** | JS memanggil `/api/jobs/`, `/api/validate-job/${jobId}/`, `/api/validate-profile/` tanpa prefix `/users` (`urls.py:38`). |
| **HIGH** | `users/views.py:787,789` | `/users/api/jobs/` selalu crash **HTTP 500 (`AttributeError`)** jika ada lowongan aktif | Mengakses `job.salary_range` dan `job.company.logo` yang tidak ada di model `JobPosting` maupun `Company`. |
| **HIGH** | `users/gen_ai_chain.py:41-43,101-103,148` & `admins/utils/nlp_full.py:14,731` | Model LLM, endpoint, dan SDK usang / sudah dimatikan | Memakai SDK EOL `google.generativeai`, model `gemini-pro`/`gemini-1.5-*`, Groq `mixtral-8x7b-32768`/`gemma2-9b-it`, dan endpoint lama `api-inference.huggingface.co/v1`. |
| **HIGH** | `users/gen_ai_chain.py:35,74,120,152` | Latensi tinggi & boros kuota API di setiap upload CV | `CVAnalyzer.__init__()` melakukan panggilan live `"Test connection"` sinkron ke 8 model LLM sekaligus sebelum analisis dimulai. |
| **HIGH** | `admins/utils/ocr_tesseract_only.py:48-68,97-106` | File `.doc` & `.docx` selalu gagal OCR meski diterima oleh form | `extract_binary_data()` hanya mendukung `image/*` dan `application/pdf`; Word melempar `ValueError`. |
| **HIGH** | `users/tasks.py:33-47` + `admins/views.py:590-591` | Tabrakan ID antar tabel menyebabkan task memproses **CV milik user lain** | `admin_upload_cv` mengirim `CVUpload.id` ke `users.tasks.process_cv_task`, yang mencari di `users_UploadedCV` lebih dulu sebelum `CVUpload`. |
| **HIGH** | `admins/views.py:881-883` | Tombol "Approve/Respond CV" di admin tidak melakukan apa-apa | `respond_cv()` hanya mengambil objek CV lalu langsung redirect tanpa mengubah `status='diterima'` atau mengirim notifikasi. |
| **HIGH** | `admins/views.py:981-1038` | Bulk approve/reject gagal pada filter `cocok` & tidak membuat notifikasi/hapus cache | `_get_filtered_cvs()` memfilter `status='completed'`, bukan nilai valid `users_UploadedCV` (`menunggu`/`diterima`/`ditolak`), sehingga `bulk_approve` mengupdate 0 baris. |
| **HIGH** | `admins/templates/admins/notifications.html:60,76` | Tombol tandai baca notifikasi admin **HTTP 404** | JS memanggil `/admins/notifications/...` padahal route sebenarnya `/admin-panel/notifications/mark-read/<id>/` dan `/admin-panel/notifications/mark-all-read/`. |
| **HIGH** | `users/views.py:698-715` + `users/templates/base_users.html:370-390` | Ubah password kandidat selalu gagal | XHR mengharapkan JSON `{success}`, sedangkan view me-redirect HTML atau merender template `users/change_password.html` yang tidak ada. |
| **HIGH** | `admins/views.py:819,952,958` | 3 view admin crash `TemplateDoesNotExist` | Merender `admins_users_detail.html`, `admin_user_list.html`, dan `job_detail.html` yang tidak ada di folder template. |
| **HIGH** | `admins/views.py:605-616,619,637,822,886,919,932,949` | Celah otorisasi multi-tenant (IDOR) & mutasi DB via `GET` | Tidak ada pengecekan `company == request.user.company`; `reject_cv`, `delete_user_cv`, `cv_delete` dapat memutasi/menghapus data via `GET`. |
| **HIGH** | `admins/views.py:943` | `download_cv` crash `NameError` jika file fisik tidak ditemukan | Memanggil `raise Http404` tanpa mengimpor `Http404`. |
| **HIGH** | `users/views.py:531-538` | Info kontak perusahaan tidak pernah tampil di halaman hasil analisis | Memeriksa atribut `website`, `email`, `phone`, `whatsapp` padahal field model adalah `website_url`, `contact_phone`, `whatsapp_number`. |
| **HIGH** | `admins/middleware.py:17,20,30-39` | Isolasi route tidak lengkap & logout terblokir | `user_paths` lupa memasukkan `/users/` (admin bisa masuk portal kandidat), sementara `/admin-panel/logout/` cocok dengan `admin_paths` sehingga user biasa dialihkan. |
| **HIGH** | `admins/utils/nlp_full.py:525` | Kebocoran sebagian `GEMINI_API_KEY` ke log setiap startup | Mencetak 5 karakter awal & 4 karakter akhir API key ke logger level `INFO`. |

### MEDIUM (Peringatan Konfigurasi, Utilitas Rusak & Gap Fungsional)
| Severity | File:Baris | Deskripsi Masalah | Penyebab |
|---|---|---|---|
| **MEDIUM** | `hirevista_project/settings.py:148` | Warning `staticfiles.W004` pada `manage.py check` | `STATICFILES_DIRS` merujuk `BASE_DIR / 'static'` yang tidak ada. |
| **MEDIUM** | `admins/utils/ocr_tesseract_only.py:34-35,58` | Path Poppler Windows hardcoded & pembersihan teks merusak nomor telepon | `C:\poppler-24.08.0\Library\bin` tidak portabel ke Linux/Docker; `re.sub(r'\+', '', text)` menghapus `+` pada `+62`. |
| **MEDIUM** | `admins/custom_admin.py:27,54` & `accounts/admin.py` | Search Django Admin error, cek role salah huruf besar, model domain tidak terdaftar | `search_fields` berisi FK `'company'` (`FieldError`); cek `role=='SUPER_ADMIN'` (seharusnya `'super_admin'`); `custom_admin_site` hanya mendaftarkan `CustomUser`. |
| **MEDIUM** | `admins/forms.py:230` vs `admins/models.py:163` | Upload gambar lewat `AdminCVUploadForm` gagal validasi model | Form mengizinkan `.jpg/.jpeg/.png`, sedangkan `CVUpload.file` hanya membolehkan `['pdf', 'docx', 'doc']`. |
| **MEDIUM** | `users/views.py:271` | Submit form non-JS ke `/users/uploadcv/` menghasilkan HTTP 405 | Redirect `302` (berubah jadi `GET`) ke `users:process_analysis_ajax` yang memiliki `@require_POST`. |
| **MEDIUM** | `users/models.py:11-15,45` & `admins/models.py:179,327,391` | Bug `__str__` & nilai `status` di luar `STATUS_CHOICES` | `admins/models.py` memakai `self.user.username` (`None`); `users_UploadedCV.__str__` crash jika `job_requirement` `None`; `'processing'` disimpan ke field dengan pilihan `menunggu`/`diterima`/`ditolak`. |
| **MEDIUM** | `admins/templates/base_admins.html:431` & `edit_profile.html:143` | Memakai API internal Alpine v2 (`__x.$data`, `__alpine.$data`) pada Alpine v3 | Memicu `TypeError` saat menutup modal feedback atau membaca tab aktif. |
| **MEDIUM** | `admins/management/commands/cleanup_old_cvs.py:4` | Management command gagal di-import | Mengimpor `UserCV` dari `admins.models` yang tidak ada (seharusnya `users.models.users_UploadedCV`). |
| **MEDIUM** | `accounts/forms.py:101` & `accounts/views.py:60,77` | `Company` tidak di-import di form, duplikat nama perusahaan tidak ditangani, `reverse('dashboard')` tidak valid | `AdminRegistrationForm.save(commit=True)` memicu `NameError`; `admins_form` rentan `IntegrityError`; URL name `'dashboard'` tidak ada. |
| **MEDIUM** | `admins/views.py:113-117,198,525` | Cache menyimpan QuerySet, cache stale saat reject, `super_admin` 404 pada toggle job | Menyimpan QuerySet di cache bermasalah di Redis; `reject_cv` tidak invalidasi cache; `job_toggle_status` memfilter `company=request.user.company` tanpa pengecualian `is_super_admin`. |
| **MEDIUM** | `theme/templates/theme/base.html:38,44` | Tag `{% url 'root-redirect' %}` tidak valid | Nama URL `'root-redirect'` tidak ada di `urls.py` (`NoReverseMatch`). |
| **MEDIUM** | `hirevista_project/settings.py:26-57` | Paket pihak ketiga terdaftar namun tidak terkonfigurasi | `allauth`, `corsheaders`, `rest_framework` ada di `INSTALLED_APPS` tanpa `CorsMiddleware`, `AUTHENTICATION_BACKENDS`, maupun `allauth.urls`. |

### LOW (Kualitas Kode, Dead Code & Pembersihan)
| Severity | File:Baris | Deskripsi Masalah | Penyebab |
|---|---|---|---|
| **LOW** | `admins/utils/nlp_full.py:560 vs 662,749,1193,1307-1317` | Fungsi duplikat & dead code | `get_gemini_system_prompt()` didefinisikan 2× (L662 menimpa L560); `_get_llm_structured_data` & `_parse_with_spacy` tidak dipanggil; cek `len(text) < 50` ditulis ganda berurutan. |
| **LOW** | `users/gen_ai_chain.py:293,389-390,458-466,556-559` | Mode kompetitif mati, query ganda, `.dict()` Pydantic v1 | `_analyze_competitively()` mencari provider `'together'` yang tidak ada; `_get_job_context()` & `_get_prompt_template()` dipanggil 2× berturut-turut; `.dict()` deprecated di Pydantic v2. |
| **LOW** | `admins/views.py:38-40,350-352,655-685,806` | Helper mati & import tidak terpakai | `process_uploaded_cv` memanggil simbol tak terimpor (`transaction`, `extract_text`, `predict`) & `messages.success(None, ...)`; `responded_count` & `is_admin` tak terpakai. |
| **LOW** | `admins/mixins.py:6-20` & `admins/models.py:227-262` | Mixin rusak tak terpakai & mismatch key `ParsedResume` | `AdminRequiredMixin` cek `roles == 'SUPER_ADMIN'` & redirect `'home'`; `create_from_parsed_data()` membaca key Indonesia (`nama_lengkap`) sedangkan `parse_resume()` menghasilkan key Inggris (`full_name`). |
| **LOW** | `users/urls.py:9-10` & `users/views.py:559,649,660` | Route ganda & view tanpa URL | `uploadcv/` didaftarkan dua kali; `check_analysis_status`, `dashboard_authenticated`, `uploadcv_page` tidak terhubung ke URL mana pun. |
| **LOW** | `requirements.txt` & `settings.py:91-92,207-237` | Dependensi & variabel lingkungan tak terpakai | Paket tanpa import (`torch`, `transformers`, `sentence-transformers`, `pyarrow`, `libsql-client`, duplikat `opencv-*`, `fuzzywuzzy` + `RapidFuzz`), variabel Turso, `NER_PP_EY1..3`, dan 22 key cadangan kosong. |
| **LOW** | `theme/static_src/` vs templates | Build pipeline Tailwind lokal tidak dipakai | Semua template memakai `https://cdn.tailwindcss.com` alih-alih `{% static 'css/dist/styles.css' %}`. |
