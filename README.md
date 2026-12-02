# Pipeline de dados de uma rede de escolas

> **EN summary:** End-to-end batch data pipeline for a (fictional) school network: MySQL ERP + bank
> return files → landing → curated (Apache Iceberg) → serving (dbt star schema), with automated data
> quality gates, monthly incremental loads with backfill in Airflow, and AWS infrastructure as code
> (Terraform: S3, Glue Catalog, Athena). Runs fully local with Docker.

Pipeline em lote, de ponta a ponta, para uma rede fictícia de 3 escolas. Ele leva os dados do ERP
escolar e do retorno bancário até um modelo pronto para análise de **receita, inadimplência e
conciliação bancária**, com **qualidade de dados automatizada** em cada etapa.

O tema vem da minha experiência com migração e qualidade de dados de sistemas escolares. Os dados
são 100% fictícios, gerados por script, e vêm com **defeitos plantados de propósito** (CPF inválido,
aluno duplicado, pagamento órfão, crédito bancário divergente...) para a camada de qualidade pegar.

## Arquitetura

```mermaid
flowchart LR
    subgraph Fontes
        ERP[(MySQL<br/>ERP escolar)]
        BCO[/Retorno bancário<br/>JSON mensal/]
    end

    subgraph Landing["Landing · dado bruto"]
        L[Parquet<br/>particionado por competência]
    end

    subgraph Curated["Curated · dado limpo"]
        C[(Tabelas Iceberg<br/>tipos + metadados)]
        Q[[Quarentena<br/>registro + motivo]]
    end

    subgraph Serving["Serving · modelo analítico"]
        S[(dbt · star schema<br/>fatos + dimensões)]
        V[Views de negócio<br/>inadimplência · conciliação]
    end

    ERP -- extração incremental --> L
    BCO -- extração --> L
    L -- schema + dedup --> C
    C -. regras de qualidade .-> Q
    C -- dbt run + dbt test --> S
    S --> V

    AF{{Airflow · DAG mensal com backfill}} -.orquestra.-> L & C & S
    TF{{Terraform · S3, Glue Catalog, Athena}} -.versão nuvem.-> Landing & Curated
```

| Camada | O que guarda | Ferramenta |
|---|---|---|
| **Landing** | Cópia fiel da fonte, uma partição por competência (`AAAA-MM`) | Python + PyArrow (Parquet) |
| **Curated** | Tipos corrigidos, CPF normalizado, metadados `fonte` e `ingerido_em`, sem duplicata | Apache Iceberg (PyIceberg) |
| **Quarentena** | Registros que falharam numa regra, com o motivo, para revisão | Iceberg |
| **Serving** | Star schema e views de negócio, com testes | dbt + DuckDB |

## Qualidade de dados: duas categorias de regra

| Tipo | Exemplo | O que acontece |
|---|---|---|
| **Bloqueante** | Tabela vazia, chave primária nula, coluna sumiu | A DAG **para**. Nada chega no serving |
| **Quarentena** | CPF inválido, data `1900-01-01`, pagamento sem parcela, valor ≤ 0 | O registro vai para a quarentena com o motivo, e o resto segue |

A ideia vem do trabalho real com migração: parar tudo por causa de um CPF errado atrasa a entrega,
mas deixar o CPF errado passar sem registro esconde o problema. A quarentena faz as duas coisas.

## Resultado

Backfill de jan a jun/2026 no Airflow, cerca de 40 segundos por mês:

![DAG pipeline_escolas com os seis meses em verde](docs/imagens/airflow-backfill.png)

| O que foi conferido | Resultado |
|---|---|
| Defeitos de cadastro e pagamento | 25 CPFs inválidos, 12 datas `1900-01-01`, 6 parcelas com valor ≤ 0 e 4 pagamentos órfãos na quarentena |
| Alunos duplicados | 35 pares no de-para (o 36º tem CPF inválido e ficou na quarentena) |
| Conciliação bancária | 3.648 boletos certos, 5 divergentes, 3 créditos sem pagamento e 1 no prazo do banco |
| Inadimplência de junho | 12,46%, igual à consulta direta no MySQL |
| Testes do dbt | 30 testes passando em cada um dos 6 meses |
## Como rodar

Pré-requisito: [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
cp .env.exemplo .env
python fonte/gerar_dados.py          # gera os dados fictícios (mesma semente, mesmo resultado)
docker compose up -d --build         # MySQL + Airflow
```

Airflow em http://localhost:8080 (a senha do usuário `admin` aparece em `docker compose logs airflow`).
Ao ativar a DAG `pipeline_escolas`, ela faz o **backfill** de jan a jun/2026, um mês por vez.

## Estrutura

```
fonte/            ERP fictício (schema MySQL) e gerador de dados com defeitos plantados
pipeline/         código das etapas: ingestao/, curated/, qualidade/
orquestracao/     DAG do Airflow
dbt/              modelos de serving (staging → star schema → views)
infra/terraform/  versão na AWS: S3, Glue Catalog, Athena, orçamento e regras DQDL
docs/             decisões de arquitetura, defeitos plantados e diário de problemas
```

## Status

- [x] Fonte: schema do ERP e gerador de dados com defeitos plantados
- [x] Infra local: Docker Compose (MySQL + Airflow)
- [x] Ingestão incremental para landing
- [x] Curated em Iceberg + quarentena
- [x] Regras de qualidade (bloqueantes e de quarentena)
- [x] dbt: star schema + testes + views de negócio
- [x] DAG com backfill de 6 meses rodando verde
- [ ] Versão AWS com Terraform + medição de custo do Athena (particionado × não particionado)

## Documentação

- [Decisões de arquitetura](docs/decisoes.md): por que cada ferramenta, e o que ficou de fora
- [Defeitos plantados](docs/defeitos_plantados.md): o que a camada de qualidade precisa encontrar
- [Diário de problemas](docs/diario.md): erros reais que apareceram e como foram resolvidos

---
Henrique Souza · [LinkedIn](https://linkedin.com/in/henrique-souza99) · [GitHub](https://github.com/henriqSouza00)
