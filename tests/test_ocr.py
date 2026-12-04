from dashboard_expedientes.ocr import extraer_fecha_firma


def test_fecha_firma_digital_leida_por_ocr():
    texto = (
        "Poder Judicial\n"
        "JUZGADO RC N* 26|EXP:999003/2026-0 CUIJ J-01-00999003-9/2026-O|ACT 9990005/2026\n"
        "FIRMADO DIGITALMENTE 01/10/2026 11:50\n"
        "APELLIDO nombres\n"
    )
    assert extraer_fecha_firma(texto) == "01/10/2026"


def test_fecha_firma_ausente_devuelve_none():
    assert extraer_fecha_firma("texto sin firma") is None


def test_fecha_firma_electronica_en_escrito_de_parte():
    texto = "FIRMADO ELECTRONICAMENTE 12/08/2026 15:27:59\nAPELLIDO NOMBRE - CUIL XXXX\n"
    assert extraer_fecha_firma(texto) == "12/08/2026"