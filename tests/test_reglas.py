"""Pruebas de extracción de campos desde las muestras del proyecto."""

import json
import re
import unicodedata
from pathlib import Path

import pytest

from dashboard_expedientes.extraccion import extraer_texto
from dashboard_expedientes.reglas import (
    extraer_campos,
    extraer_caratula,
    extraer_fecha_escrito,
    extraer_fecha_providencia,
    extraer_fuero,
    extraer_juzgado,
    extraer_numero_expediente,
    extraer_plazo_dias,
)

_DIRECTORIO_MUESTRAS = Path(__file__).resolve().parents[1] / "samples"


def _cargar_esperados() -> list[dict[str, object]]:
    """Carga las expectativas de los PDF de muestra con codificación UTF-8."""
    with (_DIRECTORIO_MUESTRAS / "esperados.json").open(
        encoding="utf-8"
    ) as archivo:
        return json.load(archivo)


def _normalizar_comparacion(texto: str) -> str:
    """Normaliza tildes, comillas, barras y espacios para comparar texto."""
    descompuesto = unicodedata.normalize("NFD", texto).casefold()
    sin_tildes = "".join(
        caracter
        for caracter in descompuesto
        if not unicodedata.combining(caracter)
    )
    sin_comillas = re.sub(r"[\"'“”‘’«»]", "", sin_tildes)
    sin_espacios_barra = re.sub(r"\s*/\s*", "/", sin_comillas)
    return re.sub(r"\s+", " ", sin_espacios_barra).strip()


@pytest.mark.parametrize(
    "esperado",
    _cargar_esperados(),
    ids=lambda esperado: str(esperado["archivo"]),
)
def test_extraer_campos_de_muestras(esperado: dict[str, object]) -> None:
    """Compara los campos soportados con las expectativas de cada muestra."""
    ruta_pdf = _DIRECTORIO_MUESTRAS / str(esperado["archivo"])
    texto = extraer_texto(str(ruta_pdf))["texto"]
    campos = extraer_campos(texto)

    for campo in ("juzgado", "fuero"):
        valor = campos[campo]
        valor_esperado = esperado[campo]
        if valor_esperado is None:
            assert valor is None
        elif campo == "fuero":
            assert isinstance(valor, str)
            assert _normalizar_comparacion(valor) in _normalizar_comparacion(
                str(valor_esperado)
            )
        else:
            assert isinstance(valor, str)
            assert _normalizar_comparacion(valor) == _normalizar_comparacion(
                str(valor_esperado)
            )

    for campo in ("fecha_escrito", "fecha_providencia", "plazo_dias"):
        assert campos[campo] == esperado[campo]

    for campo in ("caratula", "numero_expediente"):
        valor = campos[campo]
        valor_esperado = esperado[campo]
        if valor_esperado is None:
            assert valor is None
        else:
            assert isinstance(valor, str)
            assert _normalizar_comparacion(valor) == _normalizar_comparacion(
                str(valor_esperado)
            )

    detectados = (
        "caratula",
        "numero_expediente",
        "juzgado",
        "fuero",
        "fecha_escrito",
        "fecha_providencia",
        "plazo_dias",
    )
    assert campos["no_detectados"] == [
        campo for campo in detectados if esperado[campo] is None
    ]


def test_extraer_juzgado_y_fuero_con_saltos_y_variantes_de_formato() -> None:
    """Reconoce el juzgado y el fuero aunque sus componentes se separen."""
    texto = (
        "JUZGADO de Primera Instancia\nen lo Civil y Comercial\nNº 7\n"
        "- Departamento Judicial de Lomas de Zamora"
    )

    assert extraer_juzgado(texto) == (
        "JUZGADO de Primera Instancia en lo Civil y Comercial Nº 7 "
        "- Departamento Judicial de Lomas de Zamora"
    )
    assert extraer_fuero(texto) == "Civil y Comercial"


@pytest.mark.parametrize(
    "juzgado",
    [
        "JUZGADO CIVIL 80",
        "JUZGADO NACIONAL DE 1RA INSTANCIA DEL TRABAJO NRO. 72",
        "JUZGADO Nacional de 1º instancia en lo Civil N° 45",
        "Juzgado Nacional de Primera Instancia en lo Comercial Nº 12",
        "JUZGADO NACIONAL DE PRIMERA INSTANCIA EN LO CIVIL 45",
    ],
)
def test_extraer_juzgado_reconoce_variantes_de_denominacion(
    juzgado: str,
) -> None:
    """Reconoce juzgados con variantes de instancia y número."""
    assert extraer_juzgado(juzgado) == juzgado


