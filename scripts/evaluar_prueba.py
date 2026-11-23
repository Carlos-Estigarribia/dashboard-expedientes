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
from dashboard_expedientes.reglas import extraer_campos  # noqa: E402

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
    campos = extraer_campos(str(resultado["texto"]))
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
    try:
        from openpyxl import load_workbook
    except ImportError:
        print("openpyxl no está instalado: se genera solo el CSV (pip install openpyxl).")
        return None
    wb = load_workbook(planilla)
    carga, sistema = wb["Carga_Abogada"], wb["Resultado_Sistema"]
    filas_por_id = {carga.cell(r, 1).value: r for r in range(2, carga.max_row + 1)}
    # columnas de Resultado_Sistema: C..K
    orden = ["Carátula", "Fecha del escrito", "Plazo", "Juzgado", "Fuero",
             "Actor", "Demandado", "Estado de prioridad", "Observaciones"]
    for fila in filas:
        r = filas_por_id.get(fila["ID"])
        if r is None:
            print(f"ID {fila['ID']} no existe en la planilla: se omite.")
            continue
        for j, clave in enumerate(orden, start=3):
            celda = sistema.cell(r, j, fila[clave])
            if clave == "Fecha del escrito" and isinstance(fila[clave], date):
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
