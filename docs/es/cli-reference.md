---
title: Referencia de CLI y Makefile
description: Referencia completa de comandos Makefile, subcomandos cvelio, banderas y variables de entorno.
---

## Comandos del Makefile

| Comando | Propósito |
| --- | --- |
| `make help` | Muestra el resumen de comandos y opciones |
| `make init` | Configura preferencias, crea `profile.yaml` y ofrece enriquecer |
| `make init FROM="cv.pdf notas.md"` | Importa documentos existentes a `profile.yaml` (`FORCE=1` reemplaza) |
| `make enrich` | Actualiza evidencia de GitHub y LinkedIn en `~/.config/cvelio/evidence/` |
| `pbpaste \| make cv` | Adapta las 3 plantillas a partir de la vacante en portapapeles |
| `make cv ROLE="..." MARKET="..."` | Adapta desde un brief sintetizado usando tu historial SQLite local |
| `make report` | Consulta corridas guardadas, ganadores, modelos y scores (`ID=`, `COMPANY=`, `ROLE=` o `FILE=`) |
| `make show` | Lista rutas y tamaños de config, perfil, evidencia y base SQLite (`FULL=1` imprime el texto combinado) |
| `make templates` | Lista las plantillas LaTeX disponibles |
| `make doctor` | Verifica Tectonic, validez del perfil, ajustes, claves API y tokens opcionales |
| `make test` | Ejecuta pruebas unitarias, integración y E2E con reporte HTML de cobertura |
| `make clean` | Borra cachés, `.venv` y artefactos regenerables de `web/` y `docs-site/` (conserva tus CVs y `~/.config/cvelio/`) |

## Opciones de compilación

| Variable Make | Bandera CLI | Por defecto | Descripción |
| --- | --- | --- | --- |
| `COMPANY` | `-c`, `--company` | solicitado / inferido (`roles` en modo `ROLE=`) | Carpeta destino dentro del directorio de salida |
| `ROLE` | `--role` | ninguno | Título para el nombre del PDF. Si no se pega una vacante, se usa para sintetizar un brief. |
| `FILE_ROLE` | `--file-role` | `ROLE` o título inferido | Sobrescribe el puesto en el nombre del PDF |
| `MARKET` | `--market` | `Global / Remote` | Región, ciudad o modalidad para `ROLE=` |
| `TEMPLATE` | `-t`, `--template` | las 3 | `corporate`, `engineering` o `modern` |
| `PROVIDER` | `--provider` | aleatorio disponible | `anthropic`, `gemini` u `openrouter` |
| `MODEL` | `--model` | modelo del proveedor | Sobrescribe el nombre del modelo |
| `FILL` | `--fill` | `0.8` | Meta de match / política de brechas (`0` estricta, `0.01–0.8` cubre brechas hacia el objetivo, `>0.8` borrador aspiracional) |
| `FORCE=1` | `--force` | desactivado | Omite la marca de agua `DRAFT` cuando `FILL > watermark_fill` |
| `OVERWRITE=1` | `--overwrite` | desactivado | Sobrescribe el PDF existente en su lugar en vez de crear subcarpetas por fecha |
| `LANGUAGE` | `--lang` | `English` | Idioma del CV y del análisis |
| `PAGES` | `--pages` | defecto de plantilla (`2`) | Extensión objetivo (`1` o `2`) |
| `OUT` | `-o`, `--out` | `~/Desktop/cvelio` (fallback `~/cvelio`) | Directorio raíz de salida |
| `PROFILE` | `--profile` | `~/.config/cvelio/profile.yaml` | Ruta alternativa a `profile.yaml` |

La vacante enviada por stdin tiene prioridad sobre el brief, incluso si se indica `ROLE`. El nombre del PDF omite el sufijo de `MARKET` salvo que lo incluyas explícitamente en `FILE_ROLE`.

## Variables de entorno

| Variable | Propósito |
| --- | --- |
| `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | Claves API de los proveedores |
| `ANTHROPIC_MODEL`, `GEMINI_MODEL`, `OPENROUTER_MODEL`, `CVELIO_MODEL` | Overrides persistentes de modelos |
| `ANTHROPIC_BASE_URL`, `GEMINI_BASE_URL`, `OPENROUTER_BASE_URL` | URLs base personalizadas para endpoints API |
| `CVELIO_PROVIDER` | Proveedor por defecto en compilaciones de una variante |
| `CVELIO_PROFILE` | Ruta alternativa por defecto del perfil |
| `CVELIO_OUT` | Directorio raíz de salida por defecto |
| `CVELIO_SSM_PREFIX`, `CVELIO_SSM_REGION` | Overrides para lectura de secretos en AWS Parameter Store |
| `GITHUB_TOKEN`, `APIFY_TOKEN` | Tokens para `make enrich` |
| `XDG_CONFIG_HOME` | Directorio base de `cvelio/` (config, perfil, evidencia e historial) |
