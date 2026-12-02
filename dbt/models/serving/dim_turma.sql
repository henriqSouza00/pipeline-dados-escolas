-- 1 linha por turma, já com o curso e a unidade (sem precisar de mais joins na análise).

select
    md5(cast(t.id as varchar))    as sk_turma,
    t.id                          as id_turma,
    t.nome                        as turma,
    t.ano_letivo,
    c.nome                        as curso,
    c.nivel,
    u.nome                        as unidade,
    u.cidade
from {{ ler_curated('turmas') }} t
join {{ ler_curated('cursos') }} c   on c.id = t.id_curso
join {{ ler_curated('unidades') }} u on u.id = t.id_unidade
