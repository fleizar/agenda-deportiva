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
from . import clasificar, escudos
from .fuentes import clasificaciones, epg_doblem, espn, euroliga, futbolenlatv
from .cache import CacheFuentes, degradar, iso, leer_iso, partido_a_json, partido_de_json
from .fusionar import fusionar
from .modelos import EstadoFuente
from .proveedor import ConFallos, Proveedor, ProveedorMuestras, ProveedorRed
from .publicar import construir_agenda, escribir

log = logging.getLogger("motor")

FUENTES = (("futbolenlatv", futbolenlatv), ("espn", espn), ("euroliga", euroliga))


def _ahora(texto: str | None) -> datetime:
    if not texto:
        return datetime.now(timezone.utc).replace(microsecond=0)
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).astimezone(timezone.utc)


def leer_calendario(cfg, proveedor, ahora, cache: CacheFuentes, nombre, modulo):
    """Una fuente de calendario con su caché de resultados ya procesados. Si falla y hay datos de hace
    ≤72 h, se usan y la fuente queda `ok: false` con la fecha del último dato bueno."""
    reciente = cache.reciente(nombre, cfg.umbrales["intervalo_fuente_minutos"])
    if reciente is not None:   # dato bueno de hace poco: no se vuelve a pedir (volumen de peticiones a terceros)
        partidos = [partido_de_json(d) for d in reciente["partidos"]]
        cache.guardar(nombre, reciente)
        cache.anotar(nombre, "reutilizada", reciente["fetched_utc"])
        log.info("%s: dato de hace menos de %d min, se reutiliza sin petición", nombre, cfg.umbrales["intervalo_fuente_minutos"])
        return partidos, EstadoFuente(ok=True, last_ok_utc=leer_iso(reciente["fetched_utc"]), events=len(partidos))
    partidos, estado = modulo.leer(cfg, proveedor, ahora)   # nunca lanza
    if estado.ok:
        cache.guardar(nombre, {"fetched_utc": iso(ahora), "partidos": [partido_a_json(p) for p in partidos]})
        cache.anotar(nombre, "descargado", iso(ahora))
        return partidos, estado
    previo = cache.cargar(nombre)
    if previo is None:
        cache.anotar(nombre, "error", iso(ahora), estado.error)
        return partidos, estado
    partidos = [partido_de_json(d) for d in previo["partidos"]]
    cache.guardar(nombre, previo)   # se arrastra tal cual (con su fecha) para la siguiente ejecución
    cache.anotar(nombre, "caché por fallo", previo["fetched_utc"], estado.error)
    return partidos, degradar(estado, previo, estado.error, len(partidos))


def leer_cacheada(cfg, proveedor, ahora, cache: CacheFuentes, nombre, lector, minutos, modelo):
    """Una fuente de clasificaciones (tabla o ranking) con su caché de resultado ya procesado y su intervalo mínimo
    (6 h las tablas, 24 h el ATP). Si falla y hay datos de hace ≤72 h, se usan y la fuente queda `ok: false`."""
    reciente = cache.reciente(nombre, minutos)
    if reciente is not None:
        cache.guardar(nombre, reciente)
        cache.anotar(nombre, "reutilizada", reciente["fetched_utc"])
        objetos = [modelo.model_validate(d) for d in reciente["objetos"]]
        return objetos, EstadoFuente(ok=True, last_ok_utc=leer_iso(reciente["fetched_utc"]), events=len(objetos))
    objetos, estado = lector(cfg, proveedor, ahora)   # nunca lanza
    if estado.ok:
        cache.guardar(nombre, {"fetched_utc": iso(ahora), "objetos": [o.model_dump(mode="json") for o in objetos]})
        cache.anotar(nombre, "descargado", iso(ahora))
        return objetos, estado
    previo = cache.cargar(nombre)
    if previo is None:
        cache.anotar(nombre, "error", iso(ahora), estado.error)
        return [], estado
    try:
        objetos = [modelo.model_validate(d) for d in previo["objetos"]]
    except Exception as e:  # noqa: BLE001 - caché de un esquema antiguo: se descarta
        log.warning("%s: caché ilegible (%s)", nombre, e)
        cache.anotar(nombre, "error", iso(ahora), estado.error)
        return [], estado
    cache.guardar(nombre, previo)
    cache.anotar(nombre, "caché por fallo", previo["fetched_utc"], estado.error)
    return objetos, degradar(estado, previo, estado.error, len(objetos))


def leer_clasificaciones(cfg, proveedor, ahora, cache: CacheFuentes, estados: dict):
    """(tablas, ranking ATP o None). Ninguna fuente tumba el motor; cada una deja su estado."""
    intervalos = cfg.clasificaciones["intervalos_minutos"]
    tablas, atp = [], None
    for nombre, lector, tipo, modelo in clasificaciones.lectores(cfg):
        objetos, estado = leer_cacheada(cfg, proveedor, ahora, cache, nombre, lector, intervalos[tipo], modelo)
        estados[nombre] = estado
        log.info("%s: %s, %d elementos%s", nombre, "ok" if estado.ok else "ERROR", len(objetos),
                 f" ({estado.error})" if estado.error else "")
        if tipo == "atp":
            atp = objetos[0] if objetos else None
        else:
            tablas += objetos
    return tablas, atp


