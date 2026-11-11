"""Pruebas de presentación segura de filas con datos guardados."""

from datetime import date

from dashboard_expedientes.app import (
    _colorear_fila,
    _crear_tabla,
    _filtrar_tabla,
)

_COLUMNAS_VISIBLES = [
    "caratula",
    "numero_expediente",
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
                "caratula": "PARTE SINTÉTICA c/ OTRA PARTE s/ PRUEBA",
                "numero_expediente": "COM 31870/2026",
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


def test_filtro_busca_sin_distinguir_tildes_mayusculas_y_prioridad() -> None:
    """Combina búsqueda en campos permitidos con el filtro de prioridad."""
    tabla = _crear_tabla(
        [
            {
                "archivo": "escrito_sintetico.pdf",
                "caratula": "ACCIÓN SINTÉTICA c/ PARTE FICTICIA",
                "numero_expediente": "COM 31870/2026",
                "juzgado": "Juzgado de Prueba N° 2",
                "fecha_escrito": "2026-11-10",
                "plazo_dias": 0,
            },
            {
                "archivo": "otro_escrito.pdf",
                "caratula": "OTRA ACCIÓN c/ PARTE FICTICIA",
                "numero_expediente": "48213/2026",
                "juzgado": "Juzgado de Prueba N° 3",
                "fecha_escrito": "2026-11-01",
                "plazo_dias": 10,
            },
        ],
        date(2026, 11, 10),
    )

    por_caratula = _filtrar_tabla(tabla, "accion sintetica", "Todas")
    por_numero = _filtrar_tabla(tabla, "com 31870/2026", "urgente")
    por_juzgado = _filtrar_tabla(tabla, "JUZGADO DE PRUEBA", "Todas")
    por_archivo = _filtrar_tabla(tabla, "OTRO_ESCRITO", "Todas")

    assert por_caratula["archivo"].tolist() == ["escrito_sintetico.pdf"]
    assert por_numero["archivo"].tolist() == ["escrito_sintetico.pdf"]
    assert len(por_juzgado) == 2
    assert por_archivo["archivo"].tolist() == ["otro_escrito.pdf"]
