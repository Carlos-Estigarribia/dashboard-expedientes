"""Interfaz Streamlit para cargar y priorizar escritos judiciales."""

import tempfile
import unicodedata
from collections.abc import Mapping
from datetime import date
from numbers import Real
from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.runtime.uploaded_file_manager import UploadedFile

from dashboard_expedientes.base_datos import (
    AUTORES_ESCRITO,
    RUTA_BASE_DATOS,
    actualizar_expediente,
    cambiar_estado,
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
ETIQUETAS_AUTOR = {
    "sin_definir": "Sin definir",
    "juez": "Juez",
    "propio": "Propio",
    "contraparte": "Contraparte",
}
CAMPOS_EDITABLES = (
    "caratula",
    "numero_expediente",
    "juzgado",
    "fecha_escrito",
    "fecha_providencia",
    "plazo_dias",
    "autor_escrito",
)


def _procesar_pdf(
    ruta_pdf: Path,
    nombre_archivo: str,
    ruta_base: Path,
    autor_escrito: str = "sin_definir",
) -> str:
    """Extrae y guarda un PDF nativo, devolviendo un estado sin datos sensibles."""
    try:
        resultado = extraer_texto(str(ruta_pdf))
        if resultado["es_escaneado"]:
            return "escaneado"
        campos = extraer_campos_pdf(resultado["texto"], ruta_pdf)
        campos["autor_escrito"] = autor_escrito
    except Exception:
        return "error"

    guardar_expediente(ruta_base, nombre_archivo, campos)
    return "guardado"


def _procesar_subida(
    archivo_subido: UploadedFile,
    ruta_base: Path,
    autor_escrito: str,
) -> str:
    """Procesa una subida desde un temporal y lo borra al finalizar."""
    ruta_temporal: Path | None = None
    estado = "error"
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temporal:
            ruta_temporal = Path(temporal.name)
            temporal.write(archivo_subido.getvalue())
        estado = _procesar_pdf(
            ruta_temporal,
            archivo_subido.name,
            ruta_base,
            autor_escrito,
        )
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
                "autor_escrito",
            )
        }
        campos["autor_escrito"] = (
            expediente.get("autor_escrito") or "sin_definir"
        )
        estado = calcular_urgencia(campos, hoy)
        calculos = _calcular_prioridad_segura(campos, hoy)
        vencimiento = calculos["vencimiento"]
        mensaje_plazo_no_aplica = None
        if expediente.get("plazo_dias") is not None:
            mensaje_plazo_no_aplica = {
                "propio": "No aplica (escrito propio)",
                "contraparte": "No aplica (contraparte)",
            }.get(str(campos["autor_escrito"]))
        filas.append(
            {
                "id": expediente.get("id"),
                "caratula": expediente.get("caratula") or "",
                "numero_expediente": expediente.get("numero_expediente") or "",
                "archivo": expediente.get("archivo", MENSAJE_NO_DETECTADO),
                "juzgado": expediente.get("juzgado") or "",
                "fecha_escrito": expediente.get("fecha_escrito") or "",
                "fecha_providencia": (
                    expediente.get("fecha_providencia") or ""
                ),
                "plazo_dias": expediente.get("plazo_dias"),
                "autor_escrito": expediente.get(
                    "autor_escrito",
                    "sin_definir",
                ),
                "fuero": _valor_visible(expediente.get("fuero")),
                "vencimiento": (
                    mensaje_plazo_no_aplica
                    if mensaje_plazo_no_aplica is not None
                    else (
                        vencimiento.strftime("%d-%m-%Y")
                        if isinstance(vencimiento, date)
                        else MENSAJE_NO_DETECTADO
                    )
                ),
                "días hábiles restantes": _valor_visible(
                    mensaje_plazo_no_aplica
                    if mensaje_plazo_no_aplica is not None
                    else calculos["dias_habiles_restantes"]
                ),
                "días sin movimiento": _valor_visible(
                    calculos["dias_sin_movimiento"]
                ),
                "prioridad": estado,
                "motivo": calculos["motivo"],
                "score": calculos["score"],
                "estado_revision": expediente.get(
                    "estado_revision",
                    "pendiente",
                ),
                "Confirmar": False,
                "Descartar": False,
            }
        )

    columnas = [
        "id",
        "caratula",
        "numero_expediente",
        "prioridad",
        "archivo",
        "fecha_escrito",
        "fecha_providencia",
        "plazo_dias",
        "autor_escrito",
        "vencimiento",
        "días hábiles restantes",
        "motivo",
        "días sin movimiento",
        "fuero",
        "juzgado",
        "estado_revision",
        "Confirmar",
        "Descartar",
        "score",
    ]
    tabla = pd.DataFrame(filas, columns=columnas)
    tabla["plazo_dias"] = pd.array(tabla["plazo_dias"], dtype="Int64")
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


