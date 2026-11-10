"""Pruebas de cálculo de días hábiles con fechas fijas."""

from datetime import date

from dashboard_expedientes.plazos import (
    dias_habiles_entre,
    es_dia_habil,
    sumar_dias_habiles,
)


def test_es_dia_habil_excluye_fin_de_semana_y_feriado() -> None:
    """No considera hábiles los fines de semana ni los feriados nacionales."""
    assert not es_dia_habil(date(2026, 12, 26))
    assert not es_dia_habil(date(2026, 12, 25))
    assert es_dia_habil(date(2026, 12, 24))


def test_feria_judicial_de_enero_se_puede_desactivar() -> None:
    """Excluye enero por defecto y lo incluye cuando se desactiva la feria."""
    fecha = date(2026, 1, 5)

    assert not es_dia_habil(fecha)
    assert es_dia_habil(fecha, feria_enero=False)


def test_sumar_dias_habiles_saltea_feriado_y_fin_de_semana() -> None:
    """El conteo desde el 24 de diciembre empieza el siguiente día hábil."""
    assert sumar_dias_habiles(date(2026, 12, 24), 1) == date(2026, 12, 28)
    assert sumar_dias_habiles(date(2026, 12, 24), 0) == date(2026, 12, 24)


def test_dias_habiles_entre_respeta_limites_y_direccion() -> None:
    """Excluye el inicio, incluye el final y devuelve cero para fechas iguales."""
    desde = date(2026, 12, 24)
    hasta = date(2026, 12, 28)

    assert dias_habiles_entre(desde, hasta) == 1
    assert dias_habiles_entre(hasta, desde) == -1
    assert dias_habiles_entre(desde, desde) == 0
