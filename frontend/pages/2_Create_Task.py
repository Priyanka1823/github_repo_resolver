
import streamlit as st
from api_client import create_task, submit_approval

st.set_page_config(
    page_title="Create Task | CodePilot",
    page_icon="🤖",
    layout="wide",
)

st.title("Create New Task")
st.write("Describe the software issue you want CodePilot to solve.")

st.divider()

with st.form("create_task_form"):
    issue = st.text_area(
        "Describe the bug or issue",
        placeholder=(
            "Example: Fix create_ticket so every newly "
            "created ticket receives a unique, incrementing ID."
        ),
        height=160,
    )

    submitted = st.form_submit_button(
        "🚀 Start Agent",
        type="primary",
        width="stretch",
    )

if submitted:
    if not issue.strip():
        st.warning("Please enter an issue description.")
    else:
        with st.spinner("CodePilot is analyzing your issue..."):
            try:
                result = create_task(issue.strip())

                st.session_state["current_task"] = result

                if result.get("status") == "awaiting_approval":
                    st.success("Proposal generated! Human approval is required.")
                else:
                    st.info(f"Task status: {result.get('status')}")

                # st.subheader("Task Details")

                # st.json(result)

            except Exception as exc:
                st.error(f"Could not start the task: {exc}")

# Display the latest task after Streamlit reruns
# if st.session_state.get("current_task"):
#     st.subheader("Latest Task")
#     st.json(st.session_state["current_task"])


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
                         width="stretch"):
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
                         width="stretch"):
                try:
                    result = submit_approval(
                        task["task_id"], "reject"
                    )
                    st.session_state["current_task"] = result
                    st.rerun()
                except Exception as exc:
                    st.error(f"Rejection failed: {exc}")

    # else:
    #     st.json(task)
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

