"""Caché por fuente en la rama `datos` (carpeta `cache/`): solo resultados ya procesados.

La rama es pública, así que no se republica contenido de terceros entero (ni el HTML de futbolenlatv, ni las
respuestas de ESPN/Euroliga, ni la EPG de dobleM). Cada fuente guarda un JSON compacto `cache/<fuente>.json`
con lo que su lector ya ha normalizado (partidos o programas de la lista blanca), la fecha de obtención y, en
la EPG, el ETag / Last-Modified de la petición condicional.

Si una fuente falla, su último resultado de menos de `edad_maxima_horas` se reutiliza y queda anotado.
"""
from __future__ import annotations

import json
import logging
from dataclasses import fields
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from .modelos import EstadoFuente, Partido

log = logging.getLogger("motor.cache")

EDAD_MAXIMA_HORAS = 72


def iso(valor: datetime) -> str:
    return valor.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def leer_iso(texto: str) -> datetime:
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


# ---- partidos -------------------------------------------------------------------------------
def partido_a_json(p: Partido) -> dict:
    return {f.name: (iso(v) if isinstance(v := getattr(p, f.name), datetime)
                     else v.isoformat() if isinstance(v, date) else v) for f in fields(Partido)}


def partido_de_json(d: dict) -> Partido:
    d = dict(d)
    d["inicio_utc"] = leer_iso(d["inicio_utc"])
    d["fecha_local"] = date.fromisoformat(d["fecha_local"])
    return Partido(**d)


# ---- programas de la EPG (compactos: [canal, inicio en minutos, fin en minutos, título, categorías]) -------
def programa_a_json(p) -> list:
    return [p.canal_epg, int(p.inicio_utc.timestamp()) // 60, int(p.fin_utc.timestamp()) // 60,
            p.titulo, list(p.categorias)]


def programa_de_json(fila: list, ids: dict, fuente: str):
    """Reconstruye un `Programa`; None si el canal ya no está en la lista blanca."""
    from .fuentes.epg_doblem import Programa  # import tardío: epg_doblem usa este módulo
    canal = ids.get(fila[0])
    if canal is None:
        return None
    return Programa(canal_id=canal.id, canal_epg=fila[0],
                    inicio_utc=datetime.fromtimestamp(fila[1] * 60, timezone.utc),
                    fin_utc=datetime.fromtimestamp(fila[2] * 60, timezone.utc),
                    titulo=fila[3], categorias=tuple(fila[4]), fuente=fuente)


def degradar(estado: EstadoFuente, previo: dict, error: str | None, eventos: int) -> EstadoFuente:
    """Estado de una fuente que ha fallado y se sirve desde la caché: `ok: false`, el error y la fecha del
    último dato bueno en `last_ok_utc`."""
    estado.ok = False
    estado.error = f"{error or 'fallo'} (datos de la caché del {previo['fetched_utc']})"[:300]
    estado.last_ok_utc = leer_iso(previo["fetched_utc"])
    estado.events = eventos
    return estado


# ---- caché ----------------------------------------------------------------------------------
class CacheFuentes:
    def __init__(self, previa: Path | None, nueva: Path | None, ahora: datetime,
                 edad_maxima_horas: int = EDAD_MAXIMA_HORAS, forzadas: frozenset[str] = frozenset()):
        self.forzadas = forzadas
        self.previa = Path(previa) if previa else None
        self.nueva = Path(nueva) if nueva else None
        self.ahora = ahora
        self.edad_maxima = timedelta(hours=edad_maxima_horas)
        self.registro: list[dict] = []   # una entrada por fuente, para estado.json

    def cargar(self, fuente: str) -> Optional[dict]:
        """Último resultado guardado de la fuente (con `fetched_utc`), o None si no hay o es demasiado antiguo."""
        if self.previa is None:
            return None
        try:
            datos = json.loads((self.previa / f"{fuente}.json").read_text(encoding="utf-8"))
            antiguedad = self.ahora - leer_iso(datos["fetched_utc"])
        except (OSError, ValueError, KeyError):
            return None
        if antiguedad > self.edad_maxima:
            log.warning("Caché de %s demasiado antigua (%s): se ignora", fuente, datos["fetched_utc"])
            return None
        return datos

    def reciente(self, fuente: str, minutos: int) -> Optional[dict]:
        """Último dato bueno si tiene menos de `minutos` y la fuente no está forzada (descarga manual o caída simulada)."""
        if fuente in self.forzadas:
            return None
        previo = self.cargar(fuente)
        if previo is None or self.ahora - leer_iso(previo["fetched_utc"]) >= timedelta(minutes=minutos):
            return None
        return previo

    def guardar(self, fuente: str, datos: dict) -> None:
        if self.nueva is None:
            return
        self.nueva.mkdir(parents=True, exist_ok=True)
        (self.nueva / f"{fuente}.json").write_text(
            json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    def anotar(self, fuente: str, estado: str, fetched_utc: str, error: str | None = None) -> None:
        """estado: «descargado», «sin_cambios» (304), «caché por fallo» o «error»."""
        self.registro.append({"fuente": fuente, "recurso": fuente, "estado": estado, "fetched_utc": fetched_utc, "error": error})
