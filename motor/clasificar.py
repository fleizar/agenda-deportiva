"""Posición de cada equipo en la tabla de su competición (`home_standing` / `away_standing`).

Solo se rellena si la competición tiene tabla y la fase del partido la tiene (`fases_con_tabla` en
`clasificaciones.yaml`): las eliminatorias, la Copa del Rey, la Supercopa y las exhibiciones se quedan sin posición
y la app muestra la ronda. Un equipo se empareja con su fila por la entidad seguida (igualdad exacta de alias) o por
la similitud normalizada del nombre; si hay duda (empate entre dos filas) no se asigna nada.
"""
from __future__ import annotations

import logging

from .config import Config
from .modelos import Clasificacion, Evento, FilaClasificacion, PosicionEquipo
from .normalizar import plano, similitud

log = logging.getLogger("motor.clasificar")


def _fase_con_tabla(cfg: Config, competicion: str, fase: str | None) -> bool:
    fases = (cfg.clasificaciones.get("competiciones", {}).get(competicion) or {}).get("fases_con_tabla") or []
    if not fases:
        return True   # lista vacía: todos los partidos de la competición (LaLiga)
    p = plano(fase)
    return any(p == plano(f) or p.startswith(plano(f) + " ") for f in fases)


def _equivalencias(cfg: Config) -> list[frozenset[str]]:
    return [frozenset(plano(n) for n in g) for g in cfg.clasificaciones.get("equivalencias", [])]


def buscar_fila(cfg: Config, filas: list[FilaClasificacion], nombre: str) -> FilaClasificacion | None:
    ent = next((e for e in cfg.entidades if e.es_este(nombre)), None)
    if ent is not None:
        propia = [f for f in filas if f.entity_id == ent.id]
        if propia:
            return propia[0]
    grupo = next((g for g in _equivalencias(cfg) if plano(nombre) in g), None)
    if grupo is not None:
        iguales = [f for f in filas if plano(f.team) in grupo]
        if len(iguales) == 1:
            return iguales[0]
    umbral = cfg.umbrales["rival_similitud"]
    puntuadas = sorted(((similitud(nombre, f.team, cfg.ignorar), f) for f in filas), key=lambda t: -t[0])
    if not puntuadas or puntuadas[0][0] < umbral:
        return None
    if len(puntuadas) > 1 and puntuadas[1][0] == puntuadas[0][0]:
        return None   # empate entre dos equipos: mejor sin dato que con el equivocado
    return puntuadas[0][1]


def _posicion(f: FilaClasificacion, deporte: str) -> PosicionEquipo:
    return PosicionEquipo(position=f.position, played=f.played, won=f.won, drawn=f.drawn, lost=f.lost,
                          points=f.points if deporte == "football" else None, form=list(f.form), zone=f.zone)


def aplicar_posiciones(cfg: Config, eventos: list[Evento], tablas: list[Clasificacion]) -> int:
    """Rellena las posiciones en los eventos; devuelve cuántos equipos se han emparejado."""
    por_id = {t.id: t for t in tablas}
    puestos = 0
    sin_pareja: set[str] = set()
    for ev in eventos:
        tabla = por_id.get(ev.competition_id or "")
        if tabla is None or ev.sport == "tennis" or not _fase_con_tabla(cfg, tabla.id, ev.stage):
            continue
        filas = [f for g in tabla.groups for f in g.rows]
        for lado, nombre in (("home_standing", ev.home_team), ("away_standing", ev.away_team)):
            fila = buscar_fila(cfg, filas, nombre)
            if fila is None:
                sin_pareja.add(f"{tabla.id}: {nombre}")
                continue
            setattr(ev, lado, _posicion(fila, ev.sport))
            puestos += 1
    if sin_pareja:
        log.warning("Equipos sin fila en su clasificación: %s", sorted(sin_pareja))
    return puestos
