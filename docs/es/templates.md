---
title: Plantillas y ajuste de páginas
description: Conoce las plantillas LaTeX corporate, engineering y modern y cómo Cvelio ajusta tus CVs al número de páginas objetivo.
---

Las tres plantillas se compilan con **Tectonic** usando la tipografía **Latin Modern** por defecto de `fontspec`, enlaces clicables (`mailto:` y `https://`) y escape estricto de LaTeX (`# $ % & _ { } ~ ^ \`) para que el texto del modelo nunca pueda ejecutar comandos LaTeX.

## Plantillas disponibles

| Plantilla | Extensión base | Tamaño base | Estilo visual y de redacción |
| --- | --- | --- | --- |
| `corporate` *(por defecto)* | 2 páginas | 10.5 pt | Encabezado serif centrado, tinta negra, títulos en mayúsculas con línea divisoria y márgenes `.72in`. Tono formal enfocado en escala, confiabilidad, cumplimiento y coordinación entre equipos. |
| `engineering` | 2 páginas | 10.5 pt | Encabezado alineado a la izquierda en tinta `#111827`, líneas slate `#334155`, márgenes compactos `.68in`. Tono directo y de alta señal centrado en arquitectura, métricas de latencia/confiabilidad y proyectos entregados. |
| `modern` | 2 páginas | 10 pt | Tipografía limpia Latin Modern Sans-Serif, acentos en azul marino `#0F4C81` y márgenes `.70in`. Tono ágil orientado a resultados de producto, clientes e impacto en startups y equipos de IA. |

Consulta la lista en cualquier momento con:

```sh
make templates
```

Puedes ajustar la extensión con `PAGES=1` o `PAGES=2`, y el idioma con `LANGUAGE=Spanish` (o cualquier otro idioma).

## Ajuste automático de páginas

Cvelio evita saltos incómodos a una página extra o últimas páginas casi vacías mediante dos etapas:

### 1. Ajuste tipográfico (sin recortar contenido)

Si el primer PDF compilado supera el objetivo de páginas — o si la última página tiene menos del 15% del promedio de palabras de las páginas anteriores — `render.build_pdf()` prueba tipografía progresivamente más compacta:

1. `-0.5 pt` de tamaño de fuente
2. `-1.0 pt` de tamaño de fuente
3. `-1.0 pt` de tamaño de fuente + márgenes ajustados (`.65in × .55in`)

Cada compilación corre en un directorio temporal y un archivo `.fit`, de modo que un fallo nunca daña un PDF previo.

### 2. Recorte asistido por modelo (solo si sigue excediendo el límite)

Si el ajuste tipográfico no alcanza (`built.fits == False`), Cvelio ejecuta hasta dos pasadas de recorte (`92%` y luego `80%` del cupo estimado de palabras), preservando todos los puestos y viñetas clave mientras elimina detalles de menor impacto. Tu identidad personal permanece retirada durante el recorte y se restaura localmente en cada renderizado.
