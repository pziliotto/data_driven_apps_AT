"""Etapa 4: perfil do jogador e verificação cruzada (segunda via = eventos crus em dict)."""
from collections import Counter

import pytest

from app.data import get_events_raw
from app.stats import match_duration_minutes, minutes_played, player_profile, player_table


def _raw_count(match_id, predicate):
    """Conta eventos crus por (time, jogador) que satisfazem o predicado."""
    counter = Counter()
    for ev in get_events_raw(match_id).values():
        if predicate(ev) and "player" in ev:
            counter[(ev["team"]["name"], ev["player"]["name"])] += 1
    return counter


def _is_tackle(ev):
    return ev["type"]["name"] == "Duel" and ev.get("duel", {}).get("type", {}).get("name") == "Tackle"


@pytest.mark.parametrize("col, pred", [
    ("passes", lambda ev: ev["type"]["name"] == "Pass"),
    ("finalizacoes", lambda ev: ev["type"]["name"] == "Shot"),
    ("desarmes", _is_tackle),
])
def test_contagens_batem_com_eventos_crus(match_id, col, pred):
    raw = _raw_count(match_id, pred)
    table = player_table(match_id)
    for _, r in table.iterrows():
        assert r[col] == raw.get((r["time"], r["jogador"]), 0), (col, r["jogador"])
    assert table[col].sum() == sum(raw.values())


def test_gols_e_assistencias_totais(match_id, info, events):
    table = player_table(match_id)
    assert table["gols"].sum() == info["home_score"] + info["away_score"]
    assert table["assistencias"].sum() == int((events["pass_goal_assist"] == True).sum())  # noqa: E712


def test_cartoes_batem_com_lineups(match_id, lineups):
    from_lineups = sum(len(c) for df in lineups.values() for c in df["cards"])
    assert player_table(match_id)["cartoes"].sum() == from_lineups


def test_minutos_nao_excedem_duracao(match_id):
    duration = match_duration_minutes(match_id)
    assert all(0 <= m <= duration + 0.05 for m in minutes_played(match_id).values())


def test_todo_jogador_dos_eventos_esta_na_escalacao(match_id, events):
    assert set(events["player"].dropna()) <= set(player_table(match_id)["jogador"])


def test_perfil_tem_campos_do_enunciado(match_id):
    p = player_profile(match_id, "Aleksandar Mitrović")
    for key in ("jogador", "passes", "finalizacoes", "desarmes", "minutos"):
        assert key in p
