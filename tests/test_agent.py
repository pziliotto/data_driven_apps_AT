"""Etapa 8: agente ReAct. Respostas conferidas contra pandas/eventos crus (chama a LLM)."""
from collections import Counter

import pytest

from app.agent import ask, build_agent
from app.data import get_events_raw
from app.stats import compare_players, event_ranking


@pytest.fixture(scope="module")
def agent(match_id):
    return build_agent(match_id)


def _raw_leaders(match_id, pred, period=0):
    counter = Counter()
    for ev in get_events_raw(match_id).values():
        if pred(ev) and "player" in ev and (not period or ev["period"] == period):
            counter[ev["player"]["name"]] += 1
    top = max(counter.values())
    return top, sorted(p for p, n in counter.items() if n == top)


def test_ranking_confere_com_eventos_crus(match_id):
    top, leaders = _raw_leaders(match_id, lambda e: e["type"]["name"] == "Pass")
    r = event_ranking(match_id, "passes")
    assert r["ranking"][0]["quantidade"] == top and sorted(r["lideres"]) == leaders
    top1, leaders1 = _raw_leaders(match_id, lambda e: e["type"]["name"] == "Shot", period=1)
    r1 = event_ranking(match_id, "finalizacoes", period=1)
    assert r1["ranking"][0]["quantidade"] == top1 and sorted(r1["lideres"]) == leaders1


@pytest.mark.llm
def test_agente_mais_passes(match_id, agent):
    top, leaders = _raw_leaders(match_id, lambda e: e["type"]["name"] == "Pass")
    out = ask(match_id, "Quem deu mais passes na partida?", agent)
    assert out["steps"] and out["steps"][0]["tool"] == "consultar_eventos"
    assert all(name in out["answer"] for name in leaders)


@pytest.mark.llm
def test_agente_finalizacoes_primeiro_tempo(match_id, agent):
    top, leaders = _raw_leaders(match_id, lambda e: e["type"]["name"] == "Shot", period=1)
    out = ask(match_id, "Qual jogador teve mais finalizações no primeiro tempo?", agent)
    assert out["steps"][0]["args"]["periodo"] == 1
    assert all(name in out["answer"] for name in leaders)


@pytest.mark.llm
def test_agente_comparacao(match_id, agent):
    out = ask(match_id, "Compare Aleksandar Mitrović e Dušan Tadić", agent)
    assert any(s["tool"] == "comparar_jogadores" for s in out["steps"])
    a = compare_players(match_id, "Aleksandar Mitrović", "Dušan Tadić")["jogador_a"]
    assert str(a["finalizacoes"]) in out["answer"]


@pytest.mark.llm
def test_agente_sem_ferramenta_para_pergunta_fora_dos_dados(match_id, agent):
    out = ask(match_id, "Qual a cor da camisa do Camarões?", agent)
    assert not out["steps"]


def test_frases_de_comparacao_conferem_com_tabela(match_id):
    from app.stats import player_table
    t = player_table(match_id).set_index("jogador")
    out = compare_players(match_id, "Aleksandar Mitrović", "Dušan Tadić")
    for sentence in out["frases_de_comparacao"]:
        label, rest = sentence.split(": ", 1)
        col = {"minutos jogados": "minutos", "passes certos": "passes_certos", "finalizações": "finalizacoes",
               "assistências": "assistencias", "desarmes ganhos": "desarmes_ganhos", "cartões": "cartoes",
               "passes": "passes", "gols": "gols", "desarmes": "desarmes"}[label]
        a, b = t.loc["Aleksandar Mitrović", col], t.loc["Dušan Tadić", col]
        winner = "empate" if a == b else ("Aleksandar Mitrović" if a > b else "Dušan Tadić")
        assert rest.startswith(winner), sentence


@pytest.mark.llm
def test_agente_comparacao_respeita_o_dado(match_id, agent):
    """Os números certos (calculados com pandas aqui) devem aparecer na resposta."""
    from app.stats import player_table
    t = player_table(match_id).set_index("jogador")
    a, b = "Aleksandar Mitrović", "Dušan Tadić"
    out = ask(match_id, "Compare {} e {}".format(a, b), agent)
    ans = out["answer"]
    for col in ("finalizacoes", "gols", "desarmes", "passes", "assistencias"):
        va, vb = int(t.loc[a, col]), int(t.loc[b, col])
        assert str(va) in ans and str(vb) in ans, (col, va, vb, ans)
    assert a in ans and b in ans
