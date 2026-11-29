"""Pruebas de persistencia SQLite con bases temporales."""

import sqlite3
from pathlib import Path

import pytest

from dashboard_expedientes.base_datos import (
    actualizar_expediente,
    cambiar_estado,
    guardar_expediente,
    inicializar,
    listar_expedientes,
)


def test_inicializar_crea_directorio_y_tabla_en_ruta_indicada(
    tmp_path: Path,
) -> None:
    """Crea la base en una carpeta temporal que todavía no existe."""
    ruta = tmp_path / "subdirectorio" / "expedientes.db"

    inicializar(ruta)

    assert ruta.is_file()
    assert listar_expedientes(ruta) == []


def test_guardar_y_actualizar_archivo_sin_duplicarlo(tmp_path: Path) -> None:
    """Actualiza los campos de un archivo conservando una sola fila."""
    ruta = tmp_path / "expedientes.db"
    campos_iniciales = {
        "caratula": "PARTE SINTÉTICA c/ OTRA PARTE",
        "numero_expediente": "AB 1234/2026",
        "juzgado": "Juzgado de prueba",
        "fuero": "Civil",
        "fecha_escrito": "2026-11-01",
        "fecha_providencia": None,
        "plazo_dias": 5,
        "no_detectados": ["fecha_providencia"],
        "autor_escrito": "propio",
    }
    campos_actualizados = {
        "caratula": "CARÁTULA ACTUALIZADA c/ PARTE FICTICIA",
        "numero_expediente": "4567/2026",
        "juzgado": "Juzgado actualizado",
        "fuero": "Comercial",
        "fecha_escrito": "2026-11-02",
        "fecha_providencia": "2026-11-03",
        "plazo_dias": 10,
        "no_detectados": [],
    }

    guardar_expediente(ruta, "escrito_sintetico.pdf", campos_iniciales)
    identificador_inicial = listar_expedientes(ruta)[0]["id"]
    guardar_expediente(ruta, "escrito_sintetico.pdf", campos_actualizados)

    expedientes = listar_expedientes(ruta)
    assert len(expedientes) == 1
    assert expedientes[0]["id"] == identificador_inicial
    assert expedientes[0]["caratula"] == "CARÁTULA ACTUALIZADA c/ PARTE FICTICIA"
    assert expedientes[0]["numero_expediente"] == "4567/2026"
    assert expedientes[0]["juzgado"] == "Juzgado actualizado"
    assert expedientes[0]["fuero"] == "Comercial"
    assert expedientes[0]["fecha_escrito"] == "2026-11-02"
    assert expedientes[0]["fecha_providencia"] == "2026-11-03"
    assert expedientes[0]["plazo_dias"] == 10
    assert expedientes[0]["autor_escrito"] == "propio"
    assert expedientes[0]["no_detectados"] == []
    assert "texto" not in expedientes[0]


def test_inicializar_migra_una_base_existente_sin_perder_datos(
    tmp_path: Path,
) -> None:
    """Agrega columnas nuevas y conserva los registros de una base anterior."""
    ruta = tmp_path / "expedientes.db"
    with sqlite3.connect(ruta) as conexion:
        conexion.execute(
            """
            CREATE TABLE expedientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                archivo TEXT NOT NULL UNIQUE,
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
        conexion.execute(
            """
            INSERT INTO expedientes (
                archivo, juzgado, fuero, fecha_escrito, fecha_providencia,
                plazo_dias, no_detectados, fecha_carga
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "archivo_sintetico.pdf",
                "Juzgado de prueba",
                "Civil",
                "2026-11-01",
                None,
                5,
                "[]",
                "2026-11-01T10:00:00-03:00",
            ),
        )

    expedientes = listar_expedientes(ruta)

    assert len(expedientes) == 1
    assert expedientes[0]["archivo"] == "archivo_sintetico.pdf"
    assert expedientes[0]["juzgado"] == "Juzgado de prueba"
    assert expedientes[0]["caratula"] is None
    assert expedientes[0]["numero_expediente"] is None
    assert expedientes[0]["estado_revision"] == "pendiente"
    assert expedientes[0]["autor_escrito"] == "sin_definir"


