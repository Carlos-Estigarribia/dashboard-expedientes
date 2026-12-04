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

## 2026-11-07 — Clasificación local de PDF
- Se agregó `scripts/clasificar_pdfs.py` para generar `data/clasificacion.csv`, con conteos de páginas, estado y tipo sugerido según palabras clave de las primeras dos páginas.
- Se excluyen `data/excluidos/` y `data/prueba/`; la consola muestra únicamente conteos por tipo y estado.
- Se agregó una prueba con PDF sintéticos para verificar estados, sugerencias, revisión manual y exclusión de carpetas.

## 2026-11-07 — Robustez y codificación de la clasificación de PDF
- Los PDF que no se pueden procesar quedan registrados con estado `error`, sin exponer el mensaje original, y el recorrido continúa.
- Se aplicaron límites de palabra a las búsquedas de `acta` y `c/`, y se agregó al resumen el conteo de documentos que requieren revisión.
- El CSV ahora se escribe con `utf-8-sig` para facilitar su lectura en Excel; se agregaron pruebas de PDF inválido, coincidencias parciales y codificación.

## 2026-11-09 — Reglas de extracción de escritos
- Se agregaron funciones puras para detectar juzgado, fuero, fechas de escrito y providencia, y plazo en días; los campos no detectados quedan en `None`.
- Se normaliza Unicode y se agregaron pruebas con los PDF de `samples/` y casos sintéticos, sin acceder a `data/`.

## 2026-11-09 — Cálculo de plazos y priorización
- Se agregaron funciones para reconocer días hábiles, sumar plazos y contar días hábiles entre fechas, excluyendo fines de semana, feriados nacionales y la feria judicial de enero.
- Se completó la priorización con fecha de referencia explícita, vencimiento, días sin movimiento, motivos y scores ordenados por prioridad.
- Se agregaron pruebas con fechas fijas para fines de semana, feriados, límites de prioridad y datos ausentes; no leen archivos de `data/`.
Decisión: se agregó el estado "vencido", que no estaba en el criterio original, porque un plazo ya vencido es más grave que uno urgente.
Decisión: el plazo se cuenta desde la providencia si existe y, si no, desde la fecha del escrito. En la práctica corre desde la notificación, que el sistema todavía no conoce (limitación).
Limitación: se usan feriados nacionales (librería holidays); los feriados provinciales y los asuetos judiciales pueden mover el vencimiento real.

## 2026-11-10 — Base de datos y dashboard Streamlit

- Se completó la persistencia SQLite en `data/expedientes.db`, con actualización por nombre de archivo y solo los campos extraídos; las subidas se procesan desde temporales eliminados al finalizar.
- Se agregó el dashboard con fecha de referencia editable, carga de varios PDF y ejemplos, métricas y tabla ordenada por prioridad calculada al mostrarla.
- Los PDF sin texto extraíble se omiten; los errores de procesamiento se informan sin mostrar rutas ni contenido, y las fechas guardadas inválidas quedan como `sin_plazo`.
- Se ajustó la redacción de motivos al singular y se agregaron pruebas de la base temporal, fechas inválidas y textos de prioridad.

## 2026-11-10 — Ajustes de presentación del dashboard

- Se fijó texto oscuro para las filas coloreadas, se ordenaron las columnas según lectura de prioridad y se limitó el ancho de juzgado para mantener visibles las demás.
- La tabla ahora usa todo el ancho disponible y la barra lateral muestra un resumen único al terminar cada carga, con escritos procesados y errores.
- Se agregaron pruebas del orden de columnas y del color de texto.

## 2026-11-11 — Carátula, número de expediente y filtros

- Se agregaron reglas puras para extraer carátula y número de expediente y reportar los campos ausentes.
- Se migran las bases existentes agregando las dos columnas sin eliminar registros ni valores guardados; las nuevas cargas también actualizan esos campos.
- La tabla muestra carátula y número al comienzo e incorpora búsqueda sin distinción de mayúsculas o tildes por carátula, número, archivo y juzgado, además de un filtro por prioridad.
- Se actualizaron expectativas y pruebas con datos sintéticos, incluyendo la migración de una base anterior; no se accedió a `data/`.

## 2026-11-11 — Evaluación de detección de reglas

- Se agregó `scripts/evaluar_reglas.py` para evaluar PDF contenciosos nativos en una carpeta, sin recorrer subcarpetas, y producir `evaluacion.csv` con indicadores `si`/`no` en lugar de valores extraídos o nombres de archivo.
- La consola muestra únicamente conteos de documentos procesados, errores y campos detectados. Los PDF que fallan se cuentan como error y no detienen el procesamiento.
- Se agregó una prueba con los PDF de `samples/`, comprobando también privacidad de la salida, continuidad ante errores y omisión de subcarpetas; no se ejecutó sobre `data/`.

