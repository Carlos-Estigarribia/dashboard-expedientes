"""Pruebas de persistencia SQLite con bases temporales."""

from pathlib import Path

from dashboard_expedientes.base_datos import (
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
        "juzgado": "Juzgado de prueba",
        "fuero": "Civil",
        "fecha_escrito": "2026-11-01",
        "fecha_providencia": None,
        "plazo_dias": 5,
        "no_detectados": ["fecha_providencia"],
    }
    campos_actualizados = {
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
    assert expedientes[0]["juzgado"] == "Juzgado actualizado"
    assert expedientes[0]["fuero"] == "Comercial"
    assert expedientes[0]["fecha_escrito"] == "2026-11-02"
    assert expedientes[0]["fecha_providencia"] == "2026-11-03"
    assert expedientes[0]["plazo_dias"] == 10
    assert expedientes[0]["no_detectados"] == []
    assert "texto" not in expedientes[0]
