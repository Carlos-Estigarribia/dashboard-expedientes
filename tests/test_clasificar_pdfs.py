"""Pruebas de clasificación con documentos PDF sintéticos."""

import csv
from pathlib import Path

import pytest

from scripts.clasificar_pdfs import clasificar_directorio, sugerir_tipo
from tests.test_extraccion import _crear_pdf_sintetico


def test_clasifica_pdfs_sinteticos_y_omite_carpetas_excluidas(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Genera el CSV esperado sin exponer texto de los documentos."""
    directorio_data = tmp_path / "data"
    directorio_data.mkdir()
    _crear_pdf_sintetico(
        directorio_data / "demanda.pdf",
        ["DEMANDA de prueba", "Texto adicional"],
    )
    _crear_pdf_sintetico(
        directorio_data / "ambiguo.pdf",
        ["Acta de conciliacion para ciudadania"],
    )
    _crear_pdf_sintetico(
        directorio_data / "mixto.pdf",
        ["Registro de la propiedad", ""],
    )
    _crear_pdf_sintetico(directorio_data / "escaneado.pdf", ["", ""])
    _crear_pdf_sintetico(
        directorio_data / "palabra_en_tercera_pagina.pdf",
        ["Texto inicial", "Texto adicional", "DEMANDA"],
    )

    for carpeta in ("excluidos", "prueba"):
        directorio_excluido = directorio_data / carpeta
        directorio_excluido.mkdir()
        _crear_pdf_sintetico(directorio_excluido / "ignorado.pdf", ["DEMANDA"])

    clasificar_directorio(directorio_data)

    with (directorio_data / "clasificacion.csv").open(
        newline="", encoding="utf-8-sig"
    ) as archivo_csv:
        filas = list(csv.DictReader(archivo_csv))
    contenido_csv = (directorio_data / "clasificacion.csv").read_text(
        encoding="utf-8-sig"
    )
    salida = capsys.readouterr().out

    assert list(filas[0]) == [
        "archivo",
        "tamano_mb",
        "paginas",
        "paginas_con_texto",
        "paginas_sin_texto",
        "estado",
        "tipo_sugerido",
        "revisar",
    ]
    assert {fila["archivo"] for fila in filas} == {
        "demanda.pdf",
        "ambiguo.pdf",
        "mixto.pdf",
        "escaneado.pdf",
        "palabra_en_tercera_pagina.pdf",
    }
    por_archivo = {fila["archivo"]: fila for fila in filas}
    assert por_archivo["demanda.pdf"]["tipo_sugerido"] == "contencioso"
    assert por_archivo["demanda.pdf"]["revisar"] == "no"
    assert por_archivo["demanda.pdf"]["estado"] == "nativo"
    assert por_archivo["ambiguo.pdf"]["tipo_sugerido"] == "acta"
    assert por_archivo["ambiguo.pdf"]["revisar"] == "sí"
    assert sugerir_tipo("CONCILIACIÓN Y CIUDADANÍA") == ("acta", True)
    assert por_archivo["mixto.pdf"]["estado"] == "mixto"
    assert por_archivo["mixto.pdf"]["paginas_con_texto"] == "1"
    assert por_archivo["mixto.pdf"]["tipo_sugerido"] == "registral"
    assert por_archivo["escaneado.pdf"]["estado"] == "escaneado"
    assert por_archivo["escaneado.pdf"]["revisar"] == "sí"
    assert por_archivo["palabra_en_tercera_pagina.pdf"]["tipo_sugerido"] == "otro"
    assert por_archivo["palabra_en_tercera_pagina.pdf"]["revisar"] == "sí"
    assert "DEMANDA de prueba" not in salida
    assert "DEMANDA de prueba" not in contenido_csv
    assert "Conteo por tipo_sugerido:" in salida
    assert "  contencioso: 1" in salida
    assert "Conteo por estado:" in salida
    assert "  nativo: 3" in salida
    assert "Conteo por revisar:" in salida
    assert "  sí: 3" in salida
    assert "  no: 2" in salida
    assert (directorio_data / "clasificacion.csv").read_bytes().startswith(
        b"\xef\xbb\xbf"
    )


@pytest.mark.parametrize("texto", ["redactado", "exacta", "contactar"])
def test_palabras_con_acta_como_subcadena_no_clasifican_como_acta(
    texto: str,
) -> None:
    """Evita sugerir acta cuando solo aparece una palabra que la contiene."""
    assert sugerir_tipo(texto) == ("otro", False)


def test_pdf_invalido_se_registra_y_no_detiene_el_procesamiento(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Registra el PDF inválido y continúa con el siguiente documento."""
    directorio_data = tmp_path / "data"
    directorio_data.mkdir()
    ruta_invalido = directorio_data / "00_invalido.pdf"
    ruta_invalido.write_bytes(b"contenido sintetico que no es un PDF")
    _crear_pdf_sintetico(directorio_data / "01_valido.pdf", ["DEMANDA"])

    clasificar_directorio(directorio_data)

    with (directorio_data / "clasificacion.csv").open(
        newline="", encoding="utf-8-sig"
    ) as archivo_csv:
        filas = list(csv.DictReader(archivo_csv))
    contenido_csv = (directorio_data / "clasificacion.csv").read_text(
        encoding="utf-8-sig"
    )
    salida = capsys.readouterr()
    por_archivo = {fila["archivo"]: fila for fila in filas}

    assert por_archivo["00_invalido.pdf"] == {
        "archivo": "00_invalido.pdf",
        "tamano_mb": "0.0",
        "paginas": "0",
        "paginas_con_texto": "0",
        "paginas_sin_texto": "0",
        "estado": "error",
        "tipo_sugerido": "otro",
        "revisar": "sí",
    }
    assert por_archivo["01_valido.pdf"]["estado"] == "nativo"
    assert "  error: 1" in salida.out
    assert "  sí: 1" in salida.out
    assert "  no: 1" in salida.out
    assert "contenido sintetico que no es un PDF" not in salida.out + salida.err
    assert "contenido sintetico que no es un PDF" not in contenido_csv
