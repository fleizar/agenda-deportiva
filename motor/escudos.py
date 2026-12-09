"""Escudos de respaldo (`motor/config/escudos.yaml`): rellena el logo de los equipos que la fuente principal no trae.

Solo se usa cuando falta el logo (ESPN y la Euroliga mandan sobre este fichero). Se publica la primera URL de cada
equipo, que es la de mayor calidad; las demás quedan en el YAML como alternativas por si esa deja de funcionar.
La coincidencia es por nombre normalizado (el del equipo o uno de sus alias) y dentro del mismo deporte.
"""
from __future__ import annotations

import logging

from .config import Config
from .modelos import Clasificacion, Evento
from .normalizar import plano

log = logging.getLogger("motor.escudos")


def indice(cfg: Config) -> dict[tuple[str, str], list[str]]:
    """(deporte, nombre normalizado) -> URLs por orden de preferencia."""
    salida: dict[tuple[str, str], list[str]] = {}
    for e in cfg.escudos.get("escudos", []):
        for nombre in [e["equipo"], *e.get("alias", [])]:
            salida.setdefault((e["deporte"], plano(nombre)), list(e["urls"]))
    return salida


def buscar(idx: dict[tuple[str, str], list[str]], deporte: str, nombre: str | None) -> str | None:
    urls = idx.get((deporte, plano(nombre)))
    return urls[0] if urls else None


def completar_logos(cfg: Config, eventos: list[Evento], tablas: list[Clasificacion]) -> int:
    """Rellena `logo_url` de las filas y `home_logo_url` / `away_logo_url` de los eventos que no lo traen."""
    idx = indice(cfg)
    n = 0
    for t in tablas:
        for g in t.groups:
            for f in g.rows:
                if not f.logo_url:
                    f.logo_url = buscar(idx, t.sport, f.team)
                    n += f.logo_url is not None
    for ev in eventos:
        if ev.sport == "tennis":
            continue
        if not ev.home_logo_url:
            ev.home_logo_url = buscar(idx, ev.sport, ev.home_team)
            n += ev.home_logo_url is not None
        if not ev.away_logo_url:
            ev.away_logo_url = buscar(idx, ev.sport, ev.away_team)
            n += ev.away_logo_url is not None
    return n
