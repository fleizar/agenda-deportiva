"""Fusión de partidos de varias fuentes en eventos (PLAN.md, «Regla de fusión de fechas»).

Identidad de un partido: entidad + fecha (±36 h) + rival normalizado (+ competición compatible).

Regla de la HORA (PLAN.md + decisión del usuario tras la fase 0), por orden:
  1. futbolenlatv con canal real asignado, hora distinta de «PD» y partido dentro del horizonte
     de `horizonte_hora_confirmada_dias` -> manda futbolenlatv, `confirmed`.
  2. Hora oficial de ESPN (`timeValid=true`) o de Euroliga (`confirmedTime`) -> `confirmed`.
  3. Hora provisional de ESPN/Euroliga (`timeValid=false`) -> `estimated`, nota «Hora estimada».
  4. Solo futbolenlatv: «PD» -> `tbd`, nota «Hora por confirmar». Con hora: `confirmed` si está
     dentro del horizonte y (hay canal real o no es fútbol); si no, `estimated`.
  Una hora «PD» nunca pisa una hora real de otra fuente.

Límite del horizonte (refinamiento propio, ver docs/FUENTES.md): más allá, futbolenlatv asigna
canales por contrato (p. ej. el clásico a M+ LaLiga) pero conserva horas provisionales, por lo
que un canal no basta para confirmar una hora.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, time

from .canales import añadir
from .config import Config
from .derechos import emisiones_estimadas
from .modelos import Evento, Partido
from .normalizar import madrid_a_utc, similitud, slug, utc_a_madrid_fecha

log = logging.getLogger("motor.fusionar")

PRIORIDAD_NOMBRES = ("excepciones", "futbolenlatv", "euroliga", "espn")  # de dónde se toma el nombre visible del rival
PRIORIDAD_ESTADIO = ("excepciones", "euroliga", "futbolenlatv", "espn")


@dataclass
class Grupo:
    partidos: list[Partido] = field(default_factory=list)

    @property
    def base(self) -> Partido:
        return self.partidos[0]


def _compatibles(a: Partido, b: Partido) -> bool:
    return a.entidad == b.entidad and a.deporte == b.deporte and a.competicion_clave == b.competicion_clave


def agrupar(cfg: Config, partidos: list[Partido]) -> list[Grupo]:
    """Agrupa partidos de la misma entidad que son el mismo encuentro visto por fuentes distintas."""
    ventana = timedelta(hours=cfg.umbrales["ventana_fusion_horas"])
    umbral, umbral_unico = cfg.umbrales["rival_similitud"], cfg.umbrales["rival_unico"]
    grupos: list[Grupo] = []
    for p in sorted(partidos, key=lambda x: (x.inicio_utc, x.fuente)):
        candidatos = [g for g in grupos
                      if _compatibles(g.base, p) and abs(g.base.inicio_utc - p.inicio_utc) <= ventana
                      and all(q.fuente != p.fuente for q in g.partidos)]
        elegido = None
        if candidatos:
            puntuados = sorted(((similitud(g.base.rival, p.rival, cfg.ignorar), g) for g in candidatos),
                               key=lambda t: -t[0])
            mejor, g = puntuados[0]
            if mejor >= umbral or (len(candidatos) == 1 and mejor >= umbral_unico):
                elegido = g
        if elegido:
            elegido.partidos.append(p)
        else:
            grupos.append(Grupo([p]))
    return grupos


def resolver_hora(cfg: Config, grupo: Grupo, ahora: datetime) -> tuple[datetime, str, str | None]:
    horizonte = timedelta(days=cfg.umbrales["horizonte_hora_confirmada_dias"])
    textos = cfg.textos
    fel = next((p for p in grupo.partidos if p.fuente == "futbolenlatv"), None)
    ext = [p for p in grupo.partidos if p.fuente in ("espn", "euroliga")]
    oficiales = [p for p in ext if p.hora_oficial]
    provisionales = [p for p in ext if not p.hora_oficial]

    def dentro(p: Partido) -> bool:
        return p.inicio_utc - ahora <= horizonte

    manual = next((p for p in grupo.partidos if p.fuente == "excepciones"), None)
    if manual:  # las excepciones escritas a mano mandan sobre todo
        if manual.hora_pd:
            return manual.inicio_utc, "tbd", textos["hora_por_confirmar"]
        return manual.inicio_utc, "confirmed", None

    if fel and not fel.hora_pd and fel.canal_real and dentro(fel):
        return fel.inicio_utc, "confirmed", None
    if oficiales:
        return oficiales[0].inicio_utc, "confirmed", None
    if provisionales:
        return provisionales[0].inicio_utc, "estimated", textos["hora_estimada"]
    if fel:
        if fel.hora_pd:
            return fel.inicio_utc, "tbd", textos["hora_por_confirmar"]
        if dentro(fel) and (fel.canal_real or fel.deporte != "football"):
            return fel.inicio_utc, "confirmed", None
        return fel.inicio_utc, "estimated", textos["hora_estimada"]
    raise ValueError("grupo sin partidos")


def _primero(grupo: Grupo, orden: tuple[str, ...], campo: str):
    for fuente in orden:
        for p in grupo.partidos:
            if p.fuente == fuente and getattr(p, campo):
                return getattr(p, campo)
    return None


def construir_evento(cfg: Config, grupo: Grupo, ahora: datetime, avisos: list[str] | None = None) -> Evento:
    base = grupo.base
    inicio, estado, nota = resolver_hora(cfg, grupo, ahora)
    rival = _primero(grupo, PRIORIDAD_NOMBRES, "rival") or base.rival
    ent = cfg.entidad(base.entidad)
    if base.es_local is None:  # tenis: se respeta el orden de la guía
        con_orden = next((p for p in grupo.partidos if p.fuente == "futbolenlatv"), base)
        local, visitante = (ent.nombre_equipo, rival) if con_orden.local == ent.nombre_equipo else (rival, ent.nombre_equipo)
    elif base.es_local:
        local, visitante = ent.nombre_equipo, rival
    else:
        local, visitante = rival, ent.nombre_equipo
    fase = _primero(grupo, ("euroliga", "futbolenlatv", "espn"), "fase") if base.competicion_clave == "euroliga" \
        else _primero(grupo, ("futbolenlatv", "euroliga", "espn"), "fase")
    fecha = utc_a_madrid_fecha(inicio)
    # Canales de futbolenlatv = confirmados. Las reglas de derechos solo si no hay ninguno.
    fel = next((p for p in grupo.partidos if p.fuente == "futbolenlatv"), None)
    emisiones, desconocidas = cfg.catalogo.convertir_etiquetas(fel.canales_raw) if fel else ([], [])
    if avisos is not None:
        avisos.extend(desconocidas)
    estimadas = [] if any(not e.venue_only for e in emisiones) else emisiones_estimadas(cfg, base)
    return Evento(
        id=f"evt_{fecha:%Y%m%d}_{base.entidad}_{base.competicion_clave}_{slug(rival)}",
        entity_id=base.entidad, entity_ids=[base.entidad], sport=base.deporte,
        competition=base.competicion, stage=fase, home_team=local, away_team=visitante,
        competition_id=base.competicion_clave,
        home_logo_url=_primero(grupo, ("espn", "euroliga"), "logo_local"),
        away_logo_url=_primero(grupo, ("espn", "euroliga"), "logo_visitante"),
        is_home=base.es_local, venue=_primero(grupo, PRIORIDAD_ESTADIO, "estadio"),
        start_time_utc=inicio, time_status=estado, time_note=nota,
        broadcasts=emisiones + estimadas,
        sources=sorted({p.fuente for p in grupo.partidos} | ({"derechos"} if estimadas else set())),
        last_updated_utc=ahora,
        hora_oficial=any(p.fuente == "excepciones" or (p.fuente in ("espn", "euroliga") and p.hora_oficial)
                         for p in grupo.partidos),
    )


def _mismo_encuentro_entre_entidades(cfg: Config, a: Evento, b: Evento) -> bool:
    """Real Madrid - Alavés aparece una vez por entidad; se funde en un solo evento."""
    if a.sport != b.sport or a.competition != b.competition:
        return False
    if abs(a.start_time_utc - b.start_time_utc) > timedelta(hours=cfg.umbrales["ventana_fusion_horas"]):
        return False
    ea, eb = cfg.entidad(a.entity_id), cfg.entidad(b.entity_id)

    def rival(e: Evento, ent) -> str:
        return e.away_team if e.home_team == ent.nombre_equipo else e.home_team

    return eb.es_este(rival(a, ea)) and ea.es_este(rival(b, eb)) and {a.home_team, a.away_team} == {b.home_team, b.away_team}


def fusionar(cfg: Config, partidos: list[Partido], ahora: datetime, avisos: list[str] | None = None) -> list[Evento]:
    eventos = [construir_evento(cfg, g, ahora, avisos) for g in agrupar(cfg, partidos)]
    orden = {e.id: i for i, e in enumerate(cfg.entidades)}
    eventos.sort(key=lambda e: (e.start_time_utc, orden[e.entity_id]))
    resultado: list[Evento] = []
    for e in eventos:
        previo = next((x for x in resultado if x.entity_id != e.entity_id and _mismo_encuentro_entre_entidades(cfg, x, e)), None)
        if previo:
            previo.entity_ids = sorted(set(previo.entity_ids) | set(e.entity_ids), key=lambda i: orden[i])
            previo.sources = sorted(set(previo.sources) | set(e.sources))
            for b in e.broadcasts:
                añadir(previo, b)
            continue
        resultado.append(e)
    # ids únicos y estables
    vistos: dict[str, int] = {}
    for e in resultado:
        vistos[e.id] = vistos.get(e.id, 0) + 1
        if vistos[e.id] > 1:
            e.id = f"{e.id}_{vistos[e.id]}"
    return resultado
