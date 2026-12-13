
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


#2
# import subprocess
# from pathlib import Path

# from src.tools import REPO_ROOT

# IMAGE_NAME = "agent-test-runner"
# TEST_TIMEOUT_SECONDS = 60


# def run_tests(repo_path: Path | str | None = None) -> dict:
#     """Discover and run the repository's pytest suite in Docker."""

#     repository = Path(repo_path or REPO_ROOT).resolve()

#     if not repository.is_dir():
#         return {
#             "passed": False,
#             "returncode": None,
#             "output": f"Repository not found: {repository}",
#         }

#     # Discover Python test files without executing repository code.
#     excluded_dirs = {
#         ".git",
#         ".venv",
#         "venv",
#         "__pycache__",
#         ".pytest_cache",
#         "node_modules",
#     }

#     test_files = []

#     for path in repository.rglob("*.py"):
#         relative_path = path.relative_to(repository)

#         if any(part in excluded_dirs for part in relative_path.parts):
#             continue

#         if (
#             path.name.startswith("test_")
#             or path.name.endswith("_test.py")
#         ):
#             if path.is_file():
#                 test_files.append(
#                     relative_path.as_posix()
#                 )

#     if not test_files:
#         return {
#             "passed": False,
#             "returncode": None,
#             "output": (
#                 "No Python test files were found. Expected filenames "
#                 "such as test_example.py or example_test.py."
#             ),
#         }

#     test_files.sort()

#     command = [
#         "docker",
#         "run",
#         "--rm",
#         "--network",
#         "none",
#         "--memory",
#         "512m",
#         "--cpus",
#         "1",
#         "--pids-limit",
#         "128",
#         "--read-only",
#         "--tmpfs",
#         "/tmp:rw,noexec,nosuid,size=64m",
#         "--mount",
#         f"type=bind,source={repository},target=/workspace,readonly",
#         "-w",
#         "/workspace",
#         IMAGE_NAME,
#         "python",
#         "-m",
#         "pytest",
#         "-p",
#         "no:cacheprovider",
#         "-v",
#         *test_files,
#     ]

#     try:
#         result = subprocess.run(
#             command,
#             capture_output=True,
#             text=True,
#             timeout=TEST_TIMEOUT_SECONDS,
#             check=False,
#         )

#         return {
#             "passed": result.returncode == 0,
#             "returncode": result.returncode,
#             "output": result.stdout + result.stderr,
#         }

#     except subprocess.TimeoutExpired as exc:
#         output = (
#             (exc.stdout or "")
#             + (exc.stderr or "")
#             + f"\nTest execution timed out after "
#               f"{TEST_TIMEOUT_SECONDS} seconds."
#         )

#         if isinstance(output, bytes):
#             output = output.decode(errors="replace")

#         return {
#             "passed": False,
#             "returncode": None,
#             "output": output,
#         }

#     except FileNotFoundError:
#         return {
#             "passed": False,
#             "returncode": None,
#             "output": (
#                 "Docker CLI was not found. Make sure Docker is installed "
#                 "and available in your terminal."
#             ),
#         }



import hashlib
import subprocess
from pathlib import Path

from src.tools import REPO_ROOT

IMAGE_NAME = "agent-test-runner"
TEST_TIMEOUT_SECONDS = 60
BUILD_TIMEOUT_SECONDS = 300

DOCKERFILE_PATH = (
    Path(__file__).resolve().parent.parent
    / "sandbox"
    / "Dockerfile"
)


