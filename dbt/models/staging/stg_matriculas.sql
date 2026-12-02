-- Matrículas, com o aluno duplicado trocado pelo aluno mantido (de-para).

select
    m.id                                  as id_matricula,
    coalesce(d.id_mantido, m.id_aluno)    as id_aluno,
    m.id_turma,
    m.data_matricula,
    m.situacao
from {{ ler_curated('matriculas') }} m
left join {{ ler_curated('de_para_aluno') }} d on d.id_duplicado = m.id_aluno
