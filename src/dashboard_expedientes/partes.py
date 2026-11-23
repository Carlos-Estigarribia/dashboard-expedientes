"""Deriva actor y demandado de la carátula ("ACTOR c/ DEMANDADO s/ MATERIA")."""
from __future__ import annotations

import re

# "c/", "contra" o "vs" rodeados de espacios; se corta solo en el primero.
_SEPARADOR_PARTES = re.compile(r"\s+(?:c\s*/|contra|vs\.?)\s+", re.IGNORECASE)
# "s/" o "sobre" marcan dónde empieza la materia del juicio.
_INICIO_MATERIA = re.compile(r"(?:^|\s+)(?:s\s*/|sobre)\s+", re.IGNORECASE)
_BORDES = " \t\r\n.,;:-–—"


def _limpiar(texto: str) -> str | None:
    limpio = re.sub(r"\s+", " ", texto).strip(_BORDES)
    return limpio or None


def extraer_partes(caratula: str | None) -> tuple[str | None, str | None]:
    """Devuelve (actor, demandado) tal como figuran en la carátula.

    Si la carátula no tiene la forma "A c/ B", no se puede saber quién es
    cada parte y se devuelve (None, None) para que se revise a mano.
    """
    if not caratula:
        return None, None
    partes = _SEPARADOR_PARTES.split(caratula, maxsplit=1)
    if len(partes) != 2:
        return None, None
    actor = _limpiar(_INICIO_MATERIA.split(partes[0], maxsplit=1)[0])
    demandado = _limpiar(_INICIO_MATERIA.split(partes[1], maxsplit=1)[0])
    if actor is None or demandado is None:
        return None, None
    return actor, demandado
