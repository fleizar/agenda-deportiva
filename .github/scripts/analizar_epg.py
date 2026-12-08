"""Resumen de un fichero XMLTV (gz o texto plano) sin subir el fichero entero.
Uso: analizar_epg.py <fichero> <prefijo_salida>
Genera <prefijo>_resumen.txt, <prefijo>_canales.tsv y <prefijo>_muestra_entidades.tsv."""
import gzip
import io
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

ruta, prefijo = sys.argv[1], sys.argv[2]
os.makedirs(os.path.dirname(prefijo), exist_ok=True)

with open(ruta, "rb") as f:
    cabecera = f.read(8)
tipo = "gzip" if cabecera[:2] == b"\x1f\x8b" else ("xml" if cabecera.lstrip()[:1] == b"<" else "desconocido")
resumen = [f"bytes: {os.path.getsize(ruta)}", f"tipo detectado: {tipo}", f"primeros bytes: {cabecera!r}"]


def parse_fecha(s):
    m = re.match(r"(\d{14})\s*([+-]\d{4})?", s or "")
    if not m:
        return None
    dt = datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
    if m.group(2):
        off = m.group(2)
        delta = timedelta(hours=int(off[1:3]), minutes=int(off[3:5]))
        dt = dt - (delta if off[0] == "+" else -delta)
    return dt.replace(tzinfo=timezone.utc)


canales, programas, entidades = {}, {}, []
patron = re.compile(r"alav[eé]s|real madrid|baskonia|alcaraz|obradoiro|retransmisi[oó]n deportiva|euroliga|liga endesa", re.I)
primero = ultimo = None
total = 0
try:
    if tipo == "gzip":
        flujo = gzip.open(ruta, "rb")
    elif tipo == "xml":
        flujo = open(ruta, "rb")
    else:
        raise ValueError("el fichero no es XML ni gzip")
    raiz_attr = {}
    for evento, el in ET.iterparse(flujo, events=("start", "end")):
        if evento == "start" and el.tag == "tv":
            raiz_attr = dict(el.attrib)
        if evento != "end":
            continue
        if el.tag == "channel":
            nombres = [d.text or "" for d in el.findall("display-name")]
            canales[el.get("id")] = nombres
            el.clear()
        elif el.tag == "programme":
            total += 1
            cid = el.get("channel")
            programas[cid] = programas.get(cid, 0) + 1
            ini = parse_fecha(el.get("start"))
            if ini:
                primero = ini if primero is None or ini < primero else primero
                ultimo = ini if ultimo is None or ini > ultimo else ultimo
            titulo = (el.findtext("title") or "").strip()
            if len(entidades) < 400 and patron.search(titulo):
                cat = ",".join(c.text or "" for c in el.findall("category"))
                entidades.append((cid, el.get("start", ""), titulo, cat))
            el.clear()
    resumen.append(f"atributos de <tv>: {raiz_attr}")
except Exception as e:  # el análisis nunca debe romper el sondeo
    resumen.append(f"ERROR al analizar: {type(e).__name__}: {e}")

resumen += [f"canales: {len(canales)}", f"programas: {total}",
            f"primer inicio (UTC): {primero}", f"último inicio (UTC): {ultimo}"]
with open(prefijo + "_resumen.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(resumen) + "\n")
with open(prefijo + "_canales.tsv", "w", encoding="utf-8") as f:
    f.write("id\tdisplay-name\tprogramas\n")
    for cid, nombres in canales.items():
        f.write(f"{cid}\t{' | '.join(nombres)}\t{programas.get(cid, 0)}\n")
with open(prefijo + "_muestra_entidades.tsv", "w", encoding="utf-8") as f:
    f.write("canal\tinicio\ttitulo\tcategorias\n")
    for fila in entidades:
        f.write("\t".join(x.replace("\t", " ").replace("\n", " ") for x in fila) + "\n")
print("\n".join(resumen))
