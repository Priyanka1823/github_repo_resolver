
import requests

API_BASE_URL = "http://127.0.0.1:8000"


def create_task(
    issue: str,
    repository_id: str | None = None,
    branch: str | None = None,
):
    response = requests.post(
        f"{API_BASE_URL}/tasks",
        json={
            "issue": issue,
            "repository_id": repository_id,
            "branch": branch,
        },
        timeout=300,
    )
    response.raise_for_status()
    return response.json()


def get_task(task_id: str):
    response = requests.get(
        f"{API_BASE_URL}/tasks/{task_id}",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()

def get_tasks(status: str | None = None):
    params = {}

    if status:
        params["status"] = status

    response = requests.get(
        f"{API_BASE_URL}/tasks",
        params=params,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()

def submit_approval(task_id: str, decision: str):
    response = requests.post(
        f"{API_BASE_URL}/tasks/{task_id}/approval",
        json={"decision": decision},
        timeout=300,
    )
    response.raise_for_status()
    return response.json()


def get_git_history():
    response = requests.get(
        f"{API_BASE_URL}/git/history",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()

def get_repository_git_history(repository_id: str):
    response = requests.get(
        f"{API_BASE_URL}/repositories/{repository_id}/git/history",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def create_repository_branch(repository_id: str, branch_name: str):
    response = requests.post(
        f"{API_BASE_URL}/repositories/{repository_id}/branches",
        json={"branch_name": branch_name},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def switch_repository_branch(repository_id: str, branch: str):
    response = requests.post(
        f"{API_BASE_URL}/repositories/{repository_id}/branches/switch",
        json={"branch": branch},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()

def connect_repository(url: str, branch: str | None = None):
    response = requests.post(
        f"{API_BASE_URL}/repositories",
        json={
            "url": url,
            "branch": branch or None,
        },
        timeout=300,
    )
    response.raise_for_status()
    return response.json()


def get_repositories():
    response = requests.get(
        f"{API_BASE_URL}/repositories",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def get_repository(repository_id: str):
    response = requests.get(
        f"{API_BASE_URL}/repositories/{repository_id}",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def get_repository_structure(repository_id: str):
    response = requests.get(
        f"{API_BASE_URL}/repositories/{repository_id}/structure",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def get_repository_branches(repository_id: str):
    response = requests.get(
        f"{API_BASE_URL}/repositories/{repository_id}/branches",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def get_repository_file_content(repository_id: str, file_path: str):
    response = requests.get(
        f"{API_BASE_URL}/repositories/{repository_id}/file",
        params={"path": file_path},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def rollback_task(task_id: str):
    response = requests.post(
        f"{API_BASE_URL}/tasks/{task_id}/rollback",
        json={"confirmation": "rollback"},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def get_repository_commit_details(
    repository_id: str,
    commit_hash: str,
):
    response = requests.get(
        f"{API_BASE_URL}/repositories/{repository_id}/git/commits/{commit_hash}",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


# def push_repository_branch(repository_id: str):
#     response = requests.post(
#         f"{API_BASE_URL}/repositories/{repository_id}/git/push",
#         timeout=60,
#     )
#     response.raise_for_status()
#     return response.json()


def push_repository_branch(repository_id: str):
    response = requests.post(
        f"{API_BASE_URL}/repositories/{repository_id}/git/push",
        timeout=120,
    )

    if not response.ok:
        try:
            error_data = response.json()
            error_message = error_data.get("detail", response.text)
        except ValueError:
            error_message = response.text

        raise Exception(f"GitHub push failed: {error_message}")

    return response.json()

# def push_repository_branch(repository_id: str):
#     response = requests.post(
#         f"{API_BASE_URL}/repositories/{repository_id}/git/push",
#         timeout=60,
#     )

#     if not response.ok:
#         try:
#             error_data = response.json()
#             error_message = error_data.get("detail", response.text)
#         except ValueError:
#             error_message = response.text

#         raise Exception(f"Push failed: {error_message}")

#     return response.json()


#added

def get_repository_rollback_tasks(repository_id: str):
    response = requests.get(
        f"{API_BASE_URL}/repositories/{repository_id}/git/rollback-tasks",
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def push_rollback_commit(task_id: str):
    response = requests.post(
        f"{API_BASE_URL}/tasks/{task_id}/rollback/push",
        timeout=60,
    )
    response.raise_for_status()
    return response.json()
