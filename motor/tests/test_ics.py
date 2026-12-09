from datetime import datetime, timezone

from motor.ics import generar
from motor.modelos import Agenda, Emision, Evento


def _ev(**kw):
    base = dict(id="evt_1", entity_id="real_madrid", entity_ids=["real_madrid"], sport="football",
                competition="LaLiga", stage="Jornada 15", home_team="Arsenal", away_team="Real Madrid",
                start_time_utc=datetime(2026, 12, 10, 20, 0, tzinfo=timezone.utc), time_status="confirmed",
                broadcasts=[Emision(channel_id="a", channel_name="DAZN", platform="dazn", is_free_to_air=False,
                                    confidence="confirmed", sources=["x"]),
                            Emision(channel_id="b", channel_name="La 1", platform="tdt", is_free_to_air=True,
                                    confidence="confirmed", sources=["x"]),
                            Emision(channel_id="c", channel_name="Bar TV", platform="bar", is_free_to_air=False,
                                    confidence="confirmed", sources=["x"], venue_only=True)],
                sources=["x"], last_updated_utc=datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc))
    base.update(kw)
    return Evento(**base)


def _agenda(*evs):
    return Agenda(schema_version="1.2", generated_utc=datetime(2026, 12, 9, 9, 0, tzinfo=timezone.utc),
                  timezone="Europe/Madrid", sources={}, tennis_status={}, entities=[], events=list(evs))


def test_evento_con_hora():
    t = generar(_agenda(_ev()))
    assert t.startswith("BEGIN:VCALENDAR\r\n") and t.endswith("END:VCALENDAR\r\n")
    assert "UID:evt_1@agenda-deportiva\r\n" in t
    assert "SUMMARY:Arsenal – Real Madrid\r\n" in t
    assert "DTSTART:20261210T200000Z\r\n" in t
    assert "TRIGGER:-PT60M" in t
    assert "Canales: La 1\\, DAZN" in t and "Bar TV" not in t
    assert "LaLiga · Jornada 15" in t


def test_tbd_dia_completo_sin_alarma():
    t = generar(_agenda(_ev(time_status="tbd", time_note=None)))
    assert "DTSTART;VALUE=DATE:20261210\r\n" in t and "VALARM" not in t
    assert "Hora por confirmar" in t


def test_estable_y_lineas_cortas():
    a = _agenda(_ev(competition="C" * 200))
    assert generar(a) == generar(a)
    for l in generar(a).split("\r\n"):
        assert len(l.encode("utf-8")) <= 75
