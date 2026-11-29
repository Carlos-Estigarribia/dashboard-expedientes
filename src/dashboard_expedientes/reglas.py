"""Reglas puras para extraer campos de escritos judiciales."""

import re
import unicodedata
from datetime import date

from dashboard_expedientes.partes import _SEPARADOR_PARTES, extraer_partes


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
    r"(?:"
    r"\s*(?:(?:n\s*(?:[°º]|ro\.?)|nro\.?)\s*)?\d+\b"
    r"|[^\d]{1,80}?\s(?:n\s*(?:[°º]|ro\.?)|nro\.?)\s*\d+\b"
    r")",
    flags=re.IGNORECASE,
)


_LINEAS_ENCABEZADO = 10

_PATRON_TRIBUNAL = re.compile(
    r"^[ \t]*tribunal[ \t]*:[ \t]*(.+)$",
    flags=re.IGNORECASE | re.MULTILINE,
)

_PATRON_JUZGADO_SIGLA = re.compile(
    r"\bjuzgado\s+[a-z]{2,6}\s+(?:n\s*(?:[°º]|ro\.?)|nro\.?)\s*\d+\b",
    flags=re.IGNORECASE,
)


def _buscar_juzgado(zona: str) -> str | None:
    """Busca un juzgado dentro de una zona de texto ya acotada."""
    normalizado = _normalizar_texto(zona)
    sin_tildes = _sin_tildes(normalizado)

    coincidencia = _PATRON_JUZGADO.search(sin_tildes)
    if coincidencia is not None:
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

    sigla = _PATRON_JUZGADO_SIGLA.search(sin_tildes)
    if sigla is not None:
        return re.sub(r"\s+", " ", normalizado[sigla.start() : sigla.end()]).strip()
    return None


def extraer_juzgado(texto: str) -> str | None:
    """Extrae el juzgado solo de la línea «Tribunal:» o de las primeras líneas.

    Buscar en todo el texto toma citas de jurisprudencia del relato como si
    fueran el juzgado de la causa.
    """
    tribunal = _PATRON_TRIBUNAL.search(texto)
    if tribunal is not None:
        juzgado = _buscar_juzgado(tribunal.group(1))
        if juzgado is not None:
            return juzgado

    encabezado = "\n".join(texto.splitlines()[:_LINEAS_ENCABEZADO])
    return _buscar_juzgado(encabezado)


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
    
    # En CABA, "RC" = Relaciones de Consumo, que corresponde al fuero
    # Contencioso Administrativo, Tributario y de Relaciones de Consumo.
    if re.search(r"\bjuzgado\s+rc\b", juzgado_sin_tildes, flags=re.IGNORECASE):
        return "Contencioso Administrativo"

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


def _caratula_en_linea_propia(lineas: list[str]) -> str | None:
    """Carátula de providencias: línea en mayúsculas con CONTRA, más su línea SOBRE."""
    for indice, linea in enumerate(lineas):
        texto = linea.strip()
        if not texto or texto != texto.upper():
            continue
        if _SEPARADOR_PARTES.search(texto) is None:
            continue
        if indice + 1 < len(lineas) and re.match(
            r"^\s*sobre\b", lineas[indice + 1], flags=re.IGNORECASE
        ):
            texto += " " + lineas[indice + 1].strip()
        texto = re.sub(r"\s+", " ", texto)
        return re.sub(r"\s+,", ",", texto)
    return None


