"""Adjacent-version comparison of aggregate or trend rows, using the rules of
docs/hypothesis-test.md: trimmed text, exact decimal equivalence ("11" == "11.0").

Test-only: the production models belong to dbt (V1).
"""

import psycopg
from psycopg import sql

from drainlog.schema import AGGREGATE, TREND

KEYS = {
    AGGREGATE: ("location", "site", "weekstart", "measureid"),
    TREND: ("location", "measureid"),  # not proven unique; used for disappearing keys only
}
VALUES = {AGGREGATE: ("w_avg", "min", "max", "populationcoverage"), TREND: ()}
TABLES = {AGGREGATE: "aggregate_rows", TREND: "trend_rows"}

_NUMBER = r"^[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?$"
# Relative difference at or below this is counted separately as number-formatting noise.
NOISE_TOLERANCE = 1e-9


def _trimmed(column: str) -> sql.Composable:
    return sql.SQL("btrim({}, E' \\t\\r\\n')").format(sql.Identifier(column))


def _normalised(column: str) -> sql.Composable:
    return sql.SQL(
        "CASE WHEN {t} ~ {pattern} THEN trim_scale({t}::numeric)::text ELSE {t} END"
    ).format(t=_trimmed(column), pattern=sql.Literal(_NUMBER))


def _noise_only(column: str) -> sql.Composable:
    """True when the field is equal, or both numbers differ by no more than the tolerance."""
    return sql.SQL(
        "(o.{c} IS NOT DISTINCT FROM n.{c} OR CASE WHEN o.{c} ~ {p} AND n.{c} ~ {p} THEN "
        "abs(o.{c}::numeric - n.{c}::numeric) <= "
        "{tol} * greatest(abs(o.{c}::numeric), abs(n.{c}::numeric)) ELSE false END)"
    ).format(
        c=sql.Identifier(column),
        p=sql.Literal(_NUMBER),
        tol=sql.Literal(NOISE_TOLERANCE),
    )


def compare_versions(conn: psycopg.Connection, dataset: str, sources: list[str]) -> dict:
    """Totals over neighbouring captures (by capture time) whose content differs."""
    keys, values = KEYS[dataset], VALUES[dataset]
    columns = sql.SQL(", ").join(
        [sql.SQL("{} AS {}").format(_trimmed(c), sql.Identifier(c)) for c in keys]
        + [sql.SQL("{} AS {}").format(_normalised(c), sql.Identifier(c)) for c in values]
    )
    same_key = sql.SQL(" AND ").join(
        sql.SQL("o.{c} = n.{c}").format(c=sql.Identifier(c)) for c in keys
    )
    changed = sql.SQL(" OR ").join(
        [sql.SQL("o.{c} IS DISTINCT FROM n.{c}").format(c=sql.Identifier(c)) for c in values]
        or [sql.SQL("false")]
    )
    noise = sql.SQL(" AND ").join([_noise_only(c) for c in values] or [sql.SQL("true")])
    key_list = sql.SQL(", ").join(map(sql.Identifier, keys))

    with conn.transaction():
        conn.execute(
            "CREATE TEMP TABLE pairs ON COMMIT DROP AS "
            "SELECT old_id, new_id, row_number() OVER () AS pair FROM ("
            "  SELECT lag(c.snapshot_id) OVER (ORDER BY c.captured_at) AS old_id,"
            "         c.snapshot_id AS new_id"
            "  FROM raw.captures c JOIN raw.snapshots s ON s.id = c.snapshot_id"
            "  WHERE s.dataset = %s AND s.status = 'loaded' AND c.source = ANY(%s)"
            ") t WHERE old_id <> new_id",
            (dataset, sources),
        )
        conn.execute(
            sql.SQL(
                "CREATE TEMP TABLE versions ON COMMIT DROP AS SELECT snapshot_id, {} FROM {} "
                "WHERE snapshot_id IN (SELECT old_id FROM pairs UNION SELECT new_id FROM pairs)"
            ).format(columns, sql.Identifier("raw", TABLES[dataset]))
        )
        conn.execute(sql.SQL("CREATE INDEX ON versions (snapshot_id, {})").format(key_list))
        conn.execute("ANALYZE versions")

        def count(query: str, **parts: sql.Composable) -> int:
            return conn.execute(sql.SQL(query).format(same=same_key, **parts)).fetchone()[0]

        only_in = (
            "SELECT count(*) FROM (SELECT DISTINCT p.pair, {keys} FROM pairs p "
            "JOIN versions o ON o.snapshot_id = p.{this} WHERE NOT EXISTS ("
            "SELECT 1 FROM versions n WHERE n.snapshot_id = p.{other} AND {same})) t"
        )
        prefixed = sql.SQL(", ").join(sql.SQL("o.{}").format(sql.Identifier(c)) for c in keys)
        matched = (
            "SELECT count(*) FROM pairs p JOIN versions o ON o.snapshot_id = p.old_id "
            "JOIN versions n ON n.snapshot_id = p.new_id AND {same} WHERE {condition}"
        )
        return {
            "pairs": conn.execute("SELECT count(*) FROM pairs").fetchone()[0],
            "removed": count(
                only_in,
                keys=prefixed,
                this=sql.Identifier("old_id"),
                other=sql.Identifier("new_id"),
            ),
            "added": count(
                only_in,
                keys=prefixed,
                this=sql.Identifier("new_id"),
                other=sql.Identifier("old_id"),
            ),
            "changed": count(matched, condition=changed) if values else None,
            "changed_noise_only": count(
                matched, condition=sql.SQL("({}) AND ({})").format(changed, noise)
            )
            if values
            else None,
        }
