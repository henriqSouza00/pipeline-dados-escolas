{{ config(materialized='view') }}
-- Receita por curso e mês de vencimento. Sempre fecha: prevista = recebida + desconto + em aberto.

select
    t.curso,
    f.competencia,
    sum(f.valor)                                                         as receita_prevista,
    sum(f.valor_pago)                                                    as receita_recebida,
    coalesce(sum(f.valor - f.valor_pago) filter (where f.situacao = 'PAGA'), 0)
                                                                         as desconto_concedido,
    coalesce(sum(f.valor) filter (where f.situacao <> 'PAGA'), 0)        as em_aberto
from {{ ref('fato_parcelas') }} f
join {{ ref('dim_turma') }} t using (sk_turma)
where f.situacao <> 'CANCELADA'
group by t.curso, f.competencia
