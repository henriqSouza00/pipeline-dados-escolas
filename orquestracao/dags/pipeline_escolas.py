"""DAG mensal: fonte -> landing -> curated -> qualidade -> serving (dbt).

Uma execução por competência (AAAA-MM). Com catchup=True, ao ativar a DAG o Airflow faz o
backfill de jan a jun/2026, um mês de cada vez.
"""

from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator

COMPETENCIA = "{{ data_interval_start.strftime('%Y-%m') }}"
PY = "cd /opt/airflow && /home/airflow/pipeline-venv/bin/python -m"
DBT_BUILD = (
    "mkdir -p /opt/airflow/dados/serving && "     # o DuckDB não cria a pasta sozinho
    "/home/airflow/dbt-venv/bin/dbt build --project-dir /opt/airflow/dbt "
    "--profiles-dir /opt/airflow/dbt "
    "--vars '{\"competencia\": \"" + COMPETENCIA + "\"}'"
)

with DAG(
    dag_id="pipeline_escolas",
    description="ERP escolar + retorno bancário -> star schema, mês a mês",
    schedule="@monthly",
    start_date=datetime(2026, 1, 1),
    end_date=datetime(2026, 6, 1),
    catchup=True,
    max_active_runs=1,          # backfill em sequência: cada mês depende do anterior
    default_args={"retries": 1},
    tags=["portfolio", "escolas"],
) as dag:

    extrair_erp = BashOperator(
        task_id="extrair_erp",
        bash_command=f"{PY} pipeline.ingestao.extrair_mysql --competencia {COMPETENCIA}",
    )

    extrair_retorno = BashOperator(
        task_id="extrair_retorno_bancario",
        bash_command=f"{PY} pipeline.ingestao.extrair_retorno --competencia {COMPETENCIA}",
    )

    carregar_curated = BashOperator(
        task_id="carregar_curated",
        bash_command=f"{PY} pipeline.curated.carregar_iceberg --competencia {COMPETENCIA}",
    )

    checar_qualidade = BashOperator(
        task_id="checar_qualidade",
        bash_command=f"{PY} pipeline.qualidade.checar --competencia {COMPETENCIA}",
    )

    dbt_build = BashOperator(
        task_id="dbt_build",                       # run + test na ordem do grafo
        bash_command=DBT_BUILD,
    )

    [extrair_erp, extrair_retorno] >> carregar_curated >> checar_qualidade >> dbt_build