def extraer_caratula(texto: str) -> str | None:
    """Extrae la carátula, sin comillas, prefijos de expediente ni etiquetas."""
    texto_normalizado = _normalizar_texto(texto)
    ancla_autos = re.compile(
        r"\bautos\s+caratulados\b\s*[:\-]?\s*",
        flags=re.IGNORECASE,
    )
    terminador_autos = re.compile(
        r"[”\"]|,\s*a\s+V\.S\.|\b(?:expediente|expte\.?|cuij|"
        r"actuaci[oó]n)\b",
        flags=re.IGNORECASE,
    )
    for ancla in ancla_autos.finditer(texto_normalizado):
        candidata = texto_normalizado[ancla.end() :]
        terminador = terminador_autos.search(candidata)
        if terminador is not None:
            candidata = candidata[: terminador.start()]
        else:
            candidata = candidata[:300]
        candidata = re.sub(r"\s+", " ", candidata).strip(
            " \t\r\n\"'“”‘’«»:;,. "
        )
        if candidata and _SEPARADOR_PARTES.search(candidata) is not None:
            return candidata

    lineas = texto_normalizado.splitlines()[:12]
    fuero = extraer_fuero(texto_normalizado)
    indice_fuero: int | None = None
    for indice, linea in enumerate(lineas):
        etiqueta_fuero = re.match(
            r"^\s*fuero\s+(.+?)\s*$",
            linea,
            flags=re.IGNORECASE,
        )
        if etiqueta_fuero is None:
            continue
        fuero_etiquetado = extraer_fuero(
            f"JUZGADO EN LO {etiqueta_fuero.group(1)} N° 1"
        )
        if fuero_etiquetado is not None and (
            fuero is None or fuero_etiquetado == fuero
        ):
            indice_fuero = indice
            break

    if indice_fuero is not None:
        inicio_caratula = indice_fuero + 1
        while (
            inicio_caratula < len(lineas)
            and not lineas[inicio_caratula].strip()
        ):
            inicio_caratula += 1

        terminador_recuadro = re.compile(
            r"^\s*(?:expediente|expte\.?|cuij|actuaci[oó]n)\b",
            flags=re.IGNORECASE,
        )
        fragmentos: list[str] = []
        for linea in lineas[inicio_caratula:]:
            if terminador_recuadro.match(linea):
                break
            if len(fragmentos) == 3:
                break
            fragmentos.append(linea.strip())

        candidata_recuadro = " ".join(fragmentos).strip()
        if (
            candidata_recuadro
            and _SEPARADOR_PARTES.search(candidata_recuadro) is not None
        ):
            return candidata_recuadro

    en_linea_propia = _caratula_en_linea_propia(lineas)
    if en_linea_propia is not None:
        return en_linea_propia

    encabezado = re.compile(
        r"^(?:poder\s+judicial|encabezado|juzgado|providencia|expediente|"
        r"expte\.?|nro\.?|señor|señora|sr\.|sra\.|juez|autos|"
        r"car[aá]tula|promueve|inicia|demanda|solicita|interpone|"
        r"contesta|opone|formula|presenta|i\.)\b",
        flags=re.IGNORECASE,
    )
    separador_actor = r"(?<![^\s\"'“”‘’])c\s*/\s*"
    separador_objeto = r"(?<![^\s\"'“”‘’])s\s*/\s*"
    caratula_sin_objeto: str | None = None

    for inicio, linea in enumerate(lineas):
        linea_limpia = _limpiar_prefijo_caratula(linea)
        texto_encabezado = " ".join(lineas[max(0, inicio - 2) : inicio + 1])
        juzgado_continuado = _PATRON_JUZGADO.search(
            _sin_tildes(texto_encabezado)
        )
        if (
            inicio > 0
            and juzgado_continuado is not None
            and not texto_encabezado[juzgado_continuado.end() :].strip()
        ):
            continue
        if (
            not linea_limpia
            or encabezado.match(linea_limpia)
            or re.fullmatch(r"\d{3,7}/\d{4}|#\d+(?:#\d+)*#?", linea_limpia)
        ):
            continue

        for cantidad in range(1, min(3, len(lineas) - inicio) + 1):
            fragmentos = [
                _limpiar_prefijo_caratula(candidata)
                for candidata in lineas[inicio : inicio + cantidad]
            ]
            texto_caratula = " ".join(fragmentos).strip()
            coincidencia = re.search(
                separador_actor,
                texto_caratula,
                flags=re.IGNORECASE,
            )
            if coincidencia is None:
                continue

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
                separador_objeto,
                resto,
                flags=re.IGNORECASE,
            )
            if objeto is None:
                if actor and resto:
                    caratula_sin_objeto = f"{actor} c/ {resto}"
                continue

            demandado = resto[: objeto.start()].strip()
            nombre_objeto = resto[objeto.end() :].strip()
            if actor and demandado and nombre_objeto:
                indice_siguiente = inicio + cantidad
                if indice_siguiente < len(lineas) and re.match(
                    r"(?:y|e|de|del|al|a|por|con)\b",
                    _limpiar_prefijo_caratula(lineas[indice_siguiente]),
                    flags=re.IGNORECASE,
                ):
                    continue
                caratula = f"{actor} c/ {demandado} s/ {nombre_objeto}"
                caratula = re.sub(r"\b\d{3,7}/\d{4}\s*$", "", caratula).strip()
                caratula = re.sub(r"\s+", " ", caratula).strip()
                return caratula.translate(str.maketrans("", "", "\"'“”‘’«»"))

    if caratula_sin_objeto is None:
        return None
    caratula_sin_objeto = re.sub(
        r"\b\d{3,7}/\d{4}\s*$", "", caratula_sin_objeto
    ).strip()
    caratula_sin_objeto = re.sub(r"\s+", " ", caratula_sin_objeto).strip()
    return caratula_sin_objeto.translate(str.maketrans("", "", "\"'“”‘’«»"))


