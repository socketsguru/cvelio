---
title: Arquitectura y pruebas
description: Cómo procesa Cvelio perfiles, aísla datos personales, compila PDFs y valida todo con 99% de cobertura.
---

## Flujo de compilación

```mermaid
flowchart TD
    P["profile.yaml + evidence/*.yaml"] --> R["Redacción local de PII"]
    J["Vacante o brief ROLE="] --> T["Redacción paralela con LLM"]
    R --> T
    T --> V["Normalización y reglas de redacción"]
    V --> I["Restauración local de nombre y contacto"]
    I --> L["Ajuste tipográfico con Tectonic"]
    L --> Pub["Publicación versionada con flock"]
    Pub --> Cmp["Comparación determinista de PDFs"]
```

## Módulos principales

- **`src/cvelio/cli.py`** — CLI, prompts interactivos (`init`, `enrich`, `build`, `show`, `templates`, `doctor`), ejecución en paralelo de variantes y bitácora de procedencia.
- **`src/cvelio/profile.py`** — Validación de `profile.yaml`, importación de PDFs/texto (`pypdf`) y redacción local de identidad (`for_tailoring`).
- **`src/cvelio/enrich.py`** — Paginación y metadatos de GitHub REST, obtención de perfil y publicaciones de LinkedIn vía Apify, poda de JSON, digestión en lotes y carga de evidencia.
- **`src/cvelio/llm.py`** — Clientes HTTP sin SDK para Anthropic, Gemini y OpenRouter con reintentos y extracción tolerante de JSON.
- **`src/cvelio/tailor.py`** — Prompts, políticas de brechas, síntesis de briefs para `ROLE=`, normalización, validación de redacción débil y recorte.
- **`src/cvelio/render.py`** — Escape de LaTeX, generación de documentos, compilación con Tectonic, ciclo de ajuste tipográfico y publicación atómica con `fcntl.flock`.
- **`src/cvelio/report.py`** — Coincidencia determinista por término completo, auditoría de términos no verificados, reportes Markdown y rúbrica comparativa entre PDFs.
- **`src/cvelio/history.py`** — Bitácoras JSONL seguras ante concurrencia para análisis de vacantes (`history.jsonl`) y procedencia (`.cvelio-builds.jsonl`), más emparejamiento de roles.
- **`src/cvelio/config.py`** — Configuración de usuario (`~/.config/cvelio/config.yaml`), secretos en AWS SSM Parameter Store y resolución en cascada del token de GitHub.

## Pruebas y cobertura

Ejecuta la suite completa (unitarias, integración y E2E en subproceso con un servidor HTTP local) y genera el reporte HTML de cobertura de líneas y ramas:

```sh
make test
```

Ejecuta cada nivel por separado:

```sh
make test TEST_ARGS="-m unit"
make test TEST_ARGS="-m integration"
make test TEST_ARGS="-m e2e"
```

Las pruebas viven organizadas por módulo en `tests/` (`test_cli.py`, `test_cli_e2e.py`, `test_config.py`, `test_enrich.py`, `test_history.py`, `test_llm.py`, `test_profile.py`, `test_render.py`, `test_report.py`, `test_tailor.py`) con aislamiento automático de caché en `tests/conftest.py`.
