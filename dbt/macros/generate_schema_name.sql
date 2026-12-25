{#
  dbt's built-in rule concatenates the profile schema with the model's custom schema:
  `analytics` + `staging` becomes `analytics_staging`. This override is the standard
  replacement: use the custom schema exactly as written, and fall back to the profile
  schema only when a model has no custom schema.

  Result: staging models live in `staging`, marts in `marts`, and nothing lands in an
  `analytics_*` schema that nobody expects.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- set default_schema = target.schema -%}
    {%- if custom_schema_name is none -%}
        {{ default_schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
