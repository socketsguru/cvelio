---
title: Enriquecimiento con GitHub y LinkedIn
description: Recopila evidencia de tus repositorios de GitHub y publicaciones de LinkedIn sin editar profile.yaml.
---

`make enrich` recopila evidencia concreta de tus repositorios públicos y privados en GitHub, así como de tu perfil y publicaciones de LinkedIn. El resultado se guarda en archivos YAML independientes dentro de `~/.config/cvelio/evidence/` (`github.yaml`, `linkedin.yaml`).

Tu archivo maestro `profile.yaml` **nunca se modifica**. Puedes revisar, editar o borrar cualquier archivo de evidencia libremente.

## Ejecución

```sh
make enrich
make enrich ONLY=github
make enrich ONLY=linkedin LINKEDIN="https://www.linkedin.com/in/tu-usuario"
```

## Evidencia de GitHub

Cvelio consulta únicamente metadatos — descripciones, lenguajes, tópicos y extractos del README (hasta 2,500 caracteres por repositorio, hasta los 40 repositorios no-fork más recientes entre tu cuenta personal y organizaciones a las que perteneces, incluidos los archivados). **Nunca lee código fuente.**

Orden de resolución del token:

1. `GITHUB_TOKEN` (variable de entorno, `.env` o secreto `github` en AWS Parameter Store)
2. `gh auth token` (si tienes la CLI de GitHub instalada y autenticada)
3. `git credential fill` para `github.com` (modo no interactivo, `GIT_TERMINAL_PROMPT=0`)

Los repositorios se procesan en lotes de 5. Cvelio oculta los datos personales detectados y sustituye los nombres de repositorios privados por marcadores al consultar al modelo. El proveedor sigue recibiendo los metadatos técnicos y extractos filtrados del README. Cvelio restaura los nombres de los repositorios en `~/.config/cvelio/evidence/github.yaml`.

## Evidencia de LinkedIn

Obtiene tu perfil público y hasta 30 publicaciones recientes (excluyendo reposts) mediante actores de [Apify](https://apify.com) (`harvestapi~linkedin-profile-scraper` y `harvestapi~linkedin-profile-posts`).

- Define `APIFY_TOKEN` en tu entorno, `.env` o AWS Parameter Store.
- Agrega tu URL `linkedin.com/in/...` en `contact.links` dentro de `profile.yaml`, o pásala con `LINKEDIN=...`.
- La URL pública se usa para consultar Apify. Cvelio elimina nombres, usuarios, datos de contacto y campos de rastreo detectados antes de enviar los datos profesionales al modelo para generar `~/.config/cvelio/evidence/linkedin.yaml`.

## Inspección de archivos fuente

Usa `make show` para ver rutas exactas, líneas, tamaño en bytes y cantidad de vacantes guardadas:

```sh
make show           # lista rutas y tamaños
make show FULL=1    # imprime el texto combinado de perfil + evidencia
```
