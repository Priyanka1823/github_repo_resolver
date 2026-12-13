
import streamlit as st

from api_client import get_repository_file_content


st.set_page_config(
    page_title="Code Viewer | CodePilot",
    page_icon="📄",
    layout="wide",
)


st.markdown(
    """
    <style>
        [data-testid="stSidebar"] {
            display: none;
        }

        [data-testid="stSidebarCollapsedControl"] {
            display: none;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


st.title("📄 Code Viewer")

repository_id = st.session_state.get("selected_repository_id")
file_path = st.session_state.get("selected_file_path")

if not repository_id or not file_path:
    st.warning("No file selected. Please select a file from Repository Explorer.")
    if st.button("← Back to Repository Explorer"):
        st.session_state["return_to_repository"] = True
        st.switch_page("app.py")
    st.stop()

if st.button("← Back to Repository Explorer"):
    st.session_state["return_to_repository"] = True
    st.switch_page("app.py")

st.divider()

try:
    file_data = get_repository_file_content(
        repository_id,
        file_path,
    )

    col1, col2 = st.columns([3, 1])

    with col1:
        st.subheader(file_data["name"])
        st.caption(file_data["path"])

    with col2:
        st.metric("Lines", file_data["line_count"])
        st.caption(f'{file_data["size_bytes"]:,} bytes')

    st.code(
        file_data["content"],
        language=file_data.get("language", "text").lower(),
        line_numbers=True,
    )

except Exception as exc:
    st.error(f"Could not open this file: {exc}")
