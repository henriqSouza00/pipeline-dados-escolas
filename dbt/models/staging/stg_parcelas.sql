-- Parcelas sem as que estão em quarentena (valor zero ou negativo).

select
    p.id                                  as id_parcela,
    p.id_matricula,
    p.numero,
    p.vencimento,
    strftime(p.vencimento, '%Y-%m')       as competencia,
    p.valor,
    p.desconto,
    p.situacao
from {{ ler_curated('parcelas') }} p
where not exists (
    select 1 from {{ ler_curated('quarentena') }} q
    where q.tabela = 'parcelas' and q.id = p.id
)
