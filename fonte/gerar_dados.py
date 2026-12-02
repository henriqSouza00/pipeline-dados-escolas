"""Gera os dados fictícios do ERP escolar e os arquivos de retorno bancário.

Saídas:
  fonte/mysql/02_dados.sql            -> carregado pelo MySQL no primeiro `docker compose up`
  fonte/retorno_bancario/AAAA-MM.json -> um arquivo por mês, como se viesse da API do banco

Os dados vêm com DEFEITOS PLANTADOS, de propósito, para a camada de qualidade pegar.
A lista está em docs/defeitos_plantados.md (sem os ids: descobrir é parte do exercício).

Só biblioteca padrão. Semente fixa: rodar duas vezes gera o mesmo resultado.
    python fonte/gerar_dados.py
"""

from __future__ import annotations

import calendar
import json
import random
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

SEMENTE = 42
ANO = 2026
MESES = range(1, 7)  # jan a jun/2026
ALUNOS = 1200

RAIZ = Path(__file__).resolve().parent
SAIDA_SQL = RAIZ / "mysql" / "02_dados.sql"
SAIDA_RETORNO = RAIZ / "retorno_bancario"

NOMES = ["Ana", "Bruno", "Carla", "Daniel", "Eduarda", "Felipe", "Gabriela", "Henrique",
         "Isabela", "João", "Larissa", "Lucas", "Mariana", "Miguel", "Natália", "Otávio",
         "Paula", "Rafael", "Sofia", "Thiago", "Valentina", "Vinícius", "Yasmin", "Arthur",
         "Beatriz", "Caio", "Helena", "Davi", "Laura", "Pedro"]
SOBRENOMES = ["Silva", "Santos", "Oliveira", "Souza", "Lima", "Pereira", "Costa", "Ferreira",
              "Almeida", "Ribeiro", "Carvalho", "Gomes", "Martins", "Rocha", "Barbosa",
              "Araújo", "Melo", "Cardoso", "Teixeira", "Moreira"]

UNIDADES = [(1, "Unidade Centro", "São Paulo"), (2, "Unidade Norte", "Guarulhos"),
            (3, "Unidade Oeste", "Osasco")]
CURSOS = [(1, "Infantil", "Infantil"), (2, "1º ao 5º ano", "Fundamental I"),
          (3, "6º ao 9º ano", "Fundamental II"), (4, "Ensino Médio", "Médio")]
MENSALIDADE = {1: Decimal("1450.00"), 2: Decimal("1680.00"),
               3: Decimal("1890.00"), 4: Decimal("2150.00")}

rnd = random.Random(SEMENTE)


