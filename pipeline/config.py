"""Configuração comum das etapas: caminhos e conexão com a fonte (tudo por variável de ambiente)."""

import argparse
import os
import re
from pathlib import Path

DIR_DADOS = Path(os.getenv("DIR_DADOS", "dados"))
DIR_LANDING = DIR_DADOS / "landing"
DIR_WAREHOUSE = DIR_DADOS / "warehouse"          # tabelas Iceberg (curated + quarentena)
CATALOGO_ICEBERG = DIR_DADOS / "catalogo.db"      # catálogo SQL do PyIceberg (SQLite)
DIR_RETORNO = Path(os.getenv("DIR_RETORNO", "fonte/retorno_bancario"))

FONTE_MYSQL = {
    "host": os.getenv("FONTE_MYSQL_HOST", "localhost"),
    "port": int(os.getenv("FONTE_MYSQL_PORTA", "3308")),
    "user": os.getenv("FONTE_MYSQL_USUARIO", "pipeline_leitura"),
    "password": os.getenv("FONTE_MYSQL_SENHA", ""),
    "database": "erp_escolar",
}

TABELAS_ERP = ["unidades", "cursos", "turmas", "alunos", "matriculas", "parcelas", "pagamentos"]
TABELAS_INCREMENTAIS = ["alunos", "matriculas", "parcelas", "pagamentos"]   # têm atualizado_em
COMPETENCIA_INICIAL = "2026-01"   # neste mês a carga é completa; nos seguintes, só o que mudou


def ler_competencia() -> str:
    """Lê --competencia AAAA-MM da linha de comando (é o que a DAG passa)."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--competencia", required=True, help="AAAA-MM")
    competencia = parser.parse_args().competencia
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", competencia):
        raise SystemExit(f"competência inválida: {competencia!r} (esperado AAAA-MM)")
    return competencia
