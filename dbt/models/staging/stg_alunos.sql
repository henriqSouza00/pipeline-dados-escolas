-- Exemplo de modelo de staging: renomeia, tipa e aplica o de-para de duplicados.
-- Os demais (stg_matriculas, stg_parcelas, stg_pagamentos, stg_creditos) seguem o mesmo molde.

with alunos as (
    select * from {{ ler_curated('alunos') }}
),

quarentena as (
    select id from {{ ler_curated('quarentena') }}
    where tabela = 'alunos'
),

de_para as (
    select id_duplicado, id_mantido from {{ ler_curated('de_para_aluno') }}
)

select
    a.id                          as id_aluno,
    a.nome,
    a.cpf,
    a.data_nascimento,
    a.email,
    a.ingerido_em
from alunos a
left join de_para d on d.id_duplicado = a.id
where d.id_duplicado is null                       -- duplicado some; o mantido fica
  and a.id not in (select id from quarentena)
