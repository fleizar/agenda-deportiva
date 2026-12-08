"""Catálogo de canales (config/canales.yaml): lista blanca, ids de las EPG y etiquetas de futbolenlatv.

Las etiquetas de futbolenlatv llevan el dial entre paréntesis (ver docs/FUENTES.md):
  `M+ LALIGA (M54 O110)`  `M+ Baloncesto (M66)`  `M+ Deportes 2 (64)`  `M+ Vamos (11 y 50)`
y a veces un ámbito o un texto de afiliación: `ETB2 (País Vasco)`, `DAZN (Ver en directo)`,
`Movistar Plus+ (M8): VER PARTIDO`. Todo paréntesis se quita para buscar el canal; el dial, si lo hay,
se conserva.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from .modelos import Dial, Emision, Evento
from .normalizar import plano

_DIAL_MO = re.compile(r"\(M(\d+)\s+O(\d+)\)")        # (M54 O110)
_DIAL_M = re.compile(r"\(M(\d+)\)")                   # (M66)
_DIAL_Y = re.compile(r"\((\d+)\s+y\s+(\d+)\)")        # (11 y 50): dos diales de Movistar
_DIAL_N = re.compile(r"\((\d+)\)")                    # (64)
_PARENTESIS = re.compile(r"\s*\([^)]*\)")
ORDEN_CONFIANZA = {"confirmed": 0, "probable": 1, "estimated": 2}
_COLA = re.compile(r"\s*:\s*VER PARTIDO\s*$", re.IGNORECASE)


def dial_de_etiqueta(etiqueta: str) -> Optional[Dial]:
    if m := _DIAL_MO.search(etiqueta):
        return Dial(movistar=int(m.group(1)), orange=int(m.group(2)))
    if m := _DIAL_M.search(etiqueta):
        return Dial(movistar=int(m.group(1)))
    if m := _DIAL_Y.search(etiqueta):
        return Dial(movistar=int(m.group(1)))  # el primero; el segundo es el dial de otra operadora
    if m := _DIAL_N.search(etiqueta):
        return Dial(movistar=int(m.group(1)))
    return None


def nombre_de_etiqueta(etiqueta: str) -> str:
    """Etiqueta sin dial, ámbito ni texto de afiliación, normalizada para comparar."""
    sin_cola = _COLA.sub("", etiqueta)
    return plano(_PARENTESIS.sub("", sin_cola))


@dataclass
class Canal:
    id: str
    nombre: str
    plataforma: str
    abierto: bool = False
    ambito: str = "national"
    generico: bool = False
    dial: Optional[Dial] = None
    doblem: tuple[str, ...] = ()
    tdtchannels: tuple[str, ...] = ()
    futbolenlatv: tuple[str, ...] = ()


@dataclass
class Clasificacion:
    """Resultado de interpretar una etiqueta de futbolenlatv."""
    tipo: str                       # «canal», «pendiente», «ignorada» o «desconocida»
    canal: Optional[Canal] = None
    dial: Optional[Dial] = None


@dataclass
class Catalogo:
    canales: dict[str, Canal]
    epg: dict[str, Any]
    pendientes: frozenset[str] = frozenset()
    ignoradas: frozenset[str] = frozenset()
    _por_doblem: dict[str, Canal] = field(default_factory=dict)
    _por_tdt: dict[str, Canal] = field(default_factory=dict)
    _por_etiqueta: dict[str, Canal] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for c in self.canales.values():
            for i in c.doblem:
                self._por_doblem[i] = c
            for i in c.tdtchannels:
                self._por_tdt[i] = c
            for e in c.futbolenlatv:
                self._por_etiqueta[plano(e)] = c

    # ---- EPG -----------------------------------------------------------------------
    def ids_doblem(self) -> dict[str, Canal]:
        return self._por_doblem

    def ids_tdtchannels(self) -> dict[str, Canal]:
        return {i: c for i, c in self._por_tdt.items() if c.abierto}

    def competicion_implicita(self, id_epg: str) -> Optional[str]:
        return (self.epg.get("competicion_implicita") or {}).get(id_epg)

    # ---- futbolenlatv -----------------------------------------------------------------
    def clasificar(self, etiqueta: str) -> Clasificacion:
        nombre = nombre_de_etiqueta(etiqueta)
        if not nombre or nombre in self.pendientes:
            return Clasificacion("pendiente")
        if nombre in self.ignoradas:
            return Clasificacion("ignorada")
        canal = self._por_etiqueta.get(nombre)
        if canal is None:
            return Clasificacion("desconocida")
        return Clasificacion("canal", canal, canal.dial or dial_de_etiqueta(etiqueta))

    def convertir_etiquetas(self, etiquetas: list[str]) -> tuple[list[Emision], list[str]]:
        """Etiquetas de futbolenlatv -> emisiones confirmadas. Devuelve también las etiquetas desconocidas."""
        vistos: dict[str, Clasificacion] = {}
        desconocidas: list[str] = []
        for e in etiquetas:
            c = self.clasificar(e)
            if c.tipo == "desconocida":
                desconocidas.append(e)
            elif c.tipo == "canal" and c.canal.id not in vistos:
                vistos[c.canal.id] = c
        emisiones = [self.emision(c.canal, "confirmed", ["futbolenlatv"], dial=c.dial) for c in vistos.values()]
        return self.sin_genericos(emisiones), desconocidas

    def sin_genericos(self, emisiones: list[Emision]) -> list[Emision]:
        """Quita las etiquetas de plataforma («DAZN») si ya hay un canal concreto de esa plataforma."""
        concretas = {e.platform for e in emisiones if not self.canales[e.channel_id].generico}
        return [e for e in emisiones if not (self.canales[e.channel_id].generico and e.platform in concretas)]

    # ---- construcción de emisiones ---------------------------------------------------------
    def emision(self, canal: Canal, confianza: str, fuentes: list[str],
                dial: Optional[Dial] = None, nota: Optional[str] = None) -> Emision:
        return Emision(
            channel_id=canal.id, channel_name=canal.nombre, platform=canal.plataforma,
            is_free_to_air=canal.abierto, scope=canal.ambito, dial=canal.dial or dial,
            confidence=confianza, sources=list(fuentes), note=nota,
        )


def cargar_catalogo(datos: dict[str, Any]) -> Catalogo:
    canales: dict[str, Canal] = {}
    for id_, c in datos["canales"].items():
        dial = Dial(**c["dial"]) if c.get("dial") else None
        canales[id_] = Canal(
            id=id_, nombre=c["nombre"], plataforma=c["plataforma"], abierto=bool(c.get("abierto", False)),
            ambito=c.get("ambito", "national"), generico=bool(c.get("generico", False)), dial=dial,
            doblem=tuple(c.get("doblem", ())), tdtchannels=tuple(c.get("tdtchannels", ())),
            futbolenlatv=tuple(c.get("futbolenlatv", ())),
        )
    return Catalogo(
        canales=canales, epg=datos.get("epg", {}),
        pendientes=frozenset(plano(x) for x in datos.get("etiquetas_pendientes", [])),
        ignoradas=frozenset(plano(x) for x in datos.get("etiquetas_ignoradas", [])),
    )


def añadir(ev: Evento, nueva: Emision) -> None:
    """Suma una emisión al evento: si el canal ya está, une las fuentes y se queda con la mejor confianza."""
    previa = next((b for b in ev.broadcasts if b.channel_id == nueva.channel_id), None)
    if previa is None:
        ev.broadcasts.append(nueva)
        return
    if previa.confidence == "estimated" and nueva.confidence != "estimated":
        ev.broadcasts[ev.broadcasts.index(previa)] = nueva  # la estimada por derechos cede ante la guía
        return
    previa.sources = sorted(set(previa.sources) | set(nueva.sources))
    if ORDEN_CONFIANZA[nueva.confidence] < ORDEN_CONFIANZA[previa.confidence]:
        previa.confidence = nueva.confidence
    previa.dial = previa.dial or nueva.dial
    previa.note = previa.note or nueva.note
