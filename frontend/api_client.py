
import requests

API_BASE_URL = "http://127.0.0.1:8000"


# def create_task(issue: str):
#     response = requests.post(
#         f"{API_BASE_URL}/tasks",
#         json={"issue": issue},
#         timeout=300,
#     )
#     response.raise_for_status()
#     return response.json()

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

