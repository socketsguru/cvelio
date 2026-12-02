---
title: Documentación de Cvelio
description: Convierte un solo perfil profesional local en CVs en PDF con LaTeX hechos a medida para cada vacante.
---

Cvelio transforma un único perfil profesional (`~/.config/cvelio/profile.yaml`) en currículums PDF hechos con LaTeX, listos para enviar y adaptados a cada vacante o rol objetivo.

## Flujo principal

1. **[Inicio rápido](/es/quickstart/)** — Instala `uv` y Tectonic, ejecuta `make init` y genera tu primer CV.
2. **[Perfil maestro y privacidad](/es/profile/)** — Registra tu trayectoria una sola vez; Cvelio redacta tus datos personales antes de llamar a cualquier modelo y los restaura localmente al renderizar.
3. **[Enriquecimiento con GitHub y LinkedIn](/es/enrichment/)** — Extrae metadatos de repositorios, READMEs y publicaciones de LinkedIn en archivos `evidence/*.yaml` independientes sin modificar tu perfil.
4. **[Creación de CVs](/es/building/)** — Pega una vacante (`pbpaste | make cv`) o sintetiza requisitos a partir del nombre del puesto (`make cv ROLE="..." MARKET="..."`).
5. **[Plantillas y ajuste de páginas](/es/templates/)** — Composición en Latin Modern con los estilos `corporate`, `engineering` y `academic`, más ajuste automático de fuente y márgenes.
6. **[Política de brechas y comparación](/es/gap-policy/)** — Controla cómo se presentan habilidades transferibles (`FILL=0..1`), marca de agua en borradores y puntuación determinista local.

## Referencia

- **[Proveedores y secretos](/es/providers/)** — Configura `anthropic`, `gemini` y `openrouter` por variables de entorno, `.env` o AWS Parameter Store.
- **[Arquitectura y pruebas](/es/architecture/)** — Explora el flujo completo, la frontera local de privacidad y la suite de pruebas.
- **[Referencia de CLI y Makefile](/es/cli-reference/)** — Lista completa de comandos, banderas, variables de entorno y diagnóstico (`make doctor`).
