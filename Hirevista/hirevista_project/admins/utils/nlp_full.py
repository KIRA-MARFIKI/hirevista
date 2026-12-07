# admins/utils/nlp_full.py
import os
import re
import json
import logging
import time
import argparse
import concurrent.futures
import sys
import tempfile
import traceback
import random
import requests
import google.generativeai as genai
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional, Union, Tuple, Literal
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from enum import Enum
import time
import spacy
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

# Inisialisasi logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('nlp_parser.log')
    ]
)
logger = logging.getLogger(__name__)

"""
============================================================
HiRevista AI Parsing Module - Section Legend
============================================================

Category Tags used throughout this file:
- [GENAI]        Generative AI / LLM orchestration and provider calls (Together, Gemini)
- [NLP]          Traditional NLP using spaCy and custom extractors
- [FALLBACK]     Heuristic/regex-based backup parsing
- [PIPELINE]     High-level orchestration of parsing flow and validation
- [TEST/UTIL]    Testing utilities, metrics, helpers, and generic utilities

This labeling is for documentation and maintainability only; it does not affect runtime behavior.
"""

# Load environment variables
load_dotenv()

# Import custom extractor
from .extractors import CVExtractor

# Define paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent  # Go up to hirevista_project root
MODEL_PATH = os.path.normpath(os.path.join(BASE_DIR, 'service', 'models', 'output_model', 'model-best'))

# Ensure the path uses forward slashes for spaCy compatibility
if os.name == 'nt':  # Windows
    MODEL_PATH = MODEL_PATH.replace('\\', '/')

# Initialize nlp_model as None
nlp_model = None

# Load the trained NER model if path exists
if os.path.exists(MODEL_PATH):
    try:
        # Load with custom vocab to avoid warnings
        nlp_model = spacy.load(MODEL_PATH)
        logging.info(f"Successfully loaded NER model from {MODEL_PATH}")
        logging.info(f"Pipeline components: {nlp_model.pipe_names}")
        logging.info(f"NER model labels: {nlp_model.get_pipe('ner').labels}")
    except Exception as e:
        logging.error(f"Failed to load NER model from {MODEL_PATH}: {e}")
        # Try loading with disabled components
        try:
            nlp_model = spacy.load(MODEL_PATH, disable=['tagger', 'parser', 'attribute_ruler', 'lemmatizer'])
            logging.info("Successfully loaded NER model with disabled components")
        except Exception as e2:
            logging.error(f"Also failed to load with disabled components: {e2}")
else:
    logging.error(f"Model path does not exist: {MODEL_PATH}")

# Try to import Gemini API
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    logging.warning("Google Generative AI library tidak tersedia. Install dengan: pip install google-generativeai")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
load_dotenv()

# ===== TESTING FRAMEWORK =====

@dataclass
class TestMetrics:
    """Data class for test metrics"""
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    true_positives: int = 0
    false_positives: int = 0
    false_negatives: int = 0

@dataclass
class TestResult:
    """Data class for individual test result"""
    file_name: str
    field: str
    metrics: TestMetrics
    execution_time: float
    status: str  # 'success', 'error', 'skip'
    error_message: Optional[str] = None

