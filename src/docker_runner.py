
# import subprocess
# from pathlib import Path

# from src.tools import REPO_ROOT

# IMAGE_NAME = "agent-test-runner"


# def run_tests(repo_path: Path | str | None = None) -> dict:
#     """Run target repository tests in an isolated Docker container."""

#     repository = Path(repo_path or REPO_ROOT).resolve()

#     if not repository.is_dir():
#         return {
#             "passed": False,
#             "output": f"Repository not found: {repository}",
#         }

#     test_file = repository / "tests" / "test_calculator.py"

#     if not test_file.is_file():
#         return {
#             "passed": False,
#             "output": "tests/test_calculator.py was not found.",
#         }

#     command = [
#         "docker", "run", "--rm",
#         "--network", "none",
#         "--memory", "512m",
#         "--cpus", "1",
#         "--pids-limit", "128",
#         "--read-only",
#         "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
#         "--mount",
#         f"type=bind,source={repository},target=/workspace,readonly",
#         "-w", "/workspace",
#         IMAGE_NAME,
#         "python", "-m", "pytest",
#         "-p", "no:cacheprovider",
#         "tests/test_calculator.py", "-v",
#     ]

#     try:
#         result = subprocess.run(
#             command,
#             capture_output=True,
#             text=True,
#             timeout=60,
#             check=False,
#         )

#         return {
#             "passed": result.returncode == 0,
#             "returncode": result.returncode,
#             "output": result.stdout + result.stderr,
#         }

#     except subprocess.TimeoutExpired:
#         return {
#             "passed": False,
#             "output": "Test execution timed out after 60 seconds.",
#         }

#     except FileNotFoundError:
#         return {
#             "passed": False,
#             "output": "Docker CLI was not found.",
#         }

import subprocess
from pathlib import Path

from src.tools import REPO_ROOT

IMAGE_NAME = "agent-test-runner"
TEST_TIMEOUT_SECONDS = 60


def run_tests(repo_path: Path | str | None = None) -> dict:
    """Discover and run the repository's pytest suite in Docker."""

    repository = Path(repo_path or REPO_ROOT).resolve()

    if not repository.is_dir():
        return {
            "passed": False,
            "returncode": None,
            "output": f"Repository not found: {repository}",
        }

    # Discover Python test files without executing repository code.
    excluded_dirs = {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        "node_modules",
    }

    test_files = []

    for path in repository.rglob("*.py"):
        relative_path = path.relative_to(repository)

        if any(part in excluded_dirs for part in relative_path.parts):
            continue

        if (
            path.name.startswith("test_")
            or path.name.endswith("_test.py")
        ):
            if path.is_file():
                test_files.append(
                    relative_path.as_posix()
                )

    if not test_files:
        return {
            "passed": False,
            "returncode": None,
            "output": (
                "No Python test files were found. Expected filenames "
                "such as test_example.py or example_test.py."
            ),
        }

    test_files.sort()

    command = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "--memory",
        "512m",
        "--cpus",
        "1",
        "--pids-limit",
        "128",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        "--mount",
        f"type=bind,source={repository},target=/workspace,readonly",
        "-w",
        "/workspace",
        IMAGE_NAME,
        "python",
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "-v",
        *test_files,
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=TEST_TIMEOUT_SECONDS,
            check=False,
        )

        return {
            "passed": result.returncode == 0,
            "returncode": result.returncode,
            "output": result.stdout + result.stderr,
        }

    except subprocess.TimeoutExpired as exc:
        output = (
            (exc.stdout or "")
            + (exc.stderr or "")
            + f"\nTest execution timed out after "
              f"{TEST_TIMEOUT_SECONDS} seconds."
        )

        if isinstance(output, bytes):
            output = output.decode(errors="replace")

        return {
            "passed": False,
            "returncode": None,
            "output": output,
        }

    except FileNotFoundError:
        return {
            "passed": False,
            "returncode": None,
            "output": (
                "Docker CLI was not found. Make sure Docker is installed "
                "and available in your terminal."
            ),
        }