def _normalizar_valor_editor(valor: object) -> object:
    """Convierte celdas vacías del editor a None y recorta textos."""
    if valor is None or pd.isna(valor):
        return None
    if isinstance(valor, str):
        return valor.strip() or None
    return valor


def _etiqueta_autor(autor: str) -> str:
    """Devuelve la etiqueta visible para el valor guardado del autor."""
    return ETIQUETAS_AUTOR[autor]


def _validar_cambios_editables(
    fila: Mapping[str, object],
    original: Mapping[str, object],
) -> tuple[dict[str, object], list[str]]:
    """Valida solo los campos editados y devuelve cambios listos para guardar."""
    cambios: dict[str, object] = {}
    errores: list[str] = []
    campos_fecha = {"fecha_escrito", "fecha_providencia"}

    for nombre in CAMPOS_EDITABLES:
        valor = _normalizar_valor_editor(fila.get(nombre))
        valor_original = _normalizar_valor_editor(original.get(nombre))
        if (
            nombre == "plazo_dias"
            and isinstance(valor, Real)
            and not isinstance(valor, bool)
            and float(valor).is_integer()
        ):
            valor = int(valor)
        if valor == valor_original:
            continue

        if nombre in campos_fecha and valor is not None:
            if not isinstance(valor, str):
                errores.append(f"{nombre} debe usar el formato AAAA-MM-DD")
                continue
            try:
                fecha = date.fromisoformat(valor)
            except ValueError:
                errores.append(f"{nombre} debe usar el formato AAAA-MM-DD")
                continue
            if fecha.isoformat() != valor:
                errores.append(f"{nombre} debe usar el formato AAAA-MM-DD")
                continue
        elif nombre == "plazo_dias" and valor is not None:
            if (
                isinstance(valor, bool)
                or not isinstance(valor, Real)
                or not float(valor).is_integer()
                or valor < 0
            ):
                errores.append(
                    "plazo_dias debe ser un entero mayor o igual a 0"
                )
                continue
            valor = int(valor)
        elif nombre == "autor_escrito":
            if not isinstance(valor, str) or valor not in AUTORES_ESCRITO:
                errores.append("autor_escrito debe ser un autor permitido")
                continue
        elif nombre not in campos_fecha and nombre != "plazo_dias":
            if valor is not None and not isinstance(valor, str):
                errores.append(f"{nombre} debe ser texto")
                continue

        cambios[nombre] = valor

    return cambios, errores


