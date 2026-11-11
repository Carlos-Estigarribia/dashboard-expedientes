"""Pruebas de extracción de campos desde las muestras del proyecto."""

import json
import re
import unicodedata
from pathlib import Path

import pytest

from dashboard_expedientes.extraccion import extraer_texto
from dashboard_expedientes.reglas import (
    extraer_campos,
    extraer_caratula,
    extraer_fecha_escrito,
    extraer_fecha_providencia,
    extraer_fuero,
    extraer_juzgado,
    extraer_numero_expediente,
    extraer_plazo_dias,
)

_DIRECTORIO_MUESTRAS = Path(__file__).resolve().parents[1] / "samples"


def _cargar_esperados() -> list[dict[str, object]]:
    """Carga las expectativas de los PDF de muestra con codificación UTF-8."""
    with (_DIRECTORIO_MUESTRAS / "esperados.json").open(
        encoding="utf-8"
    ) as archivo:
        return json.load(archivo)


def _normalizar_comparacion(texto: str) -> str:
    """Normaliza tildes, mayúsculas y espacios para comparar texto."""
    descompuesto = unicodedata.normalize("NFD", texto).casefold()
    sin_tildes = "".join(
        caracter
        for caracter in descompuesto
        if not unicodedata.combining(caracter)
    )
    return re.sub(r"\s+", " ", sin_tildes).strip()


@pytest.mark.parametrize(
    "esperado",
    _cargar_esperados(),
    ids=lambda esperado: str(esperado["archivo"]),
)
def test_extraer_campos_de_muestras(esperado: dict[str, object]) -> None:
    """Compara los campos soportados con las expectativas de cada muestra."""
    ruta_pdf = _DIRECTORIO_MUESTRAS / str(esperado["archivo"])
    texto = extraer_texto(str(ruta_pdf))["texto"]
    campos = extraer_campos(texto)

    juzgado = campos["juzgado"]
    assert isinstance(juzgado, str)
    assert _normalizar_comparacion(juzgado) == _normalizar_comparacion(
        str(esperado["juzgado"])
    )

    fuero = campos["fuero"]
    assert isinstance(fuero, str)
    assert _normalizar_comparacion(fuero) in _normalizar_comparacion(
        str(esperado["fuero"])
    )

    for campo in ("fecha_escrito", "fecha_providencia", "plazo_dias"):
        assert campos[campo] == esperado[campo]

    for campo in ("caratula", "numero_expediente"):
        valor = campos[campo]
        assert isinstance(valor, str)
        assert _normalizar_comparacion(valor) == _normalizar_comparacion(
            str(esperado[campo])
        )

    detectados = (
        "caratula",
        "numero_expediente",
        "juzgado",
        "fuero",
        "fecha_escrito",
        "fecha_providencia",
        "plazo_dias",
    )
    assert campos["no_detectados"] == [
        campo for campo in detectados if esperado[campo] is None
    ]


def test_extraer_juzgado_y_fuero_con_saltos_y_variantes_de_formato() -> None:
    """Reconoce el juzgado y el fuero aunque sus componentes se separen."""
    texto = (
        "JUZGADO de Primera Instancia\nen lo Civil y Comercial\nNº 7\n"
        "- Departamento Judicial de Lomas de Zamora"
    )

    assert extraer_juzgado(texto) == (
        "JUZGADO de Primera Instancia en lo Civil y Comercial Nº 7 "
        "- Departamento Judicial de Lomas de Zamora"
    )
    assert extraer_fuero(texto) == "Civil y Comercial"


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "Autos: PARTE ACTORA c/ PARTE DEMANDADA s/ OBJETO",
            "PARTE ACTORA c/ PARTE DEMANDADA s/ OBJETO",
        ),
        (
            "Carátula: PARTE ACTORA c/ PARTE DEMANDADA",
            "PARTE ACTORA c/ PARTE DEMANDADA",
        ),
        (
            "Encabezado sin carátula\nPARTE FICTICIA c/ OTRA PARTE",
            "PARTE FICTICIA c/ OTRA PARTE",
        ),
        ("Texto sin partes identificables", None),
    ],
)
def test_extraer_caratula(texto: str, esperado: str | None) -> None:
    """Extrae el formato actor contra demandado en los primeros renglones."""
    assert extraer_caratula(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Expediente N° 48213/2026", "48213/2026"),
        ("Expte. COM 31870/2026", "COM 31870/2026"),
        ("Nro. de causa: LZ-9921-2026", "LZ-9921-2026"),
        ("Sin número de causa", None),
    ],
)
def test_extraer_numero_expediente(texto: str, esperado: str | None) -> None:
    """Reconoce números de expediente con y sin prefijo jurisdiccional."""
    assert extraer_numero_expediente(texto) == esperado


def test_fecha_escrito_ignora_parrafos_y_fechas_incompletas() -> None:
    """Solo acepta fechas completas en líneas propias o encabezadas por un lugar."""
    texto = (
        "El hecho ocurrió el 2 de febrero de 2026.\n"
        "febrero de 2026\n"
        "3 de noviembre de 2026\n"
        "Ciudad, 29/10/2026"
    )

    assert extraer_fecha_escrito(texto) == "2026-11-03"


def test_fecha_providencia_se_toma_de_la_linea_siguiente() -> None:
    """Extrae la fecha completa que sigue al encabezado de providencia."""
    assert (
        extraer_fecha_providencia("Providencia\n5-11-2026\nTexto posterior")
        == "2026-11-05"
    )
    assert extraer_fecha_providencia("Providencia\nsin fecha") is None


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "Se fija el plazo de quince (12) días, y luego el plazo de veinte días.",
            12,
        ),
        ("Deberá cumplir dentro del plazo de cinco (5) días hábiles.", 5),
        ("Se concede el plazo de veinticinco días.", 25),
        ("No se indica término.", None),
    ],
)
def test_extraer_plazo_dias(texto: str, esperado: int | None) -> None:
    """Prioriza el número entre paréntesis y reconoce cantidades escritas."""
    assert extraer_plazo_dias(texto) == esperado


def test_extraer_campos_informa_los_campos_no_detectados() -> None:
    """Enumera los campos que no pudieron detectarse sin inventar valores."""
    assert extraer_campos("") == {
        "caratula": None,
        "numero_expediente": None,
        "juzgado": None,
        "fuero": None,
        "fecha_escrito": None,
        "fecha_providencia": None,
        "plazo_dias": None,
        "no_detectados": [
            "caratula",
            "numero_expediente",
            "juzgado",
            "fuero",
            "fecha_escrito",
            "fecha_providencia",
            "plazo_dias",
        ],
    }
