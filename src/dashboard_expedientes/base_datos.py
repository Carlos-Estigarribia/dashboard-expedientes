"""Persistencia local de los campos extraídos de los expedientes."""

import json
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from datetime import datetime
from pathlib import Path

RUTA_BASE_DATOS = Path(__file__).resolve().parents[2] / "data" / "expedientes.db"
ESTADOS_REVISION = {"pendiente", "confirmado", "corregido", "descartado"}
AUTORES_ESCRITO = {"sin_definir", "juez", "propio", "contraparte"}
CAMPOS_EDITABLES = {
    "caratula",
    "numero_expediente",
    "juzgado",
    "fecha_escrito",
    "fecha_providencia",
    "plazo_dias",
    "autor_escrito",
}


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
                    fecha_carga TEXT NOT NULL,
                    estado_revision TEXT NOT NULL DEFAULT 'pendiente',
                    autor_escrito TEXT NOT NULL DEFAULT 'sin_definir'
                )
                """
            )
            columnas = {
                str(fila[1])
                for fila in conexion.execute(
                    "PRAGMA table_info(expedientes)"
                ).fetchall()
            }
            if "caratula" not in columnas:
                conexion.execute(
                    "ALTER TABLE expedientes ADD COLUMN caratula TEXT"
                )
            if "numero_expediente" not in columnas:
                conexion.execute(
                    "ALTER TABLE expedientes ADD COLUMN numero_expediente TEXT"
                )
            if "estado_revision" not in columnas:
                conexion.execute(
                    """
                    ALTER TABLE expedientes
                    ADD COLUMN estado_revision TEXT NOT NULL DEFAULT 'pendiente'
                    """
                )
            if "autor_escrito" not in columnas:
                conexion.execute(
                    """
                    ALTER TABLE expedientes
                    ADD COLUMN autor_escrito TEXT NOT NULL DEFAULT 'sin_definir'
                    """
                )


def _validar_autor_escrito(valor: object) -> str:
    """Rechaza autores que no pertenecen a las opciones permitidas."""
    if not isinstance(valor, str) or valor not in AUTORES_ESCRITO:
        raise ValueError(f"Autor del escrito no válido: {valor}")
    return valor


def guardar_expediente(
    ruta: str | Path,
    archivo: str,
    campos: Mapping[str, object],
) -> None:
    """Guarda los campos extraídos o actualiza el archivo ya registrado."""
    inicializar(ruta)
    ruta_base = _preparar_ruta(ruta)
    no_detectados = campos.get("no_detectados", [])
    autor_escrito = _validar_autor_escrito(
        campos.get("autor_escrito", "sin_definir")
    )
    actualizar_autor = "autor_escrito" in campos
    fecha_carga = datetime.now().astimezone().isoformat(timespec="seconds")

    with closing(sqlite3.connect(ruta_base)) as conexion:
        with conexion:
            conexion.execute(
                """
                INSERT INTO expedientes (
                    archivo, caratula, numero_expediente, juzgado, fuero, fecha_escrito,
                    fecha_providencia, plazo_dias, no_detectados, fecha_carga,
                    autor_escrito
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(archivo) DO UPDATE SET
                    caratula = excluded.caratula,
                    numero_expediente = excluded.numero_expediente,
                    juzgado = excluded.juzgado,
                    fuero = excluded.fuero,
                    fecha_escrito = excluded.fecha_escrito,
                    fecha_providencia = excluded.fecha_providencia,
                    plazo_dias = excluded.plazo_dias,
                    no_detectados = excluded.no_detectados,
                    fecha_carga = excluded.fecha_carga,
                    autor_escrito = CASE
                        WHEN ? THEN excluded.autor_escrito
                        ELSE expedientes.autor_escrito
                    END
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
                    autor_escrito,
                    actualizar_autor,
                ),
            )


def actualizar_expediente(
    ruta: str | Path,
    identificador: int,
    campos: dict[str, object],
    estado: str,
) -> None:
    """Actualiza campos editables y el estado de revisión de un expediente."""
    if estado not in ESTADOS_REVISION:
        raise ValueError(f"Estado de revisión no válido: {estado}")

    cambios = {
        nombre: valor
        for nombre, valor in campos.items()
        if nombre in CAMPOS_EDITABLES
    }
    if "autor_escrito" in cambios:
        cambios["autor_escrito"] = _validar_autor_escrito(
            cambios["autor_escrito"]
        )
    cambios = {
        nombre: (
            None
            if isinstance(valor, str) and not valor.strip()
            else valor
        )
        for nombre, valor in cambios.items()
    }

    inicializar(ruta)
    ruta_base = _preparar_ruta(ruta)
    with closing(sqlite3.connect(ruta_base)) as conexion:
        with conexion:
            fila = conexion.execute(
                "SELECT no_detectados FROM expedientes WHERE id = ?",
                (identificador,),
            ).fetchone()
            if fila is None:
                raise ValueError(f"No existe el expediente con id {identificador}")

            no_detectados = json.loads(str(fila[0]))
            if not isinstance(no_detectados, list):
                raise ValueError("La lista no_detectados de SQLite no es válida")
            for nombre, valor in cambios.items():
                if valor is not None:
                    no_detectados = [
                        campo for campo in no_detectados if campo != nombre
                    ]

            cambios["no_detectados"] = json.dumps(
                no_detectados,
                ensure_ascii=False,
            )
            cambios["estado_revision"] = estado
            asignaciones = ", ".join(
                f"{nombre} = ?" for nombre in cambios
            )
            conexion.execute(
                f"UPDATE expedientes SET {asignaciones} WHERE id = ?",
                (*cambios.values(), identificador),
            )


def cambiar_estado(
    ruta: str | Path,
    identificador: int,
    estado: str,
) -> None:
    """Cambia únicamente el estado de revisión de un expediente."""
    if estado not in ESTADOS_REVISION:
        raise ValueError(f"Estado de revisión no válido: {estado}")

    inicializar(ruta)
    ruta_base = _preparar_ruta(ruta)
    with closing(sqlite3.connect(ruta_base)) as conexion:
        with conexion:
            cursor = conexion.execute(
                "UPDATE expedientes SET estado_revision = ? WHERE id = ?",
                (estado, identificador),
            )
            if cursor.rowcount == 0:
                raise ValueError(f"No existe el expediente con id {identificador}")


def listar_expedientes(
    ruta: str | Path = RUTA_BASE_DATOS,
    incluir_descartados: bool = False,
) -> list[dict[str, object]]:
    """Devuelve expedientes no descartados, salvo que se soliciten todos."""
    inicializar(ruta)
    ruta_base = _preparar_ruta(ruta)
    with closing(sqlite3.connect(ruta_base)) as conexion:
        conexion.row_factory = sqlite3.Row
        consulta = "SELECT * FROM expedientes"
        if not incluir_descartados:
            consulta += " WHERE estado_revision != 'descartado'"
        consulta += " ORDER BY id"
        filas = conexion.execute(
            consulta
        ).fetchall()

    expedientes: list[dict[str, object]] = []
    for fila in filas:
        expediente = dict(fila)
        expediente["no_detectados"] = json.loads(
            str(expediente["no_detectados"])
        )
        expedientes.append(expediente)
    return expedientes
