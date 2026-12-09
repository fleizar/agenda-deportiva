# Contexto para continuar Agenda Deportiva en una conversación nueva

Estado a 9 de diciembre de 2026, versión 1.1.0 de la app.

## Cómo empezar la conversación nueva

1. Abre una conversación nueva con Claude (Claude Code en la web, o el chat con GitHub conectado).
2. Pega este mensaje:

```text
Seguimos con mi app personal «Agenda Deportiva». Conecta el repositorio de GitHub
fleizar/agenda-deportiva con permiso de escritura, clónalo y lee, por este orden:
CLAUDE.md, docs/CONTEXTO-NUEVA-CONVERSACION.md, docs/PLAN.md, docs/FUENTES.md y
docs/DESDE-EL-MOVIL.md. Respeta las reglas de CLAUDE.md. Cuando lo tengas, resúmeme
en 5 líneas el estado y los pendientes, y espera a que te diga qué ajuste hacemos.
Trabaja en español de España y explícame los pasos para el móvil en listas numeradas.
```

3. Si Claude dice que no puede conectar el repositorio, enlaza GitHub en claude.ai › Ajustes › Conectores y vuelve a pedírselo.

## Qué es

App Android personal, al estilo de WOSTI, que responde a dos preguntas para cuatro entidades: cuándo juegan (hora peninsular) y dónde se ven en España (abierto o pago, confirmado o estimado).

- **Real Madrid:** fútbol masculino, primer equipo (LaLiga, Champions, Copa del Rey, Supercopa).
- **Alavés:** Deportivo Alavés de Vitoria, fútbol masculino, Primera. Nombre visible «Alavés». «Deportivo» nunca identifica al Alavés, porque el RC Deportivo también está en Primera.
- **Baskonia:** Liga Endesa, Copa ACB y Euroliga.
- **Carlos Alcaraz:** torneos ATP y exhibiciones.

Quedan fuera los equipos femeninos, los filiales y el Real Madrid de baloncesto.

## Arquitectura

- **Motor** (`motor/`, Python 3.12):
  - Lo ejecuta GitHub Actions (`motor.yml`). Lee futbolenlatv (la fuente de WOSTI), ESPN, el feed de la Euroliga, la EPG dobleM y, para las tablas, ESPN, la Euroliga, Wikipedia (Liga Endesa) y el ranking ATP de ESPN.
  - Publica `agenda.json` (contrato 1.2), `agenda.ics` y `estado.json` en la rama huérfana `datos`, con push forzado.
  - Guarda en `datos/cache/` resultados ya procesados, nunca páginas de terceros enteras.
  - Solo vuelve a consultar una fuente si su dato tiene más de 2 h 45 min (tablas 6 h, ATP 24 h). La EPG se pide con ETag.
- **App** (`app/`, Kotlin + Jetpack Compose):
  - Versiones fijas en CLAUDE.md. Sin Room, KSP ni Hilt.
  - Estilo Sonora Carbon (Material 3 Expressive, grafito, verde #35721E y turquesa).
  - Vistas Lista (línea de tiempo anclada en hoy), Calendario (15 días con scroll) y Tablas (clasificaciones y ATP).
  - Detalle de partido, avisos con WorkManager, tarjeta de Alcaraz, Ajustes completos, widget Glance e icono «Campo y reloj».
- **Compilación:** al hacer push en `app/`, «Construir APK» publica `AgendaDeportiva.apk` en la Release `apk`. El entorno de Claude no puede compilar Android.
- **Actualización:**
  - Sin refresco en segundo plano: la app descarga los datos al abrirse (si tienen más de 1 h), al tirar para recargar y con «Actualizar ahora».
  - Con un token del usuario guardado en la app (Ajustes › Actualizar desde el móvil), la app lanza el motor y descarga el resultado por la API de contenidos. También lo hace sola al abrirse si los datos tienen más de 3 h.

## Decisiones tomadas por el usuario

- Un solo repositorio público para motor y app.
- Iconos:
  - Escudos y logotipos de canal originales, que se descargan en el móvil (nunca se suben imágenes de terceros al repositorio).
  - Alcaraz siempre con su monograma, sin foto.
- **Horas:**
  - La guía de TV nunca mueve una hora fijada por futbolenlatv o por una fuente oficial; si discrepa, el partido sale «Hora estimada» con nota.
  - Si un partido está a más de 35 días, su hora es estimada aunque ya tenga canal.
- **Canales:**
  - Los de bares (LaLiga TV Bar, M+ #Vamos Bar) van ocultos en la Lista y aparecen en el detalle.
  - Mis plataformas: todas marcadas de fábrica.
- **Avisos:** 60 min antes para las 4 entidades.
- **Firma:** de momento, temporal (clave debug del ejecutor de Actions). Cada APK nuevo obliga a desinstalar el anterior. La clave fija queda para cuando la app esté madura. CLAUDE.md todavía menciona los secrets `KEYSTORE_B64`/`KEYSTORE_PASS`, pero no existen: el proxy de Claude no deja crearlos y hay que decidir con el usuario cómo hacerlo.

## Pendientes y problemas conocidos

1. **Cron de GitHub:** no dispara (solo una ejecución programada en día y medio). Hay tres caminos:
   - El usuario configura el disparador externo (`docs/DISPARADOR-CON-NAVEGADOR.md`).
   - Se usa el token en la app.
   - Se lanza a mano en Actions.
2. **Rama `muestras`:** pendiente de que el usuario la borre a mano (Code › Branches). El entorno de Claude no puede.
3. **Clave de firma fija:** pendiente.
4. **Liga Endesa:**
   - Su tabla sale de Wikipedia, cuya URL cambia cada temporada (`motor/config/clasificaciones.yaml`).
   - Los escudos ACB salen de `motor/config/escudos.yaml`.
   - El Real Ávila (Copa) no tiene escudo.
5. **Forma de los últimos 5 partidos:** ninguna fuente la da.
6. **Al empezar cada temporada:** revisar `derechos.yaml`, `excepciones.yaml` (partidos de ETB), los alias de patrocinador y la URL de Wikipedia.
7. **Pruebas en el móvil:** solo las hace el usuario. Claude no tiene emulador.

## Forma de trabajar con el usuario

- El usuario trabaja casi siempre desde el móvil: pasos numerados, cortos y con los nombres exactos de los menús de GitHub.
- Para cada cambio, sigue este orden: pruebas del motor (`pytest`), push, ejecución en Actions (lanzada con `gh api`) y comprobación del resultado publicado en `https://raw.githubusercontent.com/fleizar/agenda-deportiva/datos/agenda.json`.
- El entorno de Claude solo alcanza GitHub y los repositorios de paquetes. Las webs de las fuentes se prueban desde Actions (los flujos `sondeo*.yml` dejan muestras en la rama `muestras`).
- No tocar secrets ni ajustes del repositorio sin una autorización expresa del usuario en el chat.
