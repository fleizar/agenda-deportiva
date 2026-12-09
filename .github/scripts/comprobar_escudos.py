"""Comprueba desde Actions que cada URL de escudo responde 200 con `image/*` y mide sus píxeles (sin guardar nada).

Uso: python comprobar_escudos.py [fichero_con_urls_extra]
Lee `motor/config/escudos.yaml` y, si se indica, un fichero de URLs sueltas. Sale con código 1 si alguna URL de
`escudos.yaml` falla. Escribe una tabla en el resumen del paso.
"""
import os
import struct
import sys
import time
import urllib.request

import yaml

UA = "AgendaDeportivaPersonal/0.1 (+https://github.com/fleizar/agenda-deportiva; comprobacion manual de uso personal)"


def dimensiones(b: bytes, tipo: str) -> str:
    try:
        if b[:8] == b"\x89PNG\r\n\x1a\n":
            ancho, alto = struct.unpack(">II", b[16:24])
            return f"{ancho}x{alto}"
        if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
            if b[12:16] == b"VP8X":
                return f"{1 + int.from_bytes(b[24:27], 'little')}x{1 + int.from_bytes(b[27:30], 'little')}"
            if b[12:16] == b"VP8L":
                v = int.from_bytes(b[21:25], "little")
                return f"{1 + (v & 0x3FFF)}x{1 + ((v >> 14) & 0x3FFF)}"
            if b[12:16] == b"VP8 ":
                return f"{struct.unpack('<H', b[26:28])[0] & 0x3FFF}x{struct.unpack('<H', b[28:30])[0] & 0x3FFF}"
        if b[:3] == b"\xff\xd8\xff":
            return "jpeg"
        if b"<svg" in b[:2000]:
            return "svg"
    except Exception:  # noqa: BLE001
        pass
    return "?"


def probar(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            cuerpo = r.read(200_000)
            tipo = r.headers.get("Content-Type", "")
            return r.status, tipo, dimensiones(cuerpo, tipo), r.headers.get("Content-Length", "")
    except urllib.error.HTTPError as e:
        return e.code, "", "", ""
    except Exception as e:  # noqa: BLE001
        return 0, type(e).__name__, "", ""


def main() -> int:
    urls = []
    cfg = yaml.safe_load(open("motor/config/escudos.yaml", encoding="utf-8")) if os.path.exists("motor/config/escudos.yaml") else {}
    for e in cfg.get("escudos", []):
        for u in e["urls"]:
            urls.append((e["equipo"], u, True))
    if len(sys.argv) > 1:
        urls += [("(extra)", l.strip(), False) for l in open(sys.argv[1]) if l.strip()]
    fallos = 0
    filas = ["| equipo | estado | tipo | píxeles | bytes | url |", "|---|---|---|---|---|---|"]
    for equipo, url, obligatoria in urls:
        st, tipo, dim, n = probar(url)
        ok = st == 200 and tipo.startswith("image/")
        if obligatoria and not ok:
            fallos += 1
        filas.append(f"| {equipo} | {'OK' if ok else 'FALLA'} {st} | {tipo} | {dim} | {n} | {url} |")
        print(filas[-1])
        time.sleep(0.3)
    resumen = os.environ.get("GITHUB_STEP_SUMMARY")
    if resumen:
        with open(resumen, "a", encoding="utf-8") as f:
            f.write("\n".join(filas) + f"\n\nFallos en escudos.yaml: {fallos}\n")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