# ---------------------------------------------------------------- utilidades
def cpf_valido() -> str:
    base = [rnd.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        soma = sum(d * p for d, p in zip(base, range(len(base) + 1, 1, -1)))
        dv = (soma * 10) % 11
        base.append(0 if dv == 10 else dv)
    return "".join(map(str, base))


def mascarar(cpf: str) -> str:
    return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"


def momento_no_mes(mes: int) -> datetime:
    ultimo = calendar.monthrange(ANO, mes)[1]
    return datetime(ANO, mes, rnd.randint(1, ultimo), rnd.randint(7, 19), rnd.randint(0, 59))


def sql_valor(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, (int, Decimal)):
        return str(v)
    if isinstance(v, datetime):
        return f"'{v:%Y-%m-%d %H:%M:%S}'"
    if isinstance(v, date):
        return f"'{v:%Y-%m-%d}'"
    return "'" + str(v).replace("'", "''") + "'"


def insert(tabela: str, colunas: list[str], linhas: list[tuple], lote: int = 500) -> str:
    partes = []
    for i in range(0, len(linhas), lote):
        valores = ",\n".join("(" + ", ".join(sql_valor(v) for v in l) + ")"
                             for l in linhas[i:i + lote])
        partes.append(f"INSERT INTO {tabela} ({', '.join(colunas)}) VALUES\n{valores};")
    return "\n\n".join(partes)


# ---------------------------------------------------------------- geração
def gerar():
    turmas, tid = [], 1
    for u, _, _ in UNIDADES:
        for c, _, _ in CURSOS:
            for letra in "AB":
                turmas.append((tid, u, c, ANO, f"{CURSOS[c - 1][1][:12]} {letra}"))
                tid += 1

    # alunos
    alunos = []
    for i in range(1, ALUNOS + 1):
        nome = f"{rnd.choice(NOMES)} {rnd.choice(SOBRENOMES)} {rnd.choice(SOBRENOMES)}"
        cpf = cpf_valido()
        cpf = mascarar(cpf) if rnd.random() < 0.4 else cpf          # máscara inconsistente
        nasc = date(rnd.randint(2008, 2022), rnd.randint(1, 12), rnd.randint(1, 28))
        email = f"{nome.split()[0].lower()}.{i}@exemplo.com.br"
        alunos.append([i, nome, cpf, nasc, email, momento_no_mes(1)])

    # DEFEITO: CPF com dígito verificador errado (~2%)
    for a in rnd.sample(alunos, int(ALUNOS * 0.02)):
        digitos = [c for c in a[2] if c.isdigit()]
        digitos[-1] = str((int(digitos[-1]) + 1) % 10)
        a[2] = "".join(digitos)
    # DEFEITO: "data padrão" de nascimento (~1%)
    for a in rnd.sample(alunos, int(ALUNOS * 0.01)):
        a[3] = date(1900, 1, 1)
    # DEFEITO: aluno cadastrado duas vezes, mesmo CPF, nome com grafia diferente (~3%)
    proximo = ALUNOS + 1
    duplicados = []
    for a in rnd.sample(alunos, int(ALUNOS * 0.03)):
        nome2 = a[1].upper() if rnd.random() < 0.5 else a[1].replace(" ", "  ", 1)
        cpf2 = "".join(c for c in a[2] if c.isdigit())
        duplicados.append([proximo, nome2, cpf2, a[3], None, momento_no_mes(rnd.choice(MESES))])
        proximo += 1
    alunos += duplicados

    # matrículas: uma por aluno
    matriculas = []
    for a in alunos:
        turma = rnd.choice(turmas)
        situacao = rnd.choices(["ATIVA", "CANCELADA", "TRANSFERIDA"], [92, 5, 3])[0]
        atualizado = momento_no_mes(rnd.choice(list(MESES))) if situacao != "ATIVA" else a[5]
        matriculas.append((a[0], a[0], turma[0], date(ANO, 1, rnd.randint(5, 30)),
                           situacao, atualizado, turma[2]))

    # parcelas: jan a jun, uma por mês
    parcelas, pid = [], 1
    for m in matriculas:
        valor = MENSALIDADE[m[6]]
        desconto = (valor * Decimal(rnd.choice(["0", "0", "0", "0.05", "0.10", "0.50"]))).quantize(Decimal("0.01"))
        for mes in MESES:
            situacao = "CANCELADA" if m[4] != "ATIVA" and mes >= m[5].month else "ABERTA"
            parcelas.append([pid, m[0], mes, date(ANO, mes, 10), valor, desconto, situacao,
                             datetime(ANO, 1, 2, 8, 0)])
            pid += 1
    # DEFEITO: parcela com valor zerado ou negativo (6 casos)
    for p in rnd.sample(parcelas, 6):
        p[4] = rnd.choice([Decimal("0.00"), Decimal("-1450.00")])

    # pagamentos + retorno bancário
    pagamentos, retorno, gid = [], {mes: [] for mes in MESES}, 1
    for p in parcelas:
        if p[6] != "ABERTA" or p[4] <= 0 or rnd.random() < 0.12:     # ~12% inadimplência
            continue
        atraso = rnd.choices([0, rnd.randint(1, 25)], [80, 20])[0]
        data_pg = p[3] - timedelta(days=rnd.randint(0, 8)) + timedelta(days=atraso)
        valor_pago = p[4] - (p[5] if atraso == 0 else 0)
        forma = rnd.choices(["BOLETO", "PIX", "CARTAO"], [60, 30, 10])[0]
        momento = datetime.combine(data_pg, datetime.min.time()) + timedelta(hours=rnd.randint(8, 20))
        pagamentos.append((gid, p[0], data_pg, valor_pago, forma, momento))
        p[6], p[7] = "PAGA", momento
        if forma == "BOLETO":
            credito = data_pg + timedelta(days=rnd.choice([1, 1, 2]))
            if credito.year == ANO and credito.month in MESES:
                retorno[credito.month].append({
                    "nosso_numero": p[0], "data_credito": credito.isoformat(),
                    "valor_creditado": str(valor_pago), "banco": "341"})
        gid += 1

    # DEFEITO: pagamento órfão (parcela que não existe)
    for _ in range(4):
        d = date(ANO, rnd.choice(list(MESES)), rnd.randint(1, 28))
        pagamentos.append((gid, pid + rnd.randint(100, 900), d, Decimal("1680.00"), "PIX",
                           datetime.combine(d, datetime.min.time())))
        gid += 1
    # DEFEITO: banco creditou valor diferente do pagamento registrado (5 casos)
    todos = [r for lista in retorno.values() for r in lista]
    for r in rnd.sample(todos, 5):
        r["valor_creditado"] = str(Decimal(r["valor_creditado"]) - Decimal("100.00"))
    # DEFEITO: crédito no banco sem pagamento no ERP (3 casos)
    abertas = [p for p in parcelas if p[6] == "ABERTA" and p[4] > 0]
    for p in rnd.sample(abertas, 3):
        retorno[p[3].month].append({"nosso_numero": p[0], "data_credito": p[3].isoformat(),
                                    "valor_creditado": str(p[4]), "banco": "341"})

    return turmas, alunos, matriculas, parcelas, pagamentos, retorno


def main():
    turmas, alunos, matriculas, parcelas, pagamentos, retorno = gerar()
    blocos = [
        "-- GERADO por fonte/gerar_dados.py. Não editar à mão.",
        "SET NAMES utf8mb4;  -- sem isso o cliente da imagem lê o arquivo como latin1 e grava 'SÃ£o'",
        "USE erp_escolar;",
        insert("unidades", ["id", "nome", "cidade"], UNIDADES),
        insert("cursos", ["id", "nome", "nivel"], CURSOS),
        insert("turmas", ["id", "id_unidade", "id_curso", "ano_letivo", "nome"], turmas),
        insert("alunos", ["id", "nome", "cpf", "data_nascimento", "email", "atualizado_em"],
               [tuple(a) for a in alunos]),
        insert("matriculas", ["id", "id_aluno", "id_turma", "data_matricula", "situacao",
                              "atualizado_em"], [m[:6] for m in matriculas]),
        insert("parcelas", ["id", "id_matricula", "numero", "vencimento", "valor", "desconto",
                            "situacao", "atualizado_em"], [tuple(p) for p in parcelas]),
        insert("pagamentos", ["id", "id_parcela", "data_pagamento", "valor_pago", "forma",
                              "atualizado_em"], pagamentos),
    ]
    SAIDA_SQL.write_text("\n\n".join(blocos) + "\n", encoding="utf-8")

    SAIDA_RETORNO.mkdir(exist_ok=True)
    for mes, itens in retorno.items():
        arq = SAIDA_RETORNO / f"{ANO}-{mes:02d}.json"
        arq.write_text(json.dumps({"banco": "341", "competencia": f"{ANO}-{mes:02d}",
                                   "creditos": itens}, ensure_ascii=False, indent=1),
                       encoding="utf-8")

    print(f"alunos={len(alunos)} matriculas={len(matriculas)} parcelas={len(parcelas)} "
          f"pagamentos={len(pagamentos)} creditos={sum(len(v) for v in retorno.values())}")


if __name__ == "__main__":
    main()
