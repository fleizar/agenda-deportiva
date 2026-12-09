#!/usr/bin/env bash
# Sondeo de la tarea 4c: URLs de escudos de la Liga ACB (solo se guardan textos; las imágenes no se descargan).
set -u
SALIDA="${SALIDA:-/tmp/escudos}"
UA="AgendaDeportivaPersonal/0.1 (+https://github.com/fleizar/agenda-deportiva; sondeo manual de uso personal)"
mkdir -p "$SALIDA"
INFORME="$SALIDA/informe.tsv"; : > "$INFORME"
f() { # f <fichero> <url>
  local rel="$1" url="$2" out code
  out="$(curl -sS -L --compressed --max-time 60 --connect-timeout 20 -A "$UA" -H 'Accept-Language: es-ES,es;q=0.9,en;q=0.5' \
        -o "$SALIDA/$rel.full" -w '%{http_code}\t%{content_type}\t%{size_download}' "$url" 2>/dev/null)"
  code="${out%%$'\t'*}"
  head -c 900000 "$SALIDA/$rel.full" > "$SALIDA/$rel"; rm -f "$SALIDA/$rel.full"
  case "$code" in 2??) ;; *) head -c 2000 "$SALIDA/$rel" > "$SALIDA/$rel.t"; mv "$SALIDA/$rel.t" "$SALIDA/$rel";; esac
  printf '%s\t%s\t%s\n' "$rel" "$url" "$out" >> "$INFORME"; echo "[$code] $url"; sleep 2
}
f futbolenlatv-baloncesto.html https://www.futbolenlatv.es/deporte/baloncesto
I=https://feeds.incrowdsports.com/provider/euroleague-feeds
f euroliga-clubs-E.json "$I/v2/competitions/E/seasons/E2026/clubs"
f euroliga-clubs-U.json "$I/v2/competitions/U/seasons/U2026/clubs"
f euroliga-clubs-U-2025.json "$I/v2/competitions/U/seasons/U2025/clubs"
for k in 3 123; do
  f "tsdb-acb-$k.json" "https://www.thesportsdb.com/api/v1/json/$k/search_all_teams.php?l=Spanish%20Liga%20ACB"
  f "tsdb-ligas-$k.json" "https://www.thesportsdb.com/api/v1/json/$k/search_all_leagues.php?c=Spain&s=Basketball"
done
for q in Joventut%20Badalona Joventut UCAM%20Murcia Obradoiro Monbus%20Obradoiro Lleida Forca%20Lleida iLerna%20Lleida Leyma%20Coruna Unicaja%20Malaga Real%20Madrid%20Baloncesto Barcelona%20Basket Valencia%20Basket Tenerife Burgos%20Basket Girona; do
  f "tsdb-q-$q.json" "https://www.thesportsdb.com/api/v1/json/123/searchteams.php?t=$q"
done
f acb-clubes.html https://www.acb.com/club
f acb-home.html https://www.acb.com/
f wikipedia-acb-es.html https://es.wikipedia.org/wiki/Liga_ACB_2026-27
f wikipedia-api-acb.json "https://es.wikipedia.org/w/api.php?action=parse&page=Liga_ACB_2026-27&prop=images&format=json"
f espn-bask-esp.json "https://site.api.espn.com/apis/site/v2/sports/basketball/esp.1/teams"
f espn-copa-teams.json "https://site.api.espn.com/apis/site/v2/sports/soccer/esp.copa_del_rey/teams?limit=200"
