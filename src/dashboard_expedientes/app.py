"""Interfaz Streamlit para cargar y priorizar escritos judiciales."""

import tempfile
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.runtime.uploaded_file_manager import UploadedFile

from dashboard_expedientes.base_datos import (
    RUTA_BASE_DATOS,
    guardar_expediente,
    inicializar,
    listar_expedientes,
)
from dashboard_expedientes.extraccion import extraer_texto
from dashboard_expedientes.priorizacion import (
    calcular_prioridad,
    calcular_urgencia,
)
from dashboard_expedientes.procesamiento import extraer_campos_pdf

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
MENSAJE_NO_DETECTADO = "No detectado, revisar"
COLORES_PRIORIDAD = {
    "vencido": "#f8d7da",
    "urgente": "#ffe5cc",
    "inactividad": "#fff3cd",
    "sin_urgencia": "#d4edda",
    "revision_manual": "#e2e3e5",
}
ESTADOS_PRIORIDAD = (
    "vencido",
    "urgente",
    "inactividad",
    "sin_urgencia",
    "revision_manual",
)


def _procesar_pdf(
    ruta_pdf: Path,
    nombre_archivo: str,
    ruta_base: Path,
) -> str:
    """Extrae y guarda un PDF nativo, devolviendo un estado sin datos sensibles."""
    try:
        resultado = extraer_texto(str(ruta_pdf))
        if resultado["es_escaneado"]:
            return "escaneado"
        campos = extraer_campos_pdf(resultado["texto"], ruta_pdf)
    except Exception:
        return "error"

    guardar_expediente(ruta_base, nombre_archivo, campos)
    return "guardado"


def _procesar_subida(archivo_subido: UploadedFile, ruta_base: Path) -> str:
    """Procesa una subida desde un temporal y lo borra al finalizar."""
    ruta_temporal: Path | None = None
    estado = "error"
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temporal:
            ruta_temporal = Path(temporal.name)
            temporal.write(archivo_subido.getvalue())
        estado = _procesar_pdf(ruta_temporal, archivo_subido.name, ruta_base)
    except OSError:
        estado = "error"
    finally:
        if ruta_temporal is not None:
            try:
                ruta_temporal.unlink(missing_ok=True)
            except OSError:
                estado = "error"
    return estado


def _calcular_prioridad_segura(
    campos: dict[str, object],
    hoy: date,
) -> dict[str, date | int | float | str | None]:
    """Aísla datos inválidos y devuelve cálculos auxiliares para la tabla."""
    try:
        return calcular_prioridad(campos, hoy)
    except (TypeError, ValueError, OverflowError):
        return {
            "vencimiento": None,
            "dias_habiles_restantes": None,
            "dias_sin_movimiento": None,
            "motivo": "Revisar manualmente: fecha o plazo inválido o fuera de rango",
            "score": 1.5,
        }


def _valor_visible(valor: object) -> object:
    """Reemplaza datos ausentes por el aviso de revisión usado en la tabla."""
    if valor is None or valor == "":
        return MENSAJE_NO_DETECTADO
    return valor


def _crear_tabla(
    expedientes: list[dict[str, object]],
    hoy: date,
) -> pd.DataFrame:
    """Calcula el estado actual de cada expediente y ordena la tabla."""
    filas: list[dict[str, object]] = []
    for expediente in expedientes:
        campos = {
            nombre: expediente.get(nombre)
            for nombre in (
                "fecha_escrito",
                "fecha_providencia",
                "plazo_dias",
            )
        }
        estado = calcular_urgencia(campos, hoy)
        calculos = _calcular_prioridad_segura(campos, hoy)
        vencimiento = calculos["vencimiento"]
        filas.append(
            {
                "caratula": _valor_visible(expediente.get("caratula")),
                "numero_expediente": _valor_visible(
                    expediente.get("numero_expediente")
                ),
                "archivo": expediente.get("archivo", MENSAJE_NO_DETECTADO),
                "juzgado": _valor_visible(expediente.get("juzgado")),
                "fuero": _valor_visible(expediente.get("fuero")),
                "vencimiento": (
                    vencimiento.strftime("%d-%m-%Y")
                    if isinstance(vencimiento, date)
                    else MENSAJE_NO_DETECTADO
                ),
                "días hábiles restantes": _valor_visible(
                    calculos["dias_habiles_restantes"]
                ),
                "días sin movimiento": _valor_visible(
                    calculos["dias_sin_movimiento"]
                ),
                "prioridad": estado,
                "motivo": calculos["motivo"],
                "score": calculos["score"],
            }
        )

    columnas = [
        "caratula",
        "numero_expediente",
        "prioridad",
        "archivo",
        "vencimiento",
        "días hábiles restantes",
        "motivo",
        "días sin movimiento",
        "fuero",
        "juzgado",
        "score",
    ]
    tabla = pd.DataFrame(filas, columns=columnas)
    return tabla.sort_values("score", ascending=False, kind="stable")


def _contar_estados(tabla: pd.DataFrame) -> dict[str, int]:
    """Cuenta únicamente los estados vigentes para las métricas del panel."""
    return {
        estado: int((tabla["prioridad"] == estado).sum())
        for estado in ESTADOS_PRIORIDAD
    }


