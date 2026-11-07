# Bitácora

## 2026-11-07 — Inicialización del proyecto

- Copilot propuso crear el entorno virtual `.venv`, pero no llegó a ejecutarse: se creó manualmente después (ver entrada siguiente).
- Se agregó `requirements.txt` con pdfplumber, spaCy, pandas, Streamlit y Plotly; luego sumé `holidays` y `pytest`.
- Se preparó la estructura `src/dashboard_expedientes`, `tests` y `docs`; la carpeta `data/` se creó manualmente.
- Se agregaron módulos iniciales con docstrings, sin lógica de negocio.
- Se configuró `.gitignore` para excluir `data/`, `*.pdf`, `.venv/` y `*.db`.
- Se agregó un README con descripción, instalación y uso previsto.

## 2026-11-07 — Entorno virtual y dependencias
- **Problema detectado:** el plan de Copilot mencionaba crear `.venv`, pero el entorno no existía al revisar. Se creó manualmente con `py -3.11 -m venv .venv`.
- **Instalación:** `pip install -r requirements.txt` y `python -m spacy download es_core_news_md`, con el entorno activo.
- **Decisión:** versiones fijadas en `requirements.txt` (Python 3.11.0, spaCy 3.8.18, pandas 3.1.1, Streamlit 1.67.0) para que el despliegue sea reproducible.
- **Aprendizaje:** verificar lo que Copilot dice haber hecho antes de darlo por ejecutado.
- **Commit:** `chore: estructura inicial del proyecto`

## 2026-11-07 — Repositorio en GitHub
- Repositorio privado creado y conectado: Carlos-Estigarribia/dashboard-expedientes (rama `main`).
- Primer commit: `chore: estructura inicial del proyecto`.
- Adoptados los nombres de módulos propuestos por Copilot: `extraccion.py`, `priorizacion.py`, `base_datos.py`, `app.py` dentro de `src/dashboard_expedientes/`.

## 2026-11-07 — Extracción inicial de texto desde PDF
- Se implementó `extraer_texto` con pdfplumber para concatenar el texto de las páginas, informar su cantidad e indicar si el PDF no tiene texto extraíble.
- Se agregaron mensajes de error en español para archivos inexistentes y PDF inválidos o corruptos.
- Se crearon pruebas con PDF sintéticos generados durante la ejecución de los tests, sin datos reales.
