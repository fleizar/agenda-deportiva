"""EPG XMLTV de dobleM (y de tdtchannels como respaldo): lectura en flujo, solo la lista blanca.

El fichero pesa 8 MB comprimido y 95 MB sin comprimir (624 canales, 82 000 programas), así que se lee con
`iterparse` sobre el `.gz`, sin construir el árbol, y solo se conservan los programas de los canales de
`canales.yaml` en los próximos días (docs/FUENTES.md, apartado 5).

- Cada `<programme>` lleva su propio desfase horario (`20261208095200 +0100`): se respeta siempre.
- Hay un `<title lang="en">` limpio y otro `lang="es"` con marcas de color (`[COLOR tomato]…[/COLOR]`).
- El analizador XML es `defusedxml`: la guía es de un tercero.
"""
from __future__ import annotations

import gzip
import io
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import BinaryIO, Optional

from defusedxml import DefusedXmlException, ElementTree as ET

from ..cache import CacheFuentes, iso, leer_iso, programa_a_json, programa_de_json
from ..canales import Canal
from ..config import Config
from ..modelos import EstadoFuente
from ..normalizar import MADRID
from ..proveedor import ErrorFuente, Proveedor, Recurso
from .base import protegida

log = logging.getLogger("motor.epg")

FUENTE = "epg_doblem"
FUENTES_EPG = frozenset({"epg_doblem", "epg_tdtchannels"})
_COLOR = re.compile(r"\[/?COLOR[^\]]*\]")
_GENERADO = re.compile(r"(\d{2})/(\d{2})/(\d{4})\s+(\d{2}):(\d{2})")
_FORMATO_HORA = "%Y%m%d%H%M%S %z"
_AVISO_EPG_ANTIGUA_HORAS = 12


@dataclass(frozen=True)
class Programa:
    canal_id: str            # id canónico (canales.yaml)
    canal_epg: str           # id literal de la guía
    inicio_utc: datetime
    fin_utc: datetime
    titulo: str
    categorias: tuple[str, ...] = ()
    fuente: str = FUENTE     # «epg_doblem» o «epg_tdtchannels»


def _hora(texto: str) -> datetime:
    texto = texto.strip()
    if len(texto) == 14:  # sin desfase: UTC
        texto += " +0000"
    return datetime.strptime(texto, _FORMATO_HORA).astimezone(timezone.utc)


def _titulo(el) -> str:
    """Prefiere el título `lang="en"` (limpio); si no, el primero, sin marcas de color."""
    titulos = el.findall("title")
    elegido = next((t for t in titulos if t.attrib.get("lang") == "en"), titulos[0] if titulos else None)
    return _COLOR.sub("", (elegido.text or "") if elegido is not None else "").strip()


def _generada(texto: Optional[str]) -> Optional[datetime]:
    """`dobleM 08/12/2026 16:47` (hora de Madrid) -> UTC."""
    m = _GENERADO.search(texto or "")
    if not m:
        return None
    d, mes, a, h, mi = (int(x) for x in m.groups())
    return datetime(a, mes, d, h, mi, tzinfo=MADRID).astimezone(timezone.utc)


def leer_xmltv(flujo: BinaryIO, ids: dict[str, Canal], desde: datetime, hasta: datetime, fuente: str = FUENTE
               ) -> tuple[list[Programa], Optional[datetime], dict[str, int]]:
    """Lee el XMLTV (comprimido o no) y devuelve (programas de la lista blanca, hora de generación, estadísticas)."""
    cabecera = flujo.read(2)
    flujo.seek(0)
    entrada = gzip.GzipFile(fileobj=flujo) if cabecera == b"\x1f\x8b" else flujo
    programas: list[Programa] = []
    stats = {"canales": 0, "programas": 0}
    canales_con_datos: set[str] = set()
    generado: Optional[datetime] = None
    raiz = None
    for evento, el in ET.iterparse(entrada, events=("start", "end")):
        if evento == "start":
            if raiz is None:
                raiz = el
                generado = _generada(el.attrib.get("generator-info-name"))
            continue
        if el.tag == "channel":
            stats["canales"] += 1
            el.clear()
        elif el.tag == "programme":
            stats["programas"] += 1
            canal = ids.get(el.attrib.get("channel", ""))
            if canal is not None:
                try:
                    inicio, fin = _hora(el.attrib["start"]), _hora(el.attrib["stop"])
                except (KeyError, ValueError):
                    inicio = fin = None
                if inicio is not None and fin > desde and inicio < hasta:
                    programas.append(Programa(
                        canal_id=canal.id, canal_epg=el.attrib["channel"], inicio_utc=inicio, fin_utc=fin,
                        titulo=_titulo(el),
                        categorias=tuple(c.text.strip() for c in el.findall("category") if c.text), fuente=fuente,
                    ))
                    canales_con_datos.add(el.attrib["channel"])
            el.clear()
            if stats["programas"] % 2000 == 0 and raiz is not None:
                raiz.clear()  # libera los hijos ya procesados
    stats["canales_con_datos"] = len(canales_con_datos)
    return programas, generado, stats


