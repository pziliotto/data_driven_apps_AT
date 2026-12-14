"""API FastAPI: sumarização, perfil de jogador e narração (modelos Pydantic)."""
from enum import Enum
from typing import List

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import llm
from app.data import find_match
from app.stats import player_profile

app = FastAPI(title="AT Futebol", description="Dados: StatsBomb Open Data")


class Style(str, Enum):
    """Estilos de narração."""
    formal = "formal"
    humoristico = "humoristico"
    tecnico = "tecnico"


class MatchRequest(BaseModel):
    match_id: int = Field(..., description="ID da partida no StatsBomb")


class PlayerRequest(MatchRequest):
    player_name: str = Field(..., min_length=2, description="Nome (ou parte) do jogador")


class NarrationRequest(MatchRequest):
    style: Style = Field(..., description="formal, humoristico ou tecnico")


class MatchInfo(BaseModel):
    match_id: int
    home_team: str
    away_team: str
    home_score: int
    away_score: int


class TextResponse(MatchInfo):
    text: str
    validated: bool = Field(..., description="Texto aprovado na validação contra os dados")
    issues: List[str] = Field(..., description="Problemas encontrados se não validado")
    attempts: int


class NarrationResponse(TextResponse):
    style: Style


class PlayerProfile(BaseModel):
    jogador: str
    time: str
    minutos: float
    passes: int
    passes_certos: int
    finalizacoes: int
    gols: int
    assistencias: int
    desarmes: int
    desarmes_ganhos: int
    cartoes: int


def _info(match_id: int) -> MatchInfo:
    try:
        return MatchInfo(**{k: v for k, v in find_match(match_id).items()
                            if k in MatchInfo.model_fields})
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc.args[0]))


def _llm_call(fn, *args):
    try:
        return fn(*args)
    except RuntimeError as exc:  # chave ausente
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:  # falha do provedor de LLM
        raise HTTPException(status_code=502, detail="falha ao chamar a LLM: {}".format(exc))


@app.post("/match_summary", response_model=TextResponse)
def match_summary(req: MatchRequest) -> TextResponse:
    """Sumarização textual da partida (LLM sobre eventos extraídos por pandas)."""
    info = _info(req.match_id)
    result = _llm_call(llm.summarize_match, req.match_id)
    return TextResponse(**info.model_dump(), **result)


@app.post("/player_profile", response_model=PlayerProfile)
def player_profile_endpoint(req: PlayerRequest) -> PlayerProfile:
    """Perfil estatístico de um jogador (pandas, sem LLM)."""
    _info(req.match_id)
    try:
        return PlayerProfile(**player_profile(req.match_id, req.player_name))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc.args[0]))


@app.post("/match_narration", response_model=NarrationResponse)
def match_narration(req: NarrationRequest) -> NarrationResponse:
    """Narração da partida no estilo escolhido (complementar ao enunciado, ver DECISOES D7)."""
    info = _info(req.match_id)
    result = _llm_call(llm.narrate_match, req.match_id, req.style.value)
    return NarrationResponse(**info.model_dump(), style=req.style, **result)
