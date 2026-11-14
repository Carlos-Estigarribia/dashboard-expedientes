"""Reglas puras para extraer campos de escritos judiciales."""

import re
import unicodedata
from datetime import date


def _normalizar_texto(texto: str) -> str:
    """Normaliza Unicode y espacios, conservando los límites entre líneas."""
    texto = unicodedata.normalize("NFC", texto)
    lineas = (re.sub(r"\s+", " ", linea).strip() for linea in texto.splitlines())
    return "\n".join(lineas)


def _sin_tildes(texto: str) -> str:
    """Quita marcas diacríticas para búsquedas que ignoran tildes."""
    descompuesto = unicodedata.normalize("NFD", texto)
    return "".join(
        caracter
        for caracter in descompuesto
        if not unicodedata.combining(caracter)
    )


_PATRON_JUZGADO = re.compile(
    r"\bjuzgado\b"
    r"(?:\s+nacional)?"
    r"(?:\s+de)?"
    r"(?:\s+(?:1ra|1[º°]|primera)\s+instancia)?"
    r"(?:\s+en\s+lo)?"
    r"\s+(?:del\s+trabajo|civil(?:\s+y\s+comercial)?|comercial|laboral|"
    r"penal|federal|contencioso\s+administrativo|familia)"
    r"\s*(?:(?:n\s*(?:[°º]|ro\.?)|nro\.?)\s*)?\d+\b",
    flags=re.IGNORECASE,
)


def extraer_juzgado(texto: str) -> str | None:
    """Extrae el nombre del juzgado hasta su número, conservando su escritura."""
    normalizado = _normalizar_texto(texto)
    coincidencia = _PATRON_JUZGADO.search(_sin_tildes(normalizado))
    if coincidencia is None:
        return None

    juzgado = normalizado[coincidencia.start() : coincidencia.end()]
    resto = normalizado[coincidencia.end() :]
    departamento = re.match(
        r"\s*[-–—]\s*Departamento\s+Judicial\s+de\s+([^\n,;.!?]+)",
        resto,
        flags=re.IGNORECASE,
    )
    if departamento is not None:
        juzgado += f" - Departamento Judicial de {departamento.group(1).strip()}"

    return re.sub(r"\s+", " ", juzgado).strip()


def extraer_fuero(texto: str) -> str | None:
    """Deriva un fuero permitido de la frase «en lo ...» o del juzgado."""
    juzgado = extraer_juzgado(texto)
    if juzgado is None:
        return None

    juzgado_sin_tildes = _sin_tildes(juzgado)
    patron_fueros = (
        ("civil y comercial", "Civil y Comercial"),
        ("contencioso administrativo", "Contencioso Administrativo"),
        ("civil", "Civil"),
        ("comercial", "Comercial"),
        ("laboral", "Laboral"),
        ("penal", "Penal"),
        ("federal", "Federal"),
        ("familia", "Familia"),
    )

    if re.search(r"\bdel\s+trabajo\b", juzgado_sin_tildes, flags=re.IGNORECASE):
        return "Laboral"

    for frase in (r"\ben\s+lo\s+", r"\bjuzgado\b\s+"):
        inicio = re.search(frase, juzgado_sin_tildes, flags=re.IGNORECASE)
        if inicio is None:
            continue
        detalle = juzgado_sin_tildes[inicio.end() :]
        if re.match(r"del\s+trabajo\b", detalle, flags=re.IGNORECASE):
            return "Laboral"
        for patron, fuero in patron_fueros:
            if re.match(rf"{patron}\b", detalle, flags=re.IGNORECASE):
                return fuero
    return None


