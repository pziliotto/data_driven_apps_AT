# Verificação

## Etapa 1 — dados
- `get_match_events(3857259)` retornou DataFrame com 3270 linhas e 94 colunas (execução real). RESULTADO: OK.
- `find_match(3857259)` leu de `sb.matches()`: Cameroon 3 x 3 Serbia, 2022-11-28. RESULTADO: OK.
- Chaves de `sb.lineups()` == times de `find_match`. RESULTADO: OK (tests/test_data.py).

## Etapa 3 — sumarização
- Gols contados nos eventos (`shot_outcome == "Goal"`, + `Own Goal For`, 0 nesta partida) == placar de `sb.matches()`: Cameroon 3 x 3 Serbia. RESULTADO: OK (`tests/test_summary.py`; `match_header` levanta erro se divergir).
- Gols com assistência: 5 passes com `pass_goal_assist == True`, ligados ao chute por `pass_assisted_shot_id == id` do chute; o gol de Castelletto (28:07) não tem assistência nos dados. Conferido lendo a saída real.
- Texto gerado numa execução real (modelo `openai/gpt-oss-120b`, temperatura 0.2) aprovado na validação (`validated: True`, 2 tentativas: a primeira foi reprovada e reescrita). Li o texto aprovado contra a tabela de eventos: todos os gols, autores, assistências, cartões e minutos citados batem. RESULTADO: OK.
- Validador (`app/validation.py`) testado com casos negativos: placar errado, nome inventado, número ausente nos dados são reprovados. RESULTADO: OK.
- **Limitações do validador (NÃO VERIFICADO):** não verifica a primeira palavra de cada frase, nem se um fato (quem fez o quê) está certo, só se nomes/números/placar existem nos dados. Uma troca de autor de gol entre dois jogadores reais passaria. Por isso o texto aprovado também foi lido manualmente.

## Etapa 4 — perfil do jogador (sem LLM)
Segunda via: eventos crus `sb.events(fmt="dict")`, contados sem pandas (`tests/test_stats.py`).
- Passes, finalizações e desarmes por jogador == contagem nos eventos crus, para todos os 51 jogadores da escalação, e totais iguais. RESULTADO: OK.
- Desarme = evento `type == "Duel"` com `duel_type == "Tackle"` (valores reais de `duel_type`: `Aerial Lost`, `Tackle`). "Desarmes ganhos" = `duel_outcome` em `Won`, `Success In Play`, `Success Out` (valores reais; os demais: `Lost In Play`, `Lost Out`).
- Gols somados == 6 (= 3 + 3 do placar); assistências somadas == nº de passes com `pass_goal_assist`. RESULTADO: OK.
- Cartões somados (colunas `foul_committed_card`/`bad_behaviour_card`) == cartões em `sb.lineups()` (4). RESULTADO: OK. Luka Jović tem 1 cartão e 0 minutos: levou o cartão no banco (`Bad Behaviour`, 48:35), consistente com a escalação.
- Minutos: calculados dos intervalos de posição de `sb.lineups()`, convertidos para tempo de jogo real (o relógio do StatsBomb não reinicia no 2º tempo; o 1º tempo teve 52:23 e o 2º começa em 45:00, então somar pelo relógio erraria). Duração da partida = 103,6 min (soma dos períodos, via eventos `Half End`). Nenhum jogador excede 103,6. RESULTADO: OK.
- Soma dos minutos por time vs 11 × 103,6 = 1139,6: Serbia 1139,4; Cameroon 1137,1. A diferença bate com os eventos `Player Off`/`Player On` (saídas temporárias do campo): Serbia 13 s (Mitrović, 1:28→1:41); Cameroon 152 s (Hongla 13:11→14:53 e Collins 34:24→35:14). RESULTADO: OK.
- Jogadores com minutos > 0: 16 por time (11 titulares + 5 reservas que entraram), contado na tabela real.

