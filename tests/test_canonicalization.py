import pytest

from hubgrard.context.canonicalizer import canonical
from hubgrard.models import InputError
from hubgrard.parser import entries, parse_yaml


def value(raw):
    return canonical(entries(parse_yaml(("value: " + raw).encode()))["value"][1])


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("true", "True"),
        ("null", "~"),
        ("0x10", "16"),
        ("0o20", "16"),
        ("1_000", "1000"),
        ("1.00", "1e0"),
        ("0.0", "-0.0"),
        ("{a: 1, b: 2}", "{b: 2, a: 1}"),
        ("[1, 2]", "[ 1 , 2 ]"),
    ],
)
def test_equivalent_scalar_syntax(first, second):
    assert value(first) == value(second)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("true", '"true"'),
        ("1", "1.0"),
        ("1", '"1"'),
        ("[1, 2]", "[2, 1]"),
        ('"a b"', '"a  b"'),
        ("null", "{}"),
    ],
)
def test_type_order_and_whitespace_preserved(first, second):
    assert value(first) != value(second)


@pytest.mark.parametrize("raw", [".nan", ".inf", "2026-01-01"])
def test_unsupported_scalars(raw):
    with pytest.raises(InputError):
        value(raw)


def test_missing_is_distinct():
    assert canonical(None) != value("null") != value("{}")
