#!/usr/bin/env bash
# Sondeo de la fase 0: descarga cada fuente una vez y deja el resultado en $SALIDA.
# Ninguna descarga fallida hace fallar el script: se registra código HTTP y tamaño.
set -u

SALIDA="${SALIDA:-/tmp/muestras}"
TMP="${TMP:-/tmp/sondeo_tmp}"
UA="AgendaDeportivaPersonal/0.1 (+https://github.com/fleizar/agenda-deportiva; sondeo manual de uso personal)"
AQUI="$(cd "$(dirname "$0")" && pwd)"
TSV="$TMP/peticiones.tsv"

mkdir -p "$SALIDA" "$TMP"
: > "$TSV"

# fetch <fuente> <url> <ruta relativa en SALIDA> [guardar=si|no]
# Con guardar=no el cuerpo va a $TMP (no se sube a la rama).
fetch() {
  local fuente="$1" url="$2" rel="$3" guardar="${4:-si}" destino
  if [ "$guardar" = "si" ]; then destino="$SALIDA/$rel"; else destino="$TMP/$rel"; fi
  mkdir -p "$(dirname "$destino")"
  local fecha code ctype err
  fecha="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  err="$TMP/curl.err"
  local out
  out="$(curl -sS -L --compressed --max-time 90 --connect-timeout 20 --max-filesize 157286400 \
        -A "$UA" -H 'Accept-Language: es-ES,es;q=0.9,en;q=0.5' \
        -D "$TMP/cabeceras.txt" -o "$destino" -w '%{http_code}\t%{content_type}' "$url" 2>"$err")"
  local rc=$?
  code="${out%%$'\t'*}"; ctype="${out#*$'\t'}"
  [ -n "$code" ] || code="000"
  local bytes=0
  [ -f "$destino" ] && bytes="$(wc -c < "$destino" | tr -d ' ')"
  # Cabeceras útiles para el diseño de la caché (de la última respuesta, tras redirecciones)
  local cab=""
  if [ -f "$TMP/cabeceras.txt" ]; then
    cab="$(tr -d '\r' < "$TMP/cabeceras.txt" | awk '{l=tolower($0)} l ~ /^http\//{b=""} l ~ /^(etag|last-modified|cache-control|content-encoding|server|retry-after|x-ratelimit-remaining):/{b=b $0 "; "} END{print b}' | cut -c1-300)"
    rm -f "$TMP/cabeceras.txt"
  fi
  local nota=""
  [ $rc -ne 0 ] && nota="curl rc=$rc: $(tr '\n' ' ' < "$err" | cut -c1-160)"
  # En respuestas no 2xx solo se conservan los primeros 20 KB (páginas de error)
  if [ "$guardar" = "si" ] && [ -f "$destino" ]; then
    case "$code" in 2??) ;; *) head -c 20000 "$destino" > "$destino.tmp" && mv "$destino.tmp" "$destino";; esac
  fi
  [ "$guardar" = "si" ] || rel="(no se sube) $rel"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$fuente" "$url" "$code" "$bytes" "$fecha" "$ctype" "$rel" "$nota" "$cab" >> "$TSV"
  echo "[$code] $bytes B  $url"
  sleep 2   # cortesía: 2 s entre peticiones
  return 0
}

ok() { # ¿la última petición con esa ruta fue 2xx?
  awk -F'\t' -v r="$1" '$7==r {c=$3} END {exit !(c ~ /^2/)}' "$TSV"
}

echo "== futbolenlatv.es =="
B=https://www.futbolenlatv.es
fetch futbolenlatv "$B/robots.txt" futbolenlatv/robots.txt
fetch futbolenlatv "$B/equipo/real-madrid" futbolenlatv/equipo-real-madrid.html
fetch futbolenlatv "$B/equipo/alaves" futbolenlatv/equipo-alaves.html
fetch futbolenlatv "$B/deporte/baloncesto" futbolenlatv/deporte-baloncesto.html
fetch futbolenlatv "$B/deporte/tenis" futbolenlatv/deporte-tenis.html

echo "== ESPN =="
E=https://site.api.espn.com/apis/site/v2/sports
fetch espn "$E/soccer/esp.1/teams/86/schedule?fixture=true" espn/esp1-realmadrid-schedule.json
fetch espn "$E/soccer/esp.1/teams" espn/esp1-teams.json
# Id del Alavés a partir de la lista de equipos
ID_ALAVES=""
if [ -f "$SALIDA/espn/esp1-teams.json" ]; then
  python3 -I "$AQUI/espn_ids.py" "$SALIDA/espn/esp1-teams.json" "$SALIDA/espn/esp1-equipos-ids.tsv" > "$TMP/id_alaves.txt" 2>"$TMP/id_alaves.err" || true
  ID_ALAVES="$(head -n1 "$TMP/id_alaves.txt" | tr -dc '0-9')"
