from motor.derechos import canales_estimados, emisiones_estimadas


def test_laliga_movistar_o_dazn(cfg):
    assert canales_estimados(cfg, "football", "laliga", "LaLiga EA Sports") == ["movistar_plus", "dazn"]


def test_champions_euroliga_y_acb(cfg):
    assert canales_estimados(cfg, "football", "champions", "Champions League") == ["mplus_liga_campeones"]
    assert canales_estimados(cfg, "basketball", "euroliga", "Euroliga") == ["mplus_baloncesto"]
    assert canales_estimados(cfg, "basketball", "liga_endesa", "Liga Endesa") == ["dazn"]
    assert canales_estimados(cfg, "basketball", "copa_acb", "Copa ACB") == ["dazn"]


def test_copa_y_supercopa_movistar(cfg):
    assert canales_estimados(cfg, "football", "copa_rey", "Copa del Rey") == ["movistar_plus"]
    assert canales_estimados(cfg, "football", "supercopa", "Supercopa de España") == ["movistar_plus"]


def test_tenis_por_torneo(cfg):
    assert canales_estimados(cfg, "tennis", "open_de_australia", "Open de Australia") == ["eurosport", "hbo_max"]
    assert canales_estimados(cfg, "tennis", "roland_garros", "Roland Garros") == ["eurosport", "hbo_max"]
    assert canales_estimados(cfg, "tennis", "wimbledon", "Wimbledon") == ["movistar_plus"]
    assert canales_estimados(cfg, "tennis", "madrid", "Mutua Madrid Open") == ["movistar_plus", "tve"]
    assert canales_estimados(cfg, "tennis", "exhibicion", "Partido de Exhibición") == []


def test_las_emisiones_salen_estimadas(cfg, partidos):
    p = next(p for p in partidos["espn"] if p.competicion_clave == "champions")
    em = emisiones_estimadas(cfg, p)
    assert [e.channel_name for e in em] == ["M+ Liga de Campeones"]
    assert em[0].confidence == "estimated" and em[0].is_free_to_air is False and em[0].sources == ["derechos"]
