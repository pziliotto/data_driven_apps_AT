"""Acesso aos dados abertos da StatsBomb via statsbombpy."""
import warnings
from functools import lru_cache
from typing import Dict, List

import pandas as pd

warnings.filterwarnings("ignore", message=".*credentials.*")
from statsbombpy import sb  # noqa: E402


def list_competitions() -> pd.DataFrame:
    """Competições e temporadas disponíveis."""
    return sb.competitions()


def list_matches(competition_id: int, season_id: int) -> pd.DataFrame:
    """Partidas de uma competição/temporada (times e placar)."""
    return sb.matches(competition_id=competition_id, season_id=season_id)


CARD_COLUMNS = ("foul_committed_card", "bad_behaviour_card")


@lru_cache(maxsize=16)
def get_match_events(match_id: int) -> pd.DataFrame:
    """Retorna os eventos brutos de uma partida (DataFrame do statsbombpy)."""
    events = sb.events(match_id=match_id)
    # o statsbombpy omite colunas sem nenhum valor (ex.: partida sem cartões)
    for col in CARD_COLUMNS:
        if col not in events.columns:
            events[col] = pd.NA
    return events


@lru_cache(maxsize=16)
def get_lineups(match_id: int) -> Dict[str, pd.DataFrame]:
    """Retorna as escalações da partida: {nome do time: DataFrame de jogadores}."""
    return sb.lineups(match_id=match_id)


@lru_cache(maxsize=16)
def find_match(match_id: int) -> Dict[str, object]:
    """Localiza a partida em sb.matches() e devolve times, placar e data.

    Procura em todas as competições disponíveis (o StatsBomb não oferece
    busca direta por match_id).
    """
    comps = sb.competitions()[["competition_id", "season_id"]].drop_duplicates()
    for _, row in comps.iterrows():
        matches = sb.matches(int(row.competition_id), int(row.season_id))
        hit = matches[matches["match_id"] == match_id]
        if not hit.empty:
            m = hit.iloc[0]
            return {
                "match_id": int(m.match_id),
                "competition": str(m.competition),
                "season": str(m.season),
                "match_date": str(m.match_date),
                "home_team": str(m.home_team),
                "away_team": str(m.away_team),
                "home_score": int(m.home_score),
                "away_score": int(m.away_score),
            }
    raise KeyError("match_id não encontrado: {}".format(match_id))


def team_names(match_id: int) -> List[str]:
    """Nomes dos dois times da partida (a partir das escalações)."""
    return list(get_lineups(match_id).keys())


@lru_cache(maxsize=4)
def get_events_raw(match_id: int) -> Dict[str, dict]:
    """Eventos crus (dict, sem passar por DataFrame), usados na verificação cruzada."""
    return sb.events(match_id=match_id, fmt="dict")
