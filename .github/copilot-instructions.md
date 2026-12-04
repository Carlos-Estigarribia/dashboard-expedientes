# Contexto del proyecto
Dashboard de seguimiento y priorización de expedientes judiciales argentinos.
Proyecto Integrador, Tecnicatura en Ciencia de Datos e IA (IFTS24). Código para un usuario no experto en programación: claro, comentado en español.

# Alcance
- Entrada: PDF nativo de escritos judiciales (sin OCR por ahora).
- Extracción: fecha del escrito (DD-MM-AAAA), plazo (días), juzgado, fuero, actor, demandado.
- Priorización: urgente = vencimiento a 0-3 días hábiles; atención = 7 días corridos sin movimiento.
- El sistema asiste y prioriza; no reemplaza el criterio del abogado.

# Stack
Python 3.11+, pdfplumber, reglas con expresiones regulares, pandas, SQLite, Streamlit, Plotly.

# Reglas
- Antes de crear o modificar archivos, explicá qué vas a hacer y por qué.
- Un cambio por vez; no generes módulos que no se pidieron.
- Cada función con docstring y type hints.
- Nunca incluir datos reales de personas en el código ni en los tests.
- Los PDFs reales viven en data/ y están en .gitignore.
- Sin dependencias pagas ni APIs externas.
- Al abrir archivos de texto, usar siempre encoding="utf-8".