def test_nombres_visibles(cfg):
    assert [e.nombre for e in cfg.entidades] == ["Real Madrid", "Alavés", "Baskonia", "Carlos Alcaraz"]
    assert cfg.entidad("alaves").nombre_equipo == "Alavés"


def test_deportivo_nunca_es_el_alaves(cfg):
    alaves = cfg.entidad("alaves")
    assert not alaves.es_este("Deportivo")
    assert not alaves.es_este("RC Deportivo")
    assert alaves.es_este("Deportivo Alavés")
    assert alaves.es_este("Alavés")
    assert cfg.entidad_de_nombre("Deportivo") is None
    assert cfg.nombre_rival("Deportivo") == "RC Deportivo"


def test_real_madrid_baloncesto_no_es_el_real_madrid(cfg):
    rm = cfg.entidad("real_madrid")
    assert rm.es_este("Real Madrid") and rm.es_este("Real Madrid CF")
    assert not rm.es_este("Real Madrid Baloncesto")
    assert not rm.es_este("Real Madrid Castilla")


def test_exclusiones(cfg):
    alaves = cfg.entidad("alaves")
    assert alaves.excluido("Liga F", "Athletic")
    assert not alaves.excluido("La Liga EA Sports", "Levante")


def test_ids_espn_y_euroliga(cfg):
    assert cfg.entidad("alaves").espn_equipo == "96"
    assert cfg.entidad("real_madrid").espn_equipo == "86"
    assert cfg.entidad("baskonia").euroliga_codigo == "BAS"


def test_fases(cfg):
    assert cfg.traducir_fase("Round of 32", crudo=False) == "1/16 de final"
    assert cfg.traducir_fase("2026-27 LALIGA", crudo=False) is None
    assert cfg.traducir_fase("Fase Liga") == "Fase liga"
