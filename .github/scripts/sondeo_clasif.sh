#!/usr/bin/env bash
# Sondeo de la fase 4b: clasificaciones (LaLiga, Champions, Euroliga, Liga Endesa) y ranking ATP.
# Solo guarda muestras (máx. 600 KB cada una) y un informe; ninguna descarga fallida hace fallar el script.
set -u
SALIDA="${SALIDA:-/tmp/clasif}"
UA="AgendaDeportivaPersonal/0.1 (+https://github.com/fleizar/agenda-deportiva; sondeo manual de uso personal)"
mkdir -p "$SALIDA"
INFORME="$SALIDA/informe.tsv"; : > "$INFORME"
f() { # f <ruta relativa> <url>
  local rel="$1" url="$2" out code
  out="$(curl -sS -L --compressed --max-time 60 --connect-timeout 20 -A "$UA" -H 'Accept-Language: es-ES,es;q=0.9,en;q=0.5' \
        -o "$SALIDA/$rel.full" -w '%{http_code}\t%{content_type}\t%{size_download}' "$url" 2>/dev/null)"
  code="${out%%$'\t'*}"
  head -c 600000 "$SALIDA/$rel.full" > "$SALIDA/$rel"; rm -f "$SALIDA/$rel.full"
  case "$code" in 2??) ;; *) head -c 3000 "$SALIDA/$rel" > "$SALIDA/$rel.t"; mv "$SALIDA/$rel.t" "$SALIDA/$rel";; esac
  printf '%s\t%s\t%s\n' "$rel" "$url" "$out" >> "$INFORME"; echo "[$code] $url"; sleep 2
}
E=https://site.api.espn.com/apis/v2/sports
f espn-laliga-standings.json "$E/soccer/esp.1/standings"
f espn-laliga-standings-2026.json "$E/soccer/esp.1/standings?season=2026"
f espn-champions-standings.json "$E/soccer/uefa.champions/standings"
f espn-champions-standings-2026.json "$E/soccer/uefa.champions/standings?season=2026"
f espn-atp-rankings.json "https://site.api.espn.com/apis/site/v2/sports/tennis/atp/rankings"
f espn-atp-rankings-web.json "https://site.web.api.espn.com/apis/v2/sports/tennis/atp/rankings"
f espn-atp-rankings-core.json "https://sports.core.api.espn.com/v2/sports/tennis/leagues/atp/rankings"
f espn-basketball-leagues.json "https://sports.core.api.espn.com/v2/sports/basketball/leagues?limit=200"
f espn-liga-acb.json "$E/basketball/esp.acb/standings"
I=https://feeds.incrowdsports.com/provider/euroleague-feeds
f euroliga-standings-v2.json "$I/v2/competitions/E/seasons/E2026/standings"
f euroliga-standings-v3-rounds.json "$I/v3/competitions/E/seasons/E2026/rounds/1/standings"
f euroliga-standings-basic.json "$I/v3/competitions/E/seasons/E2026/standings/basic"
f euroliga-standings-v3.json "$I/v3/competitions/E/seasons/E2026/standings"
f euroliga-standings-v2-basic.json "$I/v2/competitions/E/seasons/E2026/standings/basic"
f euroliga-standings-v2-round.json "$I/v2/competitions/E/seasons/E2026/rounds/1/standings"
f euroliga-clubs.json "$I/v2/competitions/E/seasons/E2026/clubs"
f acb-clasificacion.html "https://www.acb.com/clasificacion"
f acb-clasificacion-temporada.html "https://www.acb.com/clasificacion/temporada_id/2026"
f acb-home.html "https://www.acb.com/"
f wikipedia-acb.html "https://en.wikipedia.org/wiki/2026%E2%80%9327_Liga_ACB_season"
f wikipedia-acb-es.html "https://es.wikipedia.org/wiki/Liga_ACB_2026-27"
f eurobasket-acb.html "https://www.eurobasket.com/Spain/basketball-Liga-ACB-Standings.aspx"
f flashscore-acb.html "https://www.flashscore.es/baloncesto/espana/acb/clasificacion/"
f sofascore-acb.json "https://api.sofascore.com/api/v1/unique-tournament/264/season/0/standings/total"
f futbolenlatv-clasificacion.html "https://www.futbolenlatv.es/clasificacion"
f atptour-rankings.html "https://www.atptour.com/en/rankings/singles"
f wikipedia-atp.html "https://en.wikipedia.org/wiki/ATP_rankings"
f tennisabstract-atp.html "https://www.tennisabstract.com/reports/atpRankings.html"
f ultimatetennis-atp.html "https://www.ultimatetennisstatistics.com/rankingsTable?rankType=RANK&season=&date=&current=true&rowCount=100&current=1&searchPhrase=&_=1"
f espn-atp-rankings-site-v2b.json "https://site.api.espn.com/apis/site/v2/sports/tennis/atp/rankings?limit=100"
f espn-atp-web-site.json "https://site.web.api.espn.com/apis/site/v2/sports/tennis/atp/rankings"