def run_tests(repo_path: Path | str | None = None,test_paths: list[str] | None = None,) -> dict:
    """Build a dependency-aware test image and run repository tests."""

    repository = Path(repo_path or REPO_ROOT).resolve()

    if not repository.is_dir():
        return {
            "passed": False,
            "returncode": None,
            "output": f"Repository not found: {repository}",
        }

    requirements_file = repository / "requirements.txt"

    if not requirements_file.is_file():
        return {
            "passed": False,
            "returncode": None,
            "output": "Target repository does not contain requirements.txt.",
        }

    if not DOCKERFILE_PATH.is_file():
        return {
            "passed": False,
            "returncode": None,
            "output": f"Dockerfile not found: {DOCKERFILE_PATH}",
        }

    # Create a unique image tag based on dependency and Dockerfile contents.
    image_hash = hashlib.sha256(
        requirements_file.read_bytes()
        + DOCKERFILE_PATH.read_bytes()
    ).hexdigest()[:12]

    image_tag = f"{IMAGE_NAME}:{image_hash}"

    # Discover Python test files.
        # Discover or validate Python test files.
    excluded_dirs = {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        "node_modules",
    }

    if test_paths is not None:
        test_files = []

        for test_path in test_paths:
            relative = Path(test_path)

            if (
                relative.is_absolute()
                or ".." in relative.parts
                or relative.suffix != ".py"
                or not (
                    relative.name.startswith("test_")
                    or relative.name.endswith("_test.py")
                )
            ):
                return {
                    "passed": False,
                    "returncode": None,
                    "output": f"Invalid test path: {test_path}",
                }

            target = (repository / relative).resolve()

            if (
                not target.is_relative_to(repository)
                or target.is_symlink()
                or not target.is_file()
            ):
                return {
                    "passed": False,
                    "returncode": None,
                    "output": f"Test file not found or unsafe: {test_path}",
                }

            if any(part in excluded_dirs for part in relative.parts):
                return {
                    "passed": False,
                    "returncode": None,
                    "output": f"Test path is excluded: {test_path}",
                }

            test_files.append(relative.as_posix())

        test_files = sorted(set(test_files))

    else:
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
                    test_files.append(relative_path.as_posix())

        test_files.sort()

    if not test_files:
        return {
            "passed": False,
            "returncode": None,
            "output": "No Python test files were found.",
        }
    # excluded_dirs = {
    #     ".git",
    #     ".venv",
    #     "venv",
    #     "__pycache__",
    #     ".pytest_cache",
    #     "node_modules",
    # }

    # test_files = []

    # for path in repository.rglob("*.py"):
    #     relative_path = path.relative_to(repository)

    #     if any(part in excluded_dirs for part in relative_path.parts):
    #         continue

    #     if (
    #         path.name.startswith("test_")
    #         or path.name.endswith("_test.py")
    #     ):
    #         if path.is_file():
    #             test_files.append(relative_path.as_posix())

    # if not test_files:
    #     return {
    #         "passed": False,
    #         "returncode": None,
    #         "output": "No Python test files were found.",
    #     }

    test_files.sort()

    # Build Docker image using the target repository's requirements.txt.
    build_command = [
        "docker",
        "build",
        "-f",
        str(DOCKERFILE_PATH),
        "-t",
        image_tag,
        str(repository),
    ]

    try:
        build_result = subprocess.run(
            build_command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=BUILD_TIMEOUT_SECONDS,
            check=False,
        )

        build_output = ((build_result.stdout or "")+ (build_result.stderr or ""))

        if build_result.returncode != 0:
            return {
                "passed": False,
                "returncode": build_result.returncode,
                "output": (
                    "Docker image build failed:\n" + build_output
                ),
            }

        # Run tests in an isolated, read-only container.
        test_command = [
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
            image_tag,
            "python",
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-v",
            *test_files,
        ]

        # result = subprocess.run(
        #     test_command,
        #     capture_output=True,
        #     text=True,
        #     timeout=TEST_TIMEOUT_SECONDS,
        #     check=False,
        # )
        result = subprocess.run(
            test_command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TEST_TIMEOUT_SECONDS,
            check=False,
        )

        return {
            "passed": result.returncode == 0,
            "returncode": result.returncode,
            "output": (
                "Docker image built successfully.\n\n"
                + (result.stdout or "")
                + (result.stderr or "")
            ),
        }

    except subprocess.TimeoutExpired:
        return {
            "passed": False,
            "returncode": None,
            "output": "Docker build or test execution timed out.",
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
