import os
from datetime import datetime, timezone
from pathlib import Path

import pytest

from motor import config as config_mod
from motor.proveedor import ProveedorMuestras

# Las pruebas no heredan FALLA_FUENTE (en Actions puede venir de una ejecución manual con caída simulada)
os.environ.pop("FALLA_FUENTE", None)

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


@pytest.fixture(scope="session")
def resultado(cfg, proveedor, ahora):
    """Motor completo sobre las muestras: (eventos, estados de fuente, programas de la EPG)."""
    from motor.__main__ import calcular
    r = calcular(cfg, proveedor, ahora)
    assert r is not None
    return r


@pytest.fixture(scope="session")
def estados_fuente(resultado):
    return resultado[1]


@pytest.fixture(scope="session")
def eventos(resultado):
    return resultado[0]


@pytest.fixture(scope="session")
def programas(resultado):
    return resultado[2]


def buscar_evento(eventos, entidad: str, dia: str, rival: str):
    """Evento de una entidad en una fecha de Madrid (AAAA-MM-DD) cuyo rival contiene `rival`."""
    from motor.normalizar import plano, utc_a_madrid_fecha
    hallados = [e for e in eventos if entidad in e.entity_ids
                and utc_a_madrid_fecha(e.start_time_utc).isoformat() == dia
                and plano(rival) in plano(f"{e.home_team} {e.away_team}")]
    assert len(hallados) == 1, (entidad, dia, rival, [e.id for e in hallados])
    return hallados[0]


def canales(evento, confianza: str | None = None) -> set[str]:
    return {b.channel_id for b in evento.broadcasts if confianza in (None, b.confidence)}

