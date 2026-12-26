{#
  Cleaning rules shared by every model, so the definition of "equal" exists in one place.

  They reproduce tests/comparison.py exactly:
  - trim spaces, tabs, carriage returns and newlines from both ends;
  - compare numbers as numbers: "11", "11.0" and " 11.00 " all normalise to "11".

  An empty field stays an empty string, not NULL. That is deliberate: `site` is blank in
  about half of the real rows, and in SQL one NULL never equals another, so a NULL key
  would stop two versions of the same row from matching. tests/comparison.py keeps blanks
  as empty strings for the same reason.

  Numbers are kept as normalised text rather than cast to numeric so that a future
  non-numeric value ("n/a", "<0.1") survives as text instead of turning into NULL.
#}

{% macro trimmed_text(column) -%}
    btrim({{ column }}, E' \t\r\n')
{%- endmacro %}


{#
  What counts as a number. Deliberately the same expression as tests/comparison.py:
  optional sign, digits with an optional decimal part, optional exponent.
#}
{% macro number_pattern() -%}
    '^[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?$'
{%- endmacro %}


{% macro normalised_number(column) -%}
    case
        when {{ trimmed_text(column) }} ~ {{ number_pattern() }}
            then trim_scale({{ trimmed_text(column) }}::numeric)::text
        else {{ trimmed_text(column) }}
    end
{%- endmacro %}
