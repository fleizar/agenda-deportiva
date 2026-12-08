"""Genera informe.md a partir del TSV de peticiones del sondeo."""
import sys
from datetime import datetime, timezone

tsv, salida = sys.argv[1], sys.argv[2]
filas = [l.rstrip("\n").split("\t") for l in open(tsv, encoding="utf-8") if l.strip()]
ahora = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
out = [
    "# Informe del sondeo (fase 0)", "",
    f"Generado: {ahora}", "",
    "| Fuente | URL | HTTP | Bytes | Fecha UTC | Tipo de contenido | Fichero | Nota | Cabeceras de caché |",
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
]
for r in filas:
    r += [""] * (9 - len(r))
    f = [c.replace("|", "\\|") for c in r]
    out.append(f"| {f[0]} | {f[1]} | {f[2]} | {f[3]} | {f[4]} | {f[5]} | {f[6]} | {f[7]} | {f[8]} |")
bien = sum(1 for r in filas if r[2].startswith("2"))
out += ["", f"Peticiones: {len(filas)}; correctas (2xx): {bien}; con error: {len(filas) - bien}.", ""]
with open(salida, "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
