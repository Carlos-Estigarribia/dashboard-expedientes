"""Reglas puras para calcular prioridad y vencimiento de expedientes."""

from datetime import date, datetime

from dashboard_expedientes.plazos import dias_habiles_entre, sumar_dias_habiles

DIAS_URGENTE = 3
UMBRAL_INACTIVIDAD_DIAS = {
    "sin_definir": 7,
    "juez": 7,
    "propio": 21,
}
_DESCRIPCION_AUTOR = {
    "juez": "del juez",
    "propio": "propio",
}


def _convertir_fecha(valor: object) -> date | None:
    """Convierte una fecha ISO completa o ``date``; conserva los ausentes."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        if len(valor) != 10:
            raise ValueError("Fecha incompleta")
        return date.fromisoformat(valor)
    raise TypeError("Las fechas deben ser objetos date o textos ISO.")


def calcular_prioridad(
    campos: dict[str, object],
    hoy: date,
) -> dict[str, date | int | float | str | None]:
    """Calcula score, motivo y datos de vencimiento, sin decidir el estado.

    Args:
        campos: Campos devueltos por ``extraer_campos``.
        hoy: Fecha de referencia; la función no consulta la fecha del sistema.

    Returns:
        Un diccionario con score, motivo, vencimiento y días calculados.
    """
    fecha_escrito = _convertir_fecha(campos.get("fecha_escrito"))
    fecha_providencia = _convertir_fecha(campos.get("fecha_providencia"))
    fecha_base = fecha_providencia or fecha_escrito
    fechas_presentes = [
        fecha
        for fecha in (fecha_escrito, fecha_providencia)
        if fecha is not None
    ]
    fecha_reciente = max(fechas_presentes, default=None)
    autor_escrito = campos.get("autor_escrito", "sin_definir")
    if autor_escrito not in (*UMBRAL_INACTIVIDAD_DIAS, "contraparte"):
        raise ValueError("El autor del escrito no es válido.")

    if fecha_reciente is None:
        return {
            "vencimiento": None,
            "dias_habiles_restantes": None,
            "dias_sin_movimiento": None,
            "motivo": "Revisar manualmente: no se detectaron fechas",
            "score": 1.5,
        }

    dias_sin_movimiento = max(0, (hoy - fecha_reciente).days)
    plazo_dias = campos.get("plazo_dias")
    if autor_escrito == "contraparte":
        return {
            "vencimiento": None,
            "dias_habiles_restantes": None,
            "dias_sin_movimiento": dias_sin_movimiento,
            "motivo": (
                "Escrito de la contraparte: sin urgencia por plazo "
                "ni inactividad"
            ),
            "score": 1.0,
        }
    if autor_escrito == "propio":
        plazo_dias = None

    if plazo_dias is None:
        umbral = UMBRAL_INACTIVIDAD_DIAS[str(autor_escrito)]
        if autor_escrito == "sin_definir":
            motivo = (
                f"Sin movimiento hace {dias_sin_movimiento} "
                f"{'día' if dias_sin_movimiento == 1 else 'días'}"
            )
        else:
            descripcion_autor = _DESCRIPCION_AUTOR[str(autor_escrito)]
            motivo = (
                f"Escrito {descripcion_autor}: sin movimiento hace "
                f"{dias_sin_movimiento} días (umbral {umbral})"
            )
        return {
            "vencimiento": None,
            "dias_habiles_restantes": None,
            "dias_sin_movimiento": dias_sin_movimiento,
            "motivo": motivo,
            "score": (
                2.0 + dias_sin_movimiento / (dias_sin_movimiento + 1)
                if dias_sin_movimiento >= umbral
                else 1.0
            ),
        }

    if isinstance(plazo_dias, bool) or not isinstance(plazo_dias, int):
        raise TypeError("El plazo debe ser un número entero de días.")

    if fecha_base is None:
        raise ValueError("No se detectó una fecha para calcular el plazo.")

    vencimiento = sumar_dias_habiles(fecha_base, plazo_dias)
    dias_habiles_restantes = dias_habiles_entre(hoy, vencimiento)

    if dias_habiles_restantes < 0:
        atraso = abs(dias_habiles_restantes)
        score = 4.0 + atraso / (atraso + 1)
        unidad = "día hábil" if atraso == 1 else "días hábiles"
        motivo = f"Vencido hace {atraso} {unidad}"
    elif dias_habiles_restantes <= DIAS_URGENTE:
        score = 3.0 + (DIAS_URGENTE - dias_habiles_restantes) / (
            DIAS_URGENTE + 1
        )
        if dias_habiles_restantes == 0:
            motivo = "Vence hoy"
        else:
            unidad = "día hábil" if dias_habiles_restantes == 1 else "días hábiles"
            motivo = f"Vence en {dias_habiles_restantes} {unidad}"
    else:
        score = 1.0
        motivo = "Dentro del plazo"

    return {
        "vencimiento": vencimiento,
        "dias_habiles_restantes": dias_habiles_restantes,
        "dias_sin_movimiento": dias_sin_movimiento,
        "motivo": motivo,
        "score": score,
    }


def calcular_urgencia(campos: dict[str, object], hoy: date) -> str:
    """Clasifica vencimiento, inactividad o necesidad de revisión manual.

    La fecha de movimiento es la más reciente entre el escrito y la
    providencia. La fecha de carga no se usa como fecha de actividad.

    Args:
        campos: Datos extraídos del expediente.
        hoy: Fecha de referencia explícita; no consulta la fecha del sistema.

    Returns:
        ``vencido``, ``urgente``, ``inactividad``, ``sin_urgencia`` o
        ``revision_manual``.
    """
    try:
        fecha_escrito = _convertir_fecha(campos.get("fecha_escrito"))
        fecha_providencia = _convertir_fecha(campos.get("fecha_providencia"))
    except (TypeError, ValueError, OverflowError):
        return "revision_manual"

    autor_escrito = campos.get("autor_escrito", "sin_definir")
    if autor_escrito not in (*UMBRAL_INACTIVIDAD_DIAS, "contraparte"):
        return "revision_manual"

    fechas_presentes = [
        fecha
        for fecha in (fecha_escrito, fecha_providencia)
        if fecha is not None
    ]
    fecha_reciente = max(fechas_presentes, default=None)
    if fecha_reciente is None:
        return "revision_manual"

    if autor_escrito == "contraparte":
        return "sin_urgencia"

    plazo = campos.get("plazo_dias")
    if autor_escrito == "propio":
        plazo = None
    if plazo is None:
        dias_sin_movimiento = max(0, (hoy - fecha_reciente).days)
        if dias_sin_movimiento >= UMBRAL_INACTIVIDAD_DIAS[str(autor_escrito)]:
            return "inactividad"
        return "sin_urgencia"

    if isinstance(plazo, bool) or not isinstance(plazo, int):
        return "revision_manual"

    fecha_base = fecha_providencia or fecha_escrito
    if fecha_base is None:
        return "revision_manual"

    try:
        vencimiento = sumar_dias_habiles(fecha_base, plazo)
        dias_habiles_restantes = dias_habiles_entre(hoy, vencimiento)
    except OverflowError:
        return "revision_manual"
    if dias_habiles_restantes < 0:
        return "vencido"
    if dias_habiles_restantes <= DIAS_URGENTE:
        return "urgente"
    return "sin_urgencia"
