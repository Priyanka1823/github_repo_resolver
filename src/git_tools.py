import subprocess
from pathlib import Path

import hashlib
import json
from datetime import datetime, timezone
from uuid import uuid4


class GitOperationError(RuntimeError):
    """Raised when a Git operation cannot be completed safely."""


def _run_git(
    repo_root: str | Path,
    *args: str,
) -> str:
    """Run a Git command inside the specified repository."""

    repo = Path(repo_root).resolve()

    if not repo.is_dir():
        raise GitOperationError(f"Repository directory does not exist: {repo}")

    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitOperationError("Git command timed out.") from exc
    except OSError as exc:
        raise GitOperationError(f"Could not execute Git: {exc}") from exc

    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        raise GitOperationError(
            f"Git command failed ({' '.join(args)}): {message}"
        )

    return result.stdout.strip()


def get_git_root(repo_root: str | Path) -> Path:
    """Return the root of the Git repository containing the given path."""

    output = _run_git(repo_root, "rev-parse", "--show-toplevel")
    return Path(output).resolve()


def get_git_status(repo_root: str | Path) -> str:
    """Return a human-readable summary of repository changes."""

    return _run_git(repo_root, "status", "--short")


def get_git_diff(repo_root: str | Path) -> str:
    """Return unstaged tracked-file changes."""

    return _run_git(repo_root, "diff", "--")


def get_staged_git_diff(repo_root: str | Path) -> str:
    """Return staged changes without modifying the index."""

    return _run_git(repo_root, "diff", "--cached", "--")


def create_checkpoint(
    repo_root: str | Path,
    message: str = "CodePilot checkpoint",
) -> str:
    """
    Create a commit checkpoint only when the working tree is clean.

    This intentionally refuses to commit automatically when user changes
    are present. Stage and commit intended changes explicitly first.
    """

    status = get_git_status(repo_root)

    if status:
        raise GitOperationError(
            "Cannot create a checkpoint while the working tree has changes. "
            "Review and commit the intended changes first."
        )

    _run_git(repo_root, "commit", "--allow-empty", "-m", message)

    return _run_git(repo_root, "rev-parse", "HEAD")


def _sha256(content: bytes) -> str:
    """Return a SHA-256 hash of file contents."""
    return hashlib.sha256(content).hexdigest()


def create_patch_checkpoint(
    repo_root: str | Path,
    relative_path: str,
) -> dict:
    """
    Save a file snapshot before a patch is applied.

    The snapshot is stored outside the target repository's working tree
    when possible, in a sibling directory named .codepilot_checkpoints.
    """

    # repo = get_git_root(repo_root)
    repo = Path(repo_root).resolve()
    if not repo.is_dir():
        raise GitOperationError(
            f"Repository directory does not exist: {repo}"
        )
    target = (repo / relative_path).resolve()

    # Prevent path traversal and symlink escapes.
    if not target.is_relative_to(repo):
        raise GitOperationError("Target path escapes the repository.")

    if target.is_symlink() or not target.is_file():
        raise GitOperationError(
            "Checkpoint target must be an existing regular file."
        )

    original = target.read_bytes()
    checkpoint_id = uuid4().hex

    checkpoint_dir = repo.parent / ".codepilot_checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)

    snapshot_path = checkpoint_dir / f"{checkpoint_id}.bin"
    metadata_path = checkpoint_dir / f"{checkpoint_id}.json"

    metadata = {
        "checkpoint_id": checkpoint_id,
        "repository": str(repo),
        "relative_path": target.relative_to(repo).as_posix(),
        "snapshot_path": str(snapshot_path),
        "original_sha256": _sha256(original),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    snapshot_path.write_bytes(original)
    metadata_path.write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )

    return metadata


