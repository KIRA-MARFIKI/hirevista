# admins/utils/classifier/predict.py
import os
import joblib
import re
import logging

logger = logging.getLogger(__name__)

class Predict:
    try:
        BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    except Exception as e:
        logger.error(f"Gagal menentukan BASE_DIR: {e}")
        BASE_DIR = os.getcwd()

    VECT_PATH = os.path.join(BASE_DIR, 'vectorizer.pkl')
    MODEL_PATH = os.path.join(BASE_DIR, 'model.pkl')

    CV_KEYWORDS = [
        r'\bpengalaman\b', r'\briwayat hidup\b', r'\briwayat pekerjaan\b',
        r'\beducation\b', r'\bpendidikan\b', r'\bskills\b', r'\bkeahlian\b',
        r'\bobjective\b', r'\bringkasan\b', r'\bprofil\b', r'\bcontact\b',
        r'\bkontak\b', r'\blinkedin\b', r'\bcertifikat\b', r'\bpenghargaan\b',
        r'\bawards\b', r'\bpublikasi\b', r'\bproyek\b', r'\bprojects\b',
        r'\blanguage\b', r'\bbahasa\b', r'\borganisasi\b', r'\bkegiatan\b',
        r'\bvolunteer\b', r'\bportfolio\b', r'\breferensi\b', r'\breferences\b',
        r'\bsarjana\b', r'\bmahasiswa\b', r'\bcurriculum vitae\b',
        # Additional CV keywords for better detection
        r'\bnama\b', r'\bname\b', r'\bemail\b', r'\btelp\b', r'\bphone\b',
        r'\balamat\b', r'\baddress\b', r'\btanggal lahir\b', r'\bdate of birth\b',
        r'\bumur\b', r'\bage\b', r'\bstatus\b', r'\bmarital\b', r'\bkarir\b',
        r'\bcareer\b', r'\bwork experience\b', r'\bpengalaman kerja\b',
        r'\bfresh graduate\b', r'\bgraduate\b', r'\buniversitas\b',
        r'\buniversity\b', r'\bcollege\b', r'\bsekolah\b', r'\bschool\b',
        r'\bgelar\b', r'\bdegree\b', r'\bsertifikat\b', r'\bcertificate\b',
        r'\bkemampuan\b', r'\bability\b', r'\bkompetensi\b', r'\bcompetency\b'
    ]

    NON_CV_KEYWORDS = [
        r'\bbusiness\b', r'\bmodel\b', r'\bcanvas\b', r'\bproposal\b',
        r'\bperusahaan\b', r'\bcompany\b', r'\bstrategi\b', r'\bmarket\b',
        r'\bplan\b', r'\binvestasi\b', r'\bpendanaan\b', r'\bfinancial\b',
        r'\bexecutive summary\b', r'\bkompetitor\b',
        r'\broadmap\b', r'\bmitra\b', r'\bpartnership\b', r'\bpendapatan\b',
        r'\bprofit\b', r'\bstruktur biaya\b', r'\btarget pasar\b',
        r'\bvisi\b', r'\bproduk\b', r'\brencana bisnis\b'
    ]

    CV_KEYWORDS_REGEX = re.compile('|'.join(CV_KEYWORDS), re.IGNORECASE)
    NON_CV_KEYWORDS_REGEX = re.compile('|'.join(NON_CV_KEYWORDS), re.IGNORECASE)

    _vect = None
    _clf = None

    @classmethod
    def _load_model(cls):
        if cls._vect is not None and cls._clf is not None:
            return
        try:
            cls._vect = joblib.load(cls.VECT_PATH)
            cls._clf = joblib.load(cls.MODEL_PATH)
        except Exception as e:
            raise RuntimeError(f"Model tidak dapat dimuat: {e}")

    @classmethod
    def get_resume_prob(cls, text: str) -> float:
        if not text or not isinstance(text, str):
            return 0.0
        cls._load_model()
        X = cls._vect.transform([text])
        return cls._clf.predict_proba(X)[0][1]

    @classmethod
    def is_resume_ml(cls, text: str, threshold: float = 0.5) -> bool:
        return cls.get_resume_prob(text) >= threshold

    @classmethod
    def is_resume_rule(cls, text: str, min_keywords: int = 2) -> bool:
        if not text or not isinstance(text, str):
            return False
        matches = cls.CV_KEYWORDS_REGEX.findall(text.lower())
        return len(matches) >= min_keywords

    @classmethod
    def is_non_resume_rule(cls, text: str, non_cv_threshold: int = 5) -> bool:
        if not text or not isinstance(text, str):
            return False
        matches = cls.NON_CV_KEYWORDS_REGEX.findall(text.lower())
        return len(matches) >= non_cv_threshold

    @classmethod
    def predict(cls, text: str) -> bool:
        if not text or not isinstance(text, str):
            return False
        try:
            # Count CV and non-CV keywords
            cv_matches = len(cls.CV_KEYWORDS_REGEX.findall(text.lower()))
            non_cv_matches = len(cls.NON_CV_KEYWORDS_REGEX.findall(text.lower()))
            
            # If there are significantly more non-CV keywords than CV keywords, reject
            if non_cv_matches >= 5 and cv_matches < 3:
                return False
            
            # If CV keywords significantly outnumber non-CV keywords, accept
            if cv_matches >= 3 and cv_matches > non_cv_matches:
                return True
            
            # Otherwise, use ML + rule-based approach
            return cls.is_resume_ml(text) or cls.is_resume_rule(text)
        except Exception:
            return False

# Backward compatibility alias
def predict_is_cv(text: str) -> bool:
    """Alias for Predict.predict() for backward compatibility"""
    return Predict.predict(text)
