import json
from datetime import datetime, timezone

import pytest

from motor.fuentes import espn
from motor.proveedor import ErrorFuente, Recurso


def _por_id(ps, id_):
    return next(p for p in ps if p.id_origen == id_)


def test_laliga_real_madrid(cfg, proveedor):
    datos = json.loads(proveedor.texto(espn.recurso(cfg, "86", "esp.1")))
    ps = espn.interpretar(datos, cfg, "real_madrid", "esp.1")
    assert len(ps) == 22
    osasuna = _por_id(ps, "401882769")
    assert osasuna.local == "Real Madrid" and osasuna.visitante == "Osasuna" and osasuna.es_local is True
    assert osasuna.inicio_utc == datetime(2026, 12, 13, 20, 0, tzinfo=timezone.utc)
    assert osasuna.hora_oficial is True
    assert osasuna.competicion == "LaLiga EA Sports"
    assert osasuna.estadio == "Santiago Bernabéu"


def test_hora_provisional_marca_no_oficial(cfg, proveedor):
    datos = json.loads(proveedor.texto(espn.recurso(cfg, "86", "esp.1")))
    ps = espn.interpretar(datos, cfg, "real_madrid", "esp.1")
    levante = next(p for p in ps if p.rival == "Levante")
    assert levante.inicio_utc == datetime(2027, 1, 10, 20, 0, tzinfo=timezone.utc)
    assert levante.hora_oficial is False  # timeValid=false: marcador provisional


def test_el_nombre_de_espn_es_visitante_en_local_y_no_se_usa(cfg, proveedor):
    # «Real Madrid at Deportivo» en ESPN: el Real Madrid visita al RC Deportivo.
    datos = json.loads(proveedor.texto(espn.recurso(cfg, "86", "esp.1")))
    ps = espn.interpretar(datos, cfg, "real_madrid", "esp.1")
    dep = next(p for p in ps if p.rival == "RC Deportivo")
    assert dep.es_local is False and dep.local == "RC Deportivo" and dep.visitante == "Real Madrid"


def test_alaves_id_96_y_nombre_visible(cfg, proveedor):
    datos = json.loads(proveedor.texto(espn.recurso(cfg, "96", "esp.1")))
    ps = espn.interpretar(datos, cfg, "alaves", "esp.1")
    assert len(ps) == 23
    levante = ps[0]
    assert levante.local == "Levante" and levante.visitante == "Alavés"
    assert levante.inicio_utc == datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc)
    assert all("Deportivo" != p.local or p.local == "RC Deportivo" for p in ps)


def test_champions_copa_y_supercopa(cfg, proveedor):
    champions = espn.interpretar(json.loads(proveedor.texto(espn.recurso(cfg, "86", "uefa.champions"))), cfg, "real_madrid", "uefa.champions")
    assert [p.rival for p in champions] == ["Arsenal", "LASK Linz", "Shakhtar Donetsk"]
    assert champions[0].inicio_utc == datetime(2026, 12, 9, 20, 0, tzinfo=timezone.utc)
    assert champions[0].fase == "Fase liga" and champions[0].local == "Arsenal"
    copa = espn.interpretar(json.loads(proveedor.texto(espn.recurso(cfg, "96", "esp.copa_del_rey"))), cfg, "alaves", "esp.copa_del_rey")
    assert len(copa) == 1 and copa[0].local == "Girona" and copa[0].fase == "1/16 de final"
    assert copa[0].inicio_utc == datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc)
    sup = espn.interpretar(json.loads(proveedor.texto(espn.recurso(cfg, "86", "esp.super_cup"))), cfg, "real_madrid", "esp.super_cup")
    assert sup[0].competicion == "Supercopa de España" and sup[0].fase == "Semifinales"
    assert sup[0].inicio_utc == datetime(2027, 2, 3, 19, 0, tzinfo=timezone.utc)


def test_url_de_copa_lleva_fixture_true(cfg):
    r = espn.recurso(cfg, "86", "esp.copa_del_rey")
    assert r.url.endswith("/soccer/esp.copa_del_rey/teams/86/schedule?fixture=true")


class _Roto:
    def texto(self, recurso: Recurso) -> str:
        raise ErrorFuente("HTTP 503")


class _Basura:
    def texto(self, recurso: Recurso) -> str:
        return "<html>no es json</html>"


def test_fuente_caida_no_lanza(cfg, ahora):
    ps, estado = espn.leer(cfg, _Roto(), ahora)
    assert ps == [] and estado.ok is False and "503" in estado.error


def test_respuesta_corrupta_no_lanza(cfg, ahora):
    ps, estado = espn.leer(cfg, _Basura(), ahora)
    assert ps == [] and estado.ok is False


def test_evento_malformado_se_descarta_sin_romper(cfg):
    ps = espn.interpretar({"events": [{"id": "1", "date": "2027-01-01T20:00Z", "competitions": []}]}, cfg, "alaves", "esp.1")
    assert ps == []
