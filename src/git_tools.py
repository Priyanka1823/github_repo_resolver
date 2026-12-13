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
    Safely restore the original file and commit the rollback.

    Refuses rollback if:
    - The checkpoint is invalid.
    - The repository has existing local changes.
    - The current branch differs from the patch branch.
    - The target file has been modified by a later commit.
    - The current file hash differs from the expected patched hash.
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

    # 1. Verify the current branch.
    current_branch = get_current_branch(repo)

    if current_branch != expected_branch:
        raise GitOperationError(
            f"Rollback refused: expected branch '{expected_branch}', "
            f"but current branch is '{current_branch}'."
        )

    # 2. Require a clean repository before rollback.
    # This prevents accidentally including unrelated user changes.
    repository_status = _run_git(
        repo,
        "status",
        "--porcelain",
    )

    if repository_status:
        raise GitOperationError(
            "Rollback refused: repository has existing staged, "
            "unstaged, or untracked changes. Clean or safely "
            "preserve those changes before retrying."
        )

    # 3. Ensure the CodePilot commit exists in current history.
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

    # 4. Verify that the expected commit changed this file.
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

    # 6. Verify current file content.
    current = target.read_bytes()

    if _sha256(current) != expected_current_sha256:
        raise GitOperationError(
            "Rollback refused: the file changed after "
            "the patch was applied."
        )

    # 7. Validate original checkpoint snapshot.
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

    # 8. Restore original file.
    target.write_bytes(original)

    # 9. Stage only the restored target file.
    _run_git(
        repo,
        "add",
        "--",
        relative_path,
    )

    # 10. Commit only the restored target file.
    _run_git(
        repo,
        "commit",
        "--only",
        "-m",
        f"CodePilot: rollback task {checkpoint_id}",
        "--",
        relative_path,
    )

    # 11. Verify that the repository is clean.
    final_status = _run_git(
        repo,
        "status",
        "--porcelain",
    )

    if final_status:
        raise GitOperationError(
            "Rollback commit was created, but the repository "
            "still has local changes. Check git status."
        )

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


def get_git_branches(repo_root: str | Path) -> list[dict]:
    """Return local Git branches and identify the current branch."""

    current = get_current_branch(repo_root)

    output = _run_git(
        repo_root,
        "for-each-ref",
        "--format=%(refname:short)|%(objectname:short)|%(committerdate:iso8601)",
        "refs/heads/",
    )

    branches = []

    for line in output.splitlines():
        if not line:
            continue

        parts = line.split("|", 2)

        branches.append({
            "name": parts[0],
            "commit": parts[1],
            "last_commit_date": parts[2] if len(parts) > 2 else "",
            "is_current": parts[0] == current,
        })

    return branches


def get_git_commit_history(
    repo_root: str | Path,
    limit: int = 50,
) -> list[dict]:
    """Return recent Git commits."""

    limit = max(1, min(limit, 100))

    output = _run_git(
        repo_root,
        "log",
        f"-{limit}",
        "--format=%H|%h|%s|%an|%aI",
    )

    commits = []

    for line in output.splitlines():
        if not line:
            continue

        parts = line.split("|", 4)

        if len(parts) == 5:
            commits.append({
                "commit_hash": parts[0],
                "short_hash": parts[1],
                "message": parts[2],
                "author": parts[3],
                "date": parts[4],
            })

    return commits


def get_git_repository_info(repo_root: str | Path) -> dict:
    """Return a summary of the Git repository."""

    return {
        "repository": str(get_git_root(repo_root)),
        "current_branch": get_current_branch(repo_root),
        "working_tree_clean": not bool(get_git_status(repo_root)),
        "branches": get_git_branches(repo_root),
        "commits": get_git_commit_history(repo_root),
    }



def push_current_branch(repo_root: str | Path) -> dict:
    """
    Push the current local branch to the GitHub remote.

    Safety checks:
    - Requires a valid Git repository.
    - Requires a clean working tree.
    - Requires an origin remote.
    - Never force-pushes.
    """

    repo = get_git_root(repo_root)

    # 1. Check the current branch.
    branch = get_current_branch(repo)

    if not branch:
        raise GitOperationError(
            "Cannot push: no branch is currently checked out."
        )

    # 2. Ensure there are no uncommitted changes.
    status = get_git_status(repo)

    if status:
        raise GitOperationError(
            "Cannot push: working tree has uncommitted changes. "
            "Commit or safely preserve your changes first."
        )

    # 3. Check whether origin exists.
    try:
        remote_url = _run_git(repo, "remote", "get-url", "origin")
    except GitOperationError as exc:
        raise GitOperationError(
            "Cannot push: no GitHub remote named 'origin' is configured."
        ) from exc

    if not remote_url:
        raise GitOperationError(
            "Cannot push: origin remote URL is empty."
        )

    # 4. Push the current branch.
    # No --force or --force-with-lease is used.
    # _run_git(
    #     repo,
    #     "push",
    #     "--set-upstream",
    #     "origin",
    #     branch,
    # )
    push_output = _run_git(
        repo,
        "push",
        "--set-upstream",
        "origin",
        branch,
    )

    return {
        "success": True,
        "branch": branch,
        "remote": "origin",
        "remote_url": remote_url,
        "message": (
            "Push completed successfully. "
            + (push_output.strip() or "Everything is up-to-date.")
        ),
    }


def get_git_commit_details(
    repo_root: str | Path,
    commit_hash: str,
) -> dict:
    """Return detailed information and code diff for a commit."""

    repo = get_git_root(repo_root)

    # Validate commit hash format.
    if (
        not commit_hash
        or not 7 <= len(commit_hash) <= 64
        or any(c not in "0123456789abcdefABCDEF" for c in commit_hash)
    ):
        raise GitOperationError("Invalid commit hash.")

    # Verify that the commit exists.
    _run_git(repo, "cat-file", "-e", f"{commit_hash}^{{commit}}")

    # Get commit metadata.
    metadata = _run_git(
        repo,
        "show",
        "-s",
        "--format=%H%n%h%n%s%n%an%n%aI%n%b",
        commit_hash,
    ).split("\n", 5)

    if len(metadata) < 5:
        raise GitOperationError("Could not read commit details.")

    # Get changed files and insertion/deletion counts.
    stats = _run_git(
        repo,
        "show",
        "--format=",
        "--numstat",
        commit_hash,
    )

    changed_files = []

    for line in stats.splitlines():
        parts = line.split("\t", 2)

        if len(parts) == 3:
            changed_files.append({
                "insertions": parts[0],
                "deletions": parts[1],
                "file": parts[2],
            })

    # Get actual code diff.
    diff = _run_git(
        repo,
        "show",
        "--format=",
        "--no-ext-diff",
        "--no-color",
        commit_hash,
        "--",
    )

    return {
        "commit_hash": metadata[0],
        "short_hash": metadata[1],
        "message": metadata[2],
        "author": metadata[3],
        "date": metadata[4],
        "description": metadata[5] if len(metadata) > 5 else "",
        "changed_files": changed_files,
        "diff": diff,
    }
