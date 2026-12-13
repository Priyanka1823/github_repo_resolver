from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from src.agent import propose_fix, create_diff
from src.offline_proposals import get_offline_proposal
from src.tools import read_python_file
from src.patch_tools import (
    create_disposable_workspace,
    apply_patch,
    create_generated_test,
    apply_verified_patch,
    cleanup_workspace,
)
from uuid import uuid4

from src.git_tools import (
    create_patch_checkpoint,
    create_agent_branch,
    # create_agent_worktree,
    # remove_agent_worktree,
    commit_verified_patch,
    rollback_patch,
    _sha256,
)
from src.docker_runner import run_tests
from langgraph.types import interrupt
# from langgraph.checkpoint.memory import InMemorySaver
import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver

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
    verification_stage: str
    diff: str
    generated_test_diffs: list[str]
    generated_test_paths: list[str]
    generated_tests_passed: bool | None
    status: str
    original_content: str | None     #added to original repo
    apply_to_original: bool
    applied_to_original: bool
    applied_path: str | None
    patch_checkpoint_id: str | None
    patched_sha256: str | None
    git_commit_hash: str | None
    git_branch: str | None
    
    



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
        # Validate Gemini-generated regression tests.
    generated_tests = proposal.get("generated_tests", [])

    if not isinstance(generated_tests, list):
        return {
            "status": "failed",
            "error": "Generated tests must be a list.",
        }

    for test in generated_tests:
        if not isinstance(test, dict):
            return {
                "status": "failed",
                "error": "Invalid generated test structure.",
            }

        test_path = test.get("file_path", "")
        test_content = test.get("content", "")

        if (
            not test_path
            or not test_content
            or not test_content.strip()
        ):
            return {
                "status": "failed",
                "error": "Generated test path or content is empty.",
            }

    # if not generated_tests and not state.get("offline", False):
    #     return {
    #         "status": "failed",
    #         "error": (
    #             "Gemini did not generate a regression test "
    #             "for the proposed fix."
    #         ),
    #     }
    
    return {
        "status": "proposal_validated",
        "error": None,
    }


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

    # Prepare regression test previews for human approval.
    generated_test_diffs = []

    for generated_test in proposal.get("generated_tests", []):
        test_path = generated_test["file_path"]
        test_content = generated_test["content"]

        test_diff = create_diff(
            test_path,
            "",
            test_content,
        )

        generated_test_diffs.append({
            "file_path": test_path,
            "explanation": generated_test.get("explanation", ""),
            "diff": test_diff,
        })

    # Pause the graph and expose the patch for human review.
    # decision = interrupt({
    #     "type": "patch_approval",
    #     "issue": state["issue"],
    #     "file_path": file_path,
    #     "explanation": proposal.get("explanation", ""),
    #     "diff": diff,
    #     "message": "Approve this patch before Docker verification.",
    # })
        decision = interrupt({
        "type": "patch_approval",
        "issue": state["issue"],
        "file_path": file_path,
        "explanation": proposal.get("explanation", ""),
        "diff": diff,
        "generated_tests": generated_test_diffs,
        "message": (
            "Review the source fix and generated regression tests "
            "before Docker verification."
        ),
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


def execute_and_test(state: AgentState) -> dict:
    """Verify a proposed fix and optionally apply it to the original repository."""

    workspace = None
    # git_worktree = None
    test_output = ""
    verification_stage = ""
    diff = ""
    generated_test_diffs = []
    generated_test_paths = []
    generated_tests_passed: bool | None = None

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
            expected_original = state.get("original_content")

            current_original = read_python_file(file_path, repo_root)

            if apply_to_original:
                if expected_original is None:
                    return {
                        "tests_passed": False,
                        "test_output": "",
                        "feedback": "",
                        "status": "failed",
                        "error": (
                            "Cannot apply patch safely: original file "
                            "content was not captured before approval."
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

            # apply_patch(
            #     workspace,
            #     file_path,
            #     proposal["proposed_content"],
            # )

            # Create Gemini-generated regression tests in the workspace.
            
            # 1. Create generated regression tests in the disposable workspace.
            generated_test_diffs = []
            generated_test_paths = []

            for generated_test in proposal.get("generated_tests", []):
                test_path = generated_test["file_path"]
                test_content = generated_test["content"]

                created_test = create_generated_test(
                    workspace,
                    test_path,
                    test_content,
                )

                generated_test_paths.append(test_path)

                generated_test_diffs.append(
                    create_diff(
                        test_path,
                        "",
                        created_test.read_text(encoding="utf-8"),
                    )
                )

            # 2. Run generated tests against the original buggy code.
            if generated_test_paths:
                verification_stage = "baseline_regression_test"
                baseline_result = run_tests(
                    workspace,
                    test_paths=generated_test_paths,
                )

                baseline_output = baseline_result["output"]

                # The test must fail because an assertion failed,
                # not because pytest could not collect or execute it.
                if (
                    baseline_result["passed"]
                    or " failed" not in baseline_output.lower()
                ):
                    return {
                        "diff": "",
                        "tests_passed": False,
                        "test_output": baseline_output,
                        "generated_test_diffs": generated_test_diffs,
                        "generated_test_paths": generated_test_paths,
                        "feedback": (
                            "Generated regression tests did not demonstrate "
                            "the original bug. They must fail against the "
                            "original implementation."
                        ),
                        "status": "verification_failed",
                        "verification_stage": verification_stage,
                        "error": None,
                    }

            # 3. Now apply the proposed fix to the disposable workspace.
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

            # 4. Run generated tests again after applying the fix.
            if generated_test_paths:
                verification_stage = "post_fix_regression_test"
                regression_result = run_tests(
                    workspace,
                    test_paths=generated_test_paths,
                )
                generated_tests_passed = regression_result["passed"]

                if not regression_result["passed"]:
                    return {
                        "diff": diff,
                        "tests_passed": False,
                        "test_output": regression_result["output"],
                        "generated_test_diffs": generated_test_diffs,
                        "generated_test_paths": generated_test_paths,
                        "feedback": (
                            "Generated regression tests still fail after "
                            "applying the proposed fix."
                        ),
                        "status": "verification_failed",
                        "verification_stage": verification_stage,
                        "error": None,
                    }

            # 5. Run the complete existing test suite.
            verification_stage = "full_test_suite"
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
                "verification_stage": verification_stage,
                "generated_test_paths": generated_test_paths,
                "generated_tests_passed": generated_tests_passed,
                "error": None,
            }

        # Only apply the patch to the original repository when explicitly
        # authorized and after the disposable workspace passes verification.
        # if apply_to_original and proposal.get("needs_changes", True):
        #     checkpoint = create_patch_checkpoint(
        #         repo_root=repo_root,
        #         relative_path=proposal["file_path"],
        #     )

        #     applied_path = apply_verified_patch(
        #         repo_root=repo_root,
        #         relative_path=proposal["file_path"],
        #         proposed_content=proposal["proposed_content"],
        #         expected_original_content=expected_original,
        #     )

        #     patched_sha256 = _sha256(
        #         Path(applied_path).read_bytes()
        #     )

        #     return {
        #         "diff": diff,
        #         "tests_passed": True,
        #         "test_output": test_output,
        #         "feedback": "",
        #         "status": "verified",
        #         "error": None,
        #         "applied_to_original": True,
        #         "applied_path": str(applied_path),
        #         "patch_checkpoint_id": checkpoint["checkpoint_id"],
        #         "patched_sha256": patched_sha256,
        #     }

        
        if apply_to_original and proposal.get("needs_changes", True):
            file_path = proposal["file_path"]

            # Create a unique branch for this verified fix.
            branch_name = (
                f"codepilot/fix-{Path(file_path).stem}-{uuid4().hex[:8]}"
            )

            create_agent_branch(
                repo_root=repo_root,
                branch_name=branch_name,
            )

            # Save the original file before applying the patch.
            checkpoint = create_patch_checkpoint(
                repo_root=repo_root,
                relative_path=file_path,
            )

            applied_path = apply_verified_patch(
                repo_root=repo_root,
                relative_path=file_path,
                proposed_content=proposal["proposed_content"],
                expected_original_content=expected_original,
            )

            patched_sha256 = _sha256(
                Path(applied_path).read_bytes()
            )

            try:
                # Commit only the verified file.
                commit_hash = commit_verified_patch(
                    repo_root=repo_root,
                    relative_path=file_path,
                    message=f"CodePilot: fix {file_path}",
                )

            except Exception as commit_error:
                # Restore the original file if committing fails.
                try:
                    rollback_patch(
                        repo_root=repo_root,
                        checkpoint_id=checkpoint["checkpoint_id"],
                        expected_current_sha256=patched_sha256,
                    )
                except Exception as rollback_error:
                    raise RuntimeError(
                        f"Git commit failed: {commit_error}. "
                        f"Automatic rollback also failed: {rollback_error}"
                    ) from commit_error

                raise RuntimeError(
                    f"Git commit failed. Original file was restored: "
                    f"{commit_error}"
                ) from commit_error

            return {
                "diff": diff,
                "tests_passed": True,
                "test_output": test_output,
                "feedback": "",
                "status": "verified",
                "verification_stage": verification_stage,
                "generated_test_paths": generated_test_paths,
                "generated_tests_passed": generated_tests_passed,
                "error": None,
                "applied_to_original": True,
                "applied_path": str(applied_path),
                "patch_checkpoint_id": checkpoint["checkpoint_id"],
                "patched_sha256": patched_sha256,
                "git_commit_hash": commit_hash,
                "git_branch": branch_name,
            }

        # # Tests passed, but no changes to the original repository were requested.
        return {
            "diff": diff,
            "tests_passed": True,
            "test_output": test_output,
            "feedback": "",
            "status": "verified",
            "verification_stage": verification_stage,
            "generated_test_paths": generated_test_paths,
            "generated_tests_passed": generated_tests_passed,
            "error": None,
            "applied_to_original": False,
        }
        

    except Exception as exc:
        return {
            "diff": diff,
            "tests_passed": False,
            "test_output": test_output,
            "feedback": f"Verification could not complete: {exc}",
            "status": "failed",
            "verification_stage": verification_stage,
            "generated_test_diffs": generated_test_diffs,
            "generated_test_paths": generated_test_paths,
            "error": str(exc),
            "generated_tests_passed": generated_tests_passed,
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

# agent_graph = builder.compile(checkpointer=InMemorySaver())
# --------------------------------------------------
# Persistent LangGraph SQLite Checkpointer
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CHECKPOINT_DIR = PROJECT_ROOT / "data"
CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)

CHECKPOINT_DB_PATH = CHECKPOINT_DIR / "langgraph_checkpoints.db"

# Keep the SQLite connection open for the application's lifetime.
CHECKPOINT_CONNECTION = sqlite3.connect(
    str(CHECKPOINT_DB_PATH),
    check_same_thread=False,
)

# Initialize LangGraph checkpoint tables.
checkpointer = SqliteSaver(CHECKPOINT_CONNECTION)
checkpointer.setup()

# Compile the agent with persistent checkpoints.
agent_graph = builder.compile(checkpointer=checkpointer)