## Etapa 5 — API
- `TestClient` (`tests/test_api.py`), com chamadas reais: `/player_profile` 200 para "Aleksandar Mitrović" e 404 para nome inexistente; `/match_summary` 200 com `validated: true` e placar == `sb.matches()`; entradas inválidas (`match_id: "abc"`, `style: "x"`) → 422; `match_id` inexistente → 404. RESULTADO: OK.

## Etapa 6 — narração (3 estilos)
- Execução real dos 3 estilos (formal, humoristico, tecnico): todos aprovados na validação e textos distintos (`tests/test_narration.py`).
- Iterações observadas (registradas porque mostram o que o validador pegou): na 1ª versão a LLM escreveu placares parciais errados (ex.: "4‑2", "3 a 2") e traduziu nomes ("Sérvia", "Camarões"); o validador reprovou. Correções: (a) o placar parcial após cada gol é calculado em pandas (`score_timeline`) e entregue nos dados; (b) o validador aceita só placares finais/parciais reais; (c) hífens Unicode e intervalos "77:41‑78:25" geravam falsos positivos e foram tratados; (d) valores `shot_outcome`/`shot_type`/cartão traduzidos por tabela fixa (`PT_TERMS`), pois a LLM interpretava "Saved" de forma errada.
- Validador reforçado: todo horário mm:ss citado precisa existir nos dados. Os textos já gerados foram revalidados com essa regra: aprovados (os horários 92:00 e 95:13 citados na narração formal existem nos dados: faltas de Dušan Tadić).
- **NÃO VERIFICADO / limitação:** o validador garante que placar, nomes, números e horários existem nos dados, **não** que a frase os associe corretamente nem que o texto não use interpretação. Em leitura manual dos textos aprovados encontrei: (i) narração técnica situando a substituição de 54:39 no trecho do 1º tempo; (ii) narração humorística chamando Aboubakar de "atacante" (posição não fornecida nos dados fornecidos à LLM) e "completou a reação"/"virada" como interpretação. Esses desvios não são detectáveis pelo validador atual; o texto de narração é redação livre e deve ser lido como tal.

## Etapa 7 — Streamlit básico
- `streamlit.testing.v1.AppTest` executa o script real: sem exceção, subtítulo com o time mandante de `sb.matches()`, 4 abas, lista de jogadores da escalação (`tests/test_streamlit.py`). RESULTADO: OK. Execução do servidor real: ver etapa 10.

## Etapa 8 — agente ReAct
- Implementação: `langchain.agents.create_agent` (langchain 1.6.0; conferido por `dir()`/`inspect.signature`, `create_react_agent` do langgraph está marcado como legado nesta versão) com 2 ferramentas: `consultar_eventos` (ranking por métrica e período) e `comparar_jogadores`.
- "Quem deu mais passes na partida?" → agente chamou `consultar_eventos(passes, periodo 0)` e respondeu Saša Lukić (72 passes). Segunda via: contagem em eventos crus (dict) dá o mesmo líder e o mesmo número (`tests/test_agent.py`). RESULTADO: OK.
- "Qual jogador teve mais finalizações no primeiro tempo?" → agente chamou com `periodo=1` e respondeu Aleksandar Mitrović e Pierre Kunde Malong (empate). Eventos crus (período 1, tipo Shot): mesmos líderes. RESULTADO: OK.
- Pergunta fora dos dados ("Qual a cor da camisa do Camarões?") → sem chamada de ferramenta, resposta "Não há essa informação nos dados". RESULTADO: OK.
- **Problema encontrado e corrigido:** na comparação de dois jogadores a LLM errou duas vezes ao comparar números por conta própria ("menos finalizações (7) que Tadić", "Tadić tem mais desarmes", quando Tadić tem 0 e Mitrović 2). Correção: a ferramenta passou a devolver `frases_de_comparacao` calculadas em código e o agente é instruído a copiá-las. Em 3 execuções seguidas as respostas bateram com a tabela de `player_table`. Teste automático confere as frases contra a tabela e a resposta do agente para desarmes.
- **NÃO VERIFICADO:** o agente é não determinístico; o formato/frasing varia entre execuções (um teste meu falhou por exigir o número "72" na resposta, e relaxei o teste para exigir só o nome do líder). O validador pós-LLM do agente confere nomes/números/placar contra a saída das ferramentas, mas não garante que a frase associe cada número ao jogador certo.