class NlpEvaluator:
    """[TEST/UTIL] Evaluate parser performance with metrics, fuzzy matching, and reporting"""
    
    # Field mappings for testing
    FIELD_MAPPINGS = {
        'full_name': ['nama', 'name', 'full_name'],
        'email': ['email', 'e-mail', 'surat elektronik'],
        'phone': ['telepon', 'phone', 'mobile', 'handphone', 'hp'],
        'address': ['alamat', 'address', 'lokasi'],
        'linkedin': ['linkedin', 'linkedin profile', 'linkedin url'],
        'education': ['pendidikan', 'riwayat pendidikan', 'education'],
        'experience': ['pengalaman', 'pengalaman kerja', 'work experience'],
        'skill': ['keahlian', 'keterampilan', 'skills', 'kemampuan'],
        'certificate': ['sertifikat', 'sertifikasi', 'certification'],
        'organization': ['organisasi', 'himpunan', 'ukm', 'organization']
    }
    
    def __init__(self, test_data_dir: Union[str, Path], results_dir: Optional[Union[str, Path]] = None):
        """Initialize the evaluator with test data directory"""
        self.test_data_dir = Path(test_data_dir)
        self.results_dir = Path(results_dir) if results_dir else self.test_data_dir.parent / 'results'
        self.results_dir.mkdir(exist_ok=True)
        
        # Setup logging
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)
        
        # Initialize CV Extractor
        try:
            # Load model path from environment or use default
            model_path = os.getenv('SPACY_MODEL_PATH', None)
            self.extractor = CVExtractor(model_path)
            self.logger.info("Successfully initialized CV Extractor")
        except Exception as e:
            self.logger.error(f"Failed to initialize CV Extractor: {e}")
            raise
    
    def _calculate_metrics(self, predicted: Any, expected: Any, field: str) -> TestMetrics:
        """Calculate precision, recall, and F1 score for a field"""
        metrics = TestMetrics()
        
        # Normalize field names
        field = field.lower()
        
        try:
            # Handle different field types
            if field in ['full_name', 'email', 'phone', 'address', 'linkedin']:
                # String comparison for single-value fields
                pred_str = str(predicted.get(field, '')).strip().lower()
                exp_str = str(expected.get(field, '')).strip().lower()
                
                if not exp_str:  # If no expected value, skip
                    return metrics
                    
                metrics.total = 1
            
            if field == 'skill':
                # Enhanced skill comparison with fuzzy matching
                if not isinstance(pred_data, list):
                    pred_data = []
                if not isinstance(exp_data, list):
                    exp_data = []
            metrics.precision = metrics.true_positives / (metrics.true_positives + metrics.false_positives) \
                if (metrics.true_positives + metrics.false_positives) > 0 else 0
                
            metrics.recall = metrics.true_positives / (metrics.true_positives + metrics.false_negatives) \
                if (metrics.true_positives + metrics.false_negatives) > 0 else 0
                
            metrics.f1_score = 2 * (metrics.precision * metrics.recall) / (metrics.precision + metrics.recall) \
                if (metrics.precision + metrics.recall) > 0 else 0
                
        except Exception as e:
            self.logger.error(f"Error calculating metrics for {field}: {e}")
            
        return metrics
    
    def _is_match(self, pred: str, exp: str, field: str) -> bool:
        """Check if predicted value matches expected value with field-specific rules"""
        pred = str(pred).strip().lower()
        exp = str(exp).strip().lower()
        
        # Exact match
        if pred == exp:
            return True
            
        # Email: compare normalized versions
        if field == 'email':
            return pred.replace('.', '') == exp.replace('.', '')
            
        # Phone: compare digits only
        if field == 'phone':
            pred_digits = ''.join(c for c in pred if c.isdigit())
            exp_digits = ''.join(c for c in exp if c.isdigit())
            return pred_digits == exp_digits
            
        # Name: check if one is contained in the other
        if field == 'full_name':
            return pred in exp or exp in pred
            
        # For other fields, check for significant overlap
        pred_words = set(pred.split())
        exp_words = set(exp.split())
        
        # At least 50% of words should match
        if not pred_words or not exp_words:
            return False
            
        overlap = len(pred_words.intersection(exp_words))
        min_overlap = min(len(pred_words), len(exp_words)) * 0.5
        
        return overlap >= min_overlap
    
    def _calculate_string_similarity(self, str1: str, str2: str) -> float:
        """Calculate similarity between two strings using fuzzy matching."""
        if not str1 or not str2:
            return 0.0
        
        str1 = str1.lower().strip()
        str2 = str2.lower().strip()
        
        if str1 == str2:
            return 1.0
        
        # Simple fuzzy matching - check if one contains the other
        if str1 in str2 or str2 in str1:
            return 0.8
        
        # Check word overlap
        words1 = set(str1.split())
        words2 = set(str2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def _calculate_education_similarity(self, pred: dict, exp: dict) -> float:
        """Calculate similarity between education entries."""
        scores = []
        
        # Compare institution
        inst_pred = str(pred.get('institusi', '')).strip()
        inst_exp = str(exp.get('institusi', '')).strip()
        if inst_pred and inst_exp:
            scores.append(self._calculate_string_similarity(inst_pred, inst_exp))
        
        # Compare degree
        degree_pred = str(pred.get('gelar', '')).strip()
        degree_exp = str(exp.get('gelar', '')).strip()
        if degree_pred and degree_exp:
            scores.append(self._calculate_string_similarity(degree_pred, degree_exp))
        
        # Compare major
        major_pred = str(pred.get('jurusan', '')).strip()
        major_exp = str(exp.get('jurusan', '')).strip()
        if major_pred and major_exp:
            scores.append(self._calculate_string_similarity(major_pred, major_exp))
        
        return max(scores) if scores else 0.0
    
    def _calculate_experience_similarity(self, pred: dict, exp: dict) -> float:
        """Calculate similarity between experience entries."""
        scores = []
        
        # Compare position
        pos_pred = str(pred.get('posisi', '')).strip()
        pos_exp = str(exp.get('posisi', '')).strip()
        if pos_pred and pos_exp:
            scores.append(self._calculate_string_similarity(pos_pred, pos_exp))
        
        # Compare organization
        org_pred = str(pred.get('organisasi', '')).strip()
        org_exp = str(exp.get('organisasi', '')).strip()
        if org_pred and org_exp:
            scores.append(self._calculate_string_similarity(org_pred, org_exp))
        
        return max(scores) if scores else 0.0
    
    def _calculate_organization_similarity(self, pred: dict, exp: dict) -> float:
        """Calculate similarity between organization entries."""
        scores = []
        
        # Compare organization name
        name_pred = str(pred.get('nama_organisasi', '')).strip()
        name_exp = str(exp.get('nama_organisasi', '')).strip()
        if name_pred and name_exp:
            scores.append(self._calculate_string_similarity(name_pred, name_exp))
        
        # Compare position
        pos_pred = str(pred.get('posisi', '')).strip()
        pos_exp = str(exp.get('posisi', '')).strip()
        if pos_pred and pos_exp:
            scores.append(self._calculate_string_similarity(pos_pred, pos_exp))
        
        return max(scores) if scores else 0.0
    
    def _calculate_certificate_similarity(self, pred: dict, exp: dict) -> float:
        """Calculate similarity between certificate entries."""
        scores = []
        
        # Compare certificate name
        name_pred = str(pred.get('nama', '')).strip()
        name_exp = str(exp.get('nama', '')).strip()
        if name_pred and name_exp:
            scores.append(self._calculate_string_similarity(name_pred, name_exp))
        
        # Compare issuer
        issuer_pred = str(pred.get('penerbit', '')).strip()
        issuer_exp = str(exp.get('penerbit', '')).strip()
        if issuer_pred and issuer_exp:
            scores.append(self._calculate_string_similarity(issuer_pred, issuer_exp))
        
        return max(scores) if scores else 0.0
    
    def _normalize_list(self, items: Any) -> List[str]:
        """Normalize list items for comparison"""
        if not items:
            return []
            
        if isinstance(items, str):
            return [items.strip().lower()]
            
        if isinstance(items, (list, tuple, set)):
            return [str(item).strip().lower() for item in items if item]
            
        return [str(items).strip().lower()]
    


    def run_tests(self, parallel: bool = False, max_workers: int = 4) -> List[TestResult]:
        """Run all test cases"""
        self.logger.info("Starting NLP parser tests...")
        
        if not self.test_data_dir.exists():
            self.logger.error(f"Test data directory not found: {self.test_data_dir}")
            return []
            
        test_files = list(self.test_data_dir.glob("*.json"))
        if not test_files:
            self.logger.warning(f"No test files found in {self.test_data_dir}")
            return []
            
        if parallel:
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_file = {executor.submit(self._run_single_test, f): f for f in test_files}
                results = []
                for future in concurrent.futures.as_completed(future_to_file):
                    result = future.result()
                    if result:
                        results.extend(result)
            return results
        else:
            results = []
            for test_file in test_files:
                results.extend(self._run_single_test(test_file))
            return results
    
    def _run_single_test(self, test_file: Path) -> List[TestResult]:
        """Run a single test case using the main parse_resume function"""
        results = []
        test_name = test_file.stem  # Get filename without extension
        try:
            # Load test data
            with open(test_file, 'r', encoding='utf-8') as f:
                test_data = json.load(f)
            
            # Extract input and expected output
            input_data = test_data.get('input', {})
            expected = test_data.get('expected', {})
            
            # Get text content
            if isinstance(input_data, dict) and 'text_content' in input_data:
                text_content = input_data['text_content']
            else:
                # Fallback to file reading
                input_path = input_data if isinstance(input_data, str) else ''
                try:
                    with open(input_path, 'r', encoding='utf-8') as f:
                        text_content = f.read()
                except Exception as e:
                    self.logger.error(f"Failed to read input file: {e}")
                    text_content = ""
            
            # Process with the main parse_resume function (includes LLM + spaCy + fallbacks)
            start_time = time.time()
            try:
                # Create temporary file for parse_resume function
                with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as temp_file:
                    temp_file.write(text_content)
                    temp_file_path = temp_file.name
                
                # Use the main parse_resume function with all optimizations
                parsed_raw = parse_resume(temp_file_path, use_llm=True, nlp_model=nlp_model)
                
                # Transform to match Indonesian test format
                parsed = _transform_to_test_format(parsed_raw) if parsed_raw else {}
                
                # Clean up temp file
                os.unlink(temp_file_path)
                
                status = 'success'
                error_msg = None
            except Exception as e:
                parsed = {}
                status = 'error'
                error_msg = str(e)
            
            execution_time = time.time() - start_time
            
            # Calculate metrics for each field
            for field, expected_value in expected.items():
                # Fix: pass the entire parsed dict and expected dict to _calculate_metrics
                metrics = self._calculate_metrics(parsed if parsed else {}, {field: expected_value}, field)
                
                result = TestResult(
                    file_name=test_name,
                    field=field,
                    metrics=metrics,
                    execution_time=execution_time,
                    status=status,
                    error_message=error_msg
                )
                results.append(result)
                
        except Exception as e:
            self.logger.error(f"Error running test {test_file}: {e}")
            results.append(TestResult(
                file_name=str(test_file),
                field='all',
                metrics=TestMetrics(),
                execution_time=0,
                status='error',
                error_message=str(e)
            ))
            
        return results
    
    def generate_report(self, results: List[TestResult], output_file: Optional[Path] = None) -> Dict[str, Any]:
        """Generate a test report"""
        if not output_file:
            output_file = self.results_dir / f"test_report_{int(time.time())}.json"
            
        # Calculate aggregate metrics
        report = {
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            'total_tests': len(results),
            'success': sum(1 for r in results if r.status == 'success'),
            'errors': sum(1 for r in results if r.status == 'error'),
            'fields': {},
            'results': [asdict(r) for r in results]
        }
        
        # Calculate metrics by field
        field_metrics = defaultdict(list)
        for result in results:
            if result.status == 'success':
                field_metrics[result.field].append(result.metrics)
                
        for field, metrics_list in field_metrics.items():
            report['fields'][field] = {
                'precision': sum(m.precision for m in metrics_list) / len(metrics_list),
                'recall': sum(m.recall for m in metrics_list) / len(metrics_list),
                'f1_score': sum(m.f1_score for m in metrics_list) / len(metrics_list),
                'test_count': len(metrics_list)
            }
            
        # Save report
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
            
        self.logger.info(f"Test report saved to {output_file}")
        return report

# ===== API KEY HANDLING =====
# Groq API key
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

GROQ_API_KEYS: List[str] = [
    k for k in [GROQ_API_KEY] if k
]

# Gemini keys list (belum dipakai di modul ini, tapi disiapkan untuk masa depan)
GEMINI_API_KEYS: List[Dict[str, str]] = []

# Helper function to add keys with source info
def _add_key(key_value: Optional[str], key_name: str) -> None:
    if key_value:
        GEMINI_API_KEYS.append({
            'value': key_value,
            'source': key_name,
            'status': 'active',
            'last_checked': None,
            'model': 'gemini-1.5-pro'  # Latest Gemini model
        })

# Add single Gemini API key
_add_key(os.getenv("GEMINI_API_KEY"), "GEMINI_API_KEY")

# Log loaded keys
logging.info(f"Loaded {len(GEMINI_API_KEYS)} Gemini API keys:")
for idx, key in enumerate(GEMINI_API_KEYS, 1):
    logging.info(f"   {idx}. {key['source']}: {key['value'][:5]}...{key['value'][-4:]}")

if not GROQ_API_KEYS:
    logging.warning("Semua GROQ_API_KEY kosong – LLM parsing akan dilewati.")

GROQ_API_URL_LLM = "https://api.groq.com/openai/v1/chat/completions"

nlp_model = None
try:
    nlp_model = spacy.load(MODEL_PATH)
    logging.info(f"Model spaCy berhasil dimuat dari: {MODEL_PATH}")
except Exception as e:
    logging.error(f"Gagal memuat model spaCy dari {MODEL_PATH}: {e}.")

class EducationItem(BaseModel):
    institution: Optional[str] = None; degree: Optional[str] = None; major: Optional[str] = None; start_date: Optional[str] = None; end_date: Optional[str] = None; gpa: Optional[float] = None
class ExperienceItem(BaseModel):
    position: Optional[str] = None; organization: Optional[str] = None; start_date: Optional[str] = None; end_date: Optional[str] = None; description: Optional[str] = None
class CertificateItem(BaseModel):
    name: Optional[str] = None; issuer: Optional[str] = None; date: Optional[str] = None
class OrganizationItem(BaseModel):
    name: Optional[str] = None; position: Optional[str] = None; start_date: Optional[str] = None; end_date: Optional[str] = None; description: Optional[str] = None
class Resume(BaseModel):
    full_name: Optional[str] = None
    email: List[str] = Field(default_factory=list)
    phone: List[str] = Field(default_factory=list)
    address: Optional[str] = None
    linkedin: Optional[str] = None
    skill: List[str] = Field(default_factory=list)
    experience: List[Union[ExperienceItem, str]] = Field(default_factory=list)
    education: List[Union[EducationItem, str]] = Field(default_factory=list)
    certificate: List[Union[CertificateItem, str]] = Field(default_factory=list)
    organization: List[Union[OrganizationItem, str]] = Field(default_factory=list)
    other_information: List[str] = Field(default_factory=list)

def get_gemini_system_prompt() -> str:
    """Get enhanced system prompt for Gemini API with Indonesian field schema"""
    return """You are an expert CV/Resume parser with 99% accuracy. Extract ALL information from the CV text and return it in JSON format with these exact field names:

{
  "full_name": "string - Full name of the person",
  "email": ["list of email addresses"],
  "phone": ["list of phone numbers"],
  "address": "string - Complete address",
  "linkedin": "string - LinkedIn profile URL (single string, not array)",
  "skill": ["list of skills - extract ALL skills mentioned"],
  "education": [
    {
      "institusi": "string - Institution/University name",
      "gelar": "string - Degree/title (S1, S2, Sarjana, Master, etc.)",
      "jurusan": "string - Major/field of study",
      "periode": "string - Time period (e.g., 2018-2022)",
      "gpa": "string - GPA if available"
    }
  ],
  "experience": [
    {
      "posisi": "string - Job position/title",
      "organisasi": "string - Company/organization name",
      "periode": "string - Time period (e.g., 2020-2023)",
      "deskripsi": ["list of job descriptions and responsibilities"]
    }
  ],
  "organization": [
    {
      "nama_organisasi": "string - Organization name",
      "posisi": "string - Position/role in organization",
      "periode": "string - Time period",
      "deskripsi": ["list of activities and descriptions"]
    }
  ],
  "certificate": [
    {
      "nama": "string - Certificate name",
      "penerbit": "string - Issuing organization",
      "tanggal": "string - Date issued"
    }
  ],
  "other_information": ["any other relevant information"]
}

CRITICAL EXTRACTION RULES:
1. Return ONLY valid JSON, no additional text or markdown
2. Use Indonesian field names EXACTLY as shown above
3. Extract ALL education entries - don't miss any schools/universities
4. Extract ALL work experience entries - don't miss any jobs
5. Extract ALL organizations/volunteer work - don't miss any
6. Extract ALL certificates/certifications - don't miss any
7. For linkedin field: return single string, NOT array
8. For skills: extract ALL skills, technologies, programming languages mentioned
9. Be extremely thorough - missing data reduces accuracy
10. If a field is not found, use empty string "" or empty array []

EXAMPLE EXTRACTION PATTERNS:
- Education: "Universitas Indonesia" → institusi: "Universitas Indonesia"
- Experience: "Software Engineer at Google" → posisi: "Software Engineer", organisasi: "Google"
- Skills: "Python, Java, React" → skill: ["Python", "Java", "React"]
- Certificate: "AWS Certified" → nama: "AWS Certified"

Extract EVERYTHING - your accuracy target is 88%+"""

def get_llama_system_prompt(text: str) -> Tuple[str, str]:
    """[GENAI] Generate system and user prompts for Together/Llama model."""
    schema = Resume.model_json_schema()
    schema_json_string = json.dumps(schema, indent=2)

    system_prompt = f"""
Anda adalah AI perekrut ahli yang sangat teliti dalam mem-parsing CV menjadi format JSON.
TUGAS ANDA: Ekstrak informasi dari Teks CV di bawah ini dan format menjadi objek JSON yang valid dan mematuhi skema di bawah ini dengan SANGAT KETAT.

**SKEMA JSON WAJIB:**
```json
{schema_json_string}
```

**ATURAN KRITIS (HARUS DIIKUTI):**
1.  **KEPATUHAN SKEMA 100%**: Output HARUS berupa objek JSON tunggal yang valid dan benar-benar sesuai dengan struktur dan tipe data dalam skema di atas.
2.  **TIPE DATA ADALAH HUKUM**:
    - Field yang didefinisikan sebagai `string` (contoh: `description`, `institution`, `degree`) HARUS berupa string. Jika informasinya tidak ada, gunakan `null` atau string kosong `""`. JANGAN PERNAH gunakan list kosong `[]` untuk field string.
    - Field yang didefinisikan sebagai `list` (contoh: `skill`, `email`, `phone`) HARUS berupa list. Jika tidak ada informasi, gunakan list kosong `[]`. JANGAN PERNAH gunakan `null` atau string `""` untuk field list.
    - Untuk `education`, `experience`, `certificate`, `organization`, jika ada beberapa entri, buat list of objects. Jika tidak ada, gunakan list kosong `[]`.
3.  **EKSTRAKSI CERDAS**:
    - `full_name`: Ekstrak nama lengkap kandidat.
    - `email` & `phone`: Ekstrak semua alamat email dan nomor telepon yang valid.
    - `address`: Ekstrak alamat lengkap jika ada.
    - `linkedin`: Temukan URL profil LinkedIn.
    - `education`: Tangkap semua riwayat pendidikan formal.
    - `experience`: Tangkap semua pengalaman kerja.
    - `skill`: Ekstrak daftar keterampilan teknis dan non-teknis. Pisahkan setiap skill.
    - `certificate`: Daftar semua sertifikasi yang dimiliki.
    - `organization`: Daftar semua pengalaman organisasi.
4.  **HINDARI HALUSINASI**: Jika suatu informasi tidak ada di CV, JANGAN mengarang. Gunakan `null`, string kosong `""`, atau list kosong `[]` sesuai tipe datanya.
5.  **OUTPUT HANYA JSON**: Jangan sertakan teks atau penjelasan lain sebelum atau sesudah blok JSON. Respons Anda harus bisa langsung di-parse sebagai JSON.
"""
    user_prompt = f"**TEKS CV UNTUK DI-PARSE:**\n\n```text\n{text}\n```"
    return system_prompt, user_prompt

def get_gemini_system_prompt() -> str:
    """[GENAI] Generate system prompt for Gemini with strict JSON schema."""
    schema = Resume.model_json_schema()
    schema_json_string = json.dumps(schema, indent=2)

    return f"""
Anda adalah AI yang sangat patuh dan ahli dalam menghasilkan output JSON yang presisi. Tugas Anda adalah mengekstrak informasi dari teks CV yang diberikan oleh pengguna dan mengubahnya menjadi objek JSON yang valid. Output Anda HARUS dan HANYA BOLEH berupa JSON yang sesuai dengan skema berikut. Jangan menambahkan komentar, penjelasan, atau karakter apa pun di luar blok JSON.

**JSON Schema:**
```json
{schema_json_string}
```
"""

def _try_llm_provider(provider: Literal['groq', 'gemini'], text: str) -> Optional[Dict[str, Any]]:
    """[GENAI] Call specified LLM provider (Groq or Gemini) and return structured data JSON."""
    if provider == 'groq':
        if not GROQ_API_KEYS:
            logger.warning("No Groq API keys configured.")
            return None
        
        system_prompt, user_prompt = get_llama_system_prompt(text)
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": "", # Will be set in the loop
            "Content-Type": "application/json"
        }
        data = {
            "model": "llama-3.3-70b-versatile",
            "max_tokens": 4096,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "response_format": {"type": "json_object"}
        }

        for i, key in enumerate(GROQ_API_KEYS, 1):
            logger.info(f"Attempting Groq API with key {i}/{len(GROQ_API_KEYS)}")
            headers["Authorization"] = f"Bearer {key}"
            try:
                response = requests.post(url, headers=headers, json=data, timeout=120)
                response.raise_for_status()
                logger.info("Successfully received response from Groq.")
                return response.json()['choices'][0]['message']['content']
            except requests.exceptions.RequestException as e:
                logger.warning(f"Groq request failed for key {i}: {e}")
                if e.response and e.response.status_code == 402:
                    logger.error(f"Key {i} has a payment issue (402 Payment Required).")
                continue # Try next key
        logger.error("All Groq API keys failed.")
        return None

    elif provider == 'gemini':
        if not GEMINI_API_KEYS or not GEMINI_AVAILABLE:
            logger.warning("Gemini API keys not configured or library not installed.")
            return None

        system_prompt = get_gemini_system_prompt()
        user_prompt = f"**CV TEXT TO PARSE:**\n\n```text\n{text}\n```"
        full_prompt = f"{system_prompt}\n\n{user_prompt}"

        for key_info in GEMINI_API_KEYS:
            api_key = key_info['value']  # Fix: use 'value' instead of 'key'
            logger.info(f"Attempting Gemini API with key from source: {key_info['source']}")
            try:
                genai.configure(api_key=api_key)
                model = genai.GenerativeModel(
                    model_name="gemini-1.5-pro",  # Latest Gemini model
                    generation_config={
                        "temperature": 0.0,
                        "response_mime_type": "application/json",
                    }
                )
                response = model.generate_content(full_prompt)
                logger.info("Successfully received response from Gemini.")
                return json.loads(response.text)
            except Exception as e:
                logger.error(f"Gemini request failed for key {key_info['source']}: {e}")
                continue # Try next key
        logger.error("All Gemini API keys failed.")
        return None

    return None


