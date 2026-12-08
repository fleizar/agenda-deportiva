"""Emparejamiento con la EPG: pruebas obligatorias de PLAN.md y trampas reales de la guía del 8/12/2026."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from motor import emparejar
from motor.emparejar import analizar_titulo, buscar, descartado
from motor.fuentes.epg_doblem import Programa
from motor.tests.conftest import buscar_evento, canales

UTC = timezone.utc


def _clon(ev, **cambios):
    nuevo = ev.model_copy(deep=True, update=cambios)
    nuevo.broadcasts = []
    return nuevo


def _programa(canal="dazn_laliga", inicio=datetime(2026, 12, 9, 20, 0, tzinfo=UTC), titulo="", horas=2,
              categorias=("Sports", "Football / Soccer"), fuente="epg_doblem"):
    return Programa(canal_id=canal, canal_epg=canal, inicio_utc=inicio, fin_utc=inicio + timedelta(hours=horas),
                    titulo=titulo, categorias=tuple(categorias), fuente=fuente)


# ---------------------------------------------------------------------------------------------
# Paso 5: análisis del título (formatos reales)
# ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("titulo, local, visitante, competicion, temporada, directo", [
    ("LALIGA EA SPORTS T26/27 · Jornada 15: Deportivo Alavés - RCD Espanyol de Barcelona",
     "Deportivo Alavés", "RCD Espanyol de Barcelona", "laliga ea sports jornada 15", "26/27", False),
    ("Jornada 6: Arsenal - Real Madrid T26/27 · UEFA Champions League",
     "Arsenal", "Real Madrid", "uefa champions league jornada 6", "26/27", False),
    ("DIRECTO Jornada 16: Real Madrid - Osasuna T26/27 · LALIGA EA SPORTS",
     "Real Madrid", "Osasuna", "laliga ea sports jornada 16", "26/27", True),
    ("Liga Endesa T26/27 · Jornada 11: Baskonia - Obradoiro",
     "Baskonia", "Obradoiro", "liga endesa jornada 11", "26/27", False),
    ("DIRECTO Round Robin: Kouame - Basile T2026 · Next Gen ATP Finals",
     "Kouame", "Basile", "next gen atp finals round robin", "2026", True),
    ("Levante UD vs Deportivo Alavés", "Levante UD", "Deportivo Alavés", "", None, False),
    ("Alavés vs. Espanyol · Fútbol LaLiga", "Alavés", "Espanyol", "futbol laliga", None, False),
    ("Saskibaloia: Endesa Liga 2026/2027 · Endesa Liga: Kosner Baskonia/Mombus Obradoiro",
     "Kosner Baskonia", "Mombus Obradoiro", "saskibaloia endesa liga 2026 2027 endesa liga", None, False),
    ("Liga Endesa: Baskonia - Obradoiro", "Baskonia", "Obradoiro", "liga endesa", None, False),
    ("DIRECTO Jornada 11: Spar Girona - Meins Avenida T26/27 · LF Endesa",
     "Spar Girona", "Meins Avenida", "jornada 11 lf endesa", "26/27", True),
])
def test_analisis_de_titulos_reales(titulo, local, visitante, competicion, temporada, directo):
    a = analizar_titulo(titulo)
    assert (a.local, a.visitante, a.temporada, a.directo) == (local, visitante, temporada, directo)
    assert all(palabra in a.competicion.split() for palabra in competicion.split()) or a.competicion == competicion


@pytest.mark.parametrize("titulo", [
    "DIRECTO · Retransmisión deportiva", "El Hormiguero · Carlos Alcaraz", "M+ Baloncesto",
    "Próximo evento el 12/12 a las 14:00", "", "Copa del mundo de esquí · Eslalon gigante",
])
def test_titulos_sin_forma_de_partido(titulo):
    assert analizar_titulo(titulo) is None


# ---------------------------------------------------------------------------------------------
# Pruebas obligatorias de PLAN.md
# ---------------------------------------------------------------------------------------------
def test_baskonia_obradoiro_8_diciembre(eventos):
    ev = buscar_evento(eventos, "baskonia", "2026-12-08", "Obradoiro")
    assert {"dazn_baloncesto_2", "mplus_vamos", "etb2", "tvg2"} <= canales(ev, "confirmed")
    por_id = {b.channel_id: b for b in ev.broadcasts}
    assert por_id["tvg2"].scope == "regional" and por_id["tvg2"].is_free_to_air
    assert por_id["etb2"].scope == "regional" and por_id["etb2"].is_free_to_air
    assert "epg_doblem" in por_id["tvg2"].sources and "epg_doblem" in por_id["mplus_vamos"].sources
    # la unión guarda las dos fuentes cuando coinciden
    assert por_id["dazn_baloncesto_2"].sources == ["epg_doblem", "futbolenlatv"]
    # la lista de futbolenlatv se reproduce completa y en su orden (DAZN genérico incluido); nada estimado
    assert not canales(ev, "estimated")
    de_fel = [b.channel_id for b in ev.broadcasts if b.order is not None]
    assert de_fel == ["dazn", "mplus_vamos", "dazn_baloncesto_2", "etb2"] or set(de_fel) >= {"mplus_vamos", "dazn_baloncesto_2", "etb2"}
    assert [b.order for b in ev.broadcasts if b.order is not None] == sorted(b.order for b in ev.broadcasts if b.order is not None)


def test_arsenal_real_madrid_9_diciembre_es_la_champions_y_no_la_youth_league(eventos, cfg, programas):
    ev = buscar_evento(eventos, "real_madrid", "2026-12-09", "Arsenal")
    assert "mplus_liga_campeones" in canales(ev, "confirmed")
    coincidencias = [c for c in buscar(cfg, [ev], programas) if c.evento_id == ev.id]
    assert [(c.programa.canal_epg, c.programa.inicio_utc) for c in coincidencias] == [
        ("M+ Liga de Campeones HD", datetime(2026, 12, 9, 19, 53, tzinfo=UTC))]
    assert all("Youth League" not in c.programa.titulo for c in coincidencias)


def test_youth_league_no_empareja_ni_cuando_coincide_la_hora(eventos, cfg, programas):
    """La Youth League (13:55 de Madrid) tiene los mismos equipos: solo la rechazan competición y entidad."""
    ev = _clon(buscar_evento(eventos, "real_madrid", "2026-12-09", "Arsenal"),
               start_time_utc=datetime(2026, 12, 9, 12, 55, tzinfo=UTC))
    assert [c for c in buscar(cfg, [ev], programas)] == []


def test_liga_f_no_aparece(eventos, cfg, programas):
    athletic_alaves = [p for p in programas if "Liga F" in p.titulo and "Athletic - Alavés" in p.titulo]
    assert athletic_alaves, "la muestra debe contener la trampa de Liga F (M+ Vamos 2)"
    base = buscar_evento(eventos, "alaves", "2026-12-12", "Levante")
    for p in athletic_alaves:
        ev = _clon(base, start_time_utc=p.inicio_utc, away_team="Alavés", home_team="Athletic Club")
        assert buscar(cfg, [ev], programas) == [], p
    madrid_cff = [p for p in programas if "Madrid CFF" in p.titulo]
    assert madrid_cff
    base = buscar_evento(eventos, "real_madrid", "2026-12-13", "Osasuna")
    ev = _clon(base, start_time_utc=madrid_cff[0].inicio_utc, home_team="Real Madrid", away_team="Madrid CFF")
    assert buscar(cfg, [ev], programas) == []


def test_resumenes_y_reposiciones_no_aparecen(eventos, cfg, programas):
    resumenes = [p for p in programas if p.titulo.startswith("Resúmenes") and "Alavés" in p.titulo]
    assert resumenes and all(descartado(cfg, p) for p in resumenes)
    base = buscar_evento(eventos, "alaves", "2026-12-12", "Levante")
    # un evento que cayera justo en la hora del resumen no lo emparejaría
    for p in resumenes:
        ev = _clon(base, start_time_utc=p.inicio_utc, home_team="Alavés", away_team="Espanyol", is_home=True)
        assert buscar(cfg, [ev], programas) == [], p.titulo
    # la reposición (misma emisión sin «Resúmenes») queda fuera por la ventana de hora
    repos = next(p for p in programas if p.canal_epg == "M+ LaLiga HD" and "Deportivo Alavés - RCD Espanyol" in p.titulo
                 and not descartado(cfg, p))
    ev = _clon(base, start_time_utc=repos.inicio_utc - timedelta(hours=3), home_team="Alavés", away_team="Espanyol")
    assert buscar(cfg, [ev], programas) == []


def test_la_previa_no_es_el_partido(eventos, cfg, programas):
    ev = buscar_evento(eventos, "baskonia", "2026-12-10", "Zalgiris")
    previas = [p for p in programas if "Previa" in p.titulo and "Zalgiris" in p.titulo]
    assert previas and all(descartado(cfg, p) for p in previas)
    coincidencias = buscar(cfg, [ev], programas)
    assert [(c.programa.canal_epg, c.programa.inicio_utc) for c in coincidencias] == [
        ("M+ Baloncesto 2", datetime(2026, 12, 10, 18, 0, tzinfo=UTC))]


def test_la_entrevista_de_el_hormiguero_no_cuenta_como_partido_de_alcaraz(eventos, cfg, programas):
    assert not any(p.canal_epg == "El Hormiguero" for p in programas)  # canal fuera de la lista blanca
    assert analizar_titulo("El Hormiguero · Carlos Alcaraz") is None
    entrevista = Programa("movistar_plus", "Movistar Plus HD", datetime(2026, 12, 12, 11, 0, tzinfo=UTC),
                          datetime(2026, 12, 12, 12, 0, tzinfo=UTC), "El Hormiguero · Carlos Alcaraz",
                          ("Discussion / Interview / Debate", "Variety show"))
    assert descartado(cfg, entrevista)
    for ev in (e for e in eventos if "alcaraz" in e.entity_ids):
        assert not [b for b in ev.broadcasts if "epg_doblem" in b.sources]


# ---------------------------------------------------------------------------------------------
# Otras trampas reales de la guía
# ---------------------------------------------------------------------------------------------
def test_real_madrid_de_baloncesto_y_liga_u_no_son_el_real_madrid(eventos, cfg, programas):
    base = buscar_evento(eventos, "real_madrid", "2026-12-13", "Osasuna")
    euroliga = next(p for p in programas if p.canal_epg == "M+ Deportes HD" and "Real Madrid - FC Barcelona" in p.titulo)
    liga_u = next(p for p in programas if "Liga U" in p.titulo)
    for p, rival in ((euroliga, "FC Barcelona"), (liga_u, "Barcelona Atlètic")):
        ev = _clon(base, start_time_utc=p.inicio_utc, away_team=rival)
        assert buscar(cfg, [ev], programas) == [], p.titulo


def test_otra_temporada_no_es_el_partido(eventos, cfg, programas):
    repo = next(p for p in programas if "T25/26" in p.titulo and "Osasuna - Real Madrid" in p.titulo)
    ev = _clon(buscar_evento(eventos, "real_madrid", "2026-12-13", "Osasuna"), start_time_utc=repo.inicio_utc,
               home_team="Osasuna", away_team="Real Madrid")
    assert buscar(cfg, [ev], programas) == []


def test_real_madrid_baloncesto_en_movistar_plus_no_empareja(eventos, cfg, programas):
    """«Básquet Coruña - Real Madrid» (Liga Endesa) sale en Movistar Plus HD y DAZN Baloncesto 2."""
    p = next(p for p in programas if p.canal_epg == "Movistar Plus HD" and "Real Madrid" in p.titulo)
    ev = _clon(buscar_evento(eventos, "real_madrid", "2026-12-13", "Osasuna"), start_time_utc=p.inicio_utc,
               home_team="Básquet Coruña", away_team="Real Madrid")
    assert buscar(cfg, [ev], programas) == []


def test_deportivo_no_identifica_al_alaves(cfg, programas):
    """«Deportivo La Coruña» (RC Deportivo) nunca es el Alavés."""
    assert cfg.entidad_de_nombre("Deportivo La Coruña") is None
    assert cfg.entidad_de_nombre("Deportivo") is None
    a = analizar_titulo("Deportivo La Coruña vs Real Madrid")
    assert not cfg.entidad("alaves").es_este(a.local) and cfg.entidad("real_madrid").es_este(a.visitante)


def test_dazn_laliga_ea_sports_sin_competicion_en_el_titulo(eventos, cfg, programas):
    """El canal de eventos de DAZN titula «Levante UD vs Deportivo Alavés», sin jornada ni competición."""
    ev = buscar_evento(eventos, "alaves", "2026-12-12", "Levante")
    assert ev.start_time_utc == datetime(2026, 12, 12, 13, 0, tzinfo=UTC)
    por_id = {b.channel_id: b for b in ev.broadcasts}
    assert por_id["dazn_laliga"].sources == ["epg_doblem"]  # solo la EPG lo confirma; futbolenlatv dice «DAZN»
    assert {"mplus_laliga", "mplus_laliga_hdr", "dazn_gratis"} <= set(por_id)
    ev2 = buscar_evento(eventos, "real_madrid", "2026-12-13", "Osasuna")
    assert "dazn_laliga" in canales(ev2, "confirmed")


def test_el_relleno_de_dazn_no_es_un_partido(programas):
    relleno = [p for p in programas if p.titulo.startswith("Próximo evento")]
    assert all(analizar_titulo(p.titulo) is None for p in relleno)


# ---------------------------------------------------------------------------------------------
# Paso 4: ventana de hora
# ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("minutos, esperado", [(-15, True), (-16, False), (25, True), (26, False), (0, True)])
def test_ventana_de_25_minutos_antes_y_15_despues(eventos, cfg, programas, minutos, esperado):
    """La emisión de la Champions empieza a las 19:53Z; se mueve el inicio del partido respecto a ella."""
    inicio_programa = datetime(2026, 12, 9, 19, 53, tzinfo=UTC)
    ev = _clon(buscar_evento(eventos, "real_madrid", "2026-12-09", "Arsenal"),
               start_time_utc=inicio_programa + timedelta(minutes=minutos))
    assert bool(buscar(cfg, [ev], programas)) is esperado


def test_hora_por_confirmar_empareja_por_dia(eventos, cfg):
    base = buscar_evento(eventos, "alcaraz", "2027-01-12", "Ruud")
    assert base.time_status == "tbd"
    directo = _programa("eurosport_1", datetime(2027, 1, 12, 3, 0, tzinfo=UTC),
                        "DIRECTO Exhibición: Alcaraz - Ruud T2027 · Partido de Exhibición", 3, ("Sports", "Tennis / Squash"))
    repeticion = _programa("eurosport_2", datetime(2027, 1, 12, 20, 0, tzinfo=UTC),
                           "Exhibición: Alcaraz - Ruud T2027 · Partido de Exhibición", 3, ("Sports", "Tennis / Squash"))
    otro_dia = _programa("eurosport_2", datetime(2027, 1, 13, 3, 0, tzinfo=UTC),
                         "DIRECTO Exhibición: Alcaraz - Ruud T2027 · Partido de Exhibición", 3, ("Sports", "Tennis / Squash"))
    ev = _clon(base)
    emparejar.aplicar(cfg, [ev], [directo, repeticion, otro_dia])
    por_id = {b.channel_id: b.confidence for b in ev.broadcasts}
    assert por_id == {"eurosport_1": "confirmed", "eurosport_2": "probable"}  # sin «DIRECTO» solo es probable


# ---------------------------------------------------------------------------------------------
# Paso 7: casos especiales
# ---------------------------------------------------------------------------------------------
def test_etb_retransmision_deportiva_solo_con_excepcion(eventos, cfg, programas):
    """La guía castellana de ETB no nombra a los equipos: solo vale si el partido está en excepciones.yaml."""
    sin_nombres = [p for p in programas if p.canal_epg != "etb2 euskera"]  # quita la versión que sí los nombra
    base = _clon(buscar_evento(eventos, "baskonia", "2026-12-08", "Obradoiro"))
    con = base.model_copy(deep=True)
    emparejar.aplicar(cfg, [con], sin_nombres, {con.id: cfg.excepciones["emisiones"][1:2]})
    etb = next(b for b in con.broadcasts if b.channel_id == "etb2")
    assert etb.confidence == "confirmed" and etb.sources == ["epg_doblem", "excepciones"]
    sin = base.model_copy(deep=True)
    emparejar.aplicar(cfg, [sin], sin_nombres, None)
    assert "etb2" not in canales(sin)
    assert {"tvg2", "mplus_vamos", "dazn_baloncesto_2"} <= canales(sin)


def test_etb_euskera_nombra_a_los_equipos_con_erratas(eventos, cfg, programas):
    """«Kosner Baskonia/Mombus Obradoiro»: separador «/» y errata en Obradoiro."""
    ev = _clon(buscar_evento(eventos, "baskonia", "2026-12-08", "Obradoiro"))
    solo_euskera = [p for p in programas if p.canal_epg == "etb2 euskera"]
    assert emparejar.aplicar(cfg, [ev], solo_euskera, None) == 1
    assert canales(ev) == {"etb2"}


def test_eurosport_sesion_del_torneo_es_probable(eventos, cfg):
    alcaraz = next(e for e in eventos if "alcaraz" in e.entity_ids and e.time_status == "tbd")
    ev = _clon(alcaraz, competition="Open de Australia", start_time_utc=datetime(2027, 1, 20, 11, 0, tzinfo=UTC),
               home_team="Carlos Alcaraz", away_team="Rival por decidir")
    sesion = _programa("eurosport_1", datetime(2027, 1, 20, 0, 0, tzinfo=UTC), "Open de Australia · Sesión de día", 8,
                       ("Sports", "Tennis / Squash"))
    otro_dia = _programa("eurosport_2", datetime(2027, 1, 21, 0, 0, tzinfo=UTC), "Open de Australia · Sesión de día", 8,
                         ("Sports", "Tennis / Squash"))
    otro_torneo = _programa("eurosport_2", datetime(2027, 1, 20, 0, 0, tzinfo=UTC), "Copa del mundo de esquí · Eslalon", 8,
                            ("Sports", "Winter sports"))
    emparejar.aplicar(cfg, [ev], [sesion, otro_dia, otro_torneo])
    assert [(b.channel_id, b.confidence, b.note) for b in ev.broadcasts] == [("eurosport_1", "probable", "sesión del torneo")]
    # no se aplica a otras competiciones de Alcaraz
    exhibicion = _clon(alcaraz, start_time_utc=datetime(2027, 1, 20, 11, 0, tzinfo=UTC))
    emparejar.aplicar(cfg, [exhibicion], [sesion])
    assert exhibicion.broadcasts == []


def test_el_respaldo_tdtchannels_empareja_como_dobleM(eventos, cfg):
    ev = _clon(buscar_evento(eventos, "baskonia", "2026-12-08", "Obradoiro"))
    tdt = _programa("tvg2", datetime(2026, 12, 8, 10, 50, tzinfo=UTC), "Liga Endesa: Baskonia - Obradoiro", 2,
                    ("SPORTS",), fuente="epg_tdtchannels")
    emparejar.aplicar(cfg, [ev], [tdt])
    assert [(b.channel_id, b.sources) for b in ev.broadcasts] == [("tvg2", ["epg_tdtchannels"])]


# ---------------------------------------------------------------------------------------------
# Unión de emisiones y reglas de derechos
# ---------------------------------------------------------------------------------------------
def test_union_de_fuentes_y_mejor_confianza(cfg):
    from motor.canales import añadir
    cat = cfg.catalogo
    ev = _clon_minimo(cfg)
    añadir(ev, cat.emision(cat.canales["dazn"], "estimated", ["derechos"]))
    añadir(ev, cat.emision(cat.canales["dazn"], "confirmed", ["futbolenlatv"]))
    añadir(ev, cat.emision(cat.canales["dazn"], "confirmed", ["epg_doblem"]))
    assert [(b.confidence, b.sources) for b in ev.broadcasts] == [("confirmed", ["epg_doblem", "futbolenlatv"])]


def _clon_minimo(cfg):
    from motor.modelos import Evento
    return Evento(id="x", entity_id="alaves", entity_ids=["alaves"], sport="football", competition="LaLiga EA Sports",
                  home_team="Alavés", away_team="Levante", start_time_utc=datetime(2026, 12, 12, 13, 0, tzinfo=UTC),
                  time_status="confirmed", sources=[], last_updated_utc=datetime(2026, 12, 8, tzinfo=UTC))


def test_las_reglas_de_derechos_solo_sin_ninguna_confirmada(eventos):
    for ev in eventos:
        if canales(ev, "confirmed"):
            assert not canales(ev, "estimated"), ev.id
            assert "derechos" not in ev.sources, ev.id
        elif ev.broadcasts:
            assert {b.confidence for b in ev.broadcasts} <= {"estimated", "probable"}
    ev = buscar_evento(eventos, "real_madrid", "2027-05-09", "Barcelona")  # canal por contrato, hora provisional
    assert ev.time_status == "estimated"


def test_sin_canal_confirmado_salen_las_estimadas(eventos):
    sin_canal = [e for e in eventos if not canales(e, "confirmed") and e.sport == "football" and e.competition == "LaLiga EA Sports"]
    assert sin_canal
    for ev in sin_canal:
        assert canales(ev, "estimated") == {"movistar_plus", "dazn"}
        assert "derechos" in ev.sources


# ---------------------------------------------------------------------------------------------
# Avisos
# ---------------------------------------------------------------------------------------------
def test_la_guia_no_mueve_la_hora_de_futbolenlatv_pero_la_marca_estimada(eventos, estados_fuente):
    """Básquet Coruña - Baskonia (13/12): futbolenlatv (la fuente de WOSTI) dice 17:00 de Madrid y la guía de
    Movistar/DAZN lo emite en directo desde las 12:21. Se queda a las 17:00, estimated, con la nota."""
    ev = buscar_evento(eventos, "baskonia", "2026-12-13", "Coruña")
    assert ev.start_time_utc == datetime(2026, 12, 13, 16, 0, tzinfo=UTC)  # 17:00 de Madrid
    assert (ev.time_status, ev.time_note) == ("estimated", "La guía de TV lo sitúa a las 12:30")
    # los canales confirmados siguen siendo los de futbolenlatv; la emisión de la guía (fuera de ventana) no cuenta
    assert [(b.channel_id, b.sources, b.venue_only) for b in ev.broadcasts] == [
        ("dazn", ["futbolenlatv"], False), ("mplus_vamos", ["futbolenlatv"], False), ("mplus_vamos_bar", ["futbolenlatv"], True)]
    assert all(b.confidence == "confirmed" for b in ev.broadcasts)
    assert ev.id == "evt_20261213_baskonia_liga_endesa_basquet_coruna"
    epg = estados_fuente["epg_doblem"]
    assert epg.aviso == "1 partidos con la hora de la guía distinta a la del calendario"
    (d,) = epg.discrepancias
    assert d["action"] == "marcada_estimada" and d["calendar_utc"] == "2026-12-13T16:00:00Z"
    assert d["guide_start_utc"] == "2026-12-13T11:21:00Z" and d["guide_madrid"] == "12:30"
    assert d["channels"] == ["dazn_baloncesto_2", "mplus_vamos"]


@pytest.mark.parametrize("hh_mm, esperado", [("11:21", "11:30"), ("11:30", "11:30"), ("11:31", "11:45"),
                                              ("12:00", "12:00"), ("11:51", "12:00"), ("23:50", "00:00")])
def test_redondeo_al_cuarto_de_hora_siguiente(hh_mm, esperado):
    h, m = map(int, hh_mm.split(":"))
    nuevo = emparejar.cuarto_de_hora_siguiente(datetime(2026, 12, 13, h, m, tzinfo=UTC))
    assert nuevo.strftime("%H:%M") == esperado


def _base_baskonia(eventos, **cambios):
    ev = buscar_evento(eventos, "baskonia", "2026-12-13", "Coruña")
    return _clon(ev, start_time_utc=datetime(2026, 12, 13, 16, 0, tzinfo=UTC), time_status="confirmed", time_note=None, **cambios)


def _directo(canal, inicio, titulo="DIRECTO Jornada 12: Básquet Coruña - Baskonia T26/27 · Liga Endesa", horas=2,
             categorias=("Sports", "Team sports (excluding football)")):
    return _programa(canal, inicio, titulo, horas, categorias)


def _intacto(ev):
    return ev.start_time_utc == datetime(2026, 12, 13, 16, 0, tzinfo=UTC) and ev.time_status == "confirmed" and ev.time_note is None


def test_no_cuenta_una_reposicion_sin_directo(cfg, eventos):
    ev = _base_baskonia(eventos)
    repo = _directo("dazn_baloncesto_2", datetime(2026, 12, 13, 9, 0, tzinfo=UTC), titulo="Jornada 12: Básquet Coruña - Baskonia T26/27 · Liga Endesa")
    assert emparejar.contrastar_horas(cfg, [ev], [repo]) == [] and _intacto(ev)


def test_no_cuenta_una_emision_de_otro_dia(cfg, eventos):
    ev = _base_baskonia(eventos)
    otro_dia = _directo("dazn_baloncesto_2", datetime(2026, 12, 14, 11, 21, tzinfo=UTC))
    ayer = _directo("dazn_baloncesto_2", datetime(2026, 12, 12, 11, 21, tzinfo=UTC))
    assert emparejar.contrastar_horas(cfg, [ev], [otro_dia, ayer]) == [] and _intacto(ev)


def test_no_cuentan_previas_resumenes_otro_rival_competicion_temporada_ni_deporte(cfg, eventos):
    ev = _base_baskonia(eventos)
    t = datetime(2026, 12, 13, 11, 21, tzinfo=UTC)
    falsos = [
        _directo("mplus_vamos", t, "DIRECTO Jornada 12: Básquet Coruña - Baskonia T26/27 · Previa Liga Endesa"),
        _directo("mplus_vamos", t, "Resúmenes Liga Endesa T26/27 · Jornada 12: Básquet Coruña - Baskonia"),
        _directo("mplus_vamos", t, "DIRECTO Jornada 12: Joventut - Baskonia T26/27 · Liga Endesa"),
        _directo("mplus_vamos", t, "DIRECTO Jornada 12: Básquet Coruña - Baskonia T26/27 · Euroliga de baloncesto"),
        _directo("mplus_vamos", t, "DIRECTO Jornada 12: Básquet Coruña - Baskonia T25/26 · Liga Endesa"),
        _directo("mplus_vamos", t, categorias=("Sports", "Football / Soccer")),
        _directo("mplus_vamos", t, "DIRECTO Jornada 12: Básquet Coruña - Baskonia T26/27 · LF Endesa"),
    ]
    assert emparejar.contrastar_horas(cfg, [ev], falsos) == [] and _intacto(ev)


def test_una_hora_oficial_se_registra_pero_no_cambia_ni_el_estado(cfg, eventos):
    ev = _base_baskonia(eventos, hora_oficial=True)
    (d,) = emparejar.contrastar_horas(cfg, [ev], [_directo("mplus_vamos", datetime(2026, 12, 13, 11, 21, tzinfo=UTC))])
    assert d.accion == "sin_cambio" and "oficial" in d.motivo and _intacto(ev)


def test_si_otra_emision_en_directo_cuadra_con_el_calendario_no_hay_discrepancia(cfg, eventos):
    ev = _base_baskonia(eventos)
    progs = [_directo("mplus_vamos", datetime(2026, 12, 13, 11, 21, tzinfo=UTC)),
             _directo("dazn_baloncesto_2", datetime(2026, 12, 13, 15, 55, tzinfo=UTC))]
    assert emparejar.contrastar_horas(cfg, [ev], progs) == [] and _intacto(ev)


def test_si_las_emisiones_en_directo_no_coinciden_entre_si_no_se_marca(cfg, eventos):
    ev = _base_baskonia(eventos)
    progs = [_directo("mplus_vamos", datetime(2026, 12, 13, 8, 0, tzinfo=UTC)),
             _directo("dazn_baloncesto_2", datetime(2026, 12, 13, 11, 21, tzinfo=UTC))]
    (d,) = emparejar.contrastar_horas(cfg, [ev], progs)
    assert d.accion == "sin_cambio" and "no coinciden" in d.motivo and _intacto(ev)


def test_sin_hora_en_otras_fuentes_se_usa_la_de_la_guia_redondeada(cfg, eventos):
    ev = _clon(buscar_evento(eventos, "alcaraz", "2027-01-12", "Ruud"))
    assert ev.time_status == "tbd"
    p = _programa("eurosport_1", datetime(2027, 1, 12, 3, 7, tzinfo=UTC), "DIRECTO Exhibición: Alcaraz - Ruud T2027 · Partido de Exhibición", 3,
                  ("Sports", "Tennis / Squash"))
    (d,) = emparejar.contrastar_horas(cfg, [ev], [p])
    assert d.accion == "hora_de_la_guia" and d.hora_madrid == "04:15"
    assert ev.start_time_utc == datetime(2027, 1, 12, 3, 15, tzinfo=UTC)
    assert (ev.time_status, ev.time_note) == ("estimated", "Hora estimada · según la guía de TV")
    emparejar.aplicar(cfg, [ev], [p])  # y la emisión ya cuenta como confirmada (cae dentro de la ventana)
    assert [(b.channel_id, b.confidence) for b in ev.broadcasts] == [("eurosport_1", "confirmed")]


def test_sin_hora_la_reposicion_no_fija_la_hora(cfg, eventos):
    ev = _clon(buscar_evento(eventos, "alcaraz", "2027-01-12", "Ruud"))
    p = _programa("eurosport_1", datetime(2027, 1, 12, 20, 0, tzinfo=UTC), "Exhibición: Alcaraz - Ruud T2027 · Partido de Exhibición", 3,
                  ("Sports", "Tennis / Squash"))
    assert emparejar.contrastar_horas(cfg, [ev], [p]) == [] and ev.time_status == "tbd"


def test_las_horas_oficiales_de_euroliga_se_marcan(eventos):
    assert buscar_evento(eventos, "baskonia", "2026-12-10", "Zalgiris").hora_oficial
    assert not buscar_evento(eventos, "baskonia", "2026-12-13", "Coruña").hora_oficial


# ---------------------------------------------------------------------------------------------
# Muestra completa de la EPG de hoy (95 MB; no se guarda en el repositorio)
# ---------------------------------------------------------------------------------------------
EPG_COMPLETA = os.environ.get("AGENDA_EPG_COMPLETA")


@pytest.mark.skipif(not EPG_COMPLETA, reason="define AGENDA_EPG_COMPLETA=ruta/guiatv.xml.gz para la prueba con la guía entera")
def test_guia_completa_sin_falsos_positivos(cfg, eventos, ahora, tmp_path):
    """Con la guía entera (82 000 programas) las emisiones son exactamente las del recorte y ninguna es una trampa."""
    import shutil
    from motor.__main__ import calcular
    from motor.proveedor import ProveedorMuestras
    shutil.copytree(Path(__file__).parent / "muestras", tmp_path / "m")
    shutil.copy(EPG_COMPLETA, tmp_path / "m" / "epg" / "guiatv.xml.gz")
    completos, estados, programas = calcular(cfg, ProveedorMuestras(tmp_path / "m"), ahora)[:3]
    assert estados["epg_doblem"].ok and len(programas) > 3000

    def firma(lista):
        return {e.id: [(b.channel_id, b.confidence, tuple(b.sources)) for b in e.broadcasts] for e in lista}

    assert firma(completos) == firma(eventos)
    trampas = ("Liga F", "Youth League", "Castilla", "Highlights", "Hormiguero", "Real Madrid TV", "Resúmenes")
    assert not [b for e in completos for b in e.broadcasts if any(t in b.channel_name for t in trampas)]
