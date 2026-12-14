"""Streamlit via AppTest (execução real do script, sem chamar a LLM)."""
import json

from streamlit.testing.v1 import AppTest

from app.data import list_matches
from app.stats import player_table


def _run():
    return AppTest.from_file("../app/streamlit_app.py", default_timeout=180).run()


def test_app_carrega(info):
    at = _run()
    assert not at.exception
    assert info["home_team"] in at.subheader[0].value
    assert len(at.tabs) == 7


def test_filtro_de_eventos_gols(match_id, info):
    at = _run()
    at.multiselect[0].set_value(["Gol"]).run()
    assert not at.exception
    assert at.caption[1].value == "{} eventos".format(info["home_score"] + info["away_score"])


def test_comparacao_dois_jogadores(match_id):
    at = _run()
    at.selectbox(key="cmp_a").set_value("Aleksandar Mitrović")
    at.selectbox(key="cmp_b").set_value("Dušan Tadić").run()
    assert not at.exception
    assert any(len(df.value) == 9 for df in at.dataframe)


def test_perfil_exibe_json(match_id):
    at = _run()
    name = player_table(match_id).iloc[0]["jogador"]
    at.selectbox(key="profile_player").set_value(name).run()
    assert not at.exception
    assert json.loads(at.json[0].value)["jogador"] == name


def test_barra_lateral_encadeada_e_limpeza_de_estado():
    at = _run()
    assert not at.exception
    assert at.sidebar.selectbox[0].value == "FIFA World Cup"
    assert at.sidebar.selectbox[1].value == "2022"
    assert at.session_state["current_match"] == 3857259
    at.session_state["chat"] = {3857259: [{"role": "user", "content": "x"}]}
    name = player_table(3857259).iloc[1]["jogador"]
    at.selectbox(key="profile_player").set_value(name).run()
    assert at.session_state["profile_player"] == name
    # trocar a temporada: a lista de partidas é refeita e o match_id muda
    seasons = at.sidebar.selectbox[1].options
    at.sidebar.selectbox[1].set_value([s for s in seasons if s != "2022"][0]).run()
    assert not at.exception
    novo = at.session_state["current_match"]
    assert novo != 3857259
    assert at.session_state["chat"] == {novo: []} and at.session_state["profile_player"] != name
    # trocar a partida dentro da mesma temporada
    outra = [m for m in list_matches(43, 3)["match_id"] if m != novo][0]
    at.sidebar.selectbox[2].set_value(int(outra)).run()
    assert not at.exception
    assert at.session_state["current_match"] != novo
    # trocar o campeonato
    comps = at.sidebar.selectbox[0].options
    outro = [c for c in comps if c != "FIFA World Cup"][0]
    at.sidebar.selectbox[0].set_value(outro).run()
    assert not at.exception
    assert at.sidebar.selectbox[0].value == outro


def test_id_manual():
    at = _run()
    at.sidebar.radio[0].set_value("Informar ID manualmente").run()
    assert not at.exception
    assert at.sidebar.number_input[0].value == 3857259
    assert at.session_state["current_match"] == 3857259