def _normalizar_busqueda(texto: str) -> str:
    """Normaliza un texto para buscar sin distinguir mayúsculas ni tildes."""
    descompuesto = unicodedata.normalize("NFD", texto).casefold()
    sin_tildes = "".join(
        caracter
        for caracter in descompuesto
        if not unicodedata.combining(caracter)
    )
    return " ".join(sin_tildes.split())


def _filtrar_tabla(
    tabla: pd.DataFrame,
    texto_busqueda: str,
    prioridad: str,
) -> pd.DataFrame:
    """Filtra la tabla por texto y, opcionalmente, por prioridad."""
    filtrada = tabla
    busqueda = _normalizar_busqueda(texto_busqueda)
    if busqueda:
        columnas_busqueda = (
            "caratula",
            "numero_expediente",
            "archivo",
            "juzgado",
        )
        coincidencias = filtrada[list(columnas_busqueda)].apply(
            lambda fila: busqueda
            in _normalizar_busqueda(
                " ".join(str(valor) for valor in fila if pd.notna(valor))
            ),
            axis=1,
        )
        filtrada = filtrada[coincidencias]
    if prioridad != "Todas":
        filtrada = filtrada[filtrada["prioridad"] == prioridad]
    return filtrada


def _colorear_fila(fila: pd.Series) -> list[str]:
    """Aplica fondo por prioridad y texto oscuro legible en ambos temas."""
    color = COLORES_PRIORIDAD.get(str(fila["prioridad"]), "#ffffff")
    estilo = f"background-color: {color}; color: #1f2937"
    return [estilo] * len(fila)


def _mostrar_resumen_carga(estados: list[str]) -> None:
    """Muestra un único resumen de carga sin exponer datos del PDF."""
    errores = estados.count("error")
    procesados = len(estados) - errores
    escaneados = estados.count("escaneado")
    resumen = f"{procesados} escritos procesados, {errores} con errores"
    if escaneados:
        resumen += f" ({escaneados} escaneados, no guardados)"
    if errores:
        st.sidebar.warning(resumen)
    else:
        st.sidebar.success(resumen)


def main() -> None:
    """Dibuja el panel, procesa entradas y muestra prioridades actualizadas."""
    st.set_page_config(page_title="Panel de seguimiento de expedientes")
    st.title("Panel de seguimiento de expedientes")
    st.info("El sistema asiste y prioriza; no reemplaza el criterio del profesional.")
    inicializar(RUTA_BASE_DATOS)

    st.sidebar.header("Carga y fecha de referencia")
    hoy = st.sidebar.date_input("Fecha de hoy", value=date.today())
    archivos_subidos = st.sidebar.file_uploader(
        "Cargar escritos PDF",
        type=["pdf"],
        accept_multiple_files=True,
    )
    estados_carga: list[str] = []
    if archivos_subidos:
        for archivo_subido in archivos_subidos:
            estados_carga.append(
                _procesar_subida(archivo_subido, RUTA_BASE_DATOS)
            )

    if st.sidebar.button("Cargar escritos de ejemplo"):
        muestras = sorted((RAIZ_PROYECTO / "samples").glob("*.pdf"))
        for ruta_muestra in muestras:
            estados_carga.append(
                _procesar_pdf(ruta_muestra, ruta_muestra.name, RUTA_BASE_DATOS)
            )
        _mostrar_resumen_carga(estados_carga)
    elif archivos_subidos:
        _mostrar_resumen_carga(estados_carga)

    expedientes = listar_expedientes(RUTA_BASE_DATOS)
    tabla = _crear_tabla(expedientes, hoy)
    texto_busqueda = st.sidebar.text_input(
        "Buscar por carátula, número, archivo o juzgado"
    )
    prioridad_seleccionada = st.sidebar.selectbox(
        "Filtrar por prioridad",
        ("Todas", *ESTADOS_PRIORIDAD),
    )
    tabla_filtrada = _filtrar_tabla(
        tabla,
        texto_busqueda,
        prioridad_seleccionada,
    )
    conteos = _contar_estados(tabla)

    metricas = st.columns(4)
    metricas[0].metric("Vencidos", conteos["vencido"])
    metricas[1].metric("Urgentes", conteos["urgente"])
    metricas[2].metric("Inactividad", conteos["inactividad"])
    metricas[3].metric("Total", len(expedientes))

    st.subheader("Expedientes")
    if tabla.empty:
        st.info("Todavía no hay expedientes cargados.")
    elif tabla_filtrada.empty:
        st.info("No hay expedientes que coincidan con los filtros.")
    else:
        tabla_visible = tabla_filtrada.drop(columns=["score"])
        st.dataframe(
            tabla_visible.style.apply(_colorear_fila, axis=1),
            column_config={
                "caratula": st.column_config.TextColumn(
                    "carátula",
                    width="large",
                ),
                "numero_expediente": st.column_config.TextColumn(
                    "número de expediente",
                    width="medium",
                ),
                "juzgado": st.column_config.TextColumn(
                    "juzgado",
                    width="small",
                )
            },
            hide_index=True,
            width="stretch",
        )


if __name__ == "__main__":
    main()
