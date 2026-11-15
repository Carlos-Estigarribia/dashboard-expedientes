"""Pruebas del diagnóstico enmascarado con PDF de muestra."""

import json
import re
from pathlib import Path

import pytest

import scripts.diagnostico_formato as diagnostico
from dashboard_expedientes.extraccion import extraer_texto

_DIRECTORIO_MUESTRAS = Path(__file__).resolve().parents[1] / "samples"


def _leer_esperados() -> list[dict[str, object]]:
    """Lee las expectativas de las muestras sin incluir datos en el código."""
    ruta = _DIRECTORIO_MUESTRAS / "esperados.json"
    return json.loads(ruta.read_text(encoding="utf-8"))


def _extraer_texto_fijo(_ruta_pdf: str) -> dict[str, str]:
    """Devuelve texto de líneas numerables para probar los límites de salida."""
    return {"texto": "\n".join(f"línea de prueba {numero}" for numero in range(1, 36))}


def test_diagnostico_muestras_no_expone_datos_personales(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """No imprime nombres, números de expediente ni fechas completas de las muestras."""
    expectativas = _leer_esperados()
    datos_privados_verificados = {
        "nombre": False,
        "expediente": False,
        "fecha": False,
    }

    for esperado in expectativas:
        ruta_pdf = _DIRECTORIO_MUESTRAS / str(esperado["archivo"])
        texto_original = extraer_texto(str(ruta_pdf))["texto"]
        resultado = diagnostico.main([str(ruta_pdf)])
        salida = capsys.readouterr().out

        assert resultado == 0
        assert str(ruta_pdf) not in salida
        assert ruta_pdf.name not in salida

        nombres = (esperado.get("actor"), esperado.get("demandado"))
        nombre = next(
            (
                valor
                for valor in nombres
                if isinstance(valor, str) and valor and valor in texto_original
            ),
            None,
        )
        if nombre:
            if nombre in salida:
                pytest.fail("La salida expuso un nombre sin enmascarar.")
            datos_privados_verificados["nombre"] = True

        numero_expediente = esperado.get("numero_expediente")
        if isinstance(numero_expediente, str) and numero_expediente:
            if numero_expediente not in texto_original:
                pytest.fail("La muestra no contiene el expediente esperado.")
            if numero_expediente in salida:
                pytest.fail("La salida expuso un expediente sin enmascarar.")
            datos_privados_verificados["expediente"] = True

        fecha = esperado.get("fecha_escrito") or esperado.get("fecha_providencia")
        if isinstance(fecha, str) and fecha:
            fecha_completa = re.search(
                r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{4}|"
                r"\d{1,2}\s+de\s+[a-záéíóúüñ]+\s+de\s+\d{4})\b",
                texto_original,
                re.IGNORECASE,
            )
            if fecha_completa is None:
                pytest.fail("La muestra no contiene una fecha completa.")
            if fecha_completa.group() in salida:
                pytest.fail("La salida expuso una fecha completa sin enmascarar.")
            datos_privados_verificados["fecha"] = True

    if not all(datos_privados_verificados.values()):
        pytest.fail("Las muestras no cubren todos los datos privados requeridos.")


def test_diagnostico_muestra_numeracion_real_y_no_duplica_lineas(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Muestra líneas 1–20 y 26–35, conservando el número original."""
    monkeypatch.setattr(diagnostico, "extraer_texto", _extraer_texto_fijo)

    assert diagnostico.main(["muestra.pdf"]) == 0
    salida = capsys.readouterr().out.splitlines()
    numeros = [int(re.match(r"(\d+):", linea).group(1)) for linea in salida[:-1]]

    assert numeros == list(range(1, 21)) + list(range(26, 36))
    assert salida[-1] == "Total de líneas: 35"


def test_enmascarar_conserva_solo_palabras_autorizadas() -> None:
    """Preserva las palabras completas autorizadas sin conservar nombres ni cifras."""
    linea = "PODER Judicial, NACIÓN 123; Nombre Propio; los doce meses del año."

    assert diagnostico.enmascarar_linea(linea) == (
        "PODER Judicial, NACIÓN 999; Aaaaaa Aaaaaa; los doce meses del año."
    )
    assert diagnostico.enmascarar_linea("Nacio\u0301n") == "Nacio\u0301n"


def test_error_de_lectura_no_muestra_excepcion_ni_ruta(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Usa un aviso genérico cuando la extracción del PDF falla."""

    def fallar_lectura(_ruta_pdf: str) -> dict[str, str]:
        """Simula un error de lectura con texto que no debe filtrarse."""
        raise ValueError("detalle privado de prueba")

    monkeypatch.setattr(diagnostico, "extraer_texto", fallar_lectura)
    ruta_pdf = "carpeta privada/muestra.pdf"

    assert diagnostico.main([ruta_pdf]) == 1
    salida = capsys.readouterr().out

    assert salida == "No se pudo leer el PDF.\n"
    assert ruta_pdf not in salida
    assert "detalle privado de prueba" not in salida
