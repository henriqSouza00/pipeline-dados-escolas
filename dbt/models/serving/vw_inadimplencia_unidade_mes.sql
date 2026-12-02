{{ config(materialized='view') }}
-- Das parcelas que já venceram, quanto não foi pago? Por unidade e mês de vencimento.

select
    t.unidade,
    f.competencia,
    count(*)                                                        as parcelas_vencidas,
    count(*) filter (where f.situacao = 'VENCIDA')                  as parcelas_em_atraso,
    coalesce(sum(f.valor) filter (where f.situacao = 'VENCIDA'), 0) as valor_em_atraso,
    round(100.0 * count(*) filter (where f.situacao = 'VENCIDA') / count(*), 2)
                                                                    as pct_inadimplencia
from {{ ref('fato_parcelas') }} f
join {{ ref('dim_turma') }} t using (sk_turma)
where f.situacao <> 'CANCELADA'
  and f.vencimento <= {{ data_referencia() }}
group by t.unidade, f.competencia