def test_actualizar_fecha_cambia_estado_y_quita_campo_no_detectado(
    tmp_path: Path,
) -> None:
    """Guarda la corrección y actualiza la lista de campos faltantes."""
    ruta = tmp_path / "expedientes.db"
    guardar_expediente(
        ruta,
        "escrito_sintetico.pdf",
        {
            "fecha_escrito": None,
            "no_detectados": ["fecha_escrito", "juzgado"],
        },
    )
    identificador = listar_expedientes(ruta)[0]["id"]

    actualizar_expediente(
        ruta,
        int(identificador),
        {"fecha_escrito": "2026-11-02", "fuero": "Ignorado"},
        "corregido",
    )

    expediente = listar_expedientes(ruta)[0]
    assert expediente["fecha_escrito"] == "2026-11-02"
    assert expediente["estado_revision"] == "corregido"
    assert expediente["no_detectados"] == ["juzgado"]
    assert expediente["fuero"] is None


def test_guardar_y_actualizar_autor_escrito(tmp_path: Path) -> None:
    """Persiste el autor permitido y lo conserva en lecturas posteriores."""
    ruta = tmp_path / "expedientes.db"
    guardar_expediente(
        ruta,
        "escrito_sintetico.pdf",
        {"autor_escrito": "juez", "no_detectados": []},
    )
    expediente = listar_expedientes(ruta)[0]

    actualizar_expediente(
        ruta,
        int(expediente["id"]),
        {"autor_escrito": "contraparte"},
        "corregido",
    )

    actualizado = listar_expedientes(ruta)[0]
    assert actualizado["autor_escrito"] == "contraparte"
    assert actualizado["estado_revision"] == "corregido"


@pytest.mark.parametrize("autor", ["desconocido", "", None])
def test_rechaza_autor_escrito_no_permitido(
    tmp_path: Path,
    autor: object,
) -> None:
    """Impide guardar valores que no correspondan a una opción válida."""
    with pytest.raises(ValueError, match="Autor del escrito no válido"):
        guardar_expediente(
            tmp_path / "expedientes.db",
            "escrito_sintetico.pdf",
            {"autor_escrito": autor},
        )


def test_descartar_oculta_y_puede_incluirse_en_el_listado(
    tmp_path: Path,
) -> None:
    """Los descartados se excluyen por defecto y aparecen si se solicitan."""
    ruta = tmp_path / "expedientes.db"
    guardar_expediente(
        ruta,
        "escrito_sintetico.pdf",
        {"caratula": "CARÁTULA SINTÉTICA", "no_detectados": []},
    )
    identificador = listar_expedientes(ruta)[0]["id"]

    cambiar_estado(ruta, int(identificador), "descartado")

    assert listar_expedientes(ruta) == []
    descartados = listar_expedientes(ruta, incluir_descartados=True)
    assert len(descartados) == 1
    assert descartados[0]["estado_revision"] == "descartado"


def test_cambiar_estado_no_modifica_campos_del_expediente(
    tmp_path: Path,
) -> None:
    """Confirmar modifica el estado sin alterar los campos guardados."""
    ruta = tmp_path / "expedientes.db"
    guardar_expediente(
        ruta,
        "escrito_sintetico.pdf",
        {
            "caratula": "CARÁTULA SINTÉTICA",
            "fecha_escrito": "2026-11-01",
            "plazo_dias": 5,
            "no_detectados": [],
        },
    )
    identificador = listar_expedientes(ruta)[0]["id"]

    cambiar_estado(ruta, int(identificador), "confirmado")

    expediente = listar_expedientes(ruta)[0]
    assert expediente["estado_revision"] == "confirmado"
    assert expediente["caratula"] == "CARÁTULA SINTÉTICA"
    assert expediente["fecha_escrito"] == "2026-11-01"
    assert expediente["plazo_dias"] == 5
