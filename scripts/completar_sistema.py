"""Vuelca el CSV de evaluar_prueba.py en la hoja 'Sistema' de la planilla de evaluación.

Uso (desde la raíz del repo, con el .venv activado):

    python scripts/completar_sistema.py ^
        --csv "C:\\Carlos_Local\\Datos_Reales\\prueba20\\resultado_sistema.csv" ^
        --planilla "C:\\Carlos_Local\\Datos_Reales\\Planilla_Evaluacion_PI_completado.xlsx"

Escribe en la hoja 'Sistema' (filas 5 a 24, por código E01..E20):
  C Fecha del escrito | D Plazo | E Juzgado | F Actor | G Demandado | H Fuero |
  I Estado automático | J Estado con campos corregidos | K Observaciones

El estado con campos corregidos se calcula con la MISMA calcular_urgencia y la
MISMA fecha de referencia, pero usando la fecha y el plazo de la hoja 'Abogada'
(equivale a corregir a mano esos dos campos). Guarda una copia *_con_sistema.xlsx;
la planilla original no se modifica. La consola solo muestra conteos.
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

from openpyxl import load_workbook  # noqa: E402

from dashboard_expedientes.priorizacion import calcular_urgencia  # noqa: E402

ETIQUETAS = {
    "vencido": "Vencido",
    "urgente": "Urgente",
    "inactividad": "Inactividad",
    "sin_urgencia": "Sin urgencia",
    "revision_manual": "Revisión manual",
}
FORMATOS = ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y")
FILA_INICIAL = 5  # E01 está en la fila 5 de 'Sistema' y de 'Abogada'


def a_fecha(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str) and valor.strip():
        for formato in FORMATOS:
            try:
                return datetime.strptime(valor.strip(), formato).date()
            except ValueError:
                continue
    return None


def a_texto(valor):
    texto = (valor or "").strip() if isinstance(valor, str) else valor
    return texto or None


def a_entero(valor):
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return None


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--csv", required=True, type=Path)
    p.add_argument("--planilla", required=True, type=Path)
    p.add_argument("--hoy", default="2026-11-24", help="Fecha de referencia AAAA-MM-DD")
    args = p.parse_args()
    hoy = date.fromisoformat(args.hoy)

    wb = load_workbook(args.planilla)
    abogada, sistema = wb["Abogada"], wb["Sistema"]
    cont = {"escritos": 0, "omitidos": 0}
    corregidos: dict[str, int] = {}

    with args.csv.open(newline="", encoding="utf-8-sig") as f:
        for fila in csv.DictReader(f):
            codigo = fila["ID"].strip().upper()
            try:
                r = FILA_INICIAL + int(codigo[1:]) - 1
            except ValueError:
                cont["omitidos"] += 1
                continue
            if abogada.cell(r, 2).value != codigo:
                print(f"{codigo}: no coincide con la fila {r} de 'Abogada'; se omite.")
                cont["omitidos"] += 1
                continue

            fecha = a_fecha(fila["Fecha del escrito"])
            celda = sistema.cell(r, 3, fecha)
            if fecha:
                celda.number_format = "DD-MM-YYYY"
            sistema.cell(r, 4, a_entero(fila["Plazo"]))
            sistema.cell(r, 5, a_texto(fila["Juzgado"]))
            sistema.cell(r, 6, a_texto(fila["Actor"]))
            sistema.cell(r, 7, a_texto(fila["Demandado"]))
            sistema.cell(r, 8, a_texto(fila["Fuero"]))
            sistema.cell(r, 9, a_texto(fila["Estado de prioridad"]))

            f_real = a_fecha(abogada.cell(r, 4).value)
            campos = {
                "fecha_escrito": f_real.isoformat() if f_real else None,
                "fecha_providencia": None,
                "plazo_dias": a_entero(abogada.cell(r, 5).value),
            }
            try:
                estado = ETIQUETAS[calcular_urgencia(campos, hoy)]
            except (TypeError, ValueError, OverflowError):
                estado = ETIQUETAS["revision_manual"]
            sistema.cell(r, 10, estado)
            corregidos[estado] = corregidos.get(estado, 0) + 1
            sistema.cell(r, 11, a_texto(fila["Observaciones"]))
            cont["escritos"] += 1

    salida = args.planilla.with_name(args.planilla.stem + "_con_sistema.xlsx")
    wb.save(salida)
    print(f"Fecha de referencia: {hoy.strftime('%d-%m-%Y')} | Cargados: {cont['escritos']} | Omitidos: {cont['omitidos']}")
    print("Estado con campos corregidos:")
    for estado, n in sorted(corregidos.items()):
        print(f"  {estado}: {n}")
    print(f"Planilla: {salida}")


if __name__ == "__main__":
    main()