fi
echo "Id ESPN del Alavés detectado: '${ID_ALAVES}'"
if [ -n "$ID_ALAVES" ]; then
  fetch espn "$E/soccer/esp.1/teams/$ID_ALAVES/schedule?fixture=true" espn/esp1-alaves-schedule.json
fi
fetch espn "$E/soccer/esp.1/teams/86" espn/esp1-realmadrid-equipo.json
# Copa del Rey
fetch espn "$E/soccer/esp.copa_del_rey/teams/86/schedule?fixture=true" espn/copa-realmadrid-schedule-fixture.json
fetch espn "$E/soccer/esp.copa_del_rey/teams/86/schedule" espn/copa-realmadrid-schedule.json
fetch espn "$E/soccer/esp.copa_del_rey/teams/86/schedule?fixture=true&season=2026" espn/copa-realmadrid-schedule-season2026.json
fetch espn "$E/soccer/esp.copa_del_rey/teams" espn/copa-teams.json
fetch espn "$E/soccer/esp.copa_del_rey/scoreboard" espn/copa-scoreboard.json
if [ -n "$ID_ALAVES" ]; then
  fetch espn "$E/soccer/esp.copa_del_rey/teams/$ID_ALAVES/schedule?fixture=true" espn/copa-alaves-schedule-fixture.json
fi
# Champions League
fetch espn "$E/soccer/uefa.champions/teams/86/schedule?fixture=true" espn/champions-realmadrid-schedule-fixture.json
fetch espn "$E/soccer/uefa.champions/teams/86/schedule" espn/champions-realmadrid-schedule.json
fetch espn "$E/soccer/uefa.champions/teams/86/schedule?fixture=true&season=2026" espn/champions-realmadrid-schedule-season2026.json
fetch espn "$E/soccer/uefa.champions/teams" espn/champions-teams.json
fetch espn "$E/soccer/uefa.champions/scoreboard" espn/champions-scoreboard.json
fetch espn "$E/soccer/uefa.champions/scoreboard?dates=20261209" espn/champions-scoreboard-20261209.json
# Supercopa de España (se prueba el identificador de liga más probable)
fetch espn "$E/soccer/esp.super_cup/teams/86/schedule?fixture=true" espn/supercopa-realmadrid-schedule-fixture.json
fetch espn "$E/soccer/esp.super_cup/scoreboard" espn/supercopa-scoreboard.json
# Tenis
fetch espn "$E/tennis/atp/scoreboard" espn/tenis-atp-scoreboard.json

echo "== Euroliga =="
F=https://feeds.incrowdsports.com/provider/euroleague-feeds/v2/competitions/E/seasons/E2026
fetch euroliga "$F/games" euroliga/feeds-games.json
fetch euroliga "$F/clubs" euroliga/feeds-clubs.json
# El feed devuelve páginas de 50 partidos: se prueban las variantes de paginación habituales
if ok euroliga/feeds-games.json; then
  fetch euroliga "$F/games?pageNumber=1" euroliga/feeds-games-pageNumber1.json
  fetch euroliga "$F/games?pageSize=400" euroliga/feeds-games-pageSize400.json
  fetch euroliga "$F/games?page=1&size=100" euroliga/feeds-games-page1-size100.json
  fetch euroliga "$F/games?limit=400" euroliga/feeds-games-limit400.json
  fetch euroliga "$F/games?teamCode=BAS" euroliga/feeds-games-teamCodeBAS.json
  fetch euroliga "$F/games?pageSize=400&sort=date" euroliga/feeds-games-pageSize400-sortdate.json
fi
if ! ok euroliga/feeds-games.json; then
  A=https://api-live.euroleague.net
  fetch euroliga "$A/v2/competitions/E/seasons/E2026/games" euroliga/apilive-v2-games.json
  fetch euroliga "$A/v2/competitions/E/seasons/E2026/clubs" euroliga/apilive-v2-clubs.json
  fetch euroliga "$A/v1/schedules?seasonCode=E2026" euroliga/apilive-v1-schedules.xml
  fetch euroliga "$A/v1/teams?seasonCode=E2026" euroliga/apilive-v1-teams.xml
fi

echo "== EPG alternativas (solo cabecera, tamaño y lista de canales) =="
epg() { # nombre url
  fetch "epg-$1" "$2" "epg/$1.bruto" no
  if [ -f "$TMP/epg/$1.bruto" ]; then
    python3 -I "$AQUI/analizar_epg.py" "$TMP/epg/$1.bruto" "$SALIDA/epg/$1" || true
  fi
}
epg epgshare01 https://epgshare01.online/epgshare01/epg_ripper_ES1.xml.gz
epg open-epg https://www.open-epg.com/files/spain.xml.gz
epg tdtchannels https://www.tdtchannels.com/epg/TV.xml.gz

echo "== informe =="
python3 -I "$AQUI/informe.py" "$TSV" "$SALIDA/informe.md"
cat "$SALIDA/informe.md"
exit 0
