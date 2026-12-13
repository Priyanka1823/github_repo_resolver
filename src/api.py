import os
from pathlib import Path
from typing import Literal
from uuid import uuid4
import subprocess
from fastapi import FastAPI, HTTPException
from langgraph.types import Command
from pydantic import BaseModel, Field

from src.graph import agent_graph
from src.git_tools import (
    rollback_patch,
    GitOperationError,
    is_file_staged,
    get_git_repository_info,
    push_current_branch,
    get_current_branch,
    get_git_commit_details,
)

from src.repository_manager import (
    connect_repository,
    list_repositories,
    get_repository,
    get_repository_structure,
    RepositoryError,
    get_repository_branches,
    switch_repository_branch,
    create_repository_branch,  
    get_repository_file_content,
)

from src.schemas import RepositoryConnectRequest
from src.task_store import (
    initialize_database,
    save_task,
    get_task as db_get_task,
    get_task_context,
    list_tasks as db_list_tasks,
    update_task,
)
app = FastAPI(
    title="Autonomous Software Engineering Agent",
    version="0.2.0",
)

@app.on_event("startup")
def startup_event():
    initialize_database()

# Configure CODEPILOT_REPO_ROOT before starting the server if needed.
REPO_ROOT = Path(
    os.getenv("CODEPILOT_REPO_ROOT", "sample_repo_buggy")
).resolve()

# Prototype-only in-memory task registry.
# Tasks and checkpoints will not survive a server restart.
# TASKS: dict[str, dict] = {}
# TASK_CONTEXT: dict[str, dict] = {}


# class TaskRequest(BaseModel):
#     issue: str = Field(min_length=10, max_length=3000)

class TaskRequest(BaseModel):
    issue: str = Field(min_length=10, max_length=3000)
    repository_id: str | None = None
    branch: str | None = None


class ApprovalRequest(BaseModel):
    decision: Literal["approve", "reject"]

class RollbackRequest(BaseModel):
    confirmation: Literal["rollback"]


def extract_interrupt(result: dict) -> dict | None:
    """Return the pending approval payload, if the graph is interrupted."""
    interrupts = result.get("__interrupt__", [])

    if not interrupts:
        return None

    interrupt_item = interrupts[0]
    value = getattr(interrupt_item, "value", interrupt_item)

    return value if isinstance(value, dict) else {"details": str(value)}

def summarize_result(
    task_id: str,
    result: dict,
) -> dict:
    """Create a JSON-friendly task response."""

    approval = extract_interrupt(result)

    if approval is not None:
        response = {
            "task_id": task_id,
            "status": "awaiting_approval",
            "approval": approval,
            "attempts": result.get("attempts", 0),
        }

        # Preserve diagnostics from the previous verification attempt.
        if result.get("verification_stage"):
            response["previous_verification"] = {
                "stage": result.get("verification_stage"),
                "status": result.get("status"),
                "tests_passed": result.get("tests_passed"),
                "test_output": result.get("test_output", ""),
                "feedback": result.get("feedback", ""),
            }

        return response

    return {
        "task_id": task_id,
        "status": result.get("status", "unknown"),
        "attempts": result.get("attempts", 0),
        "proposal": result.get("proposal"),
        "error": result.get("error"),
        "tests_passed": result.get("tests_passed"),
        "test_output": result.get("test_output", ""),
        "verification_stage": result.get("verification_stage"),
        "feedback": result.get("feedback", ""),
        "generated_test_paths": result.get(
            "generated_test_paths", []
        ),
        "generated_tests_passed": result.get(
            "generated_tests_passed"
        ),
        "applied_to_original": result.get(
            "applied_to_original", False
        ),
        "applied_path": result.get("applied_path"),
        "patch_checkpoint_id": result.get(
            "patch_checkpoint_id"
        ),
        "patched_sha256": result.get("patched_sha256"),
        "git_branch": result.get("git_branch"),
        "git_commit_hash": result.get("git_commit_hash"),
        "rollback_completed": False,
    }

@app.get("/health")
def health():
    return {"status": "ok"}

# @app.get("/tasks")
# def list_tasks(status: str | None = None):
#     """List all tasks, optionally filtered by status."""

#     tasks = list(TASKS.values())

#     if status:
#         tasks = [
#             task for task in tasks
#             if task.get("status") == status
#         ]

