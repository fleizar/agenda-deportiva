"""Excepciones escritas a mano: ETB del Baskonia, correcciones de hora y partidos manuales."""
import dataclasses
import gzip
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

from motor import excepciones
from motor.__main__ import calcular
from motor.proveedor import ProveedorMuestras
from motor.tests.conftest import buscar_evento, canales

UTC = timezone.utc
MUESTRAS = Path(__file__).parent / "muestras"


def test_los_cinco_partidos_de_etb_estan_en_el_fichero(cfg):
    filas = cfg.excepciones["emisiones"]
    assert [(str(f["fecha"]), f["hora"], f["entidad"]) for f in filas] == [
        ("2026-11-22", "12:00", "baskonia"), ("2026-12-08", "12:00", "baskonia"), ("2026-12-27", "12:00", "baskonia"),
        ("2027-03-28", "12:00", "baskonia"), ("2027-04-18", "12:00", "baskonia")]
    assert all(f["canales"] == ["etb2"] and f["retransmision_en"] == ["etb1", "etb2"] for f in filas)
    assert cfg.excepciones["correcciones"] == [] and cfg.excepciones["partidos_manuales"] == []


def test_las_excepciones_apuntan_a_canales_que_existen(cfg):
    for fila in cfg.excepciones["emisiones"]:
        assert set(fila["canales"]) | set(fila["retransmision_en"]) <= set(cfg.catalogo.canales)


def test_cada_partido_de_etb_se_localiza_en_el_calendario(cfg, eventos):
    """22/11 ya se ha jugado y no está en las fuentes; los otros cuatro sí."""
    asignadas = excepciones.asignar(cfg, eventos)
    fechas = {str(f["fecha"]) for filas in asignadas.values() for f in filas}
    assert fechas == {"2026-12-08", "2026-12-27", "2027-03-28", "2027-04-18"}


def test_los_partidos_futuros_de_etb_salen_en_etb2_con_la_fuente_excepciones(eventos):
    for dia, rival in (("2026-12-27", "Breogán"), ("2027-03-28", "Zaragoza"), ("2027-04-18", "Girona")):
        ev = buscar_evento(eventos, "baskonia", dia, rival)
        etb2 = next(b for b in ev.broadcasts if b.channel_id == "etb2")
        assert etb2.confidence == "confirmed" and "excepciones" in etb2.sources
        assert etb2.scope == "regional" and etb2.is_free_to_air
        assert "excepciones" in ev.sources


def test_etb_del_8_de_diciembre_une_futbolenlatv_excepciones_y_guia(eventos):
    ev = buscar_evento(eventos, "baskonia", "2026-12-08", "Obradoiro")
    etb2 = next(b for b in ev.broadcasts if b.channel_id == "etb2")
    assert etb2.sources == ["epg_doblem", "excepciones", "futbolenlatv"]


def test_si_la_guia_confirma_otro_canal_de_etb_no_se_inventa_etb2(cfg, eventos, programas):
    """La guía pone la retransmisión en ETB1: manda la guía y no se declara también ETB2."""
    from datetime import timedelta
    from motor import emparejar
    from motor.fuentes.epg_doblem import Programa
    base = buscar_evento(eventos, "baskonia", "2027-03-28", "Zaragoza")
    ev = base.model_copy(deep=True)
    ev.broadcasts = []
    etb1 = Programa("etb1", "etb1", ev.start_time_utc, ev.start_time_utc + timedelta(hours=2),
                    "DIRECTO · Retransmisión deportiva", ("Sports",))
    asignadas = excepciones.asignar(cfg, [ev])
    emparejar.aplicar(cfg, [ev], [etb1], asignadas)
    excepciones.aplicar_emisiones(cfg, [ev], asignadas)
    assert canales(ev) == {"etb1"}


def test_correccion_de_hora(cfg, eventos):
    ev = buscar_evento(eventos, "alaves", "2026-12-12", "Levante").model_copy(deep=True)
    cfg2 = dataclasses.replace(cfg, excepciones={**cfg.excepciones, "correcciones": [
        {"entidad": "alaves", "fecha": "2026-12-12", "rival": "Levante", "hora": "16:15", "motivo": "prueba"}]})
    assert excepciones.aplicar_correcciones(cfg2, [ev]) == 1
    assert ev.start_time_utc == datetime(2026, 12, 12, 15, 15, tzinfo=UTC)
    assert ev.time_status == "confirmed" and "excepciones" in ev.sources and ev.hora_oficial


def test_correccion_sin_partido_no_hace_nada(cfg, eventos):
    cfg2 = dataclasses.replace(cfg, excepciones={**cfg.excepciones, "correcciones": [
        {"entidad": "alaves", "fecha": "2026-12-13", "rival": "Levante", "hora": "16:15"}]})
    assert excepciones.aplicar_correcciones(cfg2, [e.model_copy(deep=True) for e in eventos]) == 0