def extraer_caratula(texto: str) -> str | None:
    """Extrae la carátula, sin comillas, prefijos de expediente ni etiquetas."""
    lineas = _normalizar_texto(texto).splitlines()[:12]
    for indice, linea in enumerate(lineas):
        linea = _limpiar_prefijo_caratula(linea)
        coincidencia = re.search(
            r"(?<![^\s\"'“”‘’])c\s*/\s*",
            linea,
            flags=re.IGNORECASE,
        )
        if coincidencia is None:
            continue

        if coincidencia.start() == 0 and indice > 0:
            linea_anterior = _limpiar_prefijo_caratula(lineas[indice - 1])
            if not re.match(
                r"(?:poder\s+judicial|juzgado|providencia|expediente|expte\.?)\b",
                linea_anterior,
                flags=re.IGNORECASE,
            ):
                linea = f"{linea_anterior} {linea}"
                coincidencia = re.search(
                    r"(?<![^\s\"'“”‘’])c\s*/\s*",
                    linea,
                    flags=re.IGNORECASE,
                )
                if coincidencia is None:
                    continue

        texto_caratula = linea
        if indice + 1 < len(lineas):
            siguiente = _limpiar_prefijo_caratula(lineas[indice + 1])
            resto_linea = linea[coincidencia.end() :].strip()
            tiene_objeto = re.search(
                r"(?<![^\s\"'“”‘’])s\s*/\s*",
                resto_linea,
                flags=re.IGNORECASE,
            ) is not None
            siguiente_es_encabezado = re.match(
                r"(?:expediente|expte\.?|nro\.?|señor|señora|sr\.|sra\.|juez|"
                r"autos|car[aá]tula|juzgado|providencia|i\.)\b",
                siguiente,
                flags=re.IGNORECASE,
            )
            siguiente_continua_objeto = re.match(
                r"(?:y|e|de|del|al|a|por|con)\b",
                siguiente,
                flags=re.IGNORECASE,
            )
            linea_termina_separador = re.search(
                r"(?:c|s)\s*/\s*[\"'“”‘’]?$",
                linea,
                flags=re.IGNORECASE,
            )
            if siguiente_es_encabezado is None and (
                not tiene_objeto
                or siguiente_continua_objeto is not None
                or linea_termina_separador is not None
                or siguiente.casefold().startswith("s/")
                or siguiente.casefold().startswith("s /")
            ):
                texto_caratula = f"{texto_caratula} {siguiente}"

        actor = texto_caratula[: coincidencia.start()].strip()
        etiquetas = list(
            re.finditer(
                r"\b(?:autos|car[aá]tula)\s*:\s*",
                actor,
                flags=re.IGNORECASE,
            )
        )
        if etiquetas:
            actor = actor[etiquetas[-1].end() :].strip()

        resto = texto_caratula[coincidencia.end() :].strip()
        objeto = re.search(
            r"(?<![^\s\"'“”‘’])s\s*/\s*",
            resto,
            flags=re.IGNORECASE,
        )
        if objeto is None:
            demandado = resto
            caratula = f"{actor} c/ {demandado}"
        else:
            demandado = resto[: objeto.start()].strip()
            nombre_objeto = resto[objeto.end() :].strip()
            caratula = f"{actor} c/ {demandado} s/ {nombre_objeto}"

        if actor and demandado and (objeto is None or nombre_objeto):
            caratula = re.sub(r"\b\d{3,7}/\d{4}\s*$", "", caratula).strip()
            caratula = re.sub(r"\s+", " ", caratula).strip()
            return caratula.translate(str.maketrans("", "", "\"'“”‘’«»"))
    return None


def _limpiar_prefijo_caratula(linea: str) -> str:
    """Quita prefijos de expediente, etiquetas y comillas de un renglón."""
    linea = linea.strip().translate(str.maketrans("", "", "\"'“”‘’«»"))
    linea = re.sub(
        r"^(?:expediente|expte\.?)\s+(?:n\s*(?:[°º]|ro\.?)\s*)?"
        r"\d{3,7}/\d{4}\s*[-–—:]\s*",
        "",
        linea,
        flags=re.IGNORECASE,
    )
    linea = re.sub(
        r"^(?:autos|car[aá]tula)\s*:\s*",
        "",
        linea,
        flags=re.IGNORECASE,
    )
    return linea.strip()


_PATRON_NUMERO_EXPEDIENTE = re.compile(
    r"\b(?:(?:expediente|expte\.?)\s*"
    r"(?:(?:n\s*(?:[°º]|ro\.?)|nro\.?)\s*)?|"
    r"nro\.?\s+de\s+causa|n(?:ro|u|ú)mero\.?\s+de\s+causa)"
    r"\s*[:\-]?\s*"
    r"(?P<numero>(?:[A-Z]{1,6}\s+)?\d[\d.-]*/\d{4}|[A-Z]{1,6}-\d+-\d{4})\b",
    flags=re.IGNORECASE,
)