## Etapa 9 — interface avançada
- `AppTest` (`tests/test_streamlit.py`, execução real do script, sem LLM): 7 abas; filtro de eventos "Gol" mostra 6 eventos (= 3 + 3 do placar de `sb.matches()`); comparação Mitrović × Tadić renderiza a tabela de 9 métricas; seletor de perfil mostra o JSON do jogador escolhido. RESULTADO: OK.
- Gráficos de barras (Plotly) e tabelas interativas (`st.dataframe`) são alimentados pelas mesmas tabelas pandas já verificadas na etapa 4.
- **NÃO VERIFICADO:** aparência visual dos gráficos (o `AppTest` não renderiza imagens; ver etapa 10 para o que foi aberto de verdade).

## Limite de uso da Groq (ocorrência real)
- Durante a etapa 8 o modelo `openai/gpt-oss-120b` atingiu o limite diário de tokens do plano gratuito (erro 429: 200000 tokens/dia, 197225 usados). As execuções reais seguintes dos testes do agente foram feitas com `GROQ_MODEL=openai/gpt-oss-20b` (outra cota), sem alterar o padrão do projeto. Com o 20b, 6 dos 7 testes do agente passaram; o que falhou foi a pergunta de finalizações no 1º tempo: em uma das duas execuções seguintes o modelo respondeu com o JSON cru da ferramenta em vez de uma frase (dados corretos, redação ruim). O 20b é, portanto, menos confiável na redação final do agente que o 120b.

## Etapa 10 — integração
- **FastAPI executado de verdade** (`uvicorn app.api:app`, porta 8000): `/openapi.json` e `/docs` retornam 200; `POST /player_profile` retornou o perfil de Aleksandar Mitrović (22 passes, 7 finalizações, 2 desarmes, 103,4 min; os mesmos valores do teste cruzado); `POST /match_summary` com `match_id: "abc"` → 422; `/match_summary` e `/match_narration` responderam 200 com `validated: true` (com `gpt-oss-20b`; textos de baixa qualidade, ver abaixo). Um 502 real foi obtido quando a cota da Groq acabou: a API devolve `{"detail": "falha ao chamar a LLM: ..."}` em vez de quebrar. RESULTADO: OK.
- **Streamlit executado de verdade** (`streamlit run app/streamlit_app.py`, porta 8501, headless): raiz retorna 200, `/_stcore/health` retorna `ok`, nenhum erro/traceback no log. A lógica das abas foi exercitada por `AppTest` (etapas 7 e 9). RESULTADO: OK.
- **NÃO VERIFICADO:** a aparência visual no navegador (gráficos, layout) não foi inspecionada por mim. Aba Resumo/Narração/Agente do Streamlit não foram clicadas num navegador; o que ela chama (`llm.summarize_match`, `llm.narrate_match`, `agent.ask`) foi executado diretamente.
- **Bug encontrado na integração e corrigido:** com o `gpt-oss-20b`, a LLM devolveu texto vazio (gastou os 2048 tokens padrão "pensando", `finish_reason = length`) e o validador aprovou (`validated: true` com `text: ""`). Correções: `max_tokens=4096` e `reasoning_effort="low"`; validador reprova texto vazio; resposta com `finish_reason == "length"` é tratada como reprovada. Testes: `test_validacao_reprova_texto_vazio`.
- **Mais uma checagem adicionada após revisão manual:** jogador citado em frase sobre cartão precisa ter recebido cartão nos dados (o 20b escreveu "um cartão para Strahinja Pavlović", falso). Efeito colateral: pode reprovar uma frase que mistura cartões e substituições (falso positivo; a LLM reescreve).