@pytest.mark.parametrize(
    ("juzgado", "fuero"),
    [
        ("JUZGADO CIVIL 80", "Civil"),
        ("JUZGADO COMERCIAL 12", "Comercial"),
        ("JUZGADO LABORAL 15", "Laboral"),
        ("JUZGADO PENAL 4", "Penal"),
        ("JUZGADO FEDERAL 6", "Federal"),
        ("JUZGADO EN LO CONTENCIOSO ADMINISTRATIVO 3", "Contencioso Administrativo"),
        ("JUZGADO FAMILIA 2", "Familia"),
        (
            "JUZGADO NACIONAL DE 1RA INSTANCIA DEL TRABAJO NRO. 72",
            "Laboral",
        ),
    ],
)
def test_extraer_fuero_usa_la_lista_permitida(
    juzgado: str,
    fuero: str,
) -> None:
    """Deriva el fuero de un encabezado reconocido y normaliza Trabajo."""
    assert extraer_fuero(juzgado) == fuero


def test_extraer_fuero_rechaza_fuero_que_no_esta_en_la_lista() -> None:
    """No infiere un fuero fuera de la lista cerrada."""
    assert extraer_fuero("JUZGADO ELECTORAL 8") is None


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "Autos: PARTE ACTORA c/ PARTE DEMANDADA s/ OBJETO",
            "PARTE ACTORA c/ PARTE DEMANDADA s/ OBJETO",
        ),
        (
            "Carátula: PARTE ACTORA c/ PARTE DEMANDADA",
            "PARTE ACTORA c/ PARTE DEMANDADA",
        ),
        (
            "Encabezado sin carátula\nPARTE FICTICIA c/ OTRA PARTE",
            "PARTE FICTICIA c/ OTRA PARTE",
        ),
        ("Texto sin partes identificables", None),
    ],
)
def test_extraer_caratula(texto: str, esperado: str | None) -> None:
    """Extrae el formato actor contra demandado en los primeros renglones."""
    assert extraer_caratula(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "ACTOR FICTICIO c/DEMANDADO FICTICIO s/EJECUCIÓN",
            "ACTOR FICTICIO c/ DEMANDADO FICTICIO s/ EJECUCIÓN",
        ),
        (
            "ACTOR FICTICIO c / DEMANDADO FICTICIO s / DESPIDO",
            "ACTOR FICTICIO c/ DEMANDADO FICTICIO s/ DESPIDO",
        ),
        (
            "Expte. Nº 99999/2023 - “ACTOR FICTICIO c/ DEMANDADA FICTICIA s/DESPIDO”",
            "ACTOR FICTICIO c/ DEMANDADA FICTICIA s/ DESPIDO",
        ),
        (
            "“ACTOR FICTICIO c/ DEMANDADA FICTICIA\ns / DESPIDO”",
            "ACTOR FICTICIO c/ DEMANDADA FICTICIA s/ DESPIDO",
        ),
        (
            "ACTOR FICTICIO, JUAN\nc/ DEMANDADA FICTICIA s/DESPIDO",
            "ACTOR FICTICIO, JUAN c/ DEMANDADA FICTICIA s/ DESPIDO",
        ),
        (
            "CONS. CALLE FICTICIA E/CALLE 1 Y CALLE 2 "
            "c/DEMANDADO FICTICIO s/EJECUCIÓN",
            "CONS. CALLE FICTICIA E/CALLE 1 Y CALLE 2 "
            "c/ DEMANDADO FICTICIO s/ EJECUCIÓN",
        ),
        ("ACTOR FICTICIO E/DEMANDADA s/OBJETO", None),
    ],
)
def test_extraer_caratula_reconoce_variantes_de_escritura(
    texto: str,
    esperado: str | None,
) -> None:
    """Extrae carátulas con separadores, comillas y renglones variables."""
    assert extraer_caratula(texto) == esperado