def _get_llm_structured_data(text: str) -> Optional[Dict[str, Any]]:
    """[GENAI][PIPELINE] Try Groq → fallback to Gemini for structured extraction (legacy entry point)."""
    logger.info("Using _get_llm_structured_data for structured extraction...")
    
    # Try Groq API first
    groq_result = _try_llm_provider('groq', text)
    if groq_result:
        try:
            if isinstance(groq_result, str):
                return json.loads(groq_result)
            return groq_result
        except json.JSONDecodeError:
            logger.warning("Groq API returned invalid JSON, trying Gemini...")
    
    # Fallback to Gemini API
    logger.info("Falling back to Gemini API for structured extraction...")
    gemini_result = _try_llm_provider('gemini', text)
    if gemini_result:
        return gemini_result
    
    logger.error("Both Groq and Gemini APIs failed for structured extraction")
    return None


def _transform_to_test_format(data: Dict[str, Any]) -> Dict[str, Any]:
    """Transform parser output to match Indonesian test data format with enhanced extraction"""
    transformed = {}
    
    # Direct field mappings
    for field in ['full_name', 'email', 'phone', 'address', 'linkedin', 'skill', 'other_information']:
        if field in data:
            transformed[field] = data[field]
    
    # Transform education with Indonesian field names - Enhanced extraction
    if 'education' in data and data['education']:
        transformed['education'] = []
        for edu in data['education']:
            if isinstance(edu, dict):
                # Extract institution from various possible fields
                institusi = (edu.get('institusi') or edu.get('institution') or 
                           edu.get('institusi', '') or edu.get('university', '') or 
                           edu.get('school', '') or '').strip()
                
                # Extract degree/gelar
                gelar = (edu.get('gelar') or edu.get('degree') or 
                        edu.get('title', '') or '').strip()
                
                # Extract major/jurusan
                jurusan = (edu.get('jurusan') or edu.get('major') or 
                          edu.get('program_studi', '') or '').strip()
                
                # Extract periode
                periode = edu.get('periode', '')
                if not periode:
                    start = edu.get('start_date', '')
                    end = edu.get('end_date', '')
                    if start or end:
                        periode = f"{start} - {end}".strip(' -')
                
                if institusi or gelar or jurusan:  # Only add if we have some data
                    transformed_edu = {
                        'institusi': institusi,
                        'gelar': gelar,
                        'jurusan': jurusan,
                        'periode': periode,
                        'gpa': edu.get('gpa'),
                        'program_studi': jurusan,
                        'jenjang': 'Sarjana' if 'sarjana' in gelar.lower() else 'Master' if 'master' in gelar.lower() else ''
                    }
                    transformed['education'].append(transformed_edu)
            elif isinstance(edu, str) and edu.strip():
                # Convert string to education dict
                transformed_edu = {
                    'institusi': edu.strip(),
                    'gelar': '',
                    'jurusan': '',
                    'periode': '',
                    'gpa': None,
                    'program_studi': '',
                    'jenjang': ''
                }
                transformed['education'].append(transformed_edu)
    else:
        transformed['education'] = []
    
    # Transform experience with Indonesian field names - Enhanced extraction
    if 'experience' in data and data['experience']:
        transformed['experience'] = []
        for exp in data['experience']:
            if isinstance(exp, dict):
                # Extract position
                posisi = (exp.get('posisi') or exp.get('position') or 
                         exp.get('title', '') or exp.get('job_title', '') or '').strip()
                
                # Extract organization
                organisasi = (exp.get('organisasi') or exp.get('organization') or 
                             exp.get('company', '') or exp.get('employer', '') or '').strip()
                
                # Extract periode
                periode = exp.get('periode', '')
                if not periode:
                    start = exp.get('start_date', '')
                    end = exp.get('end_date', '')
                    if start or end:
                        periode = f"{start} - {end}".strip(' -')
                
                # Extract description
                desc = exp.get('deskripsi', [])
                if not isinstance(desc, list):
                    desc = [str(desc)] if desc else []
                if not desc and exp.get('description'):
                    desc = [exp.get('description')]
                
                if posisi or organisasi:  # Only add if we have some data
                    transformed_exp = {
                        'posisi': posisi,
                        'organisasi': organisasi,
                        'periode': periode,
                        'deskripsi': desc
                    }
                    transformed['experience'].append(transformed_exp)
            elif isinstance(exp, str) and exp.strip():
                # Convert string to experience dict
                transformed_exp = {
                    'posisi': exp.strip(),
                    'organisasi': '',
                    'periode': '',
                    'deskripsi': []
                }
                transformed['experience'].append(transformed_exp)
    else:
        transformed['experience'] = []
    
    # Transform organization with Indonesian field names - Enhanced extraction
    if 'organization' in data and data['organization']:
        transformed['organization'] = []
        for org in data['organization']:
            if isinstance(org, dict):
                # Extract organization name
                nama_org = (org.get('nama_organisasi') or org.get('name') or 
                           org.get('organization', '') or org.get('org_name', '') or '').strip()
                
                # Extract position
                posisi = (org.get('posisi') or org.get('position') or 
                         org.get('role', '') or '').strip()
                
                # Extract periode
                periode = org.get('periode', '')
                if not periode:
                    start = org.get('start_date', '')
                    end = org.get('end_date', '')
                    if start or end:
                        periode = f"{start} - {end}".strip(' -')
                
                # Extract description
                desc = org.get('deskripsi', [])
                if not isinstance(desc, list):
                    desc = [str(desc)] if desc else []
                if not desc and org.get('description'):
                    desc = [org.get('description')]
                
                if nama_org:  # Only add if we have organization name
                    transformed_org = {
                        'nama_organisasi': nama_org,
                        'posisi': posisi,
                        'periode': periode,
                        'deskripsi': desc
                    }
                    transformed['organization'].append(transformed_org)
            elif isinstance(org, str) and org.strip():
                transformed_org = {
                    'nama_organisasi': org.strip(),
                    'posisi': None,
                    'periode': None,
                    'deskripsi': []
                }
                transformed['organization'].append(transformed_org)
    else:
        transformed['organization'] = []
    
    # Transform certificate with Indonesian field names - Enhanced extraction
    if 'certificate' in data and data['certificate']:
        transformed['certificate'] = []
        for cert in data['certificate']:
            if isinstance(cert, dict):
                # Extract certificate name
                nama = (cert.get('nama') or cert.get('name') or 
                       cert.get('title', '') or cert.get('certificate', '') or '').strip()
                
                # Extract issuer
                penerbit = (cert.get('penerbit') or cert.get('issuer') or 
                           cert.get('issued_by', '') or cert.get('organization', '') or '').strip()
                
                # Extract date
                tanggal = (cert.get('tanggal') or cert.get('date') or 
                          cert.get('issued_date', '') or '').strip()
                
                if nama:  # Only add if we have certificate name
                    transformed_cert = {
                        'nama': nama,
                        'penerbit': penerbit,
                        'tanggal': tanggal
                    }
                    transformed['certificate'].append(transformed_cert)
            elif isinstance(cert, str) and cert.strip():
                transformed_cert = {
                    'nama': cert.strip(),
                    'penerbit': '',
                    'tanggal': ''
                }
                transformed['certificate'].append(transformed_cert)
    else:
        transformed['certificate'] = []
    
    return transformed

