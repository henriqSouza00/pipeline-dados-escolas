# Diário de problemas

Erros reais que apareceram durante o projeto e como foram resolvidos.
É a parte que mais mostra como eu trabalho. Registrar na hora, enquanto ainda lembro do detalhe.

| Data | Etapa | Sintoma (mensagem de erro) | Causa | Como resolvi |
|---|---|---|---|---|
| 30/11/2026 | Fonte (MySQL) | A cidade aparecia como `SÃ£o Paulo` | O cliente do MySQL leu o script UTF-8 como latin1 na carga inicial. `HEX(cidade)` mostrou `C3 83 C2 A3` no lugar de `C3 A3` | `SET NAMES utf8mb4;` no início dos scripts e banco recriado |
| 02/12/2026 | Imagem do Airflow | `module 'sqlalchemy.orm.attributes' has no attribute 'ScalarAttributeImpl'` | O PyIceberg instalou o SQLAlchemy 2, e o Airflow 2.10 só funciona com a 1.4 | Um ambiente Python separado para o pipeline |
| 02/12/2026 | DAG, `dbt_build` | `Cannot open file "/opt/airflow/dados/serving/escolas.duckdb"` | A pasta só existia porque tinha sido criada à mão nos testes | A DAG cria a pasta antes de chamar o dbt |
| 02/12/2026 | DAG, backfill de janeiro | `FAIL 450 not_null_fato_parcelas_sk_turma` | Parcelas chegavam antes das matrículas, alteradas em meses seguintes | Primeira carga completa, depois incremental (decisão 12) |
