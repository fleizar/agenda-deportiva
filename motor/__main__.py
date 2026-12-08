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
from . import emparejar, excepciones
from .fuentes import epg_doblem, espn, euroliga, futbolenlatv
from .fusionar import fusionar
from .proveedor import Proveedor, ProveedorMuestras, ProveedorRed
from .publicar import construir_agenda, escribir

log = logging.getLogger("motor")

FUENTES = (("futbolenlatv", futbolenlatv), ("espn", espn), ("euroliga", euroliga))


def _ahora(texto: str | None) -> datetime:
    if not texto:
        return datetime.now(timezone.utc).replace(microsecond=0)
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).astimezone(timezone.utc)


def leer_guias(cfg, proveedor, ahora, estados) -> list:
    """EPG principal y, si hace falta, los respaldos configurados. Ninguna guía tumba el motor."""
    programas, estado = epg_doblem.leer(cfg, proveedor, ahora)
    estados[epg_doblem.FUENTE] = estado
    log.info("%s: %s, %d programas%s", epg_doblem.FUENTE, "ok" if estado.ok else "ERROR", len(programas),
             f" ({estado.error})" if estado.error else "")
    for respaldo in epg_doblem.respaldos_a_usar(cfg, doblem_ok=estado.ok):
        extra, est = epg_doblem.leer_respaldo(cfg, proveedor, ahora, respaldo)
        estados[respaldo["id"]] = est
        log.info("%s: %s, %d programas", respaldo["id"], "ok" if est.ok else "ERROR", len(extra))
        programas += extra
    return programas


def calcular(cfg, proveedor: Proveedor, ahora: datetime):
    """Todo el motor salvo escribir: devuelve (eventos, estados de fuente, programas de la EPG) o None
    si ninguna fuente de calendario aportó partidos."""
    partidos, estados = [], {}
    for nombre, modulo in FUENTES:
        encontrados, estado = modulo.leer(cfg, proveedor, ahora)   # nunca lanza
        partidos += encontrados
        estados[nombre] = estado
        log.info("%s: %s, %d partidos%s", nombre, "ok" if estado.ok else "ERROR", len(encontrados),
                 f" ({estado.error})" if estado.error else "")
    if not partidos:
        return None
    partidos += excepciones.partidos_manuales(cfg, ahora)
    avisos: list[str] = []
    eventos = fusionar(cfg, partidos, ahora, avisos)
    if avisos:
        etiquetas = sorted(set(avisos))
        log.warning("Etiquetas de canal de futbolenlatv desconocidas (no están en canales.yaml): %s", etiquetas)
        estados["futbolenlatv"].aviso = f"{len(etiquetas)} etiquetas de canal desconocidas: {', '.join(etiquetas)}"[:300]
    excepciones.aplicar_correcciones(cfg, eventos)
    programas = leer_guias(cfg, proveedor, ahora, estados)
    asignadas = excepciones.asignar(cfg, eventos)
    n = emparejar.aplicar(cfg, eventos, programas, asignadas)
    n += excepciones.aplicar_emisiones(cfg, eventos, asignadas)
    for ev in eventos:
        emparejar.finalizar(cfg, ev)
    log.info("Emisiones confirmadas por guía o excepciones: %d", n)
    desajustes = emparejar.discrepancias_de_hora(cfg, eventos, programas)
    for ev, p in desajustes:
        log.warning("Hora distinta en la guía: %s - %s (%s) sale a las %s UTC y la guía de %s lo emite a las %s UTC",
                    ev.home_team, ev.away_team, ev.id, ev.start_time_utc.strftime("%d/%m %H:%M"),
                    p.canal_epg, p.inicio_utc.strftime("%d/%m %H:%M"))
    if desajustes and epg_doblem.FUENTE in estados and estados[epg_doblem.FUENTE].ok:
        estados[epg_doblem.FUENTE].aviso = f"{len({e.id for e, _ in desajustes})} partidos con hora distinta en la guía"
    return eventos, estados, programas


def ejecutar(proveedor: Proveedor, salida: Path, ahora: datetime) -> int:
    cfg = config_mod.cargar()
    resultado = calcular(cfg, proveedor, ahora)
    if resultado is None:
        log.error("Ninguna fuente aportó partidos: no se escribe agenda.json")
        return 2
    eventos, estados, _ = resultado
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
