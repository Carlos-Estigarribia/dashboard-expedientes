"""Pruebas de presentación segura de filas con datos guardados."""

from datetime import date
from pathlib import Path

import pytest

from dashboard_expedientes.base_datos import (
    guardar_expediente,
    listar_expedientes,
)
from dashboard_expedientes.app import (
    COLORES_PRIORIDAD,
    ESTADOS_PRIORIDAD,
    _colorear_fila,
    _contar_estados,
    _crear_tabla,
    _filtrar_tabla,
    _guardar_fila_editada,
)

_COLUMNAS_VISIBLES = [
    "caratula",
    "numero_expediente",
    "prioridad",
    "archivo",
    "fecha_escrito",
    "fecha_providencia",
    "plazo_dias",
    "autor_escrito",
    "vencimiento",
    "días hábiles restantes",
    "motivo",
    "días sin movimiento",
    "fuero",
    "juzgado",
    "estado_revision",
    "Confirmar",
    "Descartar",
]


def test_fecha_guardada_invalida_se_muestra_para_revision_manual() -> None:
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
    assert fila["prioridad"] == "revision_manual"
    assert fila["motivo"] == (
        "Revisar manualmente: fecha o plazo inválido o fuera de rango"
    )
    assert fila["score"] == 1.5
    assert fila["juzgado"] == ""


@pytest.mark.parametrize(
    ("autor_escrito", "plazo_dias", "esperado"),
    [
        ("propio", 5, "No aplica (escrito propio)"),
        ("contraparte", 5, "No aplica (contraparte)"),
        ("propio", None, "No detectado, revisar"),
    ],
)
def test_columnas_de_vencimiento_distinguen_no_aplicable_de_datos_faltantes(
    autor_escrito: str,
    plazo_dias: int | None,
    esperado: str,
) -> None:
    """Muestra el plazo como no aplicable o faltante según los datos guardados."""
    tabla = _crear_tabla(
        [
            {
                "archivo": "escrito_sintetico.pdf",
                "fecha_escrito": "2026-11-01",
                "plazo_dias": plazo_dias,
                "autor_escrito": autor_escrito,
            }
        ],
        date(2026, 11, 10),
    )

    fila = tabla.iloc[0]
    assert fila["vencimiento"] == esperado
    assert fila["días hábiles restantes"] == esperado


def test_plazo_que_desborda_el_calendario_se_muestra_para_revision_manual() -> None:
    """Un cálculo fuera del rango de fechas no interrumpe la tabla."""
    tabla = _crear_tabla(
        [
            {
                "archivo": "escrito_sintetico.pdf",
                "fecha_escrito": "9999-12-31",
                "plazo_dias": 1,
            }
        ],
        date(9999, 12, 31),
    )

    fila = tabla.iloc[0]
    assert fila["prioridad"] == "revision_manual"
    assert fila["motivo"] == (
        "Revisar manualmente: fecha o plazo inválido o fuera de rango"
    )
    assert fila["score"] == 1.5


def test_tabla_presenta_columnas_en_el_orden_solicitado() -> None:
    """Conserva el orden de lectura pedido, sin exponer la columna score."""
    tabla = _crear_tabla([], date(2026, 11, 10))

    assert [
        columna for columna in tabla.columns if columna not in ("id", "score")
    ] == _COLUMNAS_VISIBLES


def test_tabla_filtro_y_metricas_solo_usan_los_cinco_estados_vigentes() -> None:
    """No deja llegar categorías anteriores a la tabla, filtro ni métricas."""
    tabla = _crear_tabla(
        [
            {
                "archivo": "vencido.pdf",
                "fecha_escrito": "2026-11-02",
                "plazo_dias": 0,
            },
            {
                "archivo": "urgente.pdf",
                "fecha_escrito": "2026-11-10",
                "plazo_dias": 0,
            },
            {
                "archivo": "inactividad.pdf",
                "fecha_escrito": "2026-11-03",
                "plazo_dias": None,
            },
            {
                "archivo": "sin_urgencia.pdf",
                "fecha_escrito": "2026-11-10",
                "plazo_dias": None,
            },
            {
                "archivo": "revision_manual.pdf",
                "fecha_escrito": None,
                "fecha_providencia": None,
                "plazo_dias": None,
            },
        ],
        date(2026, 11, 10),
    )

    assert set(tabla["prioridad"]) == set(ESTADOS_PRIORIDAD)
    for estado_antiguo in (
        "critico",
        "proximo",
        "atencion",
        "normal",
        "sin_plazo",
    ):
        assert _filtrar_tabla(tabla, "", estado_antiguo).empty

    conteos = _contar_estados(tabla)
    assert set(conteos) == set(ESTADOS_PRIORIDAD)
    assert conteos == {
        "vencido": 1,
        "urgente": 1,
        "inactividad": 1,
        "sin_urgencia": 1,
        "revision_manual": 1,
    }


