from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from src.agent import propose_fix, create_diff
from src.offline_proposals import get_offline_proposal
from src.tools import read_python_file
from src.patch_tools import (
    create_disposable_workspace,
    apply_patch,
    apply_verified_patch,
    cleanup_workspace,
)
from src.docker_runner import run_tests
from langgraph.types import interrupt
from langgraph.checkpoint.memory import InMemorySaver

class AgentState(TypedDict, total=False):
    issue: str
    repo_root: str
    offline: bool
    require_approval: bool
    approval_decision: str | None
    proposal: dict | None
    error: str | None
    attempts: int
    max_attempts: int
    feedback: str
    test_output: str
    tests_passed: bool | None
    diff: str
    status: str
    original_content: str | None     #added to original repo
    apply_to_original: bool
    applied_to_original: bool
    applied_path: str | None
    



def analyze_issue(state: AgentState) -> dict:
    """Validate the user's bug description and repository."""

    issue = state.get("issue", "").strip()
    repo_root = Path(
        state.get("repo_root", "sample_repo")
    ).resolve()

    if not issue:
        return {
            "status": "failed",
            "error": "Issue description is empty.",
        }

    if not repo_root.is_dir():
        return {
            "status": "failed",
            "error": f"Repository not found: {repo_root}",
        }

    return {
        "issue": issue,
        "repo_root": str(repo_root),
        "status": "analyzing",
        "error": None,
    }


# def propose_patch(state: AgentState) -> dict:
#     """Ask Gemini to analyze the issue and propose a fix."""

#     try:
#         proposal = propose_fix(
#             state["issue"],
#             Path(state["repo_root"]),
#         )

#         return {
#             "proposal": proposal.model_dump(),
#             "attempts": state.get("attempts", 0) + 1,
#             "error": None,
#             "status": "proposal_ready",
#         }

#     except Exception as exc:
#         return {
#             "attempts": state.get("attempts", 0) + 1,
#             "error": str(exc),
#             "status": "failed",
#         }

# def propose_patch(state: AgentState) -> dict:
#     """Generate a proposal using offline mode or Gemini."""

#     try:
#         repo_root = Path(state["repo_root"])

#         if state.get("offline", False):
#             proposal = get_offline_proposal(
#                 state["issue"],
#                 repo_root,
#             )
#         else:
#             proposal = propose_fix(
#                 state["issue"],
#                 repo_root,
#             )

#         return {
#             "proposal": proposal.model_dump(),
#             "attempts": state.get("attempts", 0) + 1,
#             "error": None,
#             "status": "proposal_ready",
#         }

#     except Exception as exc:
#         return {
#             "attempts": state.get("attempts", 0) + 1,
#             "error": str(exc),
#             "status": "failed",
#         }

def propose_patch(state: AgentState) -> dict:
    """Generate a proposal using offline mode or Gemini."""

    try:
        repo_root = Path(state["repo_root"])
        feedback = state.get("feedback", "")

        if state.get("offline", False):
            proposal = get_offline_proposal(
                state["issue"],
                repo_root,
            )
        else:
            proposal = propose_fix(
                state["issue"],
                repo_root,
                feedback=feedback or None,
            )

        return {
            "proposal": proposal.model_dump(),
            "attempts": state.get("attempts", 0) + 1,
            "error": None,
            "status": "proposal_ready",
        }

    except Exception as exc:
        return {
            "attempts": state.get("attempts", 0) + 1,
            "error": str(exc),
            "status": "failed",
        }


def validate_proposal(state: AgentState) -> dict:
    """Check that the generated proposal is usable."""

    proposal = state.get("proposal")

    if not isinstance(proposal, dict):
        return {
            "status": "failed",
            "error": "The agent did not produce a valid proposal.",
        }

    # A proposal may correctly conclude that no change is needed.
    if proposal.get("needs_changes") is False:
        return {
            "status": "no_changes_needed",
            "error": None,
        }

    if not proposal.get("file_path"):
        return {
            "status": "failed",
            "error": "The proposal does not specify a file path.",
        }

    if not proposal.get("proposed_content"):
        return {
            "status": "failed",
            "error": "The proposal contains no replacement content.",
        }

    return {
        "status": "proposal_validated",
        "error": None,
    }

# def request_approval(state: AgentState) -> dict:
#     """Request human approval before verifying a proposed patch."""

#     # Preserve non-interactive behavior for automated tests.
#     if not state.get("require_approval", False):
#         return {
#             "approval_decision": "approve",
#             "status": "approved",
#             "error": None,
#         }

#     proposal = state.get("proposal") or {}
#     repo_root = Path(state["repo_root"])
#     file_path = proposal["file_path"]

#     # Generate the diff without modifying the original repository.
#     original_content = read_python_file(file_path, repo_root)

#     proposed_content = proposal["proposed_content"]

#     diff = create_diff(
#         file_path,
#         original_content,
#         proposed_content,
#     )

