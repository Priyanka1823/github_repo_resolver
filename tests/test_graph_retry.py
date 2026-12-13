from pathlib import Path

from src import graph
from src.schemas import PatchProposal


def test_graph_retries_after_failed_verification(monkeypatch):
    """Verify that failed test feedback reaches the next proposal."""

    repo_root = Path("sample_repo_buggy").resolve()

    # First proposal is intentionally incorrect.
    bad_proposal = PatchProposal(
        needs_changes=True,
        file_path="calculator.py",
        proposed_content=(
            "def divide(a: float, b: float) -> float:\n"
            "    return a / b\n"
        ),
        explanation="Intentionally incorrect proposal for testing retries.",
        tests_to_run=["pytest"],
    )

    # Second proposal contains the correct fix.
    good_proposal = PatchProposal(
        needs_changes=True,
        file_path="calculator.py",
        proposed_content=(
            "def divide(a: float, b: float) -> float:\n"
            '    if b == 0:\n'
            '        raise ValueError("Cannot divide by zero")\n'
            "    return a / b\n"
        ),
        explanation="Handle division by zero correctly.",
        tests_to_run=["pytest"],
    )

    proposal_calls = []
    test_calls = []

    def fake_propose_fix(issue, repo_root, feedback=None):
        proposal_calls.append(feedback)

        if len(proposal_calls) == 1:
            return bad_proposal

        # The second proposal must receive the first failure's feedback.
        assert feedback
        assert "did not pass the tests" in feedback
        assert "AssertionError" in feedback

        return good_proposal

    def fake_run_tests(workspace):
        test_calls.append(workspace)

        if len(test_calls) == 1:
            return {
                "passed": False,
                "output": "AssertionError: expected ValueError",
            }

        return {
            "passed": True,
            "output": "3 passed",
        }

    # Replace the real Gemini and Docker calls for this test only.
    monkeypatch.setattr(graph, "propose_fix", fake_propose_fix)
    monkeypatch.setattr(graph, "run_tests", fake_run_tests)

    initial_state = {
        "issue": (
            "The divide function should raise ValueError "
            "when the divisor is zero."
        ),
        "repo_root": str(repo_root),
        "offline": False,
        "proposal": None,
        "error": None,
        "attempts": 0,
        "max_attempts": 3,
        "feedback": "",
        "test_output": "",
        "tests_passed": None,
        "diff": "",
        "status": "started",
    }

    # result = graph.agent_graph.invoke(initial_state)
    result = graph.agent_graph.invoke(
        initial_state,
        config={"configurable": {"thread_id": "test-retry"}},
    )

    # Confirm that the graph generated two proposals.
    assert len(proposal_calls) == 2

    # Confirm that tests ran twice.
    assert len(test_calls) == 2

    # Confirm that the failed attempt's feedback reached the retry.
    assert proposal_calls[0] in (None, "")
    assert "AssertionError" in proposal_calls[1]

    # Confirm that the second proposal passed verification.
    # assert result["status"] == "verified"
    assert result["status"] == "verified", f"Graph result: {result}"
    assert result["attempts"] == 2
    assert result["tests_passed"] is True

def test_graph_stops_after_maximum_attempts(monkeypatch):
    """Verify that the graph stops after three failed attempts."""

    repo_root = Path("sample_repo_buggy").resolve()

    bad_proposal = PatchProposal(
        needs_changes=True,
        file_path="calculator.py",
        proposed_content=(
            "def divide(a: float, b: float) -> float:\n"
            "    return a / b\n"
        ),
        explanation="Intentionally incorrect proposal.",
        tests_to_run=["pytest"],
    )

    proposal_calls = []
    test_calls = []

    def fake_propose_fix(issue, repo_root, feedback=None):
        proposal_calls.append(feedback)
        return bad_proposal

    def fake_run_tests(workspace):
        test_calls.append(workspace)
        return {
            "passed": False,
            "output": "AssertionError: expected ValueError",
        }

    # Simulate proposal generation and test execution.
    monkeypatch.setattr(graph, "propose_fix", fake_propose_fix)
    monkeypatch.setattr(graph, "run_tests", fake_run_tests)

    initial_state = {
        "issue": (
            "The divide function should raise ValueError "
            "when the divisor is zero."
        ),
        "repo_root": str(repo_root),
        "offline": False,
        "proposal": None,
        "error": None,
        "attempts": 0,
        "max_attempts": 3,
        "feedback": "",
        "test_output": "",
        "tests_passed": None,
        "diff": "",
        "status": "started",
    }

    # result = graph.agent_graph.invoke(initial_state)
    result = graph.agent_graph.invoke(
        initial_state,
        config={"configurable": {"thread_id": "test-max-attempts"}},
    )

    # The graph must make exactly three attempts.
    assert len(proposal_calls) == 3
    assert len(test_calls) == 3
    assert result["attempts"] == 3

    # The graph must stop without claiming success.
    assert result["status"] == "verification_failed"
    assert result["tests_passed"] is False

    # Failure feedback should be available on the final attempt.
    assert "AssertionError" in proposal_calls[1]
    assert "AssertionError" in proposal_calls[2]