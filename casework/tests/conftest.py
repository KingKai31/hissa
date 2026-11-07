import pytest
from hissa_case.generator import generate_case
from hissa_rules.models import State


@pytest.fixture
def base():
    """Fresh clean MH family (Latin): wife, 2-3 sons, 1-2 daughters. Mutate freely."""
    return generate_case(1, State.MH, (), "latin").input.model_copy(deep=True)


@pytest.fixture
def base_ka():
    return generate_case(2, State.KA, (), "latin").input.model_copy(deep=True)


def member(ci, mid):
    return next(m for m in ci.family.members if m.id == mid)
