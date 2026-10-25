
# from typing import TypedDict

# from langgraph.graph import StateGraph, START, END

# from src.agent import propose_fix


# class AgentState(TypedDict):
#     issue: str
#     proposal: dict | None
#     error: str | None
#     attempts: int
#     max_attempts: int
#     approved: bool
#     test_output: str
#     status: str


# def analyze_issue(state: AgentState) -> dict:
#     if not state["issue"].strip():
#         return {
#             "status": "failed",
#             "error": "Issue description is empty",
#         }
#     return {"status": "analyzing"}


# def propose_patch(state: AgentState) -> dict:
#     try:
#         proposal = propose_fix(state["issue"])
#         return {
#             "proposal": proposal.model_dump(),
#             "attempts": state["attempts"] + 1,
#             "error": None,
#             "status": "proposal_ready",
#         }
#     except Exception as exc:
#         return {
#             "error": str(exc),
#             "status": "failed",
#         }


# def validate_proposal(state: AgentState) -> dict:
#     proposal = state["proposal"]

#     if not proposal or not proposal.get("proposed_content"):
#         return {
#             "status": "failed",
#             "error": "Empty proposal",
#         }

#     return {"status": "awaiting_approval"}


# def route_after_analysis(state: AgentState) -> str:
#     return "propose" if state["status"] != "failed" else "end"


# def route_after_proposal(state: AgentState) -> str:
#     if state["status"] == "failed":
#         return "end"
#     return "validate"


# builder = StateGraph(AgentState)

# builder.add_node("analyze", analyze_issue)
# builder.add_node("propose", propose_patch)
# builder.add_node("validate", validate_proposal)

# builder.add_edge(START, "analyze")
# builder.add_conditional_edges(
#     "analyze",
#     route_after_analysis,
#     {"propose": "propose", "end": END},
# )
# builder.add_conditional_edges(
#     "propose",
#     route_after_proposal,
#     {"validate": "validate", "end": END},
# )
# builder.add_edge("validate", END)

# agent_graph = builder.compile()


from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from src.agent import propose_fix, create_diff
from src.tools import read_python_file
from src.patch_tools import (
    create_disposable_workspace,
    apply_patch,
    cleanup_workspace,
)
from src.docker_runner import run_tests


class AgentState(TypedDict, total=False):
    issue: str
    repo_root: str
    proposal: dict | None
    error: str | None
    attempts: int
    test_output: str
    tests_passed: bool | None
    diff: str
    status: str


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


def propose_patch(state: AgentState) -> dict:
    """Ask Gemini to analyze the issue and propose a fix."""

    try:
        proposal = propose_fix(
            state["issue"],
            Path(state["repo_root"]),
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


def execute_and_test(state: AgentState) -> dict:
    """Test the proposal in a temporary copy of the repository."""

    workspace = None

    try:
        repo_root = Path(state["repo_root"])
        proposal = state["proposal"]

        workspace = create_disposable_workspace(repo_root)

        diff = ""

        if proposal.get("needs_changes", True):
            file_path = proposal["file_path"]

            original_content = read_python_file(
                file_path,
                repo_root,
            )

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
                original_content,
                updated_content,
            )

        result = run_tests(workspace)

        return {
            "diff": diff,
            "tests_passed": result["passed"],
            "test_output": result["output"],
            "status": (
                "verified"
                if result["passed"]
                else "verification_failed"
            ),
            "error": None,
        }

    except Exception as exc:
        return {
            "tests_passed": False,
            "test_output": "",
            "status": "failed",
            "error": str(exc),
        }

    finally:
        if workspace is not None:
            try:
                cleanup_workspace(workspace)
            except Exception as exc:
                print(f"Warning: workspace cleanup failed: {exc}")


def route_after_analysis(state: AgentState) -> str:
    return "end" if state["status"] == "failed" else "propose"


def route_after_proposal(state: AgentState) -> str:
    return "end" if state["status"] == "failed" else "validate"


def route_after_validation(state: AgentState) -> str:
    return "end" if state["status"] == "failed" else "test"


builder = StateGraph(AgentState)

builder.add_node("analyze", analyze_issue)
builder.add_node("propose", propose_patch)
builder.add_node("validate", validate_proposal)
builder.add_node("test", execute_and_test)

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

builder.add_conditional_edges(
    "validate",
    route_after_validation,
    {
        "test": "test",
        "end": END,
    },
)

builder.add_edge("test", END)

agent_graph = builder.compile()
