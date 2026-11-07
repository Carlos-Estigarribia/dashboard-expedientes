# Dashboard de seguimiento de expedientes

Proyecto Integrador de la Tecnicatura en Ciencia de Datos e IA (IFTS24): un
dashboard para acompañar el seguimiento y la priorización de expedientes
judiciales argentinos. El sistema asistirá al profesional; no reemplaza el
criterio del abogado.

La aplicación está en etapa de inicialización. El alcance previsto es procesar
PDF nativos (sin OCR), extraer datos del escrito y mostrar prioridades:

- **Urgente:** vencimiento dentro de 0 a 3 días hábiles.
- **Atención:** 7 días corridos sin movimiento.

## Requisitos

- Python 3.11 o posterior.
- Windows PowerShell (los comandos de abajo usan Windows).

## Instalación

Desde la carpeta del proyecto, crear y activar un entorno virtual:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Instalar las dependencias:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

SQLite forma parte de la biblioteca estándar de Python y no requiere una
dependencia adicional.

## Uso

La estructura inicial todavía no implementa el procesamiento ni la interfaz
del dashboard. Cuando la aplicación esté implementada, se podrá iniciar con:

```powershell
streamlit run src\dashboard_expedientes\app.py
```

Los PDF y la base de datos local deben guardarse en `data/`. Ese directorio,
los archivos `*.pdf` y `*.db`, y el entorno `.venv/` están excluidos de Git.
