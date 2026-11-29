"""Pruebas de escritura segura de resultados en copias de planillas."""

import hashlib
from datetime import date
from pathlib import Path

import pytest

from scripts.evaluar_prueba import completar_planilla

_ENCABEZADOS_SISTEMA = [
    "N°",
    "Archivo",
    "Fecha del escrito",
    "Plazo (días)",
    "Juzgado",
    "Actor",
    "Demandado",
    "Fuero",
    "Estado automático",
    "Estado con campos corregidos",
    "Observaciones",
]


def _crear_planilla(
    destino: Path,
    encabezados_sistema: list[str] | None = None,
    incluir_sistema: bool = True,
) -> Path:
    """Crea un libro sintético con las hojas y encabezados de la planilla real."""
    openpyxl = pytest.importorskip("openpyxl")
    libro = openpyxl.Workbook()
    sistema = libro.active
    sistema.title = "Sistema"
    abogada = libro.create_sheet("Abogada")
    comparacion = libro.create_sheet("Comparacion")
    ocr = libro.create_sheet("OCR")

    abogada.cell(4, 1, "N°")
    abogada.cell(4, 2, "Archivo")
    abogada.cell(5, 1, 1)
    abogada.cell(5, 2, "E01")
    abogada.cell(6, 1, 2)
    abogada.cell(6, 2, "E02")

    for columna, encabezado in enumerate(
        encabezados_sistema or _ENCABEZADOS_SISTEMA,
        start=1,
    ):
        sistema.cell(4, columna, encabezado)
    for numero_fila in (5, 6):
        sistema.cell(numero_fila, 1, f"=Abogada!A{numero_fila}")
        sistema.cell(
            numero_fila,
            2,
            f'=IF(Abogada!B{numero_fila}="","",Abogada!B{numero_fila})',
        )

    comparacion["A1"] = "=1+1"
    ocr["A1"] = "OCR de prueba"
    if not incluir_sistema:
        del libro["Sistema"]

    libro.save(destino)
    return destino


def _fila_resultado() -> dict[str, object]:
    """Devuelve un resultado sintético con todas las columnas del CSV."""
    return {
        "ID": "E01",
        "Carátula": "PARTE SINTÉTICA c/ OTRA PARTE",
        "Fecha del escrito": date(2026, 11, 12),
        "Plazo": 5,
        "Juzgado": "Juzgado de Prueba N° 1",
        "Fuero": "Civil",
        "Actor": "PARTE SINTÉTICA",
        "Demandado": "OTRA PARTE",
        "Estado de prioridad": "Urgente",
        "Observaciones": "Sin observaciones",
    }


def test_completar_planilla_guarda_copia_y_solo_actualiza_sistema(
    tmp_path: Path,
) -> None:
    """Mapea por ID y encabezado, dejando intactos el original y otras hojas."""
    from openpyxl import load_workbook

    planilla = _crear_planilla(tmp_path / "planilla.xlsx")
    hash_original = hashlib.sha256(planilla.read_bytes()).hexdigest()
    abogada_original = list(load_workbook(planilla)["Abogada"].values)

    salida = completar_planilla([_fila_resultado()], planilla)

    assert salida == tmp_path / "planilla_con_resultados.xlsx"
    assert salida != planilla
    assert hashlib.sha256(planilla.read_bytes()).hexdigest() == hash_original

    libro_resultado = load_workbook(salida, data_only=False)
    sistema = libro_resultado["Sistema"]
    assert sistema["A5"].value == "=Abogada!A5"
    assert sistema["B5"].value == '=IF(Abogada!B5="","",Abogada!B5)'
    assert sistema["C5"].value.strftime("%d-%m-%Y") == "12-11-2026"
    assert sistema["C5"].number_format == "DD-MM-YYYY"
    assert sistema["D5"].value == 5
    assert sistema["E5"].value == "Juzgado de Prueba N° 1"
    assert sistema["F5"].value == "PARTE SINTÉTICA"
    assert sistema["G5"].value == "OTRA PARTE"
    assert sistema["H5"].value == "Civil"
    assert sistema["I5"].value == "Urgente"
    assert sistema["J5"].value is None
    assert sistema["K5"].value == "Sin observaciones"
    assert sistema["C6"].value is None

    assert list(libro_resultado["Abogada"].values) == abogada_original
    assert libro_resultado["Comparacion"]["A1"].value == "=1+1"
    assert libro_resultado["OCR"]["A1"].value == "OCR de prueba"


def test_completar_planilla_informa_hojas_requeridas_ausentes(
    tmp_path: Path,
) -> None:
    """El error enumera las hojas requeridas y las disponibles."""
    planilla = _crear_planilla(
        tmp_path / "sin_sistema.xlsx",
        incluir_sistema=False,
    )

    with pytest.raises(ValueError, match="Sistema.*Abogada"):
        completar_planilla([], planilla)


def test_completar_planilla_informa_encabezados_ausentes(
    tmp_path: Path,
) -> None:
    """El error identifica encabezados esperados y los encontrados."""
    encabezados = [
        encabezado
        for encabezado in _ENCABEZADOS_SISTEMA
        if encabezado != "Fuero"
    ]
    planilla = _crear_planilla(
        tmp_path / "sin_fuero.xlsx",
        encabezados_sistema=encabezados,
    )

    with pytest.raises(ValueError, match="Fuero.*Encontrados"):
        completar_planilla([], planilla)


def test_completar_planilla_falla_si_el_id_no_existe(
    tmp_path: Path,
) -> None:
    """No omite silenciosamente un ID del CSV ausente en la planilla."""
    planilla = _crear_planilla(tmp_path / "sin_id.xlsx")
    fila = _fila_resultado()
    fila["ID"] = "E99"

    with pytest.raises(ValueError, match="E99.*no existe"):
        completar_planilla([fila], planilla)