def _leer_fuente(cfg: Config, proveedor: Proveedor, ahora: datetime, id_fuente: str, url: str,
                 muestra: str, ids: dict[str, Canal], dias: int, cache: Optional[CacheFuentes] = None):
    """Con `cache`, la petición es condicional (ETag / Last-Modified) y solo se guardan los programas ya
    filtrados a la lista blanca. En un 304 se reutilizan los guardados."""
    desde = ahora - timedelta(hours=cfg.umbrales["publicar_horas_atras"])
    hasta = ahora + timedelta(days=dias)
    previo = cache.cargar(id_fuente) if cache else None
    etag = previo.get("etag") if previo else None
    modificado = previo.get("last_modified") if previo else None
    flujo, meta = proveedor.abrir_condicional(Recurso(id_fuente, url, muestra), etag, modificado)
    if flujo is None:   # 304: la guía no ha cambiado desde la última vez
        if previo is None:
            raise ErrorFuente("304 sin caché previa")
        programas = [q for f in previo["programas"] if (q := programa_de_json(f, ids, id_fuente)) and q.fin_utc > desde]
        generado = leer_iso(previo["generated_utc"]) if previo.get("generated_utc") else None
        cache.guardar(id_fuente, {**previo, "fetched_utc": iso(ahora),
                                  "programas": [programa_a_json(q) for q in programas]})
        cache.anotar(id_fuente, "sin_cambios", iso(ahora))
        log.info("%s: 304, se reutilizan %d programas ya filtrados", id_fuente, len(programas))
        return programas, EstadoFuente(ok=True, last_ok_utc=ahora, events=len(programas), epg_generated=generado,
                                       aviso=_aviso_antigua(ahora, generado))
    try:
        try:
            programas, generado, stats = leer_xmltv(flujo, ids, desde, hasta, id_fuente)
        except (ET.ParseError, DefusedXmlException, OSError, EOFError) as e:
            raise ErrorFuente(f"EPG ilegible: {type(e).__name__}: {e}") from e
    finally:
        flujo.close()
    if stats["canales"] == 0 or stats["programas"] == 0:
        raise ErrorFuente("la guía no contiene canales ni programas (¿cambió el formato?)")
    if not programas:
        raise ErrorFuente("la guía no trae ningún programa de la lista blanca en los próximos días")
    ausentes = len(ids) - len({i for i in ids if i in {p.canal_epg for p in programas}})
    if ausentes:
        log.info("%s: %d ids de la lista blanca sin programas en la ventana", id_fuente, ausentes)
    if cache:
        cache.guardar(id_fuente, {"fetched_utc": iso(ahora), "etag": meta["etag"], "last_modified": meta["last_modified"],
                                  "generated_utc": iso(generado) if generado else None,
                                  "programas": [programa_a_json(q) for q in programas]})
        cache.anotar(id_fuente, "descargado", iso(ahora))
    return programas, EstadoFuente(ok=True, last_ok_utc=ahora, events=len(programas), epg_generated=generado,
                                   aviso=_aviso_antigua(ahora, generado))


def _aviso_antigua(ahora: datetime, generado: Optional[datetime]) -> Optional[str]:
    if generado and ahora - generado > timedelta(hours=_AVISO_EPG_ANTIGUA_HORAS):
        return f"guía generada hace {(ahora - generado).total_seconds() / 3600:.0f} h"
    return None


def desde_cache(cfg: Config, cache: CacheFuentes, ahora: datetime, id_fuente: str, ids: dict[str, Canal]):
    """Programas guardados de la última descarga buena (≤72 h), o None si no hay."""
    previo = cache.cargar(id_fuente)
    if previo is None:
        return None
    desde = ahora - timedelta(hours=cfg.umbrales["publicar_horas_atras"])
    programas = [q for f in previo["programas"] if (q := programa_de_json(f, ids, id_fuente)) and q.fin_utc > desde]
    return programas, previo


@protegida(FUENTE)
def leer(cfg: Config, proveedor: Proveedor, ahora: datetime, cache: Optional[CacheFuentes] = None):
    """EPG principal (dobleM). Nunca lanza: un fallo devuelve `([], EstadoFuente(ok=False))`."""
    p = cfg.catalogo.epg["principal"]
    return _leer_fuente(cfg, proveedor, ahora, p["id"], p["url"], "epg/guiatv.xml.gz",
                        cfg.catalogo.ids_doblem(), int(p["dias"]), cache)


def respaldos_a_usar(cfg: Config, doblem_ok: bool) -> list[dict]:
    """EPG de respaldo que toca usar: `siempre`, o `solo_si_doblem_falla` cuando dobleM ha fallado."""
    usar = []
    for r in cfg.catalogo.epg.get("respaldo", []):
        modo = r.get("modo", "desactivada")
        if modo == "siempre" or (modo == "solo_si_doblem_falla" and not doblem_ok):
            usar.append(r)
    return usar


@protegida("epg_respaldo")
def leer_respaldo(cfg: Config, proveedor: Proveedor, ahora: datetime, respaldo: dict):
    """EPG de respaldo (tdtchannels): solo canales en abierto."""
    dias = int(cfg.catalogo.epg["principal"]["dias"])
    return _leer_fuente(cfg, proveedor, ahora, respaldo["id"], respaldo["url"],
                        f"epg/{respaldo['id'].removeprefix('epg_')}.xml.gz",
                        cfg.catalogo.ids_tdtchannels(), dias)