def rollback_patch(
    repo_root: str | Path,
    checkpoint_id: str,
    expected_current_sha256: str,
    expected_commit_hash: str,
    expected_branch: str,
) -> Path:
    """
    Safely restore the original file.

    Refuses rollback if:
    - The file content differs from the expected patched version.
    - The current Git branch differs from the patch branch.
    - The target file has staged or unstaged changes.
    - A later Git commit modified the target file.
    """

    repo = Path(repo_root).resolve()

    if not repo.is_dir():
        raise GitOperationError(
            f"Repository directory does not exist: {repo}"
        )

    if (
        not checkpoint_id
        or any(c not in "0123456789abcdef" for c in checkpoint_id)
    ):
        raise GitOperationError("Invalid checkpoint ID.")

    if (
        not expected_commit_hash
        or len(expected_commit_hash) not in (40, 64)
        or any(c not in "0123456789abcdef" for c in expected_commit_hash)
    ):
        raise GitOperationError("Invalid expected Git commit hash.")

    if not expected_branch:
        raise GitOperationError("Expected Git branch is missing.")

    checkpoint_dir = repo.parent / ".codepilot_checkpoints"
    metadata_path = checkpoint_dir / f"{checkpoint_id}.json"

    if not metadata_path.is_file():
        raise GitOperationError("Checkpoint metadata was not found.")

    try:
        metadata = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as exc:
        raise GitOperationError(
            "Checkpoint metadata is invalid."
        ) from exc

    if Path(metadata.get("repository", "")).resolve() != repo:
        raise GitOperationError(
            "Checkpoint belongs to another repository."
        )

    target = (repo / metadata["relative_path"]).resolve()

    if not target.is_relative_to(repo) or target.is_symlink():
        raise GitOperationError("Unsafe rollback target.")

    if not target.is_file():
        raise GitOperationError("Rollback target no longer exists.")

    relative_path = target.relative_to(repo).as_posix()

    # 1. Ensure rollback is happening on the original patch branch.
    current_branch = get_current_branch(repo)

    if current_branch != expected_branch:
        raise GitOperationError(
            f"Rollback refused: expected branch '{expected_branch}', "
            f"but current branch is '{current_branch}'."
        )

    # 2. Refuse if the target file has local Git changes.
    file_status = _run_git(
        repo,
        "status",
        "--porcelain",
        "--",
        relative_path,
    )

    if file_status:
        raise GitOperationError(
            "Rollback refused: the target file has staged or "
            "unstaged Git changes."
        )

    # 3. Ensure the CodePilot commit exists in the current branch history.
    try:
        _run_git(
            repo,
            "merge-base",
            "--is-ancestor",
            expected_commit_hash,
            "HEAD",
        )
    except GitOperationError as exc:
        raise GitOperationError(
            "Rollback refused: the CodePilot commit is not "
            "an ancestor of the current branch."
        ) from exc

    # 4. Verify that the expected commit actually changed this file.
    committed_files = _run_git(
        repo,
        "diff-tree",
        "--no-commit-id",
        "--name-only",
        "-r",
        expected_commit_hash,
        "--",
        relative_path,
    )

    if not committed_files:
        raise GitOperationError(
            "Rollback refused: the expected commit does not "
            "contain changes to the target file."
        )

    # 5. Detect subsequent commits modifying the same file.
    later_changes = _run_git(
        repo,
        "log",
        "--format=%H",
        f"{expected_commit_hash}..HEAD",
        "--",
        relative_path,
    )

    if later_changes:
        raise GitOperationError(
            "Rollback refused: a later Git commit modified "
            "the target file."
        )

    # 6. Verify the current file content.
    current = target.read_bytes()

    if _sha256(current) != expected_current_sha256:
        raise GitOperationError(
            "Rollback refused: the file changed after "
            "the patch was applied."
        )

    # 7. Validate the original checkpoint snapshot.
    snapshot_path = Path(metadata["snapshot_path"]).resolve()

    if not snapshot_path.is_file():
        raise GitOperationError(
            "Checkpoint snapshot was not found."
        )

    original = snapshot_path.read_bytes()

    if _sha256(original) != metadata["original_sha256"]:
        raise GitOperationError(
            "Checkpoint snapshot failed integrity validation."
        )

    # 8. Restore only the target file.
    target.write_bytes(original)

    return target

# def rollback_patch(
#     repo_root: str | Path,
#     checkpoint_id: str,
#     expected_current_sha256: str,
# ) -> Path:
#     """
#     Restore the original file only if its current content matches
#     the exact patched version supplied by the caller.

#     This function never resets the Git repository or touches other files.
#     """

#     # repo = get_git_root(repo_root)
#     repo = Path(repo_root).resolve()
#     if not repo.is_dir():
#         raise GitOperationError(
#             f"Repository directory does not exist: {repo}"
#         )
#     if (
#         not checkpoint_id
#         or any(c not in "0123456789abcdef" for c in checkpoint_id)
#     ):
#         raise GitOperationError("Invalid checkpoint ID.")

#     checkpoint_dir = repo.parent / ".codepilot_checkpoints"
#     metadata_path = checkpoint_dir / f"{checkpoint_id}.json"

#     if not metadata_path.is_file():
#         raise GitOperationError("Checkpoint metadata was not found.")

#     try:
#         metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
#     except (OSError, json.JSONDecodeError) as exc:
#         raise GitOperationError("Checkpoint metadata is invalid.") from exc

#     if Path(metadata.get("repository", "")).resolve() != repo:
#         raise GitOperationError("Checkpoint belongs to another repository.")

#     target = (repo / metadata["relative_path"]).resolve()

#     if not target.is_relative_to(repo) or target.is_symlink():
#         raise GitOperationError("Unsafe rollback target.")