## Resultado dos testes (execução real, 2026-12-13)
- `pytest -m "not llm"`: **29 passed** (dados, estatísticas vs eventos crus, validador, API sem LLM, Streamlit AppTest, frases de comparação).
- Testes com LLM (`pytest -m llm`, 8 testes): com `gpt-oss-120b` (execução completa de 24 testes na etapa 6) passaram sumarização, narração (3 estilos) e `/match_summary`; os testes do agente só passaram parcialmente com o 120b (alguns foram interrompidos pelo erro 429 de cota) e foram completados com o 20b. **Depois** das últimas mudanças no pipeline (validação de cartões, tradução de termos, linhas de substituição, `max_tokens`/`reasoning_effort`) o 120b já estava sem cota, então a suíte `-m llm` **não foi reexecutada com o 120b**: NÃO VERIFICADO com o 120b. Reexecução com `gpt-oss-20b`: 4 passed, 4 failed (sumarização e `/match_summary` reprovados pelo validador após 3 tentativas — falso positivo de cartão numa frase que mistura cartão e substituição; agente: resposta com JSON cru e uma pergunta fora dos dados que chamou ferramenta). Esses 4 falharam por qualidade do modelo menor/validador estrito, não por erro de dados.
- Única execução do 120b com o código final: `summarize_match` → `validated: true` na 1ª tentativa (texto no README).
- **Ação para você:** rodar `pytest -m llm` quando a cota diária da Groq do `gpt-oss-120b` renovar, para confirmar.

## Qualidade dos textos por modelo (observação)
`gpt-oss-120b`: textos validados e, na minha leitura, majoritariamente corretos, com imprecisões de redação. `gpt-oss-20b`: erros semânticos frequentes mesmo aprovados pelo validador (ex.: "Cameroon venceu Serbia por 3 a 3", autor de assistência trocado, "um cartão para Pavlović"). Use o 120b para o texto final.

## Rodada final (2026-12-14) — `pytest -m llm` com `openai/gpt-oss-120b`
Modelo impresso antes da execução: `openai/gpt-oss-120b`. Resultado: **6 passed, 2 failed** (150 s).

| Teste | Resultado |
|---|---|
| `test_agent.py::test_agente_mais_passes` | PASSED |
| `test_agent.py::test_agente_finalizacoes_primeiro_tempo` | PASSED |
| `test_agent.py::test_agente_comparacao` | PASSED |
| `test_agent.py::test_agente_sem_ferramenta_para_pergunta_fora_dos_dados` | PASSED |
| `test_agent.py::test_agente_comparacao_respeita_o_dado` | **FAILED** |
| `test_api.py::test_match_summary` | PASSED |
| `test_narration.py::test_estilos_distintos_e_validados` | **FAILED** |
| `test_summary.py::test_sumarizacao_real` | PASSED |

Causas (código **não** alterado):
- `test_agente_comparacao_respeita_o_dado`: a asserção olha uma janela de 30–60 caracteres ao redor da palavra "desarmes"; o 120b reformulou a resposta ("mais gols (1 vs 0), mais desarmes (2 vs 0) ...") e a janela pegou um trecho que não confirma o autor. Falha de **teste frágil**, não de dado: numa repetição a resposta trouxe os valores corretos (Mitrović mais finalizações/gols/desarmes; Tadić mais minutos/passes/assistências; cartões empatados). Numa execução anterior do mesmo dia o agente escreveu "cartões (empate em 0)" na lista de Tadić e o validador o reprovou (regra de cartões): imprecisão real de redação.
- `test_estilos_distintos_e_validados`: 3 tentativas do estilo `formal` terminaram reprovadas por `'Camarões' não existe nos dados` (a LLM traduziu "Cameroon" apesar da instrução). **Verdadeiro positivo** do validador. O teste exige `validated` nos 3 estilos, por isso falha; o comportamento do app (devolver `validated: false` com `issues`) é o previsto.

