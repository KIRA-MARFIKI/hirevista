import os
import fitz  # PyMuPDF

BASE_DIR = os.path.dirname(__file__)
PDF_DIR = os.path.join(BASE_DIR, 'pdf_input')
ATS_PDF_DIR = os.path.join(PDF_DIR, 'ats')
CREATIVE_PDF_DIR = os.path.join(PDF_DIR, 'creative')

DATASET_DIR = os.path.join(BASE_DIR, 'dataset')
CV_ATS_DIR = os.path.join(DATASET_DIR, 'cv_ats')
CV_CREATIVE_DIR = os.path.join(DATASET_DIR, 'cv_creative')
os.makedirs(CV_ATS_DIR, exist_ok=True)
os.makedirs(CV_CREATIVE_DIR, exist_ok=True)

def extract_text(pdf_path):
    text = ""
    try:
        doc = fitz.open(pdf_path)
        for page in doc:
            text += page.get_text()
        doc.close()
    except Exception as e:
        print(f"Gagal membaca {pdf_path}: {e}")
    return text

def convert_pdf_to_txt(input_folder, output_folder):
    for filename in os.listdir(input_folder):
        if filename.endswith('.pdf'):
            pdf_path = os.path.join(input_folder, filename)
            text = extract_text(pdf_path)
            txt_name = os.path.splitext(filename)[0] + '.txt'
            txt_path = os.path.join(output_folder, txt_name)
            with open(txt_path, 'w', encoding='utf-8') as f:
                f.write(text)
            print(f"✔ Saved: {txt_path}")

if __name__ == "__main__":
    print("=== ATS CV ===")
    convert_pdf_to_txt(ATS_PDF_DIR, CV_ATS_DIR)

    print("\n=== Creative CV ===")
    convert_pdf_to_txt(CREATIVE_PDF_DIR, CV_CREATIVE_DIR)

    print("\nSelesai menyimpan CV ATS & Creative.")
