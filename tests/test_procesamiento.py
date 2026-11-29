"""Pruebas de coordinación entre extracción textual y OCR."""

import logging
from pathlib import Path

import pytest

import dashboard_expedientes.app as app
import dashboard_expedientes.procesamiento as procesamiento
from scripts import evaluar_prueba


def test_usa_ocr_si_no_hay_firma_en_el_texto(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pasa la ruta del PDF al OCR y aplica su fecha como respaldo."""
    monkeypatch.setenv("USAR_OCR", "true")
    ruta_pdf = Path("escrito_sintetico.pdf")
    llamadas: list[str] = []

    def leer_fecha(ruta: str) -> str:
        llamadas.append(ruta)
        return "01/10/2026"

    monkeypatch.setattr(procesamiento, "fecha_firma_por_ocr", leer_fecha)

    campos = procesamiento.extraer_campos_pdf(
        "Escrito presentado el 2 de marzo de 2026.",
        ruta_pdf,
    )

    assert llamadas == [str(ruta_pdf)]
    assert campos["fecha_escrito"] == "2026-10-01"


def test_no_llama_ocr_si_el_texto_ya_tiene_firma(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Evita invocar OCR cuando la firma ya está disponible como texto."""
    monkeypatch.setenv("USAR_OCR", "true")
    llamadas: list[str] = []
    monkeypatch.setattr(
        procesamiento,
        "fecha_firma_por_ocr",
        lambda ruta: llamadas.append(ruta),
    )

    campos = procesamiento.extraer_campos_pdf(
        "FIRMADO ELECTRONICAMENTE 12/08/2026",
        Path("escrito_sintetico.pdf"),
    )

    assert llamadas == []
    assert campos["fecha_escrito"] == "2026-08-12"


def test_ocr_desactivado_no_intenta_leer_fecha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Respeta USAR_OCR=false y conserva la extracción actual por líneas."""
    llamadas: list[str] = []
    monkeypatch.setattr(
        procesamiento,
        "fecha_firma_por_ocr",
        lambda ruta: llamadas.append(ruta),
    )

    campos = procesamiento.extraer_campos_pdf(
        "Buenos Aires, 14 de marzo de 2024",
        Path("escrito_sintetico.pdf"),
    )

    assert llamadas == []
    assert campos["fecha_escrito"] == "2024-03-14"


def test_fallo_ocr_no_interrumpe_y_avisa_una_sola_vez(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Ante errores OCR, vuelve a las líneas y registra una sola advertencia."""
    monkeypatch.setenv("USAR_OCR", "true")
    monkeypatch.setattr(procesamiento, "_AVISO_OCR_EMITIDO", False)

    def fallar_ocr(ruta: str) -> str:
        raise FileNotFoundError("Tesseract no está disponible")

    monkeypatch.setattr(procesamiento, "fecha_firma_por_ocr", fallar_ocr)

    with caplog.at_level(logging.WARNING, logger=procesamiento.__name__):
        primero = procesamiento.extraer_campos_pdf(
            "Buenos Aires, 14 de marzo de 2024",
            Path("primero.pdf"),
        )
        segundo = procesamiento.extraer_campos_pdf(
            "Buenos Aires, 15 de marzo de 2024",
            Path("segundo.pdf"),
        )

    assert primero["fecha_escrito"] == "2024-03-14"
    assert segundo["fecha_escrito"] == "2024-03-15"
    assert len(caplog.records) == 1


def test_ocr_que_devuelve_none_conserva_fecha_de_lineas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cuando OCR no encuentra firma, utiliza el recorrido existente."""
    monkeypatch.setenv("USAR_OCR", "true")
    monkeypatch.setattr(
        procesamiento,
        "fecha_firma_por_ocr",
        lambda ruta: None,
    )

    campos = procesamiento.extraer_campos_pdf(
        "Buenos Aires, 14 de marzo de 2024",
        Path("escrito_sintetico.pdf"),
    )

    assert campos["fecha_escrito"] == "2024-03-14"


def test_app_y_evaluador_usan_el_mismo_armado_de_campos() -> None:
    """Evita que la app y la evaluación diverjan en el respaldo OCR."""
    assert app.extraer_campos_pdf is procesamiento.extraer_campos_pdf
    assert evaluar_prueba.extraer_campos_pdf is procesamiento.extraer_campos_pdf