def extraer_numero_expediente(texto: str) -> str | None:
    """Extrae un número rotulado o el número al final de la carátula."""
    normalizado = _normalizar_texto(texto)
    coincidencia = _PATRON_NUMERO_EXPEDIENTE.search(normalizado)
    if coincidencia is None:
        lineas = normalizado.splitlines()
        for indice, linea in enumerate(lineas):
            if re.search(
                r"(?<![^\s\"'“”‘’])c\s*/",
                linea,
                flags=re.IGNORECASE,
            ):
                for candidata in lineas[indice : indice + 3]:
                    numero = re.search(
                        r"(?P<numero>\d{3,7}/\d{4})\s*[\"'“”‘’]*$",
                        candidata,
                    )
                    if numero is not None:
                        return numero.group("numero")
        return None
    return coincidencia.group("numero")


_MESES = (
    "enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
    "septiembre|setiembre|octubre|noviembre|diciembre"
)
_NUMERO_MES = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}
_PATRON_FECHA = re.compile(
    rf"(?P<dia>\d{{1,2}})\s+de\s+(?P<mes>{_MESES})\s+de\s+(?P<anio>\d{{4}})"
    r"|(?P<dia_num>\d{1,2})[/-](?P<mes_num>\d{1,2})[/-](?P<anio_num>\d{4})",
    flags=re.IGNORECASE,
)


def _fecha_de_linea(linea: str) -> str | None:
    """Convierte a ISO una fecha completa que ocupa una línea de firma."""
    linea = _sin_tildes(linea)
    coincidencia = re.fullmatch(
        rf"\s*(?:[^\W\d_][\w .'-]*,\s*)?"
        rf"(?P<fecha>{_PATRON_FECHA.pattern})"
        rf"\s*(?:\.\s*-\s*(?:[A-Za-z]{{1,6}}|XXX))?\.?\s*",
        linea,
        flags=re.IGNORECASE,
    )
    if coincidencia is None:
        return None

    fecha = _PATRON_FECHA.fullmatch(coincidencia.group("fecha"))
    if fecha is None:
        return None

    if fecha.group("dia") is not None:
        dia = int(fecha.group("dia"))
        mes = _NUMERO_MES[fecha.group("mes").lower()]
        anio = int(fecha.group("anio"))
    else:
        dia = int(fecha.group("dia_num"))
        mes = int(fecha.group("mes_num"))
        anio = int(fecha.group("anio_num"))

    try:
        return date(anio, mes, dia).isoformat()
    except ValueError:
        return None


def _fecha_providencia_de_encabezado(
    lineas: list[str],
) -> tuple[int, str] | None:
    """Busca una fecha judicial junto al juzgado y antes del texto principal."""
    indice_juzgado = next(
        (
            indice
            for indice, linea in enumerate(lineas)
            if re.search(r"\bjuzgado\b", linea, flags=re.IGNORECASE)
        ),
        None,
    )
    if indice_juzgado is None:
        return None

    inicio = max(0, indice_juzgado - 2)
    fin = min(len(lineas), indice_juzgado + 10)
    for indice in range(inicio, fin):
        linea = _sin_tildes(lineas[indice])
        if indice > indice_juzgado and re.match(
            r"(?:autos\s+y\s+vistos|y\s+vistos|vistos|"
            r"por\s+presentado|atento|senor(?:a)?\s+juez|"
            r"que\s+vengo|solicito|proveer|por\s+ello|"
            r"resuelvo|notifiquese)\b",
            linea,
            flags=re.IGNORECASE,
        ):
            break
        if not re.match(r"^[^\W\d_][\w .'-]*,\s*\d{1,2}\s+de\s+", linea):
            continue
        fecha = _fecha_de_linea(lineas[indice])
        if fecha is not None:
            return indice, fecha
    return None


