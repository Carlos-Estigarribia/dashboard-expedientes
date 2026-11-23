import pytest

from dashboard_expedientes.partes import extraer_partes


@pytest.mark.parametrize(
    ("caratula", "esperado"),
    [
        ("PÉREZ JUAN c/ GÓMEZ MARÍA s/ DAÑOS Y PERJUICIOS", ("PÉREZ JUAN", "GÓMEZ MARÍA")),
        ("Pérez, Juan C/ GCBA S/ AMPARO", ("Pérez, Juan", "GCBA")),
        ("A c/ B y otros s/ cobro de pesos", ("A", "B y otros")),
        ("A  c/   B   s/  X", ("A", "B")),
        ("A c/ B", ("A", "B")),
        ("PÉREZ JUAN contra GÓMEZ MARÍA sobre daños", ("PÉREZ JUAN", "GÓMEZ MARÍA")),
        ("A vs. B s/ amparo", ("A", "B")),
        ("A c/ B c/ C s/ X", ("A", "B c/ C")),
    ],
)
def test_extraer_partes_con_formula_estandar(caratula, esperado) -> None:
    assert extraer_partes(caratula) == esperado


@pytest.mark.parametrize(
    "caratula",
    [None, "", "GCBA s/ queja", "SIN SEPARADOR ALGUNO", "A c/ s/ X", "c/ B s/ X"],
)
def test_extraer_partes_sin_formula_devuelve_none(caratula) -> None:
    assert extraer_partes(caratula) == (None, None)


def test_no_confunde_iniciales_ni_nombres_con_contra() -> None:
    assert extraer_partes("PÉREZ C. GÓMEZ s/ X") == (None, None)
    assert extraer_partes("Contrarás Ana c/ Fisco s/ X") == ("Contrarás Ana", "Fisco")