#     # Pause the graph and expose the patch for human review.
#     decision = interrupt({
#         "type": "patch_approval",
#         "issue": state["issue"],
#         "file_path": file_path,
#         "explanation": proposal.get("explanation", ""),
#         "diff": diff,
#         "message": "Approve this patch before Docker verification.",
#     })

#     decision = str(decision).strip().lower()

#     if decision not in {"approve", "reject"}:
#         return {
#             "approval_decision": decision,
#             "diff": diff,
#             "status": "failed",
#             "error": "Invalid approval decision. Expected approve or reject.",
#         }

#     if decision == "reject":
#         return {
#             "approval_decision": "reject",
#             "diff": diff,
#             "status": "rejected",
#             "error": None,
#         }

#     return {
#         "approval_decision": "approve",
#         "diff": diff,
#         "status": "approved",
#         "error": None,
#     }

def request_approval(state: AgentState) -> dict:
    """Request human approval before verifying a proposed patch."""

    # Automated tests remain non-interactive and never update the original repo.
    if not state.get("require_approval", False):
        return {
            "approval_decision": "approve",
            "status": "approved",
            "error": None,
        }

    proposal = state.get("proposal") or {}
    repo_root = Path(state["repo_root"])
    file_path = proposal["file_path"]

    # Capture the exact original content before asking for approval.
    original_content = read_python_file(file_path, repo_root)
    proposed_content = proposal["proposed_content"]

    diff = create_diff(
        file_path,
        original_content,
        proposed_content,
    )

    # Pause the graph and expose the patch for human review.
    decision = interrupt({
        "type": "patch_approval",
        "issue": state["issue"],
        "file_path": file_path,
        "explanation": proposal.get("explanation", ""),
        "diff": diff,
        "message": "Approve this patch before Docker verification.",
    })

    decision = str(decision).strip().lower()

    if decision not in {"approve", "reject"}:
        return {
            "approval_decision": decision,
            "original_content": original_content,
            "diff": diff,
            "status": "failed",
            "error": "Invalid approval decision. Expected approve or reject.",
        }

    if decision == "reject":
        return {
            "approval_decision": "reject",
            "original_content": original_content,
            "diff": diff,
            "status": "rejected",
            "error": None,
        }

    return {
        "approval_decision": "approve",
        "original_content": original_content,
        "diff": diff,
        "status": "approved",
        "error": None,
    }


# def execute_and_test(state: AgentState) -> dict:
#     """Test a proposed fix in a disposable repository workspace."""

#     workspace = None

#     try:
#         repo_root = Path(state["repo_root"])
#         proposal = state["proposal"]

#         workspace = create_disposable_workspace(repo_root)
#         diff = ""

#         if proposal.get("needs_changes", True):
#             file_path = proposal["file_path"]

#             original_content = read_python_file(
#                 file_path,
#                 repo_root,
#             )

#             apply_patch(
#                 workspace,
#                 file_path,
#                 proposal["proposed_content"],
#             )

#             updated_content = (
#                 workspace / file_path
#             ).read_text(encoding="utf-8")

#             diff = create_diff(
#                 file_path,
#                 original_content,
#                 updated_content,
#             )

#         result = run_tests(workspace)

#         tests_passed = result["passed"]
#         test_output = result["output"]

#         if tests_passed:
#             return {
#                 "diff": diff,
#                 "tests_passed": True,
#                 "test_output": test_output,
#                 "feedback": "",
#                 "status": "verified",
#                 "error": None,
#             }

#         feedback = (
#             "The proposed fix did not pass the tests.\n\n"
#             f"Test output:\n{test_output}\n\n"
#             "Analyze the failures and propose a corrected fix."
#         )

#         return {
#             "diff": diff,
#             "tests_passed": False,
#             "test_output": test_output,
#             "feedback": feedback,
#             "status": "verification_failed",
#             "error": None,
#         }

#     except Exception as exc:
#         return {
#             "tests_passed": False,
#             "test_output": "",
#             "feedback": f"Verification could not complete: {exc}",
#             "status": "failed",
#             "error": str(exc),
#         }

#     finally:
#         if workspace is not None:
#             try:
#                 cleanup_workspace(workspace)
#             except Exception as exc:
#                 print(
#                     f"Warning: workspace cleanup failed: {exc}"
#                 )

