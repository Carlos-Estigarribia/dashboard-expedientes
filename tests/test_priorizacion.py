"""Pruebas de priorización con fechas fijas y sin documentos reales."""

from datetime import date

import dashboard_expedientes.priorizacion as priorizacion
import pytest

from dashboard_expedientes.priorizacion import (
    calcular_prioridad,
    calcular_urgencia,
)


def test_prioridad_vencida_y_score_mayor_que_urgente() -> None:
    """Calcula los datos de vencimiento sin decidir ni devolver un estado."""
    hoy = date(2026, 12, 28)
    vencido = calcular_prioridad(
        {"fecha_escrito": "2026-12-21", "plazo_dias": 3},
        hoy,
    )
    urgente = calcular_prioridad(
        {"fecha_escrito": "2026-12-28", "plazo_dias": 3},
        hoy,
    )

    assert vencido["vencimiento"] == date(2026, 12, 24)
    assert vencido["dias_habiles_restantes"] == -1
    assert vencido["motivo"] == "Vencido hace 1 día hábil"
    assert vencido["score"] > urgente["score"]
    assert "prioridad" not in vencido


def test_tres_dias_habiles_restantes_se_calculan_sin_decidir_estado() -> None:
    """Incluye el límite superior de tres días en los datos de vencimiento."""
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-28", "plazo_dias": 3},
        date(2026, 12, 28),
    )

    assert resultado["vencimiento"] == date(2026, 12, 31)
    assert resultado["dias_habiles_restantes"] == 3
    assert resultado["motivo"] == "Vence en 3 días hábiles"
    assert "prioridad" not in resultado


def test_motivos_de_vencimiento_hoy_y_manana() -> None:
    """Redacta correctamente el vencimiento de hoy y el del día siguiente."""
    vence_hoy = calcular_prioridad(
        {"fecha_escrito": "2026-12-28", "plazo_dias": 0},
        date(2026, 12, 28),
    )
    vence_manana = calcular_prioridad(
        {"fecha_escrito": "2026-12-28", "plazo_dias": 1},
        date(2026, 12, 28),
    )

    assert vence_hoy["motivo"] == "Vence hoy"
    assert vence_manana["motivo"] == "Vence en 1 día hábil"


def test_fecha_providencia_es_base_y_fecha_mas_reciente_es_movimiento() -> None:
    """Usa la providencia como base y la fecha más reciente como movimiento."""
    resultado = calcular_prioridad(
        {
            "fecha_escrito": "2026-12-21",
            "fecha_providencia": "2026-12-28",
            "plazo_dias": 3,
        },
        date(2026, 12, 28),
    )

    assert resultado["vencimiento"] == date(2026, 12, 31)
    assert resultado["dias_sin_movimiento"] == 0


def test_siete_dias_sin_movimiento_sin_plazo_aporta_score_y_motivo() -> None:
    """Calcula el seguimiento por inactividad sin asignar un estado."""
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-14", "plazo_dias": None},
        date(2026, 12, 21),
    )

    assert resultado["dias_sin_movimiento"] == 7
    assert resultado["vencimiento"] is None
    assert resultado["dias_habiles_restantes"] is None
    assert resultado["motivo"] == "Sin movimiento hace 7 días"
    assert "prioridad" not in resultado


def test_sin_plazo_y_seis_dias_conserva_motivo_y_score_cero() -> None:
    """Con menos de siete días, conserva urgencia baja sin elevar el score."""
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-15", "plazo_dias": None},
        date(2026, 12, 21),
    )

    assert resultado["dias_sin_movimiento"] == 6
    assert resultado["vencimiento"] is None
    assert resultado["dias_habiles_restantes"] is None
    assert resultado["motivo"] == "Sin movimiento hace 6 días"
    assert resultado["score"] == 1.0


def test_sin_fechas_devuelve_revision_manual_sin_estado() -> None:
    """Sin fechas, deja cálculos vacíos y explica la revisión requerida."""
    resultado = calcular_prioridad(
        {"fecha_escrito": None, "fecha_providencia": None, "plazo_dias": 5},
        date(2026, 12, 28),
    )

    assert resultado == {
        "vencimiento": None,
        "dias_habiles_restantes": None,
        "dias_sin_movimiento": None,
        "motivo": "Revisar manualmente: no se detectaron fechas",
        "score": 1.5,
    }


def test_dias_sin_movimiento_futuro_tiene_minimo_cero() -> None:
    """Una fecha posterior a hoy no produce días sin movimiento negativos."""
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-29", "plazo_dias": None},
        date(2026, 12, 28),
    )

    assert resultado["dias_sin_movimiento"] == 0


