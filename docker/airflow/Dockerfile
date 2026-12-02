FROM apache/airflow:2.10.4-python3.11

# Pipeline num ambiente separado: o PyIceberg exige SQLAlchemy 2 e o Airflow 2.10 só funciona com a 1.4
COPY requirements.txt /tmp/requirements.txt
RUN python -m venv /home/airflow/pipeline-venv \
 && /home/airflow/pipeline-venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt

# dbt em outro ambiente: as dependências do dbt e do Airflow também brigam entre si
RUN python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir \
      dbt-core==1.12.8 \
      dbt-duckdb==1.9.1 \
      "pyiceberg[sql-sqlite,pyarrow]==0.8.1"
