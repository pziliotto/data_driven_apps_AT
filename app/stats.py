"""Estatísticas determinísticas (pandas, sem LLM) a partir dos eventos StatsBomb."""
from typing import Dict, List, Optional

import pandas as pd

from app.data import get_lineups, get_match_events
from app.validation import normalize

# Tradução dos valores reais observados em shot_outcome, shot_type e cartões (outros valores passam como vieram).
PT_TERMS = {
    "Off T": "para fora", "Post": "na trave", "Saved": "defendido pelo goleiro adversário",
    "Blocked": "bloqueado por um defensor", "Wayward": "muito desviado do gol",
    "Open Play": "jogada normal", "Free Kick": "cobrança de falta",
    "Yellow Card": "cartão amarelo", "Foul Committed": "falta cometida",
    "Bad Behaviour": "mau comportamento",
}


def _pt(value: str) -> str:
    return PT_TERMS.get(value, value)


EVENT_COLUMNS = ["tipo", "periodo", "minuto", "segundo", "time", "jogador", "detalhe"]


def _clock(row: pd.Series) -> str:
    """Formata minuto:segundo do relógio da partida."""
    return "{:02d}:{:02d}".format(int(row["minute"]), int(row["second"]))


def goals_by_team(events: pd.DataFrame) -> Dict[str, int]:
    """Gols por time contados nos eventos (chutes com desfecho 'Goal' + gols contra).

    No StatsBomb, o evento 'Own Goal For' é registrado no time beneficiado.
    """
    shots = events[events["shot_outcome"] == "Goal"]
    counts = shots.groupby("team").size().to_dict()
    for team, n in events[events["type"] == "Own Goal For"].groupby("team").size().items():
        counts[team] = counts.get(team, 0) + int(n)
    return {t: int(n) for t, n in counts.items()}


def score_timeline(events: pd.DataFrame) -> List[Dict[str, int]]:
    """Placar após cada gol, em ordem cronológica: [{time: gols, ...}, ...]."""
    goals = events[events["shot_outcome"] == "Goal"].sort_values(["period", "minute", "second"])
    running = {t: 0 for t in events["team"].dropna().unique()}
    timeline = []
    for team in goals["team"]:
        running[team] += 1
        timeline.append(dict(running))
    return timeline


def _goal_rows(events: pd.DataFrame) -> List[dict]:
    """Linhas de gols, com assistência (quando existir) e placar parcial."""
    assists = events[events["pass_goal_assist"] == True]  # noqa: E712
    assist_by_shot = dict(zip(assists["pass_assisted_shot_id"], assists["player"]))
    goals = events[events["shot_outcome"] == "Goal"].sort_values(["period", "minute", "second"])
    rows = []
    for (_, r), score in zip(goals.iterrows(), score_timeline(events)):
        detail = "gol ({})".format(_pt(r["shot_type"]))
        helper = assist_by_shot.get(r["id"])
        if helper:
            detail += "; assistência de {}".format(helper)
        detail += "; placar após o gol: " + " x ".join(
            "{} {}".format(t, g) for t, g in score.items())
        rows.append(_row("Gol", r, detail))
    return rows


def _row(tipo: str, r: pd.Series, detail: str, player: Optional[str] = None) -> dict:
    return {
        "tipo": tipo,
        "periodo": int(r["period"]),
        "minuto": int(r["minute"]),
        "segundo": int(r["second"]),
        "time": r["team"],
        "jogador": player if player is not None else r["player"],
        "detalhe": detail,
    }


def _card_rows(events: pd.DataFrame) -> List[dict]:
    rows = []
    for col in ("foul_committed_card", "bad_behaviour_card"):
        for _, r in events[events[col].notna()].iterrows():
            rows.append(_row("Cartão", r, "{} ({})".format(_pt(r[col]), _pt(r["type"]))))
    return rows


def _substitution_rows(events: pd.DataFrame) -> List[dict]:
    rows = []
    for _, r in events[events["type"] == "Substitution"].iterrows():
        rows.append(_row("Substituição", r, "saiu: {}; entrou: {}".format(
            r["player"], r["substitution_replacement"])))
    return rows


def key_events(match_id: int) -> pd.DataFrame:
    """Eventos principais da partida (gols com assistência, cartões, substituições)."""
    events = get_match_events(match_id)
    rows = _goal_rows(events) + _card_rows(events) + _substitution_rows(events)
    df = pd.DataFrame(rows, columns=EVENT_COLUMNS)
    return df.sort_values(["periodo", "minuto", "segundo"]).reset_index(drop=True)


