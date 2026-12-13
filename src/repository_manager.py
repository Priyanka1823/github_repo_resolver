
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4
import os


PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKSPACES_DIR = PROJECT_ROOT / "workspaces"
METADATA_FILE = WORKSPACES_DIR / "repositories.json"

IGNORED_DIRS = {
    ".git", ".venv", "venv", "node_modules",
    "__pycache__", ".pytest_cache", "dist", "build",
}

LANGUAGE_EXTENSIONS = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
    ".cpp": "C++",
    ".c": "C",
    ".h": "C/C++",
    ".cs": "C#",
    ".go": "Go",
    ".rs": "Rust",
    ".dart": "Dart",
    ".php": "PHP",
    ".rb": "Ruby",
    ".html": "HTML",
    ".css": "CSS",
}


class RepositoryError(Exception):
    """Raised when a repository cannot be connected."""


def _ensure_workspace():
    WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)


def _load_repositories():
    _ensure_workspace()

    if not METADATA_FILE.exists():
        return []

    try:
        return json.loads(METADATA_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise RepositoryError(
            "Repository metadata could not be read."
        ) from exc


def _save_repositories(repositories):
    _ensure_workspace()
    METADATA_FILE.write_text(
        json.dumps(repositories, indent=4),
        encoding="utf-8",
    )


def _validate_github_url(repository_url):
    """Allow only public HTTPS repositories hosted on github.com."""

    try:
        parsed = urlparse(repository_url.strip())
    except (AttributeError, ValueError) as exc:
        raise RepositoryError("Invalid repository URL.") from exc

    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.username
        or parsed.password
        or parsed.port
        or parsed.query
        or parsed.fragment
    ):
        raise RepositoryError(
            "Only public HTTPS GitHub repository URLs are supported."
        )

    parts = [part for part in parsed.path.strip("/").split("/") if part]

    if len(parts) != 2:
        raise RepositoryError(
            "Use a GitHub URL in this format: "
            "https://github.com/owner/repository"
        )

    owner, repository = parts
    repository = repository.removesuffix(".git")

    valid_part = re.compile(r"^[A-Za-z0-9_.-]+$")

    if (
        not valid_part.fullmatch(owner)
        or not valid_part.fullmatch(repository)
        or owner in {".", ".."}
        or repository in {".", ".."}
    ):
        raise RepositoryError("The GitHub owner or repository name is invalid.")

    normalized_url = (
        f"https://github.com/{owner}/{repository}.git"
    )

    return owner, repository, normalized_url


def _detect_languages(repository_path):
    """Estimate languages from source-file extensions."""

    counts = {}

    for path in repository_path.rglob("*"):
        if not path.is_file():
            continue

        if any(part in IGNORED_DIRS for part in path.parts):
            continue

        language = LANGUAGE_EXTENSIONS.get(path.suffix.lower())

        if language:
            counts[language] = counts.get(language, 0) + 1

    return sorted(
        counts,
        key=lambda language: counts[language],
        reverse=True,
    )[:5]


