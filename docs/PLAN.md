# Agenda Deportiva · Plan de implementación Android

Dec 8, 2026 · @Gonzalo

## Resumen y decisiones

**Agenda Deportiva** será una app Android nativa (Kotlin + Jetpack Compose, misma base que Portadas del Día) que lee un único `agenda.json` generado cada 3 horas por un motor en Python que corre gratis en GitHub Actions. No hay servidor, VPS ni Docker: el «backend» de la especificación es un trabajo programado de GitHub y la «API REST» es un fichero estático en una rama del repositorio.

Cubre cuatro entidades: Real Madrid (fútbol masculino, primer equipo), Deportivo Alavés (fútbol masculino, primer equipo), Kosner Baskonia (ACB y Euroliga) y Carlos Alcaraz (tenis, incluidas exhibiciones). Responde a dos preguntas: cuándo juegan, en hora peninsular, y dónde se ve en España, separando abierto de pago y confirmado de estimado.

**Cambios respecto a la especificación original** (motivados por lo verificado el 8 de diciembre de 2026):

| Tema | Especificación | Plan | Motivo |
| --- | --- | --- | --- |
| Backend | FastAPI + Docker + SQLite/PostgreSQL | Motor Python en GitHub Actions (cron) que publica JSON en una rama `datos` | Cero coste y cero mantenimiento; ya usas GitHub Actions para Portadas |
| Fuente principal de canales | XMLTV de epgshare01, open-epg y tdtchannels | futbolenlatv.es (la fuente de WOSTI) + EPG dobleM alojada en GitHub | futbolenlatv cubre los cuatro perfiles con dial de Movistar y Orange y 5-12 semanas de horizonte; la EPG dobleM incluye todos los canales M+, DAZN y ETB con unos 7 días de horizonte |
| Calendario fútbol | TheSportsDB | API pública de ESPN (sin clave) + futbolenlatv | TheSportsDB gratuito está muy limitado; ESPN da la temporada completa en UTC |
| Calendario ACB | acb.com | futbolenlatv /deporte/baloncesto | acb.com pinta las horas con JavaScript y no muestra canal |
| EITB | Domingos matinales en abierto | Lista cerrada de 5 partidos del Baskonia en ETB esta temporada, en un fichero de excepciones | ETB solo tiene 10 partidos ACB por temporada y su guía no nombra a los equipos |
| Almacenamiento en el móvil | Base de datos | El último `agenda.json` en disco + DataStore | Evita Room y KSP, que complican la compilación desde el móvil |

**Lo que se mantiene:** modelo de datos (con añadidos), agrupación Hoy / Mañana / Esta semana / Próximamente, filtros por entidad, etiquetas Confirmado / Estimado, tolerancia a fallos y refresco conservador.

**Cómo se construye:** igual que Portadas del Día. Sonnet 5.5 escribe el proyecto sin poder compilarlo, GitHub Actions compila el APK y lo publica en Releases para instalarlo desde el móvil. La diferencia es que aquí el mismo repositorio también ejecuta el motor de datos cada 3 horas.

## Temporada 2026/27 y derechos en España

Las cuatro entidades siguen en las competiciones previstas y el mapa de derechos de la especificación es correcto en lo esencial, con tres matices: ETB solo emite 5 partidos del Baskonia, Movistar ofrece 2 partidos ACB por jornada en su paquete básico y las exhibiciones de Alcaraz van por plataformas sueltas (Netflix, HBO Max, YouTube).

**Situación verificada:**

