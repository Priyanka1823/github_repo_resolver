
from sample_repo.calculator import divide


def test_normal_division():
    assert divide(10, 2) == 5


def test_decimal_division():
    assert divide(7, 2) == 3.5


def test_division_by_zero():
    try:
        divide(10, 0)
    except ValueError:
        return
    assert False, "Expected ValueError for division by zero"