def connect_repository(repository_url, branch=None):
    """Clone a public GitHub repository into an isolated workspace."""

    owner, name, normalized_url = _validate_github_url(repository_url)

    if branch is not None:
        branch = branch.strip()

        if (
            not branch
            or len(branch) > 200
            or branch.startswith("-")
            or any(ord(char) < 32 for char in branch)
        ):
            raise RepositoryError("The requested branch name is invalid.")

    repositories = _load_repositories()

    for repository in repositories:
        if (
            repository["url"].lower() == normalized_url.lower()
            and repository["branch"] == branch
            and Path(repository["local_path"]).is_dir()
        ):
            return repository

    repository_id = str(uuid4())
    destination = (WORKSPACES_DIR / repository_id).resolve()

    if destination.parent != WORKSPACES_DIR.resolve():
        raise RepositoryError("Invalid workspace destination.")

    command = ["git", "clone", "--depth", "1"]

    if branch:
        command.extend(["--branch", branch])

    command.extend(["--", normalized_url, str(destination)])

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RepositoryError(
            "Git was not found. Install Git and ensure it is available in PATH."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(destination, ignore_errors=True)
        raise RepositoryError(
            "Repository cloning timed out after 5 minutes."
        ) from exc

    if result.returncode != 0:
        shutil.rmtree(destination, ignore_errors=True)
        message = result.stderr.strip() or "Git clone failed."
        raise RepositoryError(message[-1500:])

    try:
        branch_result = subprocess.run(
            ["git", "-C", str(destination), "branch", "--show-current"],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        detected_branch = branch_result.stdout.strip()
    except (subprocess.SubprocessError, OSError) as exc:
        shutil.rmtree(destination, ignore_errors=True)
        raise RepositoryError(
            "Repository cloned, but its active branch could not be detected."
        ) from exc

    metadata = {
        "repository_id": repository_id,
        "name": name,
        "owner": owner,
        "url": normalized_url,
        "branch": detected_branch,
        "local_path": str(destination),
        "languages": _detect_languages(destination),
        "status": "connected",
    }

    repositories.append(metadata)
    _save_repositories(repositories)

    return metadata


def list_repositories():
    """Return connected repositories and their current directory status."""

    repositories = _load_repositories()

    for repository in repositories:
        repository["status"] = (
            "connected"
            if Path(repository["local_path"]).is_dir()
            else "missing"
        )

    return repositories


def get_repository(repository_id):
    """Find one connected repository by its ID."""

    for repository in list_repositories():
        if repository["repository_id"] == repository_id:
            return repository

    return None


def get_repository_structure(repository_id):
    """Return a safe, limited directory tree for a connected repository."""

    repository = get_repository(repository_id)

    if repository is None:
        raise RepositoryError("Repository not found.")

    if repository["status"] != "connected":
        raise RepositoryError("Repository directory is missing.")

    root = Path(repository["local_path"]).resolve()
    tree = []
    max_entries = 500

    for current_path, directories, files in __import__("os").walk(root):
        current = Path(current_path)

        directories[:] = sorted(
            directory
            for directory in directories
            if directory not in IGNORED_DIRS
        )

        for name in sorted(directories + files):
            if len(tree) >= max_entries:
                break

            item_path = current / name

            # Do not follow symlinks outside the repository.
            if item_path.is_symlink():
                continue

            relative_path = item_path.relative_to(root)

            tree.append({
                "path": relative_path.as_posix(),
                "name": name,
                "type": "directory" if item_path.is_dir() else "file",
            })

        if len(tree) >= max_entries:
            break

    return {
        "repository_id": repository_id,
        "total_entries": len(tree),
        "truncated": len(tree) >= max_entries,
        "files": tree,
    }



def get_repository_branches(repository_id):
    """Return actual local and remote branches."""

    repository = get_repository(repository_id)

    if repository is None:
        raise RepositoryError("Repository not found.")

    repo_path = Path(repository["local_path"])

    try:
        result = subprocess.run(
            [
                "git", "-C", str(repo_path),
                "ls-remote", "--heads", "origin",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )

        remote_branches = sorted({
            line.split("refs/heads/", 1)[1].strip()
            for line in result.stdout.splitlines()
            if "refs/heads/" in line
        })

        local_result = subprocess.run(
            [
                "git", "-C", str(repo_path),
                "branch", "--format=%(refname:short)",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )

        local_branches = sorted({
            line.strip()
            for line in local_result.stdout.splitlines()
            if line.strip()
        })

        return {
            "repository_id": repository_id,
            "current_branch": repository["branch"],
            "local_branches": local_branches,
            "remote_branches": remote_branches,
        }

    except subprocess.SubprocessError as exc:
        raise RepositoryError(
            "Could not retrieve repository branches from GitHub."
        ) from exc

# def switch_repository_branch(repository_id, branch):
#     """Switch to an existing local or remote branch."""

#     repository = get_repository(repository_id)

#     if repository is None:
#         raise RepositoryError("Repository not found.")

#     branch = branch.strip()

#     if (
#         not branch
#         or len(branch) > 200
#         or branch.startswith("-")
#         or any(ord(char) < 32 for char in branch)
#         or ".." in branch
#         or branch.startswith("/")
#         or branch.endswith("/")
#         or "@" in branch and branch.endswith("@")
#         or any(char in branch for char in " ~^:?*[\\")
#         or branch.endswith(".")
#         or "//" in branch
#         or ".lock" in branch
#     ):
#         raise RepositoryError("Invalid Git branch name.")

#     repo_path = Path(repository["local_path"])

#     try:
#         result = subprocess.run(
#             [
#                 "git", "-C", str(repo_path),
#                 "switch", "--", branch
#             ],
#             capture_output=True,
#             text=True,
#             timeout=20,
#             check=False,
#         )

#         if result.returncode != 0:
#             # Try creating a local tracking branch for a remote branch.
#             remote_name = f"origin/{branch}"

#             remote_check = subprocess.run(
#                 [
#                     "git", "-C", str(repo_path),
#                     "show-ref", "--verify",
#                     f"refs/remotes/{remote_name}",
#                 ],
#                 capture_output=True,
#                 text=True,
#                 timeout=20,
#                 check=False,
#             )

#             if remote_check.returncode != 0:
#                 raise RepositoryError(
#                     f"Branch '{branch}' was not found locally or remotely."
#                 )

#             subprocess.run(
#                 [
#                     "git", "-C", str(repo_path),
#                     "switch", "--track", "-c", branch, remote_name
#                 ],
#                 capture_output=True,
#                 text=True,
#                 timeout=20,
#                 check=True,
#             )

#         updated_branch = subprocess.run(
#             [
#                 "git", "-C", str(repo_path),
#                 "branch", "--show-current"
#             ],
#             capture_output=True,
#             text=True,
#             timeout=20,
#             check=True,
#         ).stdout.strip()

#         repositories = _load_repositories()

#         for item in repositories:
#             if item["repository_id"] == repository_id:
#                 item["branch"] = updated_branch
#                 break

#         _save_repositories(repositories)

#         return {
#             "repository_id": repository_id,
#             "current_branch": updated_branch,
#             "status": "switched",
#         }

#     except subprocess.SubprocessError as exc:
#         raise RepositoryError(
#             "Could not switch repository branch."
#         ) from exc


def switch_repository_branch(repository_id, branch):
    """Safely switch to an existing local or remote branch."""

    repository = get_repository(repository_id)

    if repository is None:
        raise RepositoryError("Repository not found.")

    branch = branch.strip()

    if not branch:
        raise RepositoryError("Branch name cannot be empty.")

    repo_path = Path(repository["local_path"])

    try:
        # Validate branch name using Git.
        subprocess.run(
            ["git", "-C", str(repo_path),
             "check-ref-format", "--branch", branch],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )

        # Refuse switching if there are local changes.
        status = subprocess.run(
            ["git", "-C", str(repo_path), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        ).stdout.strip()

        if status:
            raise RepositoryError(
                "Cannot switch branches because the working tree "
                "has uncommitted or untracked changes. "
                "Commit or safely preserve them first."
            )

        # Refresh remote branch references.
        subprocess.run(
            ["git", "-C", str(repo_path), "fetch", "origin"],
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )

        # Check whether local branch exists.
        local_check = subprocess.run(
            ["git", "-C", str(repo_path),
             "show-ref", "--verify", f"refs/heads/{branch}"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )

        if local_check.returncode == 0:
            subprocess.run(
                ["git", "-C", str(repo_path), "switch", branch],
                capture_output=True,
                text=True,
                timeout=20,
                check=True,
            )

        else:
            # Check remote branch.
            remote_ref = f"refs/remotes/origin/{branch}"

            remote_check = subprocess.run(
                ["git", "-C", str(repo_path),
                 "show-ref", "--verify", remote_ref],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )

            if remote_check.returncode != 0:
                raise RepositoryError(
                    f"Branch '{branch}' was not found locally or remotely."
                )

            subprocess.run(
                [
                    "git", "-C", str(repo_path),
                    "switch", "--track", "-c", branch,
                    f"origin/{branch}",
                ],
                capture_output=True,
                text=True,
                timeout=20,
                check=True,
            )

        updated_branch = subprocess.run(
            ["git", "-C", str(repo_path), "branch", "--show-current"],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        ).stdout.strip()

        repositories = _load_repositories()

        for item in repositories:
            if item["repository_id"] == repository_id:
                item["branch"] = updated_branch
                break

        _save_repositories(repositories)

        return {
            "repository_id": repository_id,
            "current_branch": updated_branch,
            "status": "switched",
        }

    except RepositoryError:
        raise

    except subprocess.SubprocessError as exc:
        message = (
            exc.stderr.strip()
            if getattr(exc, "stderr", None)
            else str(exc)
        )
        raise RepositoryError(
            f"Could not switch repository branch: {message}"
        ) from exc


def create_repository_branch(repository_id, branch_name):
    """Create a new branch and switch to it."""

    repository = get_repository(repository_id)

    if repository is None:
        raise RepositoryError("Repository not found.")

    branch_name = branch_name.strip()

    if not branch_name:
        raise RepositoryError("Branch name cannot be empty.")

    repo_path = Path(repository["local_path"])

    try:
        # Validate branch name.
        subprocess.run(
            [
                "git", "-C", str(repo_path),
                "check-ref-format", "--branch", branch_name,
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )

        # Do not create a branch with uncommitted changes.
        status = subprocess.run(
            ["git", "-C", str(repo_path), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        ).stdout.strip()

        if status:
            raise RepositoryError(
                "Cannot create a branch because the working tree "
                "has uncommitted or untracked changes. "
                "Commit or safely preserve them first."
            )

        # Check whether the branch already exists locally.
        local_check = subprocess.run(
            [
                "git", "-C", str(repo_path),
                "show-ref", "--verify", "--quiet",
                f"refs/heads/{branch_name}",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )

        if local_check.returncode == 0:
            raise RepositoryError(
                f"Branch '{branch_name}' already exists locally."
            )

        # Avoid creating a branch that already exists in known remote refs.
        remote_check = subprocess.run(
            [
                "git", "-C", str(repo_path),
                "show-ref", "--verify", "--quiet",
                f"refs/remotes/origin/{branch_name}",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )

        if remote_check.returncode == 0:
            raise RepositoryError(
                f"Branch '{branch_name}' already exists on origin."
            )

        # Create and switch to the new branch.
        subprocess.run(
            [
                "git", "-C", str(repo_path),
                "switch", "-c", branch_name,
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        )

        # Update saved repository metadata.
        repositories = _load_repositories()

        for item in repositories:
            if item["repository_id"] == repository_id:
                item["branch"] = branch_name
                break

        _save_repositories(repositories)

        return {
            "repository_id": repository_id,
            "branch": branch_name,
            "status": "created_and_switched",
        }

    except RepositoryError:
        raise

    except subprocess.SubprocessError as exc:
        message = (
            exc.stderr.strip()
            if getattr(exc, "stderr", None)
            else str(exc)
        )
        raise RepositoryError(
            f"Could not create repository branch: {message}"
        ) from exc

def get_repository_file_content(repository_id, file_path):
    """Safely read a text file from a connected repository."""

    repository = get_repository(repository_id)

    if repository is None:
        raise RepositoryError("Repository not found.")

    if repository["status"] != "connected":
        raise RepositoryError("Repository directory is missing.")

    root = Path(repository["local_path"]).resolve()
    relative = Path(file_path)

    if (
        not file_path
        or relative.is_absolute()
        or ".." in relative.parts
        or "\x00" in file_path
    ):
        raise RepositoryError("Invalid file path.")

    if any(part in IGNORED_DIRS for part in relative.parts):
        raise RepositoryError("Access to this directory is not allowed.")

    # Reject symlinks in any part of the requested path.
    current = root

    for part in relative.parts:
        current = current / part

        if current.is_symlink():
            raise RepositoryError("Symbolic links cannot be opened.")

    target = (root / relative).resolve()

    if not target.is_relative_to(root):
        raise RepositoryError("File path escapes the repository.")

    if not target.is_file():
        raise RepositoryError("File not found.")

    max_file_size = 1_000_000  # 1 MB

    if target.stat().st_size > max_file_size:
        raise RepositoryError("File is too large to display (maximum 1 MB).")

    try:
        content = target.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise RepositoryError(
            "This file is binary or does not use UTF-8 encoding."
        ) from exc
    except OSError as exc:
        raise RepositoryError("Could not read the requested file.") from exc

    if "\x00" in content:
        raise RepositoryError("Binary files cannot be displayed.")

    return {
        "repository_id": repository_id,
        "name": target.name,
        "path": target.relative_to(root).as_posix(),
        "language": LANGUAGE_EXTENSIONS.get(
            target.suffix.lower(), "Text"
        ),
        "content": content,
        "size_bytes": target.stat().st_size,
        "line_count": len(content.splitlines()),
    }
