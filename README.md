# Dashboard de seguimiento de expedientes

## Qué es

Proyecto Integrador de la Tecnicatura Superior en Ciencia de Datos e
Inteligencia Artificial (IFTS24). Procesa escritos judiciales en PDF y ayuda a
ordenar el seguimiento de expedientes argentinos. El sistema asiste y
prioriza; no reemplaza el criterio del abogado.

Autor: Carlos Estigarribia.

## Obtener el código

```powershell
git clone https://github.com/Carlos-Estigarribia/dashboard-expedientes.git
cd dashboard-expedientes
```

La rama por defecto es `mejoras-post-eval`. El tag `eval-final` marca la
versión congelada sobre la que se midió la evaluación del trabajo escrito
(ver [Versiones del proyecto](#versiones-del-proyecto)).

## Instalación (Windows, Python 3.11)

Requisitos: Windows con PowerShell y Python 3.11 (es la versión con la que se
probó el proyecto). La instalación necesita conexión a internet.

Desde la carpeta del proyecto, creá y activá el entorno virtual e instalá las
dependencias:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Si PowerShell bloquea la activación del entorno, ejecutá antes
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (vale solo para
esa ventana).

SQLite forma parte de la biblioteca estándar de Python y no requiere una
dependencia adicional. La base de datos se crea sola en `data/expedientes.db`.

### Tesseract (OCR, instalación aparte)

El OCR lee la fecha de la firma digital cuando no está disponible como texto.
Es opcional: sin Tesseract el panel funciona igual.

1. Instalá Tesseract para Windows (instalador de UB Mannheim) y, durante la
   instalación, marcá el idioma **Spanish**.
2. El programa lo busca en `C:\Program Files\Tesseract-OCR\tesseract.exe`.
   Si lo instalaste en otra carpeta, indicá la ruta antes de iniciar el panel:
   `$env:TESSERACT_CMD = "C:\ruta\tesseract.exe"`.
3. Comprobá que tiene el idioma español:
   `& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs`
   (la lista tiene que incluir `spa`).
4. Sin Tesseract, el panel avisa en la consola «No se pudo obtener la fecha de
   firma por OCR» y continúa con las fechas detectables en el texto. Para
   desactivar el OCR: `$env:USAR_OCR = "false"`.

## Inicio rápido

Con el entorno instalado, desde la carpeta del proyecto ejecutá:

```powershell
.\iniciar_panel.bat
```

El panel se abre en http://localhost:8501. El archivo `.bat` activa el entorno
virtual `.venv`, define `PYTHONPATH=src` e inicia Streamlit. Para cerrarlo,
cerrá la ventana negra con la X; si lo ejecutaste desde una terminal, usá
`Ctrl+C` y respondé `S`.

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

## Pruebas

```powershell
pytest -q
```

La suite completa no necesita Tesseract ni datos reales: usa PDF sintéticos y
datos inventados.

## Datos y privacidad

Los escritos reales de la abogada piloto **no están en este repositorio**. Los
PDF de `samples/` son sintéticos, con datos inventados. Git ignora la carpeta
`data/`, los archivos `*.db`, los PDF (excepto los de `samples/`) y el entorno
`.venv/`.

Los scripts de `scripts/` que miden la evaluación necesitan los PDF reales, que
no se publican. No hacen falta para usar el panel ni para correr las pruebas.

## Versiones del proyecto

- `eval-final` (tag): versión congelada sobre la que se midió la evaluación
  del trabajo escrito.
- `mejoras-post-eval` (rama por defecto): mejoras posteriores a la evaluación
  (OCR de respaldo, revisión en el panel, autor del escrito).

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
- El lanzador y las instrucciones de instalación son para Windows.
