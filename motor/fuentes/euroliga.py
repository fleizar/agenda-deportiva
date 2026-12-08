"""Euroliga (feed `incrowdsports`): calendario del Baskonia en Europa, en UTC.

El feed pagina (50 por página) y descarta `pageNumber`; se pide `?teamCode=BAS` (38 partidos).
Si aun así `metadata.totalItems` supera lo recibido, se reintenta con `limit`.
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

log = logging.getLogger("motor.euroliga")

FUENTE = "euroliga"


def recurso(cfg: Config, codigo: str, limite: int | None = None) -> Recurso:
    base = cfg.euroliga["base"]
    extra = f"&limit={limite}" if limite else ""
    sufijo = f"-limit{limite}" if limite else ""
    return Recurso(FUENTE, f"{base}/games?teamCode={codigo}{extra}", f"euroliga/games-{codigo}{sufijo}.json")


def _fecha(texto: str) -> datetime:
    """`2026-12-10T18:00:00.000Z` (UTC)."""
    d = datetime.fromisoformat(texto.strip().replace("Z", "+00:00"))
    return d.astimezone(timezone.utc) if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _titulo(nombre: str) -> str:
    menores = {"and", "of", "de", "del"}
    return " ".join(p.lower() if p.lower() in menores else p.capitalize() for p in nombre.split())


def _fase(cfg: Config, juego: dict) -> str | None:
    codigo = (juego.get("phaseType") or {}).get("code")
    fase = cfg.fases_euroliga.get(codigo) or (juego.get("phaseType") or {}).get("name")
    jornada = (juego.get("round") or {}).get("round")
    if fase and jornada and codigo == "RS":
        return f"{fase} · Jornada {jornada}"
    return fase


def _logo(club: dict) -> str | None:
    """`imageUrls.crest` (juegos) o `images.crest` (clubes). Solo https."""
    for campo in ("imageUrls", "images"):
        url = (club.get(campo) or {}).get("crest")
        if isinstance(url, str) and url.startswith("https://"):
            return url
    return None


def interpretar(datos: dict, cfg: Config, entidad_id: str) -> list[Partido]:
    ent = cfg.entidad(entidad_id)
    comp = cfg.competiciones["euroliga"]
    juegos = datos.get("data")
    if not isinstance(juegos, list):
        raise ErrorFuente("la respuesta de Euroliga no trae `data`")
    salida: list[Partido] = []
    for g in juegos:
        try:
            codigo_local, codigo_visit = g["home"]["code"], g["away"]["code"]
            if ent.euroliga_codigo not in (codigo_local, codigo_visit):
                continue
            es_local = codigo_local == ent.euroliga_codigo
            rival_json = g["away"] if es_local else g["home"]
            rival = cfg.nombre_rival(rival_json["name"])
            inicio = _fecha(g["date"])
            oficial = bool(g.get("confirmedDate")) and bool(g.get("confirmedTime"))
            salida.append(Partido(
                fuente=FUENTE, entidad=ent.id, deporte=ent.deporte,
                competicion_clave=comp.clave, competicion=comp.nombre,
                local=ent.nombre_equipo if es_local else rival,
                visitante=rival if es_local else ent.nombre_equipo,
                rival=rival, es_local=es_local, inicio_utc=inicio, fecha_local=utc_a_madrid_fecha(inicio),
                fase=_fase(cfg, g), estadio=_titulo(g["venue"]["name"]) if g.get("venue") else None,
                hora_oficial=oficial, id_origen=str(g.get("identifier") or g.get("id")),
                logo_local=_logo(g["home"]), logo_visitante=_logo(g["away"]),
            ))
        except (KeyError, ValueError, TypeError) as err:
            log.warning("Partido de Euroliga descartado (%s): %s", g.get("identifier"), err)
    return salida


@protegida(FUENTE)
def leer(cfg: Config, proveedor: Proveedor, ahora: datetime) -> ResultadoFuente:
    partidos: list[Partido] = []
    aviso = None
    for ent in cfg.entidades:
        if not ent.euroliga_codigo:
            continue
        datos = json.loads(proveedor.texto(recurso(cfg, ent.euroliga_codigo)))
        recibidos = len(datos.get("data") or [])
        total = (datos.get("metadata") or {}).get("totalItems", recibidos)
        if recibidos < total:
            # Paginación incompleta: se pide todo en una sola respuesta.
            try:
                datos = json.loads(proveedor.texto(recurso(cfg, ent.euroliga_codigo, limite=max(total, 400))))
            except ErrorFuente as e:
                aviso = f"respuesta incompleta ({recibidos} de {total}) y falló el reintento: {e}"
        partidos += interpretar(datos, cfg, ent.id)
    if not partidos:
        raise ErrorFuente("el feed de Euroliga no trae ningún partido")
    return partidos, estado_ok(partidos, ahora, aviso)
