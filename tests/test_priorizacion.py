"""Pruebas de priorización con fechas fijas y sin documentos reales."""

from datetime import date

import dashboard_expedientes.priorizacion as priorizacion
import pytest

from dashboard_expedientes.priorizacion import calcular_prioridad


def test_prioridad_vencida_y_score_mayor_que_urgente() -> None:
    """Clasifica un plazo vencido y le asigna score superior al urgente."""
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
    assert vencido["prioridad"] == "vencido"
    assert vencido["motivo"] == "Vencido hace 1 día hábil"
    assert vencido["score"] > urgente["score"]


def test_tres_dias_habiles_restantes_es_urgente() -> None:
    """Incluye el límite superior de tres días en la prioridad urgente."""
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-28", "plazo_dias": 3},
        date(2026, 12, 28),
    )

    assert resultado["vencimiento"] == date(2026, 12, 31)
    assert resultado["dias_habiles_restantes"] == 3
    assert resultado["prioridad"] == "urgente"


def test_motivos_urgentes_usan_redaccion_singular() -> None:
    """Redacta correctamente el vencimiento de hoy y el de mañana."""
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


def test_motivo_sin_movimiento_en_singular(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Usa «día» en singular cuando se alcanza el umbral de un día."""
    monkeypatch.setattr(priorizacion, "DIAS_ATENCION", 1)
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-27", "plazo_dias": None},
        date(2026, 12, 28),
    )

    assert resultado["motivo"] == "Sin movimiento hace 1 día"


def test_fecha_providencia_es_base_y_fecha_mas_reciente_es_movimiento() -> None:
    """Prefiere la providencia para el plazo y la fecha más reciente para actividad."""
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


def test_siete_dias_sin_movimiento_es_atencion() -> None:
    """Incluye el límite de siete días corridos en la prioridad de atención."""
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-21", "plazo_dias": None},
        date(2026, 12, 28),
    )

    assert resultado["dias_sin_movimiento"] == 7
    assert resultado["vencimiento"] is None
    assert resultado["dias_habiles_restantes"] is None
    assert resultado["prioridad"] == "atencion"


def test_fecha_sin_plazo_y_sin_demora_no_inventa_vencimiento() -> None:
    """Sin plazo y con menos de siete días, conserva la prioridad sin_plazo."""
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-22", "plazo_dias": None},
        date(2026, 12, 28),
    )

    assert resultado["dias_sin_movimiento"] == 6
    assert resultado["vencimiento"] is None
    assert resultado["dias_habiles_restantes"] is None
    assert resultado["prioridad"] == "sin_plazo"
    assert resultado["motivo"] == "No se detectó plazo"


def test_sin_fechas_devuelve_calculos_none() -> None:
    """Cuando no hay fechas, deja los cálculos sin valor y explica el motivo."""
    resultado = calcular_prioridad(
        {"fecha_escrito": None, "fecha_providencia": None, "plazo_dias": 5},
        date(2026, 12, 28),
    )

    assert resultado == {
        "vencimiento": None,
        "dias_habiles_restantes": None,
        "dias_sin_movimiento": None,
        "prioridad": "sin_plazo",
        "motivo": "No se detectaron fechas",
        "score": 0.0,
    }


def test_dias_sin_movimiento_futuro_tiene_minimo_cero() -> None:
    """Una fecha posterior a hoy no produce días sin movimiento negativos."""
    resultado = calcular_prioridad(
        {"fecha_escrito": "2026-12-29", "plazo_dias": None},
        date(2026, 12, 28),
    )

    assert resultado["dias_sin_movimiento"] == 0


def test_score_respeta_orden_y_suborden_de_prioridades() -> None:
    """Ordena categorías y casos dentro de vencido, urgente y atención."""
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
            {"fecha_escrito": "2026-12-20", "plazo_dias": None},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": "2026-12-21", "plazo_dias": None},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": "2026-12-28", "plazo_dias": 4},
            hoy,
        ),
        calcular_prioridad(
            {"fecha_escrito": None, "fecha_providencia": None},
            hoy,
        ),
    ]

    scores: list[float] = []
    for resultado in resultados:
        score = resultado["score"]
        assert isinstance(score, (int, float))
        scores.append(float(score))

    assert scores == sorted(scores, reverse=True)


def test_calcular_urgencia_vencimiento_hoy_es_critico() -> None:
    """Vence hoy: prioridad crítica."""
    campos = {
        "fecha_escrito": "2026-12-28",
        "plazo_dias": 0,
        "fecha_ultima_actuacion": "2026-12-28",
    }

    assert priorizacion.calcular_urgencia(campos, date(2026, 12, 28)) == "critico"


@pytest.mark.parametrize(
    ("plazo", "esperado"),
    [
        (1, "critico"),
        (2, "proximo"),
        (3, "proximo"),
        (4, "sin_urgencia"),
    ],
)
def test_calcular_urgencia_limites_habiles(plazo: int, esperado: str) -> None:
    """Clasifica los límites de uno, dos, tres y cuatro días hábiles."""
    campos = {
        "fecha_escrito": "2026-12-28",
        "plazo_dias": plazo,
        "fecha_ultima_actuacion": "2026-12-28",
    }

    assert priorizacion.calcular_urgencia(
        campos,
        date(2026, 12, 28),
    ) == esperado


def test_calcular_urgencia_plazo_vencido_es_critico() -> None:
    """Un vencimiento anterior a hoy es crítico."""
    campos = {
        "fecha_escrito": "2026-12-21",
        "plazo_dias": 1,
        "fecha_ultima_actuacion": "2026-12-21",
    }

    assert priorizacion.calcular_urgencia(campos, date(2026, 12, 29)) == "critico"


def test_calcular_urgencia_salta_fin_de_semana() -> None:
    """El vencimiento no cae en sábado ni domingo."""
    campos = {
        "fecha_escrito": "2026-12-18",
        "plazo_dias": 1,
        "fecha_ultima_actuacion": "2026-12-18",
    }

    assert priorizacion.calcular_urgencia(campos, date(2026, 12, 21)) == "critico"


def test_calcular_urgencia_salta_feriado_sintetico() -> None:
    """El vencimiento no cae en el feriado sintético del módulo."""
    campos = {
        "fecha_escrito": "2026-12-24",
        "plazo_dias": 1,
        "fecha_ultima_actuacion": "2026-12-24",
    }

    assert priorizacion.calcular_urgencia(campos, date(2026, 12, 24)) == "critico"


@pytest.mark.parametrize(
    ("dias", "esperado"),
    [
        (6, "sin_urgencia"),
        (7, "inactividad"),
    ],
)
def test_calcular_urgencia_limites_inactividad(dias: int, esperado: str) -> None:
    """Clasifica seis y siete días corridos de inactividad."""
    campos = {
        "plazo_dias": None,
        "fecha_ultima_actuacion": f"2026-12-{21 - dias}",
    }

    assert priorizacion.calcular_urgencia(
        campos,
        date(2026, 12, 21),
    ) == esperado


def test_calcular_urgencia_plazo_gana_sobre_inactividad() -> None:
    """Un plazo presente prevalece sobre una actuación antigua."""
    campos = {
        "fecha_escrito": "2026-12-28",
        "plazo_dias": 3,
        "fecha_ultima_actuacion": "2026-12-01",
    }

    assert priorizacion.calcular_urgencia(campos, date(2026, 12, 28)) == "proximo"


def test_calcular_urgencia_fecha_sin_dia_es_revision_manual() -> None:
    """Una fecha incompleta requiere revisión manual."""
    campos = {
        "fecha_escrito": "2026-12",
        "plazo_dias": 3,
        "fecha_ultima_actuacion": "2026-12-28",
    }

    assert priorizacion.calcular_urgencia(
        campos,
        date(2026, 12, 28),
    ) == "revision_manual"


def test_calcular_urgencia_sin_fecha_ultima_es_revision_manual() -> None:
    """Sin fecha de última actuación no se puede medir inactividad."""
    campos = {
        "plazo_dias": None,
    }

    assert priorizacion.calcular_urgencia(
        campos,
        date(2026, 12, 28),
    ) == "revision_manual"


def test_calcular_urgencia_fin_de_semana_no_cuenta_dias_corridos() -> None:
    """Cuenta tres días hábiles desde un jueves y obtiene próximo."""
    campos = {
        "fecha_escrito": "2026-12-10",
        "plazo_dias": 3,
    }

    assert priorizacion.calcular_urgencia(
        campos,
        date(2026, 12, 10),
    ) == "proximo"


def test_calcular_urgencia_feriado_sintetico_cambia_categoria() -> None:
    """El 25-12-2026 desplaza el vencimiento entre próximo y sin urgencia."""
    campos = {
        "fecha_escrito": "2026-12-24",
        "plazo_dias": 4,
    }

    assert priorizacion.calcular_urgencia(
        campos,
        date(2026, 12, 25),
    ) == "sin_urgencia"


def test_calcular_urgencia_plazo_sin_fecha_base_es_revision_manual() -> None:
    """Un plazo presente sin fecha base no puede calcularse."""
    campos = {
        "plazo_dias": 3,
        "fecha_escrito": None,
    }

    assert priorizacion.calcular_urgencia(
        campos,
        date(2026, 12, 10),
    ) == "revision_manual"