def execute_and_test(state: AgentState) -> dict:
    """Verify a proposed fix and optionally apply it to the original repository."""

    workspace = None
    tests_passed = False
    test_output = ""
    diff = ""

    try:
        repo_root = Path(state["repo_root"])
        proposal = state["proposal"]

        apply_to_original = (
            state.get("apply_to_original", False)
            and state.get("require_approval", False)
            and state.get("approval_decision") == "approve"
        )


        workspace = create_disposable_workspace(repo_root)

        if proposal.get("needs_changes", True):
            file_path = proposal["file_path"]

            # Use the original version captured before human approval.
            expected_original = state.get("original_content")

            current_original = read_python_file(
                file_path,
                repo_root,
            )

            if apply_to_original:
                if expected_original is None:
                    return {
                        "tests_passed": False,
                        "test_output": "",
                        "feedback": "",
                        "status": "failed",
                        "error": (
                            "Cannot apply patch safely: "
                            "original file content was not captured before approval."
                        ),
                    }

                if current_original != expected_original:
                    return {
                        "tests_passed": False,
                        "test_output": "",
                        "feedback": "",
                        "status": "failed",
                        "error": (
                            f"{file_path} changed after approval. "
                            "The original repository was not modified."
                        ),
                    }

            apply_patch(
                workspace,
                file_path,
                proposal["proposed_content"],
            )

            updated_content = (
                workspace / file_path
            ).read_text(encoding="utf-8")

            diff = create_diff(
                file_path,
                current_original,
                updated_content,
            )

        # Run tests only in the disposable workspace.
        result = run_tests(workspace)

        tests_passed = result["passed"]
        test_output = result["output"]

        if not tests_passed:
            feedback = (
                "The proposed fix did not pass the tests.\n\n"
                f"Test output:\n{test_output}\n\n"
                "Analyze the failures and propose a corrected fix."
            )

            return {
                "diff": diff,
                "tests_passed": False,
                "test_output": test_output,
                "feedback": feedback,
                "status": "verification_failed",
                "error": None,
            }

        # Tests passed. Now, and only now, optionally update the original file.
        if apply_to_original and proposal.get("needs_changes", True):
            try:
                applied_path = apply_verified_patch(
                    repo_root=repo_root,
                    relative_path=proposal["file_path"],
                    proposed_content=proposal["proposed_content"],
                    expected_original_content=state["original_content"],
                )
            except Exception as exc:
                return {
                    "diff": diff,
                    "tests_passed": True,
                    "test_output": test_output,
                    "feedback": "",
                    "status": "failed",
                    "error": (
                        "Docker tests passed, but the patch was not applied "
                        f"to the original repository: {exc}"
                    ),
                }

            return {
                "diff": diff,
                "tests_passed": True,
                "test_output": test_output,
                "feedback": "",
                "status": "verified",
                "error": None,
                "applied_to_original": True,
                "applied_path": str(applied_path),
            }

        return {
            "diff": diff,
            "tests_passed": True,
            "test_output": test_output,
            "feedback": "",
            "status": "verified",
            "error": None,
            "applied_to_original": False,
        }

    except Exception as exc:
        return {
            "tests_passed": False,
            "test_output": test_output,
            "feedback": f"Verification could not complete: {exc}",
            "status": "failed",
            "error": str(exc),
        }

    finally:
        if workspace is not None:
            try:
                cleanup_workspace(workspace)
            except Exception as exc:
                print(
                    f"Warning: workspace cleanup failed: {exc}"
                )


def route_after_analysis(state: AgentState) -> str:
    return "end" if state["status"] == "failed" else "propose"


def route_after_proposal(state: AgentState) -> str:
    return "end" if state["status"] == "failed" else "validate"


# def route_after_validation(state: AgentState) -> str:
#     return "end" if state["status"] == "failed" else "test"
def route_after_validation(state: AgentState) -> str:
    if state.get("status") in {"failed", "no_changes_needed"}:
        return "end"

    return "approval"

def route_after_approval(state: AgentState) -> str:
    if state.get("status") == "approved":
        return "test"

    return "end"

def route_after_test(state: AgentState) -> str:
    """Retry failed fixes while attempts remain."""

    if state.get("status") == "verified":
        return "end"

    if state.get("status") == "failed":
        return "end"

    attempts = state.get("attempts", 0)
    max_attempts = state.get("max_attempts", 3)

    if attempts < max_attempts:
        return "retry"

    return "end"

builder = StateGraph(AgentState)

builder.add_node("analyze", analyze_issue)
builder.add_node("propose", propose_patch)
builder.add_node("validate", validate_proposal)
builder.add_node("approval", request_approval)
builder.add_node("test", execute_and_test)
# builder.add_conditional_edges(
#     "test",
#     route_after_test,
#     {
#         "retry": "propose",
#         "end": END,
#     },
# )

builder.add_edge(START, "analyze")

builder.add_conditional_edges(
    "analyze",
    route_after_analysis,
    {
        "propose": "propose",
        "end": END,
    },
)

builder.add_conditional_edges(
    "propose",
    route_after_proposal,
    {
        "validate": "validate",
        "end": END,
    },
)

# builder.add_conditional_edges(
#     "validate",
#     route_after_validation,
#     {
#         "test": "test",
#         "end": END,
#     },
# )
builder.add_conditional_edges(
    "validate",
    route_after_validation,
    {
        "approval": "approval",
        "end": END,
    },
)

builder.add_conditional_edges(
    "approval",
    route_after_approval,
    {
        "test": "test",
        "end": END,
    },
)

builder.add_conditional_edges(
    "test",
    route_after_test,
    {
        "retry": "propose",
        "end": END,
    },
)

# builder.add_edge("test", END)

agent_graph = builder.compile(checkpointer=InMemorySaver())
