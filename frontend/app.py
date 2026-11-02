
import streamlit as st


def render_repository_tree(entries, repository_id):
    """Render repository files as an expandable folder tree."""

    tree = {}

    for entry in entries:
        path = entry.get("path", "").replace("\\", "/").strip("/")

        if not path:
            continue

        parts = path.split("/")
        current = tree

        for part in parts[:-1]:
            current = current.setdefault(part, {})

        current.setdefault("__files__", []).append({
            "name": parts[-1],
            "path": path,
        })

    def render_node(node, level="root"):
        for folder_name, folder_contents in sorted(node.items()):
            if folder_name == "__files__":
                continue

            with st.expander(f"📁 {folder_name}", expanded=False):
                render_node(folder_contents, f"{level}_{folder_name}")

        for file in sorted(node.get("__files__", []), key=lambda item: item["name"].lower()):
            if st.button(
                f"📄 {file['name']}",
                key=f"file_{repository_id}_{file['path']}",
                use_container_width=False,
            ):
                st.session_state["selected_repository_id"] = repository_id
                st.session_state["selected_file_path"] = file["path"]
                st.switch_page("pages/7_Code_Viewer.py")

    render_node(tree)

st.set_page_config(
    page_title="CodePilot",
    page_icon="🤖",
    layout="wide",
)

with st.sidebar:
    st.title("🤖 CodePilot")
    st.caption("Autonomous Software Engineering Agent")
    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Create Task",
            "Approval Center",
            "Verification",
            "Git History",
            "Connect Repository",
        ],
    )

    st.divider()
    st.caption("Powered by Gemini + LangGraph")


if page == "Dashboard":
    from api_client import get_tasks, get_git_history

    st.title("CodePilot Dashboard")
    st.write("Welcome back! Monitor your autonomous software engineering agent.")

    st.divider()

    if st.button("🔄 Refresh Dashboard"):
        st.rerun()

    try:
        tasks = get_tasks()

        total_tasks = len(tasks)
        verified = sum(t.get("status") == "verified" for t in tasks)
        pending = sum(t.get("status") == "awaiting_approval" for t in tasks)
        failed = sum(t.get("status") == "failed" for t in tasks)
        rolled_back = sum(t.get("status") == "rolled_back" for t in tasks)

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Tasks", total_tasks)
        col2.metric("Verified", verified)
        col3.metric("Awaiting Approval", pending)
        col4.metric("Failed", failed)

        st.divider()

        left, right = st.columns([2, 1])

        with left:
            st.subheader("Recent Activity")

            if not tasks:
                st.info("No tasks yet. Create your first task!")

            else:
                for task in reversed(tasks[-5:]):
                    status = task.get("status", "unknown")
                    task_id = task.get("task_id", "Unknown")
                    issue = (
                        task.get("approval", {}).get("issue")
                        or task.get("proposal", {}).get("file_path")
                        or "Software engineering task"
                    )

                    with st.container(border=True):
                        st.write(f"**{issue}**")
                        st.caption(f"Task ID: {task_id}")

                        if status == "verified":
                            st.success("Verified")
                        elif status == "awaiting_approval":
                            st.warning("Awaiting Approval")
                        elif status == "failed":
                            st.error("Failed")
                        elif status == "rolled_back":
                            st.info("Rolled Back")
                        else:
                            st.caption(f"Status: {status}")

        with right:
            st.subheader("Agent Status")

            st.success("Streamlit frontend running")
            st.success("FastAPI backend connected")

            try:
                git_info = get_git_history()

                st.success("Git integration connected")

                st.metric(
                    "Git Branches",
                    len(git_info.get("branches", [])),
                )

                st.metric(
                    "Git Commits",
                    len(git_info.get("commits", [])),
                )

                st.metric("Rolled Back Tasks", rolled_back)

            except Exception:
                st.warning("Git integration unavailable")

    except Exception as exc:
        st.error(f"Could not load dashboard data: {exc}")

