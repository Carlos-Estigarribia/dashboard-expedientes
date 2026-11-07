"""Extracción de texto desde escritos judiciales en formato PDF."""

from pathlib import Path

import pdfplumber
from pdfminer.pdfexceptions import PDFException
from pdfplumber.utils.exceptions import PdfminerException


def extraer_texto(ruta_pdf: str) -> dict:
    """Extrae y concatena el texto de un PDF e indica si requiere OCR.

    Args:
        ruta_pdf: Ruta al archivo PDF que se desea leer.

    Returns:
        Un diccionario con el texto, la cantidad de páginas y si no se
        encontró texto extraíble.

    Raises:
        FileNotFoundError: Si no existe el archivo indicado.
        ValueError: Si el archivo no es un PDF válido o está corrupto.
    """
    if not Path(ruta_pdf).is_file():
        raise FileNotFoundError(f"No se encontró el archivo PDF: {ruta_pdf}")

    try:
        with pdfplumber.open(ruta_pdf) as pdf:
            textos = [pagina.extract_text() or "" for pagina in pdf.pages]
    except (PDFException, PdfminerException) as error:
        raise ValueError(
            f"No se pudo leer el PDF '{ruta_pdf}': el archivo puede estar "
            "corrupto o no ser un PDF válido."
        ) from error

    texto = "\n".join(textos)
    return {
        "texto": texto,
        "paginas": len(textos),
        "es_escaneado": not texto.strip(),
    }
