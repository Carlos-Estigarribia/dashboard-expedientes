"""Configuración compartida de las pruebas."""

import pytest


@pytest.fixture(autouse=True)
def desactivar_ocr_por_defecto(monkeypatch: pytest.MonkeyPatch) -> None:
    """Evita que la suite requiera Tesseract salvo en pruebas que lo habilitan."""
    monkeypatch.setenv("USAR_OCR", "false")
