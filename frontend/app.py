
import streamlit as st

from api_client import (
    get_tasks,
    get_task,
    submit_approval,
    rollback_task,
)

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
# Theme preference
theme = st.session_state.get("app_theme", "Dark")

# # -------------------------------
# # CodePilot - Dark Theme
# # -------------------------------

# st.markdown("""

# <style>

# /* Main application background */
# .stApp {
#     background-color: #0B0D12;
#     color: #E6E8EF;
# }

# /* Main content spacing */
# .block-container {
#     padding-top: 2rem;
#     padding-bottom: 2rem;
#     max-width: 1500px;
# }

# /* Sidebar */
# section[data-testid="stSidebar"] {
#     background-color: #11141C;
#     border-right: 1px solid #252A36;
# }

# section[data-testid="stSidebar"] h1 {
#     color: #A78BFA;
#     font-weight: 800;
# }

# section[data-testid="stSidebar"] p {
#     color: #9CA3B8;
# }

# /* Headings */
# h1, h2, h3 {
#     color: #F3F4F6 !important;
#     font-weight: 700 !important;
# }

# /* Paragraphs and labels */
# p, label, .stMarkdown {
#     color: #C5C9D6;
# }

# /* Metric cards */
# div[data-testid="stMetric"] {
#     background: #151923;
#     border: 1px solid #292F3D;
#     padding: 18px;
#     border-radius: 12px;
# }

# div[data-testid="stMetricLabel"] {
#     color: #9CA3B8;
# }

# div[data-testid="stMetricValue"] {
#     color: #A78BFA;
# }

# /* Containers */
# div[data-testid="stVerticalBlockBorderWrapper"] {
#     background-color: #131722;
#     border-color: #292F3D;
#     border-radius: 12px;
# }

# /* Buttons */
# .stButton > button,
# .stFormSubmitButton > button {
#     background-color: #7856E8;
#     color: white;
#     border: 1px solid #7856E8;
#     border-radius: 8px;
#     font-weight: 600;
#     transition: 0.2s ease;
# }

# .stButton > button:hover,
# .stFormSubmitButton > button:hover {
#     background-color: #6242C7;
#     border-color: #8B72F0;
#     color: white;
# }

# /* Input fields */
# .stTextInput input,
# .stTextArea textarea,
# .stSelectbox div[data-baseweb="select"] {
#     background-color: #151923;
#     color: #E6E8EF;
#     border-color: #303747;
#     border-radius: 8px;
# }

# /* Dividers */
# hr {
#     border-color: #292F3D;
# }

# /* Expander */
# .streamlit-expanderHeader {
#     background-color: #151923;
#     border-radius: 8px;
#     color: #E6E8EF;
# }

# /* Code blocks */
# .stCodeBlock {
#     border: 1px solid #292F3D;
#     border-radius: 10px;
# }

# /* Sidebar navigation */
# section[data-testid="stSidebar"] div[role="radiogroup"] {
#     gap: 8px;
# }

# section[data-testid="stSidebar"] div[role="radiogroup"] label {
#     background-color: #181D28;
#     padding: 10px 14px;
#     border-radius: 8px;
#     border: 1px solid transparent;
# }

# section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
#     background-color: #242A39;
#     border-color: #7856E8;
# }

# /* Success, warning and error messages */
# div[data-testid="stAlert"] {
#     border-radius: 10px;
# }

# /* Scrollbar */
# ::-webkit-scrollbar {
#     width: 7px;
# }

# ::-webkit-scrollbar-thumb {
#     background: #343B4D;
#     border-radius: 10px;
# }

# /* Hide Streamlit's automatic multipage navigation */
# section[data-testid="stSidebar"] div[data-testid="stSidebarNav"] {
#     display: none;
# }

# /* Make the top header dark */
# header[data-testid="stHeader"] {
#     background-color: #0B0D12;
# }

# /* Remove unnecessary top toolbar background */
# div[data-testid="stToolbar"] {
#     background-color: #0B0D12;
# }

# /* Sidebar padding */
# section[data-testid="stSidebar"] > div {
#     padding-top: 1.5rem;
# }

