import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"


def save_execution_report(
    *,
    issue: str,
    repo_root: str | Path,
    mode: str,
    result: dict[str, Any],
    elapsed_time: float,
) -> Path:
    """Save a CodePilot execution report as a uniquely named JSON file."""

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc)

    proposal = result.get("proposal")

    if hasattr(proposal, "model_dump"):
        proposal = proposal.model_dump()
    elif proposal is not None and not isinstance(proposal, dict):
        proposal = None

    report = {
        "timestamp": timestamp.isoformat(),
        "issue": issue,
        "repository": str(Path(repo_root).resolve()),
        "mode": mode.upper(),
        "status": result.get("status", "unknown"),
        "attempts": result.get("attempts", 0),
        "execution_time_seconds": round(elapsed_time, 2),
        "error": result.get("error"),
        "proposal": proposal,
        "diff": result.get("diff", ""),
        "tests_passed": result.get("tests_passed"),
        "test_output": result.get("test_output", ""),
        "verification": {
            "verified": (
                result.get("status") == "verified"
                and result.get("tests_passed") is True
            ),
            "workspace_isolated": True,
        },
    }

    filename_timestamp = timestamp.strftime("%Y%m%d_%H%M%S_%f")
    report_path = ARTIFACTS_DIR / f"execution_{filename_timestamp}.json"

    with report_path.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)

    return report_path



# def save_execution_report(
#     *,
#     issue: str,
#     repo_root: str | Path,
#     mode: str,
#     result: dict[str, Any],
#     elapsed_time: float,
# ) -> Path:
#     """Save a CodePilot execution report as a uniquely named JSON file."""

#     ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

#     timestamp = datetime.now(timezone.utc)

#     proposal = result.get("proposal")

#     if hasattr(proposal, "model_dump"):
#         proposal = proposal.model_dump()
#     elif proposal is not None and not isinstance(proposal, dict):
#         proposal = None

#     applied = result.get("applied_to_original", False)
#     applied_path = result.get("applied_path")

#     if applied:
#         application_message = (
#             f"Verified patch applied to the original repository: {applied_path}"
#         )
#     elif result.get("status") == "verified" and result.get("tests_passed") is True:
#         application_message = (
#             "Verification succeeded. The original repository was not modified "
#             "by this execution."
#         )
#     else:
#         application_message = (
#             "The original repository was not modified by this execution."
#         )

#     report = {
#         "timestamp": timestamp.isoformat(),
#         "issue": issue,
#         "repository": str(Path(repo_root).resolve()),
#         "mode": mode.upper(),
#         "status": result.get("status", "unknown"),
#         "attempts": result.get("attempts", 0),
#         "execution_time_seconds": round(elapsed_time, 2),
#         "error": result.get("error"),
#         "proposal": proposal,
#         "diff": result.get("diff", ""),
#         "tests_passed": result.get("tests_passed"),
#         "test_output": result.get("test_output", ""),
#         "verification": {
#             "verified": (
#                 result.get("status") == "verified"
#                 and result.get("tests_passed") is True
#             ),
#             "workspace_isolated": True,
#         },
#         "application": {
#             "applied_to_original": applied,
#             "applied_path": applied_path,
#             "message": application_message,
#         },
#     }

#     filename_timestamp = timestamp.strftime("%Y%m%d_%H%M%S_%f")
#     report_path = ARTIFACTS_DIR / f"execution_{filename_timestamp}.json"

#     with report_path.open("x", encoding="utf-8") as file:
#         json.dump(report, file, indent=2, ensure_ascii=False)

#     return report_path
