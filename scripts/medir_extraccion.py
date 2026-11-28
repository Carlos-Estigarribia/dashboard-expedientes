"""Corre la extracción sobre todos los PDFs de una carpeta y genera un CSV.

Uso (desde la raíz del repo, con el venv activo):
    $env:PYTHONPATH = "src"
    python scripts/medir_extraccion.py "C:\\ruta\\a\\prueba20"
"""
import csv
import sys
from pathlib import Path

import pdfplumber

from dashboard_expedientes.reglas import extraer_campos

CAMPOS = [
    "caratula", "actor", "demandado", "numero_expediente", "juzgado",
    "fuero", "fecha_escrito", "fecha_providencia", "plazo_dias",
]


def leer_texto(pdf: Path) -> str:
    with pdfplumber.open(pdf) as doc:
        return "\n".join(pagina.extract_text() or "" for pagina in doc.pages)


def main(carpeta: Path) -> None:
    pdfs = sorted(carpeta.glob("*.pdf"))
    filas = []
    for pdf in pdfs:
        campos = extraer_campos(leer_texto(pdf))
        fila = {"escrito": pdf.stem}
        for nombre in CAMPOS:
            valor = campos[nombre]
            fila[nombre] = "" if valor is None else valor
        filas.append(fila)

    salida = carpeta / "resultados_extraccion.csv"
    with open(salida, "w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=["escrito", *CAMPOS])
        escritor.writeheader()
        escritor.writerows(filas)

    print(f"{len(pdfs)} escritos procesados -> {salida}\n")
    print("Campos NO detectados por columna:")
    for nombre in CAMPOS:
        vacios = sum(1 for f in filas if f[nombre] == "")
        print(f"  {nombre:20s} {vacios:2d}/{len(filas)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))