"""Extrae (id, nombre, abreviatura) de la lista de equipos de ESPN.
Uso: espn_ids.py <teams.json> <salida.tsv>   Imprime el id del Alavés (si lo halla)."""
import json
import sys
import unicodedata


def plano(s):
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def equipos(nodo):
    if isinstance(nodo, dict):
        t = nodo.get("team")
        if isinstance(t, dict) and "id" in t:
            yield t
        for v in nodo.values():
            yield from equipos(v)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from equipos(v)


with open(sys.argv[1], encoding="utf-8") as f:
    datos = json.load(f)
vistos, filas = set(), []
for t in equipos(datos):
    if t["id"] in vistos:
        continue
    vistos.add(t["id"])
    filas.append((str(t["id"]), t.get("displayName", ""), t.get("shortDisplayName", ""),
                  t.get("abbreviation", ""), t.get("slug", "")))
with open(sys.argv[2], "w", encoding="utf-8") as f:
    f.write("id\tdisplayName\tshortDisplayName\tabbreviation\tslug\n")
    for fila in filas:
        f.write("\t".join(fila) + "\n")
for fila in filas:
    if "alaves" in plano(fila[1]) or "alaves" in plano(fila[4]):
        print(fila[0])
        break
