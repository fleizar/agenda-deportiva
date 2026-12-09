"""Contrato JSON de `agenda.json` (PLAN.md, «Modelo de datos y contrato JSON») y modelos internos.

La hora siempre viaja en UTC y se serializa como `AAAA-MM-DDTHH:MM:SSZ`.
La conversión a Europe/Madrid la hace la app.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

SCHEMA_VERSION = "1.2"   # 1.1: `channels`, `entities` y logos de equipos; 1.2: `standings`, `atp_ranking` y posiciones en los eventos (todo aditivo)
ZONA = "Europe/Madrid"

TimeStatus = Literal["confirmed", "estimated", "tbd"]
Confianza = Literal["confirmed", "probable", "estimated"]
Ambito = Literal["national", "regional"]


def a_utc(valor: datetime) -> datetime:
    """Normaliza a UTC con zona; un datetime ingenuo se rechaza para evitar errores de zona."""
    if valor.tzinfo is None:
        raise ValueError("Se exige una fecha con zona horaria (UTC)")
    return valor.astimezone(timezone.utc).replace(microsecond=0)


def iso_z(valor: datetime) -> str:
    return a_utc(valor).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Base(BaseModel):
    # La app ignora campos desconocidos; el motor también lo tolera al releer su propia salida.
    model_config = ConfigDict(extra="ignore")


class Dial(_Base):
    movistar: Optional[int] = None
    orange: Optional[int] = None


class Emision(_Base):
    channel_id: str
    channel_name: str
    platform: str
    is_free_to_air: bool
    scope: Ambito = "national"
    dial: Optional[Dial] = None
    confidence: Confianza
    sources: list[str]
    note: Optional[str] = None   # p. ej. «sesión del torneo» en las emisiones probables
    venue_only: bool = False     # canal solo para bares y hostelería (LaLiga TV Bar…)
    order: Optional[int] = None  # posición en la lista de futbolenlatv (1, 2…); None si no la trae


class PosicionEquipo(_Base):
    """Posición de un equipo en la tabla de la competición del evento (solo si la competición tiene tabla)."""
    position: int
    played: Optional[int] = None
    won: Optional[int] = None
    drawn: Optional[int] = None
    lost: Optional[int] = None
    points: Optional[int] = None         # fútbol; en baloncesto, null (se usa won-lost)
    form: list[str] = []                 # últimos partidos, «W» / «D» / «L»; vacío si la fuente no lo da
    zone: Optional[str] = None           # id de la zona (`standings[].zones[].id`)


class Evento(_Base):
    id: str
    entity_id: str
    # Todas las entidades implicadas (p. ej. Real Madrid - Alavés cuenta para las dos).
    # `entity_id` es la primera; la app filtra por esta lista.
    entity_ids: list[str]
    sport: Literal["football", "basketball", "tennis"]
    competition: str
    stage: Optional[str] = None
    home_team: str
    away_team: str
    is_home: Optional[bool] = None  # None en tenis
    venue: Optional[str] = None
    start_time_utc: datetime
    time_status: TimeStatus
    time_note: Optional[str] = None
    # Logos de los equipos (solo URLs; la app los descarga en el móvil). Nulos si ninguna fuente los da (tenis, ACB…)
    home_logo_url: Optional[str] = None
    away_logo_url: Optional[str] = None
    competition_id: Optional[str] = None            # clave de la competición (enlaza con `standings[].id`)
    home_standing: Optional[PosicionEquipo] = None  # solo en competiciones con tabla (no Copa, Supercopa ni exhibiciones)
    away_standing: Optional[PosicionEquipo] = None
    broadcasts: list[Emision] = []
    sources: list[str]
    last_updated_utc: datetime
    # Interno (no se publica): la hora la garantiza una fuente oficial o una excepción manual
    hora_oficial: bool = Field(default=False, exclude=True)

    @field_validator("start_time_utc", "last_updated_utc")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return a_utc(v)

    @field_serializer("start_time_utc", "last_updated_utc")
    def _ser(self, v: datetime) -> str:
        return iso_z(v)


class EstadoFuente(_Base):
    ok: bool
    last_ok_utc: Optional[datetime] = None
    events: int = 0
    error: Optional[str] = None
    aviso: Optional[str] = None
    epg_generated: Optional[datetime] = None
    # Discrepancias entre la hora del calendario y las emisiones en directo de la guía (solo epg_doblem)
    discrepancias: list[dict] = []
    # Etiquetas de canal de futbolenlatv que no están en canales.yaml (solo futbolenlatv): hay que añadirlas
    unmapped_labels: list[str] = []

    @field_serializer("last_ok_utc", "epg_generated")
    def _ser(self, v: Optional[datetime]) -> Optional[str]:
        return iso_z(v) if v else None


class CanalPublico(_Base):
    """Entrada de `channels`: catálogo de los canales que aparecen en alguna emisión."""
    id: str
    name: str
    platform: str
    is_free_to_air: bool
    scope: Ambito = "national"
    venue_only: bool = False
    dial: Optional[Dial] = None
    logo_url: Optional[str] = None   # null: la app pinta una pastilla de texto


class EntidadPublica(_Base):
    """Entrada de `entities`: nombre, colores y escudos de lo que sigue el usuario (de motor/config y recursos/marca)."""
    id: str
    name: str
    abbreviation: Optional[str] = None
    sport: str
    shape: Optional[str] = None
    colors: dict[str, str] = {}
    crest_urls: list[str] = []
    fallback_svg: Optional[str] = None   # ruta relativa en recursos/marca/ (la app lo lleva empaquetado)


class ZonaClasificacion(_Base):
    id: str
    label: str
    kind: Literal["alta", "media", "baja"]   # alta: Champions/play-off; media: Europa/play-in; baja: descenso/eliminado
    color: Optional[str] = None              # #RRGGBB de la fuente (orientativo; la app usa `kind`)


class FilaClasificacion(_Base):
    position: int
    team: str
    team_code: Optional[str] = None
    logo_url: Optional[str] = None
    played: Optional[int] = None
    won: Optional[int] = None
    drawn: Optional[int] = None              # null en baloncesto
    lost: Optional[int] = None
    points: Optional[int] = None             # fútbol
    win_pct: Optional[float] = None          # baloncesto (0-100)
    diff: Optional[int] = None               # diferencia de goles o de puntos
    form: list[str] = []
    zone: Optional[str] = None
    entity_id: Optional[str] = None          # si el equipo es una de las entidades seguidas


class GrupoClasificacion(_Base):
    name: Optional[str] = None
    rows: list[FilaClasificacion]


class Clasificacion(_Base):
    id: str
    name: str
    sport: Literal["football", "basketball"]
    season: Optional[str] = None
    note: Optional[str] = None               # p. ej. «Tras la jornada 15»
    updated_utc: datetime
    source: str
    groups: list[GrupoClasificacion]
    zones: list[ZonaClasificacion] = []

    @field_serializer("updated_utc")
    def _ser(self, v: datetime) -> str:
        return iso_z(v)


class FilaRanking(_Base):
    position: int
    previous: Optional[int] = None
    movement: Optional[int] = None           # puestos ganados (+) o perdidos (-)
    player: str
    country: Optional[str] = None            # código de país (ESP)
    flag_url: Optional[str] = None
    points: Optional[int] = None
    entity_id: Optional[str] = None          # el jugador seguido (Alcaraz)


class RankingAtp(_Base):
    name: str = "ATP"
    updated_utc: Optional[datetime] = None
    source: str
    rows: list[FilaRanking]

    @field_serializer("updated_utc")
    def _ser(self, v: Optional[datetime]) -> Optional[str]:
        return iso_z(v) if v else None


class EstadoTenis(_Base):
    current_tournament: Optional[str] = None
    next_tournament: Optional[str] = None
    next_start: Optional[str] = None  # AAAA-MM-DD, fecha de Madrid


class Agenda(_Base):
    schema_version: str = SCHEMA_VERSION
    generated_utc: datetime
    timezone: str = ZONA
    sources: dict[str, EstadoFuente]
    tennis_status: EstadoTenis
    channels: list[CanalPublico] = []
    entities: list[EntidadPublica] = []
    standings: list[Clasificacion] = []
    atp_ranking: Optional[RankingAtp] = None
    events: list[Evento]

    @field_serializer("generated_utc")
    def _ser(self, v: datetime) -> str:
        return iso_z(v)


# --------------------------------------------------------------------------------------
# Modelo interno: lo que devuelve cada fuente antes de fusionar
# --------------------------------------------------------------------------------------
@dataclass
class Partido:
    fuente: str                      # «espn», «euroliga», «futbolenlatv»
    entidad: str                     # id de la entidad
    deporte: str
    competicion_clave: str
    competicion: str                 # nombre visible
    local: str                       # nombre visible del local
    visitante: str
    rival: str                       # nombre visible del contrario a la entidad
    es_local: Optional[bool]         # None en tenis
    inicio_utc: datetime             # con zona UTC; si hora_pd, es un marcador (12:00 de Madrid)
    fecha_local: date                # fecha de Madrid
    fase: Optional[str] = None
    estadio: Optional[str] = None
    hora_oficial: bool = False       # la fuente garantiza la hora (ESPN timeValid / Euroliga confirmedTime)
    hora_pd: bool = False            # «PD»: hora por determinar
    canal_real: bool = False         # futbolenlatv: hay al menos un canal asignado (no «por confirmar»)
    canales_raw: list[str] = field(default_factory=list)  # etiquetas originales, para la fase 2
    id_origen: Optional[str] = None
    logo_local: Optional[str] = None      # URL del logo del equipo local, si la fuente lo da
    logo_visitante: Optional[str] = None