def carded_players(match_id: int) -> set:
    """Jogadores que receberam cartão (colunas de cartão dos eventos)."""
    events = get_match_events(match_id)
    mask = events["foul_committed_card"].notna() | events["bad_behaviour_card"].notna()
    return set(events.loc[mask, "player"].dropna())


def lineup_players(match_id: int) -> Dict[str, List[str]]:
    """Nomes dos jogadores por time, conforme sb.lineups()."""
    return {t: d["player_name"].tolist() for t, d in get_lineups(match_id).items()}


def narration_events(match_id: int) -> pd.DataFrame:
    """Eventos para narração: chutes (com desfecho), gols, faltas, impedimentos, cartões e substituições."""
    events = get_match_events(match_id)
    rows = _goal_rows(events) + _card_rows(events) + _substitution_rows(events)
    for _, r in events[(events["type"] == "Shot") & (events["shot_outcome"] != "Goal")].iterrows():
        rows.append(_row("Chute", r, "desfecho: {} ({})".format(_pt(r["shot_outcome"]), _pt(r["shot_type"]))))
    for _, r in events[events["type"] == "Foul Committed"].iterrows():
        rows.append(_row("Falta", r, "falta cometida"))
    for _, r in events[events["type"] == "Offside"].iterrows():
        rows.append(_row("Impedimento", r, "impedimento"))
    df = pd.DataFrame(rows, columns=EVENT_COLUMNS)
    return df.sort_values(["periodo", "minuto", "segundo"]).reset_index(drop=True)


# ---------------------------------------------------------------- perfil do jogador
PERIOD_START_CLOCK = {1: 0, 2: 45 * 60, 3: 90 * 60, 4: 105 * 60}
SUCCESS_TACKLE = ("Won", "Success In Play", "Success Out")


def _mmss(value: str) -> int:
    """'54:45' -> segundos."""
    m, s = value.split(":")
    return int(m) * 60 + int(s)


def period_offsets(events: pd.DataFrame) -> Dict[int, int]:
    """Segundos de jogo decorridos antes de cada período, usando os eventos 'Half End'.

    O relógio do StatsBomb não reinicia entre períodos (2º tempo começa em 45:00),
    então os acréscimos do 1º tempo não podem ser somados pelo relógio.
    """
    ends = events[events["type"] == "Half End"].groupby("period")[["minute", "second"]].first()
    offsets, total = {}, 0
    for period in sorted(ends.index):
        offsets[int(period)] = total
        length = int(ends.loc[period, "minute"]) * 60 + int(ends.loc[period, "second"]) \
            - PERIOD_START_CLOCK[int(period)]
        total += length
    offsets[max(offsets) + 1] = total  # marca o fim da partida
    return offsets


def match_duration_minutes(match_id: int) -> float:
    """Duração da partida (minutos de jogo, somando os períodos)."""
    return max(period_offsets(get_match_events(match_id)).values()) / 60.0


def minutes_played(match_id: int) -> Dict[str, float]:
    """Minutos jogados por jogador, a partir dos intervalos de posição em sb.lineups()."""
    events = get_match_events(match_id)
    offsets = period_offsets(events)
    end_total = max(offsets.values())
    result = {}
    for team_df in get_lineups(match_id).values():
        for _, p in team_df.iterrows():
            seconds = 0
            for pos in p["positions"]:
                start = offsets[pos["from_period"]] + _mmss(pos["from"]) - PERIOD_START_CLOCK[pos["from_period"]]
                if pos["to"] is None:
                    end = end_total
                else:
                    end = offsets[pos["to_period"]] + _mmss(pos["to"]) - PERIOD_START_CLOCK[pos["to_period"]]
                seconds += end - start
            result[p["player_name"]] = round(seconds / 60.0, 1)
    return result


def player_table(match_id: int) -> pd.DataFrame:
    """Estatísticas de todos os jogadores da escalação (uma linha por jogador)."""
    ev = get_match_events(match_id)
    by_player = ev[ev["player"].notna()]

    def count(mask: pd.Series) -> pd.Series:
        return by_player[mask.loc[by_player.index]].groupby("player").size()

    passes = ev["type"] == "Pass"
    shots = ev["type"] == "Shot"
    tackles = (ev["type"] == "Duel") & (ev["duel_type"] == "Tackle")
    cards = ev["foul_committed_card"].notna() | ev["bad_behaviour_card"].notna()
    rows = []
    minutes = minutes_played(match_id)
    for team, df in get_lineups(match_id).items():
        for name in df["player_name"]:
            rows.append({"jogador": name, "time": team, "minutos": minutes[name]})
    table = pd.DataFrame(rows).set_index("jogador")
    table["passes"] = count(passes)
    table["passes_certos"] = count(passes & ev["pass_outcome"].isna())
    table["finalizacoes"] = count(shots)
    table["gols"] = count(shots & (ev["shot_outcome"] == "Goal"))
    table["assistencias"] = count(passes & (ev["pass_goal_assist"] == True))  # noqa: E712
    table["desarmes"] = count(tackles)
    table["desarmes_ganhos"] = count(tackles & ev["duel_outcome"].isin(SUCCESS_TACKLE))
    table["cartoes"] = count(cards)
    cols = [c for c in table.columns if c not in ("time", "minutos")]
    table[cols] = table[cols].fillna(0).astype(int)
    return table.reset_index()


