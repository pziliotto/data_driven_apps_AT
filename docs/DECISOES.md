# Decisões

## D1 — Partida fixa de teste (etapa 1)
Lida de `sb.matches(competition_id=43, season_id=106)` (statsbombpy 1.22.0), em execução real:

| Campo | Valor |
|---|---|
| match_id | 3857259 |
| Competição / temporada | FIFA World Cup 2022 (competition_id=43, season_id=106) |
| Data | 2022-11-28 |
| Mandante | Cameroon |
| Visitante | Serbia |
| Placar | 3 x 3 |

Motivo: tem muitos gols, cartões, substituições, assistências e desarmes. Inspeção real dos eventos: 3270 eventos, `period` ∈ {1, 2} (sem prorrogação).

## D2 — `find_match` varre as competições
O StatsBomb não tem busca por `match_id`; `find_match` percorre `sb.competitions()` e `sb.matches()`. Primeira chamada por processo levou ~26 s (medido); depois fica em cache. Opção mais simples, mantida.

## D3 — Python
O ambiente usado é Python 3.12.10 (`.venv`). O código evita sintaxe 3.9+ (sem `X | Y`, sem `list[int]`) para manter compatibilidade 3.8+, mas as versões dos pacotes em `requirements.txt` são as realmente instaladas e podem exigir Python mais novo.

## D4 — LLM
Provedor Groq via `langchain-groq` 1.2.1. Modelo `openai/gpt-oss-120b`, escolhido da lista retornada por `Groq().models.list()` em 2026-12-13 (listados também: `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` etc.). Temperatura 0.2. Sobrescrevível por `GROQ_MODEL` no `.env`.

## D5 — Definições das estatísticas
- Passes: `type == "Pass"`; "passes certos": `pass_outcome` vazio (no StatsBomb vazio = completo; valores reais não vazios: `Incomplete`, `Out`, `Unknown`, `Pass Offside`).
- Finalizações: `type == "Shot"`. Gols: `shot_outcome == "Goal"`.
- Desarmes: ver `docs/VERIFICACAO.md` (etapa 4).
- Minutos: tempo de jogo real, não relógio do StatsBomb.
- Tempo dos eventos exibido como relógio mm:ss do StatsBomb (inclui acréscimos; ex.: 45:22 no 1º tempo).

## D6 — Validação pós-LLM e tentativas
Até 3 tentativas; a cada reprovação o motivo é devolvido à LLM. Se todas falharem, o texto vem com `validated: false` e a lista de `issues` (a interface exibe aviso).

## D7 — Endpoint complementar
Conforme `docs/INFO_PROFESSOR.md`: `/match_narration` adicionado à API (complementar ao enunciado).

## D8 — Agente
`langchain.agents.create_agent` (langchain 1.6.0), que executa o laço raciocínio → ferramenta → observação (ReAct com tool calling). Modelo: o mesmo de D4. Um agente por partida; as ferramentas são fechadas sobre o `match_id`.

## D9 — "Comparação" calculada em código
Para evitar erros da LLM em comparações numéricas, a ferramenta devolve frases prontas (ver VERIFICACAO, etapa 8).

## D10 — Configuração de chamada à LLM
`max_tokens=4096`, `reasoning_effort="low"` (modelos gpt-oss pensam antes de responder; com o padrão da API a resposta ficava vazia/truncada). Resposta truncada (`finish_reason == "length"`) ou vazia = reprovada.

## D11 — Termos do StatsBomb traduzidos por tabela fixa
`PT_TERMS` em `app/stats.py` traduz só valores realmente observados nesta partida (`Off T`, `Post`, `Saved`, `Blocked`, `Wayward`, `Open Play`, `Free Kick`, `Yellow Card`, `Foul Committed`, `Bad Behaviour`). Outros valores (ex.: de outras partidas) passam sem tradução.

## D12 — Exemplos do README
Perfil: resposta HTTP real. Resumo e narração: saídas reais do `gpt-oss-120b` (a narração é da etapa 6; o 120b esgotou a cota depois). Agente: `gpt-oss-20b`. Cada exemplo diz qual modelo o gerou.
