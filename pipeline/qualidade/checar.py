"""Regras de qualidade sobre a curated. Duas categorias:

BLOQUEANTE  -> se falhar, o script termina com código != 0 e a DAG para antes do dbt.
QUARENTENA  -> o registro é anotado em curated.quarentena com (tabela, id, regra, motivo, competencia)
               e o pipeline segue. Nada é apagado da tabela original.

DEDUPLICAÇÃO -> alunos com o mesmo CPF válido e o mesmo nome (sem ligar para maiúsculas e espaços):
               mantém o id mais antigo e registra o par em curated.de_para_aluno.

As regras olham a curated INTEIRA, e a quarentena é refeita a cada execução. Assim, rodar de novo não
duplica, e um registro corrigido na fonte sai da quarentena sozinho.

As divergências com o banco (defeitos 7 e 8) não são checadas aqui: são a conciliação, feita no dbt.

SAÍDA: um resumo por regra em dados/relatorios/AAAA-MM.md.
"""

import logging

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.config import DIR_DADOS, ler_competencia
from pipeline.curated.carregar_iceberg import (
    ESQUEMAS,
    abrir_catalogo,
    caminho_landing,
    gravar_version_hint,
)

log = logging.getLogger(__name__)

# (regra, tabela, condição que indica DEFEITO, motivo)
REGRAS_QUARENTENA = [
    ("cpf_invalido", "alunos",
     "NOT coalesce(cpf_valido(cpf), false)",
     "CPF vazio ou com dígito verificador errado"),
    ("nascimento_padrao", "alunos",
     "data_nascimento = DATE '1900-01-01'",
     "data de nascimento 1900-01-01 (valor padrão do sistema)"),
    ("valor_nao_positivo", "parcelas",
     "valor <= 0",
     "parcela com valor zero ou negativo"),
    ("pagamento_orfao", "pagamentos",
     "NOT EXISTS (SELECT 1 FROM parcelas p WHERE p.id = t.id_parcela)",
     "pagamento de uma parcela que não existe"),
]

SQL_DE_PARA = r"""
    WITH validos AS (
        SELECT id, nome, cpf,
               lower(trim(regexp_replace(nome, '\s+', ' ', 'g'))) AS nome_normalizado
        FROM alunos
        WHERE cpf_valido(cpf)
    ),
    com_mantido AS (
        SELECT *, min(id) OVER (PARTITION BY cpf, nome_normalizado) AS id_mantido
        FROM validos
    )
    SELECT d.id AS id_duplicado, d.id_mantido, d.cpf,
           d.nome AS nome_duplicado, m.nome AS nome_mantido
    FROM com_mantido d
    JOIN alunos m ON m.id = d.id_mantido
    WHERE d.id <> d.id_mantido
    ORDER BY d.id
"""

ESQUEMA_QUARENTENA = pa.schema([
    ("tabela", pa.string()), ("id", pa.int64()), ("regra", pa.string()),
    ("motivo", pa.string()), ("competencia", pa.string()),
])
ESQUEMA_DE_PARA = pa.schema([
    ("id_duplicado", pa.int64()), ("id_mantido", pa.int64()), ("cpf", pa.string()),
    ("nome_duplicado", pa.string()), ("nome_mantido", pa.string()),
])


def cpf_valido(cpf: str) -> bool:
    """Confere os dois dígitos verificadores do CPF (só números, 11 posições)."""
    if len(cpf) != 11 or not cpf.isdigit() or len(set(cpf)) == 1:   # 111.111.111-11 não vale
        return False
    numeros = [int(c) for c in cpf]
    for posicao in (9, 10):
        soma = sum(n * peso for n, peso in zip(numeros[:posicao], range(posicao + 1, 1, -1)))
        if (soma * 10) % 11 % 10 != numeros[posicao]:
            return False
    return True


def abrir_consulta(catalogo) -> duckdb.DuckDBPyConnection:
    """Deixa as tabelas da curated e a função cpf_valido disponíveis para SQL."""
    con = duckdb.connect()
    con.create_function("cpf_valido", cpf_valido, ["VARCHAR"], "BOOLEAN")
    for nome in ESQUEMAS:
        con.register(nome, catalogo.load_table(f"curated.{nome}").scan().to_arrow())
    return con


