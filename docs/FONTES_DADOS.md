# Fontes de dados — StatsBomb Open Data via `statsbombpy`

## Instalação e acesso
```
pip install statsbombpy
```
Os dados abertos **não exigem login** (aparece um aviso de "no credentials", normal). Os mesmos dados existem em JSON em `https://github.com/statsbomb/open-data`.

## Funções principais
```python
from statsbombpy import sb

sb.competitions()                                   # competições e temporadas disponíveis
sb.matches(competition_id=X, season_id=Y)           # partidas (match_id, times, placar)
sb.lineups(match_id=M)["Nome do Time"]              # jogadores: player_id, player_name, jersey_number, country
sb.events(match_id=M)                               # todos os eventos da partida (DataFrame)
```
Parâmetro útil: `fmt="dict"` retorna os dados crus em dicionário.

## Onde está cada estatística do perfil de jogador
Todas as estatísticas saem de `sb.events(match_id)`, filtrando a coluna `player` (nome do jogador):

| Estatística | De onde vem | Observação |
|---|---|---|
| Passes | `type == "Pass"` | Contagem por jogador |
| Finalizações | `type == "Shot"` | Colunas `shot_*` têm resultado/tipo |
| Desarmes | Os eventos de duelo têm `duel_type` e `duel_outcome`. Provavelmente `type == "Duel"` com `duel_type == "Tackle"` | **Verificar** nos valores reais antes de usar |
| Minutos jogados | `sb.lineups()` (posições com tempo de entrada/saída) e/ou eventos de início e substituição | **Verificar** como o dado vem; checar que nenhum jogador excede a duração da partida |
| Gols | Chutes com resultado de gol (`shot_outcome`); conferir com o placar de `sb.matches()` | |
| Cartões | Colunas de cartão em eventos de falta/cartão ruim (nome exato a verificar) | |
| Assistências | Passe com atributo de assistência de gol (nome exato a verificar) | |
| Tempo da partida | Colunas `period` (1 = primeiro tempo), `minute`, `second` | "Primeiro tempo" = `period == 1` |

As colunas exatas variam; **imprima `events.columns` e os valores únicos de `type`, `duel_type`, `shot_outcome`, `period` numa partida real** antes de escrever qualquer cálculo.

## Escolha da partida
Use `sb.competitions()` para ver o que está disponível e `sb.matches(...)` para listar partidas. Escolha uma partida, registre `match_id`, os dois times e o placar (lidos do `sb.matches()`) em `docs/DECISOES.md` e use sempre essa nos testes.

## Licença
Ao publicar qualquer análise baseada nesses dados, é obrigatório citar a StatsBomb como fonte (e usar o logo, quando aplicável). Colocar no README: "Dados: StatsBomb Open Data".
