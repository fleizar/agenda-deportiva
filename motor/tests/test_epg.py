"""Lectura en flujo de la EPG XMLTV (dobleM y tdtchannels)."""
import gzip
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from motor.fuentes import epg_doblem
from motor.fuentes.epg_doblem import Programa, leer_xmltv
from motor.proveedor import ProveedorMuestras

UTC = timezone.utc


def _xml(*programas: str, canales=("etb2",), generador="dobleM 08/12/2026 16:47") -> bytes:
    cs = "".join(f'<channel id="{c}"><display-name>{c}</display-name></channel>' for c in canales)
    return f'<?xml version="1.0"?><tv generator-info-name="{generador}">{cs}{"".join(programas)}</tv>'.encode()


def _prog(canal, inicio, fin, titulo, cat="Sports"):
    return (f'<programme start="{inicio}" stop="{fin}" channel="{canal}">'
            f'<title lang="en">{titulo}</title><category>{cat}</category></programme>')


def _ids(cfg):
    return cfg.catalogo.ids_doblem()


def test_respeta_el_desfase_horario_de_cada_programa(cfg):
    datos = _xml(_prog("etb2", "20261208120000 +0100", "20261208140000 +0100", "A"),
                 _prog("etb2", "20261208120000 +0200", "20261208140000 +0200", "B"),
                 _prog("etb2", "20261208120000 +0000", "20261208140000 +0000", "C"))
    progs, _, _ = leer_xmltv(io.BytesIO(datos), _ids(cfg), datetime(2026, 12, 8, tzinfo=UTC), datetime(2026, 12, 9, tzinfo=UTC))
    assert {p.titulo: p.inicio_utc.hour for p in progs} == {"A": 11, "B": 10, "C": 12}
    assert all(p.inicio_utc.tzinfo is not None for p in progs)


def test_solo_conserva_canales_de_la_lista_blanca_y_la_ventana(cfg):
    datos = _xml(_prog("etb2", "20261208120000 +0100", "20261208140000 +0100", "dentro"),
                 _prog("etb2", "20261230120000 +0100", "20261230140000 +0100", "demasiado lejos"),
                 _prog("etb2", "20261101120000 +0100", "20261101140000 +0100", "pasado"),
                 _prog("canal-extranjero", "20261208120000 +0100", "20261208140000 +0100", "fuera de la lista"),
                 canales=("etb2", "canal-extranjero"))
    progs, _, stats = leer_xmltv(io.BytesIO(datos), _ids(cfg), datetime(2026, 12, 8, tzinfo=UTC), datetime(2026, 12, 16, tzinfo=UTC))
    assert [p.titulo for p in progs] == ["dentro"]
    assert stats["programas"] == 4 and stats["canales"] == 2


def test_prefiere_el_titulo_limpio_en_ingles_y_quita_marcas_de_color(cfg):
    datos = _xml('<programme start="20261208120000 +0100" stop="20261208140000 +0100" channel="etb2">'
                 '<title lang="es">DIRECTO Jornada 11: A - B [COLOR tomato]T26/27[/COLOR]</title>'
                 '<title lang="en">DIRECTO Jornada 11: A - B T26/27</title></programme>',
                 '<programme start="20261208150000 +0100" stop="20261208160000 +0100" channel="etb2">'
                 '<title lang="es">Solo [COLOR gold]español[/COLOR]</title></programme>')
    progs, _, _ = leer_xmltv(io.BytesIO(datos), _ids(cfg), datetime(2026, 12, 8, tzinfo=UTC), datetime(2026, 12, 9, tzinfo=UTC))
    assert [p.titulo for p in progs] == ["DIRECTO Jornada 11: A - B T26/27", "Solo español"]


def test_lee_comprimido_y_sin_comprimir_y_extrae_la_hora_de_generacion(cfg):
    datos = _xml(_prog("etb2", "20261208120000 +0100", "20261208140000 +0100", "A"))
    for flujo in (io.BytesIO(datos), io.BytesIO(gzip.compress(datos))):
        progs, generado, _ = leer_xmltv(flujo, _ids(cfg), datetime(2026, 12, 8, tzinfo=UTC), datetime(2026, 12, 9, tzinfo=UTC))
        assert len(progs) == 1
        assert generado == datetime(2026, 12, 8, 15, 47, tzinfo=UTC)  # 16:47 de Madrid


def test_la_muestra_real_solo_trae_canales_de_la_lista_blanca(cfg, proveedor, ahora):
    programas, estado = epg_doblem.leer(cfg, proveedor, ahora)
    assert estado.ok and estado.events == len(programas) > 1000
    assert estado.epg_generated == datetime(2026, 12, 8, 15, 47, tzinfo=UTC)
    blancos = set(cfg.catalogo.ids_doblem())
    assert {p.canal_epg for p in programas} <= blancos
    assert not any(p.canal_epg in ("El Hormiguero", "Real Madrid TV", "Sky Sports 16") for p in programas)
    assert all(isinstance(p, Programa) and p.fuente == "epg_doblem" for p in programas)
    # los ids literales se transforman en canales canónicos
    assert {p.canal_id for p in programas if p.canal_epg == "etb2 euskera"} == {"etb2"}