def _clean_and_validate_final_data(data: Dict[str, Any]) -> Dict[str, Any]:
    cleaned_data = data.copy()

    # Clean email field - ensure it's a list
    if 'email' in cleaned_data:
        if isinstance(cleaned_data['email'], str):
            cleaned_data['email'] = [cleaned_data['email']]
        elif not isinstance(cleaned_data['email'], list):
            cleaned_data['email'] = []

    # Clean phone field - ensure it's a list
    if 'phone' in cleaned_data:
        if isinstance(cleaned_data['phone'], str):
            cleaned_data['phone'] = [cleaned_data['phone']]
        elif not isinstance(cleaned_data['phone'], list):
            cleaned_data['phone'] = []

    # Clean linkedin field - ensure it's a string or None
    if 'linkedin' in cleaned_data:
        if isinstance(cleaned_data['linkedin'], list):
            cleaned_data['linkedin'] = cleaned_data['linkedin'][0] if cleaned_data['linkedin'] else None
        elif not isinstance(cleaned_data['linkedin'], str):
            cleaned_data['linkedin'] = None

    # Clean skill field - ensure it's a list
    if 'skill' in cleaned_data:
        if isinstance(cleaned_data['skill'], str):
            # Split comma-separated skills
            cleaned_data['skill'] = [s.strip() for s in cleaned_data['skill'].split(',') if s.strip()]
        elif not isinstance(cleaned_data['skill'], list):
            cleaned_data['skill'] = []

    # Clean complex nested fields
    for field in ['education', 'experience', 'organization', 'certificate']:
        if field in cleaned_data:
            if not isinstance(cleaned_data[field], list):
                cleaned_data[field] = []
            # Ensure each item in the list is a dict
            cleaned_items = []
            for item in cleaned_data[field]:
                if isinstance(item, dict):
                    cleaned_items.append(item)
                elif isinstance(item, str) and item.strip():
                    # Convert string to basic dict structure
                    if field == 'education':
                        cleaned_items.append({'institusi': item, 'gelar': '', 'jurusan': '', 'periode': ''})
                    elif field == 'experience':
                        cleaned_items.append({'posisi': item, 'organisasi': '', 'periode': '', 'deskripsi': []})
                    elif field == 'organization':
                        cleaned_items.append({'nama_organisasi': item, 'posisi': '', 'periode': '', 'deskripsi': []})
                    elif field == 'certificate':
                        cleaned_items.append({'nama': item, 'penerbit': '', 'tanggal': ''})
            cleaned_data[field] = cleaned_items

    # Fix GPA parsing for education items
    for edu in cleaned_data.get('education', []):
        if isinstance(edu, dict) and 'gpa' in edu and edu['gpa'] is not None:
            gpa_str = str(edu['gpa']).strip()
            # Handle formats like "3.52/4.00" or "3.52 / 4.00"
            if '/' in gpa_str:
                try:
                    gpa_part = gpa_str.split('/')[0].strip()
                    edu['gpa'] = float(gpa_part)
                except (ValueError, IndexError):
                    edu['gpa'] = None
            else:
                try:
                    edu['gpa'] = float(gpa_str)
                except ValueError:
                    edu['gpa'] = None

    if cleaned_data.get('skill'):
        cleaned_skills = set()
        for item in cleaned_data['skill']:
            parts = re.split(r'\s*[,;\n\t|]\s*|\s*•\s*', str(item))
            for part in parts:
                cleaned_part = re.sub(r'^[()\[\].,:;]+|[()\[\].,:;]+$', '', part.strip()).strip()
                if 2 <= len(cleaned_part) <= 50:
                    cleaned_skills.add(cleaned_part)
        cleaned_data['skill'] = sorted(list(cleaned_skills))
    
    raw_phones = cleaned_data.get('phone', [])
    cleaned_phones = set()
    for p in raw_phones:
        p_clean = re.sub(r'\D', '', str(p))
        if p_clean.startswith('0'): cleaned_phones.add('+62' + p_clean[1:])
        elif p_clean.startswith('62'): cleaned_phones.add('+' + p_clean)
        elif len(p_clean) > 9: cleaned_phones.add('+' + p_clean)
    cleaned_data['phone'] = sorted(list(cleaned_phones))
    
    return cleaned_data

