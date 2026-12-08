from datetime import datetime, timezone
from pathlib import Path

import pytest

from motor import config as config_mod
from motor.proveedor import ProveedorMuestras

MUESTRAS = Path(__file__).parent / "muestras"
AHORA = datetime(2026, 12, 8, 17, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="session")
def cfg():
    return config_mod.cargar()


@pytest.fixture(scope="session")
def proveedor():
    return ProveedorMuestras(MUESTRAS)


@pytest.fixture(scope="session")
def ahora():
    return AHORA


@pytest.fixture(scope="session")
def partidos(cfg, proveedor, ahora):
    """Partidos crudos de las tres fuentes, leídos de las muestras."""
    from motor.fuentes import espn, euroliga, futbolenlatv
    out = {}
    for nombre, mod in (("futbolenlatv", futbolenlatv), ("espn", espn), ("euroliga", euroliga)):
        ps, estado = mod.leer(cfg, proveedor, ahora)
        assert estado.ok, (nombre, estado.error)
        out[nombre] = ps
    return out
