---
title: Perfil maestro y privacidad
description: Cómo guarda profile.yaml tu trayectoria y cómo Cvelio protege tu identidad antes de llamar a los modelos.
---

Tu fuente de verdad profesional vive fuera del repositorio en `~/.config/cvelio/profile.yaml` (puedes cambiar la ruta con `PROFILE=ruta` o `CVELIO_PROFILE`). Al mantenerse fuera del repo, `make clean` nunca lo toca.

## Estructura de `profile.yaml`

Un perfil válido requiere `name` y al menos una entrada en `experience` o `education`.

```yaml
name: Ana Torres
headline: Senior Software Engineer
contact:
  email: ana@example.com
  phone: "+52 55 5555 0101"
  location: Guadalajara, México
  links:
    - github.com/anadev
    - linkedin.com/in/ana-torres
summary: Ingeniera backend enfocada en sistemas distribuidos en Go y Python.
experience:
  - company: Rutalia
    title: Tech Lead
    start: Mar 2022
    end: Presente
    highlights:
      - Diseñó microservicios en Go y APIs REST para 40k req/min.
    tech: [Go, PostgreSQL, Docker]
education:
  - school: UNAM
    degree: Ingeniería en Computación
    end: "2018"
skills:
  Lenguajes: [Go, Python, Rust]
private_values:
  - Proyecto Interno Norte
notes:
  - Indicar siempre si una certificación está vencida.
```

## Importación desde documentos existentes

Puedes crear o regenerar `profile.yaml` a partir de PDFs, archivos de texto o notas Markdown:

```sh
make init FROM="cv-anterior.pdf linkedin.txt" FORCE=1
```

Cvelio lee el encabezado localmente (`pypdf` para PDF) y envía al proveedor configurado el texto filtrado. Restaura el nombre y el contacto en el YAML en tu equipo. Si el encabezado no permite identificar el nombre, usa `CVELIO_IMPORT_NAME="Tu Nombre" make init FROM="cv-anterior.pdf"` o `cvelio init --name "Tu Nombre" cv-anterior.pdf`. El nombre y los nombres de archivo se quedan en tu equipo.

## Redacción local de identidad

Durante `make cv`, Cvelio mantiene tus datos personales en tu equipo:

1. **Eliminados antes de enviar al LLM**: `name`, `contact` y `private_values` se retiran del perfil serializado.
2. **Enmascarados en todo el perfil y evidencia**:
   - Tu nombre, ubicación, correo, teléfono (incluyendo variantes con guiones, paréntesis o espacios para números de 7+ dígitos) y URLs de contacto.
   - Usuarios extraídos automáticamente de `github.com/<usuario>` y `linkedin.com/in/<usuario>`.
   - Cualquier correo electrónico adicional presente en el perfil o la evidencia.
   - Cada cadena listada en `private_values` (clientes confidenciales, nombres clave internos, etc.).
3. **Reinyectados localmente**: el modelo redacta usando `"Candidate"` y lista de contacto vacía; Cvelio restaura tu `name` y `contact` reales en tu máquina justo antes de compilar con LaTeX.

El filtro también cubre `make init`, `make enrich`, las vacantes pegadas, el historial y los borradores enviados para recorte. El enriquecimiento de GitHub conserva la evidencia técnica de repositorios privados y usa marcadores para sus nombres al consultar al modelo. Las empresas, fechas y otros datos profesionales pueden identificarte indirectamente. Para que el filtro reconozca nombres alternativos o cadenas confidenciales escritas en texto libre, agrégalas a `private_values`.