def test_extraer_caratula_unifica_hasta_tres_renglones() -> None:
    """Une actor, demandado y objeto aunque la carátula siga al número."""
    texto = (
        "JUZGADO CIVIL 99\n"
        "99999/2025\n"
        "“CONS. DE PROP. CALLE EJEMPLO 123/125 E/CALLE 1 Y\n"
        "AV. FICTICIA c/ DEMANDADO, NOMBRE FICTICIO s\n"
        "/EJECUCION DE EXPENSAS”"
    )

    assert extraer_caratula(texto) == (
        "CONS. DE PROP. CALLE EJEMPLO 123/125 E/CALLE 1 Y "
        "AV. FICTICIA c/ DEMANDADO, NOMBRE FICTICIO s/ EJECUCION DE EXPENSAS"
    )
    assert extraer_caratula(
        "JUZGADO CIVIL 99\n"
        "99999/2025\n"
        "ACTOR FICTICIO c/ DEMANDADO FICTICIO s/ OBJETO"
    ) == "ACTOR FICTICIO c/ DEMANDADO FICTICIO s/ OBJETO"


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Expediente N° 48213/2026", "48213/2026"),
        ("Expte. Nº 99999/2023", "99999/2023"),
        ("Expte. COM 31870/2026", "COM 31870/2026"),
        ("Nro. de causa: LZ-9921-2026", "LZ-9921-2026"),
        ("Autos: ACTOR FICTICIO c/DEMANDADO FICTICIO 123/2024", "123/2024"),
        (
            "ACTOR FICTICIO c/DEMANDADO FICTICIO s/OBJETO\n12345/2024",
            "12345/2024",
        ),
        (
            "ACTOR FICTICIO\nc/DEMANDADO FICTICIO s/OBJETO\n12345/2024",
            "12345/2024",
        ),
        ("Sin número de causa", None),
    ],
)
def test_extraer_numero_expediente(texto: str, esperado: str | None) -> None:
    """Reconoce números de expediente con y sin prefijo jurisdiccional."""
    assert extraer_numero_expediente(texto) == esperado


def test_extraer_numero_sin_rotulo_en_linea_propia_y_antes_de_caratula() -> None:
    """Reconoce el número aislado al inicio e ignora líneas de códigos."""
    texto = (
        "JUZGADO CIVIL 99\n"
        "#99999999#999999999#\n"
        "99999/2025\n"
        "CONS. FICTICIO c/ DEMANDADO FICTICIO s/ EXPENSAS"
    )

    assert extraer_numero_expediente(texto) == "99999/2025"


@pytest.mark.parametrize(
    ("prefijo", "esperado"),
    [
        ("123/2025", "123/2025"),
        ("1234567/2025", "1234567/2025"),
        ("12/2025", None),
        ("12345678/2025", None),
        ("12345/25", None),
    ],
)
def test_numero_al_inicio_de_caratula_y_caratula_sin_numero(
    prefijo: str,
    esperado: str | None,
) -> None:
    """Extrae el número al comienzo de una línea sin contaminar la carátula."""
    texto = (
        "JUZGADO CIVIL 99\n"
        f"{prefijo} - ACTOR FICTICIO c/ DEMANDADA FICTICIA s/ DESPIDO"
    )

    assert extraer_numero_expediente(texto) == esperado
    if esperado is not None:
        assert extraer_caratula(texto) == (
            "ACTOR FICTICIO c/ DEMANDADA FICTICIA s/ DESPIDO"
        )


def test_extraer_numero_sin_rotulo_requiere_linea_propia_y_primeras_ocho() -> None:
    """No toma números sueltos incrustados ni números fuera del encabezado."""
    numero_en_parrafo = "JUZGADO CIVIL 99\nEl número es 12345/2025, en trámite."
    numero_tardio = "\n".join(["Encabezado"] * 8 + ["12345/2025"])

    assert extraer_numero_expediente(numero_en_parrafo) is None
    assert extraer_numero_expediente(numero_tardio) is None


@pytest.mark.parametrize(
    ("numero", "esperado"),
    [
        ("123/2025", "123/2025"),
        ("1234567/2025", "1234567/2025"),
        ("12/2025", None),
        ("12345678/2025", None),
        ("12345/25", None),
    ],
)
def test_numero_sin_rotulo_respeta_los_limites_de_formato(
    numero: str,
    esperado: str | None,
) -> None:
    """Acepta solo entre tres y siete dígitos y un año de cuatro cifras."""
    assert extraer_numero_expediente(f"JUZGADO CIVIL 99\n{numero}") == esperado


def test_fecha_escrito_toma_fecha_completa_del_final() -> None:
    """Ignora fechas en párrafos y prefiere la fecha completa final."""
    texto = (
        "El hecho ocurrió el 2 de febrero de 2026.\n"
        "febrero de 2026\n"
        "3 de noviembre de 2026\n"
        "Ciudad, 29/10/2026"
    )

    assert extraer_fecha_escrito(texto) == "2026-10-29"


def test_fecha_escrito_usa_fecha_ocr_si_no_hay_firma_en_el_texto() -> None:
    """Usa la firma OCR antes que las fechas encontradas en las líneas."""
    texto = "Escrito presentado el 2 de marzo de 2026."

    assert extraer_fecha_escrito(texto, "01/10/2026") == "2026-10-01"


