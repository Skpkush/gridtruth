{# Pull-request builds read the last 45 days only, to stay inside the free daily quota. #}
{% macro recent_only(period_column) %}
    {%- if target.name == 'ci' -%}
        where {{ period_column }} >= date_format(date_sub(current_date(), 45), 'yyyy-MM-dd')
    {%- endif -%}
{% endmacro %}
