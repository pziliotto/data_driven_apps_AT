"""Etapa 5: endpoints via TestClient (chamadas reais à LLM)."""
import pytest
from fastapi.testclient import TestClient

from app.api import app

client = TestClient(app)


def test_player_profile(match_id):
    r = client.post("/player_profile", json={"match_id": match_id, "player_name": "Aleksandar Mitrović"})
    assert r.status_code == 200
    assert r.json()["jogador"] == "Aleksandar Mitrović"


def test_player_profile_nao_encontrado(match_id):
    r = client.post("/player_profile", json={"match_id": match_id, "player_name": "zzzz"})
    assert r.status_code == 404


def test_entrada_invalida_422():
    assert client.post("/match_summary", json={"match_id": "abc"}).status_code == 422
    assert client.post("/match_narration", json={"match_id": 1, "style": "x"}).status_code == 422


def test_partida_inexistente_404():
    assert client.post("/match_summary", json={"match_id": 1}).status_code == 404


@pytest.mark.llm
def test_match_summary(match_id, info):
    r = client.post("/match_summary", json={"match_id": match_id})
    body = r.json()
    assert r.status_code == 200 and body["validated"]
    assert (body["home_score"], body["away_score"]) == (info["home_score"], info["away_score"])
