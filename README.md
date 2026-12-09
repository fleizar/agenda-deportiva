# Agenda Deportiva

App Android personal (Kotlin + Jetpack Compose) y motor de datos en Python que corre gratis en GitHub Actions. Responde a dos preguntas sobre cuatro entidades (Real Madrid, Deportivo Alavés, Kosner Baskonia y Carlos Alcaraz): **cuándo juegan** (hora peninsular) y **dónde se ve en España** (en abierto o de pago, confirmado o estimado).

El motor publica un único `agenda.json` en la rama `datos` cada hora (cada fuente se descarga como mucho cada 2 h 45 min); la app lo descarga y lo guarda en el móvil. No hay servidor, VPS ni Docker.

## Estructura prevista

```
motor/               paquete Python (python -m motor)     [fases 1 y 2 completadas: calendario y canales]
app/                 proyecto Android                      [fase 4 en adelante]
.github/workflows/   sondeo.yml (fase 0), motor.yml, construir-apk.yml
.github/scripts/     scripts auxiliares del sondeo
docs/                PLAN.md, ESPECIFICACION-ORIGINAL.md, FUENTES.md
```

Ramas: `main` (código), `datos` (salida del motor) y, solo cuando se regenera con los sondeos, `muestras` (volcado de las fuentes; hay que borrarla a mano al terminar la fase 6, ver [DESDE-EL-MOVIL.md](docs/DESDE-EL-MOVIL.md)).

## Estado

**Fases 1 a 3 completadas:** motor de calendario (ESPN, Euroliga y fechas de futbolenlatv, fusión y reglas de derechos) y de canales (EPG de dobleM, catálogo `canales.yaml`, emparejamiento y excepciones manuales). El flujo `motor.yml` publica `agenda.json` cada hora en la rama `datos` ([agenda.json](https://raw.githubusercontent.com/fleizar/agenda-deportiva/datos/agenda.json)). Todavía sin app (fase 4).

**Fase 4 (app base, lista, calendario y detalle):** proyecto Android en `app/` (Compose, Material 3, tema Sonora Carbon). `construir-apk.yml` compila y publica el APK en [Releases](https://github.com/fleizar/agenda-deportiva/releases/tag/apk) como `AgendaDeportiva.apk` (con cambios en `app/` o a mano). Firma: con los secrets `KEYSTORE_B64` y `KEYSTORE_PASS` usa el keystore fijo (alias `agenda`); sin ellos firma con la clave debug del ejecutor y lo indica en el resumen. El keystore se genera con `keytool` fuera del repositorio y nunca se sube.

**Fase 4b (clasificaciones):** contrato 1.2 con `standings` (LaLiga y Champions de ESPN, Euroliga del feed oficial, Liga Endesa de Wikipedia) y `atp_ranking` (ESPN), más la posición de los dos equipos en cada partido de liga. Cada fuente tiene su lector, su caché en `datos/cache/` (tablas cada 6 h como máximo, ATP cada 24 h) y su estado en `sources`; configuración en `motor/config/clasificaciones.yaml`. La app añade la vista «Tablas», la cápsula de posición en cada partido y la posición bajo cada escudo en el detalle.

**Tarea 4c (escudos de la Liga ACB):** `motor/config/escudos.yaml` da respaldo de escudos (Euroliga / Eurocup, TheSportsDB y futbolenlatv, por ese orden) a los equipos cuyo logo no traen ESPN ni la Euroliga; se rellena en las filas de `standings` y en los eventos.

**Fase 5 (app completa):** avisos con WorkManager (un trabajo por partido, sin alarmas exactas; al saltar hace una descarga rápida para mostrar el canal y la hora vigentes), sección de tenis, Ajustes completos y tema claro revisado. No hay refresco periódico en segundo plano: los datos se descargan al abrir la app (si tienen más de 1 h), al tirar para recargar y con «Actualizar ahora».

Fase 0 (sondeo de fuentes): [docs/FUENTES.md](docs/FUENTES.md), con las decisiones tomadas tras ella.

**Fase 6 (extras y entrega, versión 1.0.0):** `agenda.ics` en la rama `datos` (suscripción desde Google Calendar con un botón en Ajustes), widget «Próximo partido» 4x2 con Jetpack Glance 1.1.1, tarjeta «Activa los avisos» en la Lista con el estado «N avisos programados» en Ajustes, y [guía de uso desde el móvil](docs/DESDE-EL-MOVIL.md).

**Versión 1.1.0 (actualizar desde el móvil):** con un token fine-grained de GitHub (Actions lectura/escritura, Contents solo lectura) guardado cifrado en el AndroidKeyStore, la app lanza `motor.yml` (o espera a la ejecución en curso), sondea hasta que termina y descarga `agenda.json` con la API de contenidos. Al abrir con datos de más de 3 h lo hace sola. Ver [DESDE-EL-MOVIL.md](docs/DESDE-EL-MOVIL.md).

Documentación: [guía desde el móvil](docs/DESDE-EL-MOVIL.md) · [plan por fases](docs/PLAN.md) · [especificación original](docs/ESPECIFICACION-ORIGINAL.md) · [fuentes de datos](docs/FUENTES.md).

## Motor

```
pip install -r motor/requirements-dev.txt
python -m pytest
python -m motor --sin-red --muestras motor/tests/muestras --salida dist/
```

Sin `--sin-red` el motor descarga las fuentes (User-Agent propio, 2 s entre peticiones al mismo dominio). `--ahora 2026-12-08T17:00:00Z` fija la fecha de referencia para resultados reproducibles. La salida (`dist/agenda.json`, `dist/agenda.ics`, `dist/estado.json`) no se sube al repositorio.

Configuración (sin tocar Python): `motor/config/entidades.yaml` (alias y exclusiones), `canales.yaml` (lista blanca de canales y ids de las guías), `derechos.yaml` (reglas de derechos) y `excepciones.yaml` (partidos de ETB, correcciones de hora y partidos manuales).

Prueba con la guía entera de dobleM (95 MB, no se guarda en el repositorio): `AGENDA_EPG_COMPLETA=guiatv.xml.gz python -m pytest motor/tests/test_emparejar.py`.

Producción (`.github/workflows/motor.yml`): cron `23 * * * *` (UTC; futbolenlatv, ESPN y Euroliga solo se descargan si su dato guardado tiene más de 2 h 45 min, la guía de TV en cada ejecución) más ejecución manual (con `forzar` ignora el intervalo). Descarga la rama `datos` anterior como caché: un JSON compacto por fuente con su último resultado ya procesado (nunca el HTML, las respuestas de las API ni la guía de TV enteros, porque la rama es pública) y, para la guía de dobleM, el ETag / Last-Modified y solo sus programas filtrados; si una fuente falla se reutiliza ese resultado (72 h como máximo) y queda con `ok: false` en `sources`, pasa `pytest`, ejecuta el motor, valida el JSON (`python -m motor.validar`), escribe el resumen en el panel de Actions (`python -m motor.resumen`) y sube la rama huérfana `datos`. Para simular la caída de una fuente: ejecución manual con `falla_fuente=futbolenlatv` (o la variable `FALLA_FUENTE`). `reactivar.yml` vuelve a activar `motor.yml` una vez al mes.

Para regenerar las muestras de las fuentes (la rama `muestras` se borra al cerrar el proyecto): pestaña Actions, «Sondeo de fuentes (fase 0)», «Run workflow».
