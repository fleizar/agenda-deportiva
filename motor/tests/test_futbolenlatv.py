from datetime import date, datetime, timezone

import pytest

from motor.fuentes import futbolenlatv as fel
from motor.proveedor import ErrorFuente


def _leer(cfg, proveedor, ruta):
    ents = [e for e in cfg.entidades if ruta in e.paginas]
    return fel.interpretar(proveedor.texto(fel.recurso(cfg, ruta)), cfg, ents)


def test_levante_alaves_12_12_14h_madrid_es_13z(cfg, proveedor):
    ps = _leer(cfg, proveedor, "/equipo/alaves")
    p = ps[0]
    assert (p.local, p.visitante) == ("Levante", "Alavés")
    assert p.inicio_utc == datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc)
    assert p.fecha_local == date(2026, 12, 12) and p.competicion == "LaLiga EA Sports"
    assert p.canal_real is True and p.hora_pd is False


def test_start_date_utc_coincide_con_la_hora_local_en_verano(cfg, proveedor):
    # 04/04/2027 17:00 en Madrid (CEST) = 15:00Z; la guía lo trae en startDate
    ps = _leer(cfg, proveedor, "/equipo/real-madrid")
    p = next(p for p in ps if p.fecha_local == date(2027, 4, 4))
    assert p.rival.startswith("At")
    assert p.inicio_utc == datetime(2027, 4, 4, 15, 0, tzinfo=timezone.utc)


def test_canal_por_confirmar_no_cuenta_como_canal(cfg, proveedor):
    ps = _leer(cfg, proveedor, "/equipo/real-madrid")
    levante = next(p for p in ps if p.rival == "Levante" and p.fecha_local == date(2027, 1, 10))
    assert levante.canal_real is False
    assert levante.canales_raw == ["Canal por confirmar"]


def test_canal_real_con_dial_en_la_etiqueta(cfg, proveedor):
    ps = _leer(cfg, proveedor, "/equipo/alaves")
    assert "M+ LALIGA (M54 O110)" in ps[0].canales_raw
    assert "DAZN App Gratis (Ver gratis)" in ps[0].canales_raw


def test_alaves_no_incluye_al_rc_deportivo(cfg, proveedor):
    ps = _leer(cfg, proveedor, "/equipo/alaves")
    dep = next(p for p in ps if p.fecha_local == date(2027, 5, 16))
    assert dep.local == "RC Deportivo" and dep.visitante == "Alavés" and dep.entidad == "alaves"
    assert all(p.entidad == "alaves" for p in ps)


def test_baskonia_en_la_pagina_de_baloncesto(cfg, proveedor):
    ps = _leer(cfg, proveedor, "/deporte/baloncesto")
    assert len(ps) == 47
    assert {p.entidad for p in ps} == {"baskonia"}   # el Real Madrid Baloncesto no se cuela
    assert {p.competicion for p in ps} == {"Liga Endesa", "Euroliga"}
    hoy = ps[0]
    assert (hoy.local, hoy.visitante) == ("Baskonia", "Monbus Obradoiro")
    assert hoy.inicio_utc == datetime(2026, 12, 8, 11, 0, tzinfo=timezone.utc)


def test_cambio_de_hora_en_baloncesto_28_marzo_2027(cfg, proveedor):
    ps = _leer(cfg, proveedor, "/deporte/baloncesto")
    antes = next(p for p in ps if p.fecha_local == date(2027, 3, 25))   # 18:30 CET -> 17:30Z
    dia = next(p for p in ps if p.fecha_local == date(2027, 3, 28))     # 12:00 CEST -> 10:00Z
    despues = next(p for p in ps if p.fecha_local == date(2027, 4, 2))  # 20:30 CEST -> 18:30Z
    assert antes.inicio_utc == datetime(2027, 3, 25, 17, 30, tzinfo=timezone.utc)
    assert dia.inicio_utc == datetime(2027, 3, 28, 10, 0, tzinfo=timezone.utc)
    assert dia.rival == "Casademont Zaragoza"
    assert despues.inicio_utc == datetime(2027, 4, 2, 18, 30, tzinfo=timezone.utc)


def test_tenis_alcaraz_pd_y_rival_por_decidir(cfg, proveedor):
    ps = _leer(cfg, proveedor, "/deporte/tenis")
    assert len(ps) == 4 and {p.entidad for p in ps} == {"alcaraz"}
    assert all(p.hora_pd for p in ps)
    sk = next(p for p in ps if p.competicion == "Six Kings Slam")
    assert sk.rival == "Rival por decidir" and sk.fase == "Semifinales"
    assert sk.local == "Carlos Alcaraz" and sk.es_local is None
    assert sk.fecha_local == date(2026, 12, 28)


def test_las_filas_de_sesion_no_son_partidos(cfg, proveedor):
    # Next Gen ATP Finals no tiene a Alcaraz; las filas de una columna se ignoran
    ps = _leer(cfg, proveedor, "/deporte/tenis")
    assert not any("Next Gen" in p.competicion for p in ps)


def test_pagina_vacia_es_fallo_de_fuente(cfg):
    ents = [cfg.entidad("alaves")]
    with pytest.raises(ErrorFuente):
        fel.interpretar("<html><body><h1>Just a moment...</h1></body></html>", cfg, ents)


class _SoloVacia:
    def texto(self, recurso):
        return "<html><body>Cloudflare</body></html>"


def test_leer_con_todas_las_paginas_vacias(cfg, ahora):
    ps, estado = fel.leer(cfg, _SoloVacia(), ahora)
    assert ps == [] and estado.ok is False and "tablas de día" in estado.error


class _UnaPaginaMal:
    def __init__(self, proveedor):
        self.p = proveedor

    def texto(self, recurso):
        if recurso.url.endswith("/deporte/baloncesto"):
            return "<html></html>"
        return self.p.texto(recurso)


def test_fallo_parcial_devuelve_lo_bueno_y_marca_error(cfg, proveedor, ahora):
    ps, estado = fel.leer(cfg, _UnaPaginaMal(proveedor), ahora)
    assert estado.ok is False and "/deporte/baloncesto" in estado.error
    assert {p.entidad for p in ps} == {"real_madrid", "alaves", "alcaraz"}