#     return tasks

@app.get("/tasks")
def get_tasks(status: str | None = None):
    return db_list_tasks(status)


@app.post("/tasks", status_code=202)
def create_task(request: TaskRequest):
    """Start a task using the selected repository and branch."""

    selected_repo_root = REPO_ROOT
    selected_repository_id = None
    selected_branch = None

    if request.repository_id:
        repository = get_repository(request.repository_id)

        if repository is None:
            raise HTTPException(
                status_code=404,
                detail="Connected repository not found.",
            )

        if repository.get("status") != "connected":
            raise HTTPException(
                status_code=400,
                detail="Repository is not connected.",
            )

        selected_repo_root = Path(repository["local_path"]).resolve()
        selected_repository_id = request.repository_id

        if not selected_repo_root.is_dir():
            raise HTTPException(
                status_code=400,
                detail="Repository directory does not exist.",
            )

        try:
            # if request.branch:
            #     switch_repository_branch(
            #         request.repository_id,
            #         request.branch,
            #     )

            # selected_branch = request.branch or repository.get("branch")
            if request.branch:
                switch_repository_branch(
                    request.repository_id,
                    request.branch,
                )

            selected_branch = subprocess.run(
                ["git", "-C", str(selected_repo_root), "branch", "--show-current"],
                capture_output=True,
                text=True,
                timeout=20,
                check=True,
            ).stdout.strip()

        except RepositoryError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            ) from exc

    elif not REPO_ROOT.is_dir():
        raise HTTPException(
            status_code=500,
            detail="Configured repository directory does not exist.",
        )

    task_id = str(uuid4())

    config = {
        "configurable": {
            "thread_id": task_id,
        }
    }

    initial_state = {
        "issue": request.issue,
        "repo_root": str(selected_repo_root),
        "offline": False,
        "require_approval": True,
        "approval_decision": None,
        "proposal": None,
        "error": None,
        "attempts": 0,
        "max_attempts": 2,
        "feedback": "",
        "test_output": "",
        "tests_passed": None,
        "diff": "",
        "status": "started",
        "original_content": None,
        "apply_to_original": True,
        "applied_to_original": False,
        "applied_path": None,
        "patch_checkpoint_id": None,
        "patched_sha256": None,
        "git_branch": None,
        "git_commit_hash": None,
    }

    try:
        result = agent_graph.invoke(
            initial_state,
            config=config,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Agent execution failed.",
        ) from exc

    response = summarize_result(task_id, result)

    response["repository_id"] = selected_repository_id
    response["selected_branch"] = selected_branch

    # TASKS[task_id] = response

    # TASK_CONTEXT[task_id] = {
    #     "repo_root": str(selected_repo_root),
    #     "repository_id": selected_repository_id,
    #     "branch": selected_branch,
    # }
    task_context = {
    "repo_root": str(selected_repo_root),
    "repository_id": selected_repository_id,
    "branch": selected_branch,
}

    save_task(response, task_context)

    return response

# @app.get("/tasks/{task_id}")
# def get_task(task_id: str):
#     """Retrieve the latest in-memory task status."""
#     task = TASKS.get(task_id)

#     if task is None:
#         raise HTTPException(
#             status_code=404,
#             detail="Task not found.",
#         )

#     return task

@app.get("/tasks/{task_id}")
def get_task(task_id: str):
    task = db_get_task(task_id)

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    return task


@app.post("/tasks/{task_id}/approval")
def submit_approval(
    task_id: str,
    request: ApprovalRequest,
):
    """Resume a paused graph with an explicit approval decision."""
    # task = TASKS.get(task_id)
    task = db_get_task(task_id)

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found.",
        )

    if task.get("status") != "awaiting_approval":
        raise HTTPException(
            status_code=409,
            detail="This task is not awaiting approval.",
        )

    config = {
        "configurable": {
            "thread_id": task_id,
        }
    }

    try:
        result = agent_graph.invoke(
            Command(resume=request.decision),
            config=config,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Could not resume the agent workflow.",
        ) from exc

    response = summarize_result(task_id, result)
    # TASKS[task_id] = response
    update_task(response)

    return response


