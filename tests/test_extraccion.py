"""Pruebas de extracción de texto desde archivos PDF sintéticos."""

from pathlib import Path

import pytest

from dashboard_expedientes.extraccion import extraer_texto


def _crear_pdf_sintetico(ruta: Path, textos: list[str]) -> None:
    """Genera un PDF mínimo con texto opcional en cada página."""
    objetos: dict[int, bytes] = {}
    referencias_paginas: list[str] = []

    for indice, texto in enumerate(textos):
        numero_pagina = 3 + indice * 2
        numero_contenido = numero_pagina + 1
        referencias_paginas.append(f"{numero_pagina} 0 R")

        texto_pdf = (
            texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        )
        contenido = (
            f"BT /F1 12 Tf 72 720 Td ({texto_pdf}) Tj ET".encode("ascii")
            if texto
            else b""
        )
        objetos[numero_pagina] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 "
            f"/BaseFont /Helvetica >> >> >> /Contents {numero_contenido} 0 R >>"
        ).encode("ascii")
        objetos[numero_contenido] = (
            f"<< /Length {len(contenido)} >>\nstream\n".encode("ascii")
            + contenido
            + b"\nendstream"
        )

    objetos[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objetos[2] = (
        f"<< /Type /Pages /Kids [{' '.join(referencias_paginas)}] "
        f"/Count {len(textos)} >>"
    ).encode("ascii")

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0] * (max(objetos) + 1)
    for numero, objeto in sorted(objetos.items()):
        offsets[numero] = len(pdf)
        pdf.extend(f"{numero} 0 obj\n".encode("ascii"))
        pdf.extend(objeto)
        pdf.extend(b"\nendobj\n")

    inicio_xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{inicio_xref}\n%%EOF\n"
        ).encode("ascii")
    )
    ruta.write_bytes(pdf)


def test_extraer_texto_concatenado_y_cantidad_de_paginas(tmp_path: Path) -> None:
    """Concatena el texto extraído e informa correctamente las páginas."""
    ruta_pdf = tmp_path / "sintetico.pdf"
    _crear_pdf_sintetico(ruta_pdf, ["Texto de prueba uno", "Texto de prueba dos"])

    resultado = extraer_texto(str(ruta_pdf))

    assert resultado == {
        "texto": "Texto de prueba uno\nTexto de prueba dos",
        "paginas": 2,
        "es_escaneado": False,
    }


def test_pdf_sin_texto_se_informa_como_escaneado(tmp_path: Path) -> None:
    """Marca como escaneado un PDF cuyas páginas no contienen texto."""
    ruta_pdf = tmp_path / "sin_texto.pdf"
    _crear_pdf_sintetico(ruta_pdf, [""])

    resultado = extraer_texto(str(ruta_pdf))

    assert resultado == {"texto": "", "paginas": 1, "es_escaneado": True}


def test_archivo_inexistente_informa_error_en_espanol(tmp_path: Path) -> None:
    """Informa claramente cuando la ruta del PDF no existe."""
    ruta_pdf = tmp_path / "inexistente.pdf"

    with pytest.raises(FileNotFoundError, match="No se encontró el archivo PDF"):
        extraer_texto(str(ruta_pdf))


def test_pdf_corrupto_informa_error_en_espanol(tmp_path: Path) -> None:
    """Informa claramente cuando el archivo no es un PDF válido."""
    ruta_pdf = tmp_path / "corrupto.pdf"
    ruta_pdf.write_bytes(b"esto no es un PDF")

    with pytest.raises(ValueError, match="el archivo puede estar corrupto"):
        extraer_texto(str(ruta_pdf))
