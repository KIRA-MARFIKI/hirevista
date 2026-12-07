# Informasi Tidak Penting / Aman Dibersihkan (HireVista)

Dokumen ini merangkum seluruh file, folder, konfigurasi, paket, dan artefak yang **tidak dipakai saat runtime produksi**, duplikat, legacy, atau berasal dari eksperimen lama. Path relatif di bawah mengacu pada `Hirevista\hirevista_project\` kecuali jika diawali `Hirevista\` atau `Uploading Project\`.

> [!NOTE]
> Daftar ini disusun dalam mode read-only berdasarkan audit kode dan sistem file. Tidak ada satu pun file yang dihapus saat penyusunan laporan ini.

---

## 1. Folder & File Duplikat / Kosong

| Path | Ukuran / Jumlah | Alasan Tidak Penting | Rekomendasi Tindakan |
|---|---|---|---|
| `Hirevista\.venv\` | ~11,81 MB | Virtual environment kosong yang hanya berisi `pip` (`pip-26.1.2`). Tidak dirujuk oleh `.vscode`, skrip proyek, maupun Git. | **Hapus dari disk** |
| `service\models\output_model\model-last\` | ~2,35 GB (`2.393,81 MB`) | Checkpoint terakhir hasil training spaCy. Aplikasi runtime hanya memuat `model-best`. | **Hapus dari disk** (atau arsipkan di luar repo) & **Abaikan di Git** |
| `service\models\id_fasttext_vectors\` | ~2,36 GB (`2.360,46 MB`) | Vektor dasar FastText untuk training (`train_ner_model.py:54,270`) dan inisialisasi config. Tidak dimuat oleh aplikasi saat runtime. | **Hapus dari disk** jika tidak melatih ulang model, & **Abaikan di Git** |
| `service\models\vectors\cc.id.300.vec.gz` | ~1,17 GB (`1.170,18 MB`) | Dataset mentah FastText bahasa Indonesia terkompresi. **0 referensi** di seluruh kode Python proyek. | **Hapus dari disk** & **Abaikan di Git** |
| `service\models\` (file training & dev lain) | ~4–8 MB (`1ner_train.*`, `1ner_dev.*`, `jsonl_data\`, `train_ner_model.py`, `convert_spacy.py`, `evaluate_model.py`, `config.cfg`, `training.log`) | Skrip dan korpus training/evaluasi offline untuk model spaCy NER, tidak dipanggil saat server Django/Celery berjalan. | **Abaikan di Git** (simpan terpisah jika masih dipakai riset model) |
| `app_name\` | ~0 MB (7 file scaffold) | Folder template app Django kosong (`models.py` 60 B, `views.py` 66 B). **Tidak terdaftar** di `INSTALLED_APPS`. | **Hapus dari disk** |
| `static\` | 0 B (0 file) | Folder statis kosong. Aset statis aktual berada di `theme\static\` dan hasil `collectstatic` di `staticfiles\`. | **Hapus dari disk** atau isi `.gitkeep` hanya jika memang diperlukan |
| `staticfiles\` | ~5,09 MB (170 file) | Hasil build otomatis `python manage.py collectstatic`. | **Abaikan di Git** (generate ulang saat deploy) |
| `media\cvs\` | ~0,83 MB (5 file PDF) | 5 file PDF CV lokal hasil uji unggah developer (`CV_ATS_Mubdi_Marfiki_Ikhsan_1*.pdf`). | **Hapus data tes dari disk** & **Abaikan di Git** |
| `admins\utils\x_folders_testing\` | ~13,09 MB (163 file) | Folder eksperimen & pengujian lama (`test_nlp.py`, `test_ml.py`, `test_ocr.py`, `test_full.py`, `verify_spacy_model.py`, `cv_samples\`, `ground_truth\`, `results\`, `.pytest_cache\`, log hingga 2,37 MB). Tidak dipakai runtime produksi. | **Hapus dari disk** atau pindahkan ke luar repo / **Abaikan di Git** |
| `admins\utils\dataset\` | ~12,05 MB (15.339 file) | Dataset training classifier (`cv\` 1.500 file, `non_cv\` 13.738 file) & tes (`cv_test\`, `non_cv_test\`). Hanya dibaca skrip offline `train_classifier.py`, `recalculate_*.py`, `diagnose_cv4_v2.py`, dan `users\tests.py`. | **Abaikan di Git** / pindahkan ke storage riset jika tidak re-training |
| `admins\utils\test_data\` & `admins\utils\test_results\` | ~0 MB (1 file JSON) | Artefak uji unit lama (`test_case_1.json`) dan folder kosong. | **Bersihkan saat refactor nanti** |
| `service\test_results\`, `service\eval_data\`, `service\test_model_spacy.py`, `service\test_ner.py` | ~32 KB kode + hasil JSON/TXT | Skrip evaluasi model spaCy offline (`test_model_spacy.py:143` bahkan masih merujuk path yang tidak ada: `trained_ner_model/model-last`) dan output evaluasi lama. | **Bersihkan saat refactor nanti** / **Abaikan di Git** |
| `Hirevista\.pytest_cache\` | ~0 MB | Cache lokal eksekusi `pytest`. | **Hapus dari disk** & **Abaikan di Git** |
| `node_modules\` & `theme\static_src\node_modules\` | ~3,76 MB + ~22,30 MB | Dependensi NPM lokal untuk build Tailwind/PostCSS. | **Abaikan di Git** (install ulang via `npm install` saat build CSS) |

---

## 2. File Log, Laporan Sementara, & Skrip Sekali Pakai di Root `hirevista_project\`

Seluruh file di bawah ini bukan bagian dari aplikasi Django/Celery saat produksi:

**A. File Log & Teks Debug:**
- `debug.log` (**~4,60 MB**, berisi log lama dari mesin sebelumnya `ASUS TUF F15`) — **Hapus dari disk & Abaikan di Git**
- `nlp_parser.log` (~675,18 KB) — **Hapus dari disk & Abaikan di Git**
- `cv_upload_errors.log` (~0,78 KB) — **Hapus dari disk & Abaikan di Git**
- `hirevista_project\api_test.log` (~0,13 KB) — **Hapus dari disk & Abaikan di Git**
- `users\x_test_user_run.log` (~537,58 KB, target `RotatingFileHandler` di `settings.py:262`) — **Hapus isi lama dari disk & Abaikan di Git**
- `users\error.txt` (~607,91 KB) — **Hapus dari disk & Abaikan di Git**
- `Hirevista\taks.txt` (~1,21 KB, catatan perintah terminal manual developer) — **Hapus dari disk** atau pindahkan ke dokumentasi pribadi

**B. Laporan & Hasil Evaluasi Sementara (Root `hirevista_project\`):**
- `cv_4_analysis_report.md` (~6,95 KB) & `root_cause_cv4_v2.md` (~9,85 KB) — investigasi kasus CV #4
- `cv4_detailed_diff.txt` (~6,36 KB), `cv4_raw_ocr_output.txt` (~1,33 KB), `cv_4_page1.png` (~277,55 KB) — artefak debug OCR CV #4
- `confusion_matrix_test_set_only.txt` (~1,27 KB), `final_metrics_table.md` (~2,84 KB), `metrics_results*.txt` (3 file, ~3,39 KB), `ner_eval_results.json` (~0,94 KB), `ner_evaluation_report.md` (~3,42 KB)
- `privacy_api_audit_report.md` (~8,51 KB), `prompt_template_report.md` (~13,16 KB), `reproducibility_details.md` (~15,10 KB)
- **Tindakan:** **Pindahkan ke arsip riset/skripsi** di luar folder deploy atau hapus dari root proyek.

**C. Skrip Diagnostik & Metrik Sekali Pakai:**
- `calculate_metrics.py` (~6,38 KB), `recalculate_confusion_matrix.py` (~6,21 KB), `recalculate_metrics.py` (~3,26 KB), `recalculate_metrics_raw_ocr.py` (~3,78 KB) — mayoritas memakai hard-coded path Windows absolut (`d:\mubdi\...`) dan membaca `admins\utils\dataset\` atau `x_folders_testing\`.
- `diagnose_cv4_v2.py` (~6,01 KB), `diff_cv4.py` (~6,79 KB), `inspect_cv4.py` (~0,90 KB) — skrip debug khusus `cv_4.pdf`.
- `test_api.py` (~45,58 KB) — skrip pengujian kuota/token API LLM secara manual.
- `admins\utils\prepare_cv_ats_creative_from_pdf.py` (~1,47 KB) & `admins\utils\train_classifier.py` (~3,51 KB) — utilitas persiapan dataset dan training classifier offline.
- **Tindakan:** **Hapus dari folder produksi** (atau pindahkan ke folder `scripts\archive\` di luar image deployment).

---

## 3. Konfigurasi, Paket, & Kode Legacy / Tidak Terpakai

**A. Sisa Integrasi Database Legacy (Turso / MySQL / LibSQL):**
- `settings.py:85-92` dan `.env:26-27` (`.env.example:21-22`): variabel `TURSO_DATABASE_URL` dan `TURSO_AUTH_TOKEN` tidak dipakai oleh satu baris kode pun (hanya komentar di `settings.py:86-90`).
- `env\Lib\site-packages\`: paket **`django_libsql` (`0.1.3`)** dan **`mysqlclient` (`2.2.8` / `MySQLdb`)** terpasang secara lokal di `env\`, namun memiliki **0 import** di seluruh kode HireVista.
- `requirements.txt:9`: mencantumkan `libsql-client>=0.3.0` meskipun tidak di-import di codebase.
- **Tindakan:** **Bersihkan saat refactor nanti** (hapus key Turso dari `.env`/`settings.py` dan uninstall `django_libsql`, `mysqlclient`, `libsql-client`).

**B. Key `.env` Cadangan di `settings.py` yang Tidak Diisi:**
- `settings.py:207-232` membaca 22 variabel cadangan (`BACKUP_GEMINI_API_KEY`, `BACKUP1_GEMINI_API_KEY`, `BACKUP2_GEMINI_API_KEY`, `GEMINI_API_KEY_1..7`, `TOGETHER_API_KEY`, `BACKUP_TOGETHER_API_KEY`, `BACKUP1_TOGETHER_API_KEY`, `BACKUP2_TOGETHER_API_KEY`, `TOGETHER_API_KEY1..4`, `BACKUP_TOGETHER_API_KEY1..4`).
- Seluruh 22 key tersebut **tidak ada di `.env`** dan **tidak pernah dibaca** oleh `nlp_full.py` maupun `users\gen_ai_chain.py` (hanya muncul kembali di skrip tes `test_api.py`).
- **Tindakan:** **Bersihkan saat refactor nanti**.

**C. Paket Duplikat, Deprecated, atau Tidak Terpakai di `requirements.txt`:**
- **Deprecated:** `google-generativeai>=0.8.0` (`requirements.txt:72`) telah berstatus end-of-life/deprecated oleh Google (menimbulkan `FutureWarning` setiap kali di-import di `nlp_full.py:14,90` dan `test_api.py:11`), seharusnya bermigrasi ke `google-genai`.
- **Duplikat fungsional:**
  - `opencv-python>=5.0.0` dan `opencv-python-headless>=5.0.0` (`requirements.txt:81-82`) tercantum bersamaan; untuk server web/worker headless cukup salah satu (`opencv-python-headless`).
  - `fuzzywuzzy>=0.18.0`, `python-Levenshtein>=0.27.0`, dan `RapidFuzz>=3.13.0` (`requirements.txt:90-92`) — hanya dipakai di skrip tes/recalculate (`x_folders_testing\test_nlp.py`, `test_ocr.py`, `recalculate_metrics.py`), tidak di kode runtime.
- **Tidak terpakai di kode Python proyek (0 hit import):** `torch`, `transformers`, `sentence-transformers`, `langchain` (core tetap dipakai via `langchain-core`, `langchain-google-genai`, `langchain-openai`), `langchain-community`, `langchain-huggingface`, `langchain-text-splitters`, `pyarrow`, `scipy`, `redis` (paket client Python tidak di-import langsung; hanya dipakai sebagai URL setting).
- **Sub-dependensi transitif ditulis eksplisit:** puluhan paket tingkat rendah (`asgiref`, `sqlparse`, `kombu`, `billiard`, `spacy-legacy`, `thinc`, `blis`, `cymem`, `preshed`, `murmurhash`, `catalogue`, `confection`, `wasabi`, `srsly`, `weasel`, `httpx`, `httpcore`, `h11`, `anyio`, `certifi`, `six`, dll.) dicantumkan flat sehingga menyulitkan upgrade paket utama.
- **Tindakan:** **Bersihkan saat refactor nanti** (pisah `requirements.txt` produksi vs `requirements-dev.txt` dan hapus paket mati).

**D. Temuan Teknis Minor (Code Smell / Duplikasi):**
- **Double model load di `admins\utils\nlp_full.py`:** `spacy.load(MODEL_PATH)` dipanggil **dua kali** saat modul di-import: pertama di `nlp_full.py:73` (dengan fallback `disable=[...]` di L81) dan ditimpa/dimuat ulang di `nlp_full.py:534`. Ini memakan waktu startup dan RAM ganda.
- **Duplikasi task Celery & error import di `admins\views.py`:** terdapat `admins\tasks.py` dan `users\tasks.py` yang sama-sama mendefinisikan `process_cv_task`; `admins\views.py:590` mengimpor dari `users.tasks`, sementara `admins\views.py:38-40` mengimpor simbol `extract_text_from_pdf`, `extract_text_from_docx`, dan `predict_is_cv` namun di baris 664–671 memanggil `extract_text` dan `predict` yang tidak cocok nama simbolnya.
- **Hard-coded path Poppler Windows:** `admins\utils\ocr_tesseract_only.py:58` mengunci `POPPLER_PATH = r'C:\poppler-24.08.0\Library\bin'`, yang akan gagal di container/server Linux saat deployment.
- **Tindakan:** **Bersihkan saat refactor nanti**.

---

## 4. Bloat di Riwayat Git Lama (`Uploading Project\.git`)

- **Lokasi & Ukuran:** Repositori Git berada di `Uploading Project\.git` (satu level di atas `Hirevista\`) dengan ukuran **~2,39 GB** (`2.388,8 MB`, `size-pack: 2,32 GiB`, 15.723 file tracked di `HEAD`).
- **Penyebab Pembengkakan:** Commit awal `98afdee` ("Convert Hirevista to normal folder") sempat memasukkan seluruh folder `service/models/` (54 file) ke dalam riwayat Git, antara lain:
  - `service/models/id_fasttext_vectors/vocab/vectors` (~`2.288,8 MB`)
  - `service/models/vectors/cc.id.300.vec.gz` (~`1.170,2 MB`)
  - `strings.json` model (~`42,1 MB` + `41,8 MB`), `tok2vec/model` (`32,8 MB` × 2), `key2row` (`26,6 MB`).
  - Selain itu, `HEAD` (`9cfe22d`) masih melacak `node_modules/` (1.139 file), `staticfiles/` (170 file), serta file log besar (`debug.log` 4,5 MB, `test_results.log` 2,3 MB).
- **Kebocoran Rahasia di Riwayat Git:** File **`Hirevista/hirevista_project/.env`** tercatat di commit `98afdee` hingga `HEAD` (`9cfe22d`). Walaupun saat ini berstatus staged delete (`D `) di working tree, penghapusannya belum di-commit dan seluruh isi rahasia (API key & connection string DB) tetap berada di riwayat commit lama.
- **Rekomendasi Tindakan:** Setelah model diunggah ke Hugging Face, seluruh kredensial yang pernah ter-commit wajib dirotasi, lalu lakukan **reset riwayat Git lewat orphan branch** (atau `git filter-repo`) dengan `.gitignore` aktif agar ukuran `.git` turun drastis dan `.env` serta artefak model benar-benar bersih dari history.