## 2026-11-11 — Ajustes del evaluador de reglas

- Se agregó la raíz del proyecto a `sys.path` antes de importar `scripts.clasificar_pdfs`, para permitir la ejecución directa del evaluador.
- El CSV ahora guarda el nombre real del PDF en `archivo`; el conteo `todos_los_campos` considera únicamente los siete campos de detección. No se imprimen ni guardan valores extraídos.
- Se actualizaron las pruebas para verificar estos comportamientos; no se ejecutó el evaluador sobre `data/`.

## 2026-11-14 — Variantes de extracción de escritos

- Motivo: la evaluación sobre 9 escritos reales de desarrollo detectó la fecha del escrito en 0, el fuero en 2, el número de expediente en 3 y el juzgado en 5. El análisis de tres documentos (con los datos personales reemplazados) mostró formatos no contemplados: encabezado "JUZGADO CIVIL 80", carátula en dos renglones con "c/" y "s/" con o sin espacios, fecha sin día, y una resolución judicial con la fecha en el encabezado y el plazo escrito en letras.
- Se ampliaron las reglas para reconocer nombres de juzgados, fueros permitidos, carátulas en uno o dos renglones, números de expediente rotulados o al final de la carátula, fechas de providencia en el encabezado y plazos escritos en letras.
- Decisión: la fecha al comienzo de un documento, debajo del encabezado del juzgado, se toma como fecha de providencia (acto del tribunal) y no como fecha del escrito.
- Decisión: una fecha sin día no se completa; el campo queda sin detectar para que lo revise el abogado.
- Se generaron dos escritos sintéticos que replican esos formatos con datos inventados, y se agregaron a `samples/esperados.json` sin modificar las entradas existentes.
- Se incorporaron casos sintéticos a las pruebas para las variantes de formato y valores ausentes; los cinco PDF de `samples/` pasan la validación.
- Validación: suite completa, 82 pruebas aprobadas. No se leyó contenido de `data/`.
- Resultado sobre los escritos reales de desarrollo (9 documentos), primera y segunda evaluación: juzgado 5 → 8; fuero 2 → 8; fecha del escrito 0 → 0; fecha de providencia 0 → 0; plazo 3 → 3; carátula 7 → 8; número de expediente 3 → 3; documentos con todos los campos detectados 0 → 0.
- Lectura: la mejora en juzgado, fuero y carátula es parcialmente atribuible al ajuste con tres documentos de este mismo grupo, por lo que no prueba que las reglas generalicen; eso se mide con los escritos de prueba. Las fechas y el número no mejoraron. Hipótesis: en los PDF reales el texto extraído tiene un orden o formato distinto del de los escritos sintéticos. Se prepara un diagnóstico que muestra solo la estructura enmascarada del texto para confirmarlo.
- Observación de método: la métrica "todos los campos" no puede superar 0, porque exige las dos fechas a la vez y un documento suele tener una sola. Para la medición final se reemplaza por "campos esenciales" (juzgado, fuero, carátula, número y al menos una de las dos fechas).



## 2026-11-14 — Diagnóstico enmascarado del formato PDF

- Se agregó `scripts/diagnostico_formato.py`, que muestra las primeras 20 y últimas 10 líneas extraídas de un PDF con letras y dígitos enmascarados, preservando únicamente palabras autorizadas.
- La salida conserva la numeración real de las líneas y el total; los errores se notifican con un mensaje genérico, sin ruta ni detalle original, y no se guardan archivos.
- Se agregaron pruebas con los PDF de `samples/` para verificar que nombres, números de expediente y fechas completas no aparecen sin enmascarar.
- No se ejecutó sobre `data/`.

- Resultado de la tercera evaluación sobre los 9 escritos reales de desarrollo (8 con encabezado de juzgado y 1 escrito de inicio sin datos de expediente):

| Campo | 1.ª corrida | 2.ª corrida | 3.ª corrida |
|---|---:|---:|---:|
| Juzgado | 5 | 8 | **8** |
| Fuero | 2 | 8 | **8** |
| Carátula | 7 | 8 | **8** |
| Número de expediente | 3 | 3 | **7** |
| Fecha de providencia | 0 | 0 | **2** |
| Plazo | 3 | 3 | **3** |
| Fecha del escrito | 0 | 0 | **0** |
| Campos esenciales | no existía | no existía | **2** |

