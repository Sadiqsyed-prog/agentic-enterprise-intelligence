"""Strict AST-level read-only SQL policy validator using sqlglot."""

import re
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp

from app.analytics.schema_policy import (
    ALLOWED_ANALYTICS_SCHEMA,
    BLOCKED_SQL_FUNCTIONS,
    FORBIDDEN_TABLES_AND_SCHEMAS,
)

_COMMENT_OR_CONTROL_RE = re.compile(r"(--|/\*|\*/)")
_DANGEROUS_KEYWORD_RE = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|replace|grant|revoke|"
    r"attach|detach|pragma|copy|call|execute|exec|vacuum|analyze|reindex|merge)\b",
    re.IGNORECASE,
)


@dataclass
class SQLValidationResult:
    """Result of deterministic AST policy inspection."""

    is_valid: bool
    sanitized_sql: str | None
    referenced_tables: list[str] = field(default_factory=list)
    reason: str = "ok"
    violation_code: str | None = None


def _collect_select_aliases(root: exp.Expression) -> set[str]:
    aliases: set[str] = set()
    for node in root.find_all(exp.Alias):
        alias_name = node.alias
        if alias_name:
            aliases.add(alias_name.lower())
    return aliases


def _collect_cte_names(root: exp.Expression) -> set[str]:
    cte_names: set[str] = set()
    for cte in root.find_all(exp.CTE):
        alias = cte.alias_or_name
        if alias:
            cte_names.add(alias.lower())
    return cte_names


def _validate_select_tree(node: exp.Expression) -> str | None:
    if isinstance(node, exp.Select):
        return None
    if isinstance(node, exp.Union):
        left_err = _validate_select_tree(node.this)
        if left_err:
            return left_err
        return _validate_select_tree(node.expression)
    return f"Disallowed SQL root statement type: {type(node).__name__}. Only SELECT is permitted."


