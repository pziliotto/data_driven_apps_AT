"""Etapa 1: acesso aos dados. Valores esperados vêm de sb.matches() (fixture info)."""


def test_events_dataframe(events):
    assert len(events) > 0
    assert {"type", "player", "team", "period", "minute"} <= set(events.columns)


def test_info_consistente(info, lineups):
    assert info["match_id"] == 3857259
    assert set(lineups.keys()) == {info["home_team"], info["away_team"]}
