"""Landing -> curated (tabelas Iceberg).

O QUE ESTA ETAPA FAZ
1. Lê os Parquet da competência na landing.
2. Coloca os tipos certos (dinheiro em DECIMAL, datas em DATE) e deixa o CPF só com 11 dígitos.
3. Adiciona `fonte`, `competencia` e `ingerido_em` (hora UTC da carga).
4. Grava no Iceberg sem duplicar:
   - tabelas do ERP: UPSERT pelo id (a linha nova substitui a antiga com o mesmo id);
   - retorno bancário: troca a competência inteira, porque o crédito não tem id próprio.
5. Não descarta nada. Quem decide o que vai para a quarentena é a etapa de qualidade.

POR QUE ICEBERG: cada carga vira um snapshot. Se uma competência vier errada, dá para voltar
ao snapshot anterior em vez de reprocessar tudo.

ATENÇÃO: rode dentro do container. O Iceberg grava caminhos absolutos nos metadados, e os do
Windows não servem no Linux. Para reprocessar um mês, extraia de novo antes de carregar: uma
landing antiga poderia trocar uma linha nova por uma versão velha.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.expressions import EqualTo, In

from pipeline.config import (
    CATALOGO_ICEBERG,
    DIR_LANDING,
    DIR_WAREHOUSE,
    TABELAS_ERP,
    ler_competencia,
)

log = logging.getLogger(__name__)

INTEIRO, TEXTO, DATA = pa.int64(), pa.string(), pa.date32()
DINHEIRO, DATA_HORA = pa.decimal128(10, 2), pa.timestamp("us")

# Colunas e tipos de cada tabela. Se a fonte perder uma coluna, a carga falha aqui.
ESQUEMAS = {
    "unidades": {"id": INTEIRO, "nome": TEXTO, "cidade": TEXTO},
    "cursos": {"id": INTEIRO, "nome": TEXTO, "nivel": TEXTO},
    "turmas": {"id": INTEIRO, "id_unidade": INTEIRO, "id_curso": INTEIRO,
               "ano_letivo": INTEIRO, "nome": TEXTO},
    "alunos": {"id": INTEIRO, "nome": TEXTO, "cpf": TEXTO, "data_nascimento": DATA,
               "email": TEXTO, "atualizado_em": DATA_HORA},
    "matriculas": {"id": INTEIRO, "id_aluno": INTEIRO, "id_turma": INTEIRO,
                   "data_matricula": DATA, "situacao": TEXTO, "atualizado_em": DATA_HORA},
    "parcelas": {"id": INTEIRO, "id_matricula": INTEIRO, "numero": INTEIRO, "vencimento": DATA,
                 "valor": DINHEIRO, "desconto": DINHEIRO, "situacao": TEXTO,
                 "atualizado_em": DATA_HORA},
    "pagamentos": {"id": INTEIRO, "id_parcela": INTEIRO, "data_pagamento": DATA,
                   "valor_pago": DINHEIRO, "forma": TEXTO, "atualizado_em": DATA_HORA},
    "retorno_bancario": {"nosso_numero": INTEIRO, "data_credito": DATA,
                         "valor_creditado": DINHEIRO, "banco": TEXTO},
}


def abrir_catalogo() -> SqlCatalog:
    """O catálogo é o índice do Iceberg: sabe quais tabelas existem e a versão atual de cada uma."""
    DIR_WAREHOUSE.mkdir(parents=True, exist_ok=True)
    catalogo = SqlCatalog(
        "local",
        uri=f"sqlite:///{CATALOGO_ICEBERG}",
        warehouse=f"file://{DIR_WAREHOUSE.resolve()}",
    )
    catalogo.create_namespace_if_not_exists("curated")
    return catalogo


def caminho_landing(nome: str, competencia: str) -> Path:
    """Onde a ingestão gravou essa tabela nesse mês."""
    origem = DIR_LANDING / "erp" / nome if nome in TABELAS_ERP else DIR_LANDING / nome
    return origem / f"competencia={competencia}" / "dados.parquet"


def preparar(bruta: pa.Table, nome: str, fonte: str, competencia: str) -> pa.Table:
    """Aplica os tipos, normaliza o CPF e adiciona os metadados."""
    esquema = pa.schema(list(ESQUEMAS[nome].items()))
    tabela = bruta.select(esquema.names).cast(esquema)

    if nome == "alunos":
        so_digitos = pc.replace_substring_regex(tabela["cpf"], pattern=r"\D", replacement="")
        cpf = pc.utf8_lpad(so_digitos, width=11, padding="0")   # devolve zeros perdidos à esquerda
        tabela = tabela.set_column(tabela.schema.get_field_index("cpf"), "cpf", cpf)

    agora = datetime.now(timezone.utc)
    n = tabela.num_rows
    return (
        tabela
        .append_column("fonte", pa.array([fonte] * n, TEXTO))
        .append_column("competencia", pa.array([competencia] * n, TEXTO))
        .append_column("ingerido_em", pa.array([agora] * n, pa.timestamp("us", tz="UTC")))
    )


def gravar_version_hint(tabela_iceberg) -> None:
    """Anota qual é o metadado atual, para o DuckDB (dbt) achar a versão certa da tabela."""
    atual = Path(tabela_iceberg.metadata_location.removeprefix("file://"))
    versao = atual.name.removesuffix(".metadata.json")
    (atual.parent / "version-hint.text").write_text(versao, encoding="utf-8")


def carregar(competencia: str) -> dict[str, int]:
    """Devolve {tabela: linhas gravadas}."""
    catalogo = abrir_catalogo()
    contagem = {}

    for nome in [*TABELAS_ERP, "retorno_bancario"]:
        do_erp = nome in TABELAS_ERP
        bruta = pq.ParquetFile(caminho_landing(nome, competencia)).read()
        fonte = "erp" if do_erp else "retorno_bancario"
        tabela = preparar(bruta, nome, fonte, competencia)

        destino = catalogo.create_table_if_not_exists(f"curated.{nome}", schema=tabela.schema)
        if do_erp:
            if tabela.num_rows > 0:
                # UPSERT: apaga as linhas com esses ids e grava as novas, num commit só.
                destino.overwrite(tabela, overwrite_filter=In("id", tabela["id"].to_pylist()))
        else:
            destino.overwrite(tabela, overwrite_filter=EqualTo("competencia", competencia))
        gravar_version_hint(destino)

        contagem[nome] = tabela.num_rows
        log.info("%-16s %6d linhas -> curated.%s", nome, tabela.num_rows, nome)

    return contagem


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(carregar(ler_competencia()))
