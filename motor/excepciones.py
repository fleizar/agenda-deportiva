"""Excepciones escritas a mano (config/excepciones.yaml). Tienen prioridad sobre cualquier fuente.

Tres tipos:
  - `emisiones`: canales de un partido que ya está en el calendario (los 5 partidos del Baskonia en ETB).
  - `correcciones`: nueva hora de un partido existente.
  - `partidos_manuales`: partidos que ninguna fuente trae (exhibiciones).
Un partido se localiza por entidad + fecha (Madrid) + rival, con la misma similitud que la fusión.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, time
from typing import Optional

from .config import Config
from .canales import añadir
from .emparejar import _rival_del_evento
from .fuentes.epg_doblem import FUENTES_EPG
from .modelos import Evento, Partido
from .normalizar import madrid_a_utc, plano, similitud, slug, utc_a_madrid_fecha

log = logging.getLogger("motor.excepciones")

FUENTE = "excepciones"


def _fecha(valor) -> date:
    return valor if isinstance(valor, date) else date.fromisoformat(str(valor))


def _hora(valor) -> Optional[time]:
    if valor in (None, ""):
        return None
    return valor if isinstance(valor, time) else time.fromisoformat(str(valor))


def localizar(cfg: Config, eventos: list[Evento], entidad: str, fecha: date, rival: str) -> Optional[Evento]:
    ent = cfg.entidad(entidad)
    candidatos = [e for e in eventos if entidad in e.entity_ids and utc_a_madrid_fecha(e.start_time_utc) == fecha
                  and similitud(rival, _rival_del_evento(e, ent), cfg.ignorar) >= cfg.umbrales["rival_similitud"]]
    return candidatos[0] if candidatos else None


def _rival_manual(cfg: Config, fila: dict) -> str:
    ent = cfg.entidad(fila["entidad"])
    return fila["visitante"] if ent.es_este(fila["local"]) else fila["local"]


def filas_de_emision(cfg: Config) -> list[dict]:
    """Las filas `emisiones` más los canales declarados en los partidos manuales (misma mecánica)."""
    filas = [dict(f) for f in cfg.excepciones.get("emisiones", [])]
    for m in cfg.excepciones.get("partidos_manuales", []):
        if m.get("canales"):
            filas.append({"entidad": m["entidad"], "fecha": m["fecha"], "rival": _rival_manual(cfg, m),
                          "canales": m["canales"]})
    return filas


def asignar(cfg: Config, eventos: list[Evento]) -> dict[str, list[dict]]:
    """evento.id -> filas de `emisiones` que le corresponden."""
    asignadas: dict[str, list[dict]] = {}
    for fila in filas_de_emision(cfg):
        ev = localizar(cfg, eventos, fila["entidad"], _fecha(fila["fecha"]), fila["rival"])
        if ev is None:
            log.debug("Excepción sin partido en la ventana publicada: %s %s %s", fila["entidad"], fila["fecha"], fila["rival"])
            continue
        asignadas.setdefault(ev.id, []).append(fila)
    return asignadas


def aplicar_emisiones(cfg: Config, eventos: list[Evento], asignadas: dict[str, list[dict]]) -> int:
    """Declara los canales de cada fila, salvo que la EPG ya haya confirmado la retransmisión en otro canal."""
    por_id = {e.id: e for e in eventos}
    n = 0
    for ev_id, filas in asignadas.items():
        ev = por_id[ev_id]
        for fila in filas:
            retransmision = set(fila.get("retransmision_en", []))
            ya_por_epg = any(b.channel_id in retransmision and FUENTE in b.sources and FUENTES_EPG & set(b.sources)
                             for b in ev.broadcasts)
            if ya_por_epg:
                continue
            for canal_id in fila["canales"]:
                añadir(ev, cfg.catalogo.emision(cfg.catalogo.canales[canal_id], "confirmed", [FUENTE]))
                n += 1
    return n


def aplicar_correcciones(cfg: Config, eventos: list[Evento]) -> int:
    n = 0
    for fila in cfg.excepciones.get("correcciones", []):
        ev = localizar(cfg, eventos, fila["entidad"], _fecha(fila["fecha"]), fila["rival"])
        if ev is None:
            log.warning("Corrección sin partido: %s %s %s", fila["entidad"], fila["fecha"], fila["rival"])
            continue
        ev.start_time_utc = madrid_a_utc(_fecha(fila["fecha"]), _hora(fila["hora"]))
        ev.time_status, ev.time_note, ev.hora_oficial = "confirmed", None, True
        ev.sources = sorted(set(ev.sources) | {FUENTE})
        n += 1
    return n


def partidos_manuales(cfg: Config, ahora: datetime) -> list[Partido]:
    """Partidos añadidos a mano, con el mismo formato que los de las fuentes."""
    salida = []
    for m in cfg.excepciones.get("partidos_manuales", []):
        ent = cfg.entidad(m["entidad"])
        dia, hora = _fecha(m["fecha"]), _hora(m.get("hora"))
        pd = hora is None
        rival = _rival_manual(cfg, m)
        comp = cfg.competicion_por_nombre(ent.deporte, m["competicion"])
        es_local = None if ent.deporte == "tennis" else ent.es_este(m["local"])
        salida.append(Partido(
            fuente=FUENTE, entidad=ent.id, deporte=ent.deporte,
            competicion_clave=comp.clave if comp else slug(m["competicion"]), competicion=m["competicion"],
            local=m["local"], visitante=m["visitante"], rival=rival, es_local=es_local,
            inicio_utc=madrid_a_utc(dia, hora or time(12, 0)), fecha_local=dia, estadio=m.get("sede"),
            hora_oficial=not pd, hora_pd=pd, canal_real=bool(m.get("canales")), id_origen=m.get("id"),
        ))
    return salida