def _fallback_manual_parse(text: str) -> Dict[str, Any]:
    """[FALLBACK] Enhanced regex/pattern-based parsing as last resort."""
    logger.warning("Using manual fallback parsing - this should rarely happen with your excellent spaCy model")
    
    data = {
        "full_name": None,
        "email": [],
        "phone": [],
        "address": None,
        "linkedin": None,
        "skill": [],
        "other_information": [],
        "education": [],
        "experience": [],
        "certificate": [],
        "organization": []
    }
    
    # Extract emails with better pattern
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    data["email"] = list(set(re.findall(email_pattern, text)))
    
    # Extract phone numbers (Indonesian format) with better cleaning
    phone_pattern = r'(?:\+62|62|0)[\s\-]?8[1-9][0-9]{6,11}'
    phones = re.findall(phone_pattern, text)
    cleaned_phones = []
    for phone in phones:
        clean_phone = re.sub(r'\D', '', phone)
        if clean_phone.startswith('0'):
            clean_phone = '+62' + clean_phone[1:]
        elif clean_phone.startswith('62'):
            clean_phone = '+' + clean_phone
        elif len(clean_phone) > 9:
            clean_phone = '+62' + clean_phone
        cleaned_phones.append(clean_phone)
    data["phone"] = list(set(cleaned_phones))
    
    # Extract LinkedIn URLs with better formatting
    linkedin_pattern = r'(?:https?:\/\/)?(?:www\.)?linkedin\.com\/in\/[a-zA-Z0-9\-]+'
    linkedin_matches = re.findall(linkedin_pattern, text, re.IGNORECASE)
    if linkedin_matches:
        linkedin_url = linkedin_matches[0]
        if not linkedin_url.startswith('http'):
            linkedin_url = 'https://' + linkedin_url
        data["linkedin"] = linkedin_url
    
    # Enhanced skill extraction with more comprehensive keywords
    skill_keywords = [
        # Programming languages
        "python", "javascript", "java", "c++", "c#", "php", "ruby", "go", "rust", "kotlin", "swift", "dart",
        "typescript", "scala", "r", "matlab", "perl", "shell", "bash", "powershell",
        
        # Web technologies
        "html", "css", "react", "angular", "vue", "node.js", "django", "flask", "express", "laravel",
        "bootstrap", "tailwind", "jquery", "webpack", "sass", "less",
        
        # Databases
        "sql", "mysql", "postgresql", "mongodb", "redis", "elasticsearch", "sqlite", "oracle",
        "cassandra", "dynamodb",
        
        # Cloud & DevOps
        "git", "docker", "kubernetes", "aws", "azure", "gcp", "jenkins", "gitlab", "github",
        "terraform", "ansible", "vagrant", "linux", "ubuntu", "centos",
        
        # Data & AI
        "machine learning", "deep learning", "ai", "data science", "tensorflow", "pytorch", "pandas",
        "numpy", "scikit-learn", "jupyter", "tableau", "power bi", "excel",
        
        # Design & Office
        "photoshop", "figma", "sketch", "illustrator", "indesign", "canva", "powerpoint", "word",
        "autocad", "solidworks", "blender",
        
        # Other technical skills
        "api", "rest", "graphql", "microservices", "agile", "scrum", "kanban", "jira", "confluence"
    ]
    
    text_lower = text.lower()
    found_skills = []
    for skill in skill_keywords:
        if skill.lower() in text_lower:
            found_skills.append(skill)
    data["skill"] = found_skills
    
    # Enhanced name extraction
    name_patterns = [
        r'(?:nama|name)\s*:?\s*([A-Z][a-zA-Z\s]{2,50})',
        r'^([A-Z][a-zA-Z\s]{2,50})(?:\n|$)',  # First line if it looks like a name
        r'CV\s+([A-Z][a-zA-Z\s]{2,50})',
        r'Resume\s+([A-Z][a-zA-Z\s]{2,50})'
    ]
    
    for pattern in name_patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            potential_name = match.group(1).strip()
            # Validate it looks like a real name
            if len(potential_name.split()) >= 2 and not any(char.isdigit() for char in potential_name):
                data["full_name"] = potential_name
                break
    
    # Enhanced education extraction
    education_patterns = [
        r'(S[1-3]|D[3-4]|SMK|SMA|Sarjana|Diploma|Magister|Doktor)\s+([A-Za-z\s]+)\s*,?\s*([A-Za-z\s]+(?:Universitas|Institut|Sekolah|Politeknik)[A-Za-z\s]*)\s*,?\s*(\d{4})',
        r'(Universitas|Institut|Sekolah|Politeknik)\s+([A-Za-z\s]+)\s*,?\s*(S[1-3]|D[3-4]|Sarjana|Diploma)\s*,?\s*(\d{4})'
    ]
    
    for pattern in education_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            if len(match) >= 3:
                data["education"].append({
                    "degree": match[0],
                    "major": match[1] if len(match) > 1 else None,
                    "institution": match[2] if len(match) > 2 else None,
                    "end_date": match[3] if len(match) > 3 else None
                })
    
    # Enhanced experience extraction
    experience_patterns = [
        r'(Software Engineer|Developer|Programmer|Analyst|Manager|Coordinator|Staff|Intern)\s+(?:at\s+|di\s+)?([A-Za-z\s&.,]+)\s*(?:\(|\-|\|)?\s*(\d{4})\s*(?:\-|to|sampai|hingga)\s*(\d{4}|sekarang|present)',
        r'([A-Za-z\s]+(?:Engineer|Developer|Programmer|Analyst|Manager|Coordinator|Staff|Intern))\s*\n([A-Za-z\s&.,]+)\s*\n(\d{4})\s*\-\s*(\d{4}|sekarang)'
    ]
    
    for pattern in experience_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE | re.MULTILINE)
        for match in matches:
            if len(match) >= 3:
                data["experience"].append({
                    "position": match[0].strip(),
                    "organization": match[1].strip() if len(match) > 1 else None,
                    "start_date": match[2] if len(match) > 2 else None,
                    "end_date": match[3] if len(match) > 3 else None
                })
    
    return data

