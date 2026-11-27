import re
import sys

import pdfplumber

from dashboard_expedientes import reglas as r
from dashboard_expedientes.partes import (
    _INICIO_MATERIA,
    _SEPARADOR_PARTES,
    extraer_partes,
)

BASE = r"C:\Carlos_Local\Proyecto Integrador\Datos_Reales\prueba20"

for nombre in sys.argv[1:]:
    with pdfplumber.open(rf"{BASE}\{nombre}.pdf") as pdf:
        texto = "\n".join((pg.extract_text() or "") for pg in pdf.pages)
    cabecera = " ".join(texto.splitlines()[:9])
    sep = _SEPARADOR_PARTES.search(cabecera)
    mat = _INICIO_MATERIA.search(cabecera)
    tras_fuero = re.search(
        r"contencioso\s+administrativo(.{0,80}?)\bn\s*[°º]?\s*\d+",
        r._sin_tildes(cabecera).lower(),
    )
    caratula = r.extraer_caratula(texto)
    actor, demandado = extraer_partes(caratula)
    print(
        nombre,
        "| separador:", sep.group().strip() if sep else None,
        "| materia:", mat.group().strip() if mat else None,
        "| entre fuero y numero:", tras_fuero.group(1).strip() if tras_fuero else None,
        "| caratula:", caratula is not None,
        "| actor:", actor is not None,
        "| demandado:", demandado is not None,
    )