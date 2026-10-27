import argparse
import time
from pathlib import Path
from src.reporting import save_execution_report
from src.graph import agent_graph
import uuid
from langgraph.types import Command


def print_report(result, repo_root, issue, elapsed_time):
    """Print a clear summary of the CodePilot execution."""

    status = result.get("status", "unknown")
    attempts = result.get("attempts", 0)
    error = result.get("error")
    proposal = result.get("proposal")
    tests_passed = result.get("tests_passed")
    test_output = result.get("test_output", "")
    diff = result.get("diff", "")

    print("\n" + "=" * 50)
    print("             CODEPILOT FINAL REPORT")
    print("=" * 50)

    print(f"\nIssue: {issue}")
    print(f"Repository: {repo_root}")
    print(f"Status: {status.upper()}")
    print(f"Attempts: {attempts}")
    print(f"Execution time: {elapsed_time:.2f} seconds")

    print("\n--- Verification Summary ---")

    if status == "verified" and tests_passed is True:
        print("Result: SUCCESS")
        print("The proposed changes passed verification.")
    elif tests_passed is False:
        print("Result: FAILED")
        print("The proposed changes did not pass verification.")
    else:
        print("Result: INCOMPLETE")
        print("Verification did not complete successfully.")

    if error:
        print(f"\nError: {error}")

    if proposal:
        print("\n--- Agent Analysis ---")
        print(f"Changes required: {proposal.get('needs_changes')}")
        print(f"Explanation: {proposal.get('explanation', 'Not provided')}")

        file_path = proposal.get("file_path")
        if file_path:
            print(f"Target file: {file_path}")

    if diff:
        print("\n--- Proposed Changes ---")
        print(diff)
    else:
        print("\nNo diff was generated.")

    if test_output:
        print("\n--- Verification Test Output ---")
        print(test_output)
    else:
        print("\nNo test output is available.")

    # print("\n--- Safety Summary ---")
    # print("Verification uses a disposable workspace.")
    # print("The original repository has not been modified by verification.")
    
    print("\n--- Safety Summary ---")
    print("Verification uses a disposable workspace.")

    if result.get("applied_to_original", False):
        print("Application: SUCCESS")
        print("The verified patch was applied to the original repository.")

        applied_path = result.get("applied_path")
        if applied_path:
            print(f"Updated file: {applied_path}")
    elif status == "verified" and tests_passed is True:
        print("Application: NOT PERFORMED")
        print("The patch passed verification, but the original repository was not modified.")
    else:
        print("Application: NOT PERFORMED")
        print("The original repository was not modified because the workflow did not complete successfully.")

    print("\n" + "=" * 50)


def main():
    parser = argparse.ArgumentParser(
        description="Run CodePilot using LangGraph."
    )

    parser.add_argument(
        "--repo",
        default="sample_repo_buggy",
        help="Path to the repository to analyze.",
    )

    parser.add_argument(
        "--issue",
        default=None,
        help="Describe the bug to investigate.",
    )

    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use a predefined proposal without calling Gemini.",
    )

    args = parser.parse_args()

    repo_root = Path(args.repo).resolve()

    if not repo_root.is_dir():
        print(f"Repository not found: {repo_root}")
        return

    issue = args.issue

    if not issue:
        issue = input("Describe the bug: ").strip()

    if not issue:
        print("Please provide a bug description.")
        return

    initial_state = {
        "issue": issue,
        "repo_root": str(repo_root),
        "offline": args.offline,
        "proposal": None,
        "error": None,
        "attempts": 0,
        "max_attempts": 3,
        "feedback": "",
        "test_output": "",
        "tests_passed": None,
        "diff": "",
        "status": "started",
        "require_approval": True,
        "approval_decision": None,
        "apply_to_original": True,
    }

    mode = "OFFLINE" if args.offline else "GEMINI"

    print(f"\nTarget repository: {repo_root}")
    print(f"Mode: {mode}")
    print("\nStarting CodePilot workflow...")

    start_time = time.perf_counter()

    try:
        # result = agent_graph.invoke(initial_state)
        config = {
        "configurable": {
            "thread_id": uuid.uuid4().hex
            }
        }

        result = agent_graph.invoke(initial_state, config=config)

        while result.get("__interrupt__"):
            interrupt_data = result["__interrupt__"][0].value

            print("\n" + "=" * 60)
            print("PATCH APPROVAL REQUIRED")
            print("=" * 60)
            print(f"Issue: {interrupt_data['issue']}")
            print(f"File: {interrupt_data['file_path']}")
            print(f"Explanation: {interrupt_data['explanation']}")
            print("\nProposed diff:")
            print(interrupt_data["diff"])
            print("=" * 60)

            decision = input(
                "\nApprove this patch? Type 'approve' or 'reject': "
            ).strip().lower()

            while decision not in {"approve", "reject"}:
                print("Invalid choice. Please enter 'approve' or 'reject'.")
                decision = input("Your decision: ").strip().lower()

            result = agent_graph.invoke(
                Command(resume=decision),
                config=config,
            )

    except Exception as exc:
        elapsed_time = time.perf_counter() - start_time
        print(f"\nWorkflow failed: {exc}")
        print(f"Execution time: {elapsed_time:.2f} seconds")
        return

    # elapsed_time = time.perf_counter() - start_time

    # print_report(result, repo_root, issue, elapsed_time)
    elapsed_time = time.perf_counter() - start_time

    print_report(result, repo_root, issue, elapsed_time)

    try:
        report_path = save_execution_report(
            issue=issue,
            repo_root=repo_root,
            mode=mode,
            result=result,
            elapsed_time=elapsed_time,
        )
        print(f"\nExecution report saved to: {report_path}")
    except (OSError, TypeError, ValueError) as exc:
        print(f"\nWarning: Could not save execution report: {exc}")


if __name__ == "__main__":
    main()