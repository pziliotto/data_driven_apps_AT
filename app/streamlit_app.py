"""Interface Streamlit: partida por seleção encadeada ou ID, eventos com filtros, perfis, gráficos, comparação, resumo, narração e agente."""
import sys
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import agent as agent_module  # noqa: E402
from app import llm  # noqa: E402
from app.data import find_match, list_competitions, list_matches  # noqa: E402
from app.stats import (COMPARE_LABELS, compare_players, narration_events,  # noqa: E402
                       player_profile, player_table)

DEFAULT_MATCH_ID = 3857259
DEFAULT_COMPETITION = "FIFA World Cup"
DEFAULT_SEASON = "2022"
MANUAL = "Informar ID manualmente"
DEPENDENT_KEYS = ("chat", "profile_player", "cmp_a", "cmp_b")
STYLE_LABELS = {"formal": "Formal", "humoristico": "Humorístico", "tecnico": "Técnico"}
METRIC_COLUMNS = ["passes", "passes_certos", "finalizacoes", "gols", "assistencias",
                  "desarmes", "desarmes_ganhos", "cartoes", "minutos"]

st.set_page_config(page_title="AT Futebol", layout="wide")


@st.cache_data(show_spinner="Buscando a partida (a primeira busca pode levar ~30 s)...")
def load_info(match_id: int) -> dict:
    return find_match(match_id)


@st.cache_data(show_spinner="Gerando texto com a LLM...")
def generate(kind: str, match_id: int, style: str = "") -> dict:
    if kind == "summary":
        return llm.summarize_match(match_id)
    return llm.narrate_match(match_id, style)


@st.cache_resource
def load_agent(match_id: int):
    return agent_module.build_agent(match_id)


def show_text(result: dict) -> None:
    """Exibe o texto gerado; avisa se não passou na validação."""
    if not result["validated"]:
        st.warning("Texto NÃO validado contra os dados. Problemas: " + "; ".join(result["issues"]))
    st.write(result["text"])


def tab_events(match_id: int) -> None:
    events = narration_events(match_id)
    c1, c2, c3 = st.columns(3)
    kinds = c1.multiselect("Tipo de evento", sorted(events["tipo"].unique()), default=["Gol", "Cartão"])
    teams = c2.multiselect("Time", sorted(events["time"].unique()), default=sorted(events["time"].unique()))
    periods = c3.multiselect("Período", [1, 2], default=[1, 2])
    mask = events["tipo"].isin(kinds) & events["time"].isin(teams) & events["periodo"].isin(periods)
    st.caption("{} eventos".format(int(mask.sum())))
    st.dataframe(events[mask], hide_index=True)


def tab_stats(match_id: int) -> None:
    table = player_table(match_id)
    c1, c2, c3 = st.columns(3)
    metric = c1.selectbox("Métrica", METRIC_COLUMNS)
    team = c2.selectbox("Time", ["Todos"] + sorted(table["time"].unique()))
    top = c3.slider("Quantos jogadores", 3, 20, 10)
    view = table if team == "Todos" else table[table["time"] == team]
    view = view[view["minutos"] > 0].sort_values(metric, ascending=False).head(top)
    fig = px.bar(view, x=metric, y="jogador", color="time", orientation="h",
                 title="Top {} — {}".format(top, metric))
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig)
    st.caption("Tabela interativa (clique no cabeçalho para ordenar; só jogadores com minutos > 0)")
    st.dataframe(table[table["minutos"] > 0], hide_index=True)


def tab_profile(match_id: int) -> None:
    table = player_table(match_id)
    name = st.selectbox("Jogador", table["jogador"].tolist(), key="profile_player")
    st.json(player_profile(match_id, name))
    st.dataframe(table[table["jogador"] == name], hide_index=True)


def tab_compare(match_id: int) -> None:
    names = player_table(match_id).query("minutos > 0")["jogador"].tolist()
    c1, c2 = st.columns(2)
    a = c1.selectbox("Jogador A", names, index=0, key="cmp_a")
    b = c2.selectbox("Jogador B", names, index=min(1, len(names) - 1), key="cmp_b")
    if a == b:
        st.info("Escolha dois jogadores diferentes.")
        return
    result = compare_players(match_id, a, b)
    pa, pb = result["jogador_a"], result["jogador_b"]
    frame = pd.DataFrame({"métrica": [COMPARE_LABELS[k] for k in COMPARE_LABELS],
                          a: [pa[k] for k in COMPARE_LABELS], b: [pb[k] for k in COMPARE_LABELS]})
    st.dataframe(frame, hide_index=True)
    long = frame[frame["métrica"] != "minutos jogados"].melt("métrica", var_name="jogador", value_name="valor")
    st.plotly_chart(px.bar(long, x="métrica", y="valor", color="jogador", barmode="group"))
    st.write("\n".join("- " + s for s in result["frases_de_comparacao"]))


