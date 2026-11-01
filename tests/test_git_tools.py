
# import hashlib
# import subprocess
# from pathlib import Path

# import pytest

# from src.git_tools import (
#     GitOperationError,
#     create_patch_checkpoint,
#     rollback_patch,
# )


# def run_git(repo: Path, *args: str) -> str:
#     result = subprocess.run(
#         ["git", "-C", str(repo), *args],
#         capture_output=True,
#         text=True,
#         check=True,
#     )
#     return result.stdout.strip()


# @pytest.fixture
# def git_repo(tmp_path: Path) -> Path:
#     """Create an isolated Git repository for each test."""

#     repo = tmp_path / "test_repo"
#     repo.mkdir()

#     run_git(repo, "init")
#     run_git(repo, "config", "user.name", "CodePilot Tests")
#     run_git(repo, "config", "user.email", "codepilot-tests@example.com")

#     target = repo / "calculator.py"
#     target.write_text(
#         'def divide(a, b):\n    return a / b\n',
#         encoding="utf-8",
#     )

#     run_git(repo, "add", "calculator.py")
#     run_git(repo, "commit", "-m", "Initial commit")

#     return repo


# def test_checkpoint_and_rollback(git_repo: Path) -> None:
#     target = git_repo / "calculator.py"
#     original = target.read_bytes()

#     checkpoint = create_patch_checkpoint(
#         git_repo,
#         "calculator.py",
#     )

#     patched = (
#         'def divide(a, b):\n'
#         '    if b == 0:\n'
#         '        raise ValueError("Cannot divide by zero")\n'
#         '    return a / b\n'
#     ).encode("utf-8")

#     target.write_bytes(patched)

#     restored_path = rollback_patch(
#         git_repo,
#         checkpoint["checkpoint_id"],
#         hashlib.sha256(patched).hexdigest(),
#     )

#     assert restored_path == target
#     assert target.read_bytes() == original


# def test_rollback_refuses_changed_file(git_repo: Path) -> None:
#     target = git_repo / "calculator.py"

#     checkpoint = create_patch_checkpoint(
#         git_repo,
#         "calculator.py",
#     )

#     target.write_text(
#         "# Another developer's change\n",
#         encoding="utf-8",
#     )

#     with pytest.raises(GitOperationError, match="changed after the patch"):
#         rollback_patch(
#             git_repo,
#             checkpoint["checkpoint_id"],
#             "incorrect-hash",
#         )

#     assert target.read_text(encoding="utf-8") == "# Another developer's change\n"


# def test_checkpoint_rejects_path_traversal(git_repo: Path) -> None:
#     with pytest.raises(GitOperationError, match="escapes the repository"):
#         create_patch_checkpoint(git_repo, "../outside.py")



import hashlib
import subprocess
from pathlib import Path

import pytest

from src.git_tools import (
    GitOperationError,
    create_patch_checkpoint,
    rollback_patch,
)


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    """Create an isolated Git repository for each test."""
    repo = tmp_path / "test_repo"
    repo.mkdir()

    run_git(repo, "init")
    run_git(repo, "config", "user.name", "CodePilot Tests")
    run_git(repo, "config", "user.email", "codepilot-tests@example.com")

    (repo / "calculator.py").write_text(
        "def divide(a, b):\n    return a / b\n",
        encoding="utf-8",
    )

    run_git(repo, "add", "calculator.py")
    run_git(repo, "commit", "-m", "Initial commit")

    return repo


def create_committed_patch(repo: Path):
    """Create a checkpoint, apply a patch, and commit it."""
    target = repo / "calculator.py"

    checkpoint = create_patch_checkpoint(repo, "calculator.py")

    patched = (
        "def divide(a, b):\n"
        "    if b == 0:\n"
        '        raise ValueError("Cannot divide by zero")\n'
        "    return a / b\n"
    ).encode("utf-8")

    target.write_bytes(patched)

    run_git(repo, "add", "calculator.py")
    run_git(repo, "commit", "-m", "CodePilot: fix calculator")

    commit_hash = run_git(repo, "rev-parse", "HEAD")
    branch = run_git(repo, "branch", "--show-current")
    patched_hash = hashlib.sha256(patched).hexdigest()

    return checkpoint, target, commit_hash, branch, patched_hash


def test_checkpoint_and_rollback(git_repo: Path) -> None:
    original = (git_repo / "calculator.py").read_bytes()

    checkpoint, target, commit_hash, branch, patched_hash = (
        create_committed_patch(git_repo)
    )

    restored_path = rollback_patch(
        repo_root=git_repo,
        checkpoint_id=checkpoint["checkpoint_id"],
        expected_current_sha256=patched_hash,
        expected_commit_hash=commit_hash,
        expected_branch=branch,
    )

    assert restored_path == target
    assert target.read_bytes() == original


def test_rollback_refuses_changed_file(git_repo: Path) -> None:
    checkpoint, target, commit_hash, branch, patched_hash = (
        create_committed_patch(git_repo)
    )

    target.write_text(
        "# Another developer's change\n",
        encoding="utf-8",
    )

    with pytest.raises(GitOperationError):
        rollback_patch(
            repo_root=git_repo,
            checkpoint_id=checkpoint["checkpoint_id"],
            expected_current_sha256=patched_hash,
            expected_commit_hash=commit_hash,
            expected_branch=branch,
        )

    assert target.read_text(encoding="utf-8") == (
        "# Another developer's change\n"
    )


def test_rollback_refuses_wrong_branch(git_repo: Path) -> None:
    checkpoint, target, commit_hash, branch, patched_hash = (
        create_committed_patch(git_repo)
    )

    with pytest.raises(GitOperationError):
        rollback_patch(
            repo_root=git_repo,
            checkpoint_id=checkpoint["checkpoint_id"],
            expected_current_sha256=patched_hash,
            expected_commit_hash=commit_hash,
            expected_branch="codepilot/wrong-branch",
        )

    assert target.exists()


def test_rollback_refuses_later_commit_on_target(git_repo: Path) -> None:
    checkpoint, target, commit_hash, branch, _ = (
        create_committed_patch(git_repo)
    )

    target.write_text(
        "# A later developer change\n",
        encoding="utf-8",
    )
    run_git(git_repo, "add", "calculator.py")
    run_git(git_repo, "commit", "-m", "Later developer change")

    current_hash = hashlib.sha256(target.read_bytes()).hexdigest()

    with pytest.raises(GitOperationError):
        rollback_patch(
            repo_root=git_repo,
            checkpoint_id=checkpoint["checkpoint_id"],
            expected_current_sha256=current_hash,
            expected_commit_hash=commit_hash,
            expected_branch=branch,
        )

    assert "# A later developer change" in target.read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize("change_type", ["staged", "unstaged"])
def test_rollback_refuses_uncommitted_changes(
    git_repo: Path,
    change_type: str,
) -> None:
    checkpoint, target, commit_hash, branch, patched_hash = (
        create_committed_patch(git_repo)
    )

    target.write_text(
        "# Uncommitted change\n",
        encoding="utf-8",
    )

    if change_type == "staged":
        run_git(git_repo, "add", "calculator.py")

    with pytest.raises(GitOperationError):
        rollback_patch(
            repo_root=git_repo,
            checkpoint_id=checkpoint["checkpoint_id"],
            expected_current_sha256=patched_hash,
            expected_commit_hash=commit_hash,
            expected_branch=branch,
        )


def test_checkpoint_rejects_path_traversal(git_repo: Path) -> None:
    with pytest.raises(GitOperationError):
        create_patch_checkpoint(git_repo, "../outside.py")