def _parse_with_spacy(text: str) -> Dict[str, Any]:
    """[NLP] Parse resume text using the loaded custom spaCy model (99.88% F1) with improved text processing."""
    if not nlp_model:
        logging.error("Model spaCy tidak dimuat, parsing dengan spaCy dilewati.")
        return {}

    try:
        # Clean and normalize the text
        text = re.sub(r'\s+', ' ', text).strip()
        logging.info(f"Processing text with spaCy model (99.88% F1-score) - {len(text)} characters")
        
        # Process the text with spaCy
        doc = nlp_model(text)
        
        # Initialize results with default empty values
        results = {
            'full_name': None,
            'email': [],
            'phone': [],
            'address': None,
            'linkedin': None,
            'skill': [],
            'experience': [],
            'education': [],
            'certificate': [],
            'organization': [],
            'other_information': []
        }
        
        # Use CVExtractor for better structured extraction
        cv_extractor = CVExtractor(nlp_model=nlp_model)
        extracted_data = cv_extractor.process_resume(text)
        
        # Merge extracted data with results
        for key, value in extracted_data.items():
            if key in results and value is not None:
                results[key] = value
        
        logging.info(f"spaCy parsing completed for: {results.get('full_name', 'Unknown')}")
        return results
        
    except Exception as e:
        logging.error(f"Error in spaCy parsing: {e}")
        return {}