def tab_agent(match_id: int) -> None:
    st.caption("Ex.: Quem deu mais passes na partida? / Qual jogador teve mais finalizações no primeiro tempo?")
    history = st.session_state.setdefault("chat", {}).setdefault(match_id, [])
    for item in history:
        with st.chat_message(item["role"]):
            st.write(item["content"])
            if item.get("steps"):
                with st.expander("Ferramentas usadas"):
                    st.json(item["steps"])
    question = st.chat_input("Pergunte sobre a partida")
    if question:
        history.append({"role": "user", "content": question})
        try:
            out = agent_module.ask(match_id, question, load_agent(match_id))
            content = out["answer"]
            if not out["validated"]:
                content += "\n\n⚠️ Resposta não validada contra os dados: " + "; ".join(out["issues"])
            history.append({"role": "assistant", "content": content, "steps": out["steps"]})
        except Exception as exc:  # falha do provedor de LLM (ex.: limite de uso)
            history.append({"role": "assistant", "content": "Erro ao consultar a LLM: {}".format(exc)})
        st.rerun()


@st.cache_data(show_spinner="Carregando campeonatos...")
def load_competitions() -> pd.DataFrame:
    return list_competitions()[["competition_id", "season_id", "competition_name", "season_name"]]


@st.cache_data(show_spinner="Carregando partidas...")
def load_matches(competition_id: int, season_id: int) -> pd.DataFrame:
    cols = ["match_id", "match_date", "home_team", "away_team", "home_score", "away_score"]
    return list_matches(competition_id, season_id)[cols].sort_values(["match_date", "match_id"])


def match_label(row: pd.Series) -> str:
    """Rótulo 'Casa x Visitante (data)', com placar quando existir nos dados."""
    sep = " x "
    if pd.notna(row["home_score"]) and pd.notna(row["away_score"]):
        sep = " {} x {} ".format(int(row["home_score"]), int(row["away_score"]))
    return "{}{}{} ({})".format(row["home_team"], sep, row["away_team"], row["match_date"])


def _default_index(options: list, wanted: str) -> int:
    return options.index(wanted) if wanted in options else 0


def pick_match_id() -> Optional[int]:
    """Barra lateral: 3 seletores encadeados ou ID manual. Devolve o match_id (ou None)."""
    sb_ = st.sidebar
    sb_.header("Partida")
    mode = sb_.radio("Como escolher", ["Selecionar", MANUAL], label_visibility="collapsed")
    if mode == MANUAL:
        return int(sb_.number_input("ID da partida (StatsBomb)", value=DEFAULT_MATCH_ID, step=1))
    try:
        comps = load_competitions()
        names = sorted(comps["competition_name"].unique())
        comp = sb_.selectbox("Campeonato", names, index=_default_index(names, DEFAULT_COMPETITION))
        sub = comps[comps["competition_name"] == comp]
        seasons = sub["season_name"].tolist()
        season = sb_.selectbox("Temporada", seasons, index=_default_index(seasons, DEFAULT_SEASON))
        ids = sub[sub["season_name"] == season].iloc[0]
        matches = load_matches(int(ids["competition_id"]), int(ids["season_id"]))
    except Exception as exc:  # rede / API indisponível
        sb_.warning("Não foi possível carregar as listas: {}. Use \"{}\".".format(exc, MANUAL))
        return None
    if matches.empty:
        sb_.warning("Nenhuma partida encontrada para esse campeonato e temporada.")
        return None
    labels = {int(r["match_id"]): match_label(r) for _, r in matches.iterrows()}
    ids_list = list(labels)
    default = ids_list.index(DEFAULT_MATCH_ID) if DEFAULT_MATCH_ID in labels else 0
    return int(sb_.selectbox("Partida", ids_list, index=default, format_func=labels.get,
                             key="match_choice_{}_{}".format(ids["competition_id"], ids["season_id"])))


def reset_if_match_changed(match_id: int) -> None:
    """Limpa o estado que depende da partida anterior."""
    if st.session_state.get("current_match") not in (None, match_id):
        for key in DEPENDENT_KEYS:
            st.session_state.pop(key, None)
    st.session_state["current_match"] = match_id


def main() -> None:
    st.title("Análise de partidas de futebol")
    match_id = pick_match_id()
    if match_id is None:
        return
    st.sidebar.caption("match_id: **{}**".format(match_id))
    reset_if_match_changed(match_id)
    try:
        info = load_info(match_id)
    except KeyError:
        st.error("Partida não encontrada nos dados abertos.")
        return
    st.subheader("{} {} x {} {}".format(info["home_team"], info["home_score"],
                                        info["away_score"], info["away_team"]))
    st.caption("{} {} — {}".format(info["competition"], info["season"], info["match_date"]))

    tabs = st.tabs(["Eventos", "Estatísticas", "Perfil do jogador", "Comparação",
                    "Resumo", "Narração", "Agente"])
    with tabs[0]:
        tab_events(match_id)
    with tabs[1]:
        tab_stats(match_id)
    with tabs[2]:
        tab_profile(match_id)
    with tabs[3]:
        tab_compare(match_id)
    with tabs[4]:
        if st.button("Gerar resumo"):
            try:
                show_text(generate("summary", match_id))
            except Exception as exc:
                st.error("Erro ao consultar a LLM: {}".format(exc))
    with tabs[5]:
        style = st.radio("Estilo", list(STYLE_LABELS), format_func=STYLE_LABELS.get, horizontal=True)
        if st.button("Gerar narração"):
            try:
                show_text(generate("narration", match_id, style))
            except Exception as exc:
                st.error("Erro ao consultar a LLM: {}".format(exc))
    with tabs[6]:
        tab_agent(match_id)
    st.caption("Dados: StatsBomb Open Data")


main()