def find_player(match_id: int, name: str) -> str:
    """Resolve um nome (ou parte dele, sem acento/maiúsculas) para o nome exato da escalação.

    Lança KeyError se não houver correspondência ou se for ambíguo.
    """
    candidates = {}
    for df in get_lineups(match_id).values():
        for _, p in df.iterrows():
            candidates[p["player_name"]] = [p["player_name"], p["player_nickname"] if isinstance(p["player_nickname"], str) else ""]
    target = normalize(name)
    exact = [n for n, keys in candidates.items() if target in [normalize(k) for k in keys]]
    hits = exact or [n for n, keys in candidates.items() if any(target in normalize(k) for k in keys)]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise KeyError("jogador não encontrado: {}".format(name))
    raise KeyError("nome ambíguo '{}': {}".format(name, "; ".join(hits)))


def player_profile(match_id: int, name: str) -> Dict[str, object]:
    """Perfil de um jogador (dict serializável em JSON), sem LLM."""
    canonical = find_player(match_id, name)
    row = player_table(match_id).set_index("jogador").loc[canonical]
    out = {"jogador": canonical}
    out.update({k: (v.item() if hasattr(v, "item") else v) for k, v in row.items()})
    return out


# ---------------------------------------------------------------- consulta de eventos (tools do agente)
METRICS = {
    "passes": lambda ev: ev["type"] == "Pass",
    "finalizacoes": lambda ev: ev["type"] == "Shot",
    "gols": lambda ev: ev["shot_outcome"] == "Goal",
    "desarmes": lambda ev: (ev["type"] == "Duel") & (ev["duel_type"] == "Tackle"),
    "faltas": lambda ev: ev["type"] == "Foul Committed",
    "cartoes": lambda ev: ev["foul_committed_card"].notna() | ev["bad_behaviour_card"].notna(),
}


def event_ranking(match_id: int, metric: str, period: int = 0, top: int = 5) -> Dict[str, object]:
    """Total e ranking por jogador de uma métrica de eventos, opcionalmente num período.

    `period` 0 = partida toda; 1 = primeiro tempo; 2 = segundo tempo. Empates no topo
    são todos listados (campo `lideres`).
    """
    if metric not in METRICS:
        raise KeyError("métrica inválida: {} (use {})".format(metric, ", ".join(METRICS)))
    ev = get_match_events(match_id)
    if period:
        ev = ev[ev["period"] == period]
    counts = ev[METRICS[metric](ev) & ev["player"].notna()].groupby("player").size()
    counts = counts.sort_values(ascending=False, kind="mergesort")
    teams = ev.dropna(subset=["player"]).drop_duplicates("player").set_index("player")["team"]
    ranking = [{"jogador": p, "time": teams[p], "quantidade": int(n)}
               for p, n in counts.head(top).items()]
    leaders = [p for p, n in counts.items() if n == counts.iloc[0]] if len(counts) else []
    return {"metrica": metric, "periodo": period or "partida toda",
            "total": int(counts.sum()), "lideres": leaders, "ranking": ranking}


COMPARE_LABELS = {
    "minutos": "minutos jogados", "passes": "passes", "passes_certos": "passes certos",
    "finalizacoes": "finalizações", "gols": "gols", "assistencias": "assistências",
    "desarmes": "desarmes", "desarmes_ganhos": "desarmes ganhos", "cartoes": "cartões",
}


def compare_players(match_id: int, name_a: str, name_b: str) -> Dict[str, object]:
    """Perfis lado a lado de dois jogadores, com frases de comparação geradas em código."""
    a, b = player_profile(match_id, name_a), player_profile(match_id, name_b)
    sentences = []
    for key, label in COMPARE_LABELS.items():
        va, vb = a[key], b[key]
        if va == vb:
            sentences.append("{}: empate ({} para ambos)".format(label, va))
        else:
            hi, lo = (a, b) if va > vb else (b, a)
            sentences.append("{}: {} tem mais ({} contra {} de {})".format(
                label, hi["jogador"], hi[key], lo[key], lo["jogador"]))
    return {"jogador_a": a, "jogador_b": b, "frases_de_comparacao": sentences}