# if page == "Dashboard":
#     st.title("CodePilot Dashboard")
#     st.write("Welcome back! Manage your autonomous coding tasks.")

#     col1, col2, col3, col4 = st.columns(4)

#     col1.metric("Total Tasks", "0")
#     col2.metric("Verified", "0")
#     col3.metric("Awaiting Approval", "0")
#     col4.metric("Failed", "0")

#     st.divider()

#     left, right = st.columns([2, 1])

#     with left:
#         st.subheader("Recent Activity")
#         st.info("No tasks yet. Create your first task to get started.")

#     with right:
#         st.subheader("Agent Status")
#         st.success("Frontend is running")
#         st.info("Backend integration pending")

# elif page == "Create Task":
#     from api_client import create_task

#     st.title("Create New Task")
#     st.write("Describe the software issue you want CodePilot to solve.")

#     with st.form("create_task_form"):
#         issue = st.text_area(
#             "Describe the bug or issue",
#             placeholder="Example: Fix create_ticket so every newly created ticket receives a unique, incrementing ID.",
#             height=160,
#         )

#         submitted = st.form_submit_button(
#             "🚀 Start Agent",
#             type="primary",
#             use_container_width=True,
#         )

#     if submitted:
#         if not issue.strip():
#             st.warning("Please enter an issue description.")
#         else:
#             with st.spinner("CodePilot is analyzing your issue..."):
#                 try:
#                     result = create_task(issue.strip())
#                     st.session_state["current_task"] = result
#                 except Exception as exc:
#                     st.error(f"Could not start task: {exc}")

#     if st.session_state.get("current_task"):
#         st.subheader("Latest Task")
#         st.json(st.session_state["current_task"])


