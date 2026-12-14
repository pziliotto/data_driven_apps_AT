"""Agente ReAct (LangChain) com ferramentas de consulta de eventos e comparação de jogadores.

O agente decide quando usar as ferramentas (raciocínio -> ação -> observação). Toda
estatística vem das ferramentas (pandas); a LLM só escolhe a ferramenta e redige a resposta.
"""
import json
from typing import Dict, List, Optional

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from app.data import get_match_events, team_names
from app.llm import get_llm
from app.stats import (carded_players, compare_players, event_ranking, goals_by_team, lineup_players,
                       score_timeline)
from app.validation import validate_text

SYSTEM_PROMPT = (
    "Você responde perguntas sobre UMA partida de futebol, em português do Brasil. "
    "Use as ferramentas para obter qualquer número ou nome; nunca responda de memória. "
    "Responda apenas com o que as ferramentas retornaram; se a ferramenta não trouxer o dado, "
    "diga que não há essa informação nos dados. Em caso de empate no topo do ranking, cite todos "
    "os líderes. Use algarismos para números e os nomes exatamente como retornados. "
    "Períodos: 1 = primeiro tempo, 2 = segundo tempo, 0 = partida toda. "
    "Responda em poucas frases, sem tabelas. Em comparações, copie as 'frases_de_comparacao' "
    "da ferramenta (já calculadas); não compare números por conta própria."
)


def build_tools(match_id: int) -> list:
    """Cria as ferramentas ligadas à partida."""

    @tool
    def consultar_eventos(metrica: str, periodo: int = 0, top: int = 5) -> str:
        """Conta eventos da partida por jogador e devolve total, ranking e líderes.

        metrica: um de passes, finalizacoes, gols, desarmes, faltas, cartoes.
        periodo: 0 = partida toda, 1 = primeiro tempo, 2 = segundo tempo.
        top: quantos jogadores listar no ranking.
        """
        try:
            return json.dumps(event_ranking(match_id, metrica, periodo, top), ensure_ascii=False)
        except KeyError as exc:
            return json.dumps({"erro": str(exc.args[0])}, ensure_ascii=False)

    @tool
    def comparar_jogadores(jogador_a: str, jogador_b: str) -> str:
        """Compara dois jogadores da partida (minutos, passes, finalizações, gols, desarmes etc.).

        Informe o nome (ou parte do nome) de cada jogador.
        """
        try:
            return json.dumps(compare_players(match_id, jogador_a, jogador_b), ensure_ascii=False)
        except KeyError as exc:
            return json.dumps({"erro": str(exc.args[0])}, ensure_ascii=False)

    return [consultar_eventos, comparar_jogadores]


def build_agent(match_id: int):
    """Cria o agente ReAct para a partida."""
    return create_agent(get_llm(), build_tools(match_id), system_prompt=SYSTEM_PROMPT)


def ask(match_id: int, question: str, agent: Optional[object] = None) -> Dict[str, object]:
    """Faz uma pergunta ao agente. Retorna resposta, passos (tool, args, saída) e validação."""
    agent = agent or build_agent(match_id)
    result = agent.invoke({"messages": [("user", question)]})
    steps: List[Dict[str, object]] = []
    calls = {}
    for msg in result["messages"]:
        if isinstance(msg, AIMessage):
            for call in msg.tool_calls:
                calls[call["id"]] = {"tool": call["name"], "args": call["args"]}
        elif isinstance(msg, ToolMessage):
            step = calls.get(msg.tool_call_id, {"tool": msg.name, "args": {}})
            step["output"] = str(msg.content)
            steps.append(step)
    answer = str(result["messages"][-1].content).strip()
    source = question + "\n" + "\n".join(s["output"] for s in steps)
    players = [p for ps in lineup_players(match_id).values() for p in ps]
    issues = validate_text(answer, goals_by_team(get_match_events(match_id)), source, players,
                           team_names(match_id), score_timeline(get_match_events(match_id)), carded_players(match_id))
    return {"answer": answer, "steps": steps, "validated": not issues, "issues": issues}
