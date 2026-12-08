"""ESPN (API pública no oficial): calendario de fútbol en UTC.

Una petición por (entidad, liga): `/soccer/<liga>/teams/<id>/schedule?fixture=true`.
`fixture=true` devuelve solo los partidos pendientes (sin él la Copa devuelve 0 eventos).
Los campos de emisión de ESPN son de EE. UU. y se ignoran.
`timeValid=false` marca una hora provisional: la fusión la trata como estimada.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from ..config import Config
from ..modelos import EstadoFuente, Partido
from ..normalizar import utc_a_madrid_fecha
from ..proveedor import ErrorFuente, Proveedor, Recurso
from .base import ResultadoFuente, estado_ok, protegida

log = logging.getLogger("motor.espn")

FUENTE = "espn"


def recurso(cfg: Config, equipo: str, liga: str) -> Recurso:
    base = cfg.espn["base"]
    return Recurso(FUENTE, f"{base}/{liga}/teams/{equipo}/schedule?fixture=true", f"espn/{liga}-{equipo}.json")


def _fecha(texto: str) -> datetime:
    """ESPN: `2026-12-13T20:00Z` (sin segundos) o con segundos."""
    t = texto.strip().replace("Z", "+00:00")
    d = datetime.fromisoformat(t)
    return d.astimezone(timezone.utc) if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _logo(equipo: dict) -> str | None:
    """Logo del equipo: `logo` o el `logos[]` por defecto (rel «default»), o el primero. Solo https."""
    candidatos = [equipo.get("logo")] + [
        l.get("href") for l in sorted(equipo.get("logos") or [], key=lambda l: "default" not in (l.get("rel") or []))]
    return next((u for u in candidatos if isinstance(u, str) and u.startswith("https://")), None)


def interpretar(datos: dict, cfg: Config, entidad_id: str, liga: str) -> list[Partido]:
    ent = cfg.entidad(entidad_id)
    comp = cfg.competicion_por_espn(liga)
    if comp is None:
        raise ErrorFuente(f"liga ESPN sin configurar: {liga}")
    eventos = datos.get("events")
    if not isinstance(eventos, list):
        raise ErrorFuente("la respuesta de ESPN no trae `events`")
    salida: list[Partido] = []
    for e in eventos:
        try:
            c = e["competitions"][0]
            propio = next(x for x in c["competitors"] if str(x["team"]["id"]) == str(ent.espn_equipo))
            rival_c = next(x for x in c["competitors"] if x is not propio)
            es_local = propio["homeAway"] == "home"
            inicio = _fecha(e.get("date") or c["date"])
            rival = cfg.nombre_rival(rival_c["team"]["displayName"])
            valido = bool(e.get("timeValid", True)) and bool(c.get("timeValid", True))
            fase = cfg.traducir_fase((e.get("seasonType") or {}).get("name"), crudo=False)
            salida.append(Partido(
                fuente=FUENTE, entidad=ent.id, deporte=ent.deporte,
                competicion_clave=comp.clave, competicion=comp.nombre,
                local=ent.nombre_equipo if es_local else rival,
                visitante=rival if es_local else ent.nombre_equipo,
                rival=rival, es_local=es_local, inicio_utc=inicio, fecha_local=utc_a_madrid_fecha(inicio),
                fase=fase, estadio=(c.get("venue") or {}).get("fullName"),
                hora_oficial=valido, id_origen=str(e.get("id")),
                logo_local=_logo(propio["team"] if es_local else rival_c["team"]),
                logo_visitante=_logo(rival_c["team"] if es_local else propio["team"]),
            ))
        except (KeyError, IndexError, StopIteration, ValueError, TypeError) as err:
            log.warning("Evento de ESPN descartado (%s): %s", e.get("id"), err)
    return salida


@protegida(FUENTE)
def leer(cfg: Config, proveedor: Proveedor, ahora: datetime) -> ResultadoFuente:
    partidos: list[Partido] = []
    fallos: list[str] = []
    peticiones = 0
    for ent in cfg.entidades:
        if not ent.espn_equipo:
            continue
        for liga in ent.espn_ligas:
            peticiones += 1
            try:
                datos = json.loads(proveedor.texto(recurso(cfg, ent.espn_equipo, liga)))
                partidos += interpretar(datos, cfg, ent.id, liga)
            except (ErrorFuente, ValueError) as e:
                fallos.append(f"{ent.id}/{liga}: {e}")
    if fallos and not partidos:
        return [], EstadoFuente(ok=False, error="; ".join(fallos)[:300])
    estado = estado_ok(partidos, ahora)
    if fallos:
        # Parte de las ligas ha fallado: se publican las demás y se avisa.
        estado = EstadoFuente(ok=False, last_ok_utc=ahora, events=len(partidos), error="; ".join(fallos)[:300])
    return partidos, estado
