# AT — Análise de Partidas de Futebol

Aplicação de análise de partidas de futebol com duas abordagens **independentes**, que cobrem as mesmas funcionalidades:

- **FastAPI + LLM** (`app/api.py`): perfil de jogador, sumarização e narração (3 estilos).
- **Streamlit + LangChain** (`app/streamlit_app.py` + `app/agent.py`): interface com seleção de partida, filtros, gráficos, comparação de jogadores e agente ReAct que responde perguntas sobre a partida.

Princípio de projeto: **todas as estatísticas saem de pandas** (`app/stats.py`). A LLM só **redige texto** a partir dos dados fornecidos no prompt, e o texto passa por uma **validação automática** (`app/validation.py`) contra os dados. O que foi e o que não foi verificado está em [`docs/VERIFICACAO.md`](docs/VERIFICACAO.md).

**Dados: StatsBomb Open Data** (via `statsbombpy`).

## Estrutura

```
app/    data.py (statsbombpy) · stats.py (pandas) · llm.py · validation.py · api.py · agent.py · streamlit_app.py
docs/   fontes, VERIFICACAO.md, DECISOES.md, COMMITS_SUGERIDOS.md
tests/  testes com a partida fixa (match_id 3857259, ver docs/DECISOES.md)
```

## Setup

```
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # Linux/macOS: cp .env.example .env  (depois preencha GROQ_API_KEY)
```
`requirements.txt` foi gerado do ambiente realmente usado (Python 3.12.10). A chave da Groq fica em `.env` (ignorado pelo git). O modelo padrão é `openai/gpt-oss-120b`; pode ser trocado com `GROQ_MODEL` no `.env`.

