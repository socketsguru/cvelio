---
title: Arquitectura y pruebas
description: Cómo procesa Cvelio perfiles, aísla datos personales, compila PDFs y valida todo con 99% de cobertura.
---

## Flujo de compilación

```mermaid
flowchart TD
    subgraph LOCAL_IN["1 · Fuentes locales (~/.config/cvelio/)"]
        P[("profile.yaml\n+ evidence/*.yaml")]:::store
        H[("cvelio.db\n(SQLite)")]:::store
        J(["Vacante o brief ROLE="]):::input
    end

    subgraph PRIVACY["2 · Frontera local de privacidad"]
        R{{"Redacción local de PII\noculta nombre, contacto, handles -> [withheld]"}}:::privacy
    end

    subgraph MODEL["3 · Capa de modelos externos (sin PII)"]
        T["Redacción paralela con LLM\nAnthropic · Gemini · OpenRouter"]:::llm
        V("Normalización JSON\n+ Bloqueo de redacción débil"):::validate
    end

    subgraph RENDER["4 · Composición LaTeX, ajuste y auditoría"]
        I{{"Restauración local de identidad"}}:::privacy
        L[["Motor Tectonic LaTeX\nPDF en Latin Modern"]]:::render
        FIT{"¿Cabe en las páginas?"}:::decision
        S("Pasada de recorte\nmáx. 2x, anónima"):::trim
        PUB[("Publicación atómica con flock\n~/Desktop/cvelio/empresa/plantilla/*.pdf")]:::output
        CMP(["Comparación determinista de PDFs\n70% Req · 20% Keywords · 10% Ejemplos\n-> Guardado en cvelio.db"]):::output
    end

    P ==> R
    H -. "historial para ROLE=" .-> J
    J ==> T
    R ==>|"texto redactado"| T
    T ==> V
    V ==> I
    I ==> L
    L --> FIT
    FIT -. "No · ajusta/recorta" .-> S
    S -.-> I
    FIT ==>|"Sí · ajuste limpio"| PUB
    PUB ==>|"extracción pypdf"| CMP

    classDef store fill:#272017,stroke:#F59E0B,color:#FEF3C7,stroke-width:1.8px
    classDef input fill:#1E2436,stroke:#60A5FA,color:#DBEAFE,stroke-width:1.8px
    classDef privacy fill:#38161E,stroke:#F43F5E,color:#FFE4E6,stroke-width:2px
    classDef llm fill:#1F1D36,stroke:#A78BFA,color:#EDE9FE,stroke-width:1.8px
    classDef validate fill:#1B2632,stroke:#38BDF8,color:#E0F2FE,stroke-width:1.6px
    classDef render fill:#16292B,stroke:#2DD4BF,color:#CCFBF1,stroke-width:1.8px
    classDef decision fill:#2E2216,stroke:#FB923C,color:#FFEDD5,stroke-width:1.8px
    classDef trim fill:#2A1F2D,stroke:#E879F9,color:#FAE8FF,stroke-width:1.5px,stroke-dasharray:4 3
    classDef output fill:#132A20,stroke:#34D399,color:#D1FAE5,stroke-width:2px
```

## Módulos principales

- **`src/cvelio/cli.py`** — CLI, prompts interactivos (`init`, `enrich`, `build`, `report`, `show`, `templates`, `doctor`), ejecución en paralelo de variantes y registro en SQLite.
- **`src/cvelio/profile.py`** — Validación de `profile.yaml`, importación de PDFs/texto (`pypdf`) y redacción local de identidad (`for_tailoring`).
- **`src/cvelio/enrich.py`** — Paginación y metadatos de GitHub REST, obtención de perfil y publicaciones de LinkedIn vía Apify, poda de JSON, digestión en lotes y carga de evidencia.
- **`src/cvelio/llm.py`** — Clientes HTTP sin SDK para Anthropic, Gemini y OpenRouter con reintentos y extracción tolerante de JSON.
- **`src/cvelio/tailor.py`** — Prompts, políticas de brechas, síntesis de briefs para `ROLE=`, normalización, validación de redacción débil y recorte.
- **`src/cvelio/render.py`** — Escape de LaTeX, generación de documentos, compilación con Tectonic, ciclo de ajuste tipográfico y publicación atómica con `fcntl.flock`.
- **`src/cvelio/report.py`** — Coincidencia determinista por término completo, auditoría de términos no verificados, reportes Markdown y rúbrica comparativa entre PDFs.
- **`src/cvelio/history.py`** — Base SQLite local en modo WAL (`~/.config/cvelio/cvelio.db`) para análisis de vacantes, corridas comparativas, PDFs con scores/modelos/SHA-256 y emparejamiento de roles.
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
