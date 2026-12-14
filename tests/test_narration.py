"""Etapa 6: narração em 3 estilos (chamadas reais à LLM)."""
import pytest

from app.llm import STYLES, narrate_match
from app.stats import lineup_players
from app.validation import validate_text


@pytest.mark.llm
def test_estilos_distintos_e_validados(match_id):
    texts = {}
    for style in STYLES:
        r = narrate_match(match_id, style)
        assert r["validated"], (style, r["issues"])
        texts[style] = r["text"]
    assert len(set(texts.values())) == 3


def test_estilo_invalido(match_id):
    with pytest.raises(ValueError):
        narrate_match(match_id, "outro")


def test_validacao_reprova_horario_inexistente(match_id, info):
    score = {info["home_team"]: info["home_score"], info["away_team"]: info["away_score"]}
    players = [p for ps in lineup_players(match_id).values() for p in ps]
    data = "Partida: Cameroon 3 x 3 Serbia\n1º tempo 05:38 | Chute"
    issues = validate_text("Aos 05:38 e aos 77:77 houve chutes.", score, data, players,
                           [info["home_team"], info["away_team"]])
    assert any("77:77" in i for i in issues) and not any("05:38" in i for i in issues)
