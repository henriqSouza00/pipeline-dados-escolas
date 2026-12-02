-- 1 linha por parcela, com a situação dela no último dia da competência.

with pagos as (
    -- Soma antes do join: se houver dois pagamentos, a parcela não duplica.
    select id_parcela, max(data_pagamento) as data_pagamento, sum(valor_pago) as valor_pago
    from {{ ref('stg_pagamentos') }}
    group by id_parcela
)

select
    p.id_parcela,
    coalesce(a.sk_aluno, md5('-1'))            as sk_aluno,
    t.sk_turma,
    p.vencimento,
    p.competencia,
    p.valor,
    p.desconto,
    coalesce(g.valor_pago, 0)                  as valor_pago,
    g.data_pagamento,
    case
        when g.id_parcela is not null               then 'PAGA'
        when p.situacao = 'CANCELADA'               then 'CANCELADA'
        when p.vencimento <= {{ data_referencia() }} then 'VENCIDA'
        else 'A_VENCER'
    end                                        as situacao,
    case
        when g.id_parcela is null and p.situacao = 'CANCELADA' then 0
        else greatest(0, date_diff('day', p.vencimento,
                                   coalesce(g.data_pagamento, {{ data_referencia() }})))
    end                                        as dias_atraso
from {{ ref('stg_parcelas') }} p
left join {{ ref('stg_matriculas') }} m on m.id_matricula = p.id_matricula
left join {{ ref('dim_aluno') }} a      on a.id_aluno = m.id_aluno
left join {{ ref('dim_turma') }} t      on t.id_turma = m.id_turma
left join pagos g                       on g.id_parcela = p.id_parcela
