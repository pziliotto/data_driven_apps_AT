"""Validação do texto gerado pela LLM contra os dados de origem.

Checagens (todas determinísticas):
1. Placares citados (ex.: "3 a 3") são o placar final ou um placar parcial real (após algum gol).
2. Todo horário mm:ss citado existe nos dados; todo número citado (algarismos ou por extenso, de dois a vinte) aparece nos dados fornecidos.
3. Todo nome próprio citado existe nos dados (escalações, times ou texto de origem).
4. (se `carded` for informado) jogador citado pelo nome completo numa frase sobre cartão recebeu cartão.

Limitação conhecida: a checagem 3 não inspeciona a primeira palavra de cada frase
(não há como distinguir "Foram" de um nome inventado sem lista de palavras comuns)
e não verifica se um fato citado (quem fez o quê) está correto, apenas se nomes e
números existem nos dados.
"""
import re
import unicodedata
from typing import Dict, List, Optional, Set

NUMBER_WORDS = {
    "dois": 2, "duas": 2, "três": 3, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
    "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13,
    "catorze": 14, "quatorze": 14, "quinze": 15, "dezesseis": 16, "dezessete": 17,
    "dezoito": 18, "dezenove": 19, "vinte": 20,
}
SCORE_RE = re.compile(r"(?<![\d:])(\d{1,2})\s*(?:x|X|a|-|–|—|×)\s*(\d{1,2})(?![\d:])")
HYPHENS_RE = re.compile("[\u2010\u2011\u2012\u2013\u2212]")
NUMBER_RE = re.compile(r"\d+")
CLOCK_RE = re.compile(r"(?<!\d)\d{1,3}:\d{2}(?!\d)")
NAME_TOKEN_RE = re.compile(r"[A-ZÀ-Þ][\w'’\-]*")
# Termos genéricos que podem aparecer capitalizados sem serem dados da partida.
GENERIC_CAPITALIZED = {"copa", "mundo", "fifa"}


def normalize(text: str) -> str:
    """Minúsculas e sem acentos, para comparar nomes."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def _tokens(text: str) -> Set[str]:
    return {normalize(t) for t in re.findall(r"[\w'’\-]+", text)}


def build_allowed(source_text: str, players: List[str], teams: List[str]) -> Dict[str, Set]:
    """Conjuntos permitidos: números e vocabulário de nomes."""
    vocab = _tokens(source_text)
    for name in players + teams:
        vocab |= _tokens(name)
    numbers = {int(n) for n in NUMBER_RE.findall(source_text)}
    return {"numbers": numbers, "vocab": vocab}


def _sentence_starts(text: str) -> Set[int]:
    """Posições de início de frase (para ignorar a primeira palavra)."""
    starts = {0}
    for m in re.finditer(r"[.!?:\n]\s+|\*\*\s*|[-•*#]\s+", text):
        starts.add(m.end())
    return starts


CARD_WORDS_RE = re.compile(r"cart(?:ão|ões|ao|oes)|amarel|vermelh|advertid|expuls", re.IGNORECASE)


def _card_issues(text: str, carded: Set[str], players: List[str]) -> List[str]:
    """Jogadores citados (nome completo) em frases sobre cartões que não receberam cartão."""
    issues = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
        if not CARD_WORDS_RE.search(sentence):
            continue
        for name in players:
            if name in sentence and name not in carded:
                issues.append("'{}' citado em frase sobre cartão, mas não recebeu cartão nos dados".format(name))
    return issues


def validate_text(text: str, score: Dict[str, int], source_text: str,
                  players: List[str], teams: List[str],
                  running_scores: Optional[List[Dict[str, int]]] = None,
                  carded: Optional[Set[str]] = None) -> List[str]:
    """Retorna a lista de problemas encontrados (vazia = texto aprovado).

    `score` é {time: gols}; `running_scores` são os placares parciais reais (após cada gol).
    Os pares são comparados em qualquer ordem, porque o texto pode citar o vencedor primeiro.
    """
    if not text.strip():
        return ["texto vazio"]
    issues: List[str] = []
    text = HYPHENS_RE.sub("-", text)
    allowed = build_allowed(source_text, players, teams)
    real = [sorted(score.values())] + [sorted(s.values()) for s in running_scores or []]
    real.append([0, 0])

    for a, b in SCORE_RE.findall(text):
        if sorted([int(a), int(b)]) not in real:
            issues.append("placar citado '{} x {}' não corresponde a nenhum placar real".format(a, b))

    cited = {int(n) for n in NUMBER_RE.findall(text)}
    for word, value in NUMBER_WORDS.items():
        if re.search(r"\b{}\b".format(word), text, flags=re.IGNORECASE):
            cited.add(value)
    for n in sorted(cited - allowed["numbers"]):
        issues.append("número {} não aparece nos dados fornecidos".format(n))

    source_clocks = set(CLOCK_RE.findall(source_text))
    for clock in sorted(set(CLOCK_RE.findall(text)) - source_clocks):
        issues.append("horário {} não aparece nos dados fornecidos".format(clock))

    starts = _sentence_starts(text)
    for m in NAME_TOKEN_RE.finditer(text):
        token = normalize(m.group())
        if m.start() in starts or token in GENERIC_CAPITALIZED:
            continue
        if token not in allowed["vocab"]:
            issues.append("nome/termo '{}' não existe nos dados".format(m.group()))
    if carded is not None:
        issues += _card_issues(text, carded, players)
    return sorted(set(issues))