def test_fecha_escrito_prioriza_firma_textual_sobre_fecha_ocr() -> None:
    """La firma del texto tiene prioridad sobre cualquier fecha OCR."""
    texto = "FIRMADO ELECTRONICAMENTE 12/08/2026\n"

    assert extraer_fecha_escrito(texto, "01/10/2026") == "2026-08-12"


@pytest.mark.parametrize("fecha_ocr", ["31/02/2026", None])
def test_fecha_escrito_invalida_o_ausente_en_ocr_recurre_a_lineas(
    fecha_ocr: str | None,
) -> None:
    """Ignora la fecha OCR inválida o ausente y mantiene el recorrido actual."""
    texto = "Escrito\nBuenos Aires, 14 de marzo de 2024"

    assert extraer_fecha_escrito(texto, fecha_ocr) == "2024-03-14"


def test_fecha_escrito_no_inventa_dia_y_toma_la_fecha_final() -> None:
    """Ignora fechas sin día y elige la fecha de firma al final."""
    texto = (
        "Buenos Aires, de diciembre de 2025\n"
        "Texto del escrito\n"
        "CABA, 14 de marzo de 2024.- ABC"
    )

    assert extraer_fecha_escrito(texto) == "2024-03-14"
    assert extraer_fecha_escrito("Buenos Aires, de diciembre de 2025") is None


def test_fecha_providencia_se_toma_de_la_linea_siguiente() -> None:
    """Extrae la fecha completa que sigue al encabezado de providencia."""
    assert (
        extraer_fecha_providencia("Providencia\n5-11-2026\nTexto posterior")
        == "2026-11-05"
    )
    assert extraer_fecha_providencia("Providencia\nsin fecha") is None


def test_fecha_providencia_reconoce_fecha_del_encabezado_judicial() -> None:
    """Clasifica como providencia la fecha próxima al juzgado."""
    texto = (
        "JUZGADO NACIONAL DE 1RA INSTANCIA DEL TRABAJO NRO. 72\n"
        "Buenos Aires, 14 de marzo de 2024.- XXX\n"
        "AUTOS Y VISTOS:\n"
        "Texto principal"
    )

    assert extraer_fecha_providencia(texto) == "2024-03-14"
    assert extraer_fecha_escrito(texto) is None


def test_fecha_providencia_del_encabezado_no_requiere_iniciales() -> None:
    """Reconoce la fecha de providencia aunque el encabezado no tenga iniciales."""
    texto = (
        "JUZGADO CIVIL 99\n"
        "Buenos Aires, 14 de marzo de 2024.-\n"
        "AUTOS Y VISTOS:\n"
        "El día 10/10/2025 se agregó documentación."
    )

    assert extraer_fecha_providencia(texto) == "2024-03-14"


def test_fuero_y_juzgado_laboral_separados_en_dos_renglones() -> None:
    """Une el nombre del juzgado dividido y conserva su fuero laboral."""
    texto = (
        "JUZGADO NACIONAL DE 1RA INSTANCIA DEL\n"
        "TRABAJO NRO. 99\n"
        "99999/2025 - ACTOR FICTICIO c/ DEMANDADA FICTICIA s/ DESPIDO"
    )

    assert extraer_juzgado(texto) == (
        "JUZGADO NACIONAL DE 1RA INSTANCIA DEL TRABAJO NRO. 99"
    )
    assert extraer_fuero(texto) == "Laboral"
    assert extraer_numero_expediente(texto) == "99999/2025"
    assert extraer_caratula(texto) == (
        "ACTOR FICTICIO c/ DEMANDADA FICTICIA s/ DESPIDO"
    )


@pytest.mark.parametrize(
    ("firma", "esperado"),
    [
        ("Buenos Aires, 14 de marzo de 2024.- XXX/", "2024-03-14"),
        ("Buenos Aires, 14 de marzo de 2024.-\nABCD", "2024-03-14"),
        ("Buenos Aires, de septiembre de 2025.- XXX", None),
    ],
)
def test_fecha_providencia_en_encabezado_despues_de_caratula(
    firma: str,
    esperado: str | None,
) -> None:
    """Reconoce la fecha encabezada en el documento sin completar días ausentes."""
    texto = (
        "JUZGADO CIVIL 99\n"
        "CONS. FICTICIO c/ DEMANDADO FICTICIO s/ EXPENSAS\n"
        f"{firma}\n"
        "Texto principal de la providencia"
    )

    assert extraer_fecha_providencia(texto) == esperado


