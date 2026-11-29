"""Coordinación de extracción de campos desde un PDF."""

import logging
import os
import threading
from pathlib import Path

from dashboard_expedientes.ocr import fecha_firma_por_ocr
from dashboard_expedientes.reglas import (
    extraer_campos,
    extraer_fecha_firma_texto,
)

_LOGGER = logging.getLogger(__name__)
_BLOQUEO_AVISO_OCR = threading.Lock()
_AVISO_OCR_EMITIDO = False


def _ocr_habilitado() -> bool:
    """Indica si USAR_OCR permite usar el OCR; por defecto queda habilitado."""
    valor = os.environ.get("USAR_OCR", "true").strip().casefold()
    return valor in {"1", "true", "yes", "on", "si", "sí"}


def _advertir_fallo_ocr(error: Exception) -> None:
    """Registra una sola advertencia si la lectura OCR falla."""
    global _AVISO_OCR_EMITIDO
    with _BLOQUEO_AVISO_OCR:
        if _AVISO_OCR_EMITIDO:
            return
        _LOGGER.warning(
            "No se pudo obtener la fecha de firma por OCR; se continuará "
            "con las fechas detectables en el texto (%s).",
            type(error).__name__,
        )
        _AVISO_OCR_EMITIDO = True


def extraer_campos_pdf(
    texto: str,
    ruta_pdf: str | Path,
) -> dict[str, str | int | list[str] | None]:
    """Extrae campos y usa OCR solo si el texto no contiene fecha de firma."""
    fecha_ocr = None
    if _ocr_habilitado() and extraer_fecha_firma_texto(texto) is None:
        try:
            fecha_ocr = fecha_firma_por_ocr(str(ruta_pdf))
        except Exception as error:
            _advertir_fallo_ocr(error)
    return extraer_campos(texto, fecha_firma_ocr=fecha_ocr)