- **Alavés** está en Primera 2026/27: abrió LaLiga ante el Getafe en Mendizorroza y cierra en Cornellà ([Gasteiz Hoy](https://www.gasteizhoy.com/alaves-calendario-laliga-26-27/)). Ojo: el **RC Deportivo** también está en Primera (Deportivo - Alavés, 16/05/2027), así que la palabra «Deportivo» nunca sirve para identificar al Alavés.
- **Baskonia** juega Euroliga 2026/27 como «Kosner Baskonia», con 20 equipos y Final Four en Abu Dabi del 28 al 30 de mayo ([Flashscore](https://www.flashscore.es/noticias/baloncesto-euroliga-calendario-completo-26-27-todo-lo-que-debes-saber/x08SPL5b/), [Gasteiz Hoy](https://www.gasteizhoy.com/baskonia-euroliga-calendario-2026-2027/)).
- **Real Madrid** juega LaLiga, Champions, Copa del Rey y Supercopa. Hoy la guía muestra Arsenal - Real Madrid de Champions el 9/12 a las 21:00.
- **Alcaraz** cerró su temporada el 29 de noviembre y vuelve con exhibiciones antes del Open de Australia 2027, cuya final masculina es el 31 de enero ([Tennis365](https://www.tennis365.com/tennis-news/carlos-alcarazs-plans-before-2027-australian-open-exhibition-events), [Sky Sport](https://sport.sky.de/a/12779566)). Ya figuran en futbolenlatv: exhibición en São Paulo el 12/12 (canal por confirmar), semifinal del Six Kings Slam el 28/12 (Netflix) y dos exhibiciones en Melbourne el 12 y 14/01 (HBO Max).

**Derechos de emisión en España, temporada 2026/27:**

| Competición | Titular | En abierto | Fuente |
| --- | --- | --- | --- |
| LaLiga EA Sports | Movistar Plus+ (5 partidos por jornada y 3 jornadas completas), DAZN (5 por jornada); Movistar y Orange lo ofrecen todo | 1 partido por jornada en Teledeporte y DAZN gratis | [Roams](https://roams.es/actualidad/telefonia/movistar-plus-dazn-orange-tv-teledeporte-canales-laliga-2026-27/), [Selectra](https://selectra.es/internet-telefono/noticias/dazn-5-partidos-por-jornada-que-te-pierdes) |
| Champions League | Movistar Plus+ (M+ Liga de Campeones) | Solo la final | [Xataka Móvil](https://www.xatakamovil.com/multimedia/todo-futbol-que-puedes-ver-gratis-temporada-2026-2027) |
| Copa del Rey | RTVE tiene los derechos; Movistar emite casi todo | Algunos partidos en La 1 / Teledeporte | [Xataka Móvil](https://www.xatakamovil.com/multimedia/oficial-sabemos-donde-podremos-ver-laliga-champions-temporada-2026-2027) |
| Supercopa de España | Movistar Plus+ en exclusiva | No | [Movistar Plus+ (PDF)](https://www.movistarplus.es/comunicacion/wp-content/uploads/2025/09/DEPORTE-Y-TV-2PB.pdf) |
| Liga Endesa y Copa ACB | DAZN (5 temporadas desde 2025); se distribuye en Movistar, Orange y Vodafone; Movistar da 2 partidos por jornada en su paquete básico (M+ Vamos) | 1 partido por jornada de DAZN; 5 partidos del Baskonia en ETB; televisiones autonómicas como TVG2 | [Roams](https://roams.es/actualidad/telefonia/ver-acb-gratis-tdt-tv3-breogan-joventut/), [Gasteiz Hoy](https://www.gasteizhoy.com/acb-movistar-baloncesto-partidos-baskonia/) |
| Euroliga | Movistar Plus+ en exclusiva (M+ Baloncesto, M+ Vamos) | No | [Basket-Mag](https://www.basket-mag.com/es/euroleague-tv-espana-ver-partidos-2026-2027/) |
| Open de Australia y Roland Garros | Eurosport 1 y 2 (en Movistar, Orange, Vodafone, DIGI y DAZN) + HBO Max | No | [Roams](https://roams.es/actualidad/telefonia/donde-ver-el-open-de-australia-2026-por-tv-en-espana-canales-y-plataformas-para-no-perderte-a-carlos-alcaraz/) |
| Wimbledon, US Open, Masters 1000, ATP 500, ATP Finals, Copa Davis | Movistar Plus+ | No | [Comparaiso](https://comparaiso.es/deportes/tenis), [ATP](https://www.atptour.com/en/news/how-to-watch-madrid-tennis-2026) |
| Mutua Madrid Open | Movistar Plus+ y TVE | Selección en TVE | [ATP](https://www.atptour.com/en/news/how-to-watch-madrid-tennis-2026) |
| Exhibiciones de Alcaraz | Variable: Netflix, HBO Max, YouTube | Según el caso | futbolenlatv /deporte/tenis |

**Partidos del Baskonia en ETB 2026/27** (todos a las 12:00, también en kirolakeitb.eus) ([Gasteiz Hoy](https://www.gasteizhoy.com/baskonia-gratis-tv-etb/)). Esta lista va tal cual al fichero de excepciones del motor:

| Jornada | Fecha | Partido |
| --- | --- | --- |
| 9 | 22/11/2026 | Surne Bilbao - Baskonia |
| 11 | 08/12/2026 | Baskonia - Monbus Obradoiro |
| 14 | 27/12/2026 | Baskonia - Río Breogán |
| 26 | 28/03/2027 | Baskonia - Casademont Zaragoza |
| 29 | 18/04/2027 | FIATC Girona - Baskonia |

El ciclo de LaLiga 2027/28-2031/32 ya está adjudicado a Movistar Plus+ y DAZN con el mismo reparto, así que las reglas de derechos del motor seguirán valiendo la próxima temporada ([Mundobytes](https://mundobytes.com/?p=297793929)).

## Fuentes de calendario

El motor combina cuatro fuentes automáticas y un fichero de excepciones escrito a mano. Ninguna necesita pago; solo football-data.org (opcional) pide registrarse.

| Fuente | Qué aporta | Acceso | Papel | Comprobado el 8/12/2026 |
| --- | --- | --- | --- | --- |
| [futbolenlatv.es](https://www.futbolenlatv.es/equipo/alaves) | Partidos con fecha, hora y canal en España, con dial (`M+ LALIGA (M54 O110)`), «Canal por confirmar» y «PD» cuando no hay hora | HTML sin clave. Páginas: `/equipo/real-madrid`, `/equipo/alaves`, `/deporte/baloncesto`, `/deporte/tenis` | Principal para canales; principal para fechas de ACB y tenis | Sí. Alavés: 24 partidos hasta el 30/05/2027, con canal hasta el 04/01. Baloncesto: unos 88 días. Tenis: hasta el 14/01/2027, con Alcaraz |
| API pública de ESPN (`site.api.espn.com`) | Temporada completa de fútbol en UTC: `/apis/site/v2/sports/soccer/esp.1/teams/86/schedule?fixture=true` (Real Madrid = 86) | JSON sin clave, no oficial | Principal para fechas de fútbol; sus campos de emisión son de EE. UU. y se ignoran | Sí para LaLiga. Copa del Rey (`esp.copa_del_rey`), Champions (`uefa.champions`) y el id del Alavés se confirman en la fase 0 |
| Euroliga (`feeds.incrowdsports.com/provider/euroleague-feeds/v2/competitions/E/seasons/E2026/games`) | Calendario oficial de Euroliga con fecha y hora | JSON sin clave; es el que usan los paquetes `euroleague-api` (PyPI) y `euroleaguer` (CRAN) | Principal para Baskonia en Europa | La ruta existe en esos paquetes; desde aquí no se pudo abrir. El código de equipo del Baskonia (probablemente `BAS`) se confirma en la fase 0 |
| [football-data.org](https://www.football-data.org/) | LaLiga (`PD`) y Champions (`CL`) | Token gratuito en la cabecera `X-Auth-Token`, 10 llamadas por minuto, 12 competiciones | Respaldo de ESPN para fútbol, desactivado si no hay token | Condiciones del plan gratuito confirmadas ([TheStatsAPI](https://www.thestatsapi.com/blog/football-data-org-free-tier-limits-2026)) |
| `motor/config/excepciones.yaml` | Partidos en ETB, exhibiciones, correcciones de hora o canal | Lo editas tú desde GitHub | Tiene prioridad sobre todo lo demás | Se crea con los 5 partidos de ETB |

**Descartadas:**

- **acb.com/calendario:** las horas se cargan con JavaScript (salen como «XX:XX») y no muestra canal.
- **TheSportsDB gratuito:** pocos resultados por consulta y sin canales españoles.
- **Marcador de tenis de ESPN** (`/sports/tennis/atp/scoreboard`): ahora solo devuelve el torneo Next Gen sin partidos. Se vuelve a probar durante el Open de Australia; si entonces trae partidos con hora, entra como respaldo de futbolenlatv para tenis.
- **Sofascore y atptour.com:** protegidos contra accesos automatizados; no se usan.

**Regla de fusión de fechas:** un partido se identifica por entidad + fecha (±36 h) + rival normalizado. Si dos fuentes discrepan en la hora, gana la más específica en este orden: excepciones → EPG en directo → futbolenlatv → Euroliga/ESPN → football-data. Una hora de futbolenlatv marcada «PD» nunca pisa una hora real de otra fuente.

**Regla de la hora (decidida tras la fase 0, ajustada tras la fase 1):** una hora de ESPN con `timeValid=false` (o de Euroliga sin `confirmedTime`) es provisional y sale como `estimated` con la nota «Hora estimada». Solo es `confirmed` si hay hora oficial o si futbolenlatv ya tiene el partido con un **canal real** asignado (no «Canal por confirmar»); en ese caso gana futbolenlatv. Esa segunda vía solo vale para partidos dentro de un **horizonte de 35 días** (`horizonte_hora_confirmada_dias` en `entidades.yaml`): más allá, futbolenlatv asigna canales por contrato conservando una hora provisional, así que la hora sigue siendo `estimated`. Con «PD» el estado es `tbd`.

**La guía de TV no mueve la hora (decidido tras la fase 2).** futbolenlatv es la fuente de WOSTI y es más precisa que la guía de los operadores (cuyas emisiones empiezan antes del partido), así que la EPG **nunca** mueve la hora de un partido que futbolenlatv o una fuente oficial ya fijan. Si una emisión **en directo** (`DIRECTO`) de un canal de la lista blanca, con la entidad y el rival en el título, la competición, la temporada y la categoría del deporte correctas y el mismo día de Madrid, no cuadra con la hora del calendario (fuera de −25/+15 min), se mantiene la hora del calendario y el partido pasa a `time_status: "estimated"` con `time_note: «La guía de TV lo sitúa a las HH:MM»` (hora de Madrid redondeada al cuarto de hora siguiente). Esa emisión no cuenta como confirmada: los canales confirmados siguen siendo los de futbolenlatv. Una hora oficial (Euroliga, ESPN con `timeValid=true`, `excepciones.yaml`) no se toca. Solo si el partido no tiene hora en ninguna otra fuente («PD», `tbd`), la hora de la guía redondeada se usa como `estimated` («Hora estimada · según la guía de TV»). No cuentan reposiciones (sin `DIRECTO`), previas, resúmenes, otros días, emisiones en directo que no coinciden entre sí ni si otra emisión en directo ya cuadra con el calendario. Las discrepancias van a `sources.epg_doblem.aviso` y `.discrepancias`.

**Frecuencia y respeto a las fuentes:** el motor se programa cada hora (minuto 17), porque GitHub pierde disparos programados (la noche del 8 al 9/12/2026 lanzó 1 de las 4 previstas). Para no subir el volumen de peticiones a terceros, futbolenlatv, ESPN y Euroliga solo se descargan si su último dato bueno (el de la caché de la rama `datos`) tiene más de 2 h 45 min (`umbrales.intervalo_fuente_minutos`); si no, se reutiliza la caché sin petición y la fuente queda `ok`. La EPG de dobleM se pide en cada ejecución (es condicional con `ETag`: casi siempre un 304). Una ejecución manual con `forzar` ignora el intervalo. Cuando descarga, hace como máximo 4 peticiones a futbolenlatv, 6 a ESPN (Real Madrid: LaLiga, Copa, Champions y Supercopa; Alavés: LaLiga y Copa), 1 a Euroliga y 1 descarga de la EPG (8 MB comprimida). Usa `If-None-Match` / `If-Modified-Since` cuando el servidor lo admite, un User-Agent propio con contacto y 2 segundos de pausa entre peticiones al mismo dominio.

## Canales: EPG y emparejamiento de nombres

La EPG que mejor encaja es la de **dobleM** (`https://raw.githubusercontent.com/davidmuma/EPG_dobleM/master/guiatv.xml.gz`, 8 MB comprimida, 35 MB sin comprimir): 628 canales, entre ellos todos los M+ LaLiga, M+ Liga de Campeones, M+ Baloncesto, M+ Deportes, M+ Vamos, DAZN LaLiga, DAZN Baloncesto, Eurosport 1 y 2, Teledeporte, La 1, ETB1, ETB2 y TVG2. La descargué y analicé hoy: llega hasta el 14-15 de diciembre en los canales de Movistar y DAZN (unos 7 días) y se regenera varias veces al día. Al estar en GitHub, se descarga sin problemas desde GitHub Actions.

Las tres EPG de la especificación (epgshare01, open-epg, tdtchannels) no se pudieron abrir desde este entorno. Quedan como respaldo configurable, desactivado por defecto, y se prueban en la fase 0.

**Cómo titula la guía los partidos** (ejemplos reales de la EPG de hoy):

| Canal | Título en la EPG | Lo que enseña |
| --- | --- | --- |
| M+ LaLiga HD | `LALIGA EA SPORTS T26/27 · Jornada 15: Deportivo Alavés - RCD Espanyol de Barcelona` | Nombres oficiales largos; esta emisión es una reposición |
| DAZN LaLiga HD | `Resúmenes DAZN LaLiga EA Sports T26/27 · Jornada 15: Alavés - Espanyol` | Nombres cortos; los resúmenes llevan el mismo partido en el título |
| M+ Liga de Campeones HD | `Jornada 6: Arsenal - Real Madrid T26/27 · UEFA Champions League` (9/12, 20:53) | La emisión en directo no siempre lleva «DIRECTO» |
| DAZN Baloncesto 2 y M+ Vamos HD | `Liga Endesa T26/27 · Jornada 11: Baskonia - Obradoiro` | El mismo partido sale en varios canales a la vez |
| TVG2 | `Liga Endesa T26/27 · Jornada 11: Baskonia - Obradoiro` | Autonómica gallega en abierto, solo visible en Galicia |
| etb2 (castellano) | `DIRECTO · Retransmisión deportiva` | La guía de ETB no nombra a los equipos |
| etb2 euskera | `Saskibaloia: Endesa Liga 2026/2027 · Endesa Liga: Kosner Baskonia/Mombus Obradoiro` | En euskera sí aparecen, separados por «/» y con erratas |
| M+ Baloncesto 2 | `Jornada 16: Zalgiris - Baskonia T26/27 · Euroliga de baloncesto` y, antes, `DIRECTO … · Previa Euroliga de baloncesto` | La previa empieza 15 minutos antes y no es el partido |
| M+ Deportes 2 HD | `DIRECTO Round Robin: Kouame - Basile T2026 · Next Gen ATP Finals` | En tenis solo aparece el apellido; si no hay cruce, `Round Robin Evento 5` o `Round Robin: TBC` |
| Eurosport 1 HD | Bloques por sesión (`Copa del mundo de esquí… · Eslalon gigante`) | En los Grand Slams Eurosport programa sesiones, no partidos sueltos |

**Falsos positivos encontrados hoy en la misma guía:** Liga F «Athletic - Alavés» y «Real Madrid - Madrid CFF» (femenino), Real Madrid Castilla en Primera Federación, UEFA Youth League «Arsenal - Real Madrid», Euroliga y ACB del Real Madrid de baloncesto, canales extranjeros (`UK |`, `PT |`, `DE |`, `FR ·`, FOX SPORTS, ESPN, DSPORTS, Sky Sports 16), programas de Real Madrid TV, «Highlights ATP» y una entrevista a Carlos Alcaraz en El Hormiguero.

### Estrategia de emparejamiento

El motor no busca nombres sueltos en toda la guía. Parte de cada partido del calendario y busca en la EPG las emisiones que encajan con él. Los pasos:

1. **Lista blanca de canales.** `canales.yaml` define cada canal español con id canónico, nombre visible, plataforma, si es en abierto, ámbito (nacional o autonómico), dial de Movistar y de Orange, y sus alias: los ids de la EPG y las etiquetas de futbolenlatv. Todo lo que no esté en la lista se descarta antes de leer títulos.
2. **Lectura en flujo.** La EPG se lee con `iterparse` sobre el `.gz` y solo se guardan programas de los canales de la lista y de los próximos 8 días.
3. **Descarte por tipo.** Fuera títulos que empiecen por o contengan `Resúmenes`, `Resumen`, `Previa`, `Highlights`, `Planeta`, `This Week`, `Season Review`, `Clásicos`, y programas cuya categoría no sea deportiva.
4. **Ventana de hora.** La emisión debe empezar entre 25 minutos antes y 15 minutos después de la hora del partido. Esto elimina reposiciones y resúmenes aunque se cuelen por el paso anterior. «DIRECTO» suma confianza, pero no es obligatorio.
5. **Análisis del título.** Expresiones regulares para los formatos vistos: `Jornada N: Local - Visitante`, `Ronda: Jugador - Jugador` y `Local/Visitante` (euskera). Lo que queda a cada lado del separador se normaliza y se compara con la entidad y con el rival del calendario.
6. **Puntuación.** Entidad presente (obligatorio) + rival con similitud `rapidfuzz.token_set_ratio` ≥ 80 + competición compatible + distancia en minutos. Por encima del umbral, la emisión queda **Confirmada**.
7. **Casos especiales.** ETB castellano: si hay partido del Baskonia en `excepciones.yaml` y en ETB1 o ETB2 hay una `Retransmisión deportiva` dentro de la ventana, se confirma. Eurosport en Open de Australia y Roland Garros: si Alcaraz juega ese día y una sesión de Eurosport cubre la hora prevista, se añade como **Probable** con la nota «sesión del torneo».

**Normalización de nombres:** minúsculas, sin tildes (NFKD), sin puntuación y sin patrocinadores ni sufijos (`kosner`, `surne`, `monbus`, `leyma`, `casademont`, `fiatc`, `rio`, `cf`, `fc`, `sad`, `rcd`, `club`, `de futbol`). Después se aplica la tabla de alias:

| Entidad | Debe contener | Alias válidos | Excluir si aparece |
| --- | --- | --- | --- |
| Real Madrid | `real madrid` | real madrid cf, r. madrid, rma | castilla, femenino, madrid cff, liga f, juvenil, youth, u19, baloncesto, euroliga, liga endesa, real madrid tv |
| Alavés | `alaves` | deportivo alaves, d. alaves, dep. alaves, ala | liga f, femenino, gloriosas, alaves b; nunca emparejar por «deportivo» |
| Baskonia | `baskonia` | kosner baskonia, saski baskonia, td systems baskonia, bkn, bas | femenino |
| Alcaraz | `alcaraz` | c. alcaraz, carlos alcaraz, alcaraz garfia | solo en canales o categoría de tenis; fuera entrevistas, programas y reposiciones |

La tabla vive en `entidades.yaml`, no en el código, para corregirla desde el móvil sin tocar Python.

### Canales sin EPG: futbolenlatv y reglas de derechos

- **futbolenlatv** aporta canales con semanas de antelación. Sus etiquetas se convierten al catálogo (`M+ LALIGA (M54 O110)` → canal `mplus_laliga`, dial Movistar 54, Orange 110; `DAZN App Gratis` → DAZN gratis, en abierto). Sus canales cuentan como **Confirmados**.
- **Reglas de derechos** (`derechos.yaml`) para todo lo que no tenga canal: LaLiga → «Movistar Plus+ o DAZN»; Champions → M+ Liga de Campeones; Copa del Rey → Movistar Plus+ (algunos en RTVE); Supercopa → Movistar Plus+; ACB → DAZN; Euroliga → Movistar Plus+; Open de Australia y Roland Garros → Eurosport + HBO Max; Wimbledon, US Open, Masters 1000, ATP 500, Finals y Davis → Movistar Plus+; Madrid → Movistar Plus+ y TVE; exhibiciones → «Por confirmar». Estas emisiones salen como **Estimado**.
- **Unión, no sustitución:** EPG y futbolenlatv se suman. Si coinciden en un canal, la emisión guarda las dos fuentes. Las reglas de derechos solo se usan si no hay ninguna emisión confirmada.

**Pruebas obligatorias del emparejamiento** (con fragmentos reales guardados en `tests/muestras/`): Baskonia - Obradoiro del 8/12 da DAZN Baloncesto 2, M+ Vamos, ETB2 y TVG2 (autonómica); Arsenal - Real Madrid del 9/12 da M+ Liga de Campeones y no la Youth League; Athletic - Alavés de Liga F no aparece; los resúmenes y reposiciones no aparecen; la entrevista de El Hormiguero no cuenta como partido de Alcaraz.

## Arquitectura

Un solo repositorio público en GitHub, `agenda-deportiva`, con dos piezas: el **motor** en Python, que GitHub Actions ejecuta cada hora (con intervalos mínimos por fuente) y que publica `agenda.json` en la rama `datos`, y la **app** Android, que descarga ese fichero y lo guarda en el móvil. Tiene que ser público para que la app lea el JSON sin token; no contiene nada privado, y la clave de firma del APK va en un *secret* del repositorio, no en el código.

&#91;embedded content: arquitectura · motor en GitHub Actions y app Android\]

Las fuentes solo se consultan desde GitHub Actions; el móvil nunca abre webs de terceros y funciona sin conexión con la última copia.

**Publicación de datos.** Cada ejecución del motor crea una rama `datos` huérfana con un solo commit y la sube con `--force`. Así el historial no crece y cada subida cuenta como actividad del repositorio. Contenido de la rama:

- `agenda.json`: los eventos de los próximos 120 días y los de las últimas 24 horas.
- `agenda.ics`: el mismo contenido en formato iCal, para suscribirse desde Google Calendar (fase 6).
- `estado.json`: resultado de cada fuente (correcto o error, fecha del último dato bueno, número de eventos).

La app lee `https://raw.githubusercontent.com/<usuario>/agenda-deportiva/datos/agenda.json`.

**Tolerancia a fallos.** Si una fuente falla, el motor reutiliza lo último bueno de esa fuente (lo lee de la propia rama `datos`, en `cache/<fuente>.json`) y lo marca en `estado.json`. Si el motor entero falla, la rama no se toca y la app sigue mostrando el último fichero con un aviso «Datos de hace X horas» a partir de 12 horas.

**Programación.** El cron de GitHub va en UTC, se retrasa en horas de carga y pierde disparos, así que se programa cada hora en un minuto no redondo: `17 * * * *`. El refresco real de los datos lo gobierna el intervalo mínimo por fuente (2 h 45 min), no el cron. GitHub desactiva los cron de repositorios públicos tras 60 días sin actividad ([documentación de GitHub](https://docs.github.com/en/enterprise-server@3.13/actions/how-tos/managing-workflow-runs-and-deployments/managing-workflow-runs/disabling-and-enabling-a-workflow)); la subida de la rama `datos` en cada ejecución debería bastar, y como red de seguridad un paso mensual reactiva el flujo con `gh workflow enable`.

### Stack

| Pieza | Elección | Motivo |
| --- | --- | --- |
| Motor | Python 3.12, `httpx`, `selectolax` (HTML), `lxml` (`iterparse` para la EPG), `rapidfuzz`, `pydantic` v2, `PyYAML`, `zoneinfo`, `pytest` | Librerías pequeñas y estables; `selectolax` es rápido y tolera HTML imperfecto |
| Ejecución | GitHub Actions, `ubuntu-latest`, cron + botón manual | Gratis en repositorio público; ya lo usas |
| App | Kotlin 2.1.0, AGP 8.7.3, Gradle 8.11.1, Compose BOM 2024.12.01, Material 3, Navigation Compose 2.8.5 | **Las mismas versiones que ya compilan en Portadas del Día** |
| Red y datos en la app | OkHttp 4.12.0 (con ETag), kotlinx-serialization 1.7.3, DataStore 1.1.1, fichero en `filesDir` | Sin Room ni KSP: menos piezas que puedan romper la compilación |
| Tareas en segundo plano | WorkManager 2.10.0 | Refresco periódico y avisos antes de cada partido |
| Tema | MaterialKolor 2.0.0, Material 3 Expressive como en Portadas | Coherencia entre tus apps |
| Inyección | Manual (`AppContainer`), como en Portadas | Sin Hilt ni anotaciones |
| Widget (fase 6) | Jetpack Glance | Solo si las fases anteriores están estables; la versión se confirma entonces |

Paquete Android: `es.gonzalo.agenda`. minSdk 26, targetSdk y compileSdk 35.

### Estructura del repositorio

```
agenda-deportiva/
├─ motor/                      # paquete Python: python -m motor
│  ├─ __main__.py              # orquesta: fuentes → fusión → canales → publicar
│  ├─ modelos.py               # pydantic: Evento, Emision, EstadoFuente, Agenda
│  ├─ fuentes/
│  │  ├─ espn.py              # fútbol: LaLiga, Champions, Copa
│  │  ├─ euroliga.py          # Baskonia en Europa
│  │  ├─ futbolenlatv.py      # 4 páginas: fechas + canales
│  │  ├─ epg_doblem.py        # iterparse del .xml.gz filtrado
│  │  └─ football_data.py     # respaldo opcional con token
│  ├─ normalizar.py            # nombres, alias, patrocinadores
│  ├─ fusionar.py              # une eventos de varias fuentes
│  ├─ emparejar.py             # EPG ↔ eventos, puntuación
│  ├─ derechos.py              # emisiones estimadas por competición
│  ├─ publicar.py              # agenda.json, agenda.ics, estado.json
│  ├─ config/
│  │  ├─ entidades.yaml       # alias y exclusiones
│  │  ├─ canales.yaml         # catálogo de canales y diales
│  │  ├─ derechos.yaml        # competición → titular
│  │  └─ excepciones.yaml     # ETB, exhibiciones, correcciones
│  └─ tests/
│     ├─ muestras/            # fragmentos reales de cada fuente
│     └─ test_*.py
├─ app/                        # proyecto Android (settings.gradle.kts aquí)
│  └─ app/src/main/java/es/gonzalo/agenda/
│     ├─ AppContainer.kt
│     ├─ datos/               # AgendaRepositorio, modelos serializables, caché
│     ├─ dominio/             # agrupar por día, filtros, «puedo verlo»
│     ├─ ui/                  # agenda, detalle, tenis, ajustes, estado
│     ├─ tareas/              # Avisos (programación), AvisoWorker, Notificaciones
│     └─ tema/                # Material 3 Expressive + MaterialKolor
├─ .github/workflows/
│  ├─ motor.yml                # cron horario + manual
│  ├─ sondeo.yml               # fase 0: guarda muestras de cada fuente
│  └─ construir-apk.yml        # compila y publica el APK en Releases
└─ docs/
   ├─ DESDE-EL-MOVIL.md        # guía paso a paso como en Portadas
   └─ FUENTES.md               # qué fuente aporta qué y cómo arreglarla
```

## Modelo de datos y contrato JSON

`agenda.json` es el único contrato entre motor y app. Mantiene los nombres de campo en inglés de tu especificación y añade lo necesario para tenis, ámbito autonómico, diales y estado de las fuentes. Lleva `schema_version`: la app ignora campos desconocidos y avisa si la versión mayor no coincide.

```json
{
  "schema_version": "1.2",
  "generated_utc": "2026-12-08T17:17:00Z",
  "timezone": "Europe/Madrid",
  "sources": {
    "futbolenlatv": {"ok": true, "last_ok_utc": "2026-12-08T17:16:40Z", "events": 41},
    "epg_doblem":   {"ok": true, "last_ok_utc": "2026-12-08T17:16:55Z", "epg_generated": "2026-12-08T15:47:00Z"},
    "espn":         {"ok": false, "last_ok_utc": "2026-12-08T14:17:30Z", "error": "HTTP 503"}
  },
  "tennis_status": {
    "current_tournament": null,
    "next_tournament": "Open de Australia",
    "next_start": "2027-01-17"
  },
  "channels": [
    {"id": "mplus_vamos", "name": "M+ Vamos", "platform": "Movistar Plus+", "is_free_to_air": false, "scope": "national",
     "venue_only": false, "dial": {"movistar": 8, "orange": null},
     "logo_url": "https://raw.githubusercontent.com/davidmuma/picons_dobleM/master/icon/M%2B%20Vamos.png"}
  ],
  "entities": [
    {"id": "baskonia", "name": "Baskonia", "abbreviation": "BKN", "sport": "basketball", "shape": "shield",
     "colors": {"primary": "#B0172D", "secondary": "#002D5B", "accent": "#FFFFFF", "surface_dark": "#1A0A10", "text_on_primary": "#FFFFFF"},
     "crest_urls": ["https://…"], "fallback_svg": "svg/baskonia.svg"}
  ],
  "events": [
    {
      "id": "evt_20261216_baskonia_euroliga_barca",
      "entity_id": "baskonia",
      "sport": "basketball",
      "competition": "Euroliga",
      "stage": "Liga regular · Jornada 17",
      "home_team": "Kosner Baskonia",
      "away_team": "Barça",
      "is_home": true,
      "home_logo_url": "https://media-cdn.incrowdsports.com/….png",
      "away_logo_url": "https://media-cdn.incrowdsports.com/….png",
      "venue": "Fernando Buesa Arena",
      "start_time_utc": "2026-12-16T19:30:00Z",
      "time_status": "confirmed",
      "time_note": null,
      "broadcasts": [
        {
          "channel_id": "mplus_vamos",
          "channel_name": "M+ Vamos",
          "platform": "Movistar Plus+",
          "is_free_to_air": false,
          "scope": "national",
          "dial": {"movistar": 8, "orange": null},
          "confidence": "confirmed",
          "sources": ["futbolenlatv"]
        }
      ],
      "sources": ["euroliga", "futbolenlatv"],
      "last_updated_utc": "2026-12-08T17:17:00Z"
    }
  ]
}
```

El ejemplo es ilustrativo: la jornada, el pabellón y la fecha del Open de Australia los rellena el motor con datos reales.

| Campo | Valores | Regla |
| --- | --- | --- |
| `id` | `evt_<AAAAMMDD>_<entidad>_<competición>_<rival>` | Estable entre ejecuciones aunque cambie la hora, para no duplicar avisos |
| `time_status` | `confirmed`, `estimated`, `tbd` | `tbd` cuando la fuente pone «PD» o no da hora; `estimated` para horas «No antes de» o de turno |
| `time_note` | Texto o `null` | Ejemplos: «No antes de las 15:00», «2º turno pista Rod Laver», «Hora por confirmar» |
| `stage` | Texto | Jornada, ronda o fase; en tenis, la ronda («Octavos», «Round Robin») |
| `broadcasts[].confidence` | `confirmed`, `probable`, `estimated` | `confirmed`: EPG o futbolenlatv con canal; `probable`: sesión de Eurosport sin partido concreto; `estimated`: regla de derechos |
| `broadcasts[].scope` | `national`, `regional` | `regional` para ETB, TVG, TV3 y demás autonómicas |
| `broadcasts[].is_free_to_air` | `true` / `false` | `true` para TDT, autonómicas y DAZN gratis |
| `sources` | Lista | Qué fuentes aportaron el evento; se muestra en el detalle |
| `channels` (v1.1) | Lista | Catálogo de los canales que aparecen en alguna emisión (`id`, `name`, `platform`, `is_free_to_air`, `scope`, `venue_only`, `dial`, `logo_url`). `logo_url` es la URL del PNG (icono de la EPG dobleM o de `picons_dobleM`) o `null`: entonces la app pinta una pastilla de texto |
| `entities` (v1.1) | Lista | Nombre visible, abreviatura, deporte, colores, `crest_urls` y `fallback_svg` de cada entidad, leídos de `motor/config` y `recursos/marca/entidades_marca.json` |
| `home_logo_url`, `away_logo_url` (v1.1) | URL o `null` | Logo de cada equipo: `team.logos` de ESPN o `imageUrls.crest` de la Euroliga. `null` en tenis y cuando solo hay calendario de futbolenlatv (ACB, Liga F…). Solo URLs: la app los descarga en el móvil y los guarda en caché; nunca se suben imágenes al repositorio |

| `standings` (v1.2) | Lista | Una tabla por competición (`laliga`, `champions`, `liga_endesa`, `euroliga`): `id`, `name`, `sport`, `season`, `note`, `updated_utc`, `source`, `groups[]` (`name` solo si hay varios grupos; `rows[]` con `position`, `team`, `team_code`, `logo_url`, `played`, `won`, `drawn`, `lost`, `points` (fútbol), `win_pct` (baloncesto), `diff`, `form`, `zone`, `entity_id` si es una entidad seguida) y `zones[]` (`id`, `label`, `kind` = `alta` / `media` / `baja`, `color`). `form` (V/E/D) va vacío porque ninguna fuente gratuita lo da |
| `atp_ranking` (v1.2) | Objeto o `null` | `name`, `updated_utc`, `source` y `rows[]` (`position`, `previous`, `movement`, `player`, `country`, `flag_url`, `points`, `entity_id`): los 100 primeros más Alcaraz, que va marcado con `entity_id: "alcaraz"` |
| `competition_id`, `home_standing`, `away_standing` (v1.2) | Texto / objeto o `null` | Clave de la competición (enlaza con `standings[].id`) y posición de cada equipo (`position`, `played`, `won`, `drawn`, `lost`, `points`, `form`, `zone`). Solo hay posición si la competición y la fase tienen tabla (LaLiga, Fase liga de la Champions, Liga regular de la Liga Endesa y la Euroliga); en Copa del Rey, Supercopa, eliminatorias y exhibiciones va `null` y la app muestra la ronda |

**Versión 1.2 (aditiva).** Añade `standings`, `atp_ranking` y, en cada evento, `competition_id`, `home_standing` y `away_standing`. La 1.1 añadió `channels`, `entities` y los dos logos; una app anterior ignora los campos que no conoce.

La hora siempre viaja en UTC. La conversión a `Europe/Madrid` la hace la app con `java.time`, así los cambios de horario (28 de marzo de 2027) no dependen del motor.

## Pantallas y comportamiento

Cuatro pantallas y una hoja de detalle, con el mismo lenguaje visual que Portadas del Día (Material 3 Expressive, modo claro y oscuro, MaterialKolor). Semilla de color `#2D5BA6`; cada entidad tiene un acento propio que solo se usa en su insignia y en su chip de filtro.

| Entidad | Insignia | Acento |
| --- | --- | --- |
| Real Madrid | Monograma «RM» | `#C9A227` (oro) |
| Alavés | Monograma «DA» | `#1E56A0` (azul) |
| Baskonia | Monograma «BK» | `#B0172D` (granate) |
| Alcaraz | Monograma «CA» | `#D2691E` (tierra batida) |

Las insignias son monogramas dibujados por la app, no escudos ni logotipos oficiales: no hay que descargar ni empaquetar marcas de terceros, y todas las tarjetas se ven igual de limpias.

**1. Agenda (pantalla principal)**

- Barra superior con el título y la hora de la última actualización («Actualizado hace 2 h»). Si supera 12 horas, el texto pasa a color de aviso y se ofrece «Reintentar».
- Fila de chips: Todos, Real Madrid, Alavés, Baskonia, Alcaraz. Selección múltiple; se recuerda entre sesiones.
- Lista agrupada en Hoy, Mañana, Esta semana (hasta el domingo) y Próximamente (resto, con cabecera por mes).
- Tarjeta de partido: insignia, competición y fase en pequeño, «Local – Visitante» con la entidad en negrita, hora grande en hora peninsular y debajo las pastillas de canal.
- Pastillas de canal: rellenas en verde para **En abierto**, con contorno para **Pago**; un ✓ si es **Confirmado**, borde discontinuo y el texto «Estimado» si viene de las reglas de derechos. Las autonómicas llevan su ámbito («ETB · Euskadi»).
- Si `time_status` es `tbd`, la hora se sustituye por «Hora por confirmar»; si es `estimated`, aparece la nota («No antes de las 15:00»).
- Partido en juego (desde la hora de inicio hasta 2 h 15 min después, 4 h en tenis): borde de acento y etiqueta «Ahora».
- Tirar hacia abajo recarga. Sin conexión, se muestra el último fichero guardado.

**2. Detalle (hoja inferior al tocar una tarjeta)**

- Todas las emisiones con canal, plataforma, dial de Movistar y de Orange, confianza y fuente («Guía EPG», «futbolenlatv», «Derechos de la competición»).
- Botones: «Añadir al calendario» (abre el calendario del móvil con `ACTION_INSERT`, sin pedir permisos), «Avísame» (activa o quita el aviso de ese partido) y «Compartir» (texto: partido, hora y canales).

**3. Tenis (pestaña o sección fija cuando Alcaraz tiene torneo)**

- Cabecera con torneo actual, superficie, fechas y ronda en la que está.
- Próximo partido con hora o «No antes de…» y canal; si aún no hay rival, «Rival por decidir».
- Fuera de torneo: próximo torneo y exhibiciones previstas.

**4. Ajustes**

- Entidades activas.
- **Mis plataformas:** marcas las que tienes (Movistar Plus+, DAZN, Orange TV, Eurosport, HBO Max, Netflix). Las emisiones que puedes ver se resaltan y aparecen primero; un filtro opcional oculta los partidos que no puedes ver.
- Mostrar u ocultar autonómicas de fuera de Euskadi (TVG2, TV3…).
- Avisos: activados por defecto para las 4 entidades, 60 minutos antes (opciones 15, 30, 60, 120). El aviso dice el canal definitivo en ese momento.
- Tema: sistema, claro u oscuro.
- Origen de datos: URL de `agenda.json` (rellena por defecto) para poder cambiar de repositorio sin reinstalar.

**5. Estado de las fuentes** (desde Ajustes)

- Una fila por fuente con «Correcta» o el error, y la fecha del último dato bueno, leído de `sources` en el JSON.

**Refresco y avisos en el móvil**

- **Sin refresco periódico en segundo plano** (decisión del usuario, 9/12/2026; no existe `RefrescoWorker`). Los datos se descargan solo al abrir la app (si el fichero tiene más de 1 hora), al tirar para recargar y con «Actualizar ahora» en Ajustes. Todas usan ETag: si nada cambió, no se descarga.
- Avisos: tras cada descarga y al cambiar un ajuste, `Avisos.reprogramar` deja un `OneTimeWorkRequest` por partido con retraso inicial hasta la hora del aviso y nombre único `aviso_<id del evento>`. Si el partido cambia de hora o de antelación, se reemplaza (`REPLACE`); si desaparece o se quita el aviso, se cancela; los que no cambian no se tocan. Sin alarmas exactas: puede llegar con unos minutos de margen. WorkManager persiste los trabajos al reiniciar el móvil.
- Al saltar, `AvisoWorker` hace UNA descarga rápida de `agenda.json` (ETag, tiempos de 5 a 10 s; si falla, usa la copia local) para mostrar el canal y la hora vigentes. Si el partido se ha movido (o ha pasado a «por confirmar»), reprograma en vez de avisar. La notificación lleva «Local – Visitante · hora», los canales (en abierto primero), la insignia de la entidad y una acción para abrir el detalle. Canal de notificación propio («Avisos de partidos»).
- Por defecto hay aviso para las 4 entidades, 60 minutos antes (15, 30, 60 o 120 en Ajustes, y activado o no por entidad). «Avísame» en el detalle lo fuerza a favor o en contra para ese partido.
- Permiso de notificaciones (Android 13 o superior) pedido la primera vez que activas un aviso, no al arrancar.

## Plan por fases

Siete fases. El motor va antes que la app porque es donde está el riesgo: tras la fase 3 ya hay un `agenda.json` real publicándose cada 3 horas, y la app solo tiene que leerlo. Cada fase termina con una entrega que puedes probar y un criterio de aceptación; Sonnet no pasa a la siguiente sin cumplirlo.

**Regla para todas las fases:** el entorno de Sonnet no puede abrir las webs de las fuentes (solo GitHub y los repositorios de paquetes) ni compilar Android. Por eso todo lo que dependa de una web se programa contra **muestras reales** guardadas en GitHub, y todo lo de Android se comprueba en GitHub Actions.

### Fase 0 · Repositorio y sondeo de fuentes

1. Tú creas el repositorio público `agenda-deportiva` en GitHub. Lo conectas a la sesión de Claude con permiso de escritura, así Sonnet sube los cambios y lee los registros de Actions sin que copies nada. Solo si la conexión fallara se repite el sistema de Portadas: Sonnet te da un zip y tú lo subes desde el móvil.
2. Sonnet crea `sondeo.yml` (solo manual). Descarga cada fuente una vez y sube el resultado a una rama `muestras`: las 4 páginas de futbolenlatv; el calendario de ESPN del Real Madrid y la lista de equipos de `esp.1` (para sacar el id del Alavés); los calendarios de Copa y Champions; partidos y clubes de Euroliga `E2026`; código HTTP, tamaño y lista de canales de epgshare01, open-epg y tdtchannels.
3. Tú pulsas «Run workflow» una vez. Sonnet lee las muestras desde `raw.githubusercontent.com`, que sí alcanza, y escribe `docs/FUENTES.md` con selectores HTML, ids y formatos reales.

**Se acepta si:** la rama `muestras` tiene un fichero por fuente y `FUENTES.md` recoge el id ESPN del Alavés, el código Euroliga del Baskonia y la estructura HTML de las filas de futbolenlatv (fecha, hora, competición, equipos, canales).

### Fase 1 · Motor: calendario

1. `modelos.py` con el contrato de la sección anterior.
2. `fuentes/espn.py`, `fuentes/euroliga.py` y la parte de fechas de `fuentes/futbolenlatv.py`; cada una devuelve una lista de eventos y un `EstadoFuente`, y nunca lanza una excepción hacia fuera.
3. `fusionar.py` con la regla de fusión y `derechos.py` con las emisiones estimadas.
4. `python -m motor --sin-red --muestras motor/tests/muestras --salida dist/` funciona solo con muestras.
5. Pruebas con `pytest` sobre las muestras, incluidas fechas de cambio de hora.

**Se acepta si:** las pruebas pasan en el entorno de Sonnet y `dist/agenda.json` contiene los próximos partidos de las 4 entidades con la hora UTC correcta; por ejemplo, Levante - Alavés del 12/12 a las 14:00 en Madrid sale como `13:00Z`.

### Fase 2 · Motor: canales

1. `config/canales.yaml` con todos los canales de la lista blanca, sus ids en la EPG dobleM, sus etiquetas en futbolenlatv y sus diales.
2. `config/entidades.yaml` con la tabla de alias y exclusiones; `config/excepciones.yaml` con los 5 partidos de ETB.
3. `fuentes/epg_doblem.py` con lectura en flujo del `.gz`; `emparejar.py` con los 7 pasos de la estrategia.
4. Canales de futbolenlatv convertidos al catálogo y fusionados con la EPG.
5. Muestras de la EPG: un recorte del fichero real con los programas de los canales de la lista blanca de 2 o 3 días (unos cientos de KB), guardado en `tests/muestras/`.

**Se acepta si:** pasan las pruebas obligatorias del emparejamiento de la sección de canales y, en la muestra completa, no hay ni un falso positivo de la lista de trampas.

### Fase 3 · Motor en producción

1. `motor.yml`: cron, `workflow_dispatch`, Python 3.12, instalación con caché de pip, ejecución del motor, prueba rápida del JSON y subida forzada de la rama `datos`.
2. Caché por fuente en `datos/cache/` y `estado.json`.
3. Resumen de la ejecución en el panel de Actions: eventos por entidad y fuentes con error.
4. Paso mensual que reactiva el flujo programado.
5. Variable `FALLA_FUENTE` para simular la caída de una fuente.

**Se acepta si:** dos ejecuciones programadas seguidas terminan en verde, el JSON se descarga desde la URL `raw` y, simulando la caída de futbolenlatv, la agenda se publica igual con su error en `sources`.

### Fase 4 · App: base y agenda

1. Proyecto Android en `app/` partiendo de la configuración de Gradle de Portadas del Día: mismas versiones, mismo catálogo `libs.versions.toml`, misma firma fija.
2. Capa de datos: descarga con OkHttp y ETag, lectura con kotlinx-serialization, guardado en `filesDir/agenda.json`, preferencias en DataStore.
3. Pantalla Agenda completa (grupos, chips, tarjetas, pastillas de canal, estados de hora) y tema.
4. Antes de programar la interfaz, 3 maquetas en PNG (agenda oscura, agenda clara filtrada por Baskonia, detalle) para que des el visto bueno, como en Portadas.
5. `construir-apk.yml` adaptado de Portadas: Java 17, Gradle 8.11.1 fijo, firma desde el *secret* `KEYSTORE_B64`, errores en el resumen y APK en Releases como `AgendaDeportiva.apk`.

**Se acepta si:** el APK compila en Actions, se instala y muestra la agenda real, y en modo avión muestra la última descargada.

**Estado (9/12/2026).** Hecho: proyecto `app/`, capa de datos (OkHttp + ETag, copia en `filesDir`, DataStore), tema, cabecera con segmentado y chips, lista (bento, línea de tiempo, huecos, finales compactados, botón «Hoy»), calendario continuo con ventana de 15 días y hoja del día, hoja de detalle (calendario y compartir funcionales; «Avísame» deshabilitado hasta la fase 5), escudos y logos de canal con caché de Coil, y `construir-apk.yml`. Decisiones: las insignias de las entidades son VectorDrawables sin texto (la abreviatura se pinta encima en Compose, porque un VectorDrawable no admite `<text>`); el fondo de la baldosa de cada logo de canal (claro u oscuro) se decide por la luminancia media de sus píxeles opacos y se guarda en `SharedPreferences`; los partidos terminan a las 2 h (fútbol), 2 h 10 min (baloncesto) o 3 h (tenis) tras el inicio, solo para decidir «Final» y «en juego».

### Fase 5 · App completa

**Estado (9/12/2026): hecha.** «Avísame» funcional y avisos por defecto (4 entidades, 60 min), `AvisoWorker` con descarga rápida y reprogramación si el partido se mueve, canal de notificación propio, permiso `POST_NOTIFICATIONS` pedido al activar un aviso por primera vez, «Probar aviso»; tarjeta de Alcaraz en la Lista y hoja de tenis desde su chip; Ajustes completos (entidades, Mis plataformas con «solo lo que puedo ver», autonómicas de fuera de Euskadi, hostelería, avisos, tema, URL de origen, estado de las fuentes, «Actualizar ahora», versión); revisión del tema claro (borde de las baldosas de logo claras, franjas de zona más oscuras, píldora de «Próximo» legible).

1. Hoja de detalle con calendario, aviso y compartir.
2. Sección de tenis.
3. Ajustes completos, incluidos Mis plataformas y el botón «Probar aviso».
4. `AvisoWorker` y la programación de avisos (sin `RefrescoWorker`: no hay descarga periódica).
5. Pantalla de estado de las fuentes.

**Se acepta si:** «Probar aviso» muestra una notificación; al cambiar la hora de un partido en `excepciones.yaml`, tras la siguiente ejecución el aviso se reprograma; con Mis plataformas = solo Movistar, las emisiones de DAZN dejan de resaltarse.

### Fase 6 · Extras y entrega

**Estado (9/12/2026): hecha.** `motor/ics.py` publica `agenda.ics` (UTC, UID estable, aviso de 60 min, sin hora = día completo); widget Glance 1.1.1; tarjeta de permiso de avisos y estado «N avisos programados» en Ajustes; `docs/DESDE-EL-MOVIL.md`; rama `muestras` pendiente de borrar a mano en GitHub (el entorno de Claude no puede; los sondeos la recrean si hace falta); versión 1.0.0.

1. `agenda.ics` en la rama `datos` e instrucciones para suscribirse desde Google Calendar.
2. Widget «Próximo partido» con Glance.
3. Icono adaptativo y monocromo.
4. `docs/DESDE-EL-MOVIL.md` con alta del repositorio, *secret* de firma, ejecución manual del motor, edición de `excepciones.yaml` desde el móvil e instalación del APK.
5. Se borra la rama `muestras`.

**Ampliación 1.1.0 (9/12/2026):** como el cron de GitHub no dispara, la app puede lanzar el motor con un token fine-grained guardado cifrado (AndroidKeyStore): lanza o espera a `motor.yml`, sondea y descarga `agenda.json` con la API de contenidos; automático al abrir con datos de más de 3 h; opción «Forzar todas las fuentes».

**Se acepta si:** versión 1.0 instalada, widget funcionando y suscripción iCal visible en Google Calendar.

**Comprobaciones que Sonnet hace siempre antes de entregar código Android**, por lo aprendido en Portadas (el primer intento falló por una referencia sin resolver):

- Compilación de sintaxis de todos los `.kt` con el compilador de Kotlin embebido, si está en el entorno.
- Búsqueda de clases usadas y no declaradas ni importadas; cada `import` contra las dependencias declaradas.
- Comprobación de que todos los recursos `R.drawable` y `R.string` que se usan existen.
- Validación del YAML de los flujos de GitHub y de que el zip tenga `settings.gradle.kts` donde lo busca el flujo.

## Prompt de arranque para Sonnet 5.5

Exporta este documento a Markdown como `PLAN.md`, abre una conversación nueva con Sonnet 5.5 en esfuerzo alto, adjunta `PLAN.md` y tu especificación original, y pega este texto:

```markdown
Actúa como desarrollador senior Python + Android. Vas a construir "Agenda Deportiva",
una app Android personal y su motor de datos, siguiendo PLAN.md (adjunto) al pie de la
letra. PLAN.md manda sobre la especificación original cuando discrepen.

Idioma: todo en español de España (textos de la app, comentarios, README, mensajes de commit).

## Cómo trabajar
- Fase a fase (0 → 6). Al terminar cada fase, para y dame: qué has hecho, cómo has
  comprobado el criterio de aceptación y qué tengo que hacer yo en GitHub (si algo).
- Fases que necesitan mi intervención antes de seguir: 0 (lanzar sondeo.yml),
  3 (esperar dos ejecuciones programadas), 4 (aprobar las 3 maquetas).
- Usa la lista de tareas para que vea el progreso.
- Si tienes el repositorio de GitHub conectado con permiso de escritura, sube tú los
  cambios por fases y lee los registros de Actions con gh. Si no, entrégame
  agenda-deportiva.zip (con la estructura de PLAN.md) y los .yml por separado, y dime
  exactamente qué subir y dónde, en pasos numerados que pueda seguir desde el móvil.

## Restricciones del entorno (importantes)
- Tu entorno solo alcanza GitHub (incluido raw.githubusercontent.com) y los
  repositorios de paquetes. No puedes abrir futbolenlatv, ESPN, Euroliga ni las EPG.
  No intentes rodear el proxy. Programa los lectores contra las muestras reales de la
  rama `muestras` (fase 0) y guarda recortes en motor/tests/muestras/.
- La EPG dobleM sí es accesible:
  https://raw.githubusercontent.com/davidmuma/EPG_dobleM/master/guiatv.xml.gz
- No hay Android SDK y Maven/Google Maven están bloqueados: no puedes compilar la app.
  Escribe el código para que compile a la primera en GitHub Actions y haz siempre las
  comprobaciones finales de PLAN.md (sintaxis con el compilador de Kotlin si existe,
  imports, clases sin resolver, recursos, YAML).
- Versiones fijas (las de Portadas del Día, que ya compilan): Gradle 8.11.1, AGP 8.7.3,
  Kotlin 2.1.0 + plugin compose, Compose BOM 2024.12.01, Navigation Compose 2.8.5,
  WorkManager 2.10.0, DataStore 1.1.1, kotlinx-serialization 1.7.3, OkHttp 4.12.0,
  MaterialKolor 2.0.0. Catálogo en gradle/libs.versions.toml. Sin Room, sin KSP,
  sin Hilt. minSdk 26, target/compile 35. Paquete es.gonzalo.agenda.
- Gradle wrapper: incluye gradle-wrapper.properties pero no el .jar; el flujo de
  Actions usa gradle/actions/setup-gradle con gradle-version fija.
- Firma: keystore fijo generado con keytool, pero NO lo subas al repositorio (es
  público). El flujo lo lee del secret KEYSTORE_B64 (base64) y la contraseña de
  KEYSTORE_PASS. Explícame cómo crear esos secrets desde el móvil.

## Calidad
- Motor: pytest con muestras reales; ninguna fuente puede tumbar el motor; tipado con
  pydantic v2; configuración en YAML, nunca nombres de equipos en el código.
- Respeto a las fuentes: máximo de peticiones por ejecución según PLAN.md,
  User-Agent propio, 2 s entre peticiones al mismo dominio, ETag/If-Modified-Since.
- App: ninguna marca ni escudo de terceros (insignias = monogramas); textos claros;
  accesibilidad básica (contentDescription, contraste, zonas táctiles de 48 dp).
- Horas: UTC en el JSON, Europe/Madrid en la app con java.time.

Empieza por la fase 0. Antes de escribir nada, dime en 5 líneas cómo vas a
organizar el trabajo y qué necesitas de mí.
```

También puedo lanzar a Sonnet como subagente desde esta misma conversación, como se hizo con Portadas del Día; el prompt sirve igual.

## Riesgos y mantenimiento

El mayor riesgo es que futbolenlatv cambie su HTML: es la fuente que más aporta y la más frágil. El diseño lo amortigua con la caché por fuente, la EPG y las reglas de derechos, de modo que una rotura degrada la agenda pero no la vacía.

| Riesgo | Efecto | Mitigación |
| --- | --- | --- |
| futbolenlatv cambia su HTML o limita el acceso | Sin canales a más de 7 días, sin fechas ACB y tenis | Caché de la última lectura buena; `estado.json` lo marca; selectores en un solo módulo con pruebas; aviso en el resumen de Actions cuando una fuente devuelve 0 eventos |
| La EPG dobleM deja de publicarse (es un proyecto de un particular) | Sin confirmación de canal a pocos días | EPG de respaldo configurable (epgshare01, tdtchannels) probada en la fase 0 |
| ESPN o el feed de Euroliga cambian (no son APIs oficiales documentadas) | Huecos de calendario | futbolenlatv y football-data.org como respaldo; pruebas de contrato con las muestras |
| Horas de tenis aproximadas | Hora equivocada o «Por confirmar» hasta la víspera | Refresco cada 3 horas; `time_status` y `time_note` visibles; el aviso usa la hora vigente en ese momento |
| Falsos positivos en la EPG | Canal equivocado | Lista blanca, exclusiones, ventana de hora y pruebas con trampas reales |
| Retrasos o desactivación del cron de GitHub | Datos de más de 3 horas | Aviso en la app a partir de 12 horas; reactivación mensual; botón manual en Actions |
| El APK no compila a la primera | Ronda extra de correcciones | Versiones ya probadas en Portadas, comprobaciones previas y errores resumidos en Actions |

**Mantenimiento previsto:** al empezar cada temporada, revisar `derechos.yaml` y `excepciones.yaml` (nuevos acuerdos, partidos de ETB) y los patrocinadores del Baskonia en `entidades.yaml`. Si una fuente falla varios días seguidos, la pantalla de estado lo dice y `docs/FUENTES.md` explica cómo regenerar sus muestras con `sondeo.yml`.

**Decisiones tomadas** (8/12/2026):

- **Repositorio:** uno solo y público, `agenda-deportiva`, con motor y app; la clave de firma va en *secrets*.
- **Subida del código:** el repositorio se conecta a la sesión de Claude con permiso de escritura; Sonnet sube los cambios y lee los registros de Actions. Los zips quedan solo como plan B.
- **Entidades:** solo las 4. El Alavés femenino, el Castilla y el Real Madrid de baloncesto se tratan como falsos positivos.
- **Mis plataformas:** vienen todas marcadas de fábrica (Movistar Plus+, DAZN, Orange TV, HBO Max y Eurosport, Netflix y el resto). El ajuste se mantiene por si alguna cambia.
- **Avisos:** activados para las 4 entidades, 60 minutos antes de cada partido.

## Fuentes

- [EPG dobleM](https://github.com/davidmuma/EPG_dobleM): descargada y analizada el 8/12/2026.
- [futbolenlatv: Alavés](https://www.futbolenlatv.es/equipo/alaves), [baloncesto](https://www.futbolenlatv.es/deporte/baloncesto) y [tenis](https://www.futbolenlatv.es/deporte/tenis).
- [ESPN: calendario del Real Madrid](https://site.api.espn.com/apis/site/v2/sports/soccer/esp.1/teams/86/schedule?fixture=true) y [marcador ATP](https://site.api.espn.com/apis/site/v2/sports/tennis/atp/scoreboard).
- [ACB: calendario Liga Endesa](https://www.acb.com/es/liga/calendario).
- [euroleaguer (CRAN)](https://rdrr.io/cran/euroleaguer/src/R/utils-internal-apis.R) y [euroleague-api (PyPI)](https://pypi.org/project/euroleague-api/), para las rutas del feed de Euroliga.
- [GitHub: desactivación de flujos programados](https://docs.github.com/en/enterprise-server@3.13/actions/how-tos/managing-workflow-runs-and-deployments/managing-workflow-runs/disabling-and-enabling-a-workflow).
- Derechos y calendarios: enlaces junto a cada tabla de la sección de temporada.
