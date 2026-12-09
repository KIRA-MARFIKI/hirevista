# admins/utils/ocr_tesseract_only.py
import os
import logging
from pathlib import Path
from typing import Any, Optional, Union, Tuple
import zipfile
import xml.etree.ElementTree as ET
import pytesseract
from pdf2image import convert_from_path, convert_from_bytes
from io import BytesIO
from PIL import Image
import filetype
import cv2
import numpy as np
import re

logger = logging.getLogger(__name__)
_cached_tesseract_lang: Optional[str] = None


def get_tesseract_lang() -> str:
    """Resolve available Tesseract OCR languages once and cache the result."""
    global _cached_tesseract_lang
    if _cached_tesseract_lang is not None:
        return _cached_tesseract_lang

    try:
        langs = set(pytesseract.get_languages(config=''))
        if 'eng' in langs and 'ind' in langs:
            _cached_tesseract_lang = 'eng+ind'
        elif 'eng' in langs:
            logger.warning(
                "Tesseract tessdata 'ind' is not installed; falling back to 'eng' only."
            )
            _cached_tesseract_lang = 'eng'
        else:
            logger.warning(
                "Expected Tesseract languages ('eng'/'ind') not detected; falling back to 'eng'."
            )
            _cached_tesseract_lang = 'eng'
    except Exception as e:
        logger.warning(f"Unable to query Tesseract languages ({e}); falling back to 'eng'.")
        _cached_tesseract_lang = 'eng'

    return _cached_tesseract_lang


def get_poppler_path() -> Optional[str]:
    """Resolve Poppler bin directory from POPPLER_PATH env var, Windows default, or system PATH."""
    env_path = os.getenv('POPPLER_PATH', '').strip()
    if env_path and os.path.isdir(env_path):
        return env_path

    default_win_path = r'C:\poppler-24.08.0\Library\bin'
    if os.path.isdir(default_win_path):
        return default_win_path

    return None
def enhance_image_quality(image: np.ndarray) -> np.ndarray:
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    denoised = cv2.fastNlMeansDenoising(enhanced, h=10)
    kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
    sharpened = cv2.filter2D(denoised, -1, kernel)
    binary = cv2.adaptiveThreshold(sharpened, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
    return binary
def post_ocr_correction(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'[^ -~]+', '', text)

    corrections = {
        r'Attent10n': 'Attention',
        r'TensorF10w': 'TensorFlow',
        r'gmaiL': 'gmail',
    }
    for pattern, repl in corrections.items():
        try:
            text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
        except re.error as e:
            print(f"Regex error on pattern '{pattern}': {e}")
    return text
_OLE2_SIGNATURE = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
_WORD_NS = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def _is_legacy_doc_bytes(data: bytes) -> bool:
    return data.startswith(_OLE2_SIGNATURE)


def _is_docx_bytes(data: bytes) -> bool:
    if not data.startswith(b'PK'):
        return False
    try:
        with zipfile.ZipFile(BytesIO(data)) as zf:
            return 'word/document.xml' in zf.namelist()
    except Exception:
        return False


def _read_input_bytes(file_or_bytes: Any) -> bytes:
    if isinstance(file_or_bytes, (str, Path)):
        path = Path(file_or_bytes)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        return path.read_bytes()
    if isinstance(file_or_bytes, (bytes, bytearray)):
        return bytes(file_or_bytes)
    if hasattr(file_or_bytes, 'read'):
        pos = file_or_bytes.tell() if hasattr(file_or_bytes, 'tell') else None
        raw = file_or_bytes.read()
        if pos is not None and hasattr(file_or_bytes, 'seek'):
            try:
                file_or_bytes.seek(pos)
            except Exception:
                pass
        return raw if isinstance(raw, bytes) else bytes(raw)
    raise TypeError("Input must be a file path, bytes, or file-like object.")


def _extract_docx_raw_text(data: bytes) -> str:
    """Extract text from .docx bytes using python-docx if available, else pure-stdlib XML."""
    try:
        import docx  # type: ignore

        document = docx.Document(BytesIO(data))
        parts = []
        for para in document.paragraphs:
            if para.text and para.text.strip():
                parts.append(para.text.strip())
        for table in document.tables:
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
                if row_cells:
                    parts.append(' | '.join(row_cells))
        return '\n'.join(parts)
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"python-docx failed ({e}); falling back to stdlib XML parser.")

    with zipfile.ZipFile(BytesIO(data)) as zf:
        xml_bytes = zf.read('word/document.xml')

    root = ET.fromstring(xml_bytes)
    paragraphs = []
    for p_elem in root.iter(f'{_WORD_NS}p'):
        chunks = []
        for elem in p_elem.iter():
            if elem.tag == f'{_WORD_NS}t' and elem.text:
                chunks.append(elem.text)
            elif elem.tag == f'{_WORD_NS}tab':
                chunks.append(' ')
            elif elem.tag in (f'{_WORD_NS}br', f'{_WORD_NS}cr'):
                chunks.append('\n')
        line = ''.join(chunks).strip()
        if line:
            paragraphs.append(line)
    return '\n'.join(paragraphs)


