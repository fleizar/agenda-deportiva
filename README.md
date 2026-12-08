# Agenda Deportiva

App Android personal (Kotlin + Jetpack Compose) y motor de datos en Python que corre gratis en GitHub Actions. Responde a dos preguntas sobre cuatro entidades (Real Madrid, Deportivo Alavés, Kosner Baskonia y Carlos Alcaraz): **cuándo juegan** (hora peninsular) y **dónde se ve en España** (en abierto o de pago, confirmado o estimado).

El motor publica un único `agenda.json` en la rama `datos` cada 3 horas; la app lo descarga y lo guarda en el móvil. No hay servidor, VPS ni Docker.

## Estructura prevista

```
motor/               paquete Python (python -m motor)     [fase 1 en adelante]
app/                 proyecto Android                      [fase 4 en adelante]
.github/workflows/   sondeo.yml (fase 0), motor.yml, construir-apk.yml
.github/scripts/     scripts auxiliares del sondeo
docs/                PLAN.md, ESPECIFICACION-ORIGINAL.md, FUENTES.md
```

Ramas: `main` (código), `muestras` (volcado de la fase 0, se borrará en la fase 6) y, a partir de la fase 3, `datos` (salida del motor).

## Estado

**Fase 0 completada:** repositorio, flujo de sondeo (`sondeo.yml`) y muestras reales de cada fuente en la rama `muestras`; resultados en [docs/FUENTES.md](docs/FUENTES.md) (ids de ESPN, código de Euroliga, estructura HTML de futbolenlatv y EPG). Todavía no hay motor ni app: la siguiente es la fase 1 (motor: calendario).

Documentación: [plan por fases](docs/PLAN.md) · [especificación original](docs/ESPECIFICACION-ORIGINAL.md) · [fuentes de datos](docs/FUENTES.md).

Para regenerar las muestras: pestaña Actions, «Sondeo de fuentes (fase 0)», «Run workflow».