def extraer_fecha_escrito(texto: str) -> str | None:
    """Extrae la fecha completa más cercana al final del escrito."""
    lineas = _normalizar_texto(texto).splitlines()
    fechas_providencia: set[int] = set()
    encabezado = _fecha_providencia_de_encabezado(lineas)
    if encabezado is not None:
        fechas_providencia.add(encabezado[0])
    for indice, linea in enumerate(lineas[:-1]):
        if linea.rstrip(":").casefold() == "providencia":
            fechas_providencia.add(indice + 1)

    for indice in range(len(lineas) - 1, -1, -1):
        if indice in fechas_providencia:
            continue
        linea = lineas[indice]
        fecha = _fecha_de_linea(linea)
        if fecha is not None:
            return fecha
    return None


def extraer_fecha_providencia(texto: str) -> str | None:
    """Extrae la fecha del encabezado judicial o la posterior a PROVIDENCIA."""
    lineas = _normalizar_texto(texto).splitlines()
    encabezado = _fecha_providencia_de_encabezado(lineas)
    if encabezado is not None:
        return encabezado[1]

    for indice, linea in enumerate(lineas[:-1]):
        if linea.rstrip(":").casefold() == "providencia":
            return _fecha_de_linea(lineas[indice + 1])
    return None


_VALORES_EN_PALABRAS = {
    "cero": 0,
    "un": 1,
    "uno": 1,
    "una": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
    "once": 11,
    "doce": 12,
    "trece": 13,
    "catorce": 14,
    "quince": 15,
    "dieciseis": 16,
    "diecisiete": 17,
    "dieciocho": 18,
    "diecinueve": 19,
    "veinte": 20,
    "veintiuno": 21,
    "veintiun": 21,
    "veintiuna": 21,
    "veintidos": 22,
    "veintitres": 23,
    "veinticuatro": 24,
    "veinticinco": 25,
    "veintiseis": 26,
    "veintisiete": 27,
    "veintiocho": 28,
    "veintinueve": 29,
    "treinta": 30,
    "cuarenta": 40,
    "cincuenta": 50,
    "sesenta": 60,
    "setenta": 70,
    "ochenta": 80,
    "noventa": 90,
    "cien": 100,
    "ciento": 100,
}
for _decena, _base in (
    ("treinta", 30),
    ("cuarenta", 40),
    ("cincuenta", 50),
    ("sesenta", 60),
    ("setenta", 70),
    ("ochenta", 80),
    ("noventa", 90),
):
    for _unidad in range(1, 10):
        _nombre_unidad = (
            "uno dos tres cuatro cinco seis siete ocho nueve".split()[_unidad - 1]
        )
        _VALORES_EN_PALABRAS[f"{_decena} y {_nombre_unidad}"] = _base + _unidad

_ALTERNATIVAS_NUMERO = "|".join(
    re.escape(palabras)
    for palabras in sorted(_VALORES_EN_PALABRAS, key=len, reverse=True)
)
_PATRON_PLAZO = re.compile(
    rf"\bplazo\s+de\s+(?P<palabras>{_ALTERNATIVAS_NUMERO}|\d+)"
    r"(?:\s*\(\s*(?P<numero>\d+)\s*\))?",
    flags=re.IGNORECASE,
)


def extraer_plazo_dias(texto: str) -> int | None:
    """Extrae los días de la primera frase «plazo de», priorizando paréntesis."""
    normalizado = _sin_tildes(_normalizar_texto(texto))
    coincidencia = _PATRON_PLAZO.search(normalizado)
    if coincidencia is None:
        return None

    if coincidencia.group("numero") is not None:
        return int(coincidencia.group("numero"))

    palabras = coincidencia.group("palabras").casefold()
    if palabras.isdigit():
        return int(palabras)
    return _VALORES_EN_PALABRAS.get(palabras)


def extraer_campos(texto: str) -> dict[str, str | int | list[str] | None]:
    """Reúne los campos detectables e indica cuáles no se encontraron."""
    campos: dict[str, str | int | None] = {
        "caratula": extraer_caratula(texto),
        "numero_expediente": extraer_numero_expediente(texto),
        "juzgado": extraer_juzgado(texto),
        "fuero": extraer_fuero(texto),
        "fecha_escrito": extraer_fecha_escrito(texto),
        "fecha_providencia": extraer_fecha_providencia(texto),
        "plazo_dias": extraer_plazo_dias(texto),
    }
    no_detectados = [nombre for nombre, valor in campos.items() if valor is None]
    return {**campos, "no_detectados": no_detectados}
