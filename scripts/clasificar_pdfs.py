"""Clasifica PDF locales según su texto extraíble y palabras clave."""

import csv
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pdfplumber

RAIZ_PROYECTO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_PROYECTO / "src"))

from dashboard_expedientes.extraccion import extraer_texto

COLUMNAS = (
    "archivo",
    "tamano_mb",
    "paginas",
    "paginas_con_texto",
    "paginas_sin_texto",
    "estado",
    "tipo_sugerido",
    "revisar",
)
TIPOS = ("contencioso", "acta", "tramite_voluntario", "registral", "otro")
ESTADOS = ("nativo", "mixto", "escaneado", "error")
PALABRAS_CONTENCIOSO = ("demanda", "ejecut", "traslado")


def normalizar_texto(texto: str) -> str:
    """Convierte texto a minúsculas y quita tildes para facilitar búsquedas."""
    texto_sin_tildes = unicodedata.normalize("NFD", texto.casefold())
    return "".join(
        caracter
        for caracter in texto_sin_tildes
        if unicodedata.category(caracter) != "Mn"
    )


def sugerir_tipo(texto: str) -> tuple[str, bool]:
    """Devuelve el tipo sugerido y si hay coincidencias de varios tipos."""
    texto_normalizado = normalizar_texto(texto)
    tipos_encontrados: list[str] = []

    if any(palabra in texto_normalizado for palabra in PALABRAS_CONTENCIOSO) or re.search(
        r"\bc/(?!\w)", texto_normalizado
    ):
        tipos_encontrados.append("contencioso")
    if re.search(r"\bacta\b", texto_normalizado) or "conciliacion" in texto_normalizado:
        tipos_encontrados.append("acta")
    if "ciudadan" in texto_normalizado:
        tipos_encontrados.append("tramite_voluntario")
    if "registro de la propiedad" in texto_normalizado:
        tipos_encontrados.append("registral")

    if not tipos_encontrados:
        return "otro", False
    return tipos_encontrados[0], len(tipos_encontrados) > 1


def clasificar_pdf(
    ruta_pdf: Path, directorio_data: Path
) -> tuple[dict[str, str | int | float], str]:
    """Clasifica un PDF sin guardar ni mostrar su texto extraído."""
    try:
        resultado_extraccion = extraer_texto(str(ruta_pdf))
    except (FileNotFoundError, ValueError):
        raise ValueError(
            "No se pudo procesar uno de los PDF; verificá que sea válido y accesible."
        ) from None

    with pdfplumber.open(ruta_pdf) as pdf:
        textos_paginas = [pagina.extract_text() or "" for pagina in pdf.pages]

    paginas = resultado_extraccion["paginas"]
    if paginas != len(textos_paginas):
        raise ValueError("El PDF cambió durante su procesamiento.")

    paginas_con_texto = sum(bool(texto.strip()) for texto in textos_paginas)
    paginas_sin_texto = paginas - paginas_con_texto
    if paginas_con_texto == paginas and paginas > 0:
        estado = "nativo"
    elif paginas_con_texto == 0:
        estado = "escaneado"
    else:
        estado = "mixto"

    tipo_sugerido, hay_varios_tipos = sugerir_tipo(" ".join(textos_paginas[:2]))
    revisar = hay_varios_tipos or tipo_sugerido == "otro" or estado == "escaneado"
    ruta_relativa = ruta_pdf.relative_to(directorio_data).as_posix()
    fila: dict[str, str | int | float] = {
        "archivo": ruta_relativa,
        "tamano_mb": round(ruta_pdf.stat().st_size / (1024 * 1024), 2),
        "paginas": paginas,
        "paginas_con_texto": paginas_con_texto,
        "paginas_sin_texto": paginas_sin_texto,
        "estado": estado,
        "tipo_sugerido": tipo_sugerido,
        "revisar": "sí" if revisar else "no",
    }
    return fila, estado


def buscar_pdfs(directorio_data: Path) -> list[Path]:
    """Encuentra los PDF de datos, omitiendo las carpetas excluidas."""
    return sorted(
        (
            ruta
            for ruta in directorio_data.rglob("*")
            if ruta.is_file()
            and ruta.suffix.casefold() == ".pdf"
            and ruta.relative_to(directorio_data).parts[0].casefold()
            not in {"excluidos", "prueba"}
        ),
        key=lambda ruta: ruta.as_posix().casefold(),
    )


def clasificar_directorio(directorio_data: Path) -> None:
    """Genera el CSV solicitado e imprime solamente conteos agregados."""
    if not directorio_data.is_dir():
        raise FileNotFoundError("No se encontró el directorio de datos.")

    conteo_tipos: Counter[str] = Counter()
    conteo_estados: Counter[str] = Counter()
    conteo_revisar: Counter[str] = Counter()
    ruta_csv = directorio_data / "clasificacion.csv"

    with ruta_csv.open("w", newline="", encoding="utf-8-sig") as archivo_csv:
        escritor = csv.DictWriter(archivo_csv, fieldnames=COLUMNAS)
        escritor.writeheader()
        for ruta_pdf in buscar_pdfs(directorio_data):
            try:
                fila, estado = clasificar_pdf(ruta_pdf, directorio_data)
            except Exception:
                try:
                    tamano_mb = round(ruta_pdf.stat().st_size / (1024 * 1024), 2)
                except OSError:
                    tamano_mb = 0.0
                fila = {
                    "archivo": ruta_pdf.relative_to(directorio_data).as_posix(),
                    "tamano_mb": tamano_mb,
                    "paginas": 0,
                    "paginas_con_texto": 0,
                    "paginas_sin_texto": 0,
                    "estado": "error",
                    "tipo_sugerido": "otro",
                    "revisar": "sí",
                }
                estado = "error"
            escritor.writerow(fila)
            conteo_tipos[str(fila["tipo_sugerido"])] += 1
            conteo_estados[estado] += 1
            conteo_revisar[str(fila["revisar"])] += 1

    print("Conteo por tipo_sugerido:")
    for tipo in TIPOS:
        print(f"  {tipo}: {conteo_tipos[tipo]}")
    print("Conteo por estado:")
    for estado in ESTADOS:
        print(f"  {estado}: {conteo_estados[estado]}")
    print("Conteo por revisar:")
    for valor in ("sí", "no"):
        print(f"  {valor}: {conteo_revisar[valor]}")


def main() -> None:
    """Ejecuta la clasificación sobre el directorio data del proyecto."""
    clasificar_directorio(RAIZ_PROYECTO / "data")


if __name__ == "__main__":
    main()
