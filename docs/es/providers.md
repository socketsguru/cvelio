---
title: Proveedores y secretos
description: Configura claves de Anthropic, Google Gemini y OpenRouter, overrides de modelos e integración con AWS Parameter Store.
---

Cvelio usa clientes HTTP ligeros con la biblioteca estándar de Python (`urllib.request`), sin SDKs de terceros para LLMs.

## Proveedores soportados

| Proveedor | Variable de clave API | Modelo por defecto | Override de URL base |
| --- | --- | --- | --- |
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | `ANTHROPIC_BASE_URL` |
| `gemini` | `GEMINI_API_KEY` | `gemini-3.8-flash` | `GEMINI_BASE_URL` |
| `openrouter` | `OPENROUTER_API_KEY` | `anthropic/claude-opus-5.5` | `OPENROUTER_BASE_URL` |

Al indicar `PROVIDER=anthropic` (o `gemini` / `openrouter`), Cvelio selecciona automáticamente el modelo por defecto de ese proveedor.

## Precedencia de modelos y proveedores

**Selección de modelo** (gana lo más específico):

1. Argumento explícito `MODEL=` / `--model`
2. `<PROVEEDOR>_MODEL` (p. ej., `OPENROUTER_MODEL`, `ANTHROPIC_MODEL`, `GEMINI_MODEL`)
3. `CVELIO_MODEL`
4. Modelo por defecto del proveedor

**Selección de proveedor** (en ejecuciones de una sola variante):

1. Argumento explícito `PROVIDER=` / `--provider`
2. `CVELIO_PROVIDER`
3. Primer proveedor configurado en orden: `anthropic` → `gemini` → `openrouter`

## Reintentos y manejo de errores

Los errores HTTP transitorios (`429`, `500`, `502`, `503`, `529`) se reintentan automáticamente hasta dos veces (`4s`, `8s`). Las respuestas con JSON inválido se reintentan una vez. Los errores HTTP terminales (como `401` clave inválida o `402` sin créditos) fallan de inmediato sin perder tiempo; en compilaciones multi-plantilla, las variantes exitosas de otros proveedores siguen compilandose y comparándose.

## Almacenamiento de claves API

Los secretos se resuelven en este orden:

1. **Entorno de tu shell** o archivo **`.env`** local en el directorio de trabajo (las variables ya definidas en el shell nunca se sobrescriben)
2. **Sección `env:`** en `~/.config/cvelio/config.yaml`
3. **AWS Systems Manager Parameter Store** (configurado en `make init` o mediante `CVELIO_SSM_PREFIX` / `CVELIO_SSM_REGION`)

Ejemplo de `~/.config/cvelio/config.yaml`:

```yaml
voice: implied
gender: neutral
watermark_fill: 0.8
aws_ssm:
  prefix: /myteam/keys
  region: us-east-1
  names:
    anthropic: anthropic
    gemini: gemini
    openrouter: openrouter
    apify: apify
env:
  OPENROUTER_MODEL: "anthropic/claude-opus-5.5"
```