# /* Improve sidebar radio navigation spacing */
# section[data-testid="stSidebar"] div[role="radiogroup"] label {
#     margin-bottom: 5px;
#     min-height: 42px;
# }

# /* Make selected navigation item stand out */
# section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
#     background-color: #29223F;
#     border: 1px solid #7856E8;
# }

# </style>
# """, unsafe_allow_html=True)


# -------------------------------
# CodePilot Theme Configuration
# -------------------------------

if theme == "Dark":
    bg = "#0B0D12"
    sidebar_bg = "#11141C"
    card_bg = "#151923"
    text_color = "#E6E8EF"
    muted_color = "#9CA3B8"
    border_color = "#292F3D"
    accent = "#7856E8"
    hover = "#6242C7"
else:
    bg = "#F5F6FA"
    sidebar_bg = "#FFFFFF"
    card_bg = "#FFFFFF"
    text_color = "#202436"
    muted_color = "#687086"
    border_color = "#E1E4EC"
    accent = "#7047EB"
    hover = "#5934C9"

st.markdown(f"""
<style>

.stApp {{
    background-color: {bg};
    color: {text_color};
}}

.block-container {{
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 1500px;
}}

section[data-testid="stSidebar"] {{
    background-color: {sidebar_bg};
    border-right: 1px solid {border_color};
}}

section[data-testid="stSidebar"] div[data-testid="stSidebarNav"] {{
    display: none;
}}

section[data-testid="stSidebar"] h1,
h1, h2, h3 {{
    color: {text_color} !important;
}}

p, label, .stMarkdown {{
    color: {text_color};
}}

div[data-testid="stMetric"] {{
    background: {card_bg};
    border: 1px solid {border_color};
    padding: 18px;
    border-radius: 12px;
}}

div[data-testid="stMetricLabel"] {{
    color: {muted_color};
}}

div[data-testid="stMetricValue"] {{
    color: {accent};
}}

div[data-testid="stVerticalBlockBorderWrapper"] {{
    background-color: {card_bg};
    border-color: {border_color};
    border-radius: 12px;
}}

.stButton > button,
.stFormSubmitButton > button {{
    background-color: {accent};
    color: white;
    border: 1px solid {accent};
    border-radius: 8px;
    font-weight: 600;
}}

.stButton > button:hover,
.stFormSubmitButton > button:hover {{
    background-color: {hover};
    color: white;
}}

.stTextInput input,
.stTextArea textarea,
.stSelectbox div[data-baseweb="select"] {{
    background-color: {card_bg};
    color: {text_color};
    border-color: {border_color};
    border-radius: 8px;
}}

hr {{
    border-color: {border_color};
}}

header[data-testid="stHeader"] {{
    background-color: {bg};
}}

div[data-testid="stToolbar"] {{
    background-color: {bg};
}}

.streamlit-expanderHeader {{
    background-color: {card_bg};
    color: {text_color};
}}

.stCodeBlock {{
    border: 1px solid {border_color};
    border-radius: 10px;
}}

section[data-testid="stSidebar"] div[role="radiogroup"] label {{
    background-color: {card_bg};
    padding: 10px 14px;
    border-radius: 8px;
    border: 1px solid transparent;
    margin-bottom: 5px;
}}

section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
    background-color: {accent};
    border-color: {accent};
}}

/* Hide Streamlit's default multipage navigation */
[data-testid="stSidebarNav"],
[data-testid="stSidebarNavItems"] {{
    display: none !important;
}}

/* CodePilot sidebar styling */
section[data-testid="stSidebar"] {{
    border-right: 1px solid {border_color};
}}

section[data-testid="stSidebar"] h1 {{
    font-size: 1.7rem;
    font-weight: 800;
    letter-spacing: -0.5px;
}}

section[data-testid="stSidebar"] hr {{
    margin-top: 22px;
    margin-bottom: 22px;
}}

</style>
""", unsafe_allow_html=True)



with st.sidebar:
    st.title("🤖 CodePilot")

    selected_theme = st.selectbox(
        "Appearance",
        ["Dark", "Light"],
        index=0 if theme == "Dark" else 1,
        key="app_theme",
    )

    st.divider()

    # page = st.radio(
    #     "Navigation",
    #     [
    #         "Dashboard",
    #         "Create Task",
    #         "Approval Center",
    #         "Verification",
    #         "Git History",
    #         "Connect Repository",
    #     ],
    # )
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
    key="page_navigation",
)

    st.divider()
    st.caption("Powered by Gemini + LangGraph")


