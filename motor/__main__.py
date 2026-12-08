"""Orquestador: fuentes -> fusión -> agenda.json.

Uso: python -m motor [--sin-red --muestras CARPETA] --salida CARPETA [--ahora 2026-12-08T17:00:00Z]
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import config as config_mod
from . import emparejar, excepciones
from .fuentes import epg_doblem, espn, euroliga, futbolenlatv
from .fusionar import fusionar
from .proveedor import ConFallos, Proveedor, ProveedorMuestras, ProveedorRed
from .publicar import construir_agenda, escribir

log = logging.getLogger("motor")

FUENTES = (("futbolenlatv", futbolenlatv), ("espn", espn), ("euroliga", euroliga))


def _ahora(texto: str | None) -> datetime:
    if not texto:
        return datetime.now(timezone.utc).replace(microsecond=0)
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).astimezone(timezone.utc)


def marcar_degradadas(estados, proveedor) -> None:
    """Una fuente que ha servido datos de la caché por un fallo queda con `ok: false` y su error, con la fecha
    del último dato bueno en `last_ok_utc`. Los datos se publican igual."""
    for fuente, recursos in getattr(proveedor, "degradadas", {}).items():
        estado = estados.get(fuente)
        if estado is None:
            continue
        antiguo = min(r["fetched_utc"] for r in recursos)
        errores = sorted({r["error"] for r in recursos})
        estado.ok = False
        estado.error = f"{'; '.join(errores)} (datos de la caché del {antiguo})"[:300]
        estado.last_ok_utc = datetime.fromisoformat(antiguo.replace("Z", "+00:00"))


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
        estados["futbolenlatv"].aviso = f"{len(etiquetas)} etiquetas de canal sin mapear: {', '.join(etiquetas)}"[:300]
        estados["futbolenlatv"].unmapped_labels = etiquetas
    excepciones.aplicar_correcciones(cfg, eventos)
    programas = leer_guias(cfg, proveedor, ahora, estados)
    marcar_degradadas(estados, proveedor)
    discrepancias = emparejar.contrastar_horas(cfg, eventos, programas)   # antes de emparejar: la hora de la guía puede fijar un «PD»
    for c in discrepancias:
        ev = next(e for e in eventos if e.id == c.evento_id)
        log.warning("Hora de la guía distinta: %s - %s (%s): calendario %s UTC, guía %s UTC (%s): %s",
                    ev.home_team, ev.away_team, ev.id, c.hora_calendario.strftime("%d/%m %H:%M"),
                    c.hora_guia.strftime("%d/%m %H:%M"), ", ".join(c.canales),
                    {"marcada_estimada": f"se mantiene el calendario; la guía lo sitúa a las {c.hora_madrid} de Madrid",
                     "hora_de_la_guia": f"sin hora en otras fuentes: se usa las {c.hora_madrid} de Madrid",
                     "sin_cambio": f"sin cambio ({c.motivo})"}[c.accion])
    asignadas = excepciones.asignar(cfg, eventos)
    n = emparejar.aplicar(cfg, eventos, programas, asignadas)
    n += excepciones.aplicar_emisiones(cfg, eventos, asignadas)
    for ev in eventos:
        emparejar.finalizar(cfg, ev)
    log.info("Emisiones confirmadas por guía o excepciones: %d", n)
    if discrepancias and estados.get(epg_doblem.FUENTE) and estados[epg_doblem.FUENTE].ok:
        estados[epg_doblem.FUENTE].aviso = f"{len(discrepancias)} partidos con la hora de la guía distinta a la del calendario"
        estados[epg_doblem.FUENTE].discrepancias = [
            {"event_id": c.evento_id, "calendar_utc": c.hora_calendario.strftime("%Y-%m-%dT%H:%M:%SZ"),
             "guide_start_utc": c.hora_guia.strftime("%Y-%m-%dT%H:%M:%SZ"), "guide_madrid": c.hora_madrid,
             "action": c.accion, "reason": c.motivo or None, "channels": list(c.canales)}
            for c in discrepancias]
    return eventos, estados, programas


def ejecutar(proveedor: Proveedor, salida: Path, ahora: datetime) -> int:
    cfg = config_mod.cargar()
    resultado = calcular(cfg, proveedor, ahora)
    if resultado is None:
        log.error("Ninguna fuente aportó partidos: no se escribe agenda.json")
        return 2
    eventos, estados, _ = resultado
    if all(not estados[nombre].ok for nombre, _ in FUENTES):
        log.error("Todas las fuentes de calendario fallan: no se escribe agenda.json")
        return 3
    agenda = construir_agenda(cfg, eventos, estados, ahora)
    escribir(agenda, salida, getattr(proveedor, "registro", None))
    log.info("Escritos %d eventos en %s", len(agenda.events), salida)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m motor", description="Motor de Agenda Deportiva")
    ap.add_argument("--sin-red", action="store_true", help="Usar solo muestras en disco (no hace peticiones)")
    ap.add_argument("--muestras", type=Path, help="Carpeta de muestras (obligatoria con --sin-red)")
    ap.add_argument("--salida", type=Path, default=Path("dist"), help="Carpeta de salida (por defecto dist/)")
    ap.add_argument("--cache-previa", type=Path, help="Caché de la ejecución anterior (rama `datos`, carpeta cache/)")
    ap.add_argument("--cache-nueva", type=Path, help="Dónde guardar la caché de esta ejecución (por defecto SALIDA/cache)")
    ap.add_argument("--falla", default=os.environ.get("FALLA_FUENTE", ""),
                    help="Fuentes a las que simular una caída, separadas por comas (por defecto, la variable FALLA_FUENTE)")
    ap.add_argument("--ahora", help="Fecha de referencia ISO 8601 (para pruebas reproducibles)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ahora = _ahora(args.ahora)
    falla = frozenset(x.strip() for x in args.falla.replace(";", ",").split(",") if x.strip())
    desconocidas = falla - {n for n, _ in FUENTES} - {"epg_doblem", "epg_tdtchannels"}
    if desconocidas:
        ap.error(f"FALLA_FUENTE con fuentes desconocidas: {sorted(desconocidas)}")
    if falla:
        log.warning("Simulando la caída de: %s", ", ".join(sorted(falla)))
    if args.sin_red:
        if not args.muestras:
            ap.error("--sin-red exige --muestras CARPETA")
        proveedor: Proveedor = ProveedorMuestras(args.muestras)
        if falla:
            proveedor = ConFallos(proveedor, falla)
    else:
        proveedor = ProveedorRed(cache_previa=args.cache_previa, cache_nueva=args.cache_nueva or args.salida / "cache",
                                 falla=falla, ahora=ahora)
    return ejecutar(proveedor, args.salida, ahora)


if __name__ == "__main__":
    sys.exit(main())
