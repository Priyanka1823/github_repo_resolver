
# from src.agent import propose_fix, create_diff
# from src.tools import read_python_file
# from src.patch_tools import (
#     create_disposable_workspace,
#     apply_patch,
#     cleanup_workspace,
# )
# from src.docker_runner import run_tests

# from google.genai.errors import APIError


# def main():
#     issue = input("Describe the bug: ").strip()

#     if not issue:
#         print("Please provide a bug description.")
#         return

#     workspace = None

#     try:
#         # 1. Ask Gemini to propose a fix.
#         try:
#             proposal = propose_fix(issue)
#         except APIError as exc:
#             print(f"\nGemini API error: {exc}")
#             print("Please retry later or check your configured model.")
#             return

#         # 2. Read the original file for displaying the diff.
#         original = read_python_file(proposal.file_path)

#         # 3. Create a temporary copy of the repository.
#         workspace = create_disposable_workspace()

#         # 4. Apply the proposal to the copy only.
#         apply_patch(
#             workspace,
#             proposal.file_path,
#             proposal.proposed_content,
#         )

#         updated = (workspace / proposal.file_path).read_text(
#             encoding="utf-8"
#         )

#         print("\n--- Proposed Fix ---")
#         print("File:", proposal.file_path)
#         print("Explanation:", proposal.explanation)
#         print("\n--- Diff ---")
#         print(create_diff(proposal.file_path, original, updated))

#         # 5. Test the modified copy in Docker.
#         result = run_tests(workspace)

#         print("\n--- Test Result ---")
#         print("Tests passed:", result["passed"])
#         print(result["output"])

#         if result["passed"]:
#             print(
#                 "\nTests passed. The patch is ready for human review; "
#                 "it has NOT been applied to the original repository."
#             )
#         else:
#             print(
#                 "\nTests failed. Review the output before attempting "
#                 "any retry."
#             )

#     finally:
#         if workspace is not None:
#             cleanup_workspace(workspace)


# if __name__ == "__main__":
#     main()


#2
# from src.agent import propose_fix, create_diff
# from src.tools import read_python_file
# from src.patch_tools import (
#     create_disposable_workspace,
#     apply_patch,
#     cleanup_workspace,
# )
# from src.docker_runner import run_tests

# from google.genai.errors import APIError


# def main():
#     issue = input("Describe the bug: ").strip()

#     if not issue:
#         print("Please provide a bug description.")
#         return

#     workspace = None

#     try:
#         # 1. Ask Gemini to analyze the issue and propose a fix.
#         try:
#             proposal = propose_fix(issue)
#         except APIError as exc:
#             print(f"\nGemini API error: {exc}")
#             print("Please retry later or check your configured model.")
#             return

#         print("\n--- Agent Analysis ---")
#         print("Explanation:", proposal.explanation)

#         # 2. Create a disposable copy of the sample repository.
#         workspace = create_disposable_workspace()

#         if not proposal.needs_changes:
#             print("\nNo code change is necessary.")

#             # Verify the existing code in the disposable copy.
#             result = run_tests(workspace)

#         else:
#             # 3. Read the original file to generate a diff.
#             original = read_python_file(proposal.file_path)

#             # 4. Apply the proposed fix only to the disposable copy.
#             apply_patch(
#                 workspace,
#                 proposal.file_path,
#                 proposal.proposed_content,
#             )

#             updated = (
#                 workspace / proposal.file_path
#             ).read_text(encoding="utf-8")

#             print("\n--- Proposed Fix ---")
#             print("File:", proposal.file_path)
#             print("\n--- Diff ---")
#             print(
#                 create_diff(
#                     proposal.file_path,
#                     original,
#                     updated,
#                 )
#             )

#             # 5. Test the modified copy.
#             result = run_tests(workspace)

#         # 6. Report the actual test result.
#         print("\n--- Test Result ---")
#         print("Tests passed:", result["passed"])
#         print(result["output"])

#         if result["passed"]:
#             print(
#                 "\nVerification succeeded. The tested code passed "
#                 "the configured test command."
#             )
#             print(
#                 "The original sample repository has not been modified."
#             )
#         else:
#             print(
#                 "\nVerification failed or could not complete. "
#                 "Inspect the output before attempting another fix."
#             )

#     except (ValueError, FileNotFoundError) as exc:
#         print(f"\nPatch validation error: {exc}")

#     finally:
#         if workspace is not None:
#             cleanup_workspace(workspace)


# if __name__ == "__main__":
#     main()


import argparse
from pathlib import Path

from src.agent import propose_fix, create_diff
from src.tools import read_python_file
from src.patch_tools import (
    create_disposable_workspace,
    apply_patch,
    cleanup_workspace,
)
from src.docker_runner import run_tests


def main():
    parser = argparse.ArgumentParser(
        description="Analyze, patch, and test a Python repository."
    )
    parser.add_argument(
        "--repo",
        default="sample_repo_buggy",
        help="Path to the repository to analyze.",
    )
    args = parser.parse_args()

    target_repo = Path(args.repo).resolve()

    if not target_repo.is_dir():
        print(f"Repository not found: {target_repo}")
        return

    issue = input("Describe the bug: ").strip()

    if not issue:
        print("Please provide a bug description.")
        return

    workspace = None

    try:
        # 1. Ask Gemini to analyze the selected repository.
        print(f"\nTarget repository: {target_repo}")

        try:
            proposal = propose_fix(issue, target_repo)
        except Exception as exc:
            print(f"\nProposal generation failed: {exc}")
            return

        print("\n--- Agent Analysis ---")
        print("Needs changes:", proposal.needs_changes)
        print("Explanation:", proposal.explanation)

        # 2. Create a disposable copy of the selected repository.
        workspace = create_disposable_workspace(target_repo)

        if proposal.needs_changes:
            # 3. Read the original file for the diff.
            original = read_python_file(
                proposal.file_path,
                target_repo,
            )

            # 4. Apply the proposed patch to the disposable copy only.
            apply_patch(
                workspace,
                proposal.file_path,
                proposal.proposed_content,
            )

            updated = (
                workspace / proposal.file_path
            ).read_text(encoding="utf-8")

            print("\n--- Proposed Fix ---")
            print("File:", proposal.file_path)
            print("\n--- Diff ---")
            print(
                create_diff(
                    proposal.file_path,
                    original,
                    updated,
                )
            )
        else:
            print("\nNo patch will be applied.")

        # 5. Run the configured tests against the disposable workspace.
        print("\n--- Running Tests in Docker ---")
        result = run_tests(workspace)

        print("\n--- Test Result ---")
        print("Tests passed:", result["passed"])
        print(result["output"])

        # 6. Report the outcome accurately.
        if result["passed"]:
            if proposal.needs_changes:
                print(
                    "\nVerification succeeded: the proposed patch "
                    "passed the configured tests."
                )
            else:
                print(
                    "\nVerification succeeded: the existing code "
                    "passed the configured tests."
                )

            print(
                "The original repository has not been modified."
            )
        else:
            print(
                "\nVerification failed or could not complete. "
                "Inspect the test output before retrying."
            )

    except (ValueError, FileNotFoundError) as exc:
        print(f"\nValidation error: {exc}")

    except Exception as exc:
        print(f"\nWorkflow failed: {exc}")

    finally:
        if workspace is not None:
            cleanup_workspace(workspace)


if __name__ == "__main__":
    main()