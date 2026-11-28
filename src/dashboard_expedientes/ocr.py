"""OCR de respaldo: lee la fecha de la firma digital cuando no es seleccionable."""
import io
import os
import re

import pymupdf
import pytesseract
from PIL import Image

_TESSERACT_POR_DEFECTO = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

_PATRON_FIRMA = re.compile(
    r"FIRMADO\s+(?:DIGITALMENTE|ELECTR[OÓ]NICAMENTE)\s+"
    r"(\d{2}/\d{2}/\d{4})(?:\s+(\d{2}:\d{2}))?",
    flags=re.IGNORECASE,
)


def extraer_fecha_firma(texto: str) -> str | None:
    """Busca la leyenda de firma en un texto ya leído (testeable sin OCR)."""
    coincidencia = _PATRON_FIRMA.search(texto)
    return coincidencia.group(1) if coincidencia else None


def fecha_firma_por_ocr(ruta_pdf: str, dpi: int = 300) -> str | None:
    """Rasteriza la última página, la lee con Tesseract y devuelve 'dd/mm/aaaa'."""
    pytesseract.pytesseract.tesseract_cmd = os.environ.get(
        "TESSERACT_CMD", _TESSERACT_POR_DEFECTO
    )
    with pymupdf.open(ruta_pdf) as doc:
        pixmap = doc[-1].get_pixmap(dpi=dpi)
    imagen = Image.open(io.BytesIO(pixmap.tobytes("png")))
    texto = pytesseract.image_to_string(imagen, lang="spa")
    return extraer_fecha_firma(texto)