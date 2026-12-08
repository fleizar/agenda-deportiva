"""Catálogo de canales: lista blanca, etiquetas de futbolenlatv y diales."""
import re
from pathlib import Path

import pytest

from motor.canales import dial_de_etiqueta, nombre_de_etiqueta
from motor.modelos import Dial

FUENTES_MD = Path(__file__).parents[2] / "docs" / "FUENTES.md"


def test_la_lista_blanca_contiene_todos_los_ids_documentados(cfg):
    """Los ids exactos de docs/FUENTES.md (apartado 5) están todos en canales.yaml."""
    texto = FUENTES_MD.read_text(encoding="utf-8")
    seccion = texto.split("### Ids exactos de la lista blanca")[1].split("Notas sobre estos ids")[0]
    documentados = set(re.findall(r"^\| `([^`]+)` \|", seccion, flags=re.MULTILINE))
    assert len(documentados) >= 58
    assert documentados <= set(cfg.catalogo.ids_doblem())


def test_ids_literales_y_variantes_de_etb(cfg):
    ids = cfg.catalogo.ids_doblem()
    assert ids["DAZN LALIGA EA SPORTS"].id == "dazn_laliga"
    assert ids["Movistar Plus HD"].id == "movistar_plus"
    assert ids["etb2 euskera"].id == "etb2" and ids["etb2"].id == "etb2"
    assert ids["M+ LaLiga 2 HDR"].id == ids["M+ LaLiga 2 HD"].id == "mplus_laliga_2"
    assert "M+ Vamos" not in ids and "m+ vamos hd" not in ids  # ids literales, no aproximados


def test_ningun_id_de_epg_esta_en_dos_canales(cfg):
    vistos = {}
    for c in cfg.catalogo.canales.values():
        for i in c.doblem + c.tdtchannels:
            assert i not in vistos, (i, vistos[i], c.id)
            vistos[i] = c.id


def test_los_ids_de_derechos_existen_en_el_catalogo(cfg):
    usados = {c for ids in cfg.derechos["reglas"].values() for c in ids}
    usados |= {c for r in cfg.derechos["tenis"] for c in r["canales"]}
    assert usados <= set(cfg.catalogo.canales)


@pytest.mark.parametrize("etiqueta, dial", [
    ("M+ LALIGA (M54 O110)", Dial(movistar=54, orange=110)),
    ("M+ Baloncesto (M66)", Dial(movistar=66)),
    ("Movistar Plus+ (M8): VER PARTIDO", Dial(movistar=8)),
    ("M+ Deportes 2 (64)", Dial(movistar=64)),
    ("M+ Vamos (11 y 50)", Dial(movistar=11)),
    ("ETB2 (País Vasco)", None),
    ("DAZN (Ver en directo)", None),
    ("Netflix", None),
])
def test_dial_de_la_etiqueta(etiqueta, dial):
    assert dial_de_etiqueta(etiqueta) == dial


def test_nombre_de_etiqueta_quita_dial_ambito_y_afiliacion():
    assert nombre_de_etiqueta("M+ LALIGA HDR (M440 O111)") == "m laliga hdr"
    assert nombre_de_etiqueta("ETB2 (País Vasco)") == "etb2"
    assert nombre_de_etiqueta("Movistar Plus+ (M8): VER PARTIDO") == "movistar plus"
    assert nombre_de_etiqueta("DAZN (Ver en directo)") == "dazn"


def test_clasificar_etiquetas_de_futbolenlatv(cfg):
    cat = cfg.catalogo
    assert cat.clasificar("Canal por confirmar").tipo == "pendiente"
    for bar in ("LaLiga TV Bar", "M+ #Vamos Bar (307)", "LaLiga TV M3", "M3 LaLiga TV"):
        k = cat.clasificar(bar)
        assert k.tipo == "canal" and k.canal.solo_hosteleria, bar
    assert cat.clasificar("M+ #Vamos (11 y 50)").canal.id == "mplus_vamos"
    assert cat.clasificar("Canal que no existe (M999)").tipo == "desconocida"
    c = cat.clasificar("M+ LALIGA (M54 O110)")
    assert c.tipo == "canal" and c.canal.id == "mplus_laliga" and c.dial == Dial(movistar=54, orange=110)
    # el dial del catálogo manda; si no lo tiene, se usa el de la etiqueta
    assert cat.clasificar("M+ Vamos (11 y 50)").dial == Dial(movistar=11)
    assert cat.clasificar("Movistar+").canal.id == "movistar_plus"


