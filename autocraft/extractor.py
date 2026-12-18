"""Extração leve de texto de PDFs, textos e imagens (OCR opcional)."""

from __future__ import annotations

import shutil
from pathlib import Path

MAX_CHARS = 4000
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".xml", ".json", ".log", ".yml", ".yaml"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"}


def extract_text(file_path: Path) -> str:
    """Extrai trecho textual do arquivo para auxiliar na classificação."""
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        return _extract_pdf(file_path)
    if ext in TEXT_EXTENSIONS:
        return _extract_plain_text(file_path)
    if ext in IMAGE_EXTENSIONS:
        return _extract_image_ocr(file_path)
    return ""


def _extract_pdf(file_path: Path) -> str:
    # Tenta PyMuPDF (fitz) primeiro por velocidade e precisão
    try:
        import fitz

        chunks: list[str] = []
        with fitz.open(file_path) as doc:
            for page in doc[:2]:
                chunks.append(page.get_text("text"))
        text = "\n".join(chunks).strip()
        if text:
            return text[:MAX_CHARS]
    except Exception:
        pass

    # Fallback para pypdf
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        chunks = [page.extract_text() or "" for page in reader.pages[:2]]
        return "\n".join(chunks).strip()[:MAX_CHARS]
    except Exception:
        return ""


def _extract_plain_text(file_path: Path) -> str:
    try:
        return file_path.read_text(encoding="utf-8", errors="ignore")[:MAX_CHARS]
    except Exception:
        return ""


def _extract_image_ocr(file_path: Path) -> str:
    if not shutil.which("tesseract"):
        return ""
    try:
        import pytesseract
        from PIL import Image

        with Image.open(file_path) as img:
            text = pytesseract.image_to_string(img, lang="por+eng")
        return text.strip()[:MAX_CHARS]
    except Exception:
        return ""
