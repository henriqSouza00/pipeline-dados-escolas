"""ERP (MySQL) -> landing em Parquet, incremental por competência.

O QUE ESTA ETAPA FAZ
1. Tabelas de cadastro pequenas (unidades, cursos, turmas): carga completa a cada execução.
2. Tabelas em TABELAS_INCREMENTAIS: só as linhas com `atualizado_em` dentro da competência
   (>= primeiro dia do mês e < primeiro dia do mês seguinte).
   Exceção: na COMPETENCIA_INICIAL vem tudo. Sem essa primeira carga completa, uma parcela chega
   antes da matrícula dela, e o que mudou depois do último mês nunca chega.
3. Grava em  landing/erp/<tabela>/competencia=AAAA-MM/dados.parquet  sem transformar nada:
   landing é cópia fiel da fonte (CPF com máscara continua com máscara).
4. É REPROCESSÁVEL: rodar a mesma competência duas vezes sobrescreve a partição, nunca duplica.
5. Loga quantas linhas saíram de cada tabela (é a primeira metade da conferência origem x destino).
"""

import logging
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq
import pymysql

from pipeline.config import (
    COMPETENCIA_INICIAL,
    DIR_LANDING,
    FONTE_MYSQL,
    TABELAS_ERP,
    TABELAS_INCREMENTAIS,
    ler_competencia,
)

log = logging.getLogger(__name__)


def intervalo_do_mes(competencia: str) -> tuple[date, date]:
    """'2026-01' -> (2026-01-01, 2026-02-01). O fim é EXCLUSIVO: usar com '<', nunca '<='."""
    ano, mes = (int(parte) for parte in competencia.split("-"))
    inicio = date(ano, mes, 1)
    fim = date(ano + 1, 1, 1) if mes == 12 else date(ano, mes + 1, 1)
    return inicio, fim


def ler_tabela(cursor, nome: str, inicio: date, fim: date, carga_completa: bool) -> pa.Table:
    """Roda o SELECT da tabela (com ou sem filtro de mês) e devolve uma tabela pyarrow."""
    if nome in TABELAS_INCREMENTAIS and not carga_completa:
        cursor.execute(
            f"SELECT * FROM {nome} WHERE atualizado_em >= %s AND atualizado_em < %s",
            (inicio, fim),
        )
    else:
        cursor.execute(f"SELECT * FROM {nome}")

    linhas = cursor.fetchall()
    if not linhas:
        # Mês sem movimento: grava um arquivo vazio, mas com as colunas certas.
        colunas = [coluna[0] for coluna in cursor.description]
        return pa.table({coluna: pa.array([], pa.null()) for coluna in colunas})
    return pa.Table.from_pylist(linhas)


def extrair(competencia: str) -> dict[str, int]:
    """Extrai todas as tabelas da competência e devolve {tabela: linhas_gravadas}."""
    inicio, fim = intervalo_do_mes(competencia)
    log.info("extraindo competência %s (mês: de %s até antes de %s)", competencia, inicio, fim)

    carga_completa = competencia == COMPETENCIA_INICIAL
    contagem = {}
    conexao = pymysql.connect(**FONTE_MYSQL, cursorclass=pymysql.cursors.DictCursor)
    try:
        with conexao.cursor() as cursor:
            for nome in TABELAS_ERP:
                tabela = ler_tabela(cursor, nome, inicio, fim, carga_completa)

                pasta = DIR_LANDING / "erp" / nome / f"competencia={competencia}"
                pasta.mkdir(parents=True, exist_ok=True)
                pq.write_table(tabela, pasta / "dados.parquet")   # sobrescreve = reprocessável

                contagem[nome] = tabela.num_rows
                log.info("%-11s %6d linhas -> %s", nome, tabela.num_rows, pasta)
    finally:
        conexao.close()   # fecha mesmo se der erro no meio

    return contagem


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(extrair(ler_competencia()))