def extract_binary_data(data: bytes) -> Tuple[str, str]:
    if _is_docx_bytes(data):
        return _extract_docx_raw_text(data), 'docx'
    if _is_legacy_doc_bytes(data):
        logger.warning(
            "Legacy binary .doc (OLE2) format is not supported; please upload a PDF or .docx file."
        )
        return "", "unsupported_doc"

    kind = filetype.guess(data)
    mime = kind.mime if kind else ''
    tesseract_config = f'--oem 3 --psm 6 -l {get_tesseract_lang()}'
    if mime.startswith('image/'):
        image = Image.open(BytesIO(data))
        img_np = np.array(image)
        processed = Image.fromarray(enhance_image_quality(img_np))
        text = pytesseract.image_to_string(processed, config=tesseract_config)
        return text, 'tesseract'
    elif mime == 'application/pdf':
        poppler_path = get_poppler_path()
        convert_kwargs = {'dpi': 300, 'grayscale': True}
        if poppler_path:
            convert_kwargs['poppler_path'] = poppler_path
        images = convert_from_bytes(data, **convert_kwargs)
        texts = []
        for img in images:
            img_np = np.array(img)
            processed = Image.fromarray(enhance_image_quality(img_np))
            text = pytesseract.image_to_string(processed, config=tesseract_config)
            texts.append(text)
        return '\n'.join(texts), 'tesseract'
    else:
        raise ValueError("Unsupported file type for OCR")

def extract_text(file_or_bytes: Any) -> Tuple[str, str]:
    """Extract text from file path, bytes, or file-like object (PDF, image, DOCX)."""
    try:
        if isinstance(file_or_bytes, (str, Path)):
            path = Path(file_or_bytes)
            if not path.exists():
                raise FileNotFoundError(f"File not found: {path}")
            suffix = path.suffix.lower()
            data = path.read_bytes()
            if suffix == '.docx' or _is_docx_bytes(data):
                return extract_text_from_docx(data), 'docx'
            if suffix == '.doc' and _is_legacy_doc_bytes(data):
                logger.warning(
                    "Legacy binary .doc (OLE2) format is not supported; please upload a PDF or .docx file."
                )
                return "", "unsupported_doc"
        else:
            data = _read_input_bytes(file_or_bytes)

        raw_text, engine = extract_binary_data(data)
        if engine == 'unsupported_doc':
            return "", "unsupported_doc"
        return post_ocr_correction(raw_text), engine
    except Exception as e:
        logger.error(f"OCR extraction failed: {e}")
        return "", "manual"

def extract_text_from_pdf(file_path: Union[str, Path]) -> str:
    """Extract text from PDF file (backward compatibility)"""
    try:
        text, engine = extract_text(file_path)
        return text
    except Exception as e:
        logger.error(f"PDF extraction failed: {e}")
        return ""

def extract_text_from_docx(file_or_bytes: Any) -> str:
    """Extract text from a .docx file path, bytes, or file-like object."""
    try:
        data = _read_input_bytes(file_or_bytes)
        if _is_legacy_doc_bytes(data):
            logger.warning(
                "Legacy binary .doc (OLE2) format is not supported; please upload a PDF or .docx file."
            )
            return ""
        raw_text = _extract_docx_raw_text(data)
        return post_ocr_correction(raw_text)
    except Exception as e:
        logger.error(f"DOCX extraction failed: {e}")
        return ""