## Rodada final — saídas reais regeneradas (120b, código atual) e leitura contra os dados
Substituídas no README (todas do 120b; exemplo do 20b removido). Resultado do validador / desvios que **permanecem**:
- **Resumo:** `validated: true` (1ª tentativa). Gols, autores, assistências, cartões e minutos conferem. Redação vaga em "deram a vantagem à Serbia, que se ampliou".
- **Narração formal:** `validated: false` (3 tentativas; regra de cartões reprovou uma frase que cita o cartão de Ndoubena e o gol de Castelletto — falso positivo da regra, a meu ver). Desvio real **não detectado** pelo validador: lista como "substituições" os minutos 67:44 e 92:00, que são faltas (Milenković, Tadić).
- **Narração humorística:** `validated: false` ("Camarões", verdadeiro positivo). Desvios: cartão de Ndoubena (23:18) narrado depois do gol de 28:07; "gol de honra" e "completou a virada" são interpretação.
- **Narração técnica:** `validated: true`, mas com erros factuais não detectados: Bassogog como "primeiro cartão do jogo" (foi Ndoubena, 23:18); Mitrović "reduziu a diferença" aos 52:26 (ampliou, 1 x 3); lista final de cartões omite Bassogog; "completou a virada".
- **Agente:** passes → Saša Lukić (72); finalizações no 1º tempo → Mitrović e Kunde Malong (4 cada); comparação bate com `player_table`. Ambos conferidos contra pandas.
- **Conclusão:** o validador **não** é suficiente para garantir atribuição correta de fatos; os textos de narração devem ser lidos como redação.

## Rodada final — higiene (sem git)
- `.gitignore` contém `.env`, `.venv/`, `Scripts/`, `Include/`, `Lib/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.streamlit/secrets.toml` e (adicionado agora) `pyvenv.cfg`. OK.
- `.env.example`: `GROQ_API_KEY=` e `GROQ_MODEL=` sem valores. OK.
- Busca de chaves (padrões `gsk_…`, `sk-…`, `AIza…`, `hf_…`, `api_key = "…"`) no projeto, excluindo `.venv/Lib/Include/Scripts`: só o `.env` casa (esperado, está ignorado). Procurei também o **valor real** da chave em todos os arquivos fora do `.env`: nenhum. OK. (Não verifiquei o histórico git, pois não há repositório.)
- `requirements.txt` é um `pip freeze` do venv (86 linhas, incluindo dependências transitivas). Todos os pacotes importados diretamente por `app/` e `tests/` estão presentes (`dotenv`→python-dotenv, `fastapi`, `langchain`, `langchain-core`, `langchain-groq`, `pandas`, `plotly`, `pydantic`, `pytest`, `statsbombpy`, `streamlit`); além deles, `uvicorn` (executa a API), `httpx` (exigido pelo `TestClient`) e `langgraph` (dependência do `create_agent`) são necessários. Nenhum pacote sem relação com o projeto foi encontrado, mas a lista **não** está reduzida só aos diretos. Não alterei.
- Observação: a pasta `Scripts/` na raiz (com `python.exe`) é um resquício de venv anterior à `.venv/`; está ignorada.

## Rodada 3 (2026-12-14)
Mudanças (só prompts, formatação do contexto e um teste; validador intocado):
- `RULES` em `app/llm.py`: instrução explícita de escrever nomes de times/jogadores como nos dados, sem traduzir (exemplo "Cameroon", não "Camarões"), e de não chamar falta de substituição nem inferir fora das listas.
- Contexto enviado à LLM (`_events_to_text`): seções rotuladas GOLS (com placar parcial calculado em pandas), CARTÕES, SUBSTITUIÇÕES (`SAIU:` / `ENTROU:`), CHUTES (sem gol), FALTAS e IMPEDIMENTOS, cada uma em ordem cronológica. O resumo recebe GOLS, CARTÕES e SUBSTITUIÇÕES; a narração recebe todas (CHUTES e IMPEDIMENTOS foram mantidos além do pedido, porque a narração e o estilo técnico citam desfecho de chutes; FALTAS só na narração).
- `tests/test_agent.py::test_agente_comparacao_respeita_o_dado`: agora confere que os números de `player_table` (finalizações, gols, desarmes, passes, assistências dos dois jogadores) aparecem na resposta, e os dois nomes.

