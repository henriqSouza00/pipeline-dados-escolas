-- Prevista = recebida + desconto + em aberto, em todos os cursos e meses.

select *
from {{ ref('vw_receita_curso_mes') }}
where receita_prevista <> receita_recebida + desconto_concedido + em_aberto
