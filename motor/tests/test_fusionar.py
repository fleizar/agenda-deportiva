from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

from motor.fusionar import Grupo, agrupar, fusionar, resolver_hora
from motor.modelos import Partido


def _p(**kw) -> Partido:
    base = dict(fuente="espn", entidad="alaves", deporte="football", competicion_clave="laliga",
                competicion="LaLiga EA Sports", local="Levante", visitante="Alavés", rival="Levante",
                es_local=False, inicio_utc=datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc),
                fecha_local=date(2026, 12, 12), hora_oficial=True)
    base.update(kw)
    return Partido(**base)


def test_agrupar_misma_entidad_fecha_y_rival(cfg, partidos):
    todos = partidos["espn"] + partidos["futbolenlatv"] + partidos["euroliga"]
    grupos = agrupar(cfg, todos)
    # Todo el fútbol y la Euroliga de las muestras se empareja entre fuentes
    for g in grupos:
        if g.base.entidad in ("real_madrid", "alaves") and g.base.fecha_local <= date(2027, 5, 30):
            assert {p.fuente for p in g.partidos} == {"espn", "futbolenlatv"}, g.base
    euro = [g for g in grupos if g.base.competicion_clave == "euroliga"]
    assert len(euro) == 38 and all({p.fuente for p in g.partidos} >= {"euroliga"} for g in euro)
    assert sum(1 for g in euro if len(g.partidos) == 2) == 23  # los 23 pendientes salen también en futbolenlatv


def test_horas_de_futbolenlatv_y_euroliga_en_las_muestras(cfg, partidos, ahora):
    # En las muestras discrepa un solo partido (Hapoel - Baskonia, 10/02/2027: 19:00 en la guía frente a
    # 19:45 en Euroliga, sin canal asignado). Gana la fuente oficial, que además está confirmada.
    distintos = []
    for g in agrupar(cfg, partidos["euroliga"] + partidos["futbolenlatv"]):
        if len(g.partidos) == 2 and g.partidos[0].inicio_utc != g.partidos[1].inicio_utc:
            distintos.append(g)
            assert not any(p.canal_real for p in g.partidos)
            inicio, estado, _ = resolver_hora(cfg, g, ahora)
            eu = next(p for p in g.partidos if p.fuente == "euroliga")
            assert estado == "confirmed" and inicio == eu.inicio_utc
    assert len(distintos) == 1


def test_dos_partidos_del_mismo_rival_fuera_de_ventana_no_se_funden(cfg):
    a = _p(rival="Levante")
    b = _p(rival="Levante", inicio_utc=a.inicio_utc + timedelta(days=60), fuente="futbolenlatv")
    assert len(agrupar(cfg, [a, b])) == 2


def test_competiciones_distintas_no_se_funden(cfg):
    a = _p()
    b = _p(fuente="futbolenlatv", competicion_clave="copa_rey", competicion="Copa del Rey")
    assert len(agrupar(cfg, [a, b])) == 2


def test_rival_con_otro_nombre_se_funde_si_es_el_unico(cfg):
    a = _p(rival="Atlético Madrid")
    b = _p(fuente="futbolenlatv", rival="At. Madrid")
    assert len(agrupar(cfg, [a, b])) == 1


def test_rival_distinto_en_la_ventana_no_se_funde_con_varios_candidatos(cfg):
    a1, a2 = _p(rival="Osasuna"), _p(rival="Real Betis", inicio_utc=_p().inicio_utc + timedelta(hours=20))
    b = _p(fuente="futbolenlatv", rival="Real Betis", inicio_utc=a2.inicio_utc)
    grupos = agrupar(cfg, [a1, a2, b])
    assert sorted(len(g.partidos) for g in grupos) == [1, 2]


# ---- Regla de la hora ---------------------------------------------------------------------
def _hora(cfg, ahora, *partidos):
    return resolver_hora(cfg, Grupo(list(partidos)), ahora)


def test_espn_con_hora_oficial_es_confirmada(cfg, ahora):
    inicio, estado, nota = _hora(cfg, ahora, _p(hora_oficial=True), _p(fuente="futbolenlatv", canal_real=False, hora_oficial=False))
    assert estado == "confirmed" and nota is None
    assert inicio == datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc)