def _limpiar_prefijo_caratula(linea: str) -> str:
    """Quita prefijos de expediente, etiquetas y comillas de un renglón."""
    linea = linea.strip().translate(str.maketrans("", "", "\"'“”‘’«»"))
    linea = re.sub(r"^\d{3,7}/\d{4}\s+-\s+", "", linea)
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
    r"nro\.?\s+de\s+causa|n(?:ro|u|ú)mero\.?\s+de\s+causa|n(?:u|ú)mero(?=\s*:))"
    r"\s*[:\-]?\s*"
    r"(?P<numero>(?:[A-Z]{1,6}\s+)?\d[\d.-]*/\d{4}|[A-Z]{1,6}-\d+-\d{4})\b",
    flags=re.IGNORECASE,
)


def extraer_numero_expediente(texto: str) -> str | None:
    """Extrae un número rotulado, aislado al inicio o al final de la carátula."""
    normalizado = _normalizar_texto(texto)
    lineas_originales = normalizado.splitlines()
    lineas = [
        linea
        for linea in lineas_originales
        if re.fullmatch(r"#\d+(?:#\d+)*#?", linea) is None
    ]
    normalizado_sin_codigos = "\n".join(lineas)
    coincidencia = _PATRON_NUMERO_EXPEDIENTE.search(normalizado_sin_codigos)
    if coincidencia is None:
        for linea in lineas_originales[:8]:
            if re.fullmatch(r"#\d+(?:#\d+)*#?", linea) is not None:
                continue
            numero_con_caratula = re.match(
                r"^(?P<numero>\d{3,7}/\d{4})\s+-\s+\S",
                linea,
            )
            if numero_con_caratula is not None:
                return numero_con_caratula.group("numero")

            numero_sin_rotulo = re.fullmatch(r"(?P<numero>\d{3,7}/\d{4})", linea)
            if numero_sin_rotulo is not None:
                return numero_sin_rotulo.group("numero")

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
    """Busca la fecha de providencia en el encabezado, antes del texto principal."""
    primeras_lineas = lineas[:12]
    texto_encabezado = _normalizar_texto("\n".join(primeras_lineas))
    if _PATRON_JUZGADO.search(_sin_tildes(texto_encabezado)) is None:
        return None

    patron_fecha_providencia = re.compile(
        rf"^\s*Buenos Aires,\s*"
        rf"(?P<fecha>\d{{1,2}}\s+de\s+(?:{_MESES})\s+de\s+\d{{4}})"
        r"\s*\.\s*-\s*(?P<iniciales>[A-Z]{2,4}/?)?\s*$",
        flags=re.IGNORECASE,
    )
    for indice, linea_original in enumerate(primeras_lineas):
        linea = _sin_tildes(linea_original)
        if re.match(
            r"(?:autos\s+y\s+vistos|y\s+vistos|vistos|"
            r"por\s+presentado|atento|senor(?:a)?\s+juez|"
            r"que\s+vengo|solicito|proveer|por\s+ello|"
            r"resuelvo|notifiquese)\b",
            linea,
            flags=re.IGNORECASE,
        ):
            break

        coincidencia = patron_fecha_providencia.fullmatch(linea)
        if coincidencia is None:
            continue
        iniciales = coincidencia.group("iniciales")
        if iniciales is not None and not iniciales.rstrip("/").isupper():
            continue

        fecha = _fecha_de_linea(coincidencia.group("fecha"))
        if fecha is not None:
            return indice, fecha

    return None


