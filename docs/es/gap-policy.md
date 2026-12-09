---
title: Política de brechas y comparación
description: Controla cómo se tratan las habilidades faltantes (FILL=0..1), entiende la marca de agua Pareto y lee la rúbrica determinista de comparación.
---

## Política de brechas (`FILL=0..1`)

Cvelio traduce el parámetro `FILL` en tres políticas explícitas:

| Rango `FILL` | Política | Comportamiento |
| --- | --- | --- |
| `0` | `strict` | Incluye únicamente hechos presentes de forma directa en tu perfil y evidencia. Cualquier adición declarada se descarta o rechaza. |
| `0.01` – `0.8` *(por defecto `0.8`)* | `bridge` | Prioriza tu perfil y cubre brechas plausibles de habilidades y herramientas para acercar el CV a `FILL` (p. ej. ~80% de match) y conseguir más entrevistas, registrando cada adición en `added` para prepararla antes de entrevistar. |
| `0.81` – `1` | `free` | Genera un borrador aspiracional agresivo apuntando a la cobertura `FILL`, registrando cada adición en `added`. |

Bajo **todas** las políticas, empresas, clientes, títulos de puesto, fechas, grados académicos, certificaciones y cifras provienen estrictamente de tu perfil.

### Bloqueo de redacción débil

Cvelio rechaza activamente fórmulas débiles como *"Familiar with"*, *"Familiarity with"*, *"Familiaridad con"*, *"Notions de"* o *"Grundkenntnisse in"* en categorías de habilidades, ítems y prosa. Bajo `strict` (`FILL=0`), cualquier afirmación que el modelo declare en `added` se elimina de habilidades o se rechaza si aparece en el texto.

## Marca de agua Pareto (`FORCE=1`)

Cuando `FILL` supera `watermark_fill` (**`0.8`** por defecto, configurable en `~/.config/cvelio/config.yaml`), los PDFs generados incluyen una marca de agua diagonal **`DRAFT / UNVERIFIED CLAIMS`** para evitar enviar borradores aspiracionales por error.

Pasa `FORCE=1` después de revisar el resumen en terminal si deseas omitir la marca de agua:

```sh
pbpaste | make cv FILL=1 FORCE=1
```

## Comparación determinista de CVs

Al terminar cada ejecución, Cvelio extrae el texto real de cada PDF compilado (`pypdf`) y evalúa localmente todas las variantes contra la misma vacante — **sin ninguna llamada adicional a un LLM**:

- **Match** mide la alineación determinista del PDF compilado contra la vacante (`0–100`). Con `FILL > 0`, los términos cubiertos en el PDF cuentan para `Match`; con `FILL=0`, solo cuentan términos respaldados literalmente en tu perfil.
- **vs FILL** compara directamente el `Match` de cada PDF contra tu meta `FILL` (ej. `+4%`, `hit` o `-6%` respecto a `80%`).
- **Grounded** muestra la parte respaldada literalmente por tu perfil (`profile.yaml` + `evidence/`) para distinguir siempre lo ya demostrado de lo que conviene repasar antes de entrevistas.
- **Study gap** (`Match − Grounded`) indica cuántos puntos vienen de términos puenteados que conviene repasar antes de entrevistas.
- **Keywords** cuenta términos de la vacante presentes en el PDF (términos completos, sin distinguir mayúsculas, tolerando plurales).
- **Examples** cuenta términos presentes en el resumen o en viñetas de experiencia.
- **Reqs** cuenta coincidencias completas (`2 pts`) y parciales (`1 pt`) de requisitos indispensables. `+N` indica cuántas son parciales.

### Cómo interpretar las métricas

| Señal | Qué significa |
| --- | --- |
| **`Match ≥ 80`** | **Buena noticia:** listo para enviar y conseguir entrevistas. |
| **`Baseline`** | Punto de partida literal de tu `profile.yaml` + `evidence/` antes de puentear con `FILL` (un baseline más bajo solo refleja coincidencia textual estricta, no un perfil débil). |
| **`Grounded ≈ Baseline`** | **Saludable:** el CV aprovechó casi toda tu evidencia real sin desperdiciarla. |
| **`Study gap` (`Match − Grounded`) > 0** | Repasa la lista **Bridged claims to prep for interviews** antes de entrevistar; si ya dominas alguno de esos skills, agrégalo a `profile.yaml` para subir tu baseline futuro. |
| **`Match < 75`** | **Conviene ajustar:** prueba otra plantilla, sube un poco `FILL` o agrega evidencia real a `profile.yaml`. |

### Ponderación

Cuando existen tanto requisitos rastreados como palabras clave de la vacante:

- **70%** requisitos indispensables rastreados
- **20%** términos de la vacante presentes en el PDF
- **10%** términos usados dentro de ejemplos (resumen o viñetas)

Si faltan requisitos o palabras clave, se ajustan los pesos restantes. La comparación destaca las plantillas con mayor puntuación, indica si alcanzan la meta `FILL`, muestra evidencia desaprovechada del perfil y lista los términos puenteados a preparar para entrevistas.

> La puntuación mide alineación textual determinista entre PDF, perfil y vacante. No estima probabilidades de filtro ATS ni de entrevista.
