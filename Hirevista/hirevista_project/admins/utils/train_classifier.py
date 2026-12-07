# hirevista_project/admins/utils/train_classifier.py
import logging
from pathlib import Path
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report

# Konfigurasi logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Path Konfigurasi
BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / 'dataset'
CLASSIFIER_DIR = BASE_DIR / 'classifier'

# Pastikan direktori untuk menyimpan model ada
CLASSIFIER_DIR.mkdir(exist_ok=True)

VECTORIZER_PATH = CLASSIFIER_DIR / 'vectorizer.pkl'
MODEL_PATH = CLASSIFIER_DIR / 'model.pkl'

def load_documents(folder_path: Path):
    """Memuat semua file .txt dari sebuah folder."""
    docs = []
    logging.info(f"Membaca file dari: {folder_path}")
    files = list(folder_path.rglob('*.txt'))
    if not files:
        logging.warning(f"Tidak ada file .txt yang ditemukan di {folder_path}")
        return docs

    for file_path in files:
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                docs.append(f.read())
        except Exception as e:
            logging.error(f"Gagal membaca {file_path}: {e}")
    logging.info(f"Selesai, {len(docs)} dokumen dimuat.")
    return docs

def main():
    """Fungsi utama untuk melatih dan mengevaluasi model."""
    logging.info("Memulai proses pelatihan model klasifikasi CV...")

    # 1. Memuat Dataset
    cv_docs = load_documents(DATASET_DIR / 'cv')
    non_cv_docs = load_documents(DATASET_DIR / 'non_cv')

    if not cv_docs or not non_cv_docs:
        logging.error("Dataset tidak lengkap. Pastikan folder 'cv' dan 'non_cv' berisi file.")
        return

    # Membuat label (1 untuk CV, 0 untuk Non-CV)
    labels = [1] * len(cv_docs) + [0] * len(non_cv_docs)
    all_docs = cv_docs + non_cv_docs

    # 2. Membagi Data menjadi Latih dan Uji
    logging.info("Membagi data menjadi set pelatihan dan validasi (80/20).")
    X_train, X_test, y_train, y_test = train_test_split(
        all_docs, labels, test_size=0.2, random_state=42, stratify=labels
    )

    # 3. Vectorization (TF-IDF)
    logging.info("Melakukan vectorization menggunakan TfidfVectorizer.")
    # Mengabaikan kata-kata yang sangat jarang atau sangat umum
    vectorizer = TfidfVectorizer(max_df=0.95, min_df=2, stop_words=None)
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)

    # 4. Melatih Model
    logging.info("Melatih model Logistic Regression...")
    # Menggunakan class_weight='balanced' untuk menangani ketidakseimbangan data
    model = LogisticRegression(class_weight='balanced', random_state=42, max_iter=1000)
    model.fit(X_train_vec, y_train)

    # 5. Evaluasi Model
    logging.info("Mengevaluasi performa model pada data validasi...")
    y_pred = model.predict(X_test_vec)
    print("\n--- Laporan Klasifikasi ---")
    print(classification_report(y_test, y_pred, target_names=['Non-CV', 'CV']))
    print("---------------------------\n")

    # 6. Menyimpan Model dan Vectorizer
    logging.info(f"Menyimpan vectorizer ke {VECTORIZER_PATH}")
    joblib.dump(vectorizer, VECTORIZER_PATH)

    logging.info(f"Menyimpan model ke {MODEL_PATH}")
    joblib.dump(model, MODEL_PATH)

    logging.info("Pelatihan selesai! Model baru telah disimpan.")

if __name__ == '__main__':
    main()
