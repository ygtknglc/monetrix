"""Allowlist check for model-written SQL.

Anything not explicitly permitted is rejected, and the statement that runs is regenerated from the
checked syntax tree, never the input text. This is the first layer; the database role is the second.
"""

import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

MAX_LENGTH = 5000
VIEW_COLUMNS = {
    "transactions": {"booked_on", "amount", "description", "counterparty", "category", "category_kind", "account"},
    "accounts": {"name", "opening_balance"},
}
MAX_CONCATENATIONS = 8  # each one can multiply a string's size, so the total is bounded
SCHEMA = "reporting"

# Syntax: query structure, operators and values.
_SYNTAX = (
    exp.Select, exp.With, exp.CTE, exp.Subquery, exp.From, exp.Join, exp.Where, exp.Group, exp.Having,
    exp.Order, exp.Ordered, exp.Limit, exp.Offset, exp.Fetch, exp.LimitOptions, exp.Distinct, exp.Window,
    exp.WindowSpec, exp.Table, exp.TableAlias, exp.Column, exp.Identifier, exp.Alias, exp.Star,
    exp.Literal, exp.Null, exp.Boolean, exp.Interval, exp.Var, exp.Tuple, exp.Paren, exp.DataType,
    exp.DataTypeParam, exp.And, exp.Or, exp.Not, exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE,
    exp.Is, exp.In, exp.Between, exp.Like, exp.ILike, exp.Exists, exp.Add, exp.Sub, exp.Mul, exp.Div,
    exp.Mod, exp.Neg, exp.DPipe, exp.Case, exp.If, exp.Filter,
)
# Functions: only these.
_FUNCTIONS = (
    exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max, exp.Round, exp.Abs, exp.Coalesce, exp.Nullif,
    exp.Greatest, exp.Least, exp.TimestampTrunc, exp.DateTrunc, exp.Extract, exp.TimeToStr, exp.ToChar,
    exp.Lower, exp.Upper, exp.Length, exp.Trim, exp.Substring, exp.Concat, exp.CurrentDate,
    exp.CurrentTimestamp, exp.Cast, exp.RowNumber, exp.Rank, exp.DenseRank, exp.Lag, exp.Lead,
)
_ALLOWED = frozenset(_SYNTAX + _FUNCTIONS)

_TYPES = frozenset(exp.DataType.Type[name] for name in (
    "INT", "BIGINT", "SMALLINT", "DECIMAL", "DOUBLE", "FLOAT", "TEXT", "VARCHAR", "CHAR", "DATE",
    "TIMESTAMP", "TIMESTAMPTZ", "TIME", "INTERVAL", "BOOLEAN",
))
# PostgreSQL evaluates these bare words as functions even though they look like column names.
_KEYWORD_FUNCTIONS = {"user", "current_user", "session_user", "current_role", "current_catalog", "current_schema",
                      "system_user"}
_PSEUDONYM = re.compile(r"CP_[0-9]+")