## Executar
**API** (documentação interativa em http://localhost:8000/docs):
```
uvicorn app.api:app --port 8000
```
Endpoints (todos `POST`, entrada e saída validadas por Pydantic): `/match_summary`, `/player_profile` e `/match_narration` (**complementar** ao enunciado, ver `docs/DECISOES.md` D7).

**Streamlit** (http://localhost:8501):
```
streamlit run app/streamlit_app.py
```
Na barra lateral a partida é escolhida em três seletores encadeados (Campeonato → Temporada → Partida, listas vindas do `statsbombpy`; abre em Cameroon x Serbia, Copa do Mundo 2022) ou pela opção "Informar ID manualmente". Abas: Eventos (filtros), Estatísticas (gráfico de barras + tabela interativa), Perfil do jogador, Comparação, Resumo, Narração e Agente.
A primeira busca dos dados de uma partida leva ~30 s (o StatsBomb não tem busca por `match_id`; ver D2). Só a partida fixa (Cameroon x Serbia) e a Copa de 2018 foram exercitadas nos testes; outros campeonatos usam o mesmo código, mas não foram verificados.

**Testes:** `pytest -m "not llm"` (sem LLM) e `pytest -m llm` (chama a LLM e usa cota da Groq).

## Exemplos reais
Todos os exemplos abaixo são saídas de execuções reais com a partida **3857259 — Cameroon 3 x 3 Serbia** (Copa do Mundo 2022, 2022-11-28; placar lido de `sb.matches()`).

### `POST /player_profile` (sem LLM) — resposta HTTP real
Entrada: `{"match_id": 3857259, "player_name": "Aleksandar Mitrović"}`

```json
{"jogador":"Aleksandar Mitrović","time":"Serbia","minutos":103.4,"passes":22,"passes_certos":18,"finalizacoes":7,"gols":1,"assistencias":0,"desarmes":2,"desarmes_ganhos":2,"cartoes":0}
```

### `/match_summary` — saída real de `summarize_match(3857259)`

Modelo `openai/gpt-oss-120b`, temperatura 0.2 (validated: **true**, tentativas: 1). O endpoint devolve esse texto junto com `match_id`, times, placar, `validated`, `issues` e `attempts`.

> Cameroon e Serbia empataram em 3 a 3; Jean‑Charles Castelletto abriu o placar para o Cameroon aos 28:07, enquanto Strahinja Pavlović (assistência de Dušan Tadić) e Sergej Milinković‑Savić (assistência de Andrija Živković) deram a vantagem à Serbia, que se ampliou com Aleksandar Mitrović (assistência de Andrija Živković) aos 52:26. No segundo tempo, Vincent Paté Aboubakar (assistência de Jean‑Charles Castelletto) e Jean‑Eric Maxim Choupo‑Moting (assistência de Vincent Paté Aboubakar) marcaram para o Cameroon, completando o placar. Amarelos foram mostrados a Nicolas Alexis Julio N'Koulou Ndoubena (23:18), Christian Mougang Bassogog (29:38), Luka Jović (48:35) e Nikola Milenković (92:53). As substituições incluíram a entrada de Vincent Paté Aboubakar (54:39) e Stefan Mitrović (55:25), além de mudanças posteriores como a de Christian Mougang Bassogog (66:59) e a de Filip Đuričić (90:53).

Gerado antes da rodada 3 (formato de contexto anterior, sem seções rotuladas). Conferido contra os dados: gols, autores, assistências, cartões e minutos conferem. Imprecisão: "deram a vantagem à Serbia, que se ampliou" é redação vaga; a lista de substituições é parcial (citada como "incluíram").

### `/match_narration`, estilo `formal` — saída real de `narrate_match(3857259, "formal")`

Modelo `openai/gpt-oss-120b`, código da rodada 3 (validated: **true**, tentativas: 1). Uma única geração por estilo, sem escolher entre textos.

> A partida entre Cameroon e Serbia iniciou‑se com pressão de ambas as equipes. Aos 05:38, Aleksandar Mitrović (Serbia) tentou de fora, mas a bola foi para fora; logo depois, aos 10:02, o mesmo atacante acertou a trave. Nos minutos seguintes, Pierre Kunde Malong (Cameroon) teve duas oportunidades, uma defendida pelo goleiro adversário (18:37) e outra bloqueada por um defensor (19:31).
>
> O primeiro gol ocorreu aos 28:07, quando Jean‑Charles Castelletto (Cameroon) converteu em jogada normal, abrindo o placar 1‑0. Um minuto depois, Nicolas Alexis Julio N'Koulou Ndoubena (Cameroon) recebeu cartão amarelo (23:18) e, aos 28:06, teve seu chute bloqueado por um defensor.
>
> No primeiro tempo, a Serbia respondeu com Strahinja Pavlović (45:22) marcando após assistência de Dušan Tadić, igualando 1‑1. Dois minutos depois, Sergej Milinković‑Savić (47:52) ampliou para 1‑2, com assistência de Andrija Živković. Luka Jović (Serbia) recebeu cartão amarelo (48:35). O primeiro tempo terminou com o placar 1‑2.
>
> No segundo tempo, a substituição de Martin Hongla Yma II por Vincent Paté Aboubakar (54:39) precedeu o gol de Aleksandar Mitrović (52:26), que completou 1‑3 após assistência de Andrija Živković. Aos 59:40, Aboubakar teve chute bloqueado; porém, aos 62:52, marcou o primeiro gol de Cameroon (2‑3) com assistência de Castelletto. Três minutos depois, Karl Brillant Toko Ekambi (Cameroon) disparou, mas o goleiro adversário defendeu (61:53).
>
> A reação camaronense continuou: aos 65:25, Jean‑Eric Maxim Choupo‑Moting (Cameroon) converteu, igualando 3‑3 após assistência de Aboubakar. As substituições subsequentes incluíram a entrada de Nemanja Radonjić (Serbia, 77:41) e a saída de Andrija Živković.
>
> Nos minutos finais, Nikola Milenković (Serbia) recebeu cartão amarelo (92:53). Chutes de falta e de jogada normal foram registrados, como o de Georges‑Kévin Nkoudou Mbida (Cameroon, 94:08) defendido pelo goleiro. O árbitro encerrou a partida com o placar final 3‑3.

**Desvios encontrados (texto aprovado pelo validador):** (1) "Um minuto depois" do gol de 28:07 situa o cartão de 23:18, que é anterior; (2) diz que a substituição das 54:39 "precedeu" o gol de Mitrović das 52:26, mas o gol veio antes; (3) chama o gol de Aboubakar (62:52) de "primeiro gol de Cameroon", mas foi o segundo (o primeiro foi de Castelletto, 28:07); (4) "Três minutos depois" do gol das 62:52 coloca o chute de 61:53, que é anterior; (5) "o árbitro encerrou a partida" não está nos dados; (6) "atacante" e "reação camaronense" são interpretação. A confusão entre falta e substituição e a tradução "Camarões" da rodada anterior não ocorreram nesta execução.

### `/match_narration`, estilo `humoristico` — saída real de `narrate_match(3857259, "humoristico")`

Modelo `openai/gpt-oss-120b`, código da rodada 3 (validated: **true**, tentativas: 3). Uma única geração por estilo, sem escolher entre textos.

> A partida começou com o relógio marcando 05:38 e Aleksandar Mitrović já tentava acertar o alvo, mas a bola foi para fora. Pouco depois, aos 10:02, o mesmo atacante acertou a trave, enquanto Filip Kostić mandou a bola para fora aos 10:14. O primeiro susto real veio aos 15:11, quando Nicolas Alexis Julio N'Koulou Ndoubena chutou para fora, mas o clima esquentou em 23:18 com o primeiro cartão amarelo, também para Ndoubena, por falta cometida.
>
> O primeiro gol saiu aos 28:07, quando Jean-Charles Castelletto balançou as redes e colocou o Cameroon na frente (Cameroon 1 x Serbia 0). Quase na hora do intervalo, Strahinja Pavlović respondeu aos 45:22, assistência de Dušan Tadić, e logo em seguida, aos 47:52, Sergej Milinković-Savić ampliou o placar com passe de Andrija Živković (Cameroon 1 x Serbia 2). Luka Jović recebeu o terceiro amarelo aos 48:35.
>
> No segundo tempo, a festa continuou: Aleksandar Mitrović fez 52:26, novamente com assistência de Andrija Živković, levando a partida a 3 a 1 (Cameroon 1 x Serbia 3). As substituições começaram a mudar o cenário: Vincent Paté Aboubakar entrou aos 54:39 e, aos 62:52, marcou o primeiro gol do Cameroon, assistência de Castelletto (Cameroon 2 x Serbia 3). Três minutos depois, Jean‑Eric Maxim Choupo‑Moting completou a virada, recebendo passe de Aboubakar (Cameroon 3 x Serbia 3).
>
> Entre chutes bloqueados, faltas e mais cartões (Nikola Milenković amarelo aos 92:53), o jogo terminou em alta pontuação, com ambos os lados trocando gols, cartões e substituições como quem troca figurinhas.

**Desvios encontrados (texto aprovado pelo validador; 3 tentativas):** (1) chama o gol de Aboubakar (62:52) de "primeiro gol do Cameroon", mas foi o segundo; (2) "completou a virada" é interpretação (o jogo foi de 1 x 3 para 3 x 3); (3) "o mesmo atacante" não consta nos dados. Os cartões (primeiro e terceiro amarelos), os placares parciais e os horários citados conferem.

### `/match_narration`, estilo `tecnico` — saída real de `narrate_match(3857259, "tecnico")`

Modelo `openai/gpt-oss-120b`, código da rodada 3 (validated: **true**, tentativas: 3). Uma única geração por estilo, sem escolher entre textos.

> **1º tempo**
> A partida começou com chances de ambos os lados. Aos 05:38, Aleksandar Mitrović tentou, mas a bola foi para fora. Em seguida, aos 10:02, o mesmo atacante acertou a trave, enquanto Filip Kostić mandou a bola para fora aos 10:14. O primeiro cartão amarelo saiu aos 23:18 para Nicolas Alexis Julio N'Koulou Ndoubena (Cameroon) por falta cometida, e, poucos minutos depois, aos 28:06, o mesmo jogador teve um chute bloqueado por um defensor. Um minuto depois, Jean‑Charles Castelletto abriu o placar aos 28:07, gol de jogada normal, colocando o Cameroon na frente (Cameroon 1 x Serbia 0).
>
> Logo após, Strahinja Pavlović (Serbia) empatou aos 45:22, gol de jogada normal com assistência de Dušan Tadić (Serbia 1 x Cameroon 1). Dois minutos depois, Sergej Milinković‑Savić (Serbia) fez o segundo gol serbio aos 47:52, de jogada normal, assistência de Andrija Živković, ampliando para Serbia 2 x Cameroon 1. No mesmo período, Luka Jović recebeu o segundo cartão amarelo aos 48:35 (Serbia) por mau comportamento.
>
> **2º tempo**
> A primeira substituição ocorreu aos 54:39, quando Martin Hongla Yma II saiu e entrou Vincent Paté Aboubakar (Cameroon). Pouco depois, aos 52:26, Aleksandar Mitrović (Serbia) marcou o terceiro gol serbio, de jogada normal, assistência de Andrija Živković (Serbia 3 x Cameroon 1).
>
> A reação camaronense veio aos 62:52, quando Vincent Paté Aboubakar, já em campo, recebeu passe de Castelletto e converteu de jogada normal, reduzindo para Cameroon 2 x Serbia 3. Três minutos depois, aos 65:25, Jean‑Eric Maxim Choupo‑Moting completou o placar camaronês, gol de jogada normal com assistência de Aboubakar, terminando o jogo em empate (Cameroon 3 x Serbia 3).
>
> Outras ocorrências marcaram o segundo tempo: chutes bloqueados de Aboubakar (59:40) e de Mitrović (75:52), além de tentativas de Nikola Milenković (69:58, muito desviado) e de Sergej Milinković‑Savić (77:24, para fora). O último cartão amarelo foi exibido aos 92:53 para Nikola Milenković (Serbia) por falta cometida. Substituições adicionais incluíram a entrada de Stefan Mitrović (Serbia) aos 55:25, a saída de Andrija Živković e a entrada de Nemanja Radonjić aos 77:41, entre outras trocas que fecharam a partida.

**Desvios encontrados (texto aprovado pelo validador; 3 tentativas):** (1) "Um minuto depois" do chute das 28:06 para o gol das 28:07 (a diferença é de 1 segundo); (2) diz que Jović recebeu "o segundo cartão amarelo" (48:35), mas foi o terceiro da partida (antes: Ndoubena 23:18 e Bassogog 29:38; Bassogog não é citado); (3) escreve "Pouco depois, aos 52:26" depois da substituição de 54:39, mas o gol é anterior; (4) inclui o chute de Mitrović das 75:52 entre os "bloqueados", mas nos dados foi defendido pelo goleiro; (5) "reação camaronense" é interpretação. Placares parciais, autores e assistências dos gols conferem.

### Agente ReAct (Streamlit, aba Agente) — saídas reais

Modelo `openai/gpt-oss-120b`. Conferido contra pandas/eventos crus: Saša Lukić lidera em passes (72); Mitrović e Kunde Malong empatam com 4 finalizações no 1º tempo; a comparação bate com a tabela de jogadores. Em outra execução do mesmo modelo a resposta da comparação listou "cartões (empate em 0)" sob o nome de Tadić e foi reprovada pelo validador: o agente varia entre execuções.

**Pergunta:** Quem deu mais passes na partida?

**Resposta (validated: true):**

> Saša Lukić deu mais passes na partida, com 72 passes.

**Ferramenta chamada:** `consultar_eventos(metrica='passes', periodo=0, top=5)`

**Pergunta:** Qual jogador teve mais finalizações no primeiro tempo?

**Resposta (validated: true):**

> No primeiro tempo, os líderes em finalizações foram Aleksandar Mitrović e Pierre Kunde Malong, cada um com 4 finalizações.

**Ferramenta chamada:** `consultar_eventos(metrica='finalizacoes', periodo=1, top=5)`

**Pergunta:** Compare Aleksandar Mitrović e Dušan Tadić

**Resposta (validated: true):**

> Aleksandar Mitrović tem mais finalizações (7 vs 0), mais gols (1 vs 0), mais desarmes (2 vs 0) e mais desarmes ganhos (2 vs 0). Dušan Tadić tem mais minutos jogados (103.6 vs 103.4), mais passes (56 vs 22), mais passes certos (40 vs 18), mais assistências (1 vs 0) e empata em cartões (0 vs 0).

**Ferramenta chamada:** `comparar_jogadores(jogador_a='Aleksandar Mitrović', jogador_b='Dušan Tadić')`

## Limitações (leia)
- A validação garante que **placar, nomes, números, horários e quem recebeu cartão** existem nos dados; **não** garante que cada frase atribua o fato ao jogador certo nem que não haja interpretação (ex.: "virada", "atacante"). Textos de LLM são redação, não fonte de estatística: os números oficiais são os de `/player_profile` e das tabelas.
- As narrações e o agente são do `gpt-oss-120b` com o código atual (o resumo é da rodada anterior). As 3 narrações passaram no validador, mas ainda contêm erros de ordem cronológica e de atribuição, listados abaixo de cada texto; o validador não os detecta. Modelos menores (`gpt-oss-20b`) erram mais; ver `docs/VERIFICACAO.md`.
- Texto reprovado na validação após 3 tentativas é devolvido com `validated: false` e a lista de `issues` (a interface mostra um aviso).

## Créditos
Dados: StatsBomb Open Data — https://github.com/statsbomb/open-data
