"""Acceso a los datos: red real o muestras en disco (`--sin-red`).

Cada fuente describe lo que necesita como un `Recurso` (URL + ruta de muestra) y el proveedor
lo resuelve. Así el mismo código de lectura sirve para producción y para las pruebas.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

import httpx

log = logging.getLogger("motor.proveedor")

USER_AGENT = ("AgendaDeportivaPersonal/0.1 (+https://github.com/fleizar/agenda-deportiva; "
              "uso personal, pocas peticiones)")
PAUSA_SEGUNDOS = 2.0
TIMEOUT = httpx.Timeout(connect=15.0, read=60.0, write=15.0, pool=15.0)


class ErrorFuente(Exception):
    """Fallo controlado al obtener o interpretar una fuente."""


@dataclass(frozen=True)
class Recurso:
    fuente: str
    url: str
    muestra: str  # ruta relativa dentro de la carpeta de muestras


class Proveedor(Protocol):
    def texto(self, recurso: Recurso) -> str: ...


class ProveedorMuestras:
    """Lee los recursos de una carpeta (recortes reales de la rama `muestras`)."""

    def __init__(self, carpeta: Path):
        self.carpeta = Path(carpeta)

    def texto(self, recurso: Recurso) -> str:
        ruta = self.carpeta / recurso.muestra
        try:
            return ruta.read_text(encoding="utf-8")
        except OSError as e:
            raise ErrorFuente(f"falta la muestra {recurso.muestra}: {e.strerror or e}") from e


class ProveedorRed:
    """Descarga con User-Agent propio, timeouts y 2 s de pausa entre peticiones al mismo dominio."""

    def __init__(self, pausa: float = PAUSA_SEGUNDOS, cliente: httpx.Client | None = None):
        self.pausa = pausa
        self._ultima: dict[str, float] = {}
        self._cliente = cliente or httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "es-ES,es;q=0.9,en;q=0.5"},
            timeout=TIMEOUT, follow_redirects=True)

    def texto(self, recurso: Recurso) -> str:
        dominio = urlsplit(recurso.url).netloc
        espera = self._ultima.get(dominio, 0.0) + self.pausa - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        try:
            r = self._cliente.get(recurso.url)
        except httpx.HTTPError as e:
            raise ErrorFuente(f"{type(e).__name__}: {e}") from e
        finally:
            self._ultima[dominio] = time.monotonic()
        if r.status_code != 200:
            raise ErrorFuente(f"HTTP {r.status_code}")
        return r.text