def test_espn_provisional_y_futbolenlatv_sin_canal_es_estimada(cfg, ahora):
    espn = _p(hora_oficial=False, inicio_utc=datetime(2027, 1, 10, 20, 0, tzinfo=timezone.utc))
    fel = _p(fuente="futbolenlatv", hora_oficial=False, canal_real=False, inicio_utc=datetime(2027, 1, 10, 16, 0, tzinfo=timezone.utc))
    inicio, estado, nota = _hora(cfg, ahora, espn, fel)
    assert estado == "estimated" and nota == "Hora estimada"
    assert inicio == espn.inicio_utc


def test_espn_provisional_pero_futbolenlatv_con_canal_real_gana_futbolenlatv(cfg, ahora):
    espn = _p(hora_oficial=False, inicio_utc=datetime(2026, 12, 20, 20, 0, tzinfo=timezone.utc))
    fel = _p(fuente="futbolenlatv", hora_oficial=False, canal_real=True, inicio_utc=datetime(2026, 12, 20, 17, 30, tzinfo=timezone.utc))
    inicio, estado, nota = _hora(cfg, ahora, espn, fel)
    assert estado == "confirmed" and nota is None and inicio == fel.inicio_utc


def test_canal_real_lejano_no_confirma_la_hora(cfg, ahora):
    # El clásico del 9/5/2027 tiene canal por contrato pero hora provisional: más allá del horizonte
    espn = _p(hora_oficial=False, inicio_utc=datetime(2027, 5, 9, 18, 0, tzinfo=timezone.utc))
    fel = _p(fuente="futbolenlatv", hora_oficial=False, canal_real=True, inicio_utc=datetime(2027, 5, 9, 15, 0, tzinfo=timezone.utc))
    inicio, estado, nota = _hora(cfg, ahora, espn, fel)
    assert estado == "estimated" and inicio == espn.inicio_utc


def test_pd_nunca_pisa_una_hora_real(cfg, ahora):
    fel = _p(fuente="futbolenlatv", hora_oficial=False, hora_pd=True, canal_real=True,
             inicio_utc=datetime(2026, 12, 13, 11, 0, tzinfo=timezone.utc))
    espn = _p(hora_oficial=True, inicio_utc=datetime(2026, 12, 13, 20, 0, tzinfo=timezone.utc))
    inicio, estado, _ = _hora(cfg, ahora, espn, fel)
    assert estado == "confirmed" and inicio == espn.inicio_utc


def test_solo_futbolenlatv_pd_es_tbd(cfg, ahora):
    fel = _p(fuente="futbolenlatv", deporte="tennis", hora_oficial=False, hora_pd=True,
             inicio_utc=datetime(2026, 12, 28, 11, 0, tzinfo=timezone.utc))
    _, estado, nota = _hora(cfg, ahora, fel)
    assert estado == "tbd" and nota == "Hora por confirmar"


def test_solo_futbolenlatv_baloncesto_cercano_confirmada_y_lejano_estimada(cfg, ahora):
    cerca = _p(fuente="futbolenlatv", deporte="basketball", hora_oficial=False, canal_real=True,
               inicio_utc=ahora + timedelta(days=5))
    lejos = replace(cerca, inicio_utc=ahora + timedelta(days=90))
    assert _hora(cfg, ahora, cerca)[1] == "confirmed"
    assert _hora(cfg, ahora, lejos)[1] == "estimated"


def test_solo_futbolenlatv_futbol_sin_canal_es_estimada(cfg, ahora):
    fel = _p(fuente="futbolenlatv", hora_oficial=False, canal_real=False, inicio_utc=ahora + timedelta(days=5))
    assert _hora(cfg, ahora, fel)[1] == "estimated"


def test_euroliga_con_hora_confirmada(cfg, ahora):
    eu = _p(fuente="euroliga", entidad="baskonia", deporte="basketball", competicion_clave="euroliga",
            hora_oficial=True, inicio_utc=ahora + timedelta(days=40))
    fel = _p(fuente="futbolenlatv", entidad="baskonia", deporte="basketball", competicion_clave="euroliga",
             hora_oficial=False, canal_real=False, inicio_utc=eu.inicio_utc)
    assert _hora(cfg, ahora, eu, fel)[1:] == ("confirmed", None)