@app.post("/tasks/{task_id}/rollback")
def rollback_task(task_id: str, request: RollbackRequest):
    """Safely restore the original file from its verified checkpoint."""

    # task = TASKS.get(task_id)
    task = db_get_task(task_id)

    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")

    if task.get("status") != "verified":
        raise HTTPException(
            status_code=409,
            detail="Only successfully verified tasks can be rolled back.",
        )

    checkpoint_id = task.get("patch_checkpoint_id")
    patched_sha256 = task.get("patched_sha256")

    if not checkpoint_id or not patched_sha256:
        raise HTTPException(
            status_code=409,
            detail="Rollback checkpoint information is missing.",
        )

    if task.get("rollback_completed"):
        raise HTTPException(
            status_code=409,
            detail="This task has already been rolled back.",
        )

    # try:
    #     if is_file_staged(REPO_ROOT, task["proposal"]["file_path"]):
    #         raise HTTPException(
    #             status_code=409,
    #             detail="Rollback refused: the file has staged Git changes.",
    #         )
    #     restored_path = rollback_patch(
    #         repo_root=REPO_ROOT,
    #         checkpoint_id=checkpoint_id,
    #         expected_current_sha256=patched_sha256,
    #         expected_commit_hash=task["git_commit_hash"],
    #         expected_branch=task["git_branch"],
    #     )
    
    # task_context = TASK_CONTEXT.get(task_id)
    task_context = get_task_context(task_id)

    if task_context is None:
        raise HTTPException(
            status_code=409,
            detail="Task repository information is missing.",
        )

    task_repo_root = Path(task_context["repo_root"])

    try:
        if is_file_staged(
            task_repo_root,
            task["proposal"]["file_path"],
        ):
            raise HTTPException(
                status_code=409,
                detail="Rollback refused: the file has staged Git changes.",
            )

        restored_path = rollback_patch(
            repo_root=task_repo_root,
            checkpoint_id=checkpoint_id,
            expected_current_sha256=patched_sha256,
            expected_commit_hash=task["git_commit_hash"],
            expected_branch=task["git_branch"],
        )

        # add for pushd rollback
        rollback_commit_result = subprocess.run(
            ["git", "-C", str(task_repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )

        rollback_commit_hash = rollback_commit_result.stdout.strip()
        # yhi tk hai
    except GitOperationError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    task["rollback_completed"] = True
    task["rollback_path"] = str(restored_path)
    task["rollback_commit_hash"] = rollback_commit_hash    #added
    task["rollback_pushed"] = False     #added
    task["status"] = "rolled_back"

    update_task(task)
    return {
        "task_id": task_id,
        "status": "rolled_back",
        "restored_path": str(restored_path),
        "git_branch": task.get("git_branch"),
        "git_commit_hash": task.get("git_commit_hash"),
        "message": (
            "Original file restored successfully. "
            "The Git commit remains in history."
        ),
    }


# @app.post("/tasks/{task_id}/rollback/push")
# def push_rollback_commit(task_id: str):
#     """Push the rollback commit to GitHub safely."""

#     task = db_get_task(task_id)

#     if task is None:
#         raise HTTPException(
#             status_code=404,
#             detail="Task not found.",
#         )

#     if task.get("status") != "rolled_back":
#         raise HTTPException(
#             status_code=409,
#             detail="Task must be rolled back before pushing.",
#         )

#     if not task.get("rollback_completed"):
#         raise HTTPException(
#             status_code=409,
#             detail="Rollback has not been completed.",
#         )

#     if task.get("rollback_pushed"):
#         raise HTTPException(
#             status_code=409,
#             detail="Rollback commit has already been pushed.",
#         )

#     rollback_commit_hash = task.get("rollback_commit_hash")

#     if not rollback_commit_hash:
#         raise HTTPException(
#             status_code=409,
#             detail="Rollback commit hash is missing.",
#         )

#     task_context = get_task_context(task_id)

#     if task_context is None:
#         raise HTTPException(
#             status_code=409,
#             detail="Task repository information is missing.",
#         )

#     task_repo_root = Path(task_context["repo_root"]).resolve()

#     try:
#         current_branch = get_current_branch(task_repo_root)

#         if current_branch != task.get("git_branch"):
#             raise GitOperationError(
#                 "Push refused: current branch does not match "
#                 "the rollback branch."
#             )

#         current_commit = subprocess.run(
#             [
#                 "git", "-C", str(task_repo_root),
#                 "rev-parse", "HEAD",
#             ],
#             capture_output=True,
#             text=True,
#             check=True,
#         ).stdout.strip()

#         # if current_commit != rollback_commit_hash:
#         #     raise GitOperationError(
#         #         "Push refused: HEAD is not the expected rollback "
#         #         "commit. Another commit may have been created."
#         #     )
#         rollback_commit_check = subprocess.run(
#             [
#                 "git",
#                 "-C",
#                 str(task_repo_root),
#                 "merge-base",
#                 "--is-ancestor",
#                 rollback_commit_hash,
#                 current_commit,
#             ],
#             capture_output=True,
#             text=True,
#         )

#         if rollback_commit_check.returncode != 0:
#             raise GitOperationError(
#                 "Push refused: rollback commit is not part of the current branch history."
#             )

#         result = push_current_branch(task_repo_root)

#         task["rollback_pushed"] = True
#         update_task(task)

#         return {
#             "task_id": task_id,
#             "success": True,
#             "rollback_commit_hash": rollback_commit_hash,
#             "branch": current_branch,
#             "message": (
#                 "Rollback commit successfully pushed to GitHub."
#             ),
#         }

#     except GitOperationError as exc:
#         raise HTTPException(
#             status_code=409,
#             detail=str(exc),
#         ) from exc

#     except subprocess.CalledProcessError as exc:
#         raise HTTPException(
#             status_code=409,
#             detail="Could not verify the current Git commit.",
#         ) from exc


@app.post("/tasks/{task_id}/rollback/push")
def push_rollback_commit(task_id: str):
    """Push the rollback commit to GitHub safely."""

    task = db_get_task(task_id)

    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")

    if task.get("status") != "rolled_back":
        raise HTTPException(
            status_code=409,
            detail="Task must be rolled back before pushing.",
        )

    if not task.get("rollback_completed"):
        raise HTTPException(
            status_code=409,
            detail="Rollback has not been completed.",
        )

    rollback_commit_hash = task.get("rollback_commit_hash")

    if not rollback_commit_hash:
        raise HTTPException(
            status_code=409,
            detail="Rollback commit hash is missing.",
        )

    task_context = get_task_context(task_id)

    if task_context is None:
        raise HTTPException(
            status_code=409,
            detail="Task repository information is missing.",
        )

    task_repo_root = Path(task_context["repo_root"]).resolve()

    try:
        current_branch = get_current_branch(task_repo_root)

        if current_branch != task.get("git_branch"):
            raise GitOperationError(
                "Push refused: current branch does not match "
                "the rollback branch."
            )

        # Verify rollback commit exists in local branch history.
        current_commit = subprocess.run(
            [
                "git", "-C", str(task_repo_root),
                "rev-parse", "HEAD",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

        local_check = subprocess.run(
            [
                "git", "-C", str(task_repo_root),
                "merge-base", "--is-ancestor",
                rollback_commit_hash,
                current_commit,
            ],
            capture_output=True,
            text=True,
        )

        if local_check.returncode != 0:
            raise GitOperationError(
                "Push refused: rollback commit is not part "
                "of the current branch history."
            )

        # Check whether the branch already exists on GitHub.
        remote_check = subprocess.run(
            [
                "git", "-C", str(task_repo_root),
                "ls-remote", "--heads", "origin",
                f"refs/heads/{current_branch}",
            ],
            capture_output=True,
            text=True,
        )

        if remote_check.returncode != 0:
            raise GitOperationError(
                "Could not check the GitHub branch. "
                "Please check your network and remote configuration."
            )

        # If the remote branch exists, fetch its latest state.
        if remote_check.stdout.strip():
            fetch_result = subprocess.run(
                [
                    "git", "-C", str(task_repo_root),
                    "fetch", "origin",
                    f"+refs/heads/{current_branch}:"
                    f"refs/remotes/origin/{current_branch}",
                ],
                capture_output=True,
                text=True,
            )

            if fetch_result.returncode != 0:
                raise GitOperationError(
                    "Could not fetch the latest GitHub branch: "
                    + fetch_result.stderr.strip()
                )

            # Check whether rollback commit is already on GitHub.
            remote_commit_check = subprocess.run(
                [
                    "git", "-C", str(task_repo_root),
                    "merge-base", "--is-ancestor",
                    rollback_commit_hash,
                    f"refs/remotes/origin/{current_branch}",
                ],
                capture_output=True,
                text=True,
            )

            if remote_commit_check.returncode == 0:
                task["rollback_pushed"] = True
                update_task(task)

                return {
                    "task_id": task_id,
                    "success": True,
                    "rollback_commit_hash": rollback_commit_hash,
                    "branch": current_branch,
                    "message": (
                        "Rollback commit was already pushed to GitHub. "
                        "CodePilot has updated its status."
                    ),
                }

            if remote_commit_check.returncode != 1:
                raise GitOperationError(
                    "Could not verify whether the rollback commit "
                    "exists on GitHub."
                )

        # Remote does not contain rollback commit. Push safely.
        push_current_branch(task_repo_root)

        task["rollback_pushed"] = True
        update_task(task)

        return {
            "task_id": task_id,
            "success": True,
            "rollback_commit_hash": rollback_commit_hash,
            "branch": current_branch,
            "message": "Rollback commit successfully pushed to GitHub.",
        }

    except GitOperationError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            status_code=409,
            detail="Could not verify the current Git commit.",
        ) from exc


@app.get("/git/history")
def git_history():
    """Return Git branches, commit history, and repository status."""

    if not REPO_ROOT.is_dir():
        raise HTTPException(
            status_code=500,
            detail="Repository directory does not exist.",
        )

    try:
        return get_git_repository_info(REPO_ROOT)

    except GitOperationError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

@app.get("/repositories/{repository_id}/git/history")
def connected_repository_git_history(repository_id: str):
    """Return Git history for a connected repository."""

    repository = get_repository(repository_id)

    if repository is None:
        raise HTTPException(
            status_code=404,
            detail="Connected repository not found.",
        )

    repo_path = Path(repository["local_path"]).resolve()

    if not repo_path.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Repository directory does not exist.",
        )

    try:
        return get_git_repository_info(repo_path)

    except GitOperationError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc
    
@app.post("/repositories", status_code=201)
def create_repository_connection(
    request: RepositoryConnectRequest,
):
    """Connect a public GitHub repository."""

    try:
        return connect_repository(
            repository_url=request.url,
            branch=request.branch,
        )

    except RepositoryError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@app.get("/repositories")
def get_connected_repositories():
    """List all connected repositories."""

    try:
        return list_repositories()

    except RepositoryError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc


@app.get("/repositories/{repository_id}")
def get_connected_repository(repository_id: str):
    """Get details of one connected repository."""

    try:
        repository = get_repository(repository_id)

    except RepositoryError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    if repository is None:
        raise HTTPException(
            status_code=404,
            detail="Connected repository not found.",
        )

    return repository


@app.get("/repositories/{repository_id}/structure")
def repository_structure(repository_id: str):
    """Explore files and folders inside a connected repository."""

    try:
        return get_repository_structure(repository_id)

    except RepositoryError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


class BranchSwitchRequest(BaseModel):
    branch: str = Field(min_length=1, max_length=200)

class BranchCreateRequest(BaseModel):
    branch_name: str = Field(min_length=1, max_length=200)


@app.get("/repositories/{repository_id}/branches")
def repository_branches(repository_id: str):
    try:
        return get_repository_branches(repository_id)

    except RepositoryError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@app.post("/repositories/{repository_id}/branches/switch")
def change_repository_branch(
    repository_id: str,
    request: BranchSwitchRequest,
):
    try:
        return switch_repository_branch(
            repository_id,
            request.branch,
        )

    except RepositoryError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

@app.post("/repositories/{repository_id}/branches", status_code=201)
def create_branch(
    repository_id: str,
    request: BranchCreateRequest,
):
    try:
        return create_repository_branch(
            repository_id,
            request.branch_name,
        )

    except RepositoryError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc 
    
@app.get("/repositories/{repository_id}/file")
def repository_file_content(
    repository_id: str,
    path: str,
):
    """Return the contents of a file in a connected repository."""

    try:
        return get_repository_file_content(
            repository_id,
            path,
        )

    except RepositoryError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# @app.post("/repositories/{repository_id}/git/push")
# def push_connected_repository(repository_id: str):
#     """Push the current local branch to the connected GitHub repository."""

#     repository = get_repository(repository_id)

#     if repository is None:
#         raise HTTPException(
#             status_code=404,
#             detail="Connected repository not found.",
#         )

#     if repository.get("status") != "connected":
#         raise HTTPException(
#             status_code=400,
#             detail="Repository is not connected.",
#         )

#     repo_path = Path(repository["local_path"]).resolve()

#     if not repo_path.is_dir():
#         raise HTTPException(
#             status_code=404,
#             detail="Repository directory does not exist.",
#         )

#     try:
#         return push_current_branch(repo_path)

#     except GitOperationError as exc:
#         raise HTTPException(
#             status_code=400,
#             detail=str(exc),
#         ) from exc


# @app.get("/repositories/{repository_id}/git/commits/{commit_hash}")
# def connected_repository_commit_details(
#     repository_id: str,
#     commit_hash: str,
# ):
#     """Return detailed information about a specific commit."""

#     repository = get_repository(repository_id)

#     if repository is None:
#         raise HTTPException(
#             status_code=404,
#             detail="Connected repository not found.",
#         )

#     repo_path = Path(repository["local_path"]).resolve()

#     if not repo_path.is_dir():
#         raise HTTPException(
#             status_code=404,
#             detail="Repository directory does not exist.",
#         )

#     try:
#         return get_git_commit_details(
#             repo_path,
#             commit_hash,
#         )

#     except GitOperationError as exc:
#         raise HTTPException(
#             status_code=400,
#             detail=str(exc),
#         ) from exc

##added for rollback
@app.post("/repositories/{repository_id}/git/push")
def push_connected_repository(repository_id: str):
    """Push the current branch and mark its CodePilot tasks as pushed."""

    repository = get_repository(repository_id)

    if repository is None:
        raise HTTPException(
            status_code=404,
            detail="Connected repository not found.",
        )

    if repository.get("status") != "connected":
        raise HTTPException(
            status_code=400,
            detail="Repository is not connected.",
        )

    repo_path = Path(repository["local_path"]).resolve()

    if not repo_path.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Repository directory does not exist.",
        )

    try:
        # Push the current branch first.
        push_result = push_current_branch(repo_path)

        current_branch = subprocess.run(
            ["git", "-C", str(repo_path), "branch", "--show-current"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

        current_head = subprocess.run(
            ["git", "-C", str(repo_path), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

        marked_tasks = 0

        # Find tasks belonging to this repository and branch.
        for task in db_list_tasks():
            task_context = get_task_context(task["task_id"])

            if not task_context:
                continue

            task_repo = Path(task_context["repo_root"]).resolve()

            if task_repo != repo_path:
                continue

            if task.get("git_branch") != current_branch:
                continue

            commit_hash = task.get("git_commit_hash")

            if not commit_hash:
                continue

            # Check whether the task commit is included in the pushed HEAD.
            check_commit = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo_path),
                    "merge-base",
                    "--is-ancestor",
                    commit_hash,
                    current_head,
                ],
                capture_output=True,
                text=True,
            )

            if check_commit.returncode == 0:
                task["original_commit_pushed"] = True
                update_task(task)
                marked_tasks += 1

        push_result["marked_tasks"] = marked_tasks

        return push_result

    except GitOperationError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Git operation failed: {exc}",
        ) from exc



@app.get("/repositories/{repository_id}/git/rollback-tasks")
def get_repository_rollback_tasks(repository_id: str):
    """Get CodePilot tasks eligible for rollback in this repository."""

    repository = get_repository(repository_id)

    if repository is None:
        raise HTTPException(
            status_code=404,
            detail="Connected repository not found.",
        )

    repo_path = Path(repository["local_path"]).resolve()

    if not repo_path.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Repository directory does not exist.",
        )

    rollback_tasks = []

    for task in db_list_tasks():
        task_context = get_task_context(task["task_id"])

        if not task_context:
            continue

        task_repo = Path(task_context["repo_root"]).resolve()

        if task_repo != repo_path:
            continue

        if not task.get("original_commit_pushed"):
            continue

        if task.get("status") == "verified" and not task.get("rollback_completed"):
            rollback_tasks.append(task)

        elif (
            task.get("status") == "rolled_back"
            and task.get("rollback_completed")
            and not task.get("rollback_pushed")
        ):
            rollback_tasks.append(task)

    return rollback_tasks
