"""A cleared form field arrives as "" and must become NULL, never a 500.

Found by driving the real UI: a constraint written as Annotated[OptStr, Field(max_length=n)] is
applied after the blank-to-None step and raised TypeError on None, so every invoice saved with
empty notes failed. This walks every request model so the mistake cannot return anywhere.
"""

import importlib
import pkgutil
from typing import Any

import pytest
from pydantic import BaseModel

import app.schemas as schemas_pkg
from app.schemas import common


def _models() -> list[type[BaseModel]]:
    found: dict[str, type[BaseModel]] = {}
    for info in pkgutil.iter_modules(schemas_pkg.__path__):
        module = importlib.import_module(f"app.schemas.{info.name}")
        for obj in vars(module).values():
            if (
                isinstance(obj, type)
                and issubclass(obj, common.StrictModel)
                and obj is not common.StrictModel
            ):
                found[f"{obj.__module__}.{obj.__qualname__}"] = obj
    return list(found.values())


def _blank_fields() -> list[tuple[type[BaseModel], str]]:
    wanted = {common._blank_to_none, common._upper}
    out = []
    for model in _models():
        for name, field in model.model_fields.items():
            if any(getattr(m, "func", None) in wanted for m in field.metadata):
                out.append((model, name))
    return out


def test_the_walk_finds_the_blankable_fields() -> None:
    assert len(_blank_fields()) >= 20  # a rename of the helpers must not make this vacuous


@pytest.mark.parametrize(
    ("model", "name"),
    _blank_fields(),
    ids=lambda v: v.__qualname__ if isinstance(v, type) else str(v),
)
@pytest.mark.parametrize("blank", ["", "   "])
def test_a_blank_value_becomes_none(model: type[BaseModel], name: str, blank: str) -> None:
    instance: Any = model.model_construct()
    model.__pydantic_validator__.validate_assignment(instance, name, blank)
    assert getattr(instance, name) is None