# ---- Eventos ------------------------------------------------------------------------------
def _eventos(cfg, partidos, ahora):
    return fusionar(cfg, partidos["espn"] + partidos["futbolenlatv"] + partidos["euroliga"], ahora)


def test_levante_alaves_es_13z_confirmado(cfg, partidos, ahora):
    ev = next(e for e in _eventos(cfg, partidos, ahora) if e.id == "evt_20261212_alaves_laliga_levante")
    assert ev.start_time_utc == datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc)
    assert ev.time_status == "confirmed" and ev.time_note is None
    assert (ev.home_team, ev.away_team, ev.is_home) == ("Levante", "Alavés", False)
    assert ev.venue and ev.sources == ["espn", "futbolenlatv"]  # con canales de futbolenlatv no hacen falta las reglas de derechos


def test_hora_provisional_sale_estimada(cfg, partidos, ahora):
    ev = next(e for e in _eventos(cfg, partidos, ahora) if e.entity_id == "real_madrid" and e.start_time_utc.month == 1 and e.start_time_utc.day == 10)
    assert ev.time_status == "estimated" and ev.time_note == "Hora estimada"


def test_cambio_de_hora_28_marzo_2027_en_eventos(cfg, partidos, ahora):
    eventos = {e.id: e for e in _eventos(cfg, partidos, ahora)}
    antes = eventos["evt_20270325_baskonia_euroliga_anadolu_efes_istanbul"]
    verano = eventos["evt_20270402_baskonia_euroliga_fc_bayern_basketball"]
    acb = eventos["evt_20270328_baskonia_liga_endesa_casademont_zaragoza"]
    assert antes.start_time_utc == datetime(2027, 3, 25, 17, 30, tzinfo=timezone.utc)
    assert acb.start_time_utc == datetime(2027, 3, 28, 10, 0, tzinfo=timezone.utc)
    assert verano.start_time_utc == datetime(2027, 4, 2, 18, 30, tzinfo=timezone.utc)
    assert acb.time_status == "estimated"  # solo futbolenlatv y a más de 35 días


def test_real_madrid_alaves_es_un_solo_evento_para_las_dos_entidades(cfg, partidos):
    ahora = datetime(2027, 5, 1, 12, 0, tzinfo=timezone.utc)
    ev = [e for e in fusionar(cfg, partidos["espn"] + partidos["futbolenlatv"] + partidos["euroliga"], ahora)
          if {e.home_team, e.away_team} == {"Real Madrid", "Alavés"}]
    assert len(ev) == 1
    assert ev[0].entity_ids == ["real_madrid", "alaves"] and ev[0].entity_id == "real_madrid"
    assert ev[0].start_time_utc.date().isoformat() == "2027-05-23"


def test_deportivo_es_un_rival_y_no_el_alaves(cfg, partidos):
    ahora = datetime(2027, 5, 1, 12, 0, tzinfo=timezone.utc)
    ev = [e for e in fusionar(cfg, partidos["espn"] + partidos["futbolenlatv"], ahora) if "RC Deportivo" in (e.home_team, e.away_team)]
    assert len(ev) == 3 or len(ev) == 2  # Alavés 16/05 (RC Deportivo - Alavés) y Real Madrid 30/05 (+ 20/12 si estuviera en ventana)
    for e in ev:
        assert "Deportivo" not in (e.home_team if e.home_team != "RC Deportivo" else "")
    alaves_dep = next(e for e in ev if e.entity_ids == ["alaves"])
    assert (alaves_dep.home_team, alaves_dep.away_team) == ("RC Deportivo", "Alavés")


def test_ids_unicos_y_estables(cfg, partidos, ahora):
    a = [e.id for e in _eventos(cfg, partidos, ahora)]
    b = [e.id for e in _eventos(cfg, partidos, ahora + timedelta(hours=3))]
    assert len(a) == len(set(a))
    assert a == b


def test_alcaraz_tenis(cfg, partidos, ahora):
    ev = [e for e in _eventos(cfg, partidos, ahora) if e.entity_id == "alcaraz"]
    assert len(ev) == 4 and all(e.time_status == "tbd" and e.is_home is None for e in ev)
    assert ev[0].competition == "Partido de Exhibición" and ev[0].stage == "Sao Paulo (Brasil)"
    assert ev[1].home_team == "Carlos Alcaraz" and ev[1].away_team == "Rival por decidir"
