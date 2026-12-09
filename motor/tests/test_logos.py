"""Fase 3b: logos de canales (`logo_url`), catálogos `channels` y `entities`, y logos de los equipos (solo URLs)."""
import json
import re

import pytest

from motor import config as config_mod
from motor.__main__ import main
from motor.tests.conftest import MUESTRAS

PICONS = "https://raw.githubusercontent.com/davidmuma/picons_dobleM/master/icon/"


@pytest.fixture(scope="module")
def agenda(tmp_path_factory):
    destino = tmp_path_factory.mktemp("logos")
    assert main(["--sin-red", "--muestras", str(MUESTRAS), "--salida", str(destino), "--ahora", "2026-12-08T17:00:00Z"]) == 0
    return json.loads((destino / "agenda.json").read_text(encoding="utf-8"))


def test_los_logos_de_canales_son_urls_de_picons_dobleM_o_nulos():
    cat = config_mod.cargar().catalogo
    con = [c for c in cat.canales.values() if c.logo_url]
    assert len(con) >= 60
    for c in con:
        assert c.logo_url.startswith(PICONS) and c.logo_url.endswith(".png"), c.id
    # sin logo conocido: el campo existe y es nulo (la app pinta una pastilla de texto)
    assert {c.id for c in cat.canales.values() if not c.logo_url} >= {"netflix", "amazon_prime_video"}
    assert cat.canales["mplus_laliga"].logo_url == PICONS + "M%2B%20LaLiga.png"
    assert cat.canales["laliga_tv_bar"].logo_url == PICONS + "LaLiga%20TV%20BAR.png"


def test_cada_canal_del_yaml_declara_logo_url():
    import yaml
    datos = yaml.safe_load((config_mod.DIR_CONFIG / "canales.yaml").read_text(encoding="utf-8"))["canales"]
    assert all("logo_url" in c for c in datos.values())


def test_channels_lista_los_canales_usados_con_su_logo(agenda):
    canales = {c["id"]: c for c in agenda["channels"]}
    usados = {b["channel_id"] for e in agenda["events"] for b in e["broadcasts"]}
    assert set(canales) == usados
    for c in canales.values():
        assert set(c) >= {"id", "name", "platform", "is_free_to_air", "scope", "venue_only", "dial", "logo_url"}
    assert canales["mplus_vamos"]["logo_url"].startswith(PICONS)
    assert any(c["venue_only"] for c in canales.values())
    # coherente con las emisiones del evento
    for e in agenda["events"]:
        for b in e["broadcasts"]:
            assert canales[b["channel_id"]]["name"] == b["channel_name"]


def test_entities_trae_nombre_colores_y_escudos(agenda):
    ents = {e["id"]: e for e in agenda["entities"]}
    assert set(ents) == {"real_madrid", "alaves", "baskonia", "alcaraz"}
    rm = ents["real_madrid"]
    assert rm["abbreviation"] == "RMA" and rm["sport"] == "football" and rm["colors"]["primary"] == "#00529F"
    assert rm["crest_urls"] and rm["fallback_svg"] == "svg/real_madrid.svg"
    assert ents["alaves"]["name"] == "Alavés"
    assert agenda["schema_version"] == "1.2"


def test_los_eventos_con_espn_o_euroliga_traen_logos_de_los_dos_equipos(agenda):
    con_logos = [e for e in agenda["events"] if e["home_logo_url"] and e["away_logo_url"]]
    assert len(con_logos) >= 30
    for e in con_logos:
        assert re.match(r"^https://", e["home_logo_url"]) and re.match(r"^https://", e["away_logo_url"])
    arsenal = next(e for e in agenda["events"] if e["home_team"] == "Arsenal")
    assert arsenal["home_logo_url"] == "https://a.espncdn.com/i/teamlogos/soccer/500/359.png"
    assert arsenal["away_logo_url"] == "https://a.espncdn.com/i/teamlogos/soccer/500/86.png"
    eu = next(e for e in agenda["events"] if e["competition"] == "Euroliga" and e["is_home"] is False)
    assert eu["away_logo_url"].startswith("https://") and eu["home_logo_url"].startswith("https://")


def test_tenis_y_equipos_sin_logo_dejan_null(agenda):
    tenis = [e for e in agenda["events"] if e["sport"] == "tennis"]
    assert tenis and all(e["home_logo_url"] is None and e["away_logo_url"] is None for e in tenis)
    avila = next(e for e in agenda["events"] if "Ávila" in e["home_team"] + e["away_team"])
    lado = "home_logo_url" if "Ávila" in avila["home_team"] else "away_logo_url"
    assert avila[lado] is None


def test_el_logo_corresponde_al_equipo_de_su_lado(agenda):
    """El logo local va con el equipo local aunque la entidad juegue fuera."""
    fuera = next(e for e in agenda["events"] if e["entity_id"] == "real_madrid" and e["sport"] == "football" and e["is_home"] is False
                 and e["home_logo_url"] and e["away_logo_url"])
    assert fuera["away_logo_url"].endswith("/86.png") and not fuera["home_logo_url"].endswith("/86.png")


def test_la_cache_conserva_los_logos(tmp_path):
    from motor.cache import partido_a_json, partido_de_json
    from motor.fuentes import espn
    from motor.proveedor import ProveedorMuestras
    cfg = config_mod.cargar()
    from datetime import datetime, timezone
    ps, _ = espn.leer(cfg, ProveedorMuestras(MUESTRAS), datetime(2026, 12, 8, 17, tzinfo=timezone.utc))
    p = next(p for p in ps if p.logo_local)
    assert partido_de_json(json.loads(json.dumps(partido_a_json(p)))) == p
