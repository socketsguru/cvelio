---
title: Inicio rápido
description: Instala los requisitos, inicializa tu perfil y genera tu primer CV en PDF a medida.
---

## Requisitos

- **[uv](https://docs.astral.sh/uv/)** (administra Python 3.10+ automáticamente)
- **GNU Make**
- **[Tectonic](https://tectonic-typesetting.github.io)** — motor moderno de XeTeX/LaTeX para compilar PDFs en Latin Modern (en macOS: `brew install tectonic`)
- Al menos una clave API de LLM: `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` u `OPENROUTER_API_KEY`

## 1. Clona y verifica el entorno

```sh
git clone https://github.com/socketsguru/cvelio.git
cd cvelio
make doctor
```

`make doctor` revisa Tectonic, tu perfil, archivos de evidencia, configuración, proveedores LLM disponibles y tokens opcionales de GitHub/Apify.

## 2. Configura preferencias y perfil

Importa un currículum o notas existentes (PDF, TXT o Markdown):

```sh
make init FROM="cv.pdf notas.md"
```

O pega tus notas de carrera de forma interactiva y termina escribiendo `EOF` en una línea sola:

```sh
make init
```

`make init` te guía paso a paso:

- **Voz**: `implied` (sin pronombres, por defecto) o `first` (primera persona en el resumen).
- **Género gramatical**: opcional, usado solo cuando el idioma requiere concordancia (por ejemplo *Ingeniero* / *Ingeniera*).
- **Almacenamiento de claves API**: omite si usas variables de entorno o `.env`, o indica un prefijo de AWS Parameter Store.
- **Perfil y enriquecimiento**: guarda `~/.config/cvelio/profile.yaml` y ofrece recopilar evidencia de GitHub/LinkedIn si detecta tokens.

## 3. Genera tu primer CV a medida

Copia una vacante al portapapeles y pásala directo a Cvelio:

```sh
pbpaste | make cv COMPANY=Stripe
```

O genera un CV a partir de un rol genérico sin vacante:

```sh
make cv ROLE="Senior Backend Engineer" MARKET="LATAM hybrid"
```

Si omites `TEMPLATE` y `PROVIDER`, Cvelio redacta las tres plantillas (`corporate`, `engineering`, `modern`), compila PDFs limpios en `~/Desktop/cvelio/<empresa>/<plantilla>/` y muestra una tabla comparativa determinista en tu terminal.