def test_la_muestra_real_empieza_antes_del_partido_de_baskonia(cfg, proveedor, ahora):
    programas, _ = epg_doblem.leer(cfg, proveedor, ahora)
    vamos = [p for p in programas if p.canal_epg == "M+ Vamos HD" and "Obradoiro" in p.titulo]
    assert [p.inicio_utc for p in vamos] == [datetime(2026, 12, 8, 10, 51, tzinfo=UTC)]


def test_una_guia_ilegible_es_fallo_de_fuente_no_excepcion(cfg, tmp_path, ahora):
    (tmp_path / "epg").mkdir()
    (tmp_path / "epg" / "guiatv.xml.gz").write_bytes(gzip.compress(b"<tv><programme"))  # XML cortado
    progs, estado = epg_doblem.leer(cfg, ProveedorMuestras(tmp_path), ahora)
    assert progs == [] and not estado.ok and "ilegible" in estado.error


def test_una_guia_sin_programas_de_la_lista_blanca_es_fallo(cfg, tmp_path, ahora):
    (tmp_path / "epg").mkdir()
    datos = _xml(_prog("otro", "20261208120000 +0100", "20261208140000 +0100", "X"), canales=("otro",))
    (tmp_path / "epg" / "guiatv.xml.gz").write_bytes(gzip.compress(datos))
    progs, estado = epg_doblem.leer(cfg, ProveedorMuestras(tmp_path), ahora)
    assert progs == [] and not estado.ok and "lista blanca" in estado.error


def test_una_guia_sin_canales_es_fallo(cfg, tmp_path, ahora):
    (tmp_path / "epg").mkdir()
    (tmp_path / "epg" / "guiatv.xml.gz").write_bytes(gzip.compress(b'<tv generator-info-name="x"></tv>'))
    _, estado = epg_doblem.leer(cfg, ProveedorMuestras(tmp_path), ahora)
    assert not estado.ok


def test_falta_el_fichero_es_fallo_de_fuente(cfg, tmp_path, ahora):
    progs, estado = epg_doblem.leer(cfg, ProveedorMuestras(tmp_path), ahora)
    assert progs == [] and not estado.ok and "falta la muestra" in estado.error


def test_no_se_expanden_entidades_xml(cfg, tmp_path, ahora):
    """defusedxml: una guía maliciosa con entidades anidadas no llega a procesarse."""
    bomba = (b'<?xml version="1.0"?><!DOCTYPE tv [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]>'
             b'<tv><channel id="etb2"/><programme start="20261208120000 +0100" stop="20261208130000 +0100" '
             b'channel="etb2"><title>&b;</title></programme></tv>')
    (tmp_path / "epg").mkdir()
    (tmp_path / "epg" / "guiatv.xml.gz").write_bytes(gzip.compress(bomba))
    progs, estado = epg_doblem.leer(cfg, ProveedorMuestras(tmp_path), ahora)
    assert progs == [] and not estado.ok


def test_aviso_si_la_guia_es_antigua(cfg, tmp_path):
    (tmp_path / "epg").mkdir()
    datos = _xml(_prog("etb2", "20261208120000 +0100", "20261208140000 +0100", "A"))
    (tmp_path / "epg" / "guiatv.xml.gz").write_bytes(gzip.compress(datos))
    ahora = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)  # la guía es del 8/12 15:47Z: 20 h
    _, estado = epg_doblem.leer(cfg, ProveedorMuestras(tmp_path), ahora - timedelta(hours=0))
    assert estado.ok and "generada hace" in (estado.aviso or "")


def test_el_respaldo_tdtchannels_solo_lee_canales_en_abierto(cfg, tmp_path, ahora):
    """Sin red: fragmento sintético con el formato de tdtchannels descrito en docs/FUENTES.md."""
    (tmp_path / "epg").mkdir()
    datos = _xml(_prog("TVG2.TV", "20261208115000 +0100", "20261208140300 +0100", "Liga Endesa: Baskonia - Obradoiro", "SPORTS"),
                 _prog("M+ LaLiga.TV", "20261208120000 +0100", "20261208140000 +0100", "no es de la lista"),
                 canales=("TVG2.TV", "M+ LaLiga.TV"), generador="tdtchannels")
    (tmp_path / "epg" / "tdtchannels.xml.gz").write_bytes(gzip.compress(datos))
    respaldo = cfg.catalogo.epg["respaldo"][0]
    progs, estado = epg_doblem.leer_respaldo(cfg, ProveedorMuestras(tmp_path), ahora, respaldo)
    assert estado.ok
    assert [(p.canal_id, p.fuente, p.titulo) for p in progs] == [("tvg2", "epg_tdtchannels", "Liga Endesa: Baskonia - Obradoiro")]
