"""
Modul untuk mengekstrak informasi dari teks CV dengan akurasi tinggi.
"""
import re
import os
from typing import Dict, List, Optional
import spacy
from pathlib import Path
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CVExtractor:
    """Kelas utama untuk ekstraksi informasi CV dengan akurasi tinggi."""

    def __init__(self, model_path: Optional[str] = None, nlp_model: Optional[spacy.language.Language] = None):
        """
        Inisialisasi dengan model spaCy.
        Jika `nlp_model` disediakan, gunakan model tersebut. Jika tidak, muat dari `model_path`.

        Args:
            model_path (Optional[str]): Path ke model spaCy untuk dimuat (jika nlp_model tidak ada).
            nlp_model (Optional[spacy.language.Language]): Instance model spaCy yang sudah dimuat.
        """
        if nlp_model:
            self.nlp = nlp_model
        else:
            self.nlp = self._load_spacy_model(model_path)
        
        self._compile_regex_patterns()
        self._init_skill_keywords()

    def _load_spacy_model(self, model_path: Optional[str]) -> spacy.language.Language:
        """Fungsi pembantu untuk memuat model spaCy dengan strategi fallback."""
        # Dapatkan path model default dari environment variable atau gunakan path yang sudah ditentukan
        # Bangun path absolut ke model dari lokasi file ini
        # __file__ -> .../admins/utils/extractors.py
        # Path(__file__).resolve().parents[2] -> .../admins/
        # Bergabung dengan 'service/models/output/model-best'
        base_path = Path(__file__).resolve().parents[2] # Naik ke hirevista_project
        default_model_path_str = os.getenv('SPACY_MODEL_PATH', 'service/models/output_model/model-best')
        default_model_path = base_path / default_model_path_str

        final_model_path = model_path if model_path else default_model_path

        try:
            if Path(final_model_path).exists():
                logger.info(f"Memuat model spaCy dari: {final_model_path}")
                nlp = spacy.load(final_model_path)
            else:
                raise FileNotFoundError(f"Model path tidak ditemukan di {final_model_path}")

            # Pastikan sentencizer ada untuk beberapa fungsi
            if 'sentencizer' not in nlp.pipe_names:
                nlp.add_pipe('sentencizer')
            
            return nlp
        
        except Exception as e:
            logger.error(f"Gagal memuat model spaCy dari '{final_model_path}': {e}")
            logger.warning("Menggunakan model kosong (blank) sebagai fallback terakhir.")
            nlp = spacy.blank('id')
            nlp.add_pipe('sentencizer')
            return nlp

    def _compile_regex_patterns(self):
        """Kompilasi semua pola regex untuk performa yang lebih baik."""
        self.email_regex = re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', re.IGNORECASE)
        self.phone_pattern = re.compile(r'(\+62|0)8[1-9][0-9]{7,10}')
        self.full_name_pattern = re.compile(r'^(?:[A-Z][a-z]{1,4}\.\s)?(?:[A-Z][a-zA-Z\'\-]+(?:\s+[A-Z][a-zA-Z\'\-]+){1,4})', re.IGNORECASE)
        self.linkedin_regex = re.compile(r'(?:https?:\/\/)?(?:www\.)?linkedin\.com\/in\/[\w-]+\/?', re.IGNORECASE)
        self.year_pattern = re.compile(r'((?:20\d{2}|\d{2})(?:\s*[-–]\s*(?:20\d{2}|\d{2}|sekarang|now|present|saat\s*ini))?)', re.IGNORECASE)
        self.education_header_pattern = re.compile(r'(pendidikan|education|riwayat pendidikan|latar belakang pendidikan)', re.IGNORECASE)
        self.institution_pattern = re.compile(r'^(?:Universitas|Institut|Sekolah(?:\sTinggi)?|Politeknik|Akademi|SMK|SMA|MAN|SMAN|Madrasah(?:\sAliyah)?)[\w\s,.()-]+$', re.IGNORECASE | re.MULTILINE)
        self.degree_pattern = re.compile(r'\b(Sarjana|Diploma|Magister|Doktor|S\.?S\.|S\.?Pd\.|S\.?E\.|S\.?H\.|S\.?T\.|S\.?Kom\.|S\.?Ag\.|S\.Ikom\.|S\.Psi\.|M\.?M\.|M\.?Ag\.|M\.?Sc\.|Ph\.?D|SMA|SMK|D3|S1|S2|S3)[\w\s.]*', re.IGNORECASE)

    def _init_skill_keywords(self):
        """Inisialisasi daftar skill yang dikenali."""
        self.skill_keywords = {
            'python', 'java', 'javascript', 'typescript', 'php', 'c#', 'c++', 'go', 'ruby', 'swift', 'kotlin',
            'html', 'css', 'react', 'angular', 'vue', 'django', 'flask', 'laravel', 'node.js', 'express', 'spring',
            'sql', 'mysql', 'postgresql', 'mongodb', 'redis', 'docker', 'kubernetes', 'aws', 'gcp', 'azure',
            'git', 'svn', 'jira', 'scrum', 'agile', 'figma', 'adobe xd', 'sketch', 'photoshop', 'illustrator',
            'data analysis', 'machine learning', 'deep learning', 'tensorflow', 'pytorch', 'scikit-learn', 'pandas',
            'numpy', 'matplotlib', 'seaborn', 'power bi', 'tableau', 'excel', 'communication', 'teamwork',
            'problem solving', 'leadership', 'project management', 'ui/ux', 'rest api', 'graphql'
        }

    def extract_full_name(self, doc: 'spacy.tokens.Doc') -> Optional[str]:
        """Ekstrak nama lengkap dari teks, prioritaskan NER lalu Regex."""
        # First try with FULL_NAME label (from your excellent spaCy model)
        for ent in doc.ents:
            if ent.label_ == 'FULL_NAME':
                return ent.text.strip()
        
        # Fallback to PERSON label
        for ent in doc.ents:
            if ent.label_ == 'PERSON':
                return ent.text.strip()
        
        # Final fallback to regex
        match = self.full_name_pattern.search(doc.text)
        if match:
            return match.group(0).strip()

        return None

    def extract_email(self, doc: 'spacy.tokens.Doc') -> List[str]:
        """Ekstrak alamat email dengan validasi."""
        emails = []
        # First try NER extraction
        for ent in doc.ents:
            if ent.label_ == 'EMAIL':
                emails.append(ent.text.strip())
        
        # Fallback to regex if no NER results
        if not emails:
            emails = self.email_regex.findall(doc.text)
        
        return list(set(emails))  # Remove duplicates

    def extract_phone(self, doc: 'spacy.tokens.Doc') -> List[str]:
        """Ekstrak nomor telepon dengan format Indonesia."""
        phones = []
        # First try NER extraction
        for ent in doc.ents:
            if ent.label_ == 'PHONE':
                phones.append(ent.text.strip())
        
        # Fallback to regex if no NER results
        if not phones:
            phones = self.phone_pattern.findall(doc.text)
        
        return list(set(phones))  # Remove duplicates

    def extract_linkedin(self, doc: 'spacy.tokens.Doc') -> Optional[str]:
        """Ekstrak profil LinkedIn dengan format yang bersih."""
        # First try NER extraction
        for ent in doc.ents:
            if ent.label_ == 'LINKEDIN':
                return ent.text.strip()
        
        # Fallback to regex
        match = self.linkedin_regex.search(doc.text)
        return match.group(0) if match else None

    def extract_skills(self, doc: 'spacy.tokens.Doc') -> List[str]:
        """Ekstrak daftar skill dari teks dengan pendekatan hybrid."""
        skills = set()
        
        # First try NER extraction (prioritize your excellent spaCy model)
        for ent in doc.ents:
            if ent.label_ == 'SKILL':
                # Split multiple skills if they're in one entity
                skill_text = ent.text.strip()
                # Handle comma-separated skills in one entity
                skill_parts = re.split(r'[,;|•\n\t]+', skill_text)
                for part in skill_parts:
                    clean_skill = part.strip()
                    if len(clean_skill) > 1:
                        skills.add(clean_skill)

        # Enhance with keyword matching if needed
        text_lower = doc.text.lower()
        for skill in self.skill_keywords:
            if skill.lower() in text_lower:
                skills.add(skill)

        return sorted(list(skills))

    def extract_address(self, doc: 'spacy.tokens.Doc') -> Optional[str]:
        """Ekstrak alamat dari teks menggunakan NER."""
        for ent in doc.ents:
            if ent.label_ == 'ADDRESS':
                return ent.text.strip()
        return None

    def extract_certificate(self, doc: 'spacy.tokens.Doc') -> List[Dict]:
        """Ekstrak sertifikat menggunakan NER model yang excellent."""
        certificates = []
        processed_texts = set()
        
        for ent in doc.ents:
            if ent.label_ == 'CERTIFICATE':
                cert_text = ent.text.strip()
                if cert_text in processed_texts:
                    continue
                
                # Parse certificate information
                lines = cert_text.split('\n')
                cert_name = lines[0].strip() if lines else cert_text
                
                # Try to extract issuer and date
                issuer = None
                date = None
                
                for line in lines[1:]:
                    line = line.strip()
                    # Look for date patterns
                    date_match = re.search(r'\b(20\d{2}|\d{1,2}[/-]\d{1,2}[/-]20\d{2})', line)
                    if date_match and not date:
                        date = date_match.group(0)
                    # Remaining text could be issuer
                    elif not issuer and line and not date_match:
                        issuer = line
                
                certificates.append({
                    'name': cert_name,
                    'issuer': issuer,
                    'date': date
                })
                processed_texts.add(cert_text)
        
        return certificates

    def extract_organization(self, doc: 'spacy.tokens.Doc') -> List[Dict]:
        """Ekstrak organisasi menggunakan NER model yang excellent."""
        organizations = []
        processed_texts = set()
        
        for ent in doc.ents:
            if ent.label_ == 'ORGANIZATION':
                org_text = ent.text.strip()
                if org_text in processed_texts:
                    continue
                
                # Parse organization information
                lines = org_text.split('\n')
                org_name = lines[0].strip() if lines else org_text
                
                # Try to extract position and dates
                position = None
                start_date = None
                end_date = None
                description = None
                
                for line in lines[1:]:
                    line = line.strip()
                    # Look for date patterns
                    date_match = re.search(r'\b(20\d{2})\s*[-–]\s*(20\d{2}|sekarang|present)', line, re.IGNORECASE)
                    if date_match and not start_date:
                        start_date = date_match.group(1)
                        end_date = date_match.group(2)
                    # Look for position keywords
                    elif any(keyword in line.lower() for keyword in ['ketua', 'anggota', 'sekretaris', 'bendahara', 'koordinator', 'staff']):
                        position = line
                    elif not description and line:
                        description = line
                
                organizations.append({
                    'name': org_name,
                    'position': position,
                    'start_date': start_date,
                    'end_date': end_date,
                    'description': description
                })
                processed_texts.add(org_text)
        
        return organizations

    def extract_education(self, doc: 'spacy.tokens.Doc') -> List[Dict]:
        """Ekstrak informasi pendidikan menggunakan NER dengan fallback Regex."""
        educations = []
        processed_texts = set()
        
        # Use your excellent spaCy model first
        for ent in doc.ents:
            if ent.label_ == 'EDUCATION':
                block_text = ent.text.strip()
                if block_text in processed_texts:
                    continue
                
                institution, degree, duration = self._parse_education_block(block_text)
                if institution:
                    # Enhanced education parsing
                    education_item = {
                        'institution': institution,
                        'degree': degree,
                        'major': None,  # Will be enhanced
                        'start_date': None,
                        'end_date': None,
                        'gpa': None
                    }
                    
                    # Try to extract more details from the block
                    lines = block_text.split('\n')
                    for line in lines:
                        line = line.strip()
                        # Look for major/field of study
                        if any(keyword in line.lower() for keyword in ['jurusan', 'prodi', 'program studi', 'major', 'field']):
                            education_item['major'] = line
                        # Look for GPA
                        gpa_match = re.search(r'(?:gpa|ipk)\s*:?\s*(\d+\.?\d*)', line, re.IGNORECASE)
                        if gpa_match:
                            try:
                                education_item['gpa'] = float(gpa_match.group(1))
                            except ValueError:
                                pass
                    
                    # Parse duration into start/end dates
                    if duration:
                        date_parts = re.findall(r'20\d{2}', duration)
                        if len(date_parts) >= 2:
                            education_item['start_date'] = date_parts[0]
                            education_item['end_date'] = date_parts[1]
                        elif len(date_parts) == 1:
                            education_item['end_date'] = date_parts[0]
                    
                    educations.append(education_item)
                    processed_texts.add(block_text)
        
        return educations

    def _parse_education_block(self, block: str) -> tuple:
        """Fungsi helper untuk mem-parsing satu blok teks pendidikan."""
        institution, degree, duration = None, None, None
        lines = block.strip().split('\n')
        
        if not lines:
            return None, None, None

        # Coba cari institusi, gelar, dan durasi dari blok
        inst_match = self.institution_pattern.search(block)
        institution = inst_match.group(0).strip() if inst_match else lines[0].strip()

        deg_match = self.degree_pattern.search(block)
        degree = deg_match.group(0).strip() if deg_match else None
        
        year_match = self.year_pattern.search(block)
        duration = year_match.group(0).strip() if year_match else None

        return institution, degree, duration

    def extract_experience(self, doc: 'spacy.tokens.Doc') -> List[Dict]:
        """Ekstrak pengalaman kerja menggunakan NER model yang excellent."""
        experiences = []
        processed_texts = set()
        
        # Use your excellent spaCy model
        for ent in doc.ents:
            if ent.label_ == 'EXPERIENCE':
                block_text = ent.text.strip()
                if block_text in processed_texts:
                    continue
                
                # Enhanced experience parsing
                lines = block_text.split('\n')
                position = lines[0].strip() if lines else block_text
                organization = None
                start_date = None
                end_date = None
                description = []
                
                # Parse each line for different components
                for i, line in enumerate(lines[1:], 1):
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Look for date patterns first
                    date_match = re.search(r'\b(20\d{2}|\d{1,2}/20\d{2})\s*[-–]\s*(20\d{2}|\d{1,2}/20\d{2}|sekarang|present|saat ini)', line, re.IGNORECASE)
                    if date_match and not start_date:
                        start_date = date_match.group(1)
                        end_date = date_match.group(2)
                        continue
                    
                    # Look for single year
                    year_match = re.search(r'\b20\d{2}\b', line)
                    if year_match and not start_date and not any(char.isalpha() for char in line.replace(year_match.group(0), '')):
                        start_date = year_match.group(0)
                        continue
                    
                    # If no organization yet and this looks like a company name
                    if not organization and i <= 3:  # Company usually in first few lines
                        # Check if it's likely a company (contains common company indicators)
                        if any(indicator in line.lower() for indicator in ['pt', 'cv', 'ltd', 'inc', 'corp', 'company', 'perusahaan', 'tbk']):
                            organization = line
                            continue
                        # Or if it's a proper noun without dates
                        elif not re.search(r'\d{4}', line) and line[0].isupper():
                            organization = line
                            continue
                    
                    # Everything else is description
                    description.append(line)
                
                if position:
                    experiences.append({
                        'position': position,
                        'organization': organization,
                        'start_date': start_date,
                        'end_date': end_date,
                        'description': '\n'.join(description) if description else None
                    })
                    processed_texts.add(block_text)
        
        return experiences
    
    def _normalize_text(self, text: str) -> str:
        """Membersihkan dan menormalkan teks input."""
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = re.sub(r'[ \t]+', ' ', text).strip()
        return text

    def process_resume(self, text: str) -> Dict:
        """Proses lengkap ekstraksi CV dengan semua field."""
        normalized_text = self._normalize_text(text)
        doc = self.nlp(normalized_text)

        return {
            'full_name': self.extract_full_name(doc),
            'email': self.extract_email(doc),
            'phone': self.extract_phone(doc),
            'linkedin': self.extract_linkedin(doc),
            'skills': self.extract_skills(doc),
            'address': self.extract_address(doc),
            'education': self.extract_education(doc),
            'experience': self.extract_experience(doc),
            'certificate': self.extract_certificate(doc),
            'organization': self.extract_organization(doc),
            'extraction_timestamp': datetime.now().isoformat(),
            'status': 'success'
        }