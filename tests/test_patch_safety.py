from pathlib import Path

from src import graph
from src.git_tools import rollback_patch
import subprocess
from src.patch_tools import create_generated_test

def test_original_file_unchanged_without_approval(
    tmp_path: Path,
    monkeypatch,
):
    """Never modify the original file without explicit approval."""

    repo_root = tmp_path / "sample_repo"
    repo_root.mkdir()

    target = repo_root / "calculator.py"
    original_content = (
        "def divide(a, b):\n"
        "    return a / b\n"
    )
    target.write_text(original_content, encoding="utf-8")

    proposed_content = (
        "def divide(a, b):\n"
        "    if b == 0:\n"
        '        raise ValueError("Cannot divide by zero")\n'
        "    return a / b\n"
    )

    # Simulate successful verification in the disposable workspace.
    monkeypatch.setattr(
        graph,
        "run_tests",
        lambda workspace: {
            "passed": True,
            "output": "3 passed",
        },
    )

    state = {
        "issue": "Handle division by zero.",
        "repo_root": str(repo_root),
        "proposal": {
            "needs_changes": True,
            "file_path": "calculator.py",
            "proposed_content": proposed_content,
            "explanation": "Handle division by zero.",
        },
        "original_content": None,
        "require_approval": False,
        "approval_decision": None,
        "apply_to_original": True,
    }

    result = graph.execute_and_test(state)

    # Verification can succeed without changing the original file.
    assert result["tests_passed"] is True
    assert result["status"] == "verified"
    assert result["applied_to_original"] is False
    assert target.read_text(encoding="utf-8") == original_content


def test_approved_patch_is_applied_and_can_be_rolled_back(
    tmp_path: Path,
    monkeypatch,
):
    """Apply an approved, verified patch and restore its checkpoint."""

    repo_root = tmp_path / "sample_repo"
    repo_root.mkdir()

    target = repo_root / "calculator.py"
    original_content = (
        "def divide(a, b):\n"
        "    return a / b\n"
    )
    target.write_text(original_content, encoding="utf-8")
    # Initialize a Git repository for the CodePilot workflow.
    subprocess.run(
        ["git", "init", str(repo_root)],
        check=True,
        capture_output=True,
        text=True,
    )

    subprocess.run(
        ["git", "-C", str(repo_root), "config", "user.name", "CodePilot Tests"],
        check=True,
    )

    subprocess.run(
        ["git", "-C", str(repo_root), "config", "user.email", "codepilot-tests@example.com"],
        check=True,
    )

    subprocess.run(
        ["git", "-C", str(repo_root), "add", "calculator.py"],
        check=True,
    )

    subprocess.run(
        ["git", "-C", str(repo_root), "commit", "-m", "Initial commit"],
        check=True,
    )
    proposed_content = (
        "def divide(a, b):\n"
        "    if b == 0:\n"
        '        raise ValueError("Cannot divide by zero")\n'
        "    return a / b\n"
    )

    # Simulate successful tests in the disposable workspace.
    monkeypatch.setattr(
        graph,
        "run_tests",
        lambda workspace: {
            "passed": True,
            "output": "3 passed",
        },
    )

    state = {
        "issue": "Handle division by zero.",
        "repo_root": str(repo_root),
        "proposal": {
            "needs_changes": True,
            "file_path": "calculator.py",
            "proposed_content": proposed_content,
            "explanation": "Handle division by zero.",
        },
        "original_content": original_content,
        "require_approval": True,
        "approval_decision": "approve",
        "apply_to_original": True,
    }

    result = graph.execute_and_test(state)

    # The original file should change only after approval and verification.
    assert result["tests_passed"] is True
    assert result["status"] == "verified"
    assert result["applied_to_original"] is True
    assert target.read_text(encoding="utf-8") == proposed_content

    # Confirm the checkpoint can safely restore the original file.
    # restored_path = rollback_patch(
    #     repo_root=repo_root,
    #     checkpoint_id=result["patch_checkpoint_id"],
    #     expected_current_sha256=result["patched_sha256"],
    # )

    restored_path = rollback_patch(
        repo_root=repo_root,
        checkpoint_id=result["patch_checkpoint_id"],
        expected_current_sha256=result["patched_sha256"],
        expected_commit_hash=result["git_commit_hash"],
        expected_branch=result["git_branch"],
    )
    assert restored_path == target
    assert target.read_text(encoding="utf-8") == original_content



def test_generated_test_is_created_inside_tests_directory(
    tmp_path: Path,
):
    """Create a valid regression test in the disposable workspace."""

    workspace = tmp_path / "repo"
    workspace.mkdir()

    content = (
        "def test_example():\n"
        "    assert 1 + 1 == 2\n"
    )

    created_file = create_generated_test(
        workspace,
        "tests/test_generated.py",
        content,
    )

    assert created_file.exists()
    assert created_file.read_text(encoding="utf-8") == content
    assert created_file.relative_to(workspace).as_posix() == (
        "tests/test_generated.py"
    )


def test_generated_test_rejects_path_traversal(
    tmp_path: Path,
):
    """Reject generated tests attempting to escape the workspace."""

    workspace = tmp_path / "repo"
    workspace.mkdir()

    import pytest

    with pytest.raises(ValueError, match="Path traversal"):
        create_generated_test(
            workspace,
            "../test_escape.py",
            "def test_example():\n    pass\n",
        )


def test_generated_test_does_not_overwrite_existing_file(
    tmp_path: Path,
):
    """Never overwrite an existing test file."""

    workspace = tmp_path / "repo"
    test_dir = workspace / "tests"
    test_dir.mkdir(parents=True)

    existing_file = test_dir / "test_existing.py"
    existing_file.write_text("original content", encoding="utf-8")

    import pytest

    with pytest.raises(ValueError, match="Refusing to overwrite"):
        create_generated_test(
            workspace,
            "tests/test_existing.py",
            "def test_example():\n    pass\n",
        )

    assert existing_file.read_text(encoding="utf-8") == "original content"


def test_generated_test_rejects_invalid_python_syntax(
    tmp_path: Path,
):
    """Reject generated test files containing invalid Python."""

    workspace = tmp_path / "repo"
    workspace.mkdir()

    import pytest

    with pytest.raises(ValueError, match="syntax error"):
        create_generated_test(
            workspace,
            "tests/test_invalid.py",
            "def test_example(: pass",
        )