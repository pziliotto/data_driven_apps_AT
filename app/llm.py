"""LLM: criação do modelo, prompts, sumarização e narração (apenas redação de texto).

Todos os números e nomes vêm do pandas (app/stats.py); a LLM só redige.
"""
import os
from typing import Dict, List, Optional

import pandas as pd
from dotenv import load_dotenv
from langchain_groq import ChatGroq

from app.data import find_match, get_match_events, team_names
from app.stats import (carded_players, goals_by_team, key_events, lineup_players, narration_events,
                       score_timeline)
from app.validation import validate_text

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"  # listado por groq.models.list() em 2026-12-13
TEMPERATURE = 0.2
MAX_TOKENS = 4096
REASONING_EFFORT = "low"  # modelos gpt-oss gastam tokens "pensando"; o padrão truncava a resposta
MAX_ATTEMPTS = 3
STYLES = ("formal", "humoristico", "tecnico")

RULES = (
    "REGRAS OBRIGATÓRIAS: use apenas os dados fornecidos abaixo; se algo não estiver "
    "nos dados, não mencione. Não use conhecimento externo (não cite estádio, "
    "competição, técnicos, histórico, posições ou estatísticas que não estejam nos dados). "
    "Escreva em português do Brasil. Escreva todos os números com algarismos (ex.: 3, 28). "
    "Escreva os nomes de times e de jogadores exatamente como aparecem nos dados, sem traduzir "
    "(ex.: escreva \"Cameroon\", nunca \"Camarões\"). "
    "O tempo de cada evento é o relógio da partida (mm:ss), no período indicado. "
    "Os dados vêm em seções rotuladas (GOLS, CARTÕES, SUBSTITUIÇÕES, FALTAS etc.): "
    "um lance só pertence à seção em que aparece; não chame falta de substituição nem o contrário, "
    "e não infira nada que não esteja nessas listas. Para placares parciais, "
    "copie o 'placar após o gol' informado; não acrescente contexto, causas ou interpretações aos lances (ex.: não diga quem defendeu, nem 'virada', 'reação' ou 'no intervalo'); não calcule nem deduza quem vira ou lidera o jogo."
)

SUMMARY_PROMPT = (
    "Você redige sumários de partidas de futebol. " + RULES + "\n\n"
    "Tarefa: escreva um sumário claro e amigável em um único parágrafo de 3 a 6 frases: "
    "placar final, destaques (gols e quem fez, assistências, cartões) e, se houver, "
    "uma menção às substituições. Não use listas nem títulos.\n\n"
    "DADOS:\n{data}"
)

STYLE_PROMPTS = {
    "formal": (
        "Estilo FORMAL: tom técnico e objetivo, linguagem sóbria, frases curtas, sem gírias "
        "e sem exclamações. Relate os lances em ordem cronológica."
    ),
    "humoristico": (
        "Estilo HUMORÍSTICO: tom descontraído e criativo, com brincadeiras leves e metáforas, "
        "sem inventar fatos. O humor deve vir só da forma de contar, nunca de dados novos."
    ),
    "tecnico": (
        "Estilo TÉCNICO: análise detalhada dos eventos, destacando a sequência dos lances, "
        "os desfechos dos chutes (use os termos do dado, traduzidos) e as assistências. "
        "Organize por período (1º e 2º tempo)."
    ),
}

NARRATION_PROMPT = (
    "Você é um narrador de futebol. " + RULES + "\n\n"
    "{style}\n\n"
    "Tarefa: narre a partida com base APENAS na lista de eventos abaixo, citando "
    "os principais lances (gols, chutes, faltas, cartões, substituições). "
    "Escreva em prosa corrida, em parágrafos, de 150 a 300 palavras; NÃO copie a lista de eventos "
    "linha a linha nem use tabelas; escolha os lances mais relevantes e mantenha os fatos exatos.\n\n"
    "DADOS:\n{data}"
)


def get_llm() -> ChatGroq:
    """Cria o modelo (Groq) com temperatura baixa. Exige GROQ_API_KEY no .env."""
    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("GROQ_API_KEY não definida (veja .env.example)")
    model = os.getenv("GROQ_MODEL") or DEFAULT_MODEL
    return ChatGroq(model=model, temperature=TEMPERATURE, max_tokens=MAX_TOKENS,
                    reasoning_effort=REASONING_EFFORT)


