---
title: Creación de CVs
description: Genera CVs desde vacantes pegadas o títulos de rol, administra versiones por fecha y revisa la procedencia de cada PDF.
---

## Desde una vacante

Pasa la vacante desde el portapapeles o pégala interactivamente:

```sh
pbpaste | make cv
pbpaste | make cv COMPANY=Stripe TEMPLATE=engineering PROVIDER=anthropic
```

Sin pipe, `make cv` te pide pegar la descripción del puesto y cerrar con `EOF` en una línea propia. Si omites `COMPANY`, Cvelio pregunta en `/dev/tty` (incluso cuando stdin viene de un pipe) o deduce la empresa desde la vacante.

Cada vacante real analizada se agrega a `~/.config/cvelio/history.jsonl` (fuera del repo, por lo que `make clean` nunca la borra).

## Desde un título de rol (`ROLE=`)

Cuando solo tienes el nombre del puesto sin una descripción completa, usa `ROLE=` y opcionalmente `MARKET=`:

```sh
make cv ROLE="Senior Backend Developer" MARKET="LATAM hybrid"
make cv ROLE="QA Lead" MARKET="Mexico City onsite" LANGUAGE=Spanish COMPANY=roles
```

En modo `ROLE=`, Cvelio:

1. Busca vacantes pasadas similares en `~/.config/cvelio/history.jsonl` (ignorando palabras genéricas como *Senior* o *Engineer* cuando hay términos de dominio).
2. Agrega tecnologías y requisitos recurrentes de hasta 8 vacantes coincidentes.
3. Sintetiza una vacante realista anclada al año actual, mercado/modalidad e idioma antes de adaptar tu perfil.

Las ejecuciones sintéticas **no** se guardan en `history.jsonl`.

## Múltiples plantillas y reconstrucción individual

Cuando omites `TEMPLATE` y `PROVIDER`, Cvelio redacta las tres plantillas en paralelo (`corporate`, `engineering`, `academic`), repartiendo los proveedores con clave activa de forma aleatoria.

Para regenerar un solo estilo con un proveedor específico:

```sh
pbpaste | make cv COMPANY=Stripe TEMPLATE=engineering PROVIDER=gemini
```

## Estructura de salida y versionado por fecha

Los PDFs se guardan limpios (sin archivos `.tex`, `.aux` ni `.log`) en:

```text
~/Desktop/cvelio/<empresa>/<plantilla>/<tu-nombre>-<rol>.pdf
```

Cuando no indicas `COMPANY` en modo `ROLE=`, los PDFs se guardan en `~/Desktop/cvelio/roles/`. En servidores sin escritorio, Cvelio usa `~/cvelio/`. Puedes cambiar esta ruta con `OUT=`, `$CVELIO_OUT` o `output_dir` en `~/.config/cvelio/config.yaml`.

- **Primera compilación**: se guarda directamente en la carpeta de la plantilla.
- **Nombre reutilizado**: Cvelio mueve de forma atómica el PDF anterior a una subcarpeta con su fecha de modificación (`YYYY-MM-DD/`) y guarda el nuevo bajo la fecha local actual (`YYYY-MM-DD/` o `YYYY-MM-DD-2/`). Ambos conservan el mismo nombre de archivo.
- **Seguridad concurrente**: la publicación bloquea el directorio destino con `fcntl.flock`, preservando todos los PDFs incluso en ejecuciones simultáneas.
- **`FILE_ROLE`**: si una vacante nueva usa un título ligeramente distinto para la misma postulación, define `FILE_ROLE="Backend Engineer"` para mantener el nombre del archivo sin dejar de adaptar el CV al nuevo texto.

## Bitácora de procedencia

Cada PDF exitoso registra una línea en `<out>/.cvelio-builds.jsonl` (por defecto `~/Desktop/cvelio/.cvelio-builds.jsonl`, nunca dentro del PDF compartible) con:

- `generated_at` y hash `sha256` del contenido (permite ubicar el registro incluso tras renombrar el PDF)
- `published_as`, `template`, `provider`, `requested_model`
- `source` (`"posting"` o `"synthetic"`), `language`, `fill`
- `brief_provider` y `brief_requested_model` (en ejecuciones `ROLE=`)
