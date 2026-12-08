"""Utilidades comunes de las fuentes: ninguna debe lanzar una excepción hacia fuera."""
from __future__ import annotations

import functools
import logging
from datetime import datetime
from typing import Callable

from ..modelos import EstadoFuente, Partido

log = logging.getLogger("motor.fuentes")

ResultadoFuente = tuple[list[Partido], EstadoFuente]


def protegida(nombre: str) -> Callable:
    """Decorador: captura cualquier excepción y la convierte en un estado de error."""
    def deco(fn: Callable[..., ResultadoFuente]) -> Callable[..., ResultadoFuente]:
        @functools.wraps(fn)
        def envoltura(*args, **kwargs) -> ResultadoFuente:
            try:
                return fn(*args, **kwargs)
            except Exception as e:  # noqa: BLE001 - es deliberado: la fuente nunca tumba el motor
                log.warning("Fuente %s fallida: %s: %s", nombre, type(e).__name__, e)
                return [], EstadoFuente(ok=False, events=0, error=f"{type(e).__name__}: {e}"[:300])
        return envoltura
    return deco


def estado_ok(partidos: list[Partido], ahora: datetime, aviso: str | None = None) -> EstadoFuente:
    return EstadoFuente(ok=True, last_ok_utc=ahora, events=len(partidos), aviso=aviso)