- Lectura: sobre los 8 documentos con encabezado, juzgado, fuero y carátula se detectan en los 8 y el número en 7. La métrica de campos esenciales queda baja (2 de 9) porque exige al menos una fecha y las resoluciones civiles traen la fecha sin día; no mide la calidad de la extracción del resto. Parte de la mejora se debe a que tres de estos documentos se usaron para ajustar las reglas, por lo que no prueba que generalicen: eso se evalúa con los escritos de prueba.
- Identificación del expediente (juzgado, fuero, carátula y número detectados a la vez): 7 de 9.

## 2026-11-20 — Número de expediente en la carátula y encabezado de providencia

- Se reconocen números sin rótulo al comienzo de una de las primeras ocho líneas cuando aparecen como `NNNNN/AAAA - ` antes de la carátula; el número se devuelve separado y se elimina de la carátula extraída.
- La fecha de providencia en un encabezado `Buenos Aires, ...` ya no requiere iniciales. Las fechas incompletas sin día siguen sin detectarse y una fecha en el texto principal no se toma como fecha del encabezado.
- Se agregaron pruebas sintéticas para los límites del número, carátula, iniciales opcionales, fechas sin día y juzgado laboral en dos renglones.
- Se agregó `providencia_laboral_numero_en_caratula.pdf` a las expectativas sin cambiar las muestras existentes.
- Validación: suite completa aprobada (112 pruebas). No se leyó contenido de `data/`.

## 2026-11-20 — Priorización simple con reglas deterministas

- Se implementó `calcular_urgencia` en `src/dashboard_expedientes/priorizacion.py` sin modificar `src/dashboard_expedientes/reglas.py`.
- La clasificación sigue el orden revisión manual, crítico, próximo, inactividad y sin urgencia; usa umbrales constantes de 1, 3 y 7 días y feriados sintéticos.
- La fecha de referencia se recibe como parámetro y el módulo no consulta el reloj del sistema.
- Se agregaron pruebas TDD para vencimiento hoy y vencido, límites de 1 a 4 días hábiles, fines de semana, feriados, inactividad de 6 y 7 días, prevalencia del plazo y datos incompletos.
- Validación final: suite completa aprobada (125 pruebas). No se accedió a `data/`.
- 2026-11-20: se agregaron pruebas de fin de semana, feriado sintético y plazo sin fecha base; el 25-12-2026 discrimina entre próximo y sin urgencia; suite completa aprobada (128 pruebas).

## 2026-11-21 — Estado visible unificado y score auxiliar

- Se decidió que el estado visible sale únicamente de `calcular_urgencia`: `vencido`, `urgente`, `inactividad`, `sin_urgencia` y `revision_manual`. Los estados anteriores `critico` y `proximo` fueron reemplazados para alinearse con el umbral de la abogada: 0 a 3 días hábiles desde hoy se considera urgente.
- `calcular_prioridad` dejó de decidir el estado y quedó como fuente auxiliar de vencimiento, días, motivo y score.
- Seguimiento por inactividad: solo aplica cuando no hay plazo y han transcurrido 7 días corridos desde la fecha más reciente entre `fecha_escrito` y `fecha_providencia`. `fecha_carga` no se utiliza como movimiento.
- Se eliminó el chequeo de campos clave como juzgado, actor, demandado y carátula para clasificar revisión manual. Ese estado depende únicamente de fechas y plazo usables.
- El score quedó jerarquizado así: vencido desde 4.0 en adelante, urgente entre 3.0 y 3.75, inactividad desde 2.0 en adelante, revisión manual en 1.5 y sin urgencia en 1.0.
- El motivo del desborde de fecha o plazo es genérico: `Revisar manualmente: fecha o plazo inválido o fuera de rango`. Distinguir la causa concreta quedó registrada como mejora futura.
- Se actualizaron la tabla, el filtro, las métricas y los colores a los cinco estados vigentes. La suite completa quedó aprobada con 136 pruebas.

## 2026-12-04 — Dependencias y reproducibilidad

- Se probó la instalación en un clon limpio del repositorio: faltaba `openpyxl` en `requirements.txt` (lo usan los tests de la planilla de evaluación) y se agregó con la versión fijada.
- spaCy y el modelo `es_core_news_md` no se usaban en el código ni en las pruebas, porque la extracción se resuelve con reglas; se quitan de `requirements.txt`. El enfoque híbrido con un modelo local queda como mejora futura.
- Sin Tesseract el panel continúa con un aviso (`TesseractNotFoundError`); se verificó con `TESSERACT_CMD` apuntando a una ruta inexistente. La suite de 226 pruebas pasa con y sin Tesseract.