def checar_bloqueantes(con, competencia: str) -> list[tuple[str, int, int]]:
    """Devolve [(regra, verificados, falharam)]."""
    resultados = []
    for nome in ESQUEMAS:
        chave = "nosso_numero" if nome == "retorno_bancario" else "id"

        # Conferência origem x destino: tudo que chegou na landing tem que estar na curated.
        con.register("origem", pq.ParquetFile(caminho_landing(nome, competencia)).read())
        verificados, faltando = con.execute(f"""
            SELECT count(*), count(*) FILTER (
                WHERE NOT EXISTS (SELECT 1 FROM {nome} c WHERE c.{chave} = origem.{chave}))
            FROM origem
        """).fetchone()
        resultados.append((f"{nome}: chegou tudo da landing", verificados, faltando))

        # Nulo não conta no count(DISTINCT), então esta conta pega nulos e repetidos.
        # No retorno, o banco pode creditar o mesmo boleto duas vezes: só o nulo é erro.
        conta = f"count({chave})" if nome == "retorno_bancario" else f"count(DISTINCT {chave})"
        regra = "sem chave nula" if nome == "retorno_bancario" else "id sem nulo nem repetido"
        verificados, falharam = con.execute(
            f"SELECT count(*), count(*) - {conta} FROM {nome}").fetchone()
        resultados.append((f"{nome}: {regra}", verificados, falharam))
    return resultados


def checar_quarentena(con) -> tuple[list[tuple[str, int, int]], pa.Table]:
    """Roda cada regra e devolve o resumo e os registros com defeito."""
    resumo, partes = [], []
    for regra, nome, condicao, motivo in REGRAS_QUARENTENA:
        defeitos = con.execute(f"""
            SELECT '{nome}' AS tabela, id, '{regra}' AS regra, '{motivo}' AS motivo, competencia
            FROM {nome} t
            WHERE {condicao}
            ORDER BY id
        """).fetch_arrow_table().cast(ESQUEMA_QUARENTENA)
        verificados = con.execute(f"SELECT count(*) FROM {nome}").fetchone()[0]
        resumo.append((f"{nome}: {regra}", verificados, defeitos.num_rows))
        partes.append(defeitos)
    return resumo, pa.concat_tables(partes)


def gravar(catalogo, nome: str, tabela: pa.Table) -> None:
    """Substitui a tabela inteira."""
    destino = catalogo.create_table_if_not_exists(f"curated.{nome}", schema=tabela.schema)
    destino.overwrite(tabela)
    gravar_version_hint(destino)


def gravar_relatorio(competencia: str, aprovado: bool, secoes: dict) -> None:
    linhas = [f"# Qualidade: {competencia}", "",
              f"Resultado: **{'APROVADO' if aprovado else 'BLOQUEADO'}**", ""]
    for titulo, resultados in secoes.items():
        linhas += [f"## {titulo}", "", "| Regra | Verificados | Falharam |", "|---|---:|---:|"]
        linhas += [f"| {regra} | {total} | {falhas} |" for regra, total, falhas in resultados]
        linhas.append("")
    pasta = DIR_DADOS / "relatorios"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / f"{competencia}.md").write_text("\n".join(linhas), encoding="utf-8")


def checar(competencia: str) -> bool:
    """Devolve True se nenhuma regra bloqueante falhou."""
    catalogo = abrir_catalogo()
    con = abrir_consulta(catalogo)

    bloqueantes = checar_bloqueantes(con, competencia)
    aprovado = all(falhas == 0 for _, _, falhas in bloqueantes)
    secoes = {"Bloqueantes": bloqueantes}

    if aprovado:
        resumo, quarentena = checar_quarentena(con)
        de_para = con.execute(SQL_DE_PARA).fetch_arrow_table().cast(ESQUEMA_DE_PARA)
        gravar(catalogo, "quarentena", quarentena)
        gravar(catalogo, "de_para_aluno", de_para)
        total_alunos = con.execute("SELECT count(*) FROM alunos").fetchone()[0]
        secoes["Quarentena"] = resumo
        secoes["Deduplicação"] = [("alunos: cadastro duplicado", total_alunos, de_para.num_rows)]

    for titulo, resultados in secoes.items():
        for regra, total, falhas in resultados:
            log.info("%-12s %-45s verificados=%5d falharam=%d", titulo, regra, total, falhas)
    gravar_relatorio(competencia, aprovado, secoes)
    return aprovado


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    raise SystemExit(0 if checar(ler_competencia()) else 1)
