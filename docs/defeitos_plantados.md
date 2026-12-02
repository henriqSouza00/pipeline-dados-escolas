# Defeitos plantados

O gerador (`fonte/gerar_dados.py`) coloca estes problemas nos dados, de propósito.
A camada de qualidade precisa encontrar **todos**. Os ids não estão aqui: descobrir é parte do teste.

| # | Defeito | Onde | Quantidade | Tipo de regra esperada |
|---|---|---|---|---|
| 1 | CPF com dígito verificador errado | `alunos.cpf` | ~2% dos alunos | Quarentena |
| 2 | CPF com e sem máscara misturados | `alunos.cpf` | ~40% com máscara | Normalizar na curated (não é erro) |
| 3 | Data de nascimento "padrão" `1900-01-01` | `alunos.data_nascimento` | ~1% | Quarentena |
| 4 | Aluno cadastrado duas vezes: mesmo CPF, nome em caixa alta ou com espaço duplo, sem e-mail | `alunos` | ~3% (36 casos) | Deduplicação por CPF com prova |
| 5 | Parcela com valor zero ou negativo | `parcelas.valor` | 6 | Quarentena |
| 6 | Pagamento de parcela que não existe (órfão) | `pagamentos.id_parcela` | 4 | Quarentena |
| 7 | Banco creditou R$ 100 a menos que o pagamento registrado | retorno bancário | 5 | Conciliação: `DIVERGENTE` |
| 8 | Crédito no banco sem pagamento no ERP | retorno bancário | 3 | Conciliação: `CREDITO_SEM_PAGAMENTO` |

Também existe um comportamento normal que **não** é defeito e não pode virar alerta:
- Pagamento em PIX ou cartão não aparece no retorno bancário de boleto.
- Crédito de boleto cai 1 a 2 dias depois do pagamento; perto da virada do mês, pode cair na competência seguinte.
