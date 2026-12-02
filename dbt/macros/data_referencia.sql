{# Último dia da competência. Os números são a "foto" desse dia: pagamento feito depois não conta. #}
{% macro data_referencia() -%}
  last_day(cast('{{ var("competencia") }}-01' as date))
{%- endmacro %}
