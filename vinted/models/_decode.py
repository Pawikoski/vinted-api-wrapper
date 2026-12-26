"""Decode known dataclass fields without depending on a fixed response schema."""

from dataclasses import MISSING, fields, is_dataclass
from functools import lru_cache
from types import UnionType
from typing import Any, Literal, TypeVar, Union, get_args, get_origin, get_type_hints

from ..exceptions import InvalidResponseError

T = TypeVar("T")


@lru_cache(maxsize=None)
def _schema(model):
    hints = get_type_hints(model)
    return tuple(
        (
            field.name,
            hints[field.name],
            field.default is MISSING and field.default_factory is MISSING,
        )
        for field in fields(model)
        if field.init
    )


def _invalid(name):
    return InvalidResponseError(f"Invalid or missing field: {name}.", reason="model")


def _value(hint, value, name):
    origin = get_origin(hint)
    if origin in (Union, UnionType):
        for choice in get_args(hint):
            try:
                return _value(choice, value, name)
            except InvalidResponseError:
                continue
        raise _invalid(name)
    if hint is Any:
        return value
    if origin is Literal:
        if value in get_args(hint):
            return value
        raise _invalid(name)
    if origin is list or hint is list:
        if not isinstance(value, list):
            raise _invalid(name)
        if not get_args(hint):
            return value
        (subtype,) = get_args(hint)
        return [_value(subtype, entry, name) for entry in value]
    if is_dataclass(hint):
        return decode(hint, value)
    if (
        hint is int
        and isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
        and len(value) <= 30
    ):
        return int(value)
    if hint is str and type(value) in (int, float):
        return str(value)
    if hint is float and type(value) is int:
        return float(value)
    if isinstance(value, origin or hint) and (type(value) is not bool or hint is bool):
        return value
    raise _invalid(name)


def decode(model: type[T], data: dict) -> T:
    """Ignore new keys. Missing non-optional scalar fields are protocol errors."""
    if not isinstance(data, dict):
        raise _invalid(model.__name__)
    values = {}
    for key, hint, required in _schema(model):
        if key in data:
            values[key] = _value(hint, data[key], key)
        elif required:
            if get_origin(hint) is list or hint is list:
                values[key] = []
            elif hint is Any or type(None) in get_args(hint):
                values[key] = None
            else:
                raise _invalid(key)
    return model(**values)