SECTIONS = (("Gol", "GOLS"), ("Cartão", "CARTÕES"), ("Substituição", "SUBSTITUIÇÕES"),
            ("Chute", "CHUTES (sem gol)"), ("Falta", "FALTAS"), ("Impedimento", "IMPEDIMENTOS"))


def _event_line(r: pd.Series) -> str:
    """Uma linha de evento; substituição vira 'SAIU: ...; ENTROU: ...'."""
    when = "{}º tempo {:02d}:{:02d}".format(r["periodo"], r["minuto"], r["segundo"])
    if r["tipo"] == "Substituição":
        return "{} | {} | {}".format(when, r["time"], r["detalhe"].replace("saiu:", "SAIU:").replace("entrou:", "ENTROU:"))
    return "{} | {} | {} | {}".format(when, r["time"], r["jogador"], r["detalhe"])


def _events_to_text(df: pd.DataFrame) -> str:
    """Converte eventos em string, em seções rotuladas e em ordem cronológica."""
    blocks = []
    for tipo, title in SECTIONS:
        rows = df[df["tipo"] == tipo]
        if not rows.empty:
            blocks.append(title + " (tempo | time | jogador | detalhe):\n" + "\n".join(_event_line(r) for _, r in rows.iterrows()))
    return "\n\n".join(blocks)


def match_header(match_id: int) -> str:
    """Cabeçalho com times e placar de sb.matches(), conferido contra os eventos."""
    info = find_match(match_id)
    counted = goals_by_team(get_match_events(match_id))
    expected = {info["home_team"]: info["home_score"], info["away_team"]: info["away_score"]}
    for team, goals in expected.items():
        if counted.get(team, 0) != goals:
            raise ValueError("gols nos eventos ({}) != placar oficial ({}) para {}".format(
                counted.get(team, 0), goals, team))
    return "Partida: {} {} x {} {}".format(
        info["home_team"], info["home_score"], info["away_score"], info["away_team"])


def build_data_text(match_id: int, narration: bool = False) -> str:
    """Texto de dados enviado à LLM: cabeçalho + eventos."""
    df = narration_events(match_id) if narration else key_events(match_id)
    return match_header(match_id) + "\n\n" + _events_to_text(df)


def _score_of(match_id: int) -> Dict[str, int]:
    info = find_match(match_id)
    return {info["home_team"]: info["home_score"], info["away_team"]: info["away_score"]}


def _generate(prompt: str, data: str, match_id: int, extra: Optional[str] = None) -> Dict[str, object]:
    """Chama a LLM, valida e tenta de novo (até MAX_ATTEMPTS) em caso de reprovação."""
    llm = get_llm()
    players = [p for ps in lineup_players(match_id).values() for p in ps]
    issues: List[str] = []
    text = ""
    feedback = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        msg = prompt.format(data=data, style=extra or "") + feedback
        reply = llm.invoke(msg)
        text = str(reply.content).strip()
        issues = validate_text(text, _score_of(match_id), data, players, team_names(match_id),
                               score_timeline(get_match_events(match_id)), carded_players(match_id))
        if reply.response_metadata.get("finish_reason") == "length":
            issues.append("texto truncado (limite de tokens)")
        if not issues:
            return {"text": text, "validated": True, "issues": [], "attempts": attempt}
        feedback = ("\n\nSua resposta anterior foi reprovada na validação: {}. "
                    "Reescreva corrigindo, usando só os dados fornecidos.").format("; ".join(issues))
    return {"text": text, "validated": False, "issues": issues, "attempts": MAX_ATTEMPTS}


def summarize_match(match_id: int) -> Dict[str, object]:
    """Sumarização (técnica 'stuff'): eventos principais -> string -> LLM -> validação."""
    return _generate(SUMMARY_PROMPT, build_data_text(match_id), match_id)


def narrate_match(match_id: int, style: str) -> Dict[str, object]:
    """Narração em um dos estilos: formal, humoristico ou tecnico."""
    if style not in STYLE_PROMPTS:
        raise ValueError("estilo inválido: {} (use {})".format(style, ", ".join(STYLES)))
    data = build_data_text(match_id, narration=True)
    return _generate(NARRATION_PROMPT, data, match_id, extra=STYLE_PROMPTS[style])
