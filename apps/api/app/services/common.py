from collections.abc import Mapping
from typing import Any

from sqlalchemy import ColumnElement, Select
from sqlalchemy.exc import IntegrityError

from app.core.errors import AppError


def field_error(field: str, message: str) -> AppError:
    """Same shape as request validation errors, so the UI maps it onto the field."""
    return AppError(
        422,
        "validation_error",
        "Request validation failed",
        [{"loc": ["body", field], "msg": message, "type": "value_error"}],
    )


def field_errors(errors: dict[str, str]) -> AppError:
    return AppError(
        422,
        "validation_error",
        "Request validation failed",
        [{"loc": ["body", f], "msg": m, "type": "value_error"} for f, m in errors.items()],
    )


def escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def order_by(
    sort: str | None, allowed: Mapping[str, Any], default: str, tiebreak: Any
) -> list[ColumnElement[Any]]:
    """`sort=name` ascending, `sort=-name` descending; unknown keys fall back to the default.

    The id tiebreak keeps pages stable when the sort column has duplicates.
    """
    key = sort or default
    desc = key.startswith("-")
    column = allowed.get(key.lstrip("-")) or allowed[default.lstrip("-")]
    return [column.desc() if desc else column.asc(), tiebreak]


def paginate(stmt: Select[Any], page: int, limit: int) -> Select[Any]:
    return stmt.limit(limit).offset((page - 1) * limit)


def violated(exc: IntegrityError, constraint: str) -> bool:
    return constraint in str(exc.orig)