def test_colores_conservan_la_paleta_para_los_cinco_estados() -> None:
    """Asigna a cada estado vigente uno de los colores originales."""
    assert COLORES_PRIORIDAD == {
        "vencido": "#f8d7da",
        "urgente": "#ffe5cc",
        "inactividad": "#fff3cd",
        "sin_urgencia": "#d4edda",
        "revision_manual": "#e2e3e5",
    }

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
    assert all("background-color: #ffe5cc" in estilo for estilo in estilos)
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
                "plazo_dias": 20,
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


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("fecha_escrito", "29-11-2026"),
        ("plazo_dias", -1),
        ("autor_escrito", "no_permitido"),
    ],
)
def test_edicion_invalida_no_se_guarda(
    tmp_path: Path,
    campo: str,
    valor: object,
) -> None:
    """Rechaza la fila completa si una fecha o un plazo no es válido."""
    ruta = tmp_path / "expedientes.db"
    guardar_expediente(
        ruta,
        "escrito_sintetico.pdf",
        {
            "caratula": "CARÁTULA SINTÉTICA",
            "juzgado": "Juzgado de prueba",
            "fecha_escrito": "2026-11-01",
            "plazo_dias": 5,
            "no_detectados": [],
        },
    )
    original = listar_expedientes(ruta)[0]
    fila = {
        **original,
        "juzgado": "Juzgado corregido",
        "Confirmar": False,
        "Descartar": False,
        campo: valor,
    }

    guardado, errores = _guardar_fila_editada(ruta, fila, original)

    expediente = listar_expedientes(ruta)[0]
    assert not guardado
    assert errores
    assert expediente["estado_revision"] == "pendiente"
    assert expediente["juzgado"] == "Juzgado de prueba"
    assert expediente["fecha_escrito"] == "2026-11-01"
    assert expediente["plazo_dias"] == 5
    assert expediente["autor_escrito"] == "sin_definir"


def test_confirmar_cambia_estado_sin_modificar_campos(
    tmp_path: Path,
) -> None:
    """La confirmación de una fila conserva todos sus campos."""
    ruta = tmp_path / "expedientes.db"
    guardar_expediente(
        ruta,
        "escrito_sintetico.pdf",
        {
            "caratula": "CARÁTULA SINTÉTICA",
            "fecha_escrito": "2026-11-01",
            "plazo_dias": 5,
            "no_detectados": [],
        },
    )
    original = listar_expedientes(ruta)[0]
    fila = {**original, "Confirmar": True, "Descartar": False}

    guardado, errores = _guardar_fila_editada(ruta, fila, original)

    expediente = listar_expedientes(ruta)[0]
    assert guardado
    assert errores == []
    assert expediente["estado_revision"] == "confirmado"
    for campo in (
        "caratula",
        "fecha_escrito",
        "fecha_providencia",
        "plazo_dias",
        "no_detectados",
    ):
        assert expediente[campo] == original[campo]


def test_cambiar_solo_el_autor_marca_la_fila_como_corregida(
    tmp_path: Path,
) -> None:
    """Un cambio de autor se guarda como una corrección del expediente."""
    ruta = tmp_path / "expedientes.db"
    guardar_expediente(
        ruta,
        "escrito_sintetico.pdf",
        {
            "autor_escrito": "sin_definir",
            "no_detectados": [],
        },
    )
    original = listar_expedientes(ruta)[0]
    fila = {
        **original,
        "autor_escrito": "propio",
        "Confirmar": False,
        "Descartar": False,
    }

    guardado, errores = _guardar_fila_editada(ruta, fila, original)

    expediente = listar_expedientes(ruta)[0]
    assert guardado
    assert errores == []
    assert expediente["autor_escrito"] == "propio"
    assert expediente["estado_revision"] == "corregido"
