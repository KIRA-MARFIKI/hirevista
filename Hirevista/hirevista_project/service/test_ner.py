import spacy
import os
import json
from pathlib import Path
from typing import Dict, List, Tuple

def test_full_cv(nlp):
    """Test model dengan format CV lengkap seperti data pelatihan"""
    print("\n=== Testing Full CV Format ===")
    
    # Contoh CV lengkap yang meniru format data pelatihan
    full_cv = """
    Budi Santoso
    budi.santoso@email.com
    +6281234567890
    https://www.linkedin.com/in/budisantoso
    Jalan Merdeka No. 123, Jakarta, DKI Jakarta 12345
    UNIVERSITAS INDONESIA
    PENGALAMAN bekerja sebagai Data Scientist di PT ABC (2020-sekarang)
    SKILL Python, Machine Learning, Data Analysis
    ORGANISASI PT ABC
    SERTIFIKAT Data Science Bootcamp Certificate
    """
    
    print("\nFull CV Input:")
    print(full_cv)
    
    doc = nlp(full_cv)
    
    if not doc.ents:
        print("Tidak ada entitas yang terdeteksi")
    else:
        print("\nEntitas yang terdeteksi:")
        for ent in doc.ents:
            print(f"- {ent.text} ({ent.label_})")

def test_training_samples(nlp):
    """Test dengan sampel langsung dari data pelatihan"""
    print("\n=== Testing Training Samples ===")
    
    # Contoh langsung dari data pelatihan
    training_samples = [
        {
            "text": "HimawanSimanjuntak\noliviahutagalung@ud.mil\n+6285565513084\nhttps://www.linkedin.com/in/suryatmiharto\nJalan Ciumbuleuit No. 05, Palangkaraya, Kalimantan Barat 37178\nBPVP KOTA PADANG\nPENGALAMAN bekerja sebagai Manufacturing engineer\nSKILL Energy manager, Designer, multimedia, Research officer, political party\nORGANISASI CV Haryanti (Persero) Tbk\nSERTIFIKAT ORGANISASI",
            "entities": [
                [0, 19, "FULL_NAME"],
                [20, 40, "EMAIL"],
                [41, 54, "PHONE"],
                [55, 100, "LINKEDIN"],
                [101, 160, "ADDRESS"],
                [161, 177, "EDUCATION"],
                [178, 241, "EXPERIENCE"],
                [242, 330, "SKILL"],
                [331, 369, "ORGANIZATION"],
                [370, 391, "CERTIFICATE"]
            ]
        }
    ]
    
    for sample in training_samples:
        print("\nSample from training data:")
        print(sample["text"])
        
        doc = nlp(sample["text"])
        
        if not doc.ents:
            print("\nTidak ada entitas yang terdeteksi")
        else:
            print("\nEntitas yang terdeteksi:")
            for ent in doc.ents:
                print(f"- {ent.text} ({ent.label_})")
            
            # Tampilkan entitas yang seharusnya terdeteksi
            print("\nEntitas yang seharusnya:")
            text = sample["text"]
            for start, end, label in sample["entities"]:
                entity_text = text[start:end]
                print(f"- {entity_text} ({label})")

def main():
    # Dapatkan path absolut ke model
    model_path = Path(__file__).parent / "models" / "output_model" / "model-best"
    print(f"Loading model from: {model_path}")

    # Pastikan path ada
    if not model_path.exists():
        print(f"Error: Model not found at {model_path}")
        print("Current working directory:", os.getcwd())
        print("Contents of models directory:", os.listdir(Path(__file__).parent / "models"))
        return

    try:
        # Muat model dengan konfigurasi yang benar
        print("Loading model...")
        nlp = spacy.load(model_path, exclude=["parser", "tagger", "lemmatizer"])
        print("Model loaded successfully!")
        
        # Test dengan format CV lengkap
        test_full_cv(nlp)
        
        # Test dengan sampel dari data pelatihan
        test_training_samples(nlp)
        
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()