_PATRON_FIRMA = re.compile(
    r"FIRMADO\s+(?:DIGITALMENTE|ELECTR[OÓ]NICAMENTE)\s+"
    r"(?P<dia>\d{2})/(?P<mes>\d{2})/(?P<anio>\d{4})",
    flags=re.IGNORECASE,
)


def extraer_fecha_firma_texto(texto: str) -> str | None:
    """Fecha ISO de la leyenda 'FIRMADO ... dd/mm/aaaa', si existe."""
    coincidencias = list(_PATRON_FIRMA.finditer(texto))
    if not coincidencias:
        return None
    coincidencia = coincidencias[-1]
    try:
        return date(
            int(coincidencia.group("anio")),
            int(coincidencia.group("mes")),
            int(coincidencia.group("dia")),
        ).isoformat()
    except ValueError:
        return None


def _fecha_ocr_a_iso(fecha_ocr: str | None) -> str | None:
    """Convierte una fecha OCR dd/mm/aaaa a ISO si representa una fecha válida."""
    if fecha_ocr is None:
        return None
    coincidencia = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", fecha_ocr.strip())
    if coincidencia is None:
        return None
    dia, mes, anio = (int(parte) for parte in coincidencia.groups())
    try:
        return date(anio, mes, dia).isoformat()
    except ValueError:
        return None


def extraer_fecha_escrito(
    texto: str,
    fecha_firma_ocr: str | None = None,
) -> str | None:
    """Extrae la fecha completa más cercana al final del escrito."""
    texto = _normalizar_texto(texto)
    fecha_firma = extraer_fecha_firma_texto(texto)
    if fecha_firma is not None:
        return fecha_firma
    fecha_ocr = _fecha_ocr_a_iso(fecha_firma_ocr)
    if fecha_ocr is not None:
        return fecha_ocr
    lineas = texto.splitlines()
    fechas_providencia: set[int] = set()
    encabezado = _fecha_providencia_de_encabezado(lineas)
    if encabezado is not None:
        fechas_providencia.add(encabezado[0])
    for indice, linea in enumerate(lineas):
        if linea.rstrip(":.").casefold() == "providencia":
            siguiente = next(
                (j for j in range(indice + 1, len(lineas)) if lineas[j]), None
            )
            if siguiente is not None:
                fechas_providencia.add(siguiente)

    for indice in range(len(lineas) - 1, -1, -1):
        if indice in fechas_providencia:
            continue
        fecha = _fecha_de_linea(lineas[indice])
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
        rf"\b(?:plazo|termino)\s+de\s+(?P<palabras>{_ALTERNATIVAS_NUMERO}|\d+)"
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


def extraer_campos(
    texto: str,
    fecha_firma_ocr: str | None = None,
) -> dict[str, str | int | list[str] | None]:
    """Reúne los campos detectables e indica cuáles no se encontraron."""
    caratula = extraer_caratula(texto)
    actor, demandado = extraer_partes(caratula)
    campos: dict[str, str | int | None] = {
        "caratula": caratula,
        "actor": actor,
        "demandado": demandado,
        "numero_expediente": extraer_numero_expediente(texto),
        "juzgado": extraer_juzgado(texto),
        "fuero": extraer_fuero(texto),
        "fecha_escrito": extraer_fecha_escrito(texto, fecha_firma_ocr),
        "fecha_providencia": extraer_fecha_providencia(texto),
        "plazo_dias": extraer_plazo_dias(texto),
    }
    no_detectados = [nombre for nombre, valor in campos.items() if valor is None]
    return {**campos, "no_detectados": no_detectados}