# if page == "Dashboard":
#     from api_client import get_tasks, get_git_history

#     st.title("CodePilot Dashboard")
#     st.write("Welcome back! Monitor your autonomous software engineering agent.")

#     st.divider()

#     if st.button("🔄 Refresh Dashboard"):
#         st.rerun()

#     try:
#         tasks = get_tasks()

#         total_tasks = len(tasks)
#         verified = sum(t.get("status") == "verified" for t in tasks)
#         pending = sum(t.get("status") == "awaiting_approval" for t in tasks)
#         failed = sum(t.get("status") == "failed" for t in tasks)
#         rolled_back = sum(t.get("status") == "rolled_back" for t in tasks)

#         col1, col2, col3, col4 = st.columns(4)

#         col1.metric("Total Tasks", total_tasks)
#         col2.metric("Verified", verified)
#         col3.metric("Awaiting Approval", pending)
#         col4.metric("Failed", failed)

#         st.divider()

#         left, right = st.columns([2, 1])

#         with left:
#             st.subheader("Recent Activity")

#             if not tasks:
#                 st.info("No tasks yet. Create your first task!")

#             else:
#                 for task in reversed(tasks[-5:]):
#                     status = task.get("status", "unknown")
#                     task_id = task.get("task_id", "Unknown")
#                     issue = (
#                         task.get("approval", {}).get("issue")
#                         or task.get("proposal", {}).get("file_path")
#                         or "Software engineering task"
#                     )

#                     with st.container(border=True):
#                         st.write(f"**{issue}**")
#                         st.caption(f"Task ID: {task_id}")

#                         if status == "verified":
#                             st.success("Verified")
#                         elif status == "awaiting_approval":
#                             st.warning("Awaiting Approval")
#                         elif status == "failed":
#                             st.error("Failed")
#                         elif status == "rolled_back":
#                             st.info("Rolled Back")
#                         else:
#                             st.caption(f"Status: {status}")

#         with right:
#             st.subheader("Agent Status")

#             st.success("Streamlit frontend running")
#             st.success("FastAPI backend connected")

#             try:
#                 git_info = get_git_history()

#                 st.success("Git integration connected")

#                 st.metric(
#                     "Git Branches",
#                     len(git_info.get("branches", [])),
#                 )

#                 st.metric(
#                     "Git Commits",
#                     len(git_info.get("commits", [])),
#                 )

#                 st.metric("Rolled Back Tasks", rolled_back)

#             except Exception:
#                 st.warning("Git integration unavailable")

#     except Exception as exc:
#         st.error(f"Could not load dashboard data: {exc}")

