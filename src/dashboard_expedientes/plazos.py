"""Cálculo de plazos en días hábiles para expedientes judiciales."""

from datetime import date, timedelta

import holidays


def es_dia_habil(fecha: date, feria_enero: bool = True) -> bool:
    """Indica si una fecha es hábil según fines de semana, feriados y feria.

    Args:
        fecha: Día que se desea evaluar.
        feria_enero: Si es ``True``, excluye todos los días de enero.

    Returns:
        ``True`` cuando la fecha es un día hábil.
    """
    if fecha.weekday() >= 5:
        return False
    if feria_enero and fecha.month == 1:
        return False

    feriados = holidays.Argentina(years=[fecha.year])
    return fecha not in feriados


def sumar_dias_habiles(
    fecha: date,
    dias: int,
    feria_enero: bool = True,
) -> date:
    """Suma días hábiles, comenzando el conteo el día posterior a la fecha.

    Para cantidades negativas, cuenta hacia atrás desde el día anterior.

    Args:
        fecha: Fecha desde la que se inicia el conteo.
        dias: Cantidad de días hábiles a sumar o restar.
        feria_enero: Si es ``True``, excluye todos los días de enero.

    Returns:
        La fecha resultante. Si ``dias`` es cero, devuelve ``fecha``.
    """
    if dias == 0:
        return fecha

    paso = 1 if dias > 0 else -1
    pendientes = abs(dias)
    resultado = fecha

    while pendientes:
        resultado += timedelta(days=paso)
        if es_dia_habil(resultado, feria_enero=feria_enero):
            pendientes -= 1

    return resultado


def dias_habiles_entre(
    desde: date,
    hasta: date,
    feria_enero: bool = True,
) -> int:
    """Cuenta días hábiles en el intervalo orientado ``(desde, hasta]``.

    Si ``hasta`` es anterior a ``desde``, devuelve el conteo negativo de los
    días hábiles del intervalo invertido, excluyendo ``hasta`` e incluyendo
    ``desde``.

    Args:
        desde: Fecha inicial, excluida en el conteo hacia adelante.
        hasta: Fecha final, incluida en el conteo hacia adelante.
        feria_enero: Si es ``True``, excluye todos los días de enero.

    Returns:
        Cantidad positiva, cero o negativa de días hábiles.
    """
    if desde == hasta:
        return 0

    paso = 1 if hasta > desde else -1
    resultado = 0
    fecha_actual = desde

    while fecha_actual != hasta:
        fecha_actual += timedelta(days=paso)
        if es_dia_habil(fecha_actual, feria_enero=feria_enero):
            resultado += paso

    return resultado
