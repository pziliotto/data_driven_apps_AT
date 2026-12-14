"""Fixtures compartilhadas: partida fixa (docs/DECISOES.md, D1)."""
import pytest

from app.data import find_match, get_lineups, get_match_events

MATCH_ID = 3857259


@pytest.fixture(scope="session")
def match_id():
    return MATCH_ID


@pytest.fixture(scope="session")
def info():
    """Times e placar lidos de sb.matches()."""
    return find_match(MATCH_ID)


@pytest.fixture(scope="session")
def events():
    return get_match_events(MATCH_ID)


@pytest.fixture(scope="session")
def lineups():
    return get_lineups(MATCH_ID)
