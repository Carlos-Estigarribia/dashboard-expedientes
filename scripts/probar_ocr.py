import sys
import time
from pathlib import Path

from dashboard_expedientes.ocr import fecha_firma_por_ocr

if len(sys.argv) != 2:
    sys.exit("Uso: python scripts/probar_ocr.py <carpeta_con_pdfs>")

carpeta = Path(sys.argv[1])
for i, pdf in enumerate(sorted(carpeta.glob("*.pdf")), start=1):
    t = time.time()
    try:
        resultado = fecha_firma_por_ocr(str(pdf))
    except Exception as e:
        resultado = f"ERROR: {e}"
    print(f"Escrito {i:02d}: {resultado}  ({time.time() - t:.1f}s)")