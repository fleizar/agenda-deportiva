# Contexto y Especificación de Proyecto: Agenda Deportiva Personal (Estilo WOSTI)

## 1. Objetivo del Proyecto
Desarrollar una aplicación personal (web/PWA o móvil) inspirada en **WOSTI / FutbolenlaTV**, enfocada exclusivamente en monitorizar los próximos partidos, horarios (en hora peninsular española, `Europe/Madrid`) y **canales/plataformas de emisión en España** para cuatro entidades deportivas concretas:

1. **Real Madrid** (Fútbol)
2. **Deportivo Alavés** (Fútbol)
3. **Baskonia** (Baloncesto)
4. **Carlos Alcaraz** (Tenis)

El objetivo es tener una única interfaz limpia, rápida y fiable que resuelva dos preguntas: **cuándo juegan** y **dónde se puede ver exactamente en España** (diferenciando TV de pago, streaming y canales en abierto/autonómicos).

---

## 2. Entidades, Competiciones y Mapa de Derechos en España (Temporada 2026/27)

| Entidad | Deporte | Competiciones principales | Canales / Plataformas en España | Particularidades |
| :--- | :--- | :--- | :--- | :--- |
| **Real Madrid** | Fútbol | LaLiga EA Sports, UEFA Champions League, Copa del Rey, Supercopa | **LaLiga:** Movistar Plus+, DAZN, Orange TV (1 partido/jornada en abierto en Teledeporte). **Champions/Supercopa:** Movistar Plus+, Orange TV. **Copa:** RTVE y Movistar Plus+. | Horarios fijados con 2-4 semanas de antelación. |
| **Deportivo Alavés** | Fútbol | LaLiga EA Sports, Copa del Rey | **LaLiga:** Movistar Plus+, DAZN, Orange TV, Teledeporte (en abierto). **Copa:** RTVE y Movistar Plus+. | Horarios fijados con 2-4 semanas de antelación. |
| **Baskonia** | Baloncesto | Liga Endesa (ACB), Copa del Rey, Euroliga | **ACB/Copa:** DAZN (DAZN Baloncesto, accesible en Movistar/Orange/Vodafone) + **EITB** (ETB1/ETB2/ETB On en abierto en domingos matinales). **Euroliga:** Movistar Plus+ (Deportes por M+ / Baloncesto por M+). | Importante detectar emisiones en abierto en EITB. |
| **Carlos Alcaraz** | Tenis | Grand Slams, Masters 1000, ATP 500, ATP Finals, Copa Davis | **Aus Open y Roland Garros:** Eurosport (HBO Max, Movistar, Orange, Vodafone). **Wimbledon, US Open, Masters 1000, Finals, Davis:** Movistar Plus+. **Godó / Madrid Open (selección):** RTVE / Teledeporte. **Online:** TennisTV. | **Crítico:** El horario exacto (*Order of Play*) suele confirmarse solo 12-24h antes y puede ser aproximado ("No antes de las HH:MM"). |

---

## 3. Arquitectura de Fuentes de Datos (Estrategia en 2 Capas)

Ninguna fuente gratuita cubre al 100% los cuatro perfiles con el dial exacto de España a largo plazo. La aplicación debe implementar una arquitectura desacoplada en **dos capas**:

### Capa A: Calendario y Horarios (Qué y Cuándo)
* **TheSportsDB (`thesportsdb.com`):** Útil para fútbol (Real Madrid, Alavés) y baloncesto (Liga Endesa/Baskonia). Dispone de endpoints de calendario y también endpoints de TV (`lookuptv.php`, `eventstv.php` en planes de pago).
* **Euroleague API (`euroleague-api` en PyPI/GitHub):** API abierta basada en los endpoints oficiales de la Euroliga para obtener el calendario exacto del Baskonia en Europa.
* **Fuentes primarias / Scraping ligero o feeds:**
  * **LaLiga:** `laliga.com/donde-ver-laliga-easports` (incluye operador asignado).
  * **ACB:** `acb.com/es/liga/calendario`.
  * **Tenis (Alcaraz):** `atptour.com` o agregadores como `365scores.com/es/where-to-watch` / `flashscore.es` (requiere refresco más frecuente durante semanas de torneo).

### Capa B: Canales de Emisión en España (Dónde se ve)
* **EPG en formato XMLTV (Cruce automático para eventos a <= 3-4 días vista):**
  * `https://epgshare01.online/epgshare01/epg_ripper_ES1.xml.gz` (~373 canales de España, pago y abierto, horizonte ~3 días).
  * `https://www.open-epg.com/files/spain.xml.gz` (~381 canales de España, horizonte 1-2 días).
  * `https://www.tdtchannels.com/epg/TV.xml.gz` (~183 canales TDT en abierto, incluyendo Teledeporte y ETB1/ETB2, horizonte ~4 días).