def test_fecha_providencia_no_toma_buenos_aires_de_un_parrafo() -> None:
    """No interpreta una mención a Buenos Aires dentro de un párrafo como fecha."""
    texto = (
        "JUZGADO CIVIL 99\n"
        "El domicilio constituido se encuentra en Buenos Aires, "
        "14 de marzo de 2024."
    )

    assert extraer_fecha_providencia(texto) is None


@pytest.mark.parametrize(
    "fecha_incompleta",
    [
        "Buenos Aires, octubre de 2025.-",
        "Buenos Aires, de octubre de 2025.-",
    ],
)
def test_fecha_providencia_sin_dia_no_inventa_fecha(
    fecha_incompleta: str,
) -> None:
    """No completa fechas de providencia que no indican un día."""
    texto = f"JUZGADO CIVIL 99\n{fecha_incompleta}\nTexto de la providencia"

    assert extraer_fecha_providencia(texto) is None


@pytest.mark.parametrize(
    "texto",
    [
        "Señor Juez\nComparece PERSONA FICTICIA por derecho propio.",
        "PERSONA FICTICIA\nSolicita se provea su presentación.",
    ],
)
def test_escrito_de_parte_sin_encabezado_no_infiere_campos(
    texto: str,
) -> None:
    """Deja sin detectar los campos del encabezado en escritos de parte."""
    campos = extraer_campos(texto)

    for campo in (
        "juzgado",
        "fuero",
        "caratula",
        "numero_expediente",
        "fecha_escrito",
        "fecha_providencia",
    ):
        assert campos[campo] is None


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "Se fija el plazo de quince (12) días, y luego el plazo de veinte días.",
            12,
        ),
        ("Deberá cumplir dentro del plazo de cinco (5) días hábiles.", 5),
        ("Se concede el plazo de veinticinco días.", 25),
        ("Deberá cumplir dentro del plazo de tres días.", 3),
        ("Se concede por el plazo de quince (15) días.", 15),
        ("Cumpla en el plazo de cinco días hábiles.", 5),
        ("Cumpla en el plazo de cinco\n días hábiles.", 5),
        ("No se indica término.", None),
        ("Traslado a la contraria por el término de tres (3) días (art. 83 del CPJRC). Notifíquese.", 3),
        ("Córrase traslado por el término de cinco días.", 5),
        ("Córrase traslado por el término de 10 días.", 10),
        ("El término de prueba vence mañana.", None),
    ],
)
def test_extraer_plazo_dias(texto: str, esperado: int | None) -> None:
    """Prioriza el número entre paréntesis y reconoce cantidades escritas."""
    assert extraer_plazo_dias(texto) == esperado


def test_extraer_campos_informa_los_campos_no_detectados() -> None:
    """Enumera los campos que no pudieron detectarse sin inventar valores."""
    assert extraer_campos("") == {
        "caratula": None,
        "actor": None,
        "demandado": None,
        "numero_expediente": None,
        "juzgado": None,
        "fuero": None,
        "fecha_escrito": None,
        "fecha_providencia": None,
        "plazo_dias": None,
        "no_detectados": [
            "caratula",
            "actor",
            "demandado",
            "numero_expediente",
            "juzgado",
            "fuero",
            "fecha_escrito",
            "fecha_providencia",
            "plazo_dias",
        ],
    }


