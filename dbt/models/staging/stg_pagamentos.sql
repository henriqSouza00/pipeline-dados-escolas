-- Pagamentos feitos até a data de referência, sem os que estão em quarentena (órfãos).

select
    g.id                                  as id_pagamento,
    g.id_parcela,
    g.data_pagamento,
    g.valor_pago,
    g.forma
from {{ ler_curated('pagamentos') }} g
where g.data_pagamento <= {{ data_referencia() }}
  and not exists (
    select 1 from {{ ler_curated('quarentena') }} q
    where q.tabela = 'pagamentos' and q.id = g.id
)
