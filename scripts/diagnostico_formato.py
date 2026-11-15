"""Muestra una vista enmascarada de la estructura de un PDF."""

import argparse
import re
import sys
import unicodedata
from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_PROYECTO / "src"))

from dashboard_expedientes.extraccion import extraer_texto

PALABRAS_PERMITIDAS = frozenset(
    (
        "juzgado",
        "poder",
        "judicial",
        "nación",
        "nacional",
        "instancia",
        "trabajo",
        "civil",
        "comercial",
        "secretaría",
        "expte",
        "expediente",
        "autos",
        "nro",
        "buenos",
        "aires",
        "de",
        "del",
        "plazo",
        "días",
    )
)
FRASE_PERMITIDA = ("los", "doce", "meses", "del", "año")


def normalizar_palabra(palabra: str) -> str:
    """Convierte una palabra a minúsculas y quita sus tildes."""
    descompuesta = unicodedata.normalize("NFD", palabra.casefold())
    return "".join(
        caracter
        for caracter in descompuesta
        if unicodedata.category(caracter) != "Mn"
    )


def enmascarar_linea(linea: str) -> str:
    """Enmascara letras y dígitos, excepto palabras completas autorizadas."""
    palabras = list(re.finditer(r"[\w\u0300-\u036f]+", linea))
    permitidas = {normalizar_palabra(palabra) for palabra in PALABRAS_PERMITIDAS}
    frase_normalizada = tuple(
        normalizar_palabra(palabra) for palabra in FRASE_PERMITIDA
    )
    tramos_permitidos: set[tuple[int, int]] = set()

    for palabra in palabras:
        if normalizar_palabra(palabra.group()) in permitidas:
            tramos_permitidos.add(palabra.span())

    for inicio in range(len(palabras) - len(frase_normalizada) + 1):
        grupo = palabras[inicio : inicio + len(frase_normalizada)]
        palabras_normalizadas = tuple(
            normalizar_palabra(palabra.group()) for palabra in grupo
        )
        if palabras_normalizadas != frase_normalizada:
            continue
        separadores = (
            linea[grupo[indice].end() : grupo[indice + 1].start()]
            for indice in range(len(grupo) - 1)
        )
        if all(separador.isspace() for separador in separadores):
            tramos_permitidos.update(palabra.span() for palabra in grupo)

    salida: list[str] = []
    for indice, caracter in enumerate(linea):
        if any(inicio <= indice < fin for inicio, fin in tramos_permitidos):
            salida.append(caracter)
        elif caracter.isupper():
            salida.append("A")
        elif caracter.islower():
            salida.append("a")
        elif caracter.isdigit():
            salida.append("9")
        else:
            salida.append(caracter)
    return "".join(salida)


def lineas_a_mostrar(lineas: list[str]) -> list[tuple[int, str]]:
    """Devuelve las primeras 20 y últimas 10 líneas con su numeración real."""
    cantidad = len(lineas)
    indices = sorted(
        set(range(min(20, cantidad)))
        | set(range(max(0, cantidad - 10), cantidad))
    )
    return [(indice + 1, lineas[indice]) for indice in indices]


def main(argumentos: list[str] | None = None) -> int:
    """Lee un PDF y muestra solo líneas enmascaradas; devuelve el código de salida."""
    parser = argparse.ArgumentParser(
        description="Muestra la estructura enmascarada de un archivo PDF."
    )
    parser.add_argument("pdf", type=Path, help="Ruta del archivo PDF.")
    opciones = parser.parse_args(argumentos)

    try:
        texto = extraer_texto(str(opciones.pdf))["texto"]
    except Exception:
        print("No se pudo leer el PDF.")
        return 1

    lineas = texto.splitlines()
    for numero, linea in lineas_a_mostrar(lineas):
        print(f"{numero}: {enmascarar_linea(linea)}")
    print(f"Total de líneas: {len(lineas)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
