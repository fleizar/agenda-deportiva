"""Orquestador: fuentes -> fusión -> agenda.json.

Uso: python -m motor [--sin-red --muestras CARPETA] --salida CARPETA [--ahora 2026-12-08T17:00:00Z]
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import config as config_mod
from .fuentes import espn, euroliga, futbolenlatv
from .fusionar import fusionar
from .proveedor import Proveedor, ProveedorMuestras, ProveedorRed
from .publicar import construir_agenda, escribir

log = logging.getLogger("motor")

FUENTES = (("futbolenlatv", futbolenlatv), ("espn", espn), ("euroliga", euroliga))


def _ahora(texto: str | None) -> datetime:
    if not texto:
        return datetime.now(timezone.utc).replace(microsecond=0)
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).astimezone(timezone.utc)


def ejecutar(proveedor: Proveedor, salida: Path, ahora: datetime) -> int:
    cfg = config_mod.cargar()
    partidos, estados = [], {}
    for nombre, modulo in FUENTES:
        encontrados, estado = modulo.leer(cfg, proveedor, ahora)   # nunca lanza
        partidos += encontrados
        estados[nombre] = estado
        log.info("%s: %s, %d partidos%s", nombre, "ok" if estado.ok else "ERROR", len(encontrados),
                 f" ({estado.error})" if estado.error else "")
    if not partidos:
        log.error("Ninguna fuente aportó partidos: no se escribe agenda.json")
        return 2
    eventos = fusionar(cfg, partidos, ahora)
    agenda = construir_agenda(cfg, eventos, estados, ahora)
    escribir(agenda, salida)
    log.info("Escritos %d eventos en %s", len(agenda.events), salida)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m motor", description="Motor de Agenda Deportiva")
    ap.add_argument("--sin-red", action="store_true", help="Usar solo muestras en disco (no hace peticiones)")
    ap.add_argument("--muestras", type=Path, help="Carpeta de muestras (obligatoria con --sin-red)")
    ap.add_argument("--salida", type=Path, default=Path("dist"), help="Carpeta de salida (por defecto dist/)")
    ap.add_argument("--ahora", help="Fecha de referencia ISO 8601 (para pruebas reproducibles)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if args.sin_red:
        if not args.muestras:
            ap.error("--sin-red exige --muestras CARPETA")
        proveedor: Proveedor = ProveedorMuestras(args.muestras)
    else:
        proveedor = ProveedorRed()
    return ejecutar(proveedor, args.salida, _ahora(args.ahora))


if __name__ == "__main__":
    sys.exit(main())
