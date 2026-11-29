# Dashboard de seguimiento de expedientes

Proyecto Integrador de la Tecnicatura en Ciencia de Datos e IA (IFTS24): un
dashboard para acompañar el seguimiento y la priorización de expedientes
judiciales argentinos. El sistema asistirá al profesional; no reemplaza el
criterio del abogado.

La aplicación procesa PDF nativos, extrae datos del escrito y muestra un estado
de seguimiento por expediente. Si falta la leyenda de firma en el texto, puede
usar OCR como respaldo para leer su fecha:

- **Vencido:** vencimiento anterior a hoy, según días hábiles.
- **Urgente:** vencimiento dentro de 0 a 3 días hábiles.
- **Inactividad:** se mide desde la fecha más reciente entre el escrito y la
  providencia. El umbral es de 7 días para autor sin definir o juez, de 21 días
  para escritos propios, y no se aplica a escritos de la contraparte.
- **Sin urgencia:** no se cumple ninguna condición de vencimiento o inactividad.
- **Revisión manual:** faltan fechas usables o hay datos inválidos.

La fecha de carga del archivo no se considera un movimiento del expediente.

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

Para iniciar el dashboard:

```powershell
streamlit run src\dashboard_expedientes\app.py
```

La base SQLite se crea en `data/expedientes.db`. Los PDF subidos se procesan
desde archivos temporales que se eliminan al terminar; los campos extraídos,
pero no el texto del escrito, quedan en la base. También se pueden cargar los
PDF de ejemplo desde la barra lateral.

Al subir PDF, se puede indicar el autor del escrito en la barra lateral. En la
tabla se pueden corregir carátula, número, juzgado, fechas, plazo y autor, y
guardar los cambios para recalcular prioridades. También se puede confirmar o
descartar cada expediente; los descartados se ocultan por defecto y pueden
mostrarse desde la barra lateral.

El OCR está habilitado por defecto y requiere Tesseract instalado. Para
deshabilitarlo (por ejemplo, al reproducir una evaluación), establecer
`USAR_OCR=false` en el entorno antes de iniciar la aplicación o el evaluador.
Si el OCR no está disponible o falla, el sistema continúa con las fechas
detectables en el texto y registra una advertencia.

Los PDF reales y la base de datos local viven en `data/`, excluida de Git junto
con los archivos `*.pdf`, `*.db` y el entorno `.venv/`.

### Inicio rápido (Windows)

Desde la carpeta del proyecto, en PowerShell:

    .\iniciar_panel.bat

El panel se abre en http://localhost:8501. Para cerrarlo, cerrar la
ventana negra con la X.
