import json
from datetime import datetime, timezone

from motor.fuentes import euroliga
from motor.proveedor import ErrorFuente


def _partidos(cfg, proveedor):
    return euroliga.interpretar(json.loads(proveedor.texto(euroliga.recurso(cfg, "BAS"))), cfg, "baskonia")


def test_38_partidos_del_baskonia(cfg, proveedor):
    ps = _partidos(cfg, proveedor)
    assert len(ps) == 38
    assert all("Baskonia" in (p.local, p.visitante) for p in ps)


def test_zalgiris_baskonia_10_12(cfg, proveedor):
    ps = _partidos(cfg, proveedor)
    z = next(p for p in ps if p.rival == "Zalgiris Kaunas" and p.fecha_local.isoformat() == "2026-12-10")
    assert z.inicio_utc == datetime(2026, 12, 10, 18, 0, tzinfo=timezone.utc)  # 19:00 en Madrid
    assert z.es_local is False and z.visitante == "Baskonia"
    assert z.fase == "Liga regular · Jornada 16"
    assert z.estadio == "Zalgirio Arena" and z.hora_oficial is True


def test_cambio_de_hora_en_euroliga(cfg, proveedor):
    ps = {p.id_origen: p for p in _partidos(cfg, proveedor)}
    anadolu = next(p for p in ps.values() if p.rival.startswith("Anadolu"))   # 25/03, CET
    bayern = next(p for p in ps.values() if "Bayern" in p.rival)              # 02/04, CEST
    assert anadolu.inicio_utc == datetime(2027, 3, 25, 17, 30, tzinfo=timezone.utc)
    assert bayern.inicio_utc == datetime(2027, 4, 2, 18, 30, tzinfo=timezone.utc)


class _Paginado:
    """Simula el feed: sin `limit` devuelve 1 de 3 partidos; con `limit`, todos."""
    def __init__(self, base):
        self.base, self.urls = base, []

    def texto(self, recurso):
        self.urls.append(recurso.url)
        datos = json.loads(json.dumps(self.base))
        if "limit=" not in recurso.url:
            datos["data"] = datos["data"][:1]
        datos["metadata"] = {"totalItems": 3, "totalPages": 3}
        return json.dumps(datos)


def test_paginacion_incompleta_reintenta_con_limit(cfg, proveedor, ahora):
    base = json.loads(proveedor.texto(euroliga.recurso(cfg, "BAS")))
    base["data"] = base["data"][:3]
    prov = _Paginado(base)
    ps, estado = euroliga.leer(cfg, prov, ahora)
    assert len(ps) == 3 and estado.ok
    assert len(prov.urls) == 2 and "limit=" in prov.urls[1]


def test_url_pide_teamcode(cfg):
    assert euroliga.recurso(cfg, "BAS").url.endswith("/games?teamCode=BAS")


class _Roto:
    def texto(self, recurso):
        raise ErrorFuente("HTTP 500")


def test_fuente_caida(cfg, ahora):
    ps, estado = euroliga.leer(cfg, _Roto(), ahora)
    assert ps == [] and not estado.ok
