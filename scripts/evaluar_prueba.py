"""Evalúa los escritos de prueba con una fecha de referencia FIJA.

Uso (desde la raíz del repo, con el .venv activado):

    python scripts/evaluar_prueba.py --pdfs "C:\\Carlos_Local\\Datos_Reales\\prueba20" ^
        --planilla "C:\\Carlos_Local\\Datos_Reales\\Planilla_Evaluacion_20_Escritos.xlsx"

Los PDF deben llamarse E01.pdf ... E20.pdf (el ID de la planilla). Los PDF, el CSV
y la planilla con resultados quedan en carpetas locales fuera del repositorio.
La consola solo muestra conteos, nunca datos de los escritos.
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date, datetime
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src"
if _SRC.exists():
    sys.path.insert(0, str(_SRC))

from dashboard_expedientes.extraccion import extraer_texto  # noqa: E402
from dashboard_expedientes.priorizacion import calcular_urgencia  # noqa: E402
from dashboard_expedientes.procesamiento import extraer_campos_pdf  # noqa: E402

ETIQUETAS = {
    "vencido": "Vencido",
    "urgente": "Urgente",
    "inactividad": "Inactividad",
    "sin_urgencia": "Sin urgencia",
    "revision_manual": "Revisión manual",
}
COLUMNAS = ["ID", "Carátula", "Fecha del escrito", "Plazo", "Juzgado", "Fuero",
            "Actor", "Demandado", "Estado de prioridad", "Observaciones"]
FORMATOS_FECHA = ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y")
FILA_ENCABEZADOS = 4
FILA_DATOS_INICIAL = 5
ENCABEZADOS_SISTEMA = (
    "N°",
    "Archivo",
    "Fecha del escrito",
    "Plazo (días)",
    "Juzgado",
    "Actor",
    "Demandado",
    "Fuero",
    "Estado automático",
    "Estado con campos corregidos",
    "Observaciones",
)
MAPEO_CSV_SISTEMA = {
    "Fecha del escrito": "Fecha del escrito",
    "Plazo": "Plazo (días)",
    "Juzgado": "Juzgado",
    "Actor": "Actor",
    "Demandado": "Demandado",
    "Fuero": "Fuero",
    "Estado de prioridad": "Estado automático",
    "Observaciones": "Observaciones",
}


def _a_fecha(valor):
    """Convierte el texto de fecha extraído a date; si no puede, devuelve el original."""
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        for formato in FORMATOS_FECHA:
            try:
                return datetime.strptime(valor.strip(), formato).date()
            except ValueError:
                continue
    return valor


def procesar(ruta: Path, hoy: date) -> dict:
    fila = {"ID": ruta.stem.upper(), "Carátula": None, "Fecha del escrito": None,
            "Plazo": None, "Juzgado": None, "Fuero": None, "Actor": None,
            "Demandado": None, "Estado de prioridad": ETIQUETAS["revision_manual"],
            "Observaciones": ""}
    try:
        resultado = extraer_texto(str(ruta))
    except Exception:  # igual que la app: un PDF ilegible no corta la corrida
        fila["Observaciones"] = "Error al leer el PDF"
        return fila
    if resultado.get("es_escaneado"):
        fila["Observaciones"] = "Escaneado: no procesado"
        return fila
    campos = extraer_campos_pdf(resultado["texto"], ruta)
    try:
        estado = calcular_urgencia(campos, hoy)
    except (TypeError, ValueError, OverflowError):
        estado = "revision_manual"
    fila.update({
        "Carátula": campos.get("caratula"),
        "Fecha del escrito": _a_fecha(campos.get("fecha_escrito")),
        "Plazo": campos.get("plazo_dias"),
        "Juzgado": campos.get("juzgado"),
        "Fuero": campos.get("fuero"),
        "Actor": campos.get("actor"),
        "Demandado": campos.get("demandado"),
        "Estado de prioridad": ETIQUETAS.get(estado, estado),
    })
    faltan = campos.get("no_detectados") or []
    if faltan:
        fila["Observaciones"] = "No detectados: " + ", ".join(faltan)
    return fila


def escribir_csv(filas: list[dict], destino: Path) -> None:
    with destino.open("w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUMNAS)
        escritor.writeheader()
        for fila in filas:
            copia = dict(fila)
            if isinstance(copia["Fecha del escrito"], date):
                copia["Fecha del escrito"] = copia["Fecha del escrito"].strftime("%d-%m-%Y")
            escritor.writerow(copia)


def completar_planilla(filas: list[dict], planilla: Path) -> Path | None:
    """Guarda los resultados en una copia, localizando filas y columnas por ID y encabezado."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        print("openpyxl no está instalado: se genera solo el CSV (pip install openpyxl).")
        return None
    wb = load_workbook(planilla)

    hojas_requeridas = ("Abogada", "Sistema")
    hojas_faltantes = [nombre for nombre in hojas_requeridas if nombre not in wb.sheetnames]
    if hojas_faltantes:
        raise ValueError(
            f"Faltan hojas requeridas: {hojas_faltantes}. "
            f"Hojas encontradas: {wb.sheetnames}."
        )

    abogada, sistema = wb["Abogada"], wb["Sistema"]
    encabezados_abogada = {
        str(celda.value).strip(): celda.column
        for celda in abogada[FILA_ENCABEZADOS]
        if celda.value is not None
    }
    encabezados_sistema = {
        str(celda.value).strip(): celda.column
        for celda in sistema[FILA_ENCABEZADOS]
        if celda.value is not None
    }
    encabezados_sistema_encontrados = [
        str(celda.value).strip()
        for celda in sistema[FILA_ENCABEZADOS]
        if celda.value is not None
    ]

    if "Archivo" not in encabezados_abogada:
        encontrados = [
            str(celda.value).strip()
            for celda in abogada[FILA_ENCABEZADOS]
            if celda.value is not None
        ]
        raise ValueError(
            "Falta el encabezado requerido 'Archivo' en 'Abogada' "
            f"(fila {FILA_ENCABEZADOS}). Encabezados encontrados: {encontrados}."
        )

    encabezados_sistema_faltantes = [
        encabezado
        for encabezado in ENCABEZADOS_SISTEMA
        if encabezado not in encabezados_sistema
    ]
    if encabezados_sistema_faltantes:
        raise ValueError(
            f"Faltan encabezados requeridos en 'Sistema' (fila {FILA_ENCABEZADOS}): "
            f"{encabezados_sistema_faltantes}. "
            f"Esperados: {list(ENCABEZADOS_SISTEMA)}. "
            f"Encontrados: {encabezados_sistema_encontrados}."
        )

    filas_abogada: dict[str, int] = {}
    columna_archivo_abogada = encabezados_abogada["Archivo"]
    for numero_fila in range(FILA_DATOS_INICIAL, abogada.max_row + 1):
        archivo = abogada.cell(numero_fila, columna_archivo_abogada).value
        if archivo is None or not str(archivo).strip():
            continue
        identificador = str(archivo).strip().upper()
        if identificador in filas_abogada:
            raise ValueError(
                f"ID duplicado '{identificador}' en 'Abogada', "
                "columna 'Archivo'."
            )
        filas_abogada[identificador] = numero_fila

    for fila in filas:
        identificador = str(fila["ID"]).strip().upper()
        if identificador not in filas_abogada:
            raise ValueError(
                f"El ID '{identificador}' del CSV no existe en 'Abogada', "
                "columna 'Archivo'."
            )

        numero_fila = filas_abogada[identificador]
        for columna_csv, encabezado_sistema in MAPEO_CSV_SISTEMA.items():
            valor = fila[columna_csv]
            celda = sistema.cell(
                numero_fila,
                encabezados_sistema[encabezado_sistema],
                valor,
            )
            if columna_csv == "Fecha del escrito":
                fecha = _a_fecha(valor)
                if isinstance(fecha, date):
                    celda.value = fecha
                celda.number_format = "DD-MM-YYYY"

    salida = planilla.with_name(planilla.stem + "_con_resultados.xlsx")
    wb.save(salida)
    return salida


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pdfs", required=True, type=Path, help="Carpeta con E01.pdf ... E20.pdf")
    p.add_argument("--hoy", default="2026-11-24", help="Fecha de referencia AAAA-MM-DD (por defecto 2026-11-24)")
    p.add_argument("--planilla", type=Path, help="Planilla Excel a completar (se guarda una copia)")
    p.add_argument("--salida", type=Path, help="CSV de salida (por defecto, en la carpeta de los PDF)")
    args = p.parse_args()

    hoy = date.fromisoformat(args.hoy)
    pdfs = sorted(args.pdfs.glob("*.pdf"))
    if not pdfs:
        sys.exit("No hay PDF en la carpeta indicada.")
    filas = [procesar(ruta, hoy) for ruta in pdfs]

    destino = args.salida or args.pdfs / "resultado_sistema.csv"
    escribir_csv(filas, destino)
    print(f"Fecha de referencia: {hoy.strftime('%d-%m-%Y')} | Escritos procesados: {len(filas)}")
    conteo: dict[str, int] = {}
    for fila in filas:
        conteo[fila["Estado de prioridad"]] = conteo.get(fila["Estado de prioridad"], 0) + 1
    for estado, n in sorted(conteo.items()):
        print(f"  {estado}: {n}")
    print(f"CSV: {destino}")
    if args.planilla:
        salida = completar_planilla(filas, args.planilla)
        if salida:
            print(f"Planilla con resultados: {salida}")


if __name__ == "__main__":
    main()
