
# from pathlib import Path

# REPO_ROOT = (
#     Path(__file__).resolve().parent.parent / "sample_repo"
# ).resolve()

# MAX_FILE_BYTES = 100_000
# ALLOWED_SUFFIXES = {".py"}


# def list_python_files() -> list[str]:
#     """List Python files inside the sample repository."""
#     files = []

#     for path in REPO_ROOT.rglob("*.py"):
#         if any(part in {".git", ".venv", "__pycache__"}
#                for part in path.parts):
#             continue

#         if path.is_file():
#             files.append(path.relative_to(REPO_ROOT).as_posix())

#     return sorted(files)


# def read_python_file(relative_path: str) -> str:
#     """Read a Python file while preventing path traversal."""
#     candidate = (REPO_ROOT / relative_path).resolve()

#     if not candidate.is_relative_to(REPO_ROOT):
#         raise ValueError("Path is outside the sample repository")

#     if candidate.suffix not in ALLOWED_SUFFIXES:
#         raise ValueError("Only Python files are allowed")

#     if not candidate.is_file():
#         raise FileNotFoundError(relative_path)

#     if candidate.stat().st_size > MAX_FILE_BYTES:
#         raise ValueError("File is too large to inspect")

#     return candidate.read_text(encoding="utf-8")


from pathlib import Path

REPO_ROOT = (
    Path(__file__).resolve().parent.parent / "sample_repo"
).resolve()

MAX_FILE_BYTES = 100_000
ALLOWED_SUFFIXES = {".py"}


def list_python_files(repo_root: Path | str | None = None) -> list[str]:
    """List Python files inside the selected repository."""
    root = Path(repo_root or REPO_ROOT).resolve()
    files = []

    for path in root.rglob("*.py"):
        if any(
            part in {".git", ".venv", "__pycache__"}
            for part in path.parts
        ):
            continue

        if path.is_file():
            files.append(path.relative_to(root).as_posix())

    return sorted(files)


def read_python_file(
    relative_path: str,
    repo_root: Path | str | None = None,
) -> str:
    """Read a Python file while preventing path traversal."""
    root = Path(repo_root or REPO_ROOT).resolve()
    candidate = (root / relative_path).resolve()

    if not candidate.is_relative_to(root):
        raise ValueError("Path is outside the repository")

    if candidate.suffix not in ALLOWED_SUFFIXES:
        raise ValueError("Only Python files are allowed")

    if not candidate.is_file():
        raise FileNotFoundError(relative_path)

    if candidate.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("File is too large to inspect")

    return candidate.read_text(encoding="utf-8")
