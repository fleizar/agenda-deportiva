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
for q in UCAM%20Murcia%20CB Murcia%20CB UCAM%20Murcia%20Basketball Universidad%20Catolica%20Murcia%20Baloncesto Real%20Madrid%20Baloncesto Unicaja Burgos Tenerife; do
  f "tsdb-q-$q.json" "https://www.thesportsdb.com/api/v1/json/123/searchteams.php?t=$q"; sleep 4
done