Resultados:
- `pytest -m "not llm"`: **29 passed**.
- `pytest -m llm -k "estilos or agente"` (120b): **5 passed, 1 failed**. Passaram: `mais_passes`, `comparacao`, `sem_ferramenta...`, `comparacao_respeita_o_dado` (teste novo), `estilos_distintos_e_validados` (os 3 estilos validados, sem o problema "Camarões"). Falhou: `test_agente_finalizacoes_primeiro_tempo`. Não capturei a resposta da execução que falhou; ao repetir a mesma pergunta, o agente chamou `consultar_eventos(finalizacoes, periodo=1)` e respondeu Mitrović e Kunde Malong (4 cada), correto e validado. Tratei como variação do agente (não determinístico); NÃO VERIFICADO qual foi a causa exata. Sem erro 429 nesta rodada.
- Narrações regeneradas (1 geração por estilo, sem escolher): formal `validated: true` (1ª tentativa), humorístico `true` (3), técnico `true` (3).
- Leitura contra os dados (detalhes no README): continuam erros de ordem cronológica e atribuição que o validador não detecta — "Um minuto depois" para eventos fora de ordem/1 s de diferença; "primeiro gol de Cameroon" para o gol das 62:52 (formal e humorístico); Jović como "segundo cartão" (foi o terceiro); chute defendido (75:52) listado como bloqueado; "o árbitro" (não está nos dados); interpretação ("virada", "reação", "atacante"). O que melhorou: sem "Camarões", sem falta tratada como substituição, placares parciais, autores e assistências corretos.
- API: `/docs` 200; `POST /player_profile` retornou o perfil real de Aleksandar Mitrović (22 passes, 7 finalizações, 2 desarmes, 103,4 min). Streamlit: `/_stcore/health` = `ok`, sem erro/traceback no log. Servidores parados ao fim.
- O resumo no README **não** foi regenerado nesta rodada (continua da rodada anterior; anotado no README).
- Nota de processo: rodei por engano `git status` mais uma vez (sem repositório, nada alterado).

## Barra lateral com seleção encadeada (2026-12-14)
- `sb.competitions()` contém competition 43 / season 106 ("FIFA World Cup" / "2022") e `sb.matches(43, 106)` contém o match_id 3857259 (Cameroon x Serbia, 2022-11-28, 3 x 3): confirmado antes de fixar o padrão.
- Achado: ao trocar para a temporada de 2018 (competition 43, season 3), `narration_events` falhou com `KeyError: 'bad_behaviour_card'`: o `statsbombpy` omite colunas sem valores. Correção mínima em `app/data.py` (`get_match_events` cria `foul_committed_card` e `bad_behaviour_card` vazias quando faltam). A partida fixa não muda.
- Testes: `pytest -m "not llm"` = 31 passed (29 anteriores + `test_barra_lateral_encadeada_e_limpeza_de_estado` e `test_id_manual`). O teste troca temporada, partida e campeonato, confere que `current_match` muda e que o chat/perfil da partida anterior é limpo.
- Streamlit subido na porta 8502: `/_stcore/health` = ok; log sem erro; servidor parado.
- NÃO VERIFICADO: o visual da barra lateral no navegador e o carregamento de campeonatos além de 43/3 e 43/106 (só esses foram exercitados); partidas sem placar no `sb.matches()` (rótulo sem placar implementado, não exercitado).