@pytest.mark.parametrize(
    "texto",
    [
        (
            "JUZGADO N° 12\nFUERO CIVIL Y COMERCIAL\n\n"
            "APELLIDO, NOMBRE CONTRA EMPRESA\n"
            "DEMANDADA S.A. SOBRE CONTRATOS Y DAÑOS\n"
            "Expediente N° 12345/2026\n"
            "CUIJ: J-01-00012345-6/2026-0\n"
            "Actuación Nº 987654321/2026"
        ),
        (
            "JUZGADO N° 12\nFUERO CIVIL Y COMERCIAL\n"
            "APELLIDO, NOMBRE CONTRA EMPRESA\n"
            "DEMANDADA S.A. SOBRE CONTRATOS Y DAÑOS\n"
            "Expediente N° 12345/2026\n"
            "CUIJ: J-01-00012345-6/2026-0\n"
            "Actuación Nº 987654321/2026"
        ),
        (
            "JUZGADO N° 12\nFUERO CIVIL Y COMERCIAL\n\n"
            "APELLIDO, NOMBRE CONTRA EMPRESA DEMANDADA S.A. "
            "SOBRE CONTRATOS Y DAÑOS\n"
            "Expediente N° 12345/2026\n"
            "CUIJ: J-01-00012345-6/2026-0\n"
            "Actuación Nº 987654321/2026"
        ),
        (
            "JUZGADO N° 12\nFUERO CIVIL Y COMERCIAL\n\n"
            "APELLIDO, NOMBRE CONTRA EMPRESA\n"
            "DEMANDADA S.A. SOBRE CONTRATOS Y DAÑOS\n"
            "Expte. N° 12345/2026"
        ),
        (
            "JUZGADO N° 12\nFUERO CIVIL Y COMERCIAL\n\n"
            "APELLIDO, NOMBRE CONTRA EMPRESA\n"
            "DEMANDADA S.A. SOBRE CONTRATOS Y DAÑOS\n"
            "CUIJ: J-01-00012345-6/2026-0"
        ),
        (
            "JUZGADO N° 12\nFUERO CIVIL Y COMERCIAL\n\n"
            "APELLIDO, NOMBRE CONTRA EMPRESA\n"
            "DEMANDADA S.A. SOBRE CONTRATOS Y DAÑOS\n"
            "Actuación Nº 987654321/2026"
        ),
    ],
)
def test_extraer_campos_recuadro_juez_detecta_partes(texto: str) -> None:
    """Detecta actor y demandado en las variantes del recuadro del juez."""
    campos = extraer_campos(texto)

    assert campos["actor"] == "APELLIDO, NOMBRE"
    # Limitación conocida: extraer_partes quita el punto de S.A.
    assert campos["demandado"] == "EMPRESA DEMANDADA S.A"
    assert "actor" not in campos["no_detectados"]
    assert "demandado" not in campos["no_detectados"]


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "Autos: PÉREZ, Juan c/ GÓMEZ, Ana s/ DAÑOS Y PERJUICIOS",
            "PÉREZ, Juan c/ GÓMEZ, Ana s/ DAÑOS Y PERJUICIOS",
        ),
        (
            "Autos: Pérez Juan c/ Gómez Ana s/ Daños y Perjuicios",
            "Pérez Juan c/ Gómez Ana s/ Daños y Perjuicios",
        ),
        (
            "Autos: PÉREZ JUAN C/ GÓMEZ ANA S/ DAÑOS",
            "PÉREZ JUAN c/ GÓMEZ ANA s/ DAÑOS",
        ),
    ],
)
def test_extraer_caratula_formatos_autos(texto: str, esperado: str) -> None:
    """Reconoce etiquetas Autos y separadores con distintas mayúsculas."""
    assert extraer_caratula(texto) == esperado


def test_extraer_caratula_cedula_con_salto_en_materia() -> None:
    """Completa la materia de una carátula de cédula partida entre líneas."""
    texto = (
        "CÉDULA DE NOTIFICACIÓN ELECTRÓNICA\n"
        "NÚMERO: 999004 / 2026\n"
        "Expediente: EXP 999001/2026-0\n"
        "CUIJ: EXP J-01-00999001-1/2026-0\n"
        "Observaciones:\n\n"
        "Hágase saber a Ud. que en los autos caratulados "
        "APELLIDO, NOMBRE CONTRA EMPRESA DEMANDADA S.A. SOBRE "
        "CONTRATOS Y\nDAÑOS Expte. Nº 999002/2026-0"
    )

    assert extraer_caratula(texto) == (
        "APELLIDO, NOMBRE CONTRA EMPRESA DEMANDADA S.A. "
        "SOBRE CONTRATOS Y DAÑOS"
    )


@pytest.mark.parametrize(
    "texto",
    [
        (
            "Abogado ficticio, en los autos caratulados: "
            "“APELLIDO, NOMBRE CONTRA EMPRESA DEMANDADA S.A. "
            "SOBRE CONTRATOS Y DAÑOS — RC — BANCOS, PRODUCTOS Y "
            "SERVICIOS FINANCIEROS” (Expte. N° 999002/2026-0), "
            "a V.S. digo:"
        ),
        (
            "Abogado ficticio, en los autos caratulados: "
            "“APELLIDO, NOMBRE CONTRA EMPRESA DEMANDADA S.A. "
            "SOBRE CONTRATOS Y DAÑOS — RC — BANCOS, PRODUCTOS Y "
            "SERVICIOS FINANCIEROS”, a V.S. digo:"
        ),
    ],
)
def test_extraer_caratula_escrito_con_sufijo_de_materia(texto: str) -> None:
    """Conserva el sufijo temático de un escrito y descarta sus terminadores."""
    assert extraer_caratula(texto) == (
        "APELLIDO, NOMBRE CONTRA EMPRESA DEMANDADA S.A. "
        "SOBRE CONTRATOS Y DAÑOS — RC — BANCOS, PRODUCTOS Y "
        "SERVICIOS FINANCIEROS"
    )


