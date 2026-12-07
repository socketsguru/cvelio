---
title: Política de brechas y comparación
description: Controla cómo se tratan las habilidades faltantes (FILL=0..1), entiende la marca de agua Pareto y lee la rúbrica determinista de comparación.
---

## Política de brechas (`FILL=0..1`)

Cvelio traduce el parámetro `FILL` en tres políticas explícitas:

| Rango `FILL` | Política | Comportamiento |
| --- | --- | --- |
| `0` – `0.24` | `strict` | Incluye únicamente hechos presentes de forma directa en tu perfil y evidencia. |
| `0.25` – `0.8` *(por defecto `0.8`)* | `adjacent` | Destaca experiencia transferible demostrada usando las herramientas reales que utilizaste y los resultados logrados. Las herramientas no respaldadas quedan fuera del CV y se marcan como `partial` en cobertura. |
| `0.81` – `1` | `free` | Genera un borrador aspiracional que agrega habilidades faltantes en resumen, viñetas y habilidades, registrando cada adición en `added`. |

Bajo **todas** las políticas, empresas, títulos de puesto, fechas, grados académicos, certificaciones y cifras provienen estrictamente de tu perfil.

### Bloqueo de redacción débil

Cvelio rechaza activamente fórmulas débiles como *"Familiar with"*, *"Familiarity with"*, *"Familiaridad con"*, *"Notions de"* o *"Grundkenntnisse in"* en categorías de habilidades, ítems y prosa. Bajo `strict` y `adjacent`, cualquier afirmación que el modelo declare en `added` se elimina de habilidades o se rechaza si aparece en el texto.

## Marca de agua Pareto (`FORCE=1`)

Cuando `FILL` supera `watermark_fill` (**`0.8`** por defecto, configurable en `~/.config/cvelio/config.yaml`), los PDFs generados incluyen una marca de agua diagonal **`DRAFT / UNVERIFIED CLAIMS`** para evitar enviar borradores aspiracionales por error.

Pasa `FORCE=1` después de revisar el resumen en terminal si deseas omitir la marca de agua:

```sh
pbpaste | make cv FILL=1 FORCE=1
```

## Comparación determinista de CVs

Al terminar cada ejecución, Cvelio extrae el texto real de cada PDF compilado (`pypdf`) y evalúa localmente todas las variantes contra la misma vacante — **sin ninguna llamada adicional a un LLM**:

- **Backed** cuenta términos de la vacante que aparecen en el PDF y en el perfil o sus evidencias. La comparación busca términos completos, ignora mayúsculas, admite plurales y excluye adiciones declaradas.
- **Examples** cuenta términos respaldados que aparecen en el resumen o en viñetas de experiencia.
- **Reqs** cuenta coincidencias completas (`2 pts`) y parciales (`1 pt`) de requisitos indispensables. `+N` indica cuántas son parciales.

### Ponderación

Cuando existen tanto requisitos rastreados como palabras clave de la vacante:

- **70%** requisitos indispensables rastreados
- **20%** términos respaldados de la vacante
- **10%** términos respaldados usados en ejemplos (resumen o viñetas)

Si faltan requisitos o palabras clave, se ajustan los pesos restantes. **Profile evidence ceiling** es el Match máximo que permite la rúbrica si el CV incluye todos los términos respaldados en ejemplos. **Evidence used** divide el Match entre ese máximo. La comparación destaca las plantillas con mayor puntuación e indica qué requisitos tienen evidencia que el CV desaprovechó o necesitan respaldo en el perfil.

`FILL` controla la política de redacción de forma independiente a las dos puntuaciones.

> La puntuación mide alineación textual determinista entre PDF, perfil y vacante. No estima probabilidades de filtro ATS ni de entrevista.
