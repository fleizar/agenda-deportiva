"""Acceso a los datos: red real o muestras en disco (`--sin-red`).

Cada fuente describe lo que necesita como un `Recurso` (URL + ruta de muestra) y el proveedor
lo resuelve. Así el mismo código de lectura sirve para producción y para las pruebas.
"""
from __future__ import annotations

import io
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Protocol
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

    def abrir(self, recurso: Recurso) -> BinaryIO:
        """Fichero binario completo (p. ej. la EPG comprimida), que quien llama debe cerrar."""
        ...

    def abrir_condicional(self, recurso: Recurso, etag: str | None, last_modified: str | None):
        """(flujo | None si 304, {"etag", "last_modified"})."""
        ...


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

    def abrir(self, recurso: Recurso) -> BinaryIO:
        ruta = self.carpeta / recurso.muestra
        try:
            return open(ruta, "rb")
        except OSError as e:
            raise ErrorFuente(f"falta la muestra {recurso.muestra}: {e.strerror or e}") from e

    def abrir_condicional(self, recurso: Recurso, etag: str | None, last_modified: str | None):
        """Sin red no hay 304: siempre el fichero entero y sin metadatos."""
        return self.abrir(recurso), {"etag": None, "last_modified": None}


class ConFallos:
    """Simula la caída de fuentes (variable FALLA_FUENTE) delante de cualquier proveedor sin caché."""

    def __init__(self, interno: "Proveedor", falla: frozenset[str]):
        self.interno, self.falla = interno, falla

    def _comprobar(self, recurso: Recurso) -> None:
        if recurso.fuente in self.falla:
            raise ErrorFuente(MENSAJE_CAIDA_SIMULADA)

    def texto(self, recurso: Recurso) -> str:
        self._comprobar(recurso)
        return self.interno.texto(recurso)

    def abrir(self, recurso: Recurso) -> BinaryIO:
        self._comprobar(recurso)
        return self.interno.abrir(recurso)

    def abrir_condicional(self, recurso: Recurso, etag: str | None, last_modified: str | None):
        self._comprobar(recurso)
        return self.interno.abrir_condicional(recurso, etag, last_modified)


MENSAJE_CAIDA_SIMULADA = "caída simulada (FALLA_FUENTE)"


class ProveedorRed:
    """Descarga con User-Agent propio, timeouts y 2 s de pausa entre peticiones al mismo dominio.

    No guarda nada: la caché (resultados ya procesados) vive en `motor/cache.py`. Solo ofrece la petición
    condicional con `ETag` / `Last-Modified` para la EPG de dobleM.
    """

    def __init__(self, pausa: float = PAUSA_SEGUNDOS, cliente: httpx.Client | None = None):
        self.pausa = pausa
        self._ultima: dict[str, float] = {}
        self._cliente = cliente or httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "es-ES,es;q=0.9,en;q=0.5"},
            timeout=TIMEOUT, follow_redirects=True)

    def _esperar(self, dominio: str) -> None:
        espera = self._ultima.get(dominio, 0.0) + self.pausa - time.monotonic()
        if espera > 0:
            time.sleep(espera)

    def _pedir(self, recurso: Recurso, cabeceras: dict, crudo: bool, condicional: bool = False):
        """Devuelve (cuerpo | None si 304, cabeceras de la respuesta)."""
        dominio = urlsplit(recurso.url).netloc
        self._esperar(dominio)
        try:
            with self._cliente.stream("GET", recurso.url, headers=cabeceras) as r:
                if r.status_code == 304 and condicional:
                    return None, r.headers
                if r.status_code != 200:
                    raise ErrorFuente(f"HTTP {r.status_code}")
                cuerpo = b"".join(r.iter_raw(65536) if crudo else r.iter_bytes(65536))
                if not crudo:
                    cuerpo = cuerpo.decode(r.encoding or "utf-8", errors="replace").encode("utf-8")
                return cuerpo, r.headers
        except httpx.HTTPError as e:
            raise ErrorFuente(f"{type(e).__name__}: {e}") from e
        finally:
            self._ultima[dominio] = time.monotonic()

    def texto(self, recurso: Recurso) -> str:
        return self._pedir(recurso, {}, crudo=False)[0].decode("utf-8", errors="replace")

    def abrir(self, recurso: Recurso) -> BinaryIO:
        """Cuerpo completo en memoria (la EPG comprimida pesa unos 8 MB); quien llama lo cierra."""
        return io.BytesIO(self._pedir(recurso, {}, crudo=True)[0])

    def abrir_condicional(self, recurso: Recurso, etag: str | None, last_modified: str | None):
        """Como `abrir` con `If-None-Match` / `If-Modified-Since`. Devuelve (flujo | None si 304, meta) con
        meta = {"etag", "last_modified"} de la respuesta."""
        cabeceras = {}
        if etag:
            cabeceras["If-None-Match"] = etag
        if last_modified:
            cabeceras["If-Modified-Since"] = last_modified
        cuerpo, h = self._pedir(recurso, cabeceras, crudo=True, condicional=bool(cabeceras))
        if cuerpo is None:  # 304: se conservan los validadores que ya teníamos
            meta = {"etag": h.get("etag") or etag, "last_modified": h.get("last-modified") or last_modified}
        else:
            meta = {"etag": h.get("etag"), "last_modified": h.get("last-modified")}
        return (None if cuerpo is None else io.BytesIO(cuerpo)), meta
