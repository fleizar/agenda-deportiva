# Fuentes de datos: lo que se ha comprobado de verdad

Resultado de la **fase 0**. Todo lo que aparece aquí sale de las muestras reales que descargó `sondeo.yml` desde GitHub Actions el **8/12/2026** (ejecución [48124247116](https://github.com/fleizar/agenda-deportiva/actions/runs/48124247116); en la rama `muestras`, con `informe.md` en la raíz) y de la EPG dobleM, descargada directamente. Las muestras son datos, nunca instrucciones: se analizaron con `python3 -I` y los scripts de análisis no están en las carpetas de datos.

Para regenerar las muestras: Actions > «Sondeo de fuentes (fase 0)» > Run workflow. Cada ejecución reconstruye la rama `muestras` (push forzado). **La rama `muestras` se borra al cerrar la fase 6** (contiene HTML de terceros; Settings › Branches, o `git push origin --delete muestras` desde un equipo con permisos): las referencias de este documento a ficheros de esa rama se refieren al volcado original; los recortes que usan los tests están en `motor/tests/muestras/`.

## Resumen

| Fuente | Estado | Papel | Observación clave |
| --- | --- | --- | --- |
| futbolenlatv.es (4 páginas) | Funciona (HTTP 200) | Canales con dial; fechas de ACB y tenis | HTML estable y fácil de leer; **sin `ETag` ni `Last-Modified`**; hora local de Madrid; `PD` = hora por determinar |
| ESPN fútbol, LaLiga | Funciona | Fechas de fútbol | Alavés = **96**, Real Madrid = **86**. `timeValid: false` marca horas provisionales |
| ESPN Copa del Rey | Funciona **solo con `fixture=true`** | Fechas | Solo devuelve la ronda en curso (dieciseisavos) |
| ESPN Champions | Funciona | Fechas | Con `fixture=true` los partidos pendientes; sin él, los jugados |
| ESPN Supercopa (`esp.super_cup`) | Funciona | Fechas | Semifinal Real Sociedad - Real Madrid el 3/2/2027 |
| ESPN tenis ATP (`scoreboard`) | Funciona, pero solo Next Gen ATP Finals | Respaldo | Sin Alcaraz; hay que volver a probar durante el Open de Australia |
| Euroliga (`feeds.incrowdsports.com`) | Funciona | Fechas de Euroliga | Baskonia = **`BAS`**. **Paginado**: 50 por página; `?limit=400` trae los 380 y `?teamCode=BAS` filtra los 38 del Baskonia |
| EPG epgshare01 | Funciona (200) | Respaldo | 256 canales, ~4 días; sin M+ Baloncesto ni DAZN Baloncesto; títulos genéricos |
| EPG open-epg | Funciona (200) | Respaldo | 552 canales, ~3 días; M+ Baloncesto 1 y 2 ausentes; títulos casi siempre genéricos |
| EPG tdtchannels | Funciona (200) | Respaldo de abiertos | 189 canales solo TDT/autonómicos; sin M+, DAZN ni Eurosport |
| EPG dobleM (GitHub) | Funciona | **Principal para canales** | 624 canales, ~7 días, 94,8 MB sin comprimir (no 35 MB), 8,1 MB comprimida |

## 1. futbolenlatv.es

Páginas descargadas (todas 200): `/equipo/real-madrid` (27 partidos), `/equipo/alaves` (24), `/deporte/baloncesto` (1 822 filas, 2,6 MB de HTML) y `/deporte/tenis` (30 filas). Las respuestas llegaron comprimidas (`zstd` las páginas de equipo, deporte; `gzip` el `robots.txt`) detrás de Cloudflare y `curl --compressed` las decodificó. Con `httpx` no se ha probado: conviene que el motor anuncie solo `gzip` en `Accept-Encoding`.

### Cabeceras y cortesía

- Respuesta con `cache-control: private, s-maxage=0, proxy-revalidate` y **sin `ETag` ni `Last-Modified`**: no se pueden hacer peticiones condicionales. La caché por fuente del motor es la única defensa; la página de baloncesto pesa 2,6 MB en cada petición.
- `robots.txt` (761 bytes) no prohíbe las rutas que usamos (`/equipo/...` y `/deporte/...`). Sí prohíbe, entre otras, `/baloncesto`, `/tenis`, `/team`, `/partido`, `/competition`, `/fecha`, `/channel` y `/api`: **no usar esas rutas**. Es una lectura de `robots.txt`, no una autorización expresa del sitio.
- Con nuestro User-Agent propio y 2 s de pausa respondió siempre 200. No se vio desafío anti-bots.

### Estructura de las filas (todas las páginas)

Cada día es una `<table class="tablaPrincipal detalleVacio ...">` dentro de `#utcRelativeContent`. En la página de equipo también hay otras `table.tablaPrincipal` de estadísticas: **solo valen las que contienen `tr.cabeceraTabla`**. Las clases `moreThan3Days`, `moreThan6Days` y `moreThan9Days` indican distancia en días y no hacen falta.

```
table.tablaPrincipal.detalleVacio
├─ tr.cabeceraTabla > td[colspan=5]        «Sábado, 12/12/2026»
└─ tr  (una por partido)
   ├─ td.hora                               «14:00» o «PD»
   ├─ td.detalles  ul > li > div.contenedorImgCompeticion
   │    ├─ span.ajusteDoslineas > a.internalLink > label[title]   competición
   │    └─ span.ajusteDoslineas > span[title]                      fase («1/16 de Final», «Fase Liga», «Liga Regular»)
   ├─ td.local      span[title]  (+ a.internalLink href="/equipo/<slug>" si es el rival)
   ├─ td.visitante  span[title]
   └─ td.canales    ul.listaCanales > li[title]
```

Selectores CSS concretos (válidos en `selectolax` y `BeautifulSoup`):

| Dato | Selector | Notas |
| --- | --- | --- |
| Tablas de día | `#utcRelativeContent table.tablaPrincipal` (descartar las que no tengan `tr.cabeceraTabla`) | 27 de día en Real Madrid y 24 en Alavés (más 1 tabla de estadísticas en cada página) |
| Fecha | `tr.cabeceraTabla td` → extraer `(\d{2})/(\d{2})/(\d{4})` | Texto: `Sábado, 12/12/2026`, `Mañana miércoles, 09/12/2026` o `Partidos de hoy martes, 08/12/2026`. El prefijo varía; la fecha va siempre en `dd/mm/aaaa` |
| Filas de partido | `tr:not(.cabeceraTabla)` dentro de cada tabla de día | Varias por día en baloncesto y tenis |
| Hora | `td.hora` (texto recortado) | `HH:MM` en **Europe/Madrid** o `PD` |
| Competición | `td.detalles label[title]` (atributo `title`); si no hay `label`, `td.detalles span.ajusteDoslineas[title]` | Ver filas especiales |
| Fase / ronda | `td.detalles span.ajusteDoslineas > span[title]` | Opcional |
| Local | `td.local span[title]` | Texto plano en baloncesto y tenis; en fútbol el rival lleva enlace y la propia entidad no |
| Visitante | `td.visitante span[title]` | |
| Canales | `td.canales ul.listaCanales li[title]` | El `title` es el texto completo; coincide con el texto del `<li>` o de su `<a>` |
| En abierto | `li.colorRojo` | Marca gratuito/abierto (ETB2, Teledeporte, TVG, TV3, RTVE Play, YouTube, `DAZN App Gratis`) |
| Hora UTC exacta (solo páginas de equipo de fútbol) | `td.canales meta[itemprop=startDate]` → `content` | Ejemplo `2026-12-12T13:00:00`: **es UTC aunque no lleve `Z`**. Comprobado en 51 de 51 filas contra la hora local convertida, incluidas fechas con horario de verano (`2027-04-04`, 17:00 → `15:00:00`) |
| Estadio (solo páginas de equipo) | `meta[itemprop=name]` dentro de `div[itemprop=location]` | |

Las páginas de baloncesto y tenis **no llevan** `startDate` ni microdatos: la hora se interpreta como Europe/Madrid (contrastado con ESPN para Next Gen: 14:00 en la guía, 13:00Z en ESPN).

### Filas especiales

| Caso | Cómo aparece | Qué hacer |
| --- | --- | --- |
| **«PD»** (hora por determinar) | `td.hora` contiene `PD`. Tenis: 16 de 30 filas; baloncesto: 4 filas (Copa ACB) | `time_status = tbd`, «Hora por confirmar» |
| **«Canal por confirmar»** | `<li title="Canal por confirmar">` sin enlace, clase `canal-sin-enlace` (o vacía). 400 apariciones en las 4 páginas; es el único canal de casi todos los partidos a más de ~4 semanas | Equivale a «sin canal»; aplicar reglas de derechos (Estimado) |
| **Evento de una sola columna** | `<td class="eventoUnaColumna" colspan="2"><span class="eventoUnico">Round Robin</span></td>` en lugar de local y visitante. Pasa en sesiones de torneo (Next Gen) y en la Copa ACB (`1/4 de Final`) | Sin equipos: no es un partido de la entidad; la competición va en `span.ajusteDoslineas[title]` |
| **Rival por decidir** | `span[title="TBD"]` en tenis (semifinal Six Kings Slam: `C. Alcaraz` - `TBD`) | `Rival por decidir` |
| **Canales de afiliación** | `DAZN (Ver en directo)`, `Movistar Plus+ (M8): VER PARTIDO`, `Amazon Prime Video (Ver en directo)`: enlaces a `awin1.com` o `primevideo.com` | No usar el `href`; mapear por texto |
| **Canal genérico** | `DAZN (Ver en directo)` aparece (375 veces) en casi todo el baloncesto ACB | Se trata como «DAZN» (plataforma), no como canal con dial |

### Formatos de dial en el texto del canal

El dial va entre paréntesis al final del `title`. Hay cuatro variantes reales:

| Texto | Significado | Expresión regular propuesta |
| --- | --- | --- |
| `M+ LALIGA (M54 O110)` | Movistar 54, Orange 110 | `\(M(\d+) O(\d+)\)` |
| `M+ Baloncesto (M66)`, `Movistar Plus+ (M8): VER PARTIDO` | Solo Movistar, con prefijo `M` | `\(M(\d+)\)` |
| `M+ Deportes 2 (64)`, `M+ #Vamos Bar (307)` | Solo Movistar, **sin prefijo** | `\((\d+)\)` |
| `M+ Vamos (11 y 50)` | Dos diales de Movistar | `\((\d+) y (\d+)\)` |
| `LaLiga TV Bar`, `Movistar+`, `Netflix`, `HBO MAX` | Sin dial | (sin paréntesis) |

Los diales de Orange solo aparecen en canales de LaLiga, Champions y DAZN. Etiquetas de canal observadas, una vez quitado el dial: `M+ LALIGA`, `M+ LALIGA HDR`, `DAZN LaLiga`, `M+ Liga de Campeones`, `M+ Liga de Campeones 4`, `M+ Vamos`, `M+ Vamos 2`, `M+ Vamos 3`, `M+ #Vamos Bar`, `M+ Baloncesto` (más `2`, `3`, `4`, `5`), `M+ Deportes 2`, `DAZN Baloncesto`, `DAZN Baloncesto 2`, `ETB2 (País Vasco)` (aquí el paréntesis es **ámbito**, no dial), `TVG (Galicia)`, `TV3 (Cataluña)`, `Esport3 (Cataluña)`, `Teledeporte`, `ETB1ON`, `RTVE Play`, `Aragón TV`, `Aragón Play`, `Popular TV Murcia`, `Esport3 Web`, `LaLiga TV M3`, `Siroko TV`, `BalONcesto TV PPV`, `NBA League Pass`, `ATP Tennis TV`, `World Team Tennis YouTube`, `FIBA YouTube`, `Liga U YouTube`, `Marca YouTube`, `Netflix`, `HBO MAX`, `Amazon Prime Video`, `Movistar+`. Por eso el parser de canales debe quitar el dial **solo si el paréntesis contiene `M`, dígitos o `y`**, y dejar `(País Vasco)`, `(Galicia)`, `(Cataluña)` como ámbito autonómico.

### Fútbol: Real Madrid y Alavés

- Nombres de equipo en la guía: `Real Madrid`, `Alavés`, `Deportivo` (RC Deportivo; **nunca** el Alavés), `Athletic Club`, `At. Madrid`, `FC Barcelona`, `Sevilla FC`, `Valencia CF`, `Celta`, `Rayo Vallecano`, `Racing Santander`, `Málaga`, `Elche`, `Levante`, `Real Ávila`, `Girona`, `LASK Linz`, `Shakhtar Donetsk`, `Arsenal`…
- Competiciones: `La Liga EA Sports`, `Copa del Rey` (fase `1/16 de Final`), `Champions League` (fase `Fase Liga`), `Supercopa de España` (fase `Semifinales`).
- La página `equipo/<slug>` es una lista completa del resto de la temporada (Alavés: 23 de LaLiga + 1 de Copa; Real Madrid: 22 de LaLiga + 3 de Champions + Copa + Supercopa), no solo de los televisados. Los canales reales llegan hasta el 4/1/2027, más el clásico del 9/5/2027 (`M+ LALIGA`, que M+ emite por contrato en jornadas completas); el resto trae `Canal por confirmar` y una hora provisional (casi siempre `17:00` locales).
- Ejemplo con todo: `Sábado, 12/12/2026`, `14:00`, `La Liga EA Sports`, `Levante` - `Alavés`, `startDate=2026-12-12T13:00:00`, canales `M+ LALIGA (M54 O110)`, `M+ LALIGA HDR (M440 O111)`, `DAZN (Ver en directo)`, `DAZN App Gratis (Ver gratis)` (`colorRojo`), `LaLiga TV Bar`.
- Ejemplo Champions: `09/12/2026`, `21:00`, `Champions League`, `Fase Liga`, `Arsenal` - `Real Madrid`, `M+ Liga de Campeones (M60 O115)`, `M+ Liga de Campeones 4 (M180 O119)`, `LaLiga TV Bar`.
- `LaLiga TV Bar` es un canal de bares: se puede ignorar.

### Baloncesto: Baskonia

- En esta página el equipo se llama **`Baskonia`** a secas (47 filas hasta el 21/5/2027: 24 de Liga Endesa y 23 de Euroliga; las 23 de Euroliga coinciden con los 23 partidos pendientes del feed). Rivales con otros nombres que en el feed de Euroliga: `Crvena Zvezda MTS Belgrade` (feed: `Crvena Zvezda Meridianbet Belgrade`), `AX Olimpia Milano` (feed: `Armani Olimpia Milan`), `Barça Basket`, `Real Madrid Baloncesto`, `Monbus Obradoiro`, `Básquet Coruña`…
- **Trampa:** `Real Madrid Baloncesto` y `Real Madrid B Baloncesto` contienen «Real Madrid». En la página de baloncesto no hay ningún partido del Real Madrid de fútbol, pero la regla de alias debe excluir `baloncesto`.
- Competiciones: `Liga Endesa` (fase `Liga Regular`), `Euroliga` (`Liga Regular`), `Copa del Rey` (Copa ACB: filas `PD` sin equipos, del 18 al 21/2/2027, canal `DAZN`).
- Partidos del Baskonia en ETB que ya aparecen: 8/12 `ETB2 (País Vasco)` (con `DAZN`, `M+ Vamos (11 y 50)` y `DAZN Baloncesto 2 (M75 O127)`) y 27/12 `ETB2 (País Vasco)`. El resto de la lista cerrada de ETB (28/3 y 18/4) solo trae `DAZN` por ahora; no hay que darlos por perdidos.
- Euroliga trae `Canal por confirmar` casi siempre (19 de las 47 filas del Baskonia lo llevan; salvo 10/12 `M+ Baloncesto 2 (M67)`, 16/12 `Movistar Plus+ (M8)` y 29/12 `M+ Vamos`).

### Tenis: Alcaraz

- Aparece como **`C. Alcaraz`** (4 filas). Puede estar en `td.local` o en `td.visitante`. Hay que filtrar por ese texto: la página es de **todo** el tenis.
- Filas de Alcaraz: 12/12 exhibición `Sao Paulo (Brasil)` (`L. Miguel` - `C. Alcaraz`, `PD`, `Canal por confirmar`); 28/12 `Six Kings Slam` semifinales (`C. Alcaraz` - `TBD`, `PD`, `Netflix`); 12/1/2027 exhibición `Melbourne (Australia)` (`C. Alcaraz` - `C. Ruud`, `PD`, `HBO MAX`); 14/1/2027 `C. Alcaraz` - `A. De Miñaur` (`PD`, `HBO MAX`).
- Otras filas de tenis no son partidos de nadie en concreto (`Next Gen ATP Finals` en `eventoUnaColumna`, `World Team Tennis` de madrugada).
- La hora real (`HH:MM`) aparece solo en torneos con orden de juego (Next Gen). Las exhibiciones de Alcaraz vienen todas con `PD`.

## 2. ESPN (API pública, JSON)

Todas respondieron 200 con `content-encoding: gzip` y `cache-control: max-age` muy corto (1-18 s en calendarios, ~250 s en listas de equipos), **sin `ETag`**. Raíz: `https://site.api.espn.com/apis/site/v2/sports`.

### Identificadores

| Entidad | Id ESPN | Comprobación |
| --- | --- | --- |
| **Deportivo Alavés** | **`96`** (abreviatura `ALA`, slug `esp.alaves`) | Está en `esp.1/teams` y en `esp.copa_del_rey/teams` con el mismo id |
| **Real Madrid** | **`86`** (`RMA`) | Igual en LaLiga, Copa del Rey, Champions (`uefa.champions/teams`) y Supercopa |
| RC Deportivo (**no** el Alavés) | `90` (`DEP`, slug `esp.deportivo_coruna`) | Su nombre en ESPN es `Deportivo` |

La lista completa de `esp.1` está en `espn/esp1-equipos-ids.tsv` de la rama `muestras` (20 equipos).

### URLs que funcionan

| Competición | URL (tras la raíz) | Resultado |
| --- | --- | --- |
| LaLiga, Real Madrid | `/soccer/esp.1/teams/86/schedule?fixture=true` | 22 partidos pendientes |
| LaLiga, Alavés | `/soccer/esp.1/teams/96/schedule?fixture=true` | 23 partidos pendientes |
| Copa del Rey | `/soccer/esp.copa_del_rey/teams/86/schedule?fixture=true` (y `/teams/96/...`) | 1 partido: la ronda en curso (Real Ávila - Real Madrid, 17/12 20:00Z; Girona - Alavés, 16/12 18:00Z). **Sin `fixture=true` devuelve 0 eventos.** Una futura ronda aparecerá cuando se sortee |
| Champions | `/soccer/uefa.champions/teams/86/schedule?fixture=true` | 3 pendientes de la fase liga (9/12, 19/1, 27/1). Sin `fixture=true`: los 5 ya jugados, con marcador |
| Supercopa | `/soccer/esp.super_cup/teams/86/schedule?fixture=true` | Semifinal `2027-02-03T19:00Z`, Real Sociedad - Real Madrid (estadio `Vodafone Park`) |
| Marcador de un día | `/soccer/uefa.champions/scoreboard?dates=20261209` | Todos los partidos de ese día; sirve de contraste |

`?season=2026` no cambia nada. El parámetro `fixture=true` hace que se devuelvan solo los partidos **no jugados**; sin él, solo los jugados (Champions) o ninguno (Copa).

### Forma JSON

`{ timestamp, status, season, team, events[], requestedSeason }`. Cada elemento de `events`:

| Dato | Ruta | Ejemplo / notas |
| --- | --- | --- |
| Id del partido | `id` | `401882769` |
| Fecha UTC | `date` y `competitions[0].date` | `2026-12-13T20:00Z`: UTC, **sin segundos** (formato `%Y-%m-%dT%H:%MZ`) |
| **Hora fiable** | `timeValid` y `competitions[0].timeValid` | `true` solo si la hora está confirmada. Con `false` la hora es un marcador provisional: `20:00Z` hasta el 7/3/2027 y `18:00Z` después |
| Nombre | `name` | **`Visitante at Local`**, es decir, `Osasuna at Real Madrid` = Osasuna visita al Real Madrid. No usarlo para decidir quién es local |
| Local / visitante | `competitions[0].competitors[]` con `homeAway` (`home`/`away`) y `team.id`, `team.displayName` | Nombres de equipo en inglés/ESPN: `Barcelona`, `Atlético Madrid`, `Celta Vigo`, `Sevilla`, `Valencia`, `Deportivo`, `Alavés`, `Real Madrid` |
| Estado | `competitions[0].status.type.{name,state,completed}` | `STATUS_SCHEDULED`/`pre`, `STATUS_FULL_TIME`/`post`; en juego, `STATUS_FIRST_HALF`/`in` |
| Marcador | `competitors[].score.displayValue` (objeto con `value`, `displayValue`) | Solo si hay marcador |
| Estadio | `competitions[0].venue.fullName` | `Santiago Bernabéu`, `Mendizorrotza` (ESPN escribe así el estadio) |
| Competición | `league.slug`, `season.displayName`, `seasonType.name` | `esp.1`; `Round of 32` (Copa), `League Phase` (Champions), `Semifinals` (Supercopa) |
| Emisión | `competitions[0].broadcasts[]` | Cadenas de EE. UU. (`ESPN Deportes`, `ESPN+`): **ignorar** |

### Cruce con futbolenlatv (50 partidos comparados)

- Los **12** partidos con `timeValid: true` coinciden **al minuto** con `startDate` de futbolenlatv.
- Los **38** con `timeValid: false` **difieren en todos los casos**: ESPN pone `20:00Z`/`18:00Z`, futbolenlatv `16:00Z`/`15:00Z`. Son dos marcadores provisionales distintos; ninguno es hora real.
- Regla propuesta para la fase 1: `timeValid=false` → `time_status = estimated` con nota «Hora provisional»; si futbolenlatv trae el partido con canal asignado, su hora gana; si no, se muestra la de ESPN como estimada. No hay que tratar la hora de futbolenlatv sin canal (`Canal por confirmar`, casi siempre 17:00 locales) como confirmada.
- Los rivales se llaman distinto: `At. Madrid` / `Atlético Madrid`, `Celta` / `Celta Vigo`, `Sevilla FC` / `Sevilla`, `Valencia CF` / `Valencia`, `FC Barcelona` / `Barcelona`. El emparejamiento por fecha ±36 h + rival normalizado cubre estos casos.

### Tenis

`/tennis/atp/scoreboard` responde 200 pero solo trae `Next Gen ATP Finals` (Reggio Calabria, 9-11/12): `events[].groupings[].competitions[]`, cada competición con `date` (UTC), `timeValid`, `round.displayName` (`Group Stage`) y `competitors[].athlete.displayName`. No hay ningún partido de Alcaraz (0 apariciones). Confirmado que no sirve como fuente de Alcaraz ahora.

## 3. Euroliga (feed `incrowdsports`)

Base: `https://feeds.incrowdsports.com/provider/euroleague-feeds/v2/competitions/E/seasons/E2026`. No hizo falta probar `api-live.euroleague.net`. Sin `ETag`; `content-encoding: br`.

- **Código del Baskonia: `BAS`** (nombre `Kosner Baskonia Vitoria-Gasteiz`, `abbreviatedName` `Baskonia`, `tvCode` `KBA`, `venueCode` `AUC`, pabellón `BUESA ARENA`, nombre histórico `Saski Baskonia`). Real Madrid = `MAD`, Barça = `BAR`.
- `/clubs`: 20 clubes en `data[]` con `code`, `name`, `abbreviatedName`, `tvCode`, `editorialName`, `venueCode`.
- `/games`: **paginado**. Respuesta `{ status, data[], metadata }`; `metadata` = `{ pageNumber, pageSize: 50, totalItems: 380, totalPages: 8, sort: "date" }`. Orden **descendente** (primero la jornada 38).
  - `?pageNumber=1`, `?page=1&size=100` y `?pageSize=400`: **se ignoran** (devuelven siempre la primera página de 50).
  - **`?limit=400`: devuelve los 380 partidos en una sola respuesta** (733 KB).
  - **`?teamCode=BAS`: devuelve solo los 38 partidos del Baskonia** (73 KB). Es la petición recomendada para el motor (1 petición).
- Forma de cada partido (`data[]`):

| Dato | Ruta | Ejemplo / notas |
| --- | --- | --- |
| Id | `id` (UUID), `identifier` (`E2026_373`), `code` (373) | |
| Fecha y hora | **`date`** | `2026-12-10T18:00:00.000Z`: **UTC con `Z` y milisegundos**. No hay campo de zona horaria separado. Zalgiris - Baskonia: `18:00Z` = 19:00 en Madrid, igual que futbolenlatv |
| Fiabilidad | `confirmedDate`, `confirmedTime` | `true` en los 38 del Baskonia |
| Estado | `status` | `confirmed` (pendiente, 23) o `result` (jugado, 15); también marcador en `home.score`, `away.score` |
| Jornada / fase | `round.round`, `round.name`, `phaseType.code` (`RS`) | Jornada 16 = 10/12 |
| Local / visitante | `home` y `away` con `code`, `name`, `abbreviatedName`, `tla`, `editorialName` | Sin ambigüedad: `home` es el local |
| Pabellón | `venue.name`, `venue.code` | `ZALGIRIO ARENA`, `BUESA ARENA` |
| Emisión | `broadcasters[]` | Solo `EUROLEAGUE.TV`: **no hay canales de España** |

Nombres que difieren de futbolenlatv: `Crvena Zvezda Meridianbet Belgrade`, `Armani Olimpia Milan`, `Hapoel IBI Tel Aviv`, `Maccabi Rapyd Tel Aviv`, `Partizan Mozzart Bet Belgrade`, `Fenerbahce Tarfin Istanbul`, `Valencia Basket`, `LDLC ASVEL Villeurbanne`. Hay que normalizar patrocinadores (ver `entidades.yaml`).

El feed no contiene la fase final (todavía no existe): solo `RS` hasta la jornada 38 (16/4/2027).

## 4. EPG alternativas (respaldo, desactivadas por defecto)

Se descargaron una vez, se analizaron en el ejecutor y **no se subieron los ficheros**, solo el resumen, la lista de canales (`id`, `display-name`, nº de programas) y una muestra de títulos con las entidades. Los tres devuelven `ETag`, `Last-Modified` y `Cache-Control`, así que admiten peticiones condicionales.

| EPG | HTTP | Tamaño (gz) | Canales | Programas | Horizonte (inicio de programas) | Caché |
| --- | --- | --- | --- | --- | --- | --- |
| [epgshare01](https://epgshare01.online/epgshare01/epg_ripper_ES1.xml.gz) | 200 | 2,5 MB | 256 | 21 227 | 7/12 00:00Z → 10/12 23:59Z (~4 días) | `max-age=14400`, `ETag`, Cloudflare |
| [open-epg](https://www.open-epg.com/files/spain.xml.gz) | 200 | 1,3 MB | 552 | 29 116 | 6/12 22:30Z → 10/12 17:05Z (~3 días) | `max-age=0, must-revalidate`, `ETag`, nginx |
| [tdtchannels](https://www.tdtchannels.com/epg/TV.xml.gz) | 200 | 0,6 MB | 189 | 12 228 | 7/12 23:00Z → 11/12 22:30Z (~4 días) | `max-age=180`, `ETag` |

### ¿Incluyen M+, DAZN, ETB?

| Canal buscado | epgshare01 | open-epg | tdtchannels |
| --- | --- | --- | --- |
| M+ LaLiga | Sí (`M+.LALIGA.TV.es`, 109 programas, + 2 y 3) | Sí (`MovistarLaLigaTV.es` 153, `MovistarLaLiga.es` 116…) | No |
| M+ Liga de Campeones | Sí (`Movistar.Liga.de.Campeones.es` 74, + 2-4) | Sí (`MPlusLigaDeCampeones.es` 59, `MovistarLigaDeCampeones.es` 45…) | No |
| **M+ Baloncesto** | **No** | Solo 3, 4 y 5 (6 programas cada uno); **faltan 1 y 2** | No |
| M+ Deportes | Sí (`Movistar.Deportes.1/2/3`) | Sí (`MPlusDeportes.es` 75 …) | No |
| M+ Vamos | Sí (`M+.Vamos.2/3`, `#Vamos.es` 75) | Sí (`MovistarVamos.es` 54, 2, 3) | No |
| DAZN LaLiga | Sí (`DAZN.LaLiga.es` 69, `.2`) | Sí (`DAZNLALIGA.es` 49, `2`) | No |
| **DAZN Baloncesto** | **No** | Sí (`DAZNBaloncesto.es` 26, `2`, `3`) | No |
| Eurosport 1 y 2 | Sí | Sí | No |
| Teledeporte | Sí (`Teledeporte.es`) | Sí | Sí (`TDP.TV`) |
| ETB1 / ETB2 | Sí (`ETB.1.es`, `ETB.2.es`, `ETB1.ON.es`, `ETB2.ON.es`) | Sí (`ETB1.es`, `ETB2.es`…) | Sí (`ETB1.TV`, `ETB2.TV`, `ETB1ON.TV`, `ETB2ON.TV`) |
| TVG2 | Sí (`tvG2.es`) | Sí (`TVG2.es`) | Sí (`TVG2.TV`) |
| HBO Max | Solo `HBO.Max.Avances.es` (avances, no emisiones deportivas) | Solo `HBOMaxAvances.es` | No |

### Calidad para el emparejamiento

- Los títulos de M+ y DAZN en epgshare01 y open-epg son **genéricos** (`Euroliga`, `Liga Endesa`, `Liga Endesa (T26/27)`, `Previa Euroliga de baloncesto`): sin equipos, no se puede casar con un partido. Excepción: open-epg trae `LaLiga EA Sports: Deportivo Alavés - RCD Espanyol de Barcelona` en `MovistarLaLiga.es`.
- epgshare01 (`ETB.2.es`) y open-epg (`ETB2.es`) titulan la emisión de ETB2 como `Baskonia - Obradoiro`, con los equipos (en dobleM es `Retransmisión deportiva`). open-epg la sitúa el 8/12 a las `10:00Z` (11:00 en Madrid, una hora antes que dobleM); epgshare01 la marca el **9/12** a las `11:00Z`, un día después del partido: no se puede fiar de sus fechas. tdtchannels solo la trae en `TVG2.TV` (`Liga Endesa: Baskonia - Obradoiro`, `8/12 10:50Z`, categoría `SPORTS`).
- Zalgiris - Baskonia (Euroliga, 10/12, `M+ Baloncesto 2`) **no aparece** en epgshare01 ni en open-epg.
- Conclusión: ninguna alternativa iguala a dobleM. `tdtchannels` es útil como respaldo para ETB, Teledeporte y TVG2 (abiertos y autonómicos). Siguen desactivadas.

## 5. EPG dobleM (fuente principal de canales)

URL: `https://raw.githubusercontent.com/davidmuma/EPG_dobleM/master/guiatv.xml.gz`. Descargada el 8/12/2026.

- `<tv generator-info-name="dobleM 08/12/2026 16:47">`; fichero `.gz` de **8,1 MB**; sin comprimir **94,8 MB** (el plan hablaba de 35 MB: la lectura en flujo con `iterparse` es obligatoria); **624 canales** y **82 468 programas**.
- Horizonte: hasta el 14/12 (canales deportivos de Movistar y DAZN) y el 15/12 (La 1, ETB, TVG2), es decir, unos 7 días.
- Cada `<programme>` lleva su **propio desfase horario** en `start`/`stop` (`20261208095200 +0100` para canales españoles, `+0000` o `+0200` en canales extranjeros): hay que interpretar siempre el desfase, nunca asumir una zona.
- El `id` del canal es su nombre: `M+ LaLiga HD`, `DAZN LaLiga HD`, `etb2`. **El sufijo `HD` es incoherente** (`M+ LaLiga HD` pero `M+ LaLiga 4`; `M+ Deportes HD` pero `M+ Deportes 3`; `Eurosport 1 HD` pero `Eurosport 2`; `M+ Baloncesto` sin sufijo). Usar el id literal de la tabla siguiente. Cada canal repite el nombre con variantes (`X`, `X.TV`, `X SD`, `X HD`, `X FHD`, `X UHD`, `X 720`, `X 1080`) en varios `<display-name>`. Los canales extranjeros llevan prefijo en el id (`UK | `, `PT | `, `DE | `, `FR · `).
- Categorías (`<category>`, un solo valor): `Sports` en M+, DAZN, TVG2 y en la retransmisión de `etb2`; `Soccer`, `Basketball` o `default` en canales extranjeros; `None` en `etb2 euskera`. No es un filtro fiable por sí sola.

### Ids exactos de la lista blanca

Lista blanca de PLAN.md (M+ LaLiga, M+ Liga de Campeones, M+ Baloncesto, M+ Deportes, M+ Vamos, DAZN LaLiga, DAZN Baloncesto, Eurosport 1 y 2, Teledeporte, La 1, ETB1, ETB2, TVG2) más `Movistar Plus HD`, `DAZN LALIGA EA SPORTS` y las variantes `ON` de ETB, que conviene decidir. Horas en Europe/Madrid.


**M+ LaLiga**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `M+ LaLiga 2 HD` | 14 | 08/12 08:00 → 14/12 12:00 |
| `M+ LaLiga 2 HDR` | 13 | 08/12 12:00 → 14/12 12:00 |
| `M+ LaLiga 3 HD` | 13 | 08/12 12:00 → 14/12 12:00 |
| `M+ LaLiga 4` | 13 | 08/12 12:00 → 14/12 12:00 |
| `M+ LaLiga 5` | 0 | sin programas |
| `M+ LaLiga 6` | 0 | sin programas |
| `M+ LaLiga HD` | 143 | 08/12 06:42 → 14/12 12:00 |
| `M+ LaLiga HDR` | 15 | 08/12 06:30 → 14/12 12:00 |

**M+ Liga de Campeones**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `M+ Liga de Campeones 10` | 19 | 08/12 12:00 → 14/12 12:00 |
| `M+ Liga de Campeones 11` | 19 | 08/12 12:00 → 14/12 12:00 |
| `M+ Liga de Campeones 12` | 19 | 08/12 12:00 → 14/12 12:00 |
| `M+ Liga de Campeones 13` | 19 | 08/12 12:00 → 14/12 12:00 |
| `M+ Liga de Campeones 2 HD` | 34 | 08/12 08:00 → 14/12 12:00 |
| `M+ Liga de Campeones 3 HD` | 29 | 08/12 08:00 → 14/12 12:00 |
| `M+ Liga de Campeones 4` | 25 | 08/12 08:00 → 14/12 12:00 |
| `M+ Liga de Campeones 5` | 27 | 08/12 08:00 → 14/12 12:00 |
| `M+ Liga de Campeones 6` | 25 | 08/12 08:00 → 14/12 12:00 |
| `M+ Liga de Campeones 7` | 25 | 08/12 08:00 → 14/12 12:00 |
| `M+ Liga de Campeones 8` | 25 | 08/12 08:00 → 14/12 12:00 |
| `M+ Liga de Campeones 9` | 25 | 08/12 08:00 → 14/12 12:00 |
| `M+ Liga de Campeones HD` | 102 | 08/12 06:30 → 15/12 01:00 |

**M+ Baloncesto**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `M+ Baloncesto` | 26 | 08/12 08:00 → 14/12 12:00 |
| `M+ Baloncesto 2` | 20 | 08/12 12:00 → 14/12 12:00 |
| `M+ Baloncesto 3` | 21 | 08/12 12:00 → 14/12 12:00 |
| `M+ Baloncesto 4` | 22 | 08/12 12:00 → 14/12 12:00 |
| `M+ Baloncesto 5` | 17 | 08/12 12:00 → 14/12 12:00 |

**M+ Deportes**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `M+ Deportes 2 HD` | 33 | 08/12 12:00 → 14/12 20:00 |
| `M+ Deportes 3` | 21 | 08/12 12:00 → 14/12 20:00 |
| `M+ Deportes 4` | 16 | 08/12 12:00 → 14/12 20:00 |
| `M+ Deportes 5` | 13 | 08/12 12:00 → 14/12 12:00 |
| `M+ Deportes 6` | 13 | 08/12 12:00 → 14/12 12:00 |
| `M+ Deportes 7` | 0 | sin programas |
| `M+ Deportes 8` | 0 | sin programas |
| `M+ Deportes HD` | 123 | 08/12 06:18 → 14/12 20:00 |

**M+ Vamos**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `M+ Vamos 2` | 54 | 08/12 11:50 → 14/12 21:00 |
| `M+ Vamos 3` | 53 | 08/12 08:00 → 14/12 20:00 |
| `M+ Vamos HD` | 107 | 08/12 06:57 → 14/12 21:00 |

**Movistar Plus (generalista)**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `Movistar Plus HD` | 153 | 08/12 06:18 → 15/12 04:43 |

**DAZN LaLiga**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `DAZN LALIGA EA SPORTS` | 89 | 11/12 00:00 → 21/12 21:00 |
| `DAZN LALIGA EA SPORTS 2` | 7 | 20/12 00:00 → 20/12 20:30 |
| `DAZN LaLiga 2 HD` | 45 | 08/12 10:00 → 15/12 01:00 |
| `DAZN LaLiga 3` | 0 | sin programas |
| `DAZN LaLiga 4` | 0 | sin programas |
| `DAZN LaLiga 5` | 0 | sin programas |
| `DAZN LaLiga 6` | 13 | 08/12 12:00 → 14/12 12:00 |
| `DAZN LaLiga HD` | 135 | 08/12 09:00 → 15/12 01:00 |

**DAZN Baloncesto**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `DAZN Baloncesto` | 50 | 08/12 08:30 → 14/12 22:00 |
| `DAZN Baloncesto 2` | 48 | 08/12 06:26 → 14/12 22:00 |
| `DAZN Baloncesto 3` | 44 | 08/12 07:26 → 14/12 22:00 |

**Eurosport**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `Eurosport 1 HD` | 85 | 08/12 07:00 → 14/12 12:00 |
| `Eurosport 2` | 89 | 08/12 06:30 → 14/12 12:00 |

**Teledeporte y La 1**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `La 1 HD` | 122 | 08/12 07:49 → 15/12 02:25 |
| `Teledeporte` | 104 | 08/12 06:45 → 14/12 22:00 |

**ETB**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `etb1` | 261 | 08/12 06:34 → 15/12 04:17 |
| `etb1ON` | 245 | 08/12 06:34 → 15/12 04:37 |
| `etb2` | 201 | 08/12 06:25 → 15/12 04:25 |
| `etb2ON` | 234 | 08/12 06:25 → 15/12 05:10 |

**TVG2**

| id exacto en la EPG | Programas | Primero → último (hora de Madrid) |
| --- | --- | --- |
| `TVG2` | 295 | 08/12 06:32 → 15/12 01:21 |


Notas sobre estos ids:

- **`DAZN LALIGA EA SPORTS`** (con los 89 programas hasta el **21/12**) no estaba en el plan. Es un canal de eventos de DAZN: cada partido se titula tal cual (`Levante UD vs Deportivo Alavés`, `Real Madrid vs CA Osasuna`, `Deportivo La Coruña vs Real Madrid`, `Deportivo Alavés vs Elche CF`), con categoría `None` y relleno `Próximo evento el 12/12 a las 14:00` entre partidos. Ofrece **12 días** de antelación frente a 7: confirma qué partidos de LaLiga emite DAZN con 5 días más. Los nombres son distintos de los de `DAZN LaLiga HD` (`Deportivo Alavés`, `CA Osasuna`) y no llevan `Jornada`. Hay que descartar el relleno.
- `Movistar Plus HD` (M8) emitió en directo `DIRECTO Jornada 11: Básquet Coruña - Real Madrid · Liga Endesa`: M+ saca por el canal generalista un partido ACB por jornada.
- `Teledeporte` solo muestra hoy resúmenes; el partido en abierto de LaLiga y los de Copa se confirmarán cuando se programen.
- `M+ Liga de Campeones 2 HD` … `13`, `M+ LaLiga 2 HD` … `4` y `M+ Deportes 2 HD` … `8`: canales multipartido; hay que incluirlos.

### Cómo titula la guía (muestras reales de hoy)

| Canal (id) | Título | Notas |
| --- | --- | --- |
| `M+ LaLiga HD` | `LALIGA EA SPORTS T26/27 · Jornada 15: Deportivo Alavés - RCD Espanyol de Barcelona` | Reposición |
| `DAZN LaLiga HD` | `DIRECTO Jornada 16: Real Madrid - Osasuna T26/27 · LALIGA EA SPORTS` (13/12, 21:00) | Aquí sí lleva `DIRECTO`. Antes, `DIRECTO Real Madrid - Osasuna T26/27 · DAZN Previa` a las 20:00 |
| `M+ Liga de Campeones HD` | `Jornada 6: Arsenal - Real Madrid T26/27 · UEFA Champions League` (9/12 20:53) | Sin `DIRECTO` |
| `M+ Liga de Campeones HD` y `M+ Vamos HD` | `DIRECTO Jornada 6: Arsenal - Real Madrid T26/27 · UEFA Youth League` (9/12 13:55) | **Trampa:** juvenil, mismo nombre de equipos |
| `M+ Vamos HD`, `DAZN Baloncesto 2` | `Liga Endesa T26/27 · Jornada 11: Baskonia - Obradoiro` (8/12 11:51) | Empieza 9 minutos antes de las 12:00 |
| `TVG2` | `Liga Endesa T26/27 · Jornada 11: Baskonia - Obradoiro` (11:50) | Autonómica gallega |
| `etb2` | `DIRECTO · Retransmisión deportiva` (12:00-13:55) | Sin equipos |
| `etb2 euskera` | `Saskibaloia: Endesa Liga 2026/2027 · Endesa Liga: Kosner Baskonia/Mombus Obradoiro` | Separador `/`; errata `Mombus` |
| `M+ Baloncesto 2` | `DIRECTO Jornada 16: Zalgiris - Baskonia T26/27 · Previa Euroliga de baloncesto` (18:46) y `Jornada 16: Zalgiris - Baskonia T26/27 · Euroliga de baloncesto` (19:00) | La previa no es el partido; el partido está en `M+ Baloncesto 2`; las repeticiones, en `M+ Vamos HD` y `M+ Vamos 3` |
| `DAZN Liga F`, `DAZN 1 HD`, `M+ Vamos 2` | `Liga F T26/27 · Jornada 13: Athletic - Alavés` | **Trampa:** femenino |
| `Sky Sports 16`, `FOX SPORTS`, `ESPN`, `DSPORTS` … | `Alavés vs. Espanyol · Fútbol LaLiga` | **Trampa:** canales extranjeros (separador `vs.`) |
| `El Hormiguero` | `El Hormiguero · Carlos Alcaraz` | **Trampa:** entrevista (categoría `Discussion / Interview / Debate`) |
| `FANPLAY TV Primera Federación 1`, `Primera Federación` | `... Real Madrid Castilla ...` | **Trampa:** filial |
| `Replay`, `Real Madrid TV`, `FIFA+` | Clásicos de otras temporadas | **Trampa:** reposiciones (`T10/11`, `T25/26`) |
| `DAZN Baloncesto 3` | `DIRECTO Jornada 13: Barcelona Atlètic - Real Madrid T26/27 · Liga U` | **Trampa:** Liga U |

Los títulos usan `·` como separador de competición, `T26/27` como temporada, `Jornada N:` y ` - ` entre equipos; a veces `DIRECTO` delante. Los de canales extranjeros usan `vs.` o `vs`.

## 6. Sorpresas y riesgos

1. **Horas provisionales distintas entre ESPN y futbolenlatv** (38 de 50 partidos de fútbol): ninguna es fiable hasta que `timeValid` sea `true` / el partido tenga canal. Mostrar «Hora estimada» en esos partidos y ser conservador con los avisos.
2. **futbolenlatv no admite peticiones condicionales** (sin `ETag`/`Last-Modified`, `cache-control: private`) y la página de baloncesto pesa 2,6 MB: unos 3,2 MB de HTML por ejecución (menos por la red, ya comprimido) y 8 ejecuciones al día según el plan. Es asumible, pero no conviene aumentar la frecuencia.
3. **Cloudflare**: hoy no hay desafío, pero puede aparecer. El motor debe detectar un cuerpo sin `tr.cabeceraTabla` (0 filas) y tratarlo como fallo de fuente, reutilizando la caché.
4. **Nombres de equipos distintos en cada fuente** (`Deportivo` en las dos webs es el RC Deportivo; `Real Madrid Baloncesto` contiene `Real Madrid`; `Crvena Zvezda` con patrocinadores distintos).
5. **ESPN Copa del Rey solo devuelve la ronda en curso** y exige `fixture=true`; octavos y siguientes aparecerán tras el sorteo. Las fechas de la Copa entre rondas hay que tomarlas también de futbolenlatv. Un aviso del motor si un partido de Copa de futbolenlatv no aparece en ESPN evitará fallos silenciosos.
6. **Euroliga**: si se pide `/games` sin parámetros solo se obtienen los 50 partidos más tardíos. Usar siempre `?teamCode=BAS` (o `?limit=400`) y comprobar `metadata.totalItems` frente al número de partidos recibidos.
7. **dobleM es un proyecto de un particular**: el tamaño ya triplica lo anunciado (94,8 MB sin comprimir) y la estructura de ids es irregular. El motor debe tolerar canales desaparecidos y mantener la lista blanca por **id literal** en `canales.yaml`; `DAZN LALIGA EA SPORTS` puede ser un canal nuevo o temporal.
8. **Los canales «M+ Vamos» y «DAZN Baloncesto 2» emiten el mismo partido varias veces** (en directo y repeticiones), con títulos casi iguales: la ventana de hora (25 min antes - 15 después) es imprescindible.
9. **Tenis**: ESPN no sirve para Alcaraz hasta el Open de Australia; sus exhibiciones llegan con `PD` y canal asignado por plataforma (`Netflix`, `HBO MAX`), excepto la de São Paulo (`Canal por confirmar`). La fecha de futbolenlatv en tenis es hora de Madrid.
10. **Zona horaria en dobleM y en las EPG alternativas**: desfases variables por programa; las fechas se normalizan a UTC con el desfase real del atributo.

## 7. Resumen para la fase 1

- Fechas de fútbol: ESPN (`/teams/{86|96}/schedule?fixture=true` en `esp.1`, `esp.copa_del_rey`, `uefa.champions`, `esp.super_cup`), completada con futbolenlatv para canales.
- Fechas de Euroliga: `.../games?teamCode=BAS`.
- Fechas de ACB y tenis: futbolenlatv (`/deporte/baloncesto`, `/deporte/tenis`), con `PD` → `tbd`.
- Canales: futbolenlatv (`li[title]` + dial) y dobleM (ids literales de las tablas anteriores).

## Decisiones tomadas tras la fase 0

Decididas por el usuario el 8/12/2026, después de revisar este documento.

1. **Lista blanca de canales (fase 2):** se añaden `DAZN LALIGA EA SPORTS` y `Movistar Plus HD` a los ids de dobleM de PLAN.md. Este último es el canal por el que M+ emite un partido de ACB por jornada; el primero es el canal de eventos de DAZN y da 12 días de antelación.
2. **Regla de la hora (implementada en la fase 1, `motor/fusionar.py`).** Sustituye a la regla de fusión de PLAN.md solo en lo que cambia la decisión; el resto (identidad por entidad + fecha ±36 h + rival normalizado, nunca pisar con «PD») sigue igual. Por orden:
   1. futbolenlatv con **canal real asignado** (cualquiera salvo «Canal por confirmar» y `LaLiga TV Bar`), hora distinta de «PD» y partido dentro del horizonte: gana futbolenlatv, `confirmed`.
   2. Hora oficial (`timeValid=true` en ESPN; `confirmedDate` y `confirmedTime` en Euroliga): `confirmed`.
   3. Hora de ESPN o Euroliga provisional (`timeValid=false`): `estimated`, `time_note` «Hora estimada».
   4. Solo futbolenlatv: «PD» → `tbd` («Hora por confirmar»); con hora, `confirmed` si está dentro del horizonte y (hay canal real o no es fútbol), y `estimated` en otro caso.

   **Refinamiento propio que conviene validar:** el punto 1 solo vale dentro de `horizonte_hora_confirmada_dias` (35 días, en `entidades.yaml`). Motivo: futbolenlatv asigna canales por contrato a partidos lejanos conservando una hora provisional; por ejemplo, el Real Madrid - Barcelona del 9/5/2027 trae `M+ LALIGA` y las 17:00 locales, mientras que ESPN tiene `timeValid=false`. Sin el límite saldría como `confirmed`. Con él sale `estimated`, que es lo correcto. Igual criterio para ACB y tenis, que solo vienen de futbolenlatv: más allá de 35 días la hora es `estimated`.
3. **EPG alternativas:** desactivadas por defecto. `tdtchannels` queda configurado como respaldo solo para canales en abierto (ETB, Teledeporte, TVG2). Se implementa en la fase 2.
4. **Alavés:** la entidad es el Deportivo Alavés de Vitoria, fútbol masculino, primer equipo, Primera División (ESPN id 96). Su nombre visible en la app y en el JSON es «Alavés», nunca «Deportivo». El RC Deportivo (ESPN id 90) es solo un rival y sale como «RC Deportivo». Liga F, Alavés B y cualquier otro equipo del club quedan fuera. Nombres visibles de las entidades: «Real Madrid», «Alavés», «Baskonia» y «Carlos Alcaraz» (coherentes con `recursos/marca/entidades_marca.json`).

### Hallazgos de la fase 1

- ESPN: cubrir al Real Madrid (LaLiga, Copa, Champions, Supercopa) y al Alavés (LaLiga, Copa) exige **6 peticiones** por ejecución, no las 3 que preveía PLAN.md. Con 2 s de pausa son 12 s por ejecución. Se propone ampliar el límite a 6.
- En las muestras, futbolenlatv y el feed de Euroliga coinciden en la hora de los 23 partidos pendientes del Baskonia salvo uno: Hapoel - Baskonia del 10/2/2027 (19:00 en la guía frente a 19:45 en el feed, sin canal asignado). La regla elige el feed, que es oficial.
- Una página de futbolenlatv sin tablas de día se trata como fallo de fuente. Con un fallo parcial (una página mala de cuatro), se publican las páginas buenas y la fuente queda con `ok: false`.
- Los partidos con hora «PD» (tenis, Copa ACB) llevan `start_time_utc` = 12:00 de Madrid de ese día como marcador y `time_status: "tbd"`: la app debe mostrar «Hora por confirmar» e ignorar la hora.

## Decisiones tomadas tras la fase 1

Aprobadas por el usuario el 8/12/2026 y trasladadas a `docs/PLAN.md` (regla de fusión de fechas y frecuencia de peticiones):

1. **Horizonte de 35 días** (`horizonte_hora_confirmada_dias` en `entidades.yaml`) para dar `confirmed` a una hora porque futbolenlatv ya asigna un canal real. Más allá, la hora sigue siendo `estimated`.
2. **Hasta 6 peticiones a ESPN por ejecución** (Real Madrid: LaLiga, Copa, Champions y Supercopa; Alavés: LaLiga y Copa), en lugar de las 3 previstas.
3. Hora «PD» (`tbd`): la app muestra «Hora por confirmar» e ignora la hora marcador (12:00 de Madrid).
4. Los partidos del día que ya han empezado se siguen publicando (la ventana de publicación llega 24 h hacia atrás).

### Hallazgos de la fase 2

- **Ids de ETB con euskera.** Además de los ids de la lista blanca, dobleM publica `etb1 euskera`, `etb2 euskera`, `etb1ON euskera`, `etb2ON euskera` y `etb1ON TDT euskera`. Entran en `canales.yaml` agrupados con su canal (`etb2`, `etb1_on`…). Solo `etb2 euskera` nombra a los equipos (`Kosner Baskonia/Mombus Obradoiro`); el castellano trae `Retransmisión deportiva`.
- **El título limpio es el `lang="en"`.** El `lang="es"` lleva marcas `[COLOR …]`. El lector prefiere el primero y quita las marcas si solo hay el segundo.
- **Trampas dentro de canales de la lista blanca** (no basta con la lista blanca): `Liga F T26/27 · Jornada 13: Athletic - Alavés` en `M+ Vamos 2`; `Real Madrid - Madrid CFF · Liga F` en `M+ Vamos HD`; `UEFA Youth League` en `M+ Liga de Campeones HD` y `M+ Vamos HD`; `Euroliga de baloncesto: Real Madrid - FC Barcelona` en `M+ Deportes HD`; `Básquet Coruña - Real Madrid` (Liga Endesa) en `Movistar Plus HD` y `DAZN Baloncesto 2`; `Barcelona Atlètic - Real Madrid · Liga U` en `DAZN Baloncesto 3`; reposiciones de otra temporada (`T25/26 · Osasuna - Real Madrid` en `DAZN LaLiga HD`); resúmenes en `Teledeporte` (`Resúmenes UEFA Champions League · Real Madrid - Inter`…). Se descartan por título (`Resúmenes`, `Previa`…), por competición (la del calendario tiene que aparecer en el título), por la categoría de la guía (`Football / Soccer`, `Team sports (excluding football)`, `Tennis / Squash`), por la temporada (`T26/27` o año natural) y por la ventana de hora. Los canales extranjeros (`Sky Sports 16`, `FOX SPORTS`, `ESPN`, `DE | DAZN`…) titulan `A vs. B · Fútbol LaLiga`: aceptarían el partido si no fuera por la lista blanca.
- **Auditoría adversaria con la guía entera (82 468 programas, 624 canales).** Para cada programa que nombra a una entidad, sin lista blanca, se simula un calendario con ese partido: solo se aceptan los programas legítimos del partido (los canales extranjeros solo pasan sin la lista blanca). Con la lista blanca y el calendario real, el resultado con la guía entera es idéntico al del recorte guardado (`AGENDA_EPG_COMPLETA=ruta/guiatv.xml.gz pytest motor/tests/test_emparejar.py`).
- **La guía y el calendario no siempre coinciden en la hora.** Básquet Coruña - Baskonia (13/12): futbolenlatv dice 17:00 de Madrid y la guía de `M+ Vamos HD` y `DAZN Baloncesto 2` lo emite en directo a las 12:21 (partido hacia las 12:30). El motor no corrige la hora (la emisión empieza antes que el partido), pero lo avisa en el log y en `sources.epg_doblem.aviso` de `agenda.json`. Si se confirma, la corrección va en `correcciones` de `excepciones.yaml`.
- **El canal de eventos de DAZN** (`DAZN LALIGA EA SPORTS`, `… 2`) titula `Levante UD vs Deportivo Alavés`, sin competición: `canales.yaml` le asigna `laliga` como competición implícita. Se mapea al canal `dazn_laliga` (el mismo que `DAZN LaLiga HD`).
- **Etiquetas de futbolenlatv.** `DAZN (Ver en directo)` es un canal genérico (`dazn`): se descarta si el partido ya tiene un canal concreto de DAZN. `M+ #Vamos Bar` y `LaLiga TV Bar/M3` son bares y se ignoran. Una etiqueta que no esté en `canales.yaml` se conserva como «desconocida» y aparece en `sources.futbolenlatv.aviso`.
- **tdtchannels** queda configurado (`canales.yaml › epg.respaldo`, modo `solo_si_doblem_falla`, solo canales en abierto: ETB1, ETB1 ON, ETB2, ETB2 ON, TVG2, Teledeporte). No se ha probado en red; la prueba usa un fragmento con el formato documentado en el apartado 4. epgshare01 y open-epg siguen sin usarse.
- **Caché de la EPG.** Resuelto en la fase 3: `ProveedorRed.abrir_condicional` envía `If-None-Match` / `If-Modified-Since` con los validadores guardados en `datos/cache/epg_doblem.json` (ver «Hallazgos de la fase 3»).

## Decisiones tomadas tras la fase 2

- **La guía de TV no mueve la hora (corrección del usuario).** El usuario comprobó en WOSTI (la app de futbolenlatv) que Básquet Coruña - Baskonia (13/12) sigue a las 17:00, de modo que la emisión en directo de la guía a las 12:21 no manda. Regla completa en `docs/PLAN.md` («La guía de TV no mueve la hora»); código en `motor/emparejar.py › contrastar_horas`. El partido se queda a las 17:00 de Madrid, `estimated`, con la nota «La guía de TV lo sitúa a las 12:30» y los canales DAZN y M+ Vamos de futbolenlatv. Solo si no hay hora en ninguna otra fuente (`PD`) se usa la de la guía, redondeada al cuarto de hora siguiente.
- **futbolenlatv se reproduce tal cual (como WOSTI).** Cada emisión lleva `order` (posición en la lista de futbolenlatv) y `venue_only` (canales de hostelería: `LaLiga TV Bar`, `LaLiga TV M3`/`M3 LaLiga TV`, `M+ #Vamos Bar`). `DAZN` y `DAZN App Gratis` son canales distintos y ya no se funden con un canal concreto de DAZN. «Canal por confirmar» no genera emisión. Los canales de hostelería no cuentan como canal en casa: no impiden las estimaciones por derechos ni confirman la hora. Las etiquetas sin mapear se listan en el resumen de cada ejecución.

### Hallazgos de la fase 3 (ejecuciones reales en Actions, 8/12/2026)

- Desde Actions responden las cuatro fuentes y el resultado coincide con las muestras (77 eventos; Real Madrid 19, Alavés 16, Baskonia 38, Alcaraz 4). Sin etiquetas de canal sin mapear.
- **Caché condicional.** Solo la EPG de dobleM (`raw.githubusercontent.com`) devuelve `ETag` (débil, `W/"…"`): en la segunda ejecución con la guía sin cambios se obtuvo `304`. futbolenlatv, ESPN y Euroliga no devuelven `ETag` ni `Last-Modified`: se descargan enteros cada vez (unos 3 MB de HTML, 6 JSON de ESPN y 1 de Euroliga) y su caché solo sirve de respaldo si fallan.
- **Qué se guarda en `datos/cache/` (la rama es pública).** Solo resultados ya procesados, nunca contenido de terceros entero: `futbolenlatv.json`, `espn.json` y `euroliga.json` llevan los partidos normalizados (equipos, competición, hora, canales) con su fecha de obtención; `epg_doblem.json` lleva el `ETag` / `Last-Modified` y solo los programas de los canales de `canales.yaml` en los próximos 8 días (`[canal, inicio, fin, título, categorías]`, con el tiempo en minutos desde 1970). Con un `304` se reutilizan esos programas ya filtrados; si una fuente falla se reutiliza su fichero (72 h como máximo) y se arrastra tal cual a la ejecución siguiente. La rama `datos` no pasa de 1 MB. La guía se regenera varias veces al día, así que muchas ejecuciones traerán `200`.
- **Respaldo ante fallos.** Una fuente que falla (o con `FALLA_FUENTE`) reutiliza su último dato bueno de menos de 72 h; sale con `ok: false`, su error y `last_ok_utc` con la fecha de ese dato. Si fallan las tres fuentes de calendario no se toca la rama `datos`.
- `raw.githubusercontent.com` sirve la rama `datos` con una caché de unos 5 minutos: justo después de una ejecución puede verse el `agenda.json` anterior.
- Una ejecución manual con `falla_fuente` exportaba la variable a `pytest` y rompía las pruebas del CLI: ya no se hereda.

## Logos de canales y equipos (fase 3b)

- **Canales** (`logo_url` en `canales.yaml`). Primero el `<icon src>` del canal en la EPG dobleM, que apunta a `davidmuma/picons_dobleM/master/icon/<nombre>.png`. Para los canales sin entrada en la guía se buscó el PNG en ese repositorio con `.github/workflows/picons.yml`, que lista el árbol con la API de GitHub desde Actions y deja solo las rutas en `muestras/picons_dobleM_rutas.txt` (12 506 rutas; los logos de la carpeta `icon/` son 1 022). Mapeo manual: LaLiga TV Bar → `LaLiga TV BAR`; LaLiga TV → `LaLiga+` (aproximación: no hay icono «LaLiga TV» a secas); M+ #Vamos Bar → `Vamos BAR`; DAZN y DAZN gratis → `DAZN`; Eurosport → `Eurosport 1`; HBO Max → `HBO Max Avances` (el logo es el de HBO Max); TVG, TV3, Esport3, Aragón TV y Popular TV Murcia → su icono homónimo. Cada URL se comprobó con una petición `HEAD` a raw (200 `image/png`).
- **Sin logo** (`logo_url: null`): Netflix, Amazon Prime Video, ATP Tennis TV, los cuatro canales de YouTube, TVE (solo hay `tve UHD` y `Star TVE`) y RTVE Play. No hay icono en `picons_dobleM`.
- **El icono de la EPG a veces da 404.** `DAZN LaLiga 6` declara `DAZN%20LaLiga%206.png`, que no existe: se usa `DAZN 6.png`.
- **Logos de equipos.** ESPN (`schedule?fixture=true`) trae `team.logos[]` con `rel: default` y `dark` en cada competidor; se usa el `default` (`a.espncdn.com/i/teamlogos/soccer/500/<id>.png`). Los partidos de la Euroliga traen `home|away.imageUrls.crest` y `feeds/clubs` trae `images.crest`. Algunos equipos de la Copa del Rey (Real Ávila) no tienen logo en ESPN: `null`. futbolenlatv no da logos. Los recortes de `motor/tests/muestras/` incluyen ahora estos campos, copiados de las muestras reales de la rama `muestras`.
- Solo se guardan URLs en el repositorio y en `agenda.json`; las imágenes las descarga la app en el móvil.

## Clasificaciones y ranking ATP (fase 4b)

Sondeo del 9/12/2026 (flujo `sondeo-clasificaciones.yml`, volcado en `muestras/clasificaciones/`). Fuentes elegidas y descartadas:

| Tabla | Fuente | Notas |
|---|---|---|
| LaLiga, Champions (Fase liga) | ESPN `site.api.espn.com/apis/v2/sports/soccer/{esp.1,uefa.champions}/standings` | JSON con posición, PJ, G-E-P, puntos, diferencia, escudo y zona (`note.description`, color). Un color llega con `##` por error de ESPN: se limpia. No da la forma |
| Euroliga | `feeds.incrowdsports.com/.../seasons/E2026/rounds/{n}/standings` | La tabla solo existe por ronda: se toma la última ronda empezada y, si su tabla viene vacía (`[]`), las dos anteriores. Los demás endpoints de standings dan 404/405 |
| Liga Endesa | Wikipedia (es), «Liga ACB 2026-27» | La web de la ACB se pinta en el cliente (sin datos en el HTML) y Flashscore, Sofascore y Eurobasket bloquean o piden JavaScript. La tabla se localiza por su cabecera (`Equipo, J, G, P, …, PF, PC, DP`), no por posición. La temporada va en la URL de `clasificaciones.yaml`: hay que cambiarla cada verano |
| Ranking ATP | ESPN `site.api.espn.com/apis/site/v2/sports/tennis/atp/rankings` | Top 150 con puntos, puesto anterior, país y bandera; se publican los 100 primeros y Alcaraz esté donde esté. atptour.com y Tennis Abstract descartados (bloqueo y HTML frágil) |

- **Zonas.** ESPN da el texto de la zona (Champions, Europa League, Descenso, Octavos, Play-off…) y se traduce con `zonas_espn`. La Euroliga y la Liga Endesa no las traen: van por posición en `clasificaciones.yaml` (play-off 1-8 y descenso 17-18 en la ACB; 1-6 directo y 7-10 Play-In en la Euroliga).
- **Forma (V/E/D).** Ninguna fuente gratuita la da: `form` va vacío y la app solo pinta los puntos si hay datos.
- **Logos.** ESPN y la Euroliga traen escudo; la tabla de Wikipedia no (la Liga Endesa sale sin escudos en la app).
- **Emparejar equipos.** Por entidad seguida (alias exactos) o por la similitud normalizada de `fusionar`; con empate entre dos filas no se asigna nada. Los nombres que difieren de verdad (At. Madrid / Atlético, Joventut / Asisa Joventut, Barça / FC Barcelona, Bayern) están en `equivalencias`. El «Real Madrid» de baloncesto no es la entidad de fútbol: se distingue por deporte. «Deportivo» solo se empareja con el RC Deportivo.
- **Peticiones.** 5 por ejecución en el peor caso, y solo cuando el dato guardado supera el intervalo (6 h tablas, 24 h ATP); la Euroliga puede añadir hasta 2 más si la ronda actual aún no tiene tabla.

## Escudos de la Liga ACB y otros equipos sin logo (tarea 4c)

La tabla de la Liga Endesa (Wikipedia) y los partidos de futbolenlatv (ACB, Copa ACB) no traen escudo. Sondeo del 9/12/2026
(flujos `sondeo-escudos.yml` y `comprobar-escudos.yml`; solo se guardan textos y URLs, nunca imágenes).

| Fuente | Resultado | Decisión |
|---|---|---|
| Feed de la Euroliga y la Eurocup (`.../clubs`, `images.crest`) | 200, PNG de 360 a 512 px con transparencia. Coinciden 7 de los 18: Real Madrid, Valencia Basket, Baskonia, Barça, Kids&Us Manresa, La Laguna Tenerife y San Pablo Burgos | **Primera opción** (oficial y estable) |
| TheSportsDB (clave pública `123`; con la `3` da 403) | `search_all_teams` solo devuelve 10 equipos de la liga; `searchteams.php?t=` completa Joventut, Obradoiro, Lleida y Murcia («CB Murcia»). PNG de 512 px. Límite de peticiones (429) si se encadenan muchas | **Segunda opción** (solo la imagen, `r2.thesportsdb.com`) |
| futbolenlatv (`<img alt=…>` de la página de baloncesto) | Los 18 equipos y muchos rivales, pero solo en 32 × 32 px (`/img/48`, `/64`, `/100`… dan 404) | **Última opción** |
| acb.com | Se pinta en el cliente: sin imágenes en el HTML estático | Descartada |
| Wikipedia (es) | La tabla de la liga no lleva escudos; los de los clubes son ficheros sueltos en Commons con licencias distintas | Descartada |
| ESPN | Sin baloncesto español (`basketball/esp.1` da 404). En la Copa del Rey de fútbol solo faltan equipos de categorías bajas, sin fuente fiable | Sin cambios |

- **Configuración:** `motor/config/escudos.yaml` (equipo canónico de la tabla, alias de patrocinador y calendarios, y sus URLs por orden de preferencia). El motor (`motor/escudos.py`) rellena `logo_url` de las filas de `standings` y `home_logo_url` / `away_logo_url` de los eventos **solo si la fuente principal no lo trae**, y publica la primera URL. Se compara por nombre normalizado y dentro del mismo deporte.
- **Comprobación:** el flujo «Comprobar escudos» pide cada URL de `escudos.yaml` y exige 200 e `image/*`.
- **Mantenimiento:** al empezar cada temporada hay que revisar los alias (cambian los patrocinadores) y los equipos nuevos.
- **Sin escudo:** Real Ávila (Copa del Rey de fútbol, ninguna fuente fiable); la app seguirá pintando sus iniciales. Los 18 equipos de la Liga Endesa tienen escudo; el de UCAM Murcia, Joventut, Obradoiro y Lleida viene de TheSportsDB y puede estar desactualizado (cambios de patrocinador en el nombre, no en el escudo).
