-- 1 linha por boleto: o que o ERP diz que foi pago x o que o banco diz que creditou.
-- PIX e cartão não entram, porque não aparecem no retorno de boleto.

with boletos as (
    select id_parcela, max(data_pagamento) as data_pagamento, sum(valor_pago) as valor_pago
    from {{ ref('stg_pagamentos') }}
    where forma = 'BOLETO'
    group by id_parcela
),

creditos as (
    select id_parcela, max(data_credito) as data_credito, sum(valor_creditado) as valor_creditado
    from {{ ref('stg_creditos') }}
    group by id_parcela
)

select
    id_parcela,
    b.data_pagamento,
    b.valor_pago,
    c.data_credito,
    c.valor_creditado,
    coalesce(c.valor_creditado, 0) - coalesce(b.valor_pago, 0)    as diferenca,
    case
        when b.valor_pago is null                                 then 'CREDITO_SEM_PAGAMENTO'
        -- O banco leva até 2 dias: pagamento do fim do mês ainda está no prazo.
        when c.valor_creditado is null
             and b.data_pagamento + 2 > {{ data_referencia() }}   then 'AGUARDANDO_CREDITO'
        when c.valor_creditado is null                            then 'SEM_CREDITO'
        when c.valor_creditado <> b.valor_pago                    then 'DIVERGENTE'
        else 'OK'
    end                                                           as status
from boletos b
full outer join creditos c using (id_parcela)
