"""Reglas puras para calcular prioridad y vencimiento de expedientes."""

from datetime import date, datetime

from dashboard_expedientes.plazos import dias_habiles_entre, sumar_dias_habiles

DIAS_URGENTE = 3
DIAS_ATENCION = 7


def _convertir_fecha(valor: object) -> date | None:
    """Convierte una fecha ISO o ``date``; conserva los valores ausentes."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        return date.fromisoformat(valor)
    raise TypeError("Las fechas deben ser objetos date o textos ISO.")


def calcular_prioridad(
    campos: dict[str, object],
    hoy: date,
) -> dict[str, date | int | float | str | None]:
    """Calcula vencimiento, días sin movimiento, prioridad, motivo y score.

    Args:
        campos: Campos devueltos por ``extraer_campos``.
        hoy: Fecha de referencia; la función no consulta la fecha del sistema.

    Returns:
        Un diccionario con los cálculos y la prioridad del expediente.
    """
    fecha_escrito = _convertir_fecha(campos.get("fecha_escrito"))
    fecha_providencia = _convertir_fecha(campos.get("fecha_providencia"))
    fecha_base = fecha_providencia or fecha_escrito
    fecha_reciente = max(
        (fecha for fecha in (fecha_escrito, fecha_providencia) if fecha is not None),
        default=None,
    )

    if fecha_reciente is None:
        return {
            "vencimiento": None,
            "dias_habiles_restantes": None,
            "dias_sin_movimiento": None,
            "prioridad": "sin_plazo",
            "motivo": "No se detectaron fechas",
            "score": 0.0,
        }

    dias_sin_movimiento = max(0, (hoy - fecha_reciente).days)
    plazo_dias = campos.get("plazo_dias")

    if fecha_base is None:
        raise RuntimeError("No se pudo determinar la fecha base del plazo.")

    if plazo_dias is None:
        prioridad = (
            "atencion"
            if dias_sin_movimiento >= DIAS_ATENCION
            else "sin_plazo"
        )
        return {
            "vencimiento": None,
            "dias_habiles_restantes": None,
            "dias_sin_movimiento": dias_sin_movimiento,
            "prioridad": prioridad,
            "motivo": (
                f"Sin movimiento hace {dias_sin_movimiento} "
                f"{'día' if dias_sin_movimiento == 1 else 'días'}"
                if prioridad == "atencion"
                else "No se detectó plazo"
            ),
            "score": (
                2.0 + dias_sin_movimiento / (dias_sin_movimiento + 1)
                if prioridad == "atencion"
                else 0.0
            ),
        }

    if not isinstance(plazo_dias, int):
        raise TypeError("El plazo debe ser un número entero de días.")

    vencimiento = sumar_dias_habiles(fecha_base, plazo_dias)
    dias_habiles_restantes = dias_habiles_entre(hoy, vencimiento)

    if dias_habiles_restantes < 0:
        prioridad = "vencido"
        atraso = abs(dias_habiles_restantes)
        score = 4.0 + atraso / (atraso + 1)
        unidad = "día hábil" if atraso == 1 else "días hábiles"
        motivo = f"Vencido hace {atraso} {unidad}"
    elif dias_habiles_restantes <= DIAS_URGENTE:
        prioridad = "urgente"
        score = 3.0 + (DIAS_URGENTE - dias_habiles_restantes) / (
            DIAS_URGENTE + 1
        )
        if dias_habiles_restantes == 0:
            motivo = "Vence hoy"
        else:
            unidad = "día hábil" if dias_habiles_restantes == 1 else "días hábiles"
            motivo = f"Vence en {dias_habiles_restantes} {unidad}"
    elif dias_sin_movimiento >= DIAS_ATENCION:
        prioridad = "atencion"
        score = 2.0 + dias_sin_movimiento / (dias_sin_movimiento + 1)
        unidad = "día" if dias_sin_movimiento == 1 else "días"
        motivo = f"Sin movimiento hace {dias_sin_movimiento} {unidad}"
    else:
        prioridad = "normal"
        score = 1.0
        motivo = "Dentro del plazo"

    return {
        "vencimiento": vencimiento,
        "dias_habiles_restantes": dias_habiles_restantes,
        "dias_sin_movimiento": dias_sin_movimiento,
        "prioridad": prioridad,
        "motivo": motivo,
        "score": score,
    }
