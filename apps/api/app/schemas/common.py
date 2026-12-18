from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    limit: int


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


# Form fields arrive as "" when cleared; store NULL instead of empty strings.
OptStr = Annotated[str | None, BeforeValidator(_blank_to_none)]


def _upper(value: object) -> object:
    value = _blank_to_none(value)
    return value.upper() if isinstance(value, str) else value


OptUpper = Annotated[str | None, BeforeValidator(_upper)]
