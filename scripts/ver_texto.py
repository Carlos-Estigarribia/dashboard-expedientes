import sys, pdfplumber
BASE = r"C:\Carlos_Local\Proyecto Integrador\Datos_Reales\prueba20"
for nombre in sys.argv[1:]:
    with pdfplumber.open(rf"{BASE}\{nombre}.pdf") as pdf:
        print("=====", nombre)
        print((pdf.pages[0].extract_text() or "")[:700])