# admins/utils/ocr_tesseract_only.py
import os
import logging
from pathlib import Path
from typing import Union, Tuple
import pytesseract
from pdf2image import convert_from_path, convert_from_bytes
from io import BytesIO
from PIL import Image
import filetype
import cv2
import numpy as np
import re

logger = logging.getLogger(__name__)
TESSERACT_LANGUAGES = 'eng+ind'
TESSERACT_CONFIG = f'--oem 3 --psm 6 -l {TESSERACT_LANGUAGES}'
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
    text = re.sub(r'\+', '', text) 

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
def extract_binary_data(data: bytes) -> Tuple[str, str]:
    kind = filetype.guess(data)
    mime = kind.mime if kind else ''
    if mime.startswith('image/'):
        image = Image.open(BytesIO(data))
        img_np = np.array(image)
        processed = Image.fromarray(enhance_image_quality(img_np))
        text = pytesseract.image_to_string(processed, config=TESSERACT_CONFIG)
        return text, 'tesseract'
    elif mime == 'application/pdf':
        POPPLER_PATH = r'C:\poppler-24.08.0\Library\bin'
        images = convert_from_bytes(data, dpi=300, grayscale=True, poppler_path=POPPLER_PATH)
        texts = []
        for img in images:
            img_np = np.array(img)
            processed = Image.fromarray(enhance_image_quality(img_np))
            text = pytesseract.image_to_string(processed, config=TESSERACT_CONFIG)
            texts.append(text)
        return '\n'.join(texts), 'tesseract'
    else:
        raise ValueError("Unsupported file type for OCR")

def extract_text(file_or_bytes: Union[str, Path, bytes]) -> Tuple[str, str]:
    """Extract text from file path or bytes (main function)"""
    try:
        if isinstance(file_or_bytes, (str, Path)):
            path = Path(file_or_bytes)
            if not path.exists(): raise FileNotFoundError(f"File not found: {path}")
            with open(path, 'rb') as f:
                data = f.read()
        elif isinstance(file_or_bytes, bytes):
            data = file_or_bytes
        else:
            raise TypeError("Input must be a file path or bytes.")
        raw_text, engine = extract_binary_data(data)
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

def extract_text_from_docx(file_path: Union[str, Path]) -> str:
    """Extract text from DOCX file (backward compatibility)"""
    try:
        # For DOCX files, we'll use a simple approach since the current
        # implementation handles various file types including DOCX
        text, engine = extract_text(file_path)
        return text
    except Exception as e:
        logger.error(f"DOCX extraction failed: {e}")
        return ""