if page == "Dashboard":
    from api_client import get_tasks, get_git_history

    # Dashboard header
    header_col, action_col = st.columns([3, 1])

    with header_col:
        st.title("Welcome to CodePilot")
        st.caption(
            "Your autonomous software engineering workspace. "
            "Monitor tasks, approvals, and agent activity."
        )

    with action_col:
        st.write("")
        if st.button(
            "＋ Create New Task",
            type="primary",
            use_container_width=True,
        ):
            st.session_state["page_navigation"] = "Create Task"
            st.rerun()

    st.divider()

    if st.button("↻ Refresh Dashboard"):
        st.rerun()

    try:
        tasks = get_tasks()

        total_tasks = len(tasks)
        verified = sum(t.get("status") == "verified" for t in tasks)
        pending = sum(t.get("status") == "awaiting_approval" for t in tasks)
        failed = sum(t.get("status") == "failed" for t in tasks)
        rolled_back = sum(t.get("status") == "rolled_back" for t in tasks)

        # KPI cards
        st.subheader("Overview")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("Total Tasks", total_tasks,border=True)

        with col2:
            st.metric("Verified", verified, border=True)

        with col3:
            st.metric("Awaiting Approval", pending, border=True)

        with col4:
            st.metric("Failed", failed, border=True)

        st.divider()

        # Activity and system status
        left, right = st.columns([1.8, 1])

        with left:
            st.subheader("Recent Activity")
            st.caption("Your latest software engineering tasks")

            if not tasks:
                st.info(
                    "No tasks yet. Create your first task to get started."
                )

            else:
                for task in reversed(tasks[-5:]):
                    status = task.get("status", "unknown")
                    task_id = task.get("task_id", "Unknown")

                    issue = (
                        task.get("approval", {}).get("issue")
                        or task.get("proposal", {}).get("file_path")
                        or "Software engineering task"
                    )

                    status_labels = {
                        "verified": ("Verified", "green"),
                        "awaiting_approval": ("Awaiting Approval", "orange"),
                        "failed": ("Failed", "red"),
                        "rolled_back": ("Rolled Back", "blue"),
                        "rejected": ("Rejected", "gray"),
                        "no_changes_needed": ("No Changes Needed", "blue"),
                    }

                    label, color = status_labels.get(
                        status,
                        (status.replace("_", " ").title(), "gray"),
                    )

                    with st.container(border=True):
                        task_col, status_col = st.columns([3, 1])

                        with task_col:
                            st.markdown(f"**{issue}**")
                            st.caption(f"Task ID: {task_id}")

                        with status_col:
                            st.badge(label, color=color)

        with right:
            st.subheader("Agent Status")
            st.caption("Connected services and repository health")

            with st.container(border=True):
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

                    if git_info.get("current_branch"):
                        st.caption(
                            f"Current branch: "
                            f"{git_info['current_branch']}"
                        )

                    if git_info.get("working_tree_clean") is True:
                        st.caption("Working tree: Clean")
                    elif git_info.get("working_tree_clean") is False:
                        st.warning("Working tree has changes")

                except Exception as exc:
                    st.warning(f"Git integration unavailable: {exc}")

    except Exception as exc:
        st.error(f"Could not load dashboard data: {exc}")

