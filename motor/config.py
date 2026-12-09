"""Carga y validación de la configuración YAML (todos los nombres de equipos viven ahí)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

from .canales import Catalogo, cargar_catalogo
from .normalizar import plano

DIR_CONFIG = Path(__file__).parent / "config"
FICHERO_MARCA = Path(__file__).resolve().parents[1] / "recursos" / "marca" / "entidades_marca.json"


@dataclass
class Entidad:
    id: str
    nombre: str
    nombre_equipo: str
    deporte: str
    alias: frozenset[str]
    excluir: tuple[str, ...]
    espn_equipo: Optional[str] = None
    espn_ligas: tuple[str, ...] = ()
    euroliga_codigo: Optional[str] = None
    paginas: tuple[str, ...] = ()

    def es_este(self, nombre: str | None) -> bool:
        """¿El nombre es exactamente esta entidad? (igualdad normalizada, nunca «contiene»)."""
        return plano(nombre) in self.alias

    def excluido(self, *textos: str | None) -> bool:
        conjunto = f" {' '.join(plano(t) for t in textos)} "
        return any(f" {e} " in conjunto for e in self.excluir)


@dataclass
class Competicion:
    clave: str
    nombre: str
    deporte: str
    alias: frozenset[str]
    espn: Optional[str] = None


@dataclass
class Config:
    umbrales: dict[str, Any]
    textos: dict[str, str]
    ignorar: frozenset[str]
    rivales_visibles: dict[str, str]
    entidades: list[Entidad]
    competiciones: dict[str, Competicion]
    fases: dict[str, str]
    fases_euroliga: dict[str, str]
    futbolenlatv: dict[str, Any]
    espn: dict[str, Any]
    euroliga: dict[str, Any]
    derechos: dict[str, Any] = field(default_factory=dict)
    emparejamiento: dict[str, Any] = field(default_factory=dict)
    catalogo: Optional[Catalogo] = None
    excepciones: dict[str, Any] = field(default_factory=dict)
    clasificaciones: dict[str, Any] = field(default_factory=dict)
    escudos: dict[str, Any] = field(default_factory=dict)
    marca: dict[str, Any] = field(default_factory=dict)   # recursos/marca/entidades_marca.json (id -> datos de marca)

    def entidad(self, id_: str) -> Entidad:
        for e in self.entidades:
            if e.id == id_:
                return e
        raise KeyError(id_)

    def entidad_de_nombre(self, nombre: str | None) -> Optional[Entidad]:
        for e in self.entidades:
            if e.es_este(nombre):
                return e
        return None

    def competicion_por_alias(self, deporte: str, nombre: str | None) -> Optional[Competicion]:
        p = plano(nombre)
        for c in self.competiciones.values():
            if c.deporte == deporte and p in c.alias:
                return c
        return None

    def competicion_por_nombre(self, deporte: str, nombre: str | None) -> Optional[Competicion]:
        p = plano(nombre)
        for c in self.competiciones.values():
            if c.deporte == deporte and plano(c.nombre) == p:
                return c
        return None

    def competicion_por_espn(self, liga: str) -> Optional[Competicion]:
        for c in self.competiciones.values():
            if c.espn == liga:
                return c
        return None

    def traducir_fase(self, texto: str | None, crudo: bool = True) -> Optional[str]:
        """Traduce una fase al texto visible; si no se conoce, devuelve el texto original o None."""
        if not texto:
            return None
        hallado = self.fases.get(plano(texto))
        if hallado:
            return hallado
        return texto.strip() if crudo else None

    def nombre_rival(self, nombre: str) -> str:
        """Nombre visible de un rival: si es otra entidad, su nombre de equipo; si es ambiguo, el visible."""
        otra = self.entidad_de_nombre(nombre)
        if otra:
            return otra.nombre_equipo
        return self.rivales_visibles.get(plano(nombre), nombre.strip())


def _leer(nombre: str, dir_config: Path) -> dict:
    with open(dir_config / nombre, encoding="utf-8") as f:
        datos = yaml.safe_load(f)
    if not isinstance(datos, dict):
        raise ValueError(f"{nombre}: se esperaba un mapa YAML")
    return datos


def _leer_marca() -> dict[str, Any]:
    """Datos de marca (colores, escudos). Si el fichero no está, las entidades salen sin ellos."""
    try:
        return json.loads(FICHERO_MARCA.read_text(encoding="utf-8")).get("entidades", {})
    except (OSError, ValueError):
        return {}


def cargar(dir_config: Path | None = None) -> Config:
    d = dir_config or DIR_CONFIG
    ent = _leer("entidades.yaml", d)
    entidades = []
    for e in ent["entidades"]:
        entidades.append(Entidad(
            id=e["id"], nombre=e["nombre"], nombre_equipo=e["nombre_equipo"], deporte=e["deporte"],
            alias=frozenset(plano(a) for a in e["alias"]),
            excluir=tuple(plano(x) for x in e.get("excluir", [])),
            espn_equipo=(e.get("espn") or {}).get("equipo"),
            espn_ligas=tuple((e.get("espn") or {}).get("ligas", [])),
            euroliga_codigo=(e.get("euroliga") or {}).get("codigo"),
            paginas=tuple((e.get("futbolenlatv") or {}).get("paginas", [])),
        ))
    comps = {}
    for clave, c in ent["competiciones"].items():
        comps[clave] = Competicion(clave=clave, nombre=c["nombre"], deporte=c["deporte"],
                                   alias=frozenset(plano(a) for a in c["alias"]), espn=c.get("espn"))
    norm = ent.get("normalizacion", {})
    return Config(
        umbrales=ent["umbrales"], textos=ent["textos"],
        ignorar=frozenset(plano(x) for x in norm.get("ignorar", [])),
        rivales_visibles={plano(k): v for k, v in norm.get("rivales_visibles", {}).items()},
        entidades=entidades, competiciones=comps,
        fases={plano(k): v for k, v in ent.get("fases", {}).items()},
        fases_euroliga=ent.get("fases_euroliga", {}),
        futbolenlatv=ent["futbolenlatv"], espn=ent["espn"], euroliga=ent["euroliga"],
        derechos=_leer("derechos.yaml", d),
        emparejamiento=ent.get("emparejamiento", {}),
        catalogo=cargar_catalogo(_leer("canales.yaml", d)),
        excepciones=_leer("excepciones.yaml", d),
        clasificaciones=_leer("clasificaciones.yaml", d),
        escudos=_leer("escudos.yaml", d),
        marca=_leer_marca(),
    )
