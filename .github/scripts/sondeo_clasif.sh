#!/usr/bin/env bash
# Sondeo de la fase 4b (segunda pasada): rondas de la clasificación de Euroliga y rankings alternativos.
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
I=https://feeds.incrowdsports.com/provider/euroleague-feeds
for r in 2 8 12 14 16 20 38; do
  f "euroliga-standings-ronda-$r.json" "$I/v2/competitions/E/seasons/E2026/rounds/$r/standings"
done
f euroliga-games-recientes.json "$I/v2/competitions/E/seasons/E2026/games?roundNumber=14"
f euroliga-games-todos.json "$I/v2/competitions/E/seasons/E2026/games"
f euroliga-rondas.json "$I/v2/competitions/E/seasons/E2026/rounds"
f euroliga-seasons.json "$I/v2/competitions/E/seasons"
