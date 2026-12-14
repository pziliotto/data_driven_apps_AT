"""Etapa 3: eventos principais, validação e sumarização (chama a LLM de verdade)."""
import pytest
from app.llm import build_data_text, summarize_match
from app.stats import goals_by_team, key_events, lineup_players
from app.validation import validate_text


def _ctx(match_id, info):
    score = {info["home_team"]: info["home_score"], info["away_team"]: info["away_score"]}
    players = [p for ps in lineup_players(match_id).values() for p in ps]
    return score, build_data_text(match_id), players, [info["home_team"], info["away_team"]]


def test_gols_dos_eventos_batem_com_placar(match_id, info, events):
    counted = goals_by_team(events)
    assert counted == {info["home_team"]: info["home_score"], info["away_team"]: info["away_score"]}
    assert (key_events(match_id)["tipo"] == "Gol").sum() == info["home_score"] + info["away_score"]


def test_validacao_aprova_texto_correto(match_id, info):
    score, data, players, teams = _ctx(match_id, info)
    h, a = info["home_team"], info["away_team"]
    text = "{} {} x {} {}.".format(h, info["home_score"], info["away_score"], a)
    assert validate_text(text, score, data, players, teams) == []


def test_validacao_reprova_placar_errado(match_id, info):
    score, data, players, teams = _ctx(match_id, info)
    text = "O placar foi {} x {}.".format(info["home_score"] + 1, info["away_score"])
    assert validate_text(text, score, data, players, teams)


def test_validacao_reprova_nome_inventado(match_id, info):
    score, data, players, teams = _ctx(match_id, info)
    text = "O gol foi marcado por Fulano Inexistente."
    assert any("Inexistente" in i for i in validate_text(text, score, data, players, teams))


def test_validacao_reprova_numero_ausente(match_id, info):
    score, data, players, teams = _ctx(match_id, info)
    assert any("99" in i for i in validate_text("Houve 99 faltas.", score, data, players, teams))


@pytest.mark.llm
def test_sumarizacao_real(match_id):
    r = summarize_match(match_id)
    assert r["text"] and r["validated"], r


def test_validacao_reprova_texto_vazio(match_id, info):
    score, data, players, teams = _ctx(match_id, info)
    assert validate_text("   ", score, data, players, teams) == ["texto vazio"]


def test_validacao_cartao_so_para_quem_recebeu(match_id, info):
    from app.stats import carded_players
    score, data, players, teams = _ctx(match_id, info)
    carded = carded_players(match_id)
    ok, bad = sorted(carded)[0], "Strahinja Pavlović"
    assert bad not in carded
    assert not validate_text("Cartão amarelo para {}.".format(ok), score, data, players, teams, None, carded)
    issues = validate_text("Cartão amarelo para {}.".format(bad), score, data, players, teams, None, carded)
    assert any(bad in i for i in issues)