def test_score_mantiene_orden_de_vencimientos_y_casos() -> None:
    """Conserva el orden de score sin usarlo para determinar el estado."""
    hoy = date(2026, 12, 28)
    resultados = [
        calcular_prioridad(
            {"fecha_escrito": "2026-12-21", "plazo_dias": 1},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": "2026-12-21", "plazo_dias": 3},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": "2026-12-28", "plazo_dias": 0},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": "2026-12-28", "plazo_dias": 3},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": "2026-12-14", "plazo_dias": None},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": "2026-12-21", "plazo_dias": None},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": None, "fecha_providencia": None},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": "2026-12-28", "plazo_dias": 4},
            hoy,
        ),
    ]

    scores: list[float] = []
    for resultado in resultados:
        score = resultado["score"]
        assert isinstance(score, (int, float))
        scores.append(float(score))

    assert scores == sorted(scores, reverse=True)


def test_calcular_urgencia_distingue_vencido_de_vence_hoy() -> None:
    """Separa el vencimiento pasado del vencimiento que cae hoy."""
    campos_vencidos = {"fecha_escrito": "2026-12-21", "plazo_dias": 3}
    campos_hoy = {"fecha_escrito": "2026-12-28", "plazo_dias": 0}
    hoy = date(2026, 12, 28)

    assert calcular_urgencia(campos_vencidos, hoy) == "vencido"
    assert calcular_urgencia(campos_hoy, hoy) == "urgente"
    assert calcular_prioridad(campos_vencidos, hoy)["motivo"] == (
        "Vencido hace 1 día hábil"
    )
    assert calcular_prioridad(campos_hoy, hoy)["motivo"] == "Vence hoy"


@pytest.mark.parametrize(
    ("campos", "hoy", "estado", "motivo", "score"),
    [
        (
            {"fecha_escrito": "2026-12-21", "plazo_dias": 3},
            date(2026, 12, 28),
            "vencido",
            "Vencido hace 1 día hábil",
            4.5,
        ),
        (
            {"fecha_escrito": "2026-12-28", "plazo_dias": 0},
            date(2026, 12, 28),
            "urgente",
            "Vence hoy",
            3.75,
        ),
        (
            {"fecha_escrito": "2026-12-14", "plazo_dias": None},
            date(2026, 12, 21),
            "inactividad",
            "Sin movimiento hace 7 días",
            2.875,
        ),
        (
            {"fecha_escrito": "2026-12-28", "plazo_dias": 4},
            date(2026, 12, 28),
            "sin_urgencia",
            "Dentro del plazo",
            1.0,
        ),
        (
            {"fecha_escrito": None, "fecha_providencia": None, "plazo_dias": None},
            date(2026, 12, 28),
            "revision_manual",
            "Revisar manualmente: no se detectaron fechas",
            1.5,
        ),
    ],
)
def test_motivo_y_score_coherentes_con_estado(
    campos: dict[str, object],
    hoy: date,
    estado: str,
    motivo: str,
    score: float,
) -> None:
    """Los datos auxiliares describen y jerarquizan el estado calculado."""
    calculos = calcular_prioridad(campos, hoy)

    assert calcular_urgencia(campos, hoy) == estado
    assert calculos["motivo"] == motivo
    assert calculos["score"] == score


@pytest.mark.parametrize(
    ("plazo", "esperado"),
    [
        (0, "urgente"),
        (1, "urgente"),
        (2, "urgente"),
        (3, "urgente"),
        (4, "sin_urgencia"),
    ],
)
def test_calcular_urgencia_limites_habiles(plazo: int, esperado: str) -> None:
    """Clasifica vencimientos de cero a cuatro días hábiles."""
    campos = {"fecha_escrito": "2026-12-28", "plazo_dias": plazo}

    assert calcular_urgencia(campos, date(2026, 12, 28)) == esperado


def test_calcular_urgencia_plazo_vencido() -> None:
    """Un vencimiento anterior a hoy se clasifica como vencido."""
    campos = {"fecha_escrito": "2026-12-21", "plazo_dias": 3}

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "vencido"


def test_calcular_urgencia_salta_fin_de_semana() -> None:
    """El cálculo de vencimiento reutiliza el calendario hábil del proyecto."""
    campos = {"fecha_escrito": "2026-12-18", "plazo_dias": 1}

    assert calcular_urgencia(campos, date(2026, 12, 21)) == "urgente"


def test_calcular_urgencia_salta_feriado_argentino() -> None:
    """El vencimiento respeta el feriado nacional de Navidad."""
    campos = {"fecha_escrito": "2026-12-24", "plazo_dias": 1}

    assert calcular_urgencia(campos, date(2026, 12, 24)) == "urgente"


@pytest.mark.parametrize(
    ("fecha", "esperado"),
    [
        ("2026-12-15", "sin_urgencia"),
        ("2026-12-14", "inactividad"),
    ],
)
def test_calcular_urgencia_limites_inactividad(
    fecha: str,
    esperado: str,
) -> None:
    """Clasifica seis y siete días corridos sin plazo."""
    campos = {
        "plazo_dias": None,
        "fecha_escrito": fecha,
        "autor_escrito": "sin_definir",
    }

    assert calcular_urgencia(campos, date(2026, 12, 21)) == esperado