def test_partido_manual_entra_en_el_calendario_con_sus_canales(cfg, proveedor, ahora, tmp_path):
    manual = {"entidad": "alcaraz", "fecha": "2027-01-10", "hora": "11:00", "competicion": "Partido de Exhibición",
              "local": "Carlos Alcaraz", "visitante": "Rival de prueba", "sede": "Melbourne (Australia)", "canales": ["hbo_max"]}
    cfg2 = dataclasses.replace(cfg, excepciones={**cfg.excepciones, "partidos_manuales": [manual]})
    eventos, _, _ = calcular(cfg2, proveedor, ahora)
    ev = buscar_evento(eventos, "alcaraz", "2027-01-10", "Rival de prueba")
    assert ev.start_time_utc == datetime(2027, 1, 10, 10, 0, tzinfo=UTC)  # 11:00 de Madrid (invierno, UTC+1)
    assert (ev.time_status, ev.venue, ev.sources) == ("confirmed", "Melbourne (Australia)", ["excepciones"])
    assert [(b.channel_id, b.confidence, b.sources) for b in ev.broadcasts] == [("hbo_max", "confirmed", ["excepciones"])]


def test_partido_manual_sin_hora_queda_por_confirmar(cfg, proveedor, ahora):
    manual = {"entidad": "alcaraz", "fecha": "2027-01-10", "hora": None, "competicion": "Partido de Exhibición",
              "local": "Rival de prueba", "visitante": "Carlos Alcaraz"}
    cfg2 = dataclasses.replace(cfg, excepciones={**cfg.excepciones, "partidos_manuales": [manual]})
    eventos, _, _ = calcular(cfg2, proveedor, ahora)
    ev = buscar_evento(eventos, "alcaraz", "2027-01-10", "Rival de prueba")
    assert ev.time_status == "tbd" and ev.time_note == "Hora por confirmar" and ev.broadcasts == []


def test_una_excepcion_manual_gana_a_la_hora_de_otra_fuente(cfg, proveedor, ahora):
    """Un partido manual que coincide con uno de futbolenlatv se funde con él y la hora de la excepción manda."""
    manual = {"entidad": "alcaraz", "fecha": "2027-01-12", "hora": "09:30", "competicion": "Partido de Exhibición",
              "local": "Carlos Alcaraz", "visitante": "C. Ruud"}
    cfg2 = dataclasses.replace(cfg, excepciones={**cfg.excepciones, "partidos_manuales": [manual]})
    eventos, _, _ = calcular(cfg2, proveedor, ahora)
    ev = buscar_evento(eventos, "alcaraz", "2027-01-12", "Ruud")
    assert ev.start_time_utc == datetime(2027, 1, 12, 8, 30, tzinfo=UTC) and ev.time_status == "confirmed"
    assert sum(1 for e in eventos if "alcaraz" in e.entity_ids and "Ruud" in e.away_team) == 1


def test_fallo_de_dobleM_activa_el_respaldo_tdtchannels_solo_para_canales_en_abierto(cfg, ahora, tmp_path):
    """dobleM roto: se usa tdtchannels (fragmento sintético) y el motor sigue produciendo la agenda."""
    shutil.copytree(MUESTRAS, tmp_path / "m")
    (tmp_path / "m" / "epg" / "guiatv.xml.gz").write_bytes(gzip.compress(b"<tv>roto"))
    datos = ('<tv generator-info-name="tdtchannels"><channel id="TVG2.TV"/><channel id="ETB2.TV"/>'
             '<programme start="20261208115000 +0100" stop="20261208140300 +0100" channel="TVG2.TV">'
             '<title lang="es">Liga Endesa: Baskonia - Obradoiro</title><category>SPORTS</category></programme></tv>')
    (tmp_path / "m" / "epg" / "tdtchannels.xml.gz").write_bytes(gzip.compress(datos.encode()))
    eventos, estados, _ = calcular(cfg, ProveedorMuestras(tmp_path / "m"), ahora)
    assert not estados["epg_doblem"].ok and estados["epg_tdtchannels"].ok
    ev = buscar_evento(eventos, "baskonia", "2026-12-08", "Obradoiro")
    tvg2 = next(b for b in ev.broadcasts if b.channel_id == "tvg2")
    assert tvg2.sources == ["epg_tdtchannels"]
    # futbolenlatv y excepciones siguen funcionando sin guía
    assert {"mplus_vamos", "dazn_baloncesto_2", "etb2"} <= canales(ev, "confirmed")


def test_si_dobleM_funciona_no_se_toca_tdtchannels(cfg, resultado):
    assert "epg_tdtchannels" not in resultado[1]