elif page == "Create Task":
    from api_client import create_task, submit_approval

    st.title("Create New Task")
    st.write("Describe the software issue you want CodePilot to solve.")

    st.divider()

    with st.form("create_task_form"):
        issue = st.text_area(
            "Describe the bug or issue",
            placeholder="Example: Fix create_ticket so every newly created ticket receives a unique, incrementing ID.",
            height=160,
        )

        submitted = st.form_submit_button(
            "🚀 Start Agent",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        if not issue.strip():
            st.warning("Please enter an issue description.")
        else:
            with st.spinner("CodePilot is analyzing your issue..."):
                try:
                    result = create_task(issue.strip())
                    st.session_state["current_task"] = result
                except Exception as exc:
                    st.error(f"Could not start task: {exc}")

    if st.session_state.get("current_task"):
        task = st.session_state["current_task"]

        st.divider()
        st.subheader("Latest Task")

        st.write("Task ID:", task.get("task_id"))
        st.write("Status:", task.get("status"))

        approval = task.get("approval")

        if approval and task.get("status") == "awaiting_approval":
            st.subheader("Review Proposed Fix")

            st.write("Issue:", approval.get("issue"))
            st.write("File:", approval.get("file_path"))
            st.write("Explanation:", approval.get("explanation"))

            st.markdown("### Source Code Changes")
            st.code(approval.get("diff", ""), language="diff")

            st.markdown("### Generated Regression Tests")

            for test in approval.get("generated_tests", []):
                st.write("File:", test.get("file_path"))
                st.write("Explanation:", test.get("explanation"))
                st.code(test.get("diff", ""), language="diff")

            col1, col2 = st.columns(2)

            with col1:
                if st.button("Approve Patch", type="primary",
                             use_container_width=True):
                    try:
                        result = submit_approval(
                            task["task_id"], "approve"
                        )
                        st.session_state["current_task"] = result
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Approval failed: {exc}")

            with col2:
                if st.button("Reject Patch",
                             use_container_width=True):
                    try:
                        result = submit_approval(
                            task["task_id"], "reject"
                        )
                        st.session_state["current_task"] = result
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Rejection failed: {exc}")

        else:
            st.subheader("Verification Result")

            status = task.get("status", "unknown")

            if status == "verified":
                st.success("Patch successfully verified!")
            elif status == "failed":
                st.error("Agent execution failed.")
            elif status == "rejected":
                st.warning("Patch was rejected.")
            else:
                st.info(f"Current status: {status}")

            st.json(task)


elif page == "Approval Center":
    from api_client import get_tasks, submit_approval

    st.title("Approval Center")
    st.write("Review and manage pending code changes.")

    st.divider()

    if st.button("🔄 Refresh Pending Tasks"):
        st.rerun()

    try:
        pending_tasks = get_tasks(status="awaiting_approval")

        if not pending_tasks:
            st.success("No pending approvals. You're all caught up!")

        else:
            st.subheader(f"Pending Approvals: {len(pending_tasks)}")

            for task in pending_tasks:
                approval = task.get("approval", {})

                with st.expander(
                    approval.get("issue", "Untitled task"),
                    expanded=True,
                ):
                    st.write("Task ID:", task.get("task_id"))
                    st.write("File:", approval.get("file_path"))
                    st.write("Explanation:", approval.get("explanation"))

                    st.markdown("### Source Code Changes")
                    st.code(approval.get("diff", ""), language="diff")

                    st.markdown("### Generated Regression Tests")

                    for test in approval.get("generated_tests", []):
                        st.write("File:", test.get("file_path"))
                        st.write("Explanation:", test.get("explanation"))
                        st.code(test.get("diff", ""), language="diff")

                    col1, col2 = st.columns(2)

                    with col1:
                        if st.button(
                            "Approve Patch",
                            key=f"approve_{task['task_id']}",
                            type="primary",
                            use_container_width=True,
                        ):
                            try:
                                result = submit_approval(
                                    task["task_id"], "approve"
                                )
                                st.success(
                                    f"Task status: {result.get('status')}"
                                )
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Approval failed: {exc}")

                    with col2:
                        if st.button(
                            "Reject Patch",
                            key=f"reject_{task['task_id']}",
                            use_container_width=True,
                        ):
                            try:
                                result = submit_approval(
                                    task["task_id"], "reject"
                                )
                                st.success("Patch rejected.")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Rejection failed: {exc}")

    except Exception as exc:
        st.error(f"Could not load pending approvals: {exc}")



elif page == "Verification":
    from api_client import get_tasks

    st.title("Verification Dashboard")
    st.write("Monitor Docker execution, regression tests, and Git results.")

    st.divider()

    if st.button("🔄 Refresh Verification Results"):
        st.rerun()

    try:
        tasks = get_tasks()

        verified_tasks = [
            task for task in tasks
            if task.get("verification_stage")
            or task.get("status") in ("verified", "failed", "rolled_back")
        ]

        if not verified_tasks:
            st.info("No verification results available yet.")

        else:
            st.subheader(f"Verification Records: {len(verified_tasks)}")

            for task in reversed(verified_tasks):
                status = task.get("status", "unknown")
                task_id = task.get("task_id", "Unknown")

                with st.expander(
                    f"Task: {task_id} | Status: {status}",
                    expanded=True,
                ):
                    st.write("Task ID:", task_id)

                    if status == "verified":
                        st.success("Patch successfully verified!")
                    elif status == "failed":
                        st.error("Verification failed.")
                    elif status == "rolled_back":
                        st.warning("Patch was rolled back.")
                    else:
                        st.info(f"Status: {status}")

                    st.markdown("### Test Results")

                    col1, col2 = st.columns(2)

                    col1.metric(
                        "Full Test Suite",
                        "Passed" if task.get("tests_passed") else "Failed"
                        if task.get("tests_passed") is False else "Pending",
                    )

                    generated_passed = task.get("generated_tests_passed")

                    col2.metric(
                        "Regression Tests",
                        "Passed" if generated_passed is True
                        else "Failed" if generated_passed is False
                        else "Pending",
                    )

                    st.write(
                        "Verification Stage:",
                        task.get("verification_stage") or "Not available",
                    )

                    st.write(
                        "Generated Test Files:",
                        task.get("generated_test_paths", []),
                    )

                    st.markdown("### Docker / Pytest Output")
                    st.code(
                        task.get("test_output") or "No test output available.",
                        language="text",
                    )

                    if task.get("feedback"):
                        st.markdown("### Agent Feedback")
                        st.write(task["feedback"])

                    st.markdown("### Git Information")

                    st.write("Branch:", task.get("git_branch") or "Not available")
                    st.write(
                        "Commit:",
                        task.get("git_commit_hash") or "Not available",
                    )

                    st.write(
                        "Applied Path:",
                        task.get("applied_path") or "Not available",
                    )

    except Exception as exc:
        st.error(f"Could not load verification records: {exc}")



elif page == "Git History":
    from api_client import get_git_history

    st.title("Git History")
    st.write("Explore CodePilot branches and commit activity.")

    st.divider()

    if st.button("🔄 Refresh Git History"):
        st.rerun()

    try:
        history = get_git_history()

        branches = history.get("branches", [])
        commits = history.get("commits", [])

        st.subheader("Repository Overview")

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Branches", len(branches))
        col2.metric("Total Commits", len(commits))
        col3.metric(
            "Working Tree",
            "Clean" if history.get("working_tree_clean") else "Modified",
        )

        st.info(
            f"Current Branch: {history.get('current_branch')}"
        )

        st.divider()

        st.subheader("Branches")

        for branch in branches:
            with st.container(border=True):
                col1, col2 = st.columns([3, 1])

                with col1:
                    st.write(f"**{branch['name']}**")
                    st.caption(
                        f"Latest commit: {branch['commit']}"
                    )
                    st.caption(
                        f"Last activity: {branch['last_commit_date']}"
                    )

                with col2:
                    if branch.get("is_current"):
                        st.success("Current")
                    else:
                        st.caption("Branch")

        st.divider()

        st.subheader("Commit History")

        for commit in commits:
            with st.container(border=True):
                st.write(f"**{commit['message']}**")
                st.caption(
                    f"Commit: {commit['short_hash']}"
                )
                st.write(f"Author: {commit['author']}")
                st.caption(f"Date: {commit['date']}")

                with st.expander("Full commit hash"):
                    st.code(commit["commit_hash"])

    except Exception as exc:
        st.error(f"Could not load Git history: {exc}")


elif page == "Connect Repository":
    from api_client import (
        connect_repository,
        get_repositories,
        get_repository_structure,
        get_repository_branches,
    )

    st.title("Connect GitHub Repository")
    st.write(
        "Connect a public GitHub repository and explore its source code."
    )

    st.divider()

    # -------------------------------
    # Connect a new repository
    # -------------------------------

    st.subheader("Connect a New Repository")

    with st.form("connect_repository_form"):
        repository_url = st.text_input(
            "GitHub Repository URL",
            placeholder="https://github.com/owner/repository",
        )

        branch = st.text_input(
            "Branch (optional)",
            placeholder="Leave empty to use the default branch",
        )

        submitted = st.form_submit_button(
            "Connect Repository",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        if not repository_url.strip():
            st.warning("Please enter a GitHub repository URL.")

        else:
            with st.spinner("Cloning repository into CodePilot..."):
                try:
                    result = connect_repository(
                        repository_url.strip(),
                        branch.strip() or None,
                    )

                    st.success(
                        f"Successfully connected {result['owner']}/{result['name']}!"
                    )

                    st.session_state["selected_repository_id"] = (
                        result["repository_id"]
                    )

                except Exception as exc:
                    st.error(f"Repository connection failed: {exc}")

    st.divider()

    # -------------------------------
    # Connected repositories
    # -------------------------------

    st.subheader("Connected Repositories")

    if st.button("Refresh Repositories"):
        st.rerun()

    try:
        repositories = get_repositories()

        if not repositories:
            st.info("No repositories connected yet.")

        else:
            selected_index = 0

            selected_id = st.session_state.get(
                "selected_repository_id"
            )

            for index, repository in enumerate(repositories):
                if repository["repository_id"] == selected_id:
                    selected_index = index
                    break

            selected_repository = st.selectbox(
                "Select a repository to explore",
                repositories,
                index=selected_index,
                format_func=lambda repo: (
                    f"{repo['owner']}/{repo['name']}"
                ),
            )

            st.session_state["selected_repository_id"] = (
                selected_repository["repository_id"]
            )

            if selected_repository["status"] != "connected":
                st.error("The local repository directory is missing.")

            else:
                st.divider()

                st.subheader(
                    f"{selected_repository['owner']}/"
                    f"{selected_repository['name']}"
                )

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Connection Status",
                    selected_repository["status"].capitalize(),
                )

                col2.metric(
                    "Current Branch",
                    selected_repository["branch"],
                )

                col3.metric(
                    "Languages Detected",
                    len(selected_repository.get("languages", [])),
                )

                st.write(
                    "**GitHub URL:**",
                    selected_repository["url"],
                )

                st.write(
                    "**Local Workspace:**",
                    selected_repository["local_path"],
                )

                languages = selected_repository.get("languages", [])

                st.write(
                    "**Languages:**",
                    ", ".join(languages) if languages else "Not detected",
                )

                st.divider()

                # -------------------------------
                # Repository structure
                # -------------------------------

                st.subheader("Repository Explorer")

                try:
                    structure = get_repository_structure(
                        selected_repository["repository_id"]
                    )

                    st.caption(
                        f"{structure['total_entries']} entries found"
                    )

                    if structure["truncated"]:
                        st.warning(
                            "The directory listing was limited to 500 entries."
                        )
                    
                    files = structure.get("files", [])

                    if files:
                        # 1. Display complete repository structure
                        st.subheader("📁 Complete Repository Structure")

                        render_repository_tree(
                            files,
                            selected_repository["repository_id"],
                        )

                        st.divider()

                        # 2. Keep the existing dropdown file selector
                        st.subheader("📄 Open a File")

                        selected_file = st.selectbox(
                            "Select a file to view",
                            files,
                            format_func=lambda file: file["path"],
                            key="repository_file_selector",
                        )

                        if st.button("📄 Open File"):
                            st.session_state["selected_repository_id"] = (
                                selected_repository["repository_id"]
                            )
                            st.session_state["selected_file_path"] = selected_file["path"]

                            st.switch_page("pages/7_Code_Viewer.py")

                    else:
                        st.info("No files found in this repository.")

                    # files = structure.get("files", [])

                    # if files:
                    #     st.dataframe(
                    #         files,
                    #         use_container_width=True,
                    #         hide_index=True,
                    #         column_config={
                    #             "path": "Path",
                    #             "name": "Name",
                    #             "type": "Type",
                    #         },
                    #     )
                    # else:
                    #     st.info("This repository is empty.")

                except Exception as exc:
                    st.error(f"Could not load repository structure: {exc}")

                st.divider()

                # -------------------------------
                # Branch information
                # -------------------------------

                st.subheader("Branch Information")

                try:
                    branch_info = get_repository_branches(
                        selected_repository["repository_id"]
                    )

                    branch_col1, branch_col2 = st.columns(2)

                    with branch_col1:
                        st.markdown("**Local Branches**")

                        for item in branch_info.get(
                            "local_branches", []
                        ):
                            if item == branch_info["current_branch"]:
                                st.success(f"● {item} (Current)")
                            else:
                                st.write(f"• {item}")

                    with branch_col2:
                        st.markdown("**Remote GitHub Branches**")

                        for item in branch_info.get(
                            "remote_branches", []
                        ):
                            if item == branch_info["current_branch"]:
                                st.success(f"● {item} (Current)")
                            else:
                                st.write(f"• {item}")

                except Exception as exc:
                    st.error(f"Could not load branches: {exc}")

    except Exception as exc:
        st.error(f"Could not load connected repositories: {exc}")
