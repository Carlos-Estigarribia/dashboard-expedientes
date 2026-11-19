"""Evalúa la detección de campos en PDF contenciosos nativos."""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_PROYECTO))
sys.path.insert(0, str(RAIZ_PROYECTO / "src"))

from dashboard_expedientes.extraccion import extraer_texto
from dashboard_expedientes.reglas import extraer_campos
from scripts.clasificar_pdfs import clasificar_pdf

COLUMNAS = (
    "archivo",
    "juzgado",
    "fuero",
    "fecha_escrito",
    "fecha_providencia",
    "plazo",
    "caratula",
    "numero_expediente",
)
CAMPOS_EXTRAIDOS = {
    "juzgado": "juzgado",
    "fuero": "fuero",
    "fecha_escrito": "fecha_escrito",
    "fecha_providencia": "fecha_providencia",
    "plazo": "plazo_dias",
    "caratula": "caratula",
    "numero_expediente": "numero_expediente",
}


def evaluar_directorio(directorio: Path) -> dict[str, int]:
    """Evalúa los PDF contenciosos nativos de una carpeta, sin recorrer subcarpetas."""
    if not directorio.is_dir():
        raise FileNotFoundError("No se encontró el directorio indicado.")

    conteos: Counter[str] = Counter(
        {
            **{campo: 0 for campo in COLUMNAS},
            "documentos_procesados": 0,
            "errores": 0,
            "campos_esenciales": 0,
        }
    )
    ruta_csv = directorio / "evaluacion.csv"
    rutas_pdf = sorted(
        (
            ruta
            for ruta in directorio.iterdir()
            if ruta.is_file() and ruta.suffix.casefold() == ".pdf"
        ),
        key=lambda ruta: ruta.name.casefold(),
    )

    with ruta_csv.open("w", newline="", encoding="utf-8-sig") as archivo_csv:
        escritor = csv.DictWriter(archivo_csv, fieldnames=COLUMNAS)
        escritor.writeheader()

        for ruta_pdf in rutas_pdf:
            try:
                clasificacion, estado = clasificar_pdf(ruta_pdf, directorio)
                if (
                    clasificacion["tipo_sugerido"] != "contencioso"
                    or estado != "nativo"
                ):
                    continue

                texto = extraer_texto(str(ruta_pdf))["texto"]
                campos = extraer_campos(texto)
            except Exception:
                conteos["errores"] += 1
                continue

            fila = {"archivo": ruta_pdf.name}
            for columna, campo in CAMPOS_EXTRAIDOS.items():
                detectado = campos[campo] is not None
                fila[columna] = "si" if detectado else "no"
                conteos[columna] += int(detectado)

            escritor.writerow(fila)
            conteos["archivo"] += 1
            conteos["documentos_procesados"] += 1
            conteos["campos_esenciales"] += int(
                all(
                    campos[campo] is not None
                    for campo in ("juzgado", "fuero", "caratula", "numero_expediente")
                )
                and any(
                    campos[campo] is not None
                    for campo in ("fecha_escrito", "fecha_providencia")
                )
            )

    return dict(conteos)


def mostrar_conteos(conteos: dict[str, int]) -> None:
    """Imprime solamente los conteos de documentos, errores y campos detectados."""
    print(f"Documentos procesados: {conteos.get('documentos_procesados', 0)}")
    print(f"Errores: {conteos.get('errores', 0)}")
    for campo in COLUMNAS:
        print(f"Campo {campo}: {conteos.get(campo, 0)}")
    print(f"Campos esenciales: {conteos.get('campos_esenciales', 0)}")


def main(argumentos: list[str] | None = None) -> None:
    """Lee la carpeta opcional y ejecuta la evaluación de sus PDF."""
    parser = argparse.ArgumentParser(
        description="Cuenta la detección de campos en PDF contenciosos nativos."
    )
    parser.add_argument(
        "directorio",
        nargs="?",
        type=Path,
        default=RAIZ_PROYECTO / "data",
        help="Carpeta con PDF (por defecto: data/). No se recorren subcarpetas.",
    )
    opciones = parser.parse_args(argumentos)
    mostrar_conteos(evaluar_directorio(opciones.directorio))


if __name__ == "__main__":
    main()
