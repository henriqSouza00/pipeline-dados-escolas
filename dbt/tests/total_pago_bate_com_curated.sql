-- O total pago no fato tem que ser igual ao da curated (fora a quarentena).
-- Teste do dbt: se esta consulta devolver alguma linha, o teste falha.

with fato as (
    select sum(valor_pago) as total from {{ ref('fato_parcelas') }}
),

curated as (
    select sum(valor_pago) as total
    from {{ ler_curated('pagamentos') }} g
    where g.data_pagamento <= {{ data_referencia() }}
      and g.id not in (select id from {{ ler_curated('quarentena') }} where tabela = 'pagamentos')
)

select fato.total as total_fato, curated.total as total_curated
from fato, curated
where fato.total is distinct from curated.total
