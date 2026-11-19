"""Pruebas del evaluador con las muestras PDF del proyecto."""

import csv
import shutil
from pathlib import Path

import pytest

from scripts.evaluar_reglas import COLUMNAS, evaluar_directorio, mostrar_conteos

_DIRECTORIO_MUESTRAS = Path(__file__).resolve().parents[1] / "samples"


def test_evalua_muestras_sin_guardar_datos_extraidos(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Evalúa muestras PDF y guarda únicamente indicadores de detección."""
    rutas_muestra = sorted(_DIRECTORIO_MUESTRAS.glob("*.pdf"))
    assert rutas_muestra
    for ruta_muestra in rutas_muestra:
        shutil.copyfile(ruta_muestra, tmp_path / ruta_muestra.name)

    (tmp_path / "00_invalido.pdf").write_bytes(b"contenido sintetico invalido")
    carpeta_anidada = tmp_path / "subcarpeta"
    carpeta_anidada.mkdir()
    shutil.copyfile(rutas_muestra[0], carpeta_anidada / "ignorado.pdf")

    conteos = evaluar_directorio(tmp_path)
    mostrar_conteos(conteos)

    with (tmp_path / "evaluacion.csv").open(
        newline="", encoding="utf-8-sig"
    ) as archivo_csv:
        filas = list(csv.DictReader(archivo_csv))
    contenido_csv = (tmp_path / "evaluacion.csv").read_text(encoding="utf-8-sig")
    salida = capsys.readouterr().out

    assert list(filas[0]) == list(COLUMNAS)
    assert len(filas) == len(rutas_muestra)
    assert all(
        fila["archivo"] in {ruta.name for ruta in rutas_muestra}
        and all(
            fila[campo] in {"si", "no"}
            for campo in COLUMNAS
            if campo != "archivo"
        )
        for fila in filas
    )
    assert all(
        conteos[campo] == sum(fila[campo] == "si" for fila in filas)
        for campo in COLUMNAS
        if campo != "archivo"
    )
    assert conteos["archivo"] == len(filas)
    assert conteos["documentos_procesados"] == len(rutas_muestra)
    assert conteos["errores"] == 1
    assert conteos["campos_esenciales"] == sum(
        all(
            fila[campo] == "si"
            for campo in ("juzgado", "fuero", "caratula", "numero_expediente")
        )
        and any(
            fila[campo] == "si"
            for campo in ("fecha_escrito", "fecha_providencia")
        )
        for fila in filas
    )
    assert "Campos esenciales:" in salida
    assert "Todos los campos:" not in salida
    assert "00_invalido.pdf" not in salida + contenido_csv
    assert "ignorado.pdf" not in salida + contenido_csv
    assert all(ruta.name not in salida for ruta in rutas_muestra)
    assert "contenido sintetico invalido" not in salida + contenido_csv