#     if not target.is_file():
#         raise GitOperationError("Rollback target no longer exists.")

#     current = target.read_bytes()

#     if _sha256(current) != expected_current_sha256:
#         raise GitOperationError(
#             "Rollback refused: the file changed after the patch was applied."
#         )

#     snapshot_path = Path(metadata["snapshot_path"]).resolve()

#     if not snapshot_path.is_file():
#         raise GitOperationError("Checkpoint snapshot was not found.")

#     original = snapshot_path.read_bytes()

#     if _sha256(original) != metadata["original_sha256"]:
#         raise GitOperationError("Checkpoint snapshot failed integrity validation.")

#     target.write_bytes(original)

#     return target


def get_current_branch(repo_root: str | Path) -> str:
    """Return the currently checked-out branch."""
    return _run_git(repo_root, "branch", "--show-current")


def create_agent_branch(
    repo_root: str | Path,
    branch_name: str,
) -> str:
    """
    Create and switch to a new CodePilot branch.

    Refuses to switch branches when there are uncommitted changes.
    """
    if not branch_name.startswith("codepilot/"):
        raise GitOperationError(
            "CodePilot branches must start with 'codepilot/'."
        )

    # Validate the branch name using Git itself.
    _run_git(repo_root, "check-ref-format", "--branch", branch_name)

    current_branch = get_current_branch(repo_root)

    if current_branch == branch_name:
        return current_branch

    if get_git_status(repo_root):
        raise GitOperationError(
            "Cannot create a branch while the working tree has changes."
        )

    _run_git(repo_root, "switch", "-c", branch_name)

    return get_current_branch(repo_root)


def create_agent_worktree(
    repo_root: str | Path,
    branch_name: str,
    worktree_path: str | Path,
) -> Path:
    """Create an isolated CodePilot worktree with a new branch."""

    repo = get_git_root(repo_root)
    worktree = Path(worktree_path).resolve()

    if not branch_name.startswith("codepilot/"):
        raise GitOperationError(
            "CodePilot branches must start with 'codepilot/'."
        )

    _run_git(repo, "check-ref-format", "--branch", branch_name)

    if worktree.exists():
        raise GitOperationError(
            "Worktree destination already exists."
        )

    worktree.parent.mkdir(parents=True, exist_ok=True)

    _run_git(
        repo,
        "worktree",
        "add",
        "-b",
        branch_name,
        str(worktree),
        "HEAD",
    )

    return worktree


def remove_agent_worktree(
    repo_root: str | Path,
    worktree_path: str | Path,
) -> None:
    """Safely remove a CodePilot worktree after its task."""

    repo = get_git_root(repo_root)
    worktree = Path(worktree_path).resolve()

    if not worktree.exists():
        return

    # Refuse to remove a worktree containing uncommitted changes.
    if get_git_status(worktree):
        raise GitOperationError(
            "Cannot remove worktree with uncommitted changes."
        )

    _run_git(
        repo,
        "worktree",
        "remove",
        str(worktree),
    )

    _run_git(repo, "worktree", "prune")

def commit_verified_patch(
    repo_root: str | Path,
    relative_path: str,
    message: str = "CodePilot: apply verified patch",
) -> str:
    """
    Commit only the specified verified file.

    Refuses to proceed if the Git index already contains staged changes.
    Other unstaged files are not included in the commit.
    """
    repo = get_git_root(repo_root)
    target = (repo / relative_path).resolve()

    if not target.is_relative_to(repo) or target.is_symlink():
        raise GitOperationError("Unsafe Git commit target.")

    if not target.is_file():
        raise GitOperationError("Commit target does not exist.")

    if get_staged_git_diff(repo):
        raise GitOperationError(
            "Cannot commit: staged changes already exist. "
            "Review the Git index first."
        )

    relative = target.relative_to(repo).as_posix()

    # Ensure this is an already tracked file.
    _run_git(repo, "ls-files", "--error-unmatch", "--", relative)

    if not _run_git(repo, "diff", "--", relative):
        raise GitOperationError(
            "The specified file has no unstaged changes to commit."
        )

    # Stage only the CodePilot-modified file.
    _run_git(repo, "add", "--", relative)

    staged_files = _run_git(
        repo, "diff", "--cached", "--name-only"
    ).splitlines()

    if staged_files != [relative]:
        raise GitOperationError(
            "Commit refused: staged files do not match the intended target."
        )

    _run_git(repo, "commit", "-m", message)

    return _run_git(repo, "rev-parse", "HEAD")

def is_file_staged(
    repo_root: str | Path,
    relative_path: str,
) -> bool:
    """Check whether the specified file has staged changes."""

    output = _run_git(
        repo_root,
        "diff",
        "--cached",
        "--name-only",
        "--",
        relative_path,
    )

    return bool(output.strip())