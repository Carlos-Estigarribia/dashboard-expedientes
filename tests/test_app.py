"""Pruebas de presentación segura de filas con datos guardados."""

from datetime import date

from dashboard_expedientes.app import _colorear_fila, _crear_tabla

_COLUMNAS_VISIBLES = [
    "prioridad",
    "archivo",
    "vencimiento",
    "días hábiles restantes",
    "motivo",
    "días sin movimiento",
    "fuero",
    "juzgado",
]


def test_fecha_guardada_invalida_se_muestra_como_sin_plazo() -> None:
    """Una fecha corrupta no interrumpe el armado de la tabla."""
    tabla = _crear_tabla(
        [
            {
                "archivo": "escrito_sintetico.pdf",
                "juzgado": None,
                "fuero": "Civil",
                "fecha_escrito": "fecha-invalida",
                "fecha_providencia": None,
                "plazo_dias": 5,
            }
        ],
        date(2026, 11, 10),
    )

    fila = tabla.iloc[0]
    assert fila["prioridad"] == "sin_plazo"
    assert fila["motivo"] == "Fecha inválida; revisar"
    assert fila["juzgado"] == "No detectado, revisar"


def test_tabla_presenta_columnas_en_el_orden_solicitado() -> None:
    """Conserva el orden de lectura pedido, sin exponer la columna score."""
    tabla = _crear_tabla([], date(2026, 11, 10))

    assert [columna for columna in tabla.columns if columna != "score"] == (
        _COLUMNAS_VISIBLES
    )


def test_filas_coloreadas_usan_texto_oscuro() -> None:
    """Mantiene texto oscuro sobre el fondo asignado a cada prioridad."""
    fila = _crear_tabla(
        [
            {
                "archivo": "escrito_sintetico.pdf",
                "fecha_escrito": "2026-11-10",
                "plazo_dias": 0,
            }
        ],
        date(2026, 11, 10),
    ).iloc[0]

    estilos = _colorear_fila(fila)

    assert estilos
    assert all("color: #1f2937" in estilo for estilo in estilos)