@pytest.mark.parametrize(
    ("dias", "estado"),
    [(10, "sin_urgencia"), (25, "inactividad")],
)
def test_escrito_propio_usa_umbral_de_veintiun_dias(
    dias: int,
    estado: str,
) -> None:
    """Ignora el plazo propio y prioriza solo al superar 21 días inactivo."""
    hoy = date(2026, 12, 28)
    fecha = date.fromordinal(hoy.toordinal() - dias).isoformat()
    campos = {
        "fecha_escrito": fecha,
        "plazo_dias": None,
        "autor_escrito": "propio",
    }

    assert calcular_urgencia(campos, hoy) == estado


def test_escrito_propio_no_se_clasifica_vencido_por_su_plazo() -> None:
    """Ignora un plazo vencido cuando el autor del escrito es propio."""
    campos = {
        "fecha_escrito": "2026-12-01",
        "plazo_dias": 1,
        "autor_escrito": "propio",
    }

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "inactividad"


def test_escrito_propio_menciona_autor_y_umbral_en_el_motivo() -> None:
    """El motivo explica el umbral distinto aplicado al escrito propio."""
    calculos = calcular_prioridad(
        {
            "fecha_escrito": "2026-12-03",
            "autor_escrito": "propio",
            "plazo_dias": None,
        },
        date(2026, 12, 28),
    )

    assert calculos["motivo"] == (
        "Escrito propio: sin movimiento hace 25 días (umbral 21)"
    )


def test_escrito_de_contraparte_no_genera_inactividad() -> None:
    """La antigüedad de un escrito de contraparte no genera urgencia."""
    campos = {
        "fecha_escrito": "2026-10-29",
        "plazo_dias": None,
        "autor_escrito": "contraparte",
    }

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "sin_urgencia"


def test_escrito_del_juez_con_plazo_vencido_es_vencido() -> None:
    """El plazo de un escrito del juez mantiene el cálculo de vencimiento."""
    campos = {
        "fecha_escrito": "2026-12-21",
        "plazo_dias": 3,
        "autor_escrito": "juez",
    }

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "vencido"


@pytest.mark.parametrize(
    "autor",
    ["sin_definir", "juez", "propio", "contraparte"],
)
def test_sin_fechas_cualquier_autor_requiere_revision_manual(
    autor: str,
) -> None:
    """Mantiene la revisión manual si el expediente no tiene fechas usables."""
    campos = {
        "fecha_escrito": None,
        "fecha_providencia": None,
        "plazo_dias": None,
        "autor_escrito": autor,
    }

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "revision_manual"


def test_plazo_vigente_con_siete_dias_sin_movimiento_no_es_inactividad() -> None:
    """Con un plazo vigente, el estado depende del vencimiento y no del silencio."""
    campos = {
        "fecha_escrito": "2026-12-14",
        "plazo_dias": 30,
        "fecha_carga": "2026-12-21T12:00:00-03:00",
    }

    assert calcular_urgencia(campos, date(2026, 12, 21)) == "sin_urgencia"


def test_fecha_carga_no_se_usa_como_ultima_actuacion() -> None:
    """La carga reciente no reemplaza una fecha judicial antigua."""
    campos = {
        "fecha_escrito": "2026-12-14",
        "plazo_dias": None,
        "fecha_carga": "2026-12-21T12:00:00-03:00",
    }

    assert calcular_urgencia(campos, date(2026, 12, 21)) == "inactividad"


def test_fecha_providencia_mas_reciente_se_usa_para_inactividad() -> None:
    """La fecha más reciente entre escrito y providencia mide la inactividad."""
    campos = {
        "fecha_escrito": "2026-12-10",
        "fecha_providencia": "2026-12-15",
        "plazo_dias": None,
    }

    assert calcular_urgencia(campos, date(2026, 12, 21)) == "sin_urgencia"


def test_calcular_urgencia_fecha_invalida_es_revision_manual() -> None:
    """Una fecha incompleta requiere revisión manual."""
    campos = {"fecha_escrito": "2026-12", "plazo_dias": 3}

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "revision_manual"


def test_calcular_urgencia_sin_fechas_es_revision_manual() -> None:
    """Sin fechas usables no se calcula un estado de vencimiento o inactividad."""
    campos = {
        "fecha_escrito": None,
        "fecha_providencia": None,
        "fecha_carga": "2026-12-28T12:00:00-03:00",
        "plazo_dias": None,
    }

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "revision_manual"


def test_calcular_urgencia_plazo_invalido_es_revision_manual() -> None:
    """Un plazo no entero requiere revisión manual."""
    campos = {"fecha_escrito": "2026-12-28", "plazo_dias": True}

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "revision_manual"


def test_calcular_urgencia_fecha_base_mas_reciente_define_vencimiento() -> None:
    """La providencia más reciente es la base del plazo."""
    campos = {
        "fecha_escrito": "2026-12-21",
        "fecha_providencia": "2026-12-28",
        "plazo_dias": 4,
    }

    assert calcular_urgencia(campos, date(2026, 12, 28)) == "sin_urgencia"
