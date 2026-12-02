"""Retorno bancário (JSON mensal) -> landing em Parquet.

O QUE ESTA ETAPA FAZ
1. Lê  DIR_RETORNO/AAAA-MM.json  (lista em "creditos").
2. Se o arquivo da competência não existir, falha com mensagem clara (arquivo atrasado é um
   problema operacional real, não pode passar em silêncio).
3. Grava em  landing/retorno_bancario/competencia=AAAA-MM/dados.parquet , sem transformar.
4. É reprocessável, igual à extração do ERP.
"""

import json
import logging

import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.config import DIR_LANDING, DIR_RETORNO, ler_competencia

log = logging.getLogger(__name__)

# Data e valor ficam como TEXTO, do jeito que o banco mandou. Converter é trabalho da curated.
ESQUEMA = pa.schema([
    ("nosso_numero", pa.int64()),        # é o id da parcela no ERP
    ("data_credito", pa.string()),
    ("valor_creditado", pa.string()),
    ("banco", pa.string()),
])


def extrair(competencia: str) -> int:
    """Devolve quantos créditos foram gravados."""
    arquivo = DIR_RETORNO / f"{competencia}.json"
    if not arquivo.exists():
        raise FileNotFoundError(f"retorno bancário de {competencia} não chegou: {arquivo}")

    conteudo = json.loads(arquivo.read_text(encoding="utf-8"))
    if conteudo["competencia"] != competencia:
        # Arquivo com o nome de um mês e o conteúdo de outro.
        raise ValueError(f"{arquivo} diz ser da competência {conteudo['competencia']}")

    tabela = pa.Table.from_pylist(conteudo["creditos"], schema=ESQUEMA)

    pasta = DIR_LANDING / "retorno_bancario" / f"competencia={competencia}"
    pasta.mkdir(parents=True, exist_ok=True)
    pq.write_table(tabela, pasta / "dados.parquet")   # sobrescreve = reprocessável

    log.info("retorno_bancario %d créditos -> %s", tabela.num_rows, pasta)
    return tabela.num_rows


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(extrair(ler_competencia()))
