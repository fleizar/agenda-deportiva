# Agenda Deportiva

App Android personal (Kotlin + Jetpack Compose) y motor de datos en Python que corre gratis en GitHub Actions. Responde a dos preguntas sobre cuatro entidades (Real Madrid, Deportivo Alavés, Kosner Baskonia y Carlos Alcaraz): **cuándo juegan** (hora peninsular) y **dónde se ve en España** (en abierto o de pago, confirmado o estimado).

El motor publica un único `agenda.json` en la rama `datos` cada 3 horas; la app lo descarga y lo guarda en el móvil. No hay servidor, VPS ni Docker.

## Estructura prevista

```
motor/               paquete Python (python -m motor)     [fase 1 completada: calendario]
app/                 proyecto Android                      [fase 4 en adelante]
.github/workflows/   sondeo.yml (fase 0), motor.yml, construir-apk.yml
.github/scripts/     scripts auxiliares del sondeo
docs/                PLAN.md, ESPECIFICACION-ORIGINAL.md, FUENTES.md
```

Ramas: `main` (código), `muestras` (volcado de la fase 0, se borrará en la fase 6) y, a partir de la fase 3, `datos` (salida del motor).

## Estado

**Fase 1 completada:** motor de calendario (ESPN, Euroliga y fechas de futbolenlatv, fusión y reglas de derechos). Todavía sin canales confirmados por EPG (fase 2), sin flujo de producción (fase 3) ni app (fase 4).

Fase 0 (sondeo de fuentes): [docs/FUENTES.md](docs/FUENTES.md), con las decisiones tomadas tras ella.

Documentación: [plan por fases](docs/PLAN.md) · [especificación original](docs/ESPECIFICACION-ORIGINAL.md) · [fuentes de datos](docs/FUENTES.md).

## Motor

```
pip install -r motor/requirements-dev.txt
python -m pytest
python -m motor --sin-red --muestras motor/tests/muestras --salida dist/
```

Sin `--sin-red` el motor descarga las fuentes (User-Agent propio, 2 s entre peticiones al mismo dominio). `--ahora 2026-12-08T17:00:00Z` fija la fecha de referencia para resultados reproducibles. La salida (`dist/agenda.json`, `dist/estado.json`) no se sube al repositorio.

Para regenerar las muestras de las fuentes: pestaña Actions, «Sondeo de fuentes (fase 0)», «Run workflow».