def _guardar_fila_editada(
    ruta_base: Path,
    fila: Mapping[str, object],
    original: Mapping[str, object],
) -> tuple[bool, list[str]]:
    """Valida y aplica la acción elegida para una fila del editor."""
    identificador = int(fila["id"])
    if bool(fila.get("Descartar", False)):
        cambiar_estado(ruta_base, identificador, "descartado")
        return True, []

    cambios, errores = _validar_cambios_editables(fila, original)
    if errores:
        return False, errores
    if cambios:
        actualizar_expediente(
            ruta_base,
            identificador,
            cambios,
            "corregido",
        )
        return True, []
    if bool(fila.get("Confirmar", False)):
        cambiar_estado(ruta_base, identificador, "confirmado")
        return True, []
    return False, []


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
    autor_seleccionado = st.sidebar.selectbox(
        "Autor del escrito",
        tuple(ETIQUETAS_AUTOR.values()),
    )
    autor_escrito = next(
        autor
        for autor, etiqueta in ETIQUETAS_AUTOR.items()
        if etiqueta == autor_seleccionado
    )
    archivos_subidos = st.sidebar.file_uploader(
        "Cargar escritos PDF",
        type=["pdf"],
        accept_multiple_files=True,
    )
    estados_carga: list[str] = []
    if archivos_subidos:
        for archivo_subido in archivos_subidos:
            estados_carga.append(
                _procesar_subida(
                    archivo_subido,
                    RUTA_BASE_DATOS,
                    autor_escrito,
                )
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

    mostrar_descartados = st.sidebar.checkbox(
        "Mostrar descartados",
        value=False,
    )
    expedientes = listar_expedientes(
        RUTA_BASE_DATOS,
        incluir_descartados=mostrar_descartados,
    )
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

    errores_previos = st.session_state.pop(
        "errores_validacion_editor",
        [],
    )
    for error in errores_previos:
        st.error(error)

    st.subheader("Expedientes")
    if tabla.empty:
        st.info("Todavía no hay expedientes cargados.")
    elif tabla_filtrada.empty:
        st.info("No hay expedientes que coincidan con los filtros.")
    else:
        tabla_visible = tabla_filtrada.drop(columns=["score"])
        version_editor = int(st.session_state.get("version_editor", 0))
        tabla_editada = st.data_editor(
            tabla_visible.style.apply(_colorear_fila, axis=1),
            column_order=[
                "caratula",
                "numero_expediente",
                "prioridad",
                "archivo",
                "juzgado",
                "fecha_escrito",
                "fecha_providencia",
                "plazo_dias",
                "autor_escrito",
                "vencimiento",
                "días hábiles restantes",
                "motivo",
                "días sin movimiento",
                "fuero",
                "estado_revision",
                "Confirmar",
                "Descartar",
            ],
            column_config={
                "caratula": st.column_config.TextColumn(
                    "Carátula",
                    width="large",
                ),
                "numero_expediente": st.column_config.TextColumn(
                    "Número de expediente",
                    width="medium",
                ),
                "juzgado": st.column_config.TextColumn(
                    "Juzgado",
                    width="small",
                ),
                "fecha_escrito": st.column_config.TextColumn(
                    "Fecha del escrito (AAAA-MM-DD)",
                ),
                "fecha_providencia": st.column_config.TextColumn(
                    "Fecha de providencia (AAAA-MM-DD)",
                ),
                "plazo_dias": st.column_config.NumberColumn(
                    "Plazo (días)",
                    min_value=0,
                    step=1,
                    format="%d",
                ),
                "autor_escrito": st.column_config.SelectboxColumn(
                    "Autor del escrito",
                    options=tuple(ETIQUETAS_AUTOR),
                    format_func=_etiqueta_autor,
                    required=True,
                ),
                "estado_revision": st.column_config.TextColumn("Estado"),
                "Confirmar": st.column_config.CheckboxColumn("Confirmar"),
                "Descartar": st.column_config.CheckboxColumn("Descartar"),
            },
            disabled=[
                "id",
                "prioridad",
                "archivo",
                "vencimiento",
                "días hábiles restantes",
                "motivo",
                "días sin movimiento",
                "fuero",
                "estado_revision",
            ],
            hide_index=True,
            width="stretch",
            key=f"editor_expedientes_{version_editor}",
        )
        if st.button("Guardar cambios"):
            originales = {
                int(expediente["id"]): expediente
                for expediente in expedientes
            }
            cambios_guardados = 0
            errores: list[str] = []
            for _, fila in tabla_editada.iterrows():
                fila_editada = fila.to_dict()
                identificador = int(fila_editada["id"])
                guardado, errores_fila = _guardar_fila_editada(
                    RUTA_BASE_DATOS,
                    fila_editada,
                    originales[identificador],
                )
                cambios_guardados += int(guardado)
                errores.extend(
                    f"Fila {identificador} ({fila_editada['archivo']}): {error}"
                    for error in errores_fila
                )

            if errores:
                st.session_state["errores_validacion_editor"] = errores
            if cambios_guardados:
                st.session_state["version_editor"] = version_editor + 1
            if cambios_guardados or errores:
                st.rerun()
            else:
                st.info("No hay cambios para guardar.")


if __name__ == "__main__":
    main()