class Rejected(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def check(sql: str, literals: dict[str, str] | None = None, max_rows: int = 200) -> str:
    """Return the statement to execute. `literals` maps pseudonyms in string literals to real names."""
    if len(sql) > MAX_LENGTH:
        raise Rejected("Sorgu çok uzun.")
    try:
        root = _parse(sql)
        _check_nodes(root)
        _check_tables(root, frozenset())
        _check_qualified_columns(root)
        _check_concatenations(root)
        _limit(root, max_rows)
        if literals:
            _restore(root, literals)
        output = _generate(root)
        if _generate(_parse(output)) != output:  # what runs must read back as what was checked
            raise Rejected("Sorgu güvenle yeniden yazılamadı.")
    except (SqlglotError, RecursionError):
        raise Rejected("Sorgu ayrıştırılamadı.") from None
    return output


def _parse(sql: str) -> exp.Select:
    statements = [s for s in sqlglot.parse(sql, read="postgres") if s and not isinstance(s, exp.Semicolon)]
    if len(statements) != 1:
        raise Rejected("Yalnız tek bir sorguya izin verilir.")
    if not isinstance(statements[0], exp.Select):
        raise Rejected("Yalnız SELECT sorgularına izin verilir.")
    return statements[0]


def _generate(root: exp.Expression) -> str:
    return root.sql(dialect="postgres", comments=False, unsupported_level=sqlglot.ErrorLevel.RAISE)


def _check_nodes(root: exp.Expression) -> None:
    for node in root.walk():
        if type(node) not in _ALLOWED:
            name = node.name if isinstance(node, exp.Anonymous) else node.key
            raise Rejected(f"İzin verilmeyen SQL öğesi: {name}")
        if isinstance(node, exp.With) and node.args.get("recursive"):
            raise Rejected("Özyinelemeli sorguya izin verilmez.")
        if isinstance(node, exp.Select) and (node.args.get("into") or node.args.get("locks")):
            raise Rejected("Yazan veya kilitleyen sorguya izin verilmez.")
        if isinstance(node, exp.DataType) and node.this not in _TYPES:
            raise Rejected("İzin verilmeyen veri türü.")
        if isinstance(node, exp.Column) and not node.table:
            identifier = node.this
            if isinstance(identifier, exp.Identifier) and not identifier.quoted:
                if identifier.this.lower() in _KEYWORD_FUNCTIONS:
                    raise Rejected(f"İzin verilmeyen SQL öğesi: {identifier.this}")


def _name(identifier: exp.Expression) -> str:
    """The name PostgreSQL will look up: unquoted identifiers are case-insensitive."""
    return identifier.this if identifier.args.get("quoted") else identifier.this.lower()


def _check_tables(node: exp.Expression, visible: frozenset[str]) -> None:
    """Every table is a reporting view or a CTE that is in scope at that point."""
    with_ = next((child for child in node.iter_expressions() if isinstance(child, exp.With)), None)
    if with_ is not None:
        for cte in with_.expressions:
            _check_tables(cte.this, visible)  # its own name is not yet in scope
            visible = visible | {_name(cte.args["alias"].this)}
    if isinstance(node, exp.Table):
        identifier, schema = node.this, node.args.get("db")
        if not isinstance(identifier, exp.Identifier) or node.args.get("catalog"):
            raise Rejected("İzin verilmeyen tablo ifadesi.")
        name = _name(identifier)
        in_schema = schema is None or _name(schema) == SCHEMA
        if not (in_schema and name in VIEW_COLUMNS) and not (schema is None and name in visible):
            raise Rejected(f"Bu kaynağa izin verilmiyor: {node.sql(dialect='postgres')}")
    for child in node.iter_expressions():
        if child is not with_:
            _check_tables(child, visible)


def _check_qualified_columns(root: exp.Expression) -> None:
    """`alias.name` must be a real column: otherwise PostgreSQL calls the function `name(alias)`."""
    if any(alias.args.get("columns") for alias in root.find_all(exp.TableAlias)):
        raise Rejected("Sütun adlarını yeniden adlandıran takma adlara izin verilmez.")
    known: dict[int, set[str]] = {}  # each subquery is resolved once, however often it is referenced
    for column in root.find_all(exp.Column):
        qualifier = column.args.get("table")
        if qualifier is None or isinstance(column.this, exp.Star):
            continue
        source = _source(column, _name(qualifier))
        if source is None or _name(column.this) not in _columns(source, known):
            raise Rejected(f"Tanınmayan sütun: {column.sql(dialect='postgres')}")


def _sources(select: exp.Select) -> list[exp.Expression]:
    from_ = next((child for child in select.iter_expressions() if isinstance(child, exp.From)), None)
    joins = select.args.get("joins") or []
    return [clause.this for clause in ([from_] if from_ else []) + joins]


def _alias(source: exp.Expression) -> str | None:
    alias = source.args.get("alias")
    if alias is not None:
        return _name(alias.this)
    return _name(source.this) if isinstance(source, exp.Table) else None


def _source(node: exp.Expression, qualifier: str) -> exp.Expression | None:
    """The FROM or JOIN entry a qualifier refers to, searching outwards as PostgreSQL does."""
    while node is not None:
        if isinstance(node, exp.Select):
            for source in _sources(node):
                if _alias(source) == qualifier:
                    return source
        node = node.parent
    return None


def _columns(source: exp.Expression, known: dict[int, set[str]]) -> set[str]:
    if isinstance(source, exp.Table):
        cte = None if source.args.get("db") else _cte(source, _name(source.this))
        return _outputs(cte.this, known) if cte else VIEW_COLUMNS.get(_name(source.this), set())
    return _outputs(source.this, known) if isinstance(source, exp.Subquery) else set()


def _cte(node: exp.Expression, name: str) -> exp.CTE | None:
    """The CTE a table name refers to at this point, if any."""
    while node.parent is not None:
        child, node = node, node.parent
        if isinstance(node, exp.With):  # inside a CTE: only the ones defined before it
            earlier = node.expressions[: next(i for i, cte in enumerate(node.expressions) if cte is child)]
        else:
            with_ = next((c for c in node.iter_expressions() if isinstance(c, exp.With)), None)
            earlier = with_.expressions if with_ is not None and with_ is not child else []
        for cte in reversed(earlier):
            if _name(cte.args["alias"].this) == name:
                return cte
    return None


def _outputs(query: exp.Expression, known: dict[int, set[str]]) -> set[str]:
    """Column names a subquery certainly has. Unnamed expressions are left out, which fails closed."""
    if not isinstance(query, exp.Select):
        return set()
    if id(query) in known:
        return known[id(query)]
    names: set[str] = set()
    for item in query.expressions:
        if isinstance(item, exp.Alias):
            names.add(_name(item.args["alias"]))
        elif isinstance(item, exp.Star):
            for source in _sources(query):
                names |= _columns(source, known)
        elif isinstance(item, exp.Column) and isinstance(item.this, exp.Star):
            source = _source(item, _name(item.args["table"]))
            names |= _columns(source, known) if source is not None else set()
        elif isinstance(item, exp.Column):
            names.add(_name(item.this))
    known[id(query)] = names
    return names


def _check_concatenations(root: exp.Expression) -> None:
    joins = sum(1 for _ in root.find_all(exp.DPipe))
    joins += sum(max(len(node.expressions) - 1, 0) for node in root.find_all(exp.Concat))
    if joins > MAX_CONCATENATIONS:
        raise Rejected("Sorguda çok fazla metin birleştirme var.")


def _limit(root: exp.Select, max_rows: int) -> None:
    limit = root.args.get("limit")
    value = limit.expression if isinstance(limit, exp.Limit) else None
    if isinstance(value, exp.Literal) and not value.is_string and value.this.isdigit() and int(value.this) <= max_rows:
        return
    root.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))


def _restore(root: exp.Expression, literals: dict[str, str]) -> None:
    for node in list(root.find_all(exp.Literal)):
        if node.is_string:
            node.set("this", _PSEUDONYM.sub(lambda m: literals.get(m[0], m[0]), node.this))
