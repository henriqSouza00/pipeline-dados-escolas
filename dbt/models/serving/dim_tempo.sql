-- 1 linha por dia de 2026.

select
    cast(dia as date)            as data,
    year(dia)                    as ano,
    quarter(dia)                 as trimestre,
    month(dia)                   as mes,
    strftime(dia, '%Y-%m')       as competencia,
    isodow(dia)                  as dia_semana,      -- 1 = segunda, 7 = domingo
    isodow(dia) >= 6             as fim_de_semana
from range(timestamp '2026-01-01', timestamp '2027-01-01', interval 1 day) as t(dia)
