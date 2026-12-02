{# Lê uma tabela Iceberg da camada curated.
   Depende de a etapa curated gravar metadata/version-hint.text (ver docs/decisoes.md, "Em aberto"). #}
{% macro ler_curated(tabela) -%}
  iceberg_scan('{{ var("warehouse") }}/curated.db/{{ tabela }}', allow_moved_paths = true)
{%- endmacro %}
