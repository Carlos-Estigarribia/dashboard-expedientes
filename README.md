# Dashboard de seguimiento de expedientes

## Qué es

Proyecto Integrador de la Tecnicatura en Ciencia de Datos e IA (IFTS24).
Procesa escritos judiciales en PDF y ayuda a ordenar el seguimiento de
expedientes argentinos. El sistema asiste y prioriza; no reemplaza el criterio
del abogado.

## Inicio rápido (Windows)

Después de completar la instalación una vez, desde la carpeta del proyecto
ejecutá:

```powershell
.\iniciar_panel.bat
```

El panel se abre en http://localhost:8501. Para cerrarlo, cerrá la ventana
negra con la X. El archivo `.bat` activa el entorno virtual `.venv`, define
`PYTHONPATH=src` e inicia Streamlit.

## Cómo se usa el panel

1. En la barra lateral, elegí el autor del escrito: **Sin definir**, **Juez**,
   **Propio** o **Contraparte**.
2. Subí uno o más PDF, o usá **Cargar escritos de ejemplo**.
3. En la tabla, corregí si hace falta la carátula, el número de expediente, el
   juzgado, las fechas (formato `AAAA-MM-DD`) y el plazo en días.
4. Seleccioná **Guardar cambios** para aplicar las correcciones y actualizar
   la prioridad.
5. Marcá **Confirmar** para confirmar el expediente. Marcá **Descartar** para
   ocultarlo de la vista habitual; no se borra y podés incluirlo con **Mostrar
   descartados**.
6. Usá la búsqueda y **Filtrar por prioridad** para encontrar expedientes.

## Reglas de prioridad

Los plazos se cuentan en días hábiles. La fecha para calcular el vencimiento
es la de la providencia, si existe; si no, la del escrito. Un vencimiento
anterior a hoy es **Vencido**; uno que vence entre hoy y los próximos 3 días
hábiles, inclusive, es **Urgente**. La inactividad se cuenta en días corridos
desde la fecha más reciente entre el escrito y la providencia. La fecha de
carga del archivo no cuenta como movimiento.

| Autor del escrito | Qué hace con el plazo | Inactividad |
| --- | --- | --- |
| Sin definir | Si hay plazo, calcula el vencimiento con las reglas comunes. | Sin plazo: **Inactividad** cuando pasaron 7 o más días corridos sin movimiento. Conserva el comportamiento original. |
| Juez | Si hay plazo, calcula el vencimiento con las reglas comunes. | Sin plazo: **Inactividad** cuando pasaron 7 o más días corridos sin movimiento. |
| Propio | Ignora el plazo: no calcula vencimiento. | **Inactividad** cuando pasaron 21 o más días corridos sin movimiento. |
| Contraparte | No calcula vencimiento; el plazo no genera urgencia. | No aplica inactividad; con fecha válida queda **Sin urgencia**. |

Si no hay fechas utilizables, el expediente requiere revisión manual.

## Instalación y requisitos

- Python 3.11 o posterior.
- Windows PowerShell (los comandos siguientes usan Windows).

Desde la carpeta del proyecto, creá y activá el entorno virtual:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Instalá las dependencias:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

SQLite forma parte de la biblioteca estándar de Python y no requiere una
dependencia adicional. La base de datos se crea en `data/expedientes.db`.

El OCR está habilitado por defecto y requiere Tesseract instalado. Para
deshabilitarlo, establecé `USAR_OCR=false` en el entorno antes de iniciar la
aplicación. Si el OCR no está disponible o falla, se continúa con las fechas
detectables en el texto y se registra una advertencia.

Los PDF reales y la base de datos local viven en `data/`. Git ignora esa
carpeta, los archivos `*.db`, los PDF (excepto los de `samples/`) y el entorno
`.venv/`.

## Limitaciones conocidas

- En escritos **Propios** y de la **Contraparte**, el plazo no cuenta como
  vencimiento.
- Los escritos no se agrupan por expediente: cada archivo aparece como una
  fila.
- Actor y demandado se muestran como parte de la carátula, no en columnas
  separadas.
- Las frases «Notifíquese» y «Hágase saber» aún no se detectan.
- El texto del escrito no se guarda en la base de datos; se conservan los
  campos extraídos.
- Los PDF escaneados requieren Tesseract para el OCR.
