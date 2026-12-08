"""Acceso a los datos: red real o muestras en disco (`--sin-red`).

Cada fuente describe lo que necesita como un `Recurso` (URL + ruta de muestra) y el proveedor
lo resuelve. Así el mismo código de lectura sirve para producción y para las pruebas.
"""
from __future__ import annotations

import io
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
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


MENSAJE_CAIDA_SIMULADA = "caída simulada (FALLA_FUENTE)"
EDAD_MAXIMA_CACHE_HORAS = 72


def _iso(valor: datetime) -> str:
    return valor.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _leer_iso(texto: str) -> datetime:
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


class ProveedorRed:
    """Descarga con User-Agent propio, timeouts y 2 s de pausa entre peticiones al mismo dominio.

    Caché por recurso (carpeta `cache/` de la rama `datos`, con la misma estructura que las muestras):
      - `cache_previa`: la caché de la ejecución anterior. De ahí salen `ETag` / `Last-Modified` para las
        peticiones condicionales (HTTP 304 = se reutiliza el cuerpo guardado).
      - `cache_nueva`: la caché que se publicará: cada recurso se guarda con su `.meta.json`.
      - Si una fuente falla (o se simula la caída con `falla`), se reutiliza su último dato bueno siempre que
        tenga menos de `edad_maxima_horas`; queda anotado en `degradadas` para marcarlo en `sources`.
    """

    def __init__(self, pausa: float = PAUSA_SEGUNDOS, cliente: httpx.Client | None = None,
                 cache_previa: Path | None = None, cache_nueva: Path | None = None,
                 falla: frozenset[str] = frozenset(), ahora: datetime | None = None,
                 edad_maxima_horas: int = EDAD_MAXIMA_CACHE_HORAS):
        self.pausa = pausa
        self._ultima: dict[str, float] = {}
        self._cliente = cliente or httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "es-ES,es;q=0.9,en;q=0.5"},
            timeout=TIMEOUT, follow_redirects=True)
        self.cache_previa = Path(cache_previa) if cache_previa else None
        self.cache_nueva = Path(cache_nueva) if cache_nueva else None
        self.falla = frozenset(falla)
        self.ahora = ahora or datetime.now(timezone.utc)
        self.edad_maxima = timedelta(hours=edad_maxima_horas)
        self.registro: list[dict] = []                 # una entrada por recurso, para estado.json
        self.degradadas: dict[str, list[dict]] = {}    # fuente -> recursos servidos desde la caché por un fallo

    # ---- caché -----------------------------------------------------------------------------
    def _previo(self, recurso: Recurso):
        if self.cache_previa is None:
            return None
        cuerpo, meta = self.cache_previa / recurso.muestra, self.cache_previa / (recurso.muestra + ".meta.json")
        try:
            datos = json.loads(meta.read_text(encoding="utf-8"))
            contenido = cuerpo.read_bytes()
            datos["_fecha"] = _leer_iso(datos["fetched_utc"])
        except (OSError, ValueError, KeyError):
            return None
        if self.ahora - datos["_fecha"] > self.edad_maxima:
            log.warning("Caché de %s demasiado antigua (%s): se ignora", recurso.muestra, datos["fetched_utc"])
            return None
        return datos, contenido

    def _guardar(self, recurso: Recurso, cuerpo: bytes, meta: dict) -> None:
        if self.cache_nueva is None:
            return
        destino = self.cache_nueva / recurso.muestra
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(cuerpo)
        limpio = {k: v for k, v in meta.items() if not k.startswith("_")}
        Path(str(destino) + ".meta.json").write_text(json.dumps(limpio, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # ---- red -------------------------------------------------------------------------------
    def _pedir(self, recurso: Recurso, previo, crudo: bool) -> tuple[bytes, dict]:
        dominio = urlsplit(recurso.url).netloc
        espera = self._ultima.get(dominio, 0.0) + self.pausa - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        cabeceras = {}
        if previo:
            if previo[0].get("etag"):
                cabeceras["If-None-Match"] = previo[0]["etag"]
            if previo[0].get("last_modified"):
                cabeceras["If-Modified-Since"] = previo[0]["last_modified"]
        try:
            with self._cliente.stream("GET", recurso.url, headers=cabeceras) as r:
                if r.status_code == 304 and previo:
                    meta = {k: v for k, v in previo[0].items() if not k.startswith("_")}
                    meta["fetched_utc"] = _iso(self.ahora)
                    return previo[1], {**meta, "_estado": "sin_cambios"}
                if r.status_code != 200:
                    raise ErrorFuente(f"HTTP {r.status_code}")
                cuerpo = b"".join(r.iter_raw(65536) if crudo else r.iter_bytes(65536))
                if not crudo:
                    cuerpo = cuerpo.decode(r.encoding or "utf-8", errors="replace").encode("utf-8")
                meta = {"url": recurso.url, "etag": r.headers.get("etag"), "last_modified": r.headers.get("last-modified"),
                        "fetched_utc": _iso(self.ahora), "bytes": len(cuerpo), "_estado": "descargado"}
                return cuerpo, meta
        except httpx.HTTPError as e:
            raise ErrorFuente(f"{type(e).__name__}: {e}") from e
        finally:
            self._ultima[dominio] = time.monotonic()

    def _resolver(self, recurso: Recurso, crudo: bool) -> bytes:
        previo = self._previo(recurso)
        try:
            if recurso.fuente in self.falla:
                raise ErrorFuente(MENSAJE_CAIDA_SIMULADA)
            cuerpo, meta = self._pedir(recurso, previo, crudo)
        except ErrorFuente as e:
            self.registro.append({"fuente": recurso.fuente, "recurso": recurso.muestra,
                                  "estado": "caché por fallo" if previo else "error", "error": str(e),
                                  "fetched_utc": previo[0]["fetched_utc"] if previo else None})
            if previo is None:
                raise
            log.warning("%s falla (%s): se usa la caché del %s", recurso.muestra, e, previo[0]["fetched_utc"])
            self.degradadas.setdefault(recurso.fuente, []).append(
                {"recurso": recurso.muestra, "error": str(e), "fetched_utc": previo[0]["fetched_utc"]})
            self._guardar(recurso, previo[1], previo[0])
            return previo[1]
        self.registro.append({"fuente": recurso.fuente, "recurso": recurso.muestra, "estado": meta["_estado"],
                              "etag": meta.get("etag"), "fetched_utc": meta["fetched_utc"], "bytes": len(cuerpo)})
        self._guardar(recurso, cuerpo, meta)
        return cuerpo

    def texto(self, recurso: Recurso) -> str:
        return self._resolver(recurso, crudo=False).decode("utf-8", errors="replace")

    def abrir(self, recurso: Recurso) -> BinaryIO:
        """Cuerpo completo en memoria (la EPG comprimida pesa unos 8 MB); quien llama lo cierra."""
        return io.BytesIO(self._resolver(recurso, crudo=True))
