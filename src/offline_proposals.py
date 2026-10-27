from pathlib import Path

from src.schemas import PatchProposal


def get_offline_proposal(
    issue: str,
    repo_root: Path,
) -> PatchProposal:
    """Return a predefined proposal for the calculator zero-division bug."""

    if not issue.strip():
        raise ValueError("Issue description cannot be empty.")

    repo_root = Path(repo_root).resolve()
    calculator_file = repo_root / "calculator.py"

    if not calculator_file.is_file():
        raise FileNotFoundError(
            f"calculator.py was not found in {repo_root}"
        )

    return PatchProposal(
        needs_changes=True,
        file_path="calculator.py",
        proposed_content=(
            "def divide(a: float, b: float) -> float:\n"
            "    if b == 0:\n"
            '        raise ValueError("Cannot divide by zero")\n'
            "    return a / b\n"
        ),
        explanation=(
            "Offline fixture: explicitly check for a zero divisor "
            "and raise ValueError instead of relying on Python's "
            "default ZeroDivisionError."
        ),
        tests_to_run=[
            "python -m pytest -q",
        ],
    )