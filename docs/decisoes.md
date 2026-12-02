# Decisões de arquitetura

Registro curto de cada escolha: o que foi decidido, por quê e o que ficou de fora.

## 1. Rodar tudo local em Docker; AWS como versão opcional
**Decisão:** o pipeline completo roda em Docker. A versão AWS (Terraform) cobre só S3, Glue Catalog e Athena.
**Por quê:** qualquer pessoa consegue clonar e rodar sem pagar nada. Glue Jobs, EMR e Redshift cobram
por hora e não acrescentam nada ao que o projeto quer mostrar.
**Ficou de fora:** Redshift (o Athena + Iceberg cumpre o papel de consulta), Glue Jobs (o mesmo código
Python roda local).

## 2. Apache Iceberg na camada curated
**Por quê:** versões da tabela (dá para voltar a um estado anterior se uma carga vier errada),
evolução de schema sem reescrever tudo e o mesmo formato que o Athena lê na AWS.
**Como:** PyIceberg com catálogo SQL (SQLite) local; na AWS o catálogo vira o Glue Catalog.

## 3. dbt + DuckDB no serving
**Por quê:** cada tabela é um arquivo SQL versionado, o dbt descobre a ordem e roda os testes.
O DuckDB lê Parquet e Iceberg direto, sem servidor.
**Atenção:** o dbt roda num ambiente Python separado dentro da imagem do Airflow, porque as
dependências dos dois brigam.

## 4. Carga incremental mensal com backfill
**Decisão:** a DAG roda uma vez por competência (`AAAA-MM`), filtrando a fonte por `atualizado_em`.
`catchup=True` faz o backfill de jan a jun/2026 em sequência (`max_active_runs=1`).
**Por quê:** reprocessar só o mês novo é o que se faz em produção; o backfill prova que a carga é
**reprocessável**: rodar o mesmo mês duas vezes não pode duplicar nada.

## 5. Quarentena em vez de só passar ou só barrar
Ver a seção de qualidade no README. Regras bloqueantes param a DAG; as demais mandam o registro para a
quarentena com o motivo.

## 6. Usuário somente leitura na fonte
O pipeline lê o MySQL com um usuário que só tem `SELECT` (`fonte/mysql/03_usuario_leitura.sql`).
Princípio do menor privilégio: o pipeline nunca deve conseguir alterar o ERP.

## 7. Pipeline num ambiente Python separado do Airflow
**Por quê:** o PyIceberg com catálogo SQLite exige SQLAlchemy 2, e o Airflow 2.10 só funciona com a 1.4.
Instalados juntos, o Airflow nem iniciava. A imagem tem três ambientes: Airflow, pipeline e dbt.

## 8. Leitura do Iceberg pelo dbt: `iceberg_scan` do DuckDB
**Como:** a etapa curated grava `metadata/version-hint.text` depois de cada carga, apontando a versão atual.
Testado com DuckDB 1.1.3: as 8 tabelas devolvem a mesma contagem que o PyIceberg.

## 9. UPSERT no ERP, troca da competência no retorno bancário
**Por quê:** as tabelas do ERP têm id, então a linha nova substitui a antiga. O crédito bancário não tem id
próprio, então a carga troca o mês inteiro. Nos dois casos, rodar de novo não duplica.

## 10. Quarentena refeita a cada execução
**Como:** as regras olham a curated inteira e substituem a quarentena. Rodar de novo não duplica, e um registro
corrigido na fonte sai sozinho. Aluno duplicado só é unido se o CPF for válido **e** o nome for o mesmo.

## 11. Serving é a foto do último dia da competência
**Por quê:** pagamento feito depois dessa data não conta, então a inadimplência de um mês não muda quando
alguém paga mais tarde. Aluno em quarentena vira a linha -1 da `dim_aluno`: o dinheiro dele continua no total.
CPF e e-mail não vão para o serving, porque nenhuma análise precisa deles (LGPD).

## 12. Primeira carga completa, depois incremental
**Problema:** só com a carga incremental, o backfill de janeiro falhou. Um teste do dbt achou 450 parcelas sem
turma, porque as matrículas delas tinham sido alteradas em meses seguintes. Além disso, 14 parcelas pagas em
julho nunca chegavam, e a inadimplência de junho saía 11,34% em vez de 12,46%.
**Decisão:** na `COMPETENCIA_INICIAL` a extração traz tudo; nos meses seguintes, só o que mudou. Conferido com
uma consulta direta no MySQL: 139 de 1.116 parcelas em atraso (12,46%).
**Limitação:** a fonte guarda só o estado atual. Uma parcela cancelada em maio já aparece cancelada na foto de
janeiro do backfill.