elif page == "Create Task":
    from api_client import (
        create_task,
        submit_approval,
        get_repositories,
        get_repository_branches,
        get_task,
        rollback_task,
    )

    
    # -------------------------------
    # Create Task Workspace
    # -------------------------------

    st.title("Create New Task")
    st.caption(
        "Give CodePilot a coding problem. Your AI agent will analyze "
        "the repository and propose a solution."
    )

    st.divider()

    # Fetch connected repositories
    try:
        repositories = get_repositories()
    except Exception as exc:
        repositories = []
        st.error(f"Could not load repositories: {exc}")

    # Prepare repository options
    repo_options = {
        "Use default repository": None
    }

    for repo in repositories:
        repo_id = repo.get("id") or repo.get("repository_id")
        if repo_id:
            repo_name = repo.get("name", "Unnamed repository")
            repo_options[f"{repo_name} ({repo_id[:8]})"] = repo_id

    with st.form("create_task_form",border=True):

        # BOX 1: Repository Configuration
        with st.container(border=True):
            st.subheader("01  Repository Configuration")
            st.caption(
                "Choose where CodePilot should investigate and fix the issue."
            )

            selected_repo_label = st.selectbox(
                "Repository",
                list(repo_options.keys()),
                help="Select a connected repository or use your default repository.",
            )

            selected_repository_id = repo_options[selected_repo_label]

            branch_options = [None]

            if selected_repository_id:
                try:
                    branch_data = get_repository_branches(
                        selected_repository_id
                    )

                    if isinstance(branch_data, dict):
                        local_branches = branch_data.get("local", [])
                        remote_branches = branch_data.get("remote", [])

                        branch_options = sorted(
                            set(local_branches + remote_branches)
                        )

                    elif isinstance(branch_data, list):
                        branch_options = sorted(set(branch_data))

                except Exception as exc:
                    st.warning(f"Could not load branches: {exc}")

            selected_branch = None

            if selected_repository_id:
                if branch_options:
                    selected_branch = st.selectbox(
                        "Target Branch",
                        branch_options,
                        help="Choose the branch CodePilot should work against.",
                    )
                else:
                    st.warning("No branches found for this repository.")

        # BOX 2: Describe Your Task
        with st.container(border=True):
            st.subheader("02  Describe Your Task")
            st.caption(
                "Explain the bug, expected behavior, and any relevant details."
            )

            issue = st.text_area(
                "Issue Description",
                placeholder=(
                    "Example: Fix create_ticket so every newly created "
                    "ticket receives a unique, incrementing ID.\n\n"
                    "Expected behavior:\n"
                    "- Each new ticket should have a unique ID.\n"
                    "- IDs should increment correctly.\n"
                    "- Existing functionality should remain unchanged."
                ),
                height=220,
            )

            st.caption(
                "Tip: Include error messages, affected files, and "
                "the expected result for better analysis."
            )

        submitted = st.form_submit_button(
            "🚀 Start CodePilot Agent",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        if not issue.strip():
            st.warning("Please enter an issue description.")

        else:
            with st.spinner(
                "CodePilot is analyzing your issue and preparing a proposal..."
            ):
                try:
                    result = create_task(
                        issue.strip(),
                        repository_id=selected_repository_id,
                        branch=selected_branch,
                    )

                    st.session_state["current_task"] = result
                    st.success("Task successfully submitted to CodePilot!")
                    st.rerun()

                except Exception as exc:
                    st.error(f"Could not start task: {exc}")
    
        if st.session_state.get("current_task"):
            task = st.session_state["current_task"]

            # Always fetch the latest task status from FastAPI
            try:
                task = get_task(task["task_id"])
                st.session_state["current_task"] = task
            except Exception as exc:
                st.warning(f"Could not refresh task status: {exc}")

            st.divider()

            status = task.get("status", "unknown")

            with st.container(border=True):
                st.subheader("Latest Task")

                status_labels = {
                    "awaiting_approval": "Awaiting Approval",
                    "verified": "Verified",
                    "failed": "Failed",
                    "rejected": "Rejected",
                    "rolled_back": "Rolled Back",
                    "no_changes_needed": "No Changes Needed",
                }

                status_label = status_labels.get(
                    status,
                    status.replace("_", " ").title(),
                )

                col1, col2 = st.columns([2, 1])

                with col1:
                    st.caption("TASK ID")
                    st.code(task.get("task_id", "N/A"))

                with col2:
                    st.caption("CURRENT STATUS")

                    if status == "verified":
                        st.success(f"✓ {status_label}")
                    elif status == "failed":
                        st.error(f"✕ {status_label}")
                    elif status == "awaiting_approval":
                        st.warning(f"● {status_label}")
                    elif status == "rolled_back":
                        st.info(f"↩ {status_label}")
                    else:
                        st.info(status_label)

                if task.get("repository_id"):
                    st.caption("REPOSITORY ID")
                    st.code(task["repository_id"])

                if task.get("selected_branch"):
                    st.caption("TARGET BRANCH")
                    st.code(task["selected_branch"])
            

            approval = task.get("approval")

            
            if approval and task.get("status") == "awaiting_approval":

                st.divider()
                st.title("Review Proposed Fix")
                st.caption(
                    "Review the AI-generated solution and code changes "
                    "before approving execution."
                )

                # 1. Issue Summary
                with st.container(border=True):
                    st.subheader("01  Issue Summary")
                    st.write(approval.get("issue", "No issue description available."))

                # 2. Proposed Solution
                with st.container(border=True):
                    st.subheader("02  Proposed Solution")

                    st.caption("AFFECTED FILE")
                    st.code(
                        approval.get("file_path", "Unknown file"),
                        language="text",
                    )

                    st.caption("AGENT EXPLANATION")
                    st.write(
                        approval.get(
                            "explanation",
                            "No explanation provided."
                        )
                    )

                # 3. Source Code Changes
                with st.container(border=True):
                    st.subheader("03  Source Code Changes")

                    diff = approval.get("diff", "")

                    if diff:
                        st.caption("Review the changes proposed by CodePilot.")
                        st.code(diff, language="diff")
                    else:
                        st.info("No source code diff available.")

                # 4. Generated Regression Tests
                with st.container(border=True):
                    st.subheader("04  Generated Regression Tests")

                    generated_tests = approval.get("generated_tests", [])

                    if generated_tests:
                        st.caption(
                            f"{len(generated_tests)} regression test(s) generated."
                        )

                        for index, test in enumerate(generated_tests, start=1):
                            with st.expander(
                                f"Test {index}: {test.get('file_path', 'Unknown file')}",
                                expanded=(index == 1),
                            ):
                                st.caption("TEST FILE")
                                st.code(
                                    test.get("file_path", "Unknown file"),
                                    language="text",
                                )

                                st.caption("EXPLANATION")
                                st.write(
                                    test.get(
                                        "explanation",
                                        "No explanation available."
                                    )
                                )

                                st.caption("TEST CODE CHANGES")
                                st.code(
                                    test.get("diff", ""),
                                    language="diff",
                                )

                    else:
                        st.info("No regression tests were generated.")

                # 5. Approval Actions
                with st.container(border=True):
                    st.subheader("05  Review Decision")

                    st.warning(
                        "Review the proposed changes carefully before approving. "
                        "Approval will allow CodePilot to proceed with verification."
                    )

                    col1, col2 = st.columns(2)

                    with col1:
                        if st.button(
                            "✓ Approve Patch",
                            type="primary",
                            use_container_width=True,
                            key=f"approve_{task['task_id']}",
                        ):
                            try:
                                result = submit_approval(
                                    task["task_id"],
                                    "approve",
                                )

                                st.session_state["current_task"] = result
                                st.rerun()

                            except Exception as exc:
                                st.error(f"Approval failed: {exc}")

                    with col2:
                        if st.button(
                            "✕ Reject Patch",
                            use_container_width=True,
                            key=f"reject_{task['task_id']}",
                        ):
                            try:
                                result = submit_approval(
                                    task["task_id"],
                                    "reject",
                                )

                                st.session_state["current_task"] = result
                                st.rerun()

                            except Exception as exc:
                                st.error(f"Rejection failed: {exc}")


            
            else:
                status = task.get("status", "unknown")

                # Verification Result
                with st.container(border=True):
                    st.subheader("Verification Result")

                    if status == "verified":
                        st.success("✓ Patch successfully verified!")
                        st.caption("Docker verification completed successfully.")

                    elif status == "failed":
                        st.error("✕ Agent execution failed.")

                    elif status == "rejected":
                        st.warning("Patch was rejected.")

                    elif status == "rolled_back":
                        st.info("↩ Patch successfully rolled back.")

                    elif status == "no_changes_needed":
                        st.success("No code changes were necessary.")

                    else:
                        st.info(f"Current status: {status.replace('_', ' ').title()}")

                    # Git Information
                    if task.get("git_branch") or task.get("git_commit_hash"):
                        st.divider()
                        st.markdown("#### Git Information")

                        git_col1, git_col2 = st.columns(2)

                        with git_col1:
                            st.caption("GIT BRANCH")
                            st.code(task.get("git_branch", "N/A"))

                        with git_col2:
                            st.caption("COMMIT HASH")
                            commit_hash = task.get("git_commit_hash")

                            st.code(
                                commit_hash[:12] if commit_hash else "N/A"
                            )

                # Rollback Patch UI
                if status == "verified":
                    with st.container(border=True):
                        st.subheader("Rollback Patch")

                        st.caption(
                            "Restore the original file if you no longer want "
                            "to keep this patch. A rollback commit will be "
                            "created in Git history."
                        )

                        st.warning(
                            "Make sure you want to undo this verified patch "
                            "before continuing."
                        )

                        confirm_rollback = st.checkbox(
                            "I confirm that I want to rollback this patch.",
                            key=f"rollback_confirm_{task['task_id']}",
                        )

                        if st.button(
                            "↩ Rollback Patch",
                            type="primary",
                            disabled=not confirm_rollback,
                            use_container_width=True,
                            key=f"rollback_button_{task['task_id']}",
                        ):
                            try:
                                result = rollback_task(task["task_id"])

                                refreshed_task = get_task(task["task_id"])
                                st.session_state["current_task"] = refreshed_task

                                st.success(
                                    result.get("message", "Rollback completed!")
                                )

                                st.rerun()

                            except Exception as exc:
                                st.error(f"Rollback failed: {exc}")

                # Optional technical details
                with st.expander("View Complete Task Details"):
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
