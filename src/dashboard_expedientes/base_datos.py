"""Persistencia local de los campos extraídos de los expedientes."""

import json
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from datetime import datetime
from pathlib import Path

RUTA_BASE_DATOS = Path(__file__).resolve().parents[2] / "data" / "expedientes.db"


def _preparar_ruta(ruta: str | Path) -> Path:
    """Crea el directorio de la base si todavía no existe."""
    ruta_resuelta = Path(ruta).expanduser()
    ruta_resuelta.parent.mkdir(parents=True, exist_ok=True)
    return ruta_resuelta


def inicializar(ruta: str | Path = RUTA_BASE_DATOS) -> None:
    """Crea la tabla de expedientes si todavía no existe."""
    ruta_base = _preparar_ruta(ruta)
    with closing(sqlite3.connect(ruta_base)) as conexion:
        with conexion:
            conexion.execute(
                """
                CREATE TABLE IF NOT EXISTS expedientes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    archivo TEXT NOT NULL UNIQUE,
                    caratula TEXT,
                    numero_expediente TEXT,
                    juzgado TEXT,
                    fuero TEXT,
                    fecha_escrito TEXT,
                    fecha_providencia TEXT,
                    plazo_dias INTEGER,
                    no_detectados TEXT NOT NULL,
                    fecha_carga TEXT NOT NULL
                )
                """
            )
            columnas = {
                str(fila[1])
                for fila in conexion.execute(
                    "PRAGMA table_info(expedientes)"
                ).fetchall()
            }
            for columna in ("caratula", "numero_expediente"):
                if columna not in columnas:
                    conexion.execute(
                        f"ALTER TABLE expedientes ADD COLUMN {columna} TEXT"
                    )


def guardar_expediente(
    ruta: str | Path,
    archivo: str,
    campos: Mapping[str, object],
) -> None:
    """Guarda los campos extraídos o actualiza el archivo ya registrado."""
    inicializar(ruta)
    ruta_base = _preparar_ruta(ruta)
    no_detectados = campos.get("no_detectados", [])
    fecha_carga = datetime.now().astimezone().isoformat(timespec="seconds")

    with closing(sqlite3.connect(ruta_base)) as conexion:
        with conexion:
            conexion.execute(
                """
                INSERT INTO expedientes (
                    archivo, caratula, numero_expediente, juzgado, fuero, fecha_escrito,
                    fecha_providencia, plazo_dias, no_detectados, fecha_carga
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(archivo) DO UPDATE SET
                    caratula = excluded.caratula,
                    numero_expediente = excluded.numero_expediente,
                    juzgado = excluded.juzgado,
                    fuero = excluded.fuero,
                    fecha_escrito = excluded.fecha_escrito,
                    fecha_providencia = excluded.fecha_providencia,
                    plazo_dias = excluded.plazo_dias,
                    no_detectados = excluded.no_detectados,
                    fecha_carga = excluded.fecha_carga
                """,
                (
                    archivo,
                    campos.get("caratula"),
                    campos.get("numero_expediente"),
                    campos.get("juzgado"),
                    campos.get("fuero"),
                    campos.get("fecha_escrito"),
                    campos.get("fecha_providencia"),
                    campos.get("plazo_dias"),
                    json.dumps(no_detectados, ensure_ascii=False),
                    fecha_carga,
                ),
            )


def listar_expedientes(
    ruta: str | Path = RUTA_BASE_DATOS,
) -> list[dict[str, object]]:
    """Devuelve los expedientes guardados, con los campos ausentes como lista."""
    inicializar(ruta)
    ruta_base = _preparar_ruta(ruta)
    with closing(sqlite3.connect(ruta_base)) as conexion:
        conexion.row_factory = sqlite3.Row
        filas = conexion.execute(
            "SELECT * FROM expedientes ORDER BY id"
        ).fetchall()

    expedientes: list[dict[str, object]] = []
    for fila in filas:
        expediente = dict(fila)
        expediente["no_detectados"] = json.loads(
            str(expediente["no_detectados"])
        )
        expedientes.append(expediente)
    return expedientes