def leer_guias(cfg, proveedor, ahora, estados, cache: CacheFuentes) -> list:
    """EPG principal y, si hace falta, los respaldos configurados. Ninguna guía tumba el motor."""
    programas, estado = epg_doblem.leer(cfg, proveedor, ahora, cache)
    doblem_ok = estado.ok
    if not estado.ok:
        previa = epg_doblem.desde_cache(cfg, cache, ahora, epg_doblem.FUENTE, cfg.catalogo.ids_doblem())
        if previa is not None:
            programas, previo = previa
            cache.guardar(epg_doblem.FUENTE, previo)
            cache.anotar(epg_doblem.FUENTE, "caché por fallo", previo["fetched_utc"], estado.error)
            estado = degradar(estado, previo, estado.error, len(programas))
            estado.epg_generated = leer_iso(previo["generated_utc"]) if previo.get("generated_utc") else None
        else:
            cache.anotar(epg_doblem.FUENTE, "error", iso(ahora), estado.error)
    estados[epg_doblem.FUENTE] = estado
    log.info("%s: %s, %d programas%s", epg_doblem.FUENTE, "ok" if estado.ok else "ERROR", len(programas),
             f" ({estado.error})" if estado.error else "")
    for respaldo in epg_doblem.respaldos_a_usar(cfg, doblem_ok=doblem_ok):
        extra, est = epg_doblem.leer_respaldo(cfg, proveedor, ahora, respaldo)
        estados[respaldo["id"]] = est
        log.info("%s: %s, %d programas", respaldo["id"], "ok" if est.ok else "ERROR", len(extra))
        programas += extra
    return programas


def calcular(cfg, proveedor: Proveedor, ahora: datetime, cache: CacheFuentes | None = None):
    """Todo el motor salvo escribir: devuelve (eventos, estados de fuente, programas de la EPG) o None
    si ninguna fuente de calendario aportó partidos."""
    cache = cache or CacheFuentes(None, None, ahora)
    partidos, estados = [], {}
    for nombre, modulo in FUENTES:
        encontrados, estado = leer_calendario(cfg, proveedor, ahora, cache, nombre, modulo)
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
    programas = leer_guias(cfg, proveedor, ahora, estados, cache)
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


def ejecutar(proveedor: Proveedor, salida: Path, ahora: datetime, cache: CacheFuentes | None = None) -> int:
    cfg = config_mod.cargar()
    cache = cache or CacheFuentes(None, None, ahora)
    resultado = calcular(cfg, proveedor, ahora, cache)
    if resultado is None:
        log.error("Ninguna fuente aportó partidos: no se escribe agenda.json")
        return 2
    eventos, estados, _ = resultado
    if all(not estados[nombre].ok for nombre, _ in FUENTES):
        log.error("Todas las fuentes de calendario fallan: no se escribe agenda.json")
        return 3
    tablas, atp = leer_clasificaciones(cfg, proveedor, ahora, cache, estados)
    log.info("Escudos de respaldo aplicados: %d", escudos.completar_logos(cfg, eventos, tablas))
    log.info("Posiciones asignadas a %d equipos de partido", clasificar.aplicar_posiciones(cfg, eventos, tablas))
    agenda = construir_agenda(cfg, eventos, estados, ahora, tablas, atp)
    escribir(agenda, salida, cache.registro)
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
    ap.add_argument("--forzar", action="store_true", help="Descargar todas las fuentes aunque su dato guardado sea reciente")
    ap.add_argument("--ahora", help="Fecha de referencia ISO 8601 (para pruebas reproducibles)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ahora = _ahora(args.ahora)
    falla = frozenset(x.strip() for x in args.falla.replace(";", ",").split(",") if x.strip())
    nombres_clasif = set(clasificaciones.nombres_fuentes(config_mod.cargar()))
    desconocidas = falla - {n for n, _ in FUENTES} - {"epg_doblem", "epg_tdtchannels"} - nombres_clasif
    if desconocidas:
        ap.error(f"FALLA_FUENTE con fuentes desconocidas: {sorted(desconocidas)}")
    if falla:
        log.warning("Simulando la caída de: %s", ", ".join(sorted(falla)))
    if args.sin_red:
        if not args.muestras:
            ap.error("--sin-red exige --muestras CARPETA")
        proveedor: Proveedor = ProveedorMuestras(args.muestras)
    else:
        proveedor = ProveedorRed()
    if falla:
        proveedor = ConFallos(proveedor, falla)
    forzadas = falla | ({n for n, _ in FUENTES} | nombres_clasif if args.forzar else set())
    cache = CacheFuentes(args.cache_previa, args.cache_nueva or args.salida / "cache", ahora, forzadas=frozenset(forzadas))
    return ejecutar(proveedor, args.salida, ahora, cache)


if __name__ == "__main__":
    sys.exit(main())
