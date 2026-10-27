
import shutil
import tempfile
from pathlib import Path

from src.tools import REPO_ROOT


def create_disposable_workspace(
    repo_root: Path | str | None = None,
) -> Path:
    """Create a temporary copy of the selected repository."""
    source = Path(repo_root or REPO_ROOT).resolve()

    if not source.is_dir():
        raise FileNotFoundError(f"Repository not found: {source}")

    temp_root = Path(
        tempfile.mkdtemp(prefix="agent-workspace-")
    ).resolve()

    workspace = temp_root / "repo"

    try:
        shutil.copytree(
            source,
            workspace,
            ignore=shutil.ignore_patterns(
                ".git",
                ".venv",
                "__pycache__",
                ".pytest_cache",
            ),
        )
        return workspace
    except Exception:
        shutil.rmtree(temp_root, ignore_errors=True)
        raise


def apply_patch(
    workspace: Path,
    relative_path: str,
    proposed_content: str,
) -> Path:
    """Apply proposed content to an existing Python file in the copy."""

    if not relative_path or "\x00" in relative_path:
        raise ValueError("Invalid file path.")

    relative = Path(relative_path)

    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Path traversal is not allowed.")

    if relative.suffix != ".py":
        raise ValueError("Only Python files can be modified.")

    root = workspace.resolve()
    target = (root / relative).resolve()

    if not target.is_relative_to(root):
        raise ValueError("Target is outside the workspace.")

    if target.is_symlink() or not target.is_file():
        raise ValueError("Target must be an existing regular file.")

    target.write_text(proposed_content, encoding="utf-8")
    return target


def cleanup_workspace(workspace: Path) -> None:
    """Remove the temporary repository copy."""
    workspace = workspace.resolve()

    if (
        workspace.name != "repo"
        or not workspace.parent.name.startswith("agent-workspace-")
    ):
        raise ValueError("Refusing to remove an unexpected directory.")

    shutil.rmtree(workspace.parent, ignore_errors=True)


def apply_verified_patch(
    repo_root: Path | str,
    relative_path: str,
    proposed_content: str,
    expected_original_content: str,
) -> Path:
    """Update an original Python file if it hasn't changed since review."""

    if not relative_path or "\x00" in relative_path:
        raise ValueError("Invalid file path.")

    relative = Path(relative_path)

    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Path traversal is not allowed.")

    if relative.suffix != ".py":
        raise ValueError("Only Python files can be modified.")

    root = Path(repo_root).resolve()

    if not root.is_dir():
        raise FileNotFoundError(f"Repository not found: {root}")

    target = (root / relative).resolve()

    if not target.is_relative_to(root):
        raise ValueError("Target is outside the repository.")

    if target.is_symlink() or not target.is_file():
        raise ValueError("Target must be an existing regular file.")

    current_content = target.read_text(encoding="utf-8")

    if current_content != expected_original_content:
        raise RuntimeError(
            f"{relative_path} changed after the patch was prepared. "
            "Refusing to overwrite the newer file."
        )

    target.write_text(proposed_content, encoding="utf-8")
    return target

