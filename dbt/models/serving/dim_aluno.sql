-- 1 linha por aluno. CPF e e-mail ficam de fora: nenhuma análise precisa deles (LGPD).
-- A linha -1 recebe as parcelas de alunos em quarentena: o dinheiro conta, mesmo com cadastro ruim.

select
    md5(cast(id_aluno as varchar))    as sk_aluno,
    id_aluno,
    nome,
    data_nascimento
from {{ ref('stg_alunos') }}

union all

select md5('-1'), -1, 'Cadastro em quarentena', null
