from datetime import date, datetime, time, timezone

from motor.normalizar import madrid_a_utc, normalizar_equipo, plano, similitud, slug


def test_plano_quita_tildes_y_puntuacion():
    assert plano("Alavés") == "alaves"
    assert plano("C. Alcaraz") == "c alcaraz"
    assert plano("  Básquet  Coruña ") == "basquet coruna"
    assert plano(None) == ""


def test_normalizar_equipo_quita_patrocinadores(cfg):
    assert normalizar_equipo("Monbus Obradoiro", cfg.ignorar) == "obradoiro"
    assert normalizar_equipo("Río Breogán", cfg.ignorar) == "breogan"
    assert normalizar_equipo("Atlético de Madrid", cfg.ignorar) == "atletico madrid"


def test_similitud_rivales_con_nombres_distintos(cfg):
    assert similitud("Crvena Zvezda MTS Belgrade", "Crvena Zvezda Meridianbet Belgrade", cfg.ignorar) >= 80
    assert similitud("At. Madrid", "Atlético Madrid", cfg.ignorar) >= 70
    assert similitud("Osasuna", "Real Betis", cfg.ignorar) < 50


def test_slug():
    assert slug("Barça Basket") == "barca_basket"


def test_madrid_a_utc_invierno():
    # Levante - Alavés, 12/12/2026 14:00 en Madrid = 13:00Z (CET, UTC+1)
    assert madrid_a_utc(date(2026, 12, 12), time(14, 0)) == datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc)


def test_madrid_a_utc_cambio_de_hora_marzo_2027():
    # El cambio a horario de verano es el domingo 28/03/2027 a las 02:00 locales (01:00Z).
    assert madrid_a_utc(date(2027, 3, 27), time(20, 0)) == datetime(2027, 3, 27, 19, 0, tzinfo=timezone.utc)  # CET
    assert madrid_a_utc(date(2027, 3, 28), time(12, 0)) == datetime(2027, 3, 28, 10, 0, tzinfo=timezone.utc)  # CEST
    assert madrid_a_utc(date(2027, 3, 28), time(1, 59)) == datetime(2027, 3, 28, 0, 59, tzinfo=timezone.utc)  # CET
    assert madrid_a_utc(date(2027, 3, 28), time(3, 0)) == datetime(2027, 3, 28, 1, 0, tzinfo=timezone.utc)    # CEST


def test_madrid_a_utc_cambio_de_hora_octubre_2027():
    assert madrid_a_utc(date(2027, 10, 30), time(20, 0)) == datetime(2027, 10, 30, 18, 0, tzinfo=timezone.utc)  # CEST
    assert madrid_a_utc(date(2027, 10, 31), time(12, 0)) == datetime(2027, 10, 31, 11, 0, tzinfo=timezone.utc)  # CET