def test_extraer_caratula_no_corta_materia_con_notificacion() -> None:
    """No trata una palabra de la materia como terminador de la carátula."""
    texto = (
        "Autos caratulados: “ACTOR FICTICIO CONTRA DEMANDADA FICTICIA "
        "SOBRE DAÑOS POR NOTIFICACIÓN ERRÓNEA”"
    )

    assert extraer_caratula(texto) == (
        "ACTOR FICTICIO CONTRA DEMANDADA FICTICIA "
        "SOBRE DAÑOS POR NOTIFICACIÓN ERRÓNEA"
    )


def test_extraer_caratula_une_contra_partido_por_salto_de_linea() -> None:
    """Une las partes de una carátula cuando CONTRA inicia otro renglón."""
    texto = "Autos caratulados: ACTOR FICTICIO\nCONTRA DEMANDADA FICTICIA SOBRE DAÑOS"

    assert extraer_caratula(texto) == (
        "ACTOR FICTICIO CONTRA DEMANDADA FICTICIA SOBRE DAÑOS"
    )


def test_extraer_caratula_sin_terminador_limita_longitud_y_detecta_actor() -> None:
    """Limita a 300 caracteres un ancla sin terminador y detecta su actor."""
    texto = (
        "Autos caratulados: ACTOR FICTICIO CONTRA DEMANDADA FICTICIA SOBRE "
        + "DAÑOS " * 60
    )
    campos = extraer_campos(texto)

    assert isinstance(campos["caratula"], str)
    assert len(campos["caratula"]) <= 300
    assert campos["actor"] == "ACTOR FICTICIO"


def test_extraer_campos_no_toma_abogado_como_actor_sin_caratula() -> None:
    """No infiere actor ni demandado a partir del abogado de una presentación."""
    texto = (
        "SE PRESENTA ESPONTÁNEAMENTE. CONTESTA TRASLADO.\n\n"
        "SEÑOR/A JUEZ/A:\n\n"
        "Juan López, abogado de la parte demandada, ..."
    )
    campos = extraer_campos(texto)

    assert campos["actor"] is None
    assert campos["demandado"] is None
    assert "actor" in campos["no_detectados"]
    assert "demandado" in campos["no_detectados"]


def test_extraer_campos_no_detecta_partes_sin_separador() -> None:
    """Deja sin detectar las partes si la carátula no tiene separador."""
    campos = extraer_campos("Autos: PÉREZ JUAN Y GÓMEZ ANA SOBRE DAÑOS")

    assert campos["actor"] is None
    assert campos["demandado"] is None
    assert "actor" in campos["no_detectados"]
    assert "demandado" in campos["no_detectados"]
    

def test_juzgado_caba_consumo_con_texto_intermedio():
    texto = (
        "2026 - Año del 30° Aniversario de la sanción de la Constitución\n"
        "JUZGADO DE 1RA INSTANCIA EN LO CONTENCIOSO ADMINISTRATIVO, TRIBUTARIO Y DE REL. DE\n"
        "CONSUMO Nº 27 SECRETARIA UNICA\n"
        "XXXX, XXXX CONTRA XXXX SOBRE CONTRATOS Y DAÑOS\n"
    )
    juzgado = extraer_juzgado(texto)
    assert juzgado is not None
    assert juzgado.upper().endswith("CONSUMO Nº 27")
    assert extraer_fuero(texto) == "Contencioso Administrativo"


def test_juzgado_no_toma_cita_de_jurisprudencia_en_el_cuerpo():
    texto = (
        "SEÑOR JUEZ:\n"
        + "texto de relleno del escrito.\n" * 12
        + "se citó un fallo del Juzgado Comercial N°\n"
        "5, Secretaría N° 9; y otro del Juzgado Federal Civil y Comercial N° 4.\n"
    )
    assert extraer_juzgado(texto) is None
    assert extraer_fuero(texto) is None


def test_juzgado_toma_la_linea_tribunal_en_escritos_de_parte():
    texto = (
        "SEÑOR JUEZ:\n"
        + "texto de relleno del escrito.\n" * 12
        + "Tribunal: JUZGADO RC N° 25 - CAYT - SECRETARIA UNICA\n"
    )
    assert extraer_juzgado(texto) == "JUZGADO RC N° 25"
    

def test_juzgado_con_sigla_en_encabezado_de_cedula():
    texto = (
        "PODER JUDICIAL RC\n"
        "de la CIUDAD AUTÓNOMA DE BUENOS AIRES\n"
        "JUZGADO RC N° 26 CÉDULA DE NOTIFICACIÓN ELECTRÓNICA\n"
        "SECRETARIA UNICA\n"
    )
    assert extraer_juzgado(texto) == "JUZGADO RC N° 26"
    

