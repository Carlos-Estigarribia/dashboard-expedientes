"""Reglas puras para calcular prioridad y vencimiento de expedientes."""

from datetime import date, datetime

from dashboard_expedientes.plazos import dias_habiles_entre, sumar_dias_habiles

DIAS_URGENTE = 3
DIAS_ATENCION = 7

# Umbrales usados por la priorización simple del expediente.
UMBRAL_CRITICO = 1
UMBRAL_PROXIMO = 3
UMBRAL_INACTIVIDAD = 7

FERIADOS = [
    date(2026, 1, 1),
    date(2026, 12, 25),
]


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


def _convertir_fecha_urgencia(valor: object) -> date | None:
    """Convierte una fecha completa de tipo date o texto ISO."""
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
    raise TypeError("La fecha debe ser date o texto ISO.")


def _es_dia_habil_sintetico(fecha: date) -> bool:
    """Indica si una fecha es hábil según fines de semana y feriados sintéticos."""
    return fecha.weekday() < 5 and fecha not in FERIADOS


def _sumar_dias_habiles_sinteticos(fecha: date, dias: int) -> date:
    """Suma días hábiles sin contar fines de semana ni feriados sintéticos."""
    if dias == 0:
        return fecha

    paso = 1 if dias > 0 else -1
    pendientes = abs(dias)
    resultado = fecha

    while pendientes:
        resultado = date.fromordinal(resultado.toordinal() + paso)
        if _es_dia_habil_sintetico(resultado):
            pendientes -= 1

    return resultado


def _dias_habiles_sinteticos(desde: date, hasta: date) -> int:
    """Cuenta días hábiles sintéticos desde una fecha hasta otra."""
    if desde == hasta:
        return 0

    paso = 1 if hasta > desde else -1
    cantidad = 0
    actual = desde

    while actual != hasta:
        actual = date.fromordinal(actual.toordinal() + paso)
        if _es_dia_habil_sintetico(actual):
            cantidad += paso

    return cantidad


def calcular_urgencia(campos: dict[str, object], hoy: date) -> str:
    """Clasifica un expediente según vencimiento e inactividad.

    Las reglas se evalúan en este orden: revisión manual, crítico, próximo,
    inactividad y sin urgencia.

    Args:
        campos: Datos extraídos del expediente.
        hoy: Fecha de referencia explícita; no consulta la fecha del sistema.

    Returns:
        Una de las categorías ``revision_manual``, ``critico``, ``proximo``,
        ``inactividad`` o ``sin_urgencia``.
    """
    campos_clave = (
        "juzgado",
        "fuero",
        "actor",
        "demandado",
        "caratula",
        "numero_expediente",
    )
    if any(
        nombre in campos and (campos[nombre] is None or campos[nombre] == "")
        for nombre in campos_clave
    ):
        return "revision_manual"

    fechas = (
        "fecha_escrito",
        "fecha_providencia",
        "fecha_ultima_actuacion",
    )
    for nombre in fechas:
        valor = campos.get(nombre)
        if valor is not None:
            try:
                _convertir_fecha_urgencia(valor)
            except (TypeError, ValueError, OverflowError):
                return "revision_manual"

    plazo = campos.get("plazo_dias")
    if plazo is not None:
        if isinstance(plazo, bool) or not isinstance(plazo, int):
            return "revision_manual"

        try:
            fecha_escrito = _convertir_fecha_urgencia(
                campos.get("fecha_escrito")
            )
            fecha_providencia = _convertir_fecha_urgencia(
                campos.get("fecha_providencia")
            )
        except (TypeError, ValueError, OverflowError):
            return "revision_manual"

        fecha_base = fecha_providencia or fecha_escrito
        if fecha_base is None:
            return "revision_manual"

        vencimiento = _sumar_dias_habiles_sinteticos(fecha_base, plazo)
        restantes = _dias_habiles_sinteticos(hoy, vencimiento)

        if restantes <= UMBRAL_CRITICO:
            return "critico"
        if restantes <= UMBRAL_PROXIMO:
            return "proximo"
        return "sin_urgencia"

    try:
        fecha_ultima = _convertir_fecha_urgencia(
            campos.get("fecha_ultima_actuacion")
        )
        if fecha_ultima is None:
            fecha_escrito = _convertir_fecha_urgencia(
                campos.get("fecha_escrito")
            )
            fecha_providencia = _convertir_fecha_urgencia(
                campos.get("fecha_providencia")
            )
            fechas_presentes = [
                fecha
                for fecha in (fecha_escrito, fecha_providencia)
                if fecha is not None
            ]
            fecha_ultima = max(fechas_presentes, default=None)
    except (TypeError, ValueError, OverflowError):
        return "revision_manual"

    if fecha_ultima is None:
        return "revision_manual"

    dias_sin_movimiento = max(0, (hoy - fecha_ultima).days)
    if dias_sin_movimiento >= UMBRAL_INACTIVIDAD:
        return "inactividad"
    return "sin_urgencia"
