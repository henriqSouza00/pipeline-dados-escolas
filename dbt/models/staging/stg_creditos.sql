-- Créditos que o banco informou até a data de referência. "Nosso número" é o id da parcela.

select
    nosso_numero                          as id_parcela,
    data_credito,
    valor_creditado
from {{ ler_curated('retorno_bancario') }}
where data_credito <= {{ data_referencia() }}
