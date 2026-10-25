
import pytest

from src.tools import list_python_files, read_python_file


def test_lists_calculator():
    assert "calculator.py" in list_python_files()


def test_reads_calculator():
    source = read_python_file("calculator.py")
    assert "def divide" in source


def test_rejects_path_traversal():
    with pytest.raises(ValueError):
        read_python_file("../.env")


def test_rejects_non_python_file():
    with pytest.raises(ValueError):
        read_python_file(".env")