def test_convertir_etiquetas_reproduce_la_lista_de_futbolenlatv_en_su_orden(cfg):
    emisiones, desconocidas = cfg.catalogo.convertir_etiquetas([
        "DAZN (Ver en directo)", "M+ Vamos (11 y 50)", "Canal por confirmar", "DAZN Baloncesto 2 (M75 O127)",
        "ETB2 (País Vasco)", "LaLiga TV Bar", "Etiqueta rara"])
    assert desconocidas == ["Etiqueta rara"]
    assert [(e.channel_id, e.order) for e in emisiones] == [
        ("dazn", 1), ("mplus_vamos", 2), ("dazn_baloncesto_2", 3), ("etb2", 4), ("laliga_tv_bar", 5)]
    por_id = {e.channel_id: e for e in emisiones}
    assert all(e.confidence == "confirmed" and e.sources == ["futbolenlatv"] for e in emisiones)
    assert por_id["etb2"].scope == "regional" and por_id["etb2"].is_free_to_air
    assert por_id["dazn_baloncesto_2"].dial == Dial(movistar=75, orange=127)
    assert not por_id["mplus_vamos"].is_free_to_air
    assert por_id["laliga_tv_bar"].venue_only and not por_id["dazn"].venue_only


def test_canal_por_confirmar_no_genera_emision(cfg):
    emisiones, desconocidas = cfg.catalogo.convertir_etiquetas(["Canal por confirmar"])
    assert emisiones == [] and desconocidas == []


def test_dazn_y_dazn_gratis_son_canales_distintos(cfg):
    emisiones, _ = cfg.catalogo.convertir_etiquetas(
        ["DAZN App Gratis (Ver gratis)", "DAZN LaLiga (M55 O113)", "DAZN (Ver en directo)"])
    por_id = {e.channel_id: e for e in emisiones}
    assert set(por_id) == {"dazn_gratis", "dazn_laliga", "dazn"}
    assert por_id["dazn_gratis"].is_free_to_air and not por_id["dazn_laliga"].is_free_to_air and not por_id["dazn"].is_free_to_air


def test_etiquetas_de_wosti_estan_mapeadas(cfg):
    for etiqueta, canal in [("LALIGA TV BAR", "laliga_tv_bar"), ("M+ LaLiga HDR", "mplus_laliga_hdr"),
                            ("M+ Liga de Campeones 4", "mplus_liga_campeones_4"), ("M+ #Vamos", "mplus_vamos"),
                            ("DAZN", "dazn"), ("DAZN App Gratis", "dazn_gratis"), ("DAZN LaLiga", "dazn_laliga"),
                            ("Movistar Plus+", "movistar_plus"), ("M+ Baloncesto 2", "mplus_baloncesto_2"),
                            ("LaLiga TV", "laliga_tv"), ("M3 LaLiga TV", "laliga_tv")]:
        assert cfg.catalogo.clasificar(etiqueta).canal.id == canal, etiqueta


def test_los_canales_de_hosteleria_no_cuentan_como_canal_real(cfg):
    from motor.fuentes.futbolenlatv import _canal_real
    assert not _canal_real(cfg, ["LaLiga TV Bar", "Canal por confirmar"])
    assert _canal_real(cfg, ["LaLiga TV Bar", "DAZN (Ver en directo)"])


def test_tdtchannels_solo_incluye_canales_en_abierto(cfg):
    ids = cfg.catalogo.ids_tdtchannels()
    assert ids and all(c.abierto for c in ids.values())
    assert {"ETB1.TV", "ETB2.TV", "TVG2.TV", "TDP.TV"} <= set(ids)


def test_tdtchannels_esta_configurado_como_respaldo_desactivado_por_defecto(cfg):
    from motor.fuentes.epg_doblem import respaldos_a_usar
    assert respaldos_a_usar(cfg, doblem_ok=True) == []
    assert [r["id"] for r in respaldos_a_usar(cfg, doblem_ok=False)] == ["epg_tdtchannels"]
