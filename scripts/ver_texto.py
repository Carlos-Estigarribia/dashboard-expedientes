"""Muestra el comienzo del texto extraído de uno o más PDFs.

Uso (desde la raíz del repo, con el venv activo):
    $env:ESCRITOS_DIR = "C:\\ruta\\a\\prueba20"
    python scripts/ver_texto.py E02 E05
"""
import os
import sys
from pathlib import Path

import pdfplumber

CARACTERES = 700


def main(nombres: list[str]) -> None:
    base = os.environ.get("ESCRITOS_DIR")
    if not base:
        sys.exit('Falta la variable ESCRITOS_DIR. Ej.: $env:ESCRITOS_DIR = "C:\\ruta\\a\\prueba20"')

    for nombre in nombres:
        ruta = Path(base) / f"{nombre}.pdf"
        with pdfplumber.open(ruta) as pdf:
            print("=====", nombre)
            print((pdf.pages[0].extract_text() or "")[:CARACTERES])


if __name__ == "__main__":
    main(sys.argv[1:])