def validate_readonly_sql(
    raw_sql: str,
    *,
    dialect: str = "sqlite",
    max_rows: int = 100,
) -> SQLValidationResult:
    """Parse and strictly enforce read-only SELECT policy on a SQL candidate."""
    candidate = (raw_sql or "").strip()
    if not candidate:
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason="Empty SQL query is not allowed.",
            violation_code="empty_sql",
        )
    if len(candidate) > 4000:
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason="SQL query exceeds 4000-character safety limit.",
            violation_code="sql_too_long",
        )
    if _COMMENT_OR_CONTROL_RE.search(candidate):
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason="SQL comments (-- or /* */) are prohibited by policy.",
            violation_code="comments_blocked",
        )

    # Allow at most a single trailing semicolon; reject multi-statement payloads.
    stripped = candidate.rstrip(";").strip()
    if ";" in stripped:
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason="Multiple SQL statements are prohibited.",
            violation_code="multi_statement_blocked",
        )

    kw_match = _DANGEROUS_KEYWORD_RE.search(stripped)
    if kw_match:
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason=f"Unsafe SQL keyword '{kw_match.group(1).upper()}' is blocked.",
            violation_code="dml_ddl_keyword_blocked",
        )

    try:
        parsed_list = sqlglot.parse(stripped, read=dialect)
    except Exception as exc:
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason=f"SQL syntax rejected by AST parser: {exc}",
            violation_code="parse_error",
        )

    if len(parsed_list) != 1 or parsed_list[0] is None:
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason="Exactly one SELECT statement is required.",
            violation_code="invalid_statement_count",
        )

    root = parsed_list[0]
    tree_err = _validate_select_tree(root)
    if tree_err:
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason=tree_err,
            violation_code="non_select_ast",
        )

    # Block any non-SELECT command nodes nested inside subqueries.
    forbidden_nodes = (
        exp.Insert,
        exp.Update,
        exp.Delete,
        exp.Drop,
        exp.Create,
        exp.Alter,
        exp.Command,
        exp.Pragma,
        exp.Set,
    )
    for bad_node in root.find_all(*forbidden_nodes):
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason=f"Disallowed nested SQL construct: {type(bad_node).__name__}.",
            violation_code="forbidden_ast_node",
        )

    cte_names = _collect_cte_names(root)
    select_aliases = _collect_select_aliases(root)

    # Validate tables and build alias -> real table mapping.
    referenced_tables: list[str] = []
    alias_to_table: dict[str, str] = {}
    for table_node in root.find_all(exp.Table):
        schema_name = (table_node.db or "").strip().lower()
        table_name = (table_node.name or "").strip().lower()

        if schema_name and schema_name not in {"analytics", "main"}:
            return SQLValidationResult(
                is_valid=False,
                sanitized_sql=None,
                reason=f"Schema '{schema_name}' is outside the analytics allowlist.",
                violation_code="forbidden_schema",
            )
        is_forbidden_tbl = table_name in FORBIDDEN_TABLES_AND_SCHEMAS
        is_forbidden_sch = schema_name in FORBIDDEN_TABLES_AND_SCHEMAS
        if is_forbidden_tbl or is_forbidden_sch:
            return SQLValidationResult(
                is_valid=False,
                sanitized_sql=None,
                reason=f"Access to restricted table '{table_name}' is prohibited.",
                violation_code="forbidden_table",
            )
        if table_name in cte_names:
            continue
        if table_name not in ALLOWED_ANALYTICS_SCHEMA:
            return SQLValidationResult(
                is_valid=False,
                sanitized_sql=None,
                reason=f"Table '{table_name}' is not in the allowlisted analytics schema.",
                violation_code="table_not_allowlisted",
            )
        if table_name not in referenced_tables:
            referenced_tables.append(table_name)
        alias = (table_node.alias or table_name).strip().lower()
        alias_to_table[alias] = table_name
        alias_to_table[table_name] = table_name

    if not referenced_tables:
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason="Query must reference at least one allowlisted analytics table.",
            violation_code="no_allowlisted_table",
        )

    # Disallow SELECT * wildcard projections except COUNT(*).
    for star in root.find_all(exp.Star):
        if not isinstance(star.parent, exp.Count):
            return SQLValidationResult(
                is_valid=False,
                sanitized_sql=None,
                reason="Wildcard SELECT * is disallowed; specify explicit allowlisted columns.",
                violation_code="wildcard_star_blocked",
            )

    # Block dangerous or unapproved SQL functions (including sqlglot exp.Anonymous nodes).
    for anon in root.find_all(exp.Anonymous):
        anon_name = str(anon.name or anon.this or "").strip().lower()
        return SQLValidationResult(
            is_valid=False,
            sanitized_sql=None,
            reason=f"Blocked or unapproved SQL function '{anon_name}' is prohibited.",
            violation_code="blocked_function",
        )

    for fn in root.find_all(exp.Func):
        fn_name = (fn.sql_name() or "").strip().lower()
        if fn_name in BLOCKED_SQL_FUNCTIONS:
            return SQLValidationResult(
                is_valid=False,
                sanitized_sql=None,
                reason=f"Blocked SQL function '{fn_name}' is prohibited.",
                violation_code="blocked_function",
            )

    # Validate referenced columns against allowlist.
    allowed_union_cols: set[str] = set()
    for tbl in referenced_tables:
        allowed_union_cols |= ALLOWED_ANALYTICS_SCHEMA[tbl]

    for col in root.find_all(exp.Column):
        col_name = (col.name or "").strip().lower()
        tbl_qual = (col.table or "").strip().lower()
        if not col_name:
            continue
        if tbl_qual:
            if tbl_qual in cte_names:
                continue
            target_tbl = alias_to_table.get(tbl_qual)
            if target_tbl is None:
                return SQLValidationResult(
                    is_valid=False,
                    sanitized_sql=None,
                    reason=f"Unknown or unallowlisted table alias '{tbl_qual}'.",
                    violation_code="unknown_table_alias",
                )
            if col_name not in ALLOWED_ANALYTICS_SCHEMA[target_tbl]:
                return SQLValidationResult(
                    is_valid=False,
                    sanitized_sql=None,
                    reason=(
                        f"Column '{col_name}' is not allowlisted on table '{target_tbl}'."
                    ),
                    violation_code="column_not_allowlisted",
                )
        else:
            if col_name not in allowed_union_cols and col_name not in select_aliases:
                return SQLValidationResult(
                    is_valid=False,
                    sanitized_sql=None,
                    reason=f"Column '{col_name}' is not in the allowlisted analytics schema.",
                    violation_code="column_not_allowlisted",
                )

    # Enforce mandatory LIMIT <= max_rows.
    if isinstance(root, exp.Select):
        existing_limit = root.args.get("limit")
        if existing_limit is None:
            root = root.limit(max_rows)
        else:
            limit_expr = existing_limit.expression
            if isinstance(limit_expr, exp.Literal) and limit_expr.is_int:
                requested = int(limit_expr.this)
                if requested <= 0 or requested > max_rows:
                    root = root.limit(max_rows)
            else:
                root = root.limit(max_rows)
    elif isinstance(root, exp.Union):
        existing_limit = root.args.get("limit")
        if existing_limit is None:
            root = root.limit(max_rows)

    sanitized_sql = root.sql(dialect=dialect)
    return SQLValidationResult(
        is_valid=True,
        sanitized_sql=sanitized_sql,
        referenced_tables=referenced_tables,
        reason="validated",
        violation_code=None,
    )