* **Agregadores de referencia (para validación o fallback):**
  * `futbolenlatv.es` (origen de datos de WOSTI).
  * `formulatv.com/programacion` (útil para números de dial en Movistar/Orange/Euskaltel).
  * `movistarplus.es/deportes/programacion`.
* **Regla de Fallback (Horizonte > 4 días):** Si un partido aún no aparece en los XMLTV, el sistema debe mostrar el **titular de derechos probable** según la competición (ej. *"Movistar Plus+ / DAZN (Canal por confirmar)"*) con una etiqueta visual de `Estimado` frente a `Confirmado`.

---

## 4. Modelo de Datos Sugerido

```json
{
  "id": "evt_20261210_baskonia_euroliga",
  "entity_id": "baskonia",
  "sport": "basketball",
  "competition": "Euroliga",
  "home_team": "Baskonia",
  "away_team": "Real Madrid Baloncesto",
  "start_time_utc": "2026-12-10T19:30:00Z",
  "time_status": "confirmed", // "confirmed" | "estimated" | "tbd" (útil para tenis)
  "time_note": null, // Ej: "No antes de las 15:00" o "2º turno Pista Central"
  "broadcasts": [
    {
      "channel_name": "Movistar Plus+ Deportes",
      "platform": "Movistar Plus+",
      "is_free_to_air": false,
      "dial_hint": "Dial 63",
      "source": "xmltv_epgshare01",
      "confidence": "confirmed" // "confirmed" | "estimated"
    }
  ],
  "last_updated_utc": "2026-12-08T17:00:00Z"
}
```

---

## 5. Requisitos Funcionales (MVP)

1. **Vista Principal (Agenda Cronológica):**
   * Agrupada por días (*Hoy*, *Mañana*, *Esta semana*, *Próximamente*).
   * Tarjetas limpias con: escudo/icono, nombre del evento, competición, hora local (`Europe/Madrid`) y badges de canales de emisión.
   * Distinción visual clara entre **En abierto (TDT / EITB)** y **Pago / Streaming**.
   * Distinción visual entre canal **Confirmado (EPG/Oficial)** y **Estimado (Derechos)**.
2. **Filtros rápidos:**
   * Filtrar por entidad (Real Madrid, Alavés, Baskonia, Alcaraz) o ver "Todos".
3. **Gestión especial de Tenis (Carlos Alcaraz):**
   * Mostrar estado del torneo actual, ronda y si el partido está "Por confirmar horario" (*TBD*) o con hora aproximada.
4. **Actualización inteligente (Caching & Workers):**
   * Descarga y parseo de ficheros XMLTV una vez cada 6-12 horas (en segundo plano, nunca en tiempo real al abrir la app).
   * Refresco de calendarios de fútbol/baloncesto: 1-2 veces al día.
   * Refresco de tenis: cada 2-3 horas si hay un torneo activo.
5. **Extras deseables (Fase 2):**
   * Exportación / suscripción a calendario `.ics` (iCal) para integrarlo en Google Calendar o Apple Calendar.
   * Notificaciones (ej. Telegram bot o Web Push) 1 hora antes del partido indicando el canal definitivo.

---

## 6. Requisitos No Funcionales y Restricciones

* **Respeto a las fuentes:** Usar siempre caché local (SQLite o PostgreSQL), compresión gzip y frecuencias de actualización conservadoras para no saturar servidores externos.
* **Tolerancia a fallos:** Si un proveedor (ej. un XMLTV o un scraper) falla, la aplicación debe seguir sirviendo los últimos datos cacheados e indicar la fecha de última actualización sin romperse.
* **Despliegue sencillo:** Preferiblemente contenedorizado (Docker / Docker Compose) para poder ejecutarse en un servidor doméstico, VPS barato o plataforma cloud gratuita/económica.

---

## 7. Instrucciones para ti (Opus 5.5)

Actúa como arquitecto de software y desarrollador full-stack senior. Antes de escribir código, necesito que:

1. **Propongas el stack tecnológico óptimo** (por ejemplo: backend en Python/FastAPI para el motor de ingesta/parseo XMLTV + frontend ligero en React/Vite o Next.js como PWA instalable en móvil) y me pidas confirmación.
2. **Diseñes la estructura de carpetas y el plan de implementación por fases**, empezando por un MVP funcional que:
   * Ingiera los XMLTV de España y haga el *matching* difuso (*fuzzy matching*) de títulos de programas con los nombres de nuestros 4 equipos/jugadores.
   * Integre al menos una fuente de calendario por deporte.
   * Exponga una API REST limpia y una interfaz móvil-first.
3. **Identifiques los puntos críticos del *matching* XMLTV** (ej. cómo detectar "Alavés" vs "Deportivo Alavés", o "C. Alcaraz" en la guía de Movistar/Eurosport) y propongas una estrategia de normalización de nombres y alias.