def run_nlp_tests(test_data_dir: Optional[str] = None, output_file: Optional[str] = None, 
                parallel: bool = False, max_workers: int = 4) -> Dict[str, Any]:
    """[TEST/UTIL]
    Run NLP/LLM parser tests and generate a report.
    
    Args:
        test_data_dir: Directory containing test JSON files
        output_file: Path to save the test report
        parallel: Whether to run tests in parallel
        max_workers: Maximum number of parallel workers
        
    Returns:
        Dictionary with test results and metrics
    """
    evaluator = NlpEvaluator(Path(test_data_dir) if test_data_dir else None)
    results = evaluator.run_tests(parallel=parallel, max_workers=max_workers)
    report = evaluator.generate_report(results, Path(output_file) if output_file else None)
    return report

def parse_resume(
    file_path: Union[str, Path], 
    use_llm: bool = True, 
    model_path: str = MODEL_PATH, 
    nlp_model: Optional[spacy.language.Language] = None
) -> Dict[str, Any]:
    """
    [PIPELINE][GENAI][NLP][FALLBACK] Main function to parse a resume from a file path or raw text.
    
    Args:
        file_path (Union[str, Path]): Path to the resume file or raw text of the resume.
        use_llm (bool): Whether to attempt parsing with LLM first.
        model_path (str): Path to the spaCy model (used if nlp_model is not provided).
        nlp_model (Optional[spacy.language.Language]): Pre-loaded spaCy model instance.

    Returns:
        Dict[str, Any]: A dictionary containing the extracted resume data.
    """

    # Prioritize the pre-loaded model, otherwise check the global model
    if not nlp_model:
        # As a fallback, check if the globally loaded model in this file exists
        from .nlp_full import nlp_model as global_nlp_model
        if not global_nlp_model:
            error_msg = "Model NER tidak dapat dimuat. Silakan coba lagi nanti."
            logging.error(error_msg)
            return {"error": error_msg}
        nlp_model = global_nlp_model

    text = ""
    # Periksa apakah input adalah path file yang ada atau teks mentah
    try:
        input_path = Path(file_path)
        if input_path.is_file():
            try:
                text = input_path.read_text(encoding='utf-8', errors='replace').strip()
            except UnicodeDecodeError:
                text = input_path.read_text(encoding='latin-1', errors='replace').strip()
            except Exception as e:
                error_msg = f"Gagal membaca file: {input_path.name}"
                logging.error(f"Gagal membaca file {input_path}: {e}")
                return {"error": error_msg}
        else:
            # Asumsikan input adalah teks mentah
            text = str(file_path)
    except (TypeError, OSError) as e:
        # Tangani kasus di mana file_path bukan string/path-like yang valid
        text = str(file_path)
        logging.warning(f"Input diperlakukan sebagai teks mentah karena bukan path yang valid: {e}")

    if not text or len(text) < 50:
        error_msg = "Konten CV tidak valid atau terlalu pendek."
        logging.warning(f"Teks input tidak memadai: {text[:100]}...")
        return {"error": error_msg}

    try:
                
        if len(text) < 50:
            error_msg = "Konten CV terlalu pendek. Pastikan file berisi teks yang cukup."
            logging.warning(f"Text content from {file_path} is too short.")
            return {"error": error_msg}
            
        # Add debug logging for input text (first 200 chars)
        logging.debug(f"Processing text (first 200 chars): {text[:200]}...")
        
        # Try LLM parsing first if enabled
        if use_llm:
            llm_data = None
            try:
                # 1. Try Groq (Llama) first
                logger.info("Attempting LLM parsing with Groq (Llama)...")
                llm_data_str = _try_llm_provider('groq', text)
                
                if llm_data_str and isinstance(llm_data_str, str):
                    try:
                        llm_data = json.loads(llm_data_str)
                        logger.info("Successfully parsed JSON from Groq response.")
                    except json.JSONDecodeError:
                        logger.warning("Groq output was not valid JSON. Falling back to Gemini.")
                        llm_data = None # Force fallback
                elif llm_data_str: # It might already be a dict
                    llm_data = llm_data_str

                # 2. Fallback to Gemini if Groq failed
                if not llm_data:
                    logger.info("Groq provider failed or returned invalid data, falling back to Gemini provider.")
                    try:
                        llm_data = _try_llm_provider('gemini', text)
                        if llm_data:
                            logger.info("Successfully received response from Gemini fallback.")
                    except Exception as gemini_error:
                        logger.error(f"Gemini fallback also failed: {gemini_error}")

                # 3. Process the data if we got any
                if llm_data and not llm_data.get('error'):
                    logging.info("Successfully parsed with LLM, now validating and structuring...")
                    cleaned_data = _clean_and_validate_final_data(llm_data)
                    try:
                        validated_resume = Resume.model_validate(cleaned_data)
                        result = validated_resume.model_dump(exclude_none=True)
                        logging.info(f"Successfully validated LLM data for: {result.get('full_name', 'Unknown')}")
                        return result
                    except ValidationError as e:
                        logging.warning(f"LLM data failed Pydantic validation: {e}. Falling back to spaCy.")
                else:
                     logging.warning("All LLM providers failed or returned empty data, falling back to spaCy.")
            except Exception as e:
                logging.error(f"An unexpected error occurred during LLM parsing: {e}. Falling back to spaCy.", exc_info=True)
            
        # Fallback to CVExtractor parsing (using your excellent spaCy model)
        try:
            logger.info("Falling back to spaCy-based CVExtractor (99.88% F1-score model)...")
            # Initialize our optimized extractor, passing the pre-loaded model if available
            cv_extractor = CVExtractor(model_path=model_path, nlp_model=nlp_model)
            # Process the text using the extractor
            extracted_data = cv_extractor.process_resume(text)
            logging.info(f"CVExtractor processed successfully for: {extracted_data.get('full_name', 'Unknown')}")

            cleaned_data = _clean_and_validate_final_data(extracted_data)
            
            # Convert to Pydantic model if possible
            try:
                validated_resume = Resume.model_validate(cleaned_data)
                result = validated_resume.model_dump(exclude_none=True)
                logging.info(f"Successfully parsed resume with spaCy model: {result.get('full_name', 'Unknown')}")
                return result
            except ValidationError as e:
                logging.warning(f"Validation warning: {e}")
                # Return cleaned data even if Pydantic validation fails
                logging.info("Returning cleaned data despite validation warning")
                return cleaned_data
                
        except Exception as e:
            logging.error(f"Error in spaCy parsing: {e}")
            # If spaCy fails, try manual parsing as last resort
            try:
                logger.warning("spaCy parsing failed, falling back to manual parsing...")
                manual_data = _fallback_manual_parse(text)
                if manual_data:
                    logging.info("Fallback to manual parsing succeeded")
                    return manual_data
                raise  # Re-raise if manual parsing also fails
            except Exception as manual_e:
                error_msg = f"Gagal memproses CV: {str(manual_e)}"
                logging.error(f"All parsing methods failed: {manual_e}", exc_info=True)
                return {"error": error_msg}
            
    except Exception as e:
        error_msg = f"Terjadi kesalahan tak terduga: {str(e)}"
        logging.error(f"Unexpected error in parse_resume: {e}", exc_info=True)
        return {"error": error_msg}