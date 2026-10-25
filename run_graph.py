
# from src.graph import agent_graph

# result = agent_graph.invoke({
#     "issue": (
#         "Handle division by zero by raising ValueError "
#         "in sample_repo/calculator.py."
#     ),
#     "proposal": None,
#     "error": None,
#     "attempts": 0,
#     "max_attempts": 2,
#     "approved": False,
#     "test_output": "",
#     "status": "started",
# })

# print("Status:", result["status"])
# print("Attempts:", result["attempts"])
# print("Error:", result["error"])
# print("Proposal:", result["proposal"])

import argparse
from pathlib import Path

from src.graph import agent_graph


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
        "proposal": None,
        "error": None,
        "attempts": 0,
        "test_output": "",
        "tests_passed": None,
        "diff": "",
        "status": "started",
    }

    print(f"\nTarget repository: {repo_root}")
    print("\nStarting CodePilot LangGraph workflow...")

    try:
        result = agent_graph.invoke(initial_state)
    except Exception as exc:
        print(f"\nWorkflow failed: {exc}")
        return

    print("\n========== CODEPILOT REPORT ==========")
    print("Status:", result.get("status"))
    print("Attempts:", result.get("attempts", 0))
    print("Error:", result.get("error"))

    proposal = result.get("proposal")

    if proposal:
        print("\n--- Agent Analysis ---")
        print("Needs changes:", proposal.get("needs_changes"))
        print("Explanation:", proposal.get("explanation"))

        if proposal.get("file_path"):
            print("File:", proposal["file_path"])

    if result.get("diff"):
        print("\n--- Proposed Diff ---")
        print(result["diff"])

    if result.get("test_output"):
        print("\n--- Docker Test Output ---")
        print(result["test_output"])

    if result.get("tests_passed") is not None:
        print("\nTests passed:", result["tests_passed"])

    print("\nThe original repository has not been modified.")
    print("======================================")


if __name__ == "__main__":
    main()