def test_fuero_con_sigla_rc_es_contencioso_administrativo():
    texto = (
        "PODER JUDICIAL RC\n"
        "de la CIUDAD AUTÓNOMA DE BUENOS AIRES\n"
        "JUZGADO RC N° 26 CÉDULA DE NOTIFICACIÓN ELECTRÓNICA\n"
        "SECRETARIA UNICA\n"
    )
    assert extraer_fuero(texto) == "Contencioso Administrativo"


def test_fuero_con_sigla_rc_en_linea_tribunal():
    texto = (
        "SEÑOR JUEZ:\n"
        + "texto de relleno del escrito.\n" * 12
        + "Tribunal: JUZGADO RC N° 25 - CAYT - SECRETARIA UNICA\n"
    )
    assert extraer_fuero(texto) == "Contencioso Administrativo"      
    
    
def test_caratula_providencia_en_linea_propia():
    texto = (
        "JUZGADO DE 1RA INSTANCIA EN LO CONTENCIOSO ADMINISTRATIVO, TRIBUTARIO Y DE REL. DE\n"
        "CONSUMO Nº 26 SECRETARIA UNICA\n"
        "XXXX XXXX , XXXX CONTRA BANCO XXXX ARGENTINA SOCIEDAD ANONIMA\n"
        "SOBRE CONTRATOS Y DAÑOS - RC - BANCOS, PRODUCTOS Y SERVICIOS FINANCIEROS\n"
        "Número: EXP 999003/2026-0\n"
    )
    campos = extraer_campos(texto)
    assert campos["caratula"] is not None
    assert campos["actor"] is not None
    assert campos["demandado"].upper().startswith("BANCO")
    assert campos["numero_expediente"] is not None


def test_caratula_entre_comillas_en_escrito_de_parte():
    texto = (
        "Señor Juez:\n"
        "XXXX, abogado inscripto, en nombre y representación de BANCO XXXX S.A.,\n"
        "en los autos caratulados:\n"
        "“XXXX XXXX, XXXX CONTRA BANCO XXXX\n"
        "ARGENTINA SOCIEDAD ANONIMA SOBRE CONTRATOS Y DAÑOS - RC -\n"
        "BANCOS, PRODUCTOS Y SERVICIOS FINANCIEROS” (Expte. 999003/2026-0), a\n"
        "V.S. me presento y digo:\n"
    )
    campos = extraer_campos(texto)
    assert campos["caratula"] is not None
    assert campos["actor"] is not None
    assert campos["demandado"].upper().startswith("BANCO")
    assert campos["numero_expediente"] is not None
    
    
def test_numero_expediente_rotulado_numero_no_toma_cuij():
    texto = (
        "Número: EXP 999003/2026-0\n"
        "CUIJ: EXP J-01-00999003-9/2026-0\n"
    )
    numero = extraer_numero_expediente(texto)
    assert numero is not None
    assert "999003/2026" in numero
    assert "J-01" not in numero


def test_fecha_escrito_desde_firma_electronica():
    texto = (
        "Proveer de conformidad,\n"
        "Será Justicia.-\n"
        "Tribunal: JUZGADO RC N° 26 - CAYT - SECRETARIA UNICA\n"
        "FIRMADO ELECTRONICAMENTE 12/08/2026 15:27:59\n"
        "APELLIDO NOMBRE - CUIL XXXX\n"
    )
    assert extraer_fecha_escrito(texto) == "2026-08-12"
    
    
def test_fecha_escrito_prefiere_firma_sobre_fecha_de_audiencia():
    texto = (
        "comparecerá a la audiencia fijada para el día 15 de\n"
        "abril de 2027, a las 10:00 horas.\n"
        "Será Justicia.-\n"
        "FIRMADO ELECTRONICAMENTE 12/08/2026 15:27:59\n"
    )
    assert extraer_fecha_escrito(texto) == "2026-08-12"
    
    
def test_providencia_con_linea_en_blanco_excluye_su_fecha():
    texto = (
        "Señor Juez:\n"
        "Que vengo a solicitar se tenga presente lo expuesto.\n"
        "Buenos Aires, 15 de marzo de 2024.\n"
        "\n"
        "Providencia\n"
        "\n"
        "Buenos Aires, 20 de marzo de 2024.- JMP\n"
    )
    assert extraer_fecha_escrito(texto) == "2024-03-15"
    

