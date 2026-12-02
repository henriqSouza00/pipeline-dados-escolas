# Serving: modelos

Star schema com uma linha por parcela no centro.

| Modelo | Tipo | Grão / conteúdo |
|---|---|---|
| `dim_aluno` | dimensão | 1 linha por aluno (já deduplicado), surrogate key |
| `dim_turma` | dimensão | turma + curso + nível + unidade (desnormalizado) |
| `dim_tempo` | dimensão | 1 linha por dia de 2026 |
| `fato_parcelas` | fato | 1 linha por parcela: valor, desconto, valor pago, dias de atraso, situação |
| `fato_conciliacao` | fato | parcela × pagamento × crédito bancário, com status `OK`, `DIVERGENTE`, `SEM_CREDITO`, `AGUARDANDO_CREDITO` (pago no fim do mês, ainda no prazo do banco), `CREDITO_SEM_PAGAMENTO` |
| `vw_inadimplencia_unidade_mes` | view | % inadimplente por unidade e competência |
| `vw_receita_curso_mes` | view | receita prevista × recebida por curso e competência |

Testes mínimos: `unique` + `not_null` nas chaves, `relationships` dos fatos para as dimensões e
um teste de soma: total pago na `fato_parcelas` = total pago